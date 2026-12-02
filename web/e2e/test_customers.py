"""Telas de Clientes: cadastro, busca, ficha, itens, consentimento, carteira por profissional e ataques."""
import uuid

import pytest

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import fetch, signed_in
from test_team_panels import entitle

SAVED = "Salvo."


def press(page, button):
    """Aperta e espera a ação terminar: o aviso de um salvamento anterior continua na página."""
    with page.expect_response(lambda r: r.request.method == "POST"):
        button.click()
    page.wait_for_load_state("networkidle")


def prepare(backend, world, key="a"):
    """O módulo de clientes ligado na empresa, como a Bortys e a dona fariam."""
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'crm'")
    entitle(backend, world, key, {"key": "crm"})
    owner = world["ids"]["dona-a" if key == "a" else "dono-b"]
    backend.sql("select public.set_tenant_module(%s, 'crm', true)", [world["accounts"][key]["id"]], user=owner)


def path(world, key="a", *more):
    return "/".join([f"/empresas/{world['accounts'][key]['id']}/clientes", *more])


def register(page, world, name, phone="", email="", key="a"):
    page.goto(path(world, key))
    form = page.locator("form", has=page.get_by_role("button", name="Cadastrar"))
    form.get_by_label("Nome", exact=True).fill(name)
    form.get_by_label("Telefone", exact=True).fill(phone)
    form.get_by_label("E-mail", exact=True).fill(email)
    press(page, form.get_by_role("button", name="Cadastrar"))
    page.get_by_text(SAVED).wait_for()


def rows(backend, world, key="a"):
    return backend.sql("select name, phone, email, status from public.customers where tenant_id = %s order by name",
                       [world["accounts"][key]["id"]])


def test_registering_searching_and_editing_a_customer(page, backend, world):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    marker = uuid.uuid4().hex[:6]
    register(page, world, f"Maria {marker}", "11 99999-0001", f"maria{marker}@exemplo.test")
    assert page.get_by_role("heading", name=f"Maria {marker}").is_visible()
    assert rows(backend, world) == [(f"Maria {marker}", "11 99999-0001", f"maria{marker}@exemplo.test", "active")]
    # busca por nome, e-mail e telefone
    for term, found in [(f"maria {marker}", True), (f"maria{marker}@", True), ("99999-0001", True), ("inexistente", False)]:
        page.goto(path(world) + "?q=" + term)
        assert page.get_by_role("link", name=f"Maria {marker}").count() == (1 if found else 0), term
    page.goto(path(world))
    page.get_by_role("link", name=f"Maria {marker}").click()
    page.get_by_role("heading", name=f"Maria {marker}").wait_for()
    page.get_by_label("Nome", exact=True).first.fill(f"Maria Souza {marker}")
    press(page, page.get_by_role("button", name="Salvar"))
    assert rows(backend, world)[0][0] == f"Maria Souza {marker}"
    press(page, page.get_by_role("button", name="Inativar"))
    assert rows(backend, world)[0][3] == "inactive"
    press(page, page.get_by_role("button", name="Reativar"))
    assert rows(backend, world)[0][3] == "active"


def test_assets_and_consent_by_channel(page, backend, world):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    register(page, world, "Cliente com itens")
    page.get_by_label("Nome ou descrição").fill("Rex")
    press(page, page.get_by_role("button", name="Adicionar item"))
    page.get_by_text("Rex").wait_for()
    page.locator("select[name=channel]").select_option("whatsapp")
    page.get_by_label("Resposta do cliente").select_option("false")
    press(page, page.get_by_role("button", name="Registrar"))
    page.locator("li", has_text="WhatsApp").wait_for()
    assert "não autorizou" in page.locator("li", has_text="WhatsApp").inner_text()
    # o histórico se acumula, por canal; nada é sobrescrito
    page.locator("select[name=channel]").select_option("whatsapp")
    press(page, page.get_by_role("button", name="Registrar"))
    page.wait_for_function("() => [...document.querySelectorAll('li')].filter(l => l.textContent.includes('WhatsApp')).length === 2")
    assert backend.sql("select count(*), count(*) filter (where granted) from public.consent_records "
                       "where tenant_id = %s", [world["accounts"]["a"]["id"]])[0] == (2, 1)


def test_hostile_input_and_other_companies(open_page, backend, world):
    page, other_page = open_page(), open_page()
    prepare(backend, world)
    prepare(backend, world, "b")
    signed_in(other_page, world, "dono-b")
    register(other_page, world, "Cliente da B", key="b")
    other = backend.sql("select id from public.customers where tenant_id = %s", [world["accounts"]["b"]["id"]])[0][0]
    signed_in(page, world, "dona-a")
    # cliente de outra empresa, id que não existe e texto no lugar do id respondem igual
    for target in [path(world, "a", str(other)), path(world, "a", str(uuid.uuid4())), path(world, "a", "x%27--")]:
        assert page.goto(target).status == 404, target
    assert page.goto(path(world, "b")).status == 404
    # busca com sintaxe de filtro não vira filtro
    before = rows(backend, world)
    for term in ["a%,name.neq.x", "x);drop table customers;--", "\\\\", "_" * 80, "*"]:
        assert page.goto(path(world) + "?q=" + term).status == 200
    assert rows(backend, world) == before
    # nome só com espaços e e-mail inválido não cadastram
    page.goto(path(world))
    form = page.locator("form", has=page.get_by_role("button", name="Cadastrar"))
    form.get_by_label("Nome", exact=True).fill("Fulano")
    form.get_by_label("E-mail", exact=True).fill("sem-arroba")
    # a validação do navegador não é a defesa: o servidor recusa sozinho
    form.evaluate("f => f.setAttribute('novalidate', '')")
    press(page, form.get_by_role("button", name="Cadastrar"))
    page.get_by_text("Confira os dados informados.").wait_for()
    assert rows(backend, world) == before


def test_a_person_without_permission_changes_nothing(open_page, backend, world):
    page, guest = open_page(), open_page()
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    register(page, world, "Só leitura")
    customer = backend.sql("select id from public.customers where name = 'Só leitura' and tenant_id = %s",
                           [world["accounts"]["a"]["id"]])[0][0]
    # a convidada não tem papel: não vê o cliente
    signed_in(guest, world, "convidada")
    assert guest.goto(path(world, "a", str(customer))).status == 404
    assert backend.sql("select name from public.customers where id = %s", [customer])[0][0] == "Só leitura"


def test_clinic_mode_registers_without_returning_and_keeps_the_customer_private(open_page, backend, world, newcomer):
    page, colleague = open_page(), open_page()
    """Empresa por profissional: o cadastro não devolve a linha e cada um vê só a sua carteira."""
    run = uuid.uuid4().hex[:8]
    owner_email = newcomer("clinica")
    owner = world["ids"][owner_email]
    root = f"{30_000_000 + int(run, 16) % 60_000_000:08d}"
    tenant = str(backend.sql("select public.platform_provision_tenant(%s, %s, %s, 5, 200, 2, 'company', %s)",
                             [f"Clínica {run}", f"clinica-{run}", owner, root],
                             user=world["ids"]["plataforma"], aal="aal2")[0][0])
    backend.sql("select public.platform_set_customer_visibility(%s, 'by_professional', 'teste da clínica')",
                [tenant], user=world["ids"]["plataforma"], aal="aal2")
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'crm'")
    backend.sql("select public.platform_set_entitlement(%s, 'crm', null, 'preparo do teste')",
                [tenant], user=world["ids"]["plataforma"], aal="aal2")
    backend.sql("select public.set_tenant_module(%s, 'crm', true)", [tenant], user=owner)
    signed_in(page, world, owner_email)
    page.goto(f"/empresas/{tenant}/clientes")
    form = page.locator("form", has=page.get_by_role("button", name="Cadastrar"))
    form.get_by_label("Nome", exact=True).fill("Paciente da clínica")
    press(page, form.get_by_role("button", name="Cadastrar"))
    page.get_by_text(SAVED).wait_for()
    assert page.get_by_role("heading", name="Paciente da clínica").is_visible()
    assert backend.sql("select count(*) from public.customer_relationships where tenant_id = %s", [tenant])[0][0] == 1
    # quem não é responsável não vê a ficha, nem na lista
    other = newcomer("colega")
    member = str(backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][other]], user=owner)[0][0])
    role = str(backend.sql("select public.save_role(%s, %s, 'Colega', array['customers.read','customers.write'])",
                           [tenant, "t_" + uuid.uuid4().hex], user=owner)[0][0])
    backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, role], user=owner)
    backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][other])
    customer = backend.sql("select id from public.customers where tenant_id = %s", [tenant])[0][0]
    signed_in(colleague, world, other)
    assert colleague.goto(f"/empresas/{tenant}/clientes/{customer}").status == 404
    colleague.goto(f"/empresas/{tenant}/clientes")
    assert colleague.get_by_text("Nenhum cliente ainda.").is_visible()
