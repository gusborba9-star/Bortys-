"""Reserva pelo perfil público, de ponta a ponta: a visitante vê só horários livres, reserva sem login e a equipe confirma na caixa.

O nome do arquivo (zz) o põe depois dos demais: ele cria serviços, profissionais e reservas na empresa de teste."""
import datetime as dt
import time
import uuid
import zoneinfo

from test_access import open_page  # noqa: F401
from test_app import signed_in
from test_customers import prepare
from test_team_panels import entitle

TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")


def test_visitor_reserves_a_free_time_and_the_team_confirms(open_page, backend, world):
    company = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:8]
    slug = f"reserva-{marker}"
    phone = f"11 9{int(marker, 16) % 10**4:04d}-{int(marker[::-1], 16) % 10**4:04d}"  # único: outros testes usam os mesmos cadastros da empresa
    service, room = str(uuid.uuid4()), str(uuid.uuid4())
    backend.sql("insert into public.catalog_items (tenant_id, id, kind, name, price_cents, duration_min, active) "
                "values (%s, %s, 'service', %s, 9000, 30, true)", [company, service, f"Corte {marker}"])
    prepare(backend, world)
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'scheduling'")
    entitle(backend, world, "a", {"key": "scheduling"})
    backend.sql("select public.set_tenant_module(%s, 'scheduling', true)", [company], user=world["ids"]["dona-a"])
    unit = backend.sql("select id::text from public.units where tenant_id = %s limit 1", [company])[0][0]
    backend.sql("insert into public.resources (tenant_id, unit_id, id, name) values (%s, %s, %s, %s)", [company, unit, room, f"Sala {marker}"])
    backend.sql("insert into public.resource_services (tenant_id, unit_id, resource_id, item_id) values (%s, %s, %s, %s)", [company, unit, room, service])
    backend.sql("update public.resources set public_label = %s where id = %s", [f"Dra. {marker}", room])
    for weekday in range(7):
        backend.sql("insert into public.agenda_hours (tenant_id, unit_id, resource_id, weekday, opens, closes) values (%s, %s, %s, %s, '09:00', '12:00')",
                    [company, unit, room, weekday])
    backend.sql("insert into public.public_booking_policy (tenant_id, unit_id, default_mode) values (%s, %s, 'book')", [company, unit])
    platform = world["ids"]["plataforma"]
    for feature in ("crm.public_profile", "crm.public_contact", "scheduling.public_booking"):
        backend.sql("select public.platform_set_tenant_feature(%s, %s, true, null, 'preparo do teste')", [company, feature], user=platform, aal="aal2")
    owner, visitor = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    admin = f"/empresas/{company}/perfil-publico"
    inbox = f"/empresas/{company}/pedidos-de-contato"

    owner.goto(admin)
    form = owner.locator("form", has=owner.get_by_role("button", name="Salvar rascunho"))
    existing = backend.sql("select slug from public.public_profiles where tenant_id = %s", [company])
    if existing:  # outros testes já montaram a página desta empresa: o endereço não muda
        slug = existing[0][0]
    else:
        form.get_by_label("Endereço da página").fill(slug)
        form.get_by_label("Nome", exact=True).fill(f"Loja {marker}")
        form.get_by_label("WhatsApp (opcional)").fill("11 98888-7777")
        with owner.expect_response(lambda r: r.request.method == "POST"):
            form.get_by_role("button", name="Salvar rascunho").click()
        owner.wait_for_load_state("networkidle")
        owner.goto(admin)
    services = owner.locator("form", has=owner.get_by_role("button", name="Salvar serviços"))
    for box in services.get_by_role("checkbox").all():  # só o serviço deste teste fica na vitrine: a posição dele é a 1
        box.uncheck()
    services.get_by_label(f"Corte {marker}").check()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        services.get_by_role("button", name="Salvar serviços").click()
    owner.wait_for_load_state("networkidle")
    if owner.get_by_role("button", name="Publicar").count():
        with owner.expect_response(lambda r: r.request.method == "POST"):
            owner.get_by_role("button", name="Publicar").click()
        owner.wait_for_load_state("networkidle")

    day = (dt.datetime.now(TZ) + dt.timedelta(days=3)).date().isoformat()
    visitor.goto(f"/p/{slug}?servico=1&dia={day}")
    assert visitor.get_by_role("button", name="Reservar este horário").count() == 1
    # a visitante vê horários e o nome público do profissional, nunca o recurso interno
    page_text = visitor.get_by_role("main").inner_text()
    assert f"Dra. {marker}" in page_text and f"Sala {marker}" not in page_text
    book = visitor.locator("form", has=visitor.get_by_role("button", name="Reservar este horário"))
    book.get_by_role("radio").first.check()
    book.get_by_label("Seu nome").fill(f"Bia {marker}")
    book.get_by_label("Telefone ou WhatsApp").fill(phone)
    book.get_by_label("Concordo que a empresa use meu nome e meu contato apenas para responder a este pedido.").check()
    time.sleep(3.2)
    with visitor.expect_response(lambda r: r.request.method == "POST"):
        visitor.get_by_role("button", name="Reservar este horário").click()
    visitor.wait_for_load_state("networkidle")
    visitor.get_by_text("Reserva recebida.").wait_for()
    assert "reserva=" in visitor.url

    # o horário reservado some da oferta de qualquer outra pessoa
    other_visitor = open_page()
    other_visitor.goto(f"/p/{slug}?servico=1&dia={day}")
    assert len(other_visitor.get_by_role("radio").all()) == 5  # 09:00–12:00 de meia em meia hora, menos o reservado

    owner.goto(inbox)
    card = owner.locator("li", has_text=f"Bia {marker}")
    assert "Pendente de confirmação" in card.inner_text()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        card.get_by_role("button", name="Confirmar reserva").click()
    owner.wait_for_load_state("networkidle")
    owner.get_by_text("Reserva confirmada:").wait_for(timeout=5000)
    status, customer = backend.sql("select b.status, b.customer_id::text from public.bookings b where b.resource_id = %s", [room])[0]
    assert status == "confirmed" and customer
    assert backend.sql("select source_system from public.customers where id = %s", [customer])[0][0] == "perfil_publico"
    assert backend.sql("select count(*) from public.quotes where tenant_id = %s and customer_id = %s", [company, customer])[0][0] == 0
    # a reserva confirmada aparece na agenda normal, com o nome do cliente
    owner.goto(f"/empresas/{company}/agenda?unidade={unit}&dia={day}")
    assert f"Bia {marker}" in owner.get_by_role("main").inner_text()
    visitor.reload()
    visitor.get_by_text("Horário confirmado pela empresa.").wait_for()

    # a empresa vizinha não vê a caixa e a disponibilidade; quem está de fora não chega nelas
    other = open_page()
    signed_in(other, world, "dono-b")
    assert other.goto(f"/empresas/{company}/agenda/disponibilidade").status == 404
    anon = open_page()
    anon.goto(f"/empresas/{company}/agenda/disponibilidade")
    assert "/login" in anon.url
    owner.goto(f"/empresas/{company}/agenda/disponibilidade")
    assert owner.get_by_role("heading", name="Disponibilidade e reserva pública").count() == 1
    # deixa a empresa como estava
    owner.goto(admin)
    with owner.expect_response(lambda r: r.request.method == "POST"):
        owner.get_by_role("button", name="Tirar do ar").click()
    owner.wait_for_load_state("networkidle")
    for feature in ("scheduling.public_booking", "crm.public_contact", "crm.public_profile"):
        backend.sql("select public.platform_set_tenant_feature(%s, %s, false, null, 'fim do teste')", [company, feature], user=platform, aal="aal2")
    for p in (owner, visitor, other_visitor, other):
        assert p.problems == []
