"""Telas de Catálogo e Agenda: itens, recursos, agendamento, conflito de horário e passos de situação."""
import uuid

from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import fetch, signed_in
from test_customers import press, register
from test_team_panels import entitle

SAVED = "Salvo."
DAY = "2031-03-10"


def prepare(backend, world, key="a"):
    """Clientes, catálogo e agenda ligados na empresa, como a Bortys e a dona fariam."""
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' "
                "where key in ('crm', 'scheduling')")
    owner = world["ids"]["dona-a" if key == "a" else "dono-b"]
    for module in ("crm", "scheduling"):
        entitle(backend, world, key, {"key": module})
        backend.sql("select public.set_tenant_module(%s, %s, true)", [world["accounts"][key]["id"], module], user=owner)


def catalog(world, key="a"):
    return f"/empresas/{world['accounts'][key]['id']}/catalogo"


def agenda(world, key="a", unit=None, day=DAY):
    base = f"/empresas/{world['accounts'][key]['id']}/agenda?dia={day}"
    return base + (f"&unidade={unit}" if unit else "")


def add_item(page, world, name, kind="service", price="50,00", duration="60", before="0", after="0"):
    page.goto(catalog(world))
    form = page.locator("form", has=page.get_by_role("button", name="Adicionar ao catálogo"))
    form.get_by_label("Nome do item").fill(name)
    form.get_by_label("Tipo").select_option(kind)
    form.get_by_label("Preço (R$)").fill(price)
    form.get_by_label("Duração em minutos (serviço)").fill(duration)
    form.get_by_label("Folga antes (min)").fill(before)
    form.get_by_label("Folga depois (min)").fill(after)
    press(page, form.get_by_role("button", name="Adicionar ao catálogo"))


def book(page, customer, start, resource=None, hold=False, service=None):
    form = page.locator("form", has=page.get_by_role("button", name="Agendar"))
    # o formulário volta ao padrão quando a ação anterior termina: só então se preenche
    expect(form.get_by_label("Início")).to_have_value(f"{DAY}T09:00")
    if resource:
        form.get_by_label("Recurso").select_option(label=resource)
    if service:
        form.get_by_label("Serviço").select_option(label=f"{service} (60 min)")
    form.get_by_label("Cliente").select_option(label=customer)
    form.get_by_label("Início").fill(start)
    if hold:
        form.get_by_label("Só reservar por 15 minutos").check()
    expect(form.get_by_label("Início")).to_have_value(start)
    press(page, form.get_by_role("button", name="Agendar"))


def setup_day(page, backend, world, marker):
    """Um serviço de 60 min com folga de 15 depois, um recurso e dois clientes."""
    add_item(page, world, f"Banho {marker}", after="15")
    page.get_by_text(SAVED).wait_for()
    for name in (f"Ana {marker}", f"Bia {marker}"):
        register(page, world, name)
    page.goto(agenda(world))
    form = page.locator("form", has=page.get_by_role("button", name="Cadastrar recurso"))
    form.get_by_label("Nome do recurso").fill(f"Sala {marker}")
    press(page, form.get_by_role("button", name="Cadastrar recurso"))
    page.get_by_text(SAVED).wait_for()


def test_catalog_validates_and_toggles(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    marker = uuid.uuid4().hex[:6]
    add_item(page, world, f"Consulta {marker}", price="120,5", duration="45")
    page.get_by_text(SAVED).wait_for()
    row = backend.sql("select kind, price_cents, duration_min from public.catalog_items where name = %s",
                      [f"Consulta {marker}"])
    assert row == [("service", 12050, 45)]
    # serviço sem duração e produto com duração não chegam ao banco
    add_item(page, world, f"Sem duração {marker}", duration="")
    page.get_by_text("Confira os dados informados.").wait_for()
    add_item(page, world, f"Produto {marker}", kind="product", duration="30")
    page.get_by_text("Confira os dados informados.").wait_for()
    assert backend.sql("select count(*) from public.catalog_items where name like %s", [f"%{marker}"])[0][0] == 1
    # desativar tira o serviço da agenda
    page.goto(catalog(world))
    item = page.locator("li", has_text=f"Consulta {marker}")
    press(page, item.get_by_role("button", name="Desativar"))
    assert backend.sql("select active from public.catalog_items where name = %s", [f"Consulta {marker}"]) == [(False,)]
    page.goto(catalog(world))
    assert page.locator("li", has_text=f"Consulta {marker}").get_by_role("button", name="Reativar").is_visible()


def test_booking_conflict_buffers_hold_and_status_flow(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    marker = uuid.uuid4().hex[:6]
    setup_day(page, backend, world, marker)
    page.goto(agenda(world))
    book(page, f"Ana {marker}", f"{DAY}T09:00")
    page.get_by_text(SAVED).wait_for()
    assert backend.sql("select status, buffer_after from public.bookings where tenant_id = %s",
                       [world["accounts"]["a"]["id"]]) == [("confirmed", 15)]
    # o mesmo horário, e o começo dentro da folga de 15 min depois do atendimento: ocupado
    for start in (f"{DAY}T09:30", f"{DAY}T10:10"):
        book(page, f"Bia {marker}", start)
        page.get_by_text("Esse horário já está ocupado neste recurso. Escolha outro.").wait_for()
    assert backend.sql("select count(*) from public.bookings where tenant_id = %s", [world["accounts"]["a"]["id"]])[0][0] == 1
    # depois da folga, livre
    book(page, f"Bia {marker}", f"{DAY}T10:15", hold=True)
    page.get_by_text(SAVED).wait_for()
    assert page.get_by_text("Reservado (aguarda confirmação)").is_visible()
    # a lista mostra o horário de parede da empresa
    assert page.get_by_text("09:00–10:00").is_visible()
    # passos de situação: reserva confirma; confirmado inicia e conclui
    held = page.locator("li", has_text="Reservado")
    press(page, held.get_by_role("button", name="Confirmar"))
    page.get_by_text(SAVED).wait_for()
    first = page.locator("li", has_text=f"Ana {marker}")
    press(page, first.get_by_role("button", name="Iniciar atendimento"))
    page.locator("li", has_text="Em atendimento").wait_for()
    press(page, page.locator("li", has_text="Em atendimento").get_by_role("button", name="Concluir"))
    page.get_by_text("Concluído").wait_for()
    # concluído não oferece mais passos
    assert page.locator("li", has_text="Concluído").get_by_role("button").count() == 0
    states = backend.sql("select status from public.bookings where tenant_id = %s order by starts_at",
                         [world["accounts"]["a"]["id"]])
    assert states == [("completed",), ("confirmed",)]


def test_cancelling_frees_the_slot(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    marker = uuid.uuid4().hex[:6]
    setup_day(page, backend, world, marker)
    page.goto(agenda(world))
    book(page, f"Ana {marker}", f"{DAY}T14:00")
    page.get_by_text(SAVED).wait_for()
    press(page, page.locator("li", has_text=f"Ana {marker}").get_by_role("button", name="Cancelar"))
    page.get_by_text("Cancelado").wait_for()
    book(page, f"Bia {marker}", f"{DAY}T14:00")
    page.get_by_text(SAVED).wait_for()


def test_another_company_cannot_see_or_change_this_agenda(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dono-b")
    assert page.goto(agenda(world, "a")).status == 404
    assert page.goto(catalog(world, "a")).status == 404


def test_the_menu_shows_only_what_the_company_has_turned_on(backend, world, page, open_page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    page.goto(f"/empresas/{world['accounts']['a']['id']}")
    menu = page.get_by_role("navigation", name="Menu da empresa")
    for entry in ("Clientes", "Catálogo", "Agenda"):
        assert menu.get_by_role("link", name=entry, exact=True).is_visible(), entry
    # a outra empresa desliga o que o mundo compartilhado possa ter ligado: só o início e a gestão
    for module in backend.sql("select module_key from public.tenant_modules where tenant_id = %s and enabled", [world["accounts"]["b"]["id"]]):
        backend.sql("select public.set_tenant_module(%s, %s, false)", [world["accounts"]["b"]["id"], module[0]], user=world["ids"]["dono-b"])
    other = open_page()
    signed_in(other, world, "dono-b")
    other.goto(f"/empresas/{world['accounts']['b']['id']}")
    menu = other.get_by_role("navigation", name="Menu da empresa")
    menu.get_by_role("link", name="Início").wait_for()
    for entry in ("Clientes", "Catálogo", "Agenda", "Orçamentos", "Estoque", "Financeiro"):
        assert menu.get_by_role("link", name=entry, exact=True).count() == 0, entry
