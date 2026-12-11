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
    consent = page.locator("section", has=page.get_by_role("heading", name="Consentimento por canal"))
    # o item agora nasce na tela própria (com os campos configurados do tipo); o primeiro tipo vem aberto
    page.get_by_role("link", name="Adicionar item").click()
    form = page.locator("details[open]").first
    form.get_by_label("Nome ou descrição").fill("Rex")
    press(page, form.get_by_role("button", name="Adicionar item"))
    page.get_by_role("link", name="Rex").wait_for()
    page.locator("select[name=channel]").select_option("whatsapp")
    page.get_by_label("Resposta do cliente").select_option("false")
    press(page, page.get_by_role("button", name="Registrar"))
    consent.locator("li", has_text="WhatsApp").wait_for()
    assert "não autorizou" in consent.locator("li", has_text="WhatsApp").inner_text()
    # o histórico se acumula, por canal; nada é sobrescrito
    page.locator("select[name=channel]").select_option("whatsapp")
    press(page, page.get_by_role("button", name="Registrar"))
    consent.locator("li", has_text="WhatsApp").nth(1).wait_for()
    assert consent.locator("li", has_text="WhatsApp").count() == 2
    # a linha do tempo reúne cadastro e os dois consentimentos
    timeline = page.locator("section", has=page.get_by_role("heading", name="Linha do tempo"))
    assert "Cadastro do cliente" in timeline.inner_text()
    assert timeline.get_by_text("Consentimento", exact=False).count() == 2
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


def clinic(backend, world, newcomer):
    """Clínica por profissional com a dona, uma médica e um colega sem a guarda."""
    run = uuid.uuid4().hex[:8]
    owner_email = newcomer("clinica-g")
    owner = world["ids"][owner_email]
    root = f"{40_000_000 + int(run, 16) % 50_000_000:08d}"
    plat = world["ids"]["plataforma"]
    tenant = str(backend.sql("select public.platform_provision_tenant(%s, %s, %s, 5, 200, 2, 'company', %s)",
                             [f"Clínica {run}", f"clinica-{run}", owner, root], user=plat, aal="aal2")[0][0])
    backend.sql("select public.platform_set_customer_visibility(%s, 'by_professional', 'teste')",
                [tenant], user=plat, aal="aal2")
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'crm'")
    backend.sql("select public.platform_set_entitlement(%s, 'crm', null, 'preparo do teste')",
                [tenant], user=plat, aal="aal2")
    backend.sql("select public.set_tenant_module(%s, 'crm', true)", [tenant], user=owner)
    people = {}
    for label in ("medica", "colega"):
        email = newcomer(label)
        member = str(backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][email]],
                                 user=owner)[0][0])
        role = str(backend.sql("select public.save_role(%s, %s, %s, array['customers.read','customers.write'])",
                               [tenant, "t_" + uuid.uuid4().hex, label.title()], user=owner)[0][0])
        backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, role], user=owner)
        backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][email])
        people[label] = (email, member)
    return tenant, owner_email, people


def test_custody_hands_over_a_departed_portfolio_and_records_who_looked(open_page, backend, world, newcomer):
    doctor_page, owner_page, colleague_page = open_page(), open_page(), open_page()
    tenant, owner_email, people = clinic(backend, world, newcomer)
    doctor_email, doctor_member = people["medica"]
    signed_in(doctor_page, world, doctor_email)
    for name in ("Paciente Um", "Paciente Dois"):
        doctor_page.goto(f"/empresas/{tenant}/clientes")
        form = doctor_page.locator("form", has=doctor_page.get_by_role("button", name="Cadastrar"))
        form.get_by_label("Nome", exact=True).fill(name)
        press(doctor_page, form.get_by_role("button", name="Cadastrar"))
        doctor_page.get_by_text(SAVED).wait_for()
    owner = world["ids"][owner_email]
    backend.sql("select public.set_membership_status(%s, %s, 'revoked')", [tenant, doctor_member], user=owner)
    # quem não tem a guarda recebe a mesma resposta de uma página que não existe
    signed_in(colleague_page, world, people["colega"][0])
    assert colleague_page.goto(f"/empresas/{tenant}/clientes/guarda").status == 404
    signed_in(owner_page, world, owner_email)
    owner_page.goto(f"/empresas/{tenant}/clientes/guarda")
    assert owner_page.get_by_text("Paciente Um").is_visible() and owner_page.get_by_text("Paciente Dois").is_visible()
    owner_membership = str(backend.sql(
        "select id from public.memberships where tenant_id = %s and user_id = %s", [tenant, owner])[0][0])
    form = owner_page.locator("form", has=owner_page.get_by_role("button", name="Entregar a carteira"))
    form.locator("select[name=from]").select_option(doctor_member)
    form.locator("select[name=to]").select_option(owner_membership)
    form.get_by_label("Motivo").fill("saída da médica")
    press(owner_page, form.get_by_role("button", name="Entregar a carteira"))
    owner_page.get_by_text("Clientes entregues.").wait_for()
    assert owner_page.get_by_text("Nenhum cliente sem profissional.").is_visible()
    assert backend.sql("select count(*) from public.customer_relationships where tenant_id = %s and membership_id = %s",
                       [tenant, owner_membership])[0][0] == 2
    # abrir a ficha deixa o rastro, e quem audita o lê na própria ficha
    customer = backend.sql("select id from public.customers where tenant_id = %s and name = 'Paciente Um'",
                           [tenant])[0][0]
    owner_page.goto(f"/empresas/{tenant}/clientes/{customer}")
    assert owner_page.get_by_role("heading", name="Quem consultou").is_visible()
    # a médica abriu a ficha ao cadastrar; a dona, agora responsável, abriu depois
    seen = backend.sql("select user_id, custody from public.customer_accesses where tenant_id = %s "
                       "and customer_id = %s order by at", [tenant, customer])
    assert [str(user) for user, _ in seen] == [str(world["ids"][doctor_email]), str(owner)]
    assert [custody for _, custody in seen] == [False, False]


def test_opening_the_record_leaves_exactly_one_trace_per_window(open_page, backend, world, newcomer):
    page = open_page()
    tenant, owner_email, _ = clinic(backend, world, newcomer)
    signed_in(page, world, owner_email)
    page.goto(f"/empresas/{tenant}/clientes")
    form = page.locator("form", has=page.get_by_role("button", name="Cadastrar"))
    form.get_by_label("Nome", exact=True).fill("Paciente Rastro")
    press(page, form.get_by_role("button", name="Cadastrar"))
    page.get_by_text(SAVED).wait_for()
    for _ in range(3):
        page.reload()
        page.get_by_role("heading", name="Paciente Rastro").wait_for()
    # a janela é de 10 minutos corridos do relógio: se o teste cruzar a virada, são duas marcas, nunca mais
    # de uma por janela e nunca mais de duas no total
    total, windows = backend.sql("select count(*), count(distinct bucket) from public.customer_accesses where tenant_id = %s",
                                 [tenant])[0]
    assert total == windows and total <= 2


def test_the_record_stays_closed_when_the_view_cannot_be_registered(open_page, backend, world, newcomer):
    """Sem o registro da consulta a ficha não abre: abrir sem rastro é o que o registro impede."""
    page = open_page()
    tenant, owner_email, _ = clinic(backend, world, newcomer)
    signed_in(page, world, owner_email)
    page.goto(f"/empresas/{tenant}/clientes")
    form = page.locator("form", has=page.get_by_role("button", name="Cadastrar"))
    form.get_by_label("Nome", exact=True).fill("Paciente Fechado")
    press(page, form.get_by_role("button", name="Cadastrar"))
    page.get_by_text(SAVED).wait_for()
    customer = backend.sql("select id from public.customers where tenant_id = %s", [tenant])[0][0]
    backend.sql("alter table public.customer_accesses add constraint temp_no_trace check (false) not valid")
    try:
        response = page.goto(f"/empresas/{tenant}/clientes/{customer}")
        assert response.status >= 500
        assert not page.get_by_role("heading", name="Dados do cliente").is_visible()
    finally:
        backend.sql("alter table public.customer_accesses drop constraint temp_no_trace")


def test_responsibles_names_and_the_departed_stay_readable(open_page, backend, world, newcomer):
    doctor_page, owner_page, colleague_page = open_page(), open_page(), open_page()
    tenant, owner_email, people = clinic(backend, world, newcomer)
    (doctor_email, doctor_member), (colleague_email, colleague_member) = people["medica"], people["colega"]
    # a médica põe o próprio nome e cadastra um paciente
    signed_in(doctor_page, world, doctor_email)
    doctor_page.goto(f"/empresas/{tenant}/clientes")
    box = doctor_page.locator("form", has=doctor_page.get_by_role("button", name="Salvar")).first
    box.get_by_label("Nome", exact=True).fill("  Dra. Ana  ")
    press(doctor_page, box.get_by_role("button", name="Salvar"))
    doctor_page.get_by_text("Nome atualizado.").wait_for()
    assert backend.sql("select display_name from public.memberships where id = %s", [doctor_member])[0][0] == "Dra. Ana"
    form = doctor_page.locator("form", has=doctor_page.get_by_role("button", name="Cadastrar"))
    form.get_by_label("Nome", exact=True).fill("Paciente Dividido")
    press(doctor_page, form.get_by_role("button", name="Cadastrar"))
    doctor_page.get_by_text(SAVED).wait_for()
    customer = backend.sql("select id from public.customers where tenant_id = %s", [tenant])[0][0]
    # a colega ainda não vê; depois de incluída, vê
    signed_in(colleague_page, world, colleague_email)
    assert colleague_page.goto(f"/empresas/{tenant}/clientes/{customer}").status == 404
    section = doctor_page.locator("section", has=doctor_page.get_by_role("heading", name="Profissionais responsáveis"))
    section.locator("select[name=membership]").select_option(colleague_member)
    press(doctor_page, section.get_by_role("button", name="Incluir"))
    doctor_page.get_by_text(SAVED).wait_for()
    assert colleague_page.goto(f"/empresas/{tenant}/clientes/{customer}").status == 200
    assert doctor_page.get_by_text("Dra. Ana").first.is_visible()
    # com dois responsáveis a médica sai da ficha; o último não pode ser retirado
    section = doctor_page.locator("section", has=doctor_page.get_by_role("heading", name="Profissionais responsáveis"))
    press(doctor_page, section.get_by_role("button", name="Sair desta ficha"))
    assert backend.sql("select count(*) from public.customer_relationships where customer_id = %s", [customer])[0][0] == 1
    colleague_page.reload()
    assert colleague_page.get_by_role("button", name="Sair desta ficha").count() == 0
    assert colleague_page.get_by_role("button", name="Retirar").count() == 0
    # quem saiu da empresa continua com o nome, marcado, na tela da guarda
    owner = world["ids"][owner_email]
    backend.sql("select public.set_membership_status(%s, %s, 'revoked')", [tenant, doctor_member], user=owner)
    backend.sql("select public.set_membership_status(%s, %s, 'revoked')", [tenant, colleague_member], user=owner)
    signed_in(owner_page, world, owner_email)
    owner_page.goto(f"/empresas/{tenant}/clientes/guarda")
    assert owner_page.get_by_text("Paciente Dividido").is_visible()
    options = owner_page.locator("select[name=from] option").all_text_contents()
    assert any("Dra. Ana (saiu)" in text for text in options) or any("(saiu)" in text for text in options)


def test_a_customer_is_transferred_between_professionals_with_history(open_page, backend, world, newcomer):
    doctor_page, colleague_page = open_page(), open_page()
    tenant, _, people = clinic(backend, world, newcomer)
    (doctor_email, doctor_member), (colleague_email, colleague_member) = people["medica"], people["colega"]
    signed_in(doctor_page, world, doctor_email)
    doctor_page.goto(f"/empresas/{tenant}/clientes")
    form = doctor_page.locator("form", has=doctor_page.get_by_role("button", name="Cadastrar"))
    form.get_by_label("Nome", exact=True).fill("Paciente Transferido")
    press(doctor_page, form.get_by_role("button", name="Cadastrar"))
    doctor_page.get_by_text(SAVED).wait_for()
    customer = backend.sql("select id from public.customers where tenant_id = %s", [tenant])[0][0]
    section = doctor_page.locator("section", has=doctor_page.get_by_role("heading", name="Profissionais responsáveis"))
    section.locator("select[name=to]").select_option(colleague_member)
    section.locator("select[name=reason]").select_option("absence")
    section.get_by_label("Observação (opcional)").fill("férias")
    press(doctor_page, section.get_by_role("button", name="Transferir"))
    doctor_page.get_by_text("Cliente transferido.").wait_for()
    assert backend.sql("select membership_id from public.customer_relationships where customer_id = %s", [customer]) == [(uuid.UUID(str(colleague_member)),)]
    assert backend.sql("select reason, note from public.customer_transfers where customer_id = %s", [customer]) == [("absence", "férias")]
    signed_in(colleague_page, world, colleague_email)
    colleague_page.goto(f"/empresas/{tenant}/clientes/{customer}")
    assert colleague_page.get_by_text("Transferências anteriores").is_visible()
    assert colleague_page.locator("li", has_text="· férias").is_visible()


CSV = (
    "Nome;Celular;E-mail;Observação\n"
    "Maria Souza;(11) 91234-5678;maria@exemplo.test;vip\n"
    "João Lima;;;\n"
    "Maria S.;;MARIA@exemplo.test;mesmo e-mail\n"  # repetida na planilha
    ";11 90000-0000;;sem nome\n"  # com problema
    "Ana Dias;1.19123E+10;;Excel estragou\n"  # com problema
    "Rui;11 95555-1111;rui@exemplo.test;\n"
)


def upload(page, content, name="clientes.csv"):
    page.locator("input[type=file]").set_input_files({"name": name, "mimeType": "text/csv", "buffer": content.encode()})


def test_import_a_spreadsheet_checks_every_row_and_can_be_undone(open_page, backend, world):
    page = open_page()
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    # um cliente já cadastrado: a planilha não o cadastra de novo
    register(page, world, "Rui Antigo", email="rui@exemplo.test")
    page.goto(path(world, "a", "importar"))
    upload(page, CSV)
    page.get_by_text("6 linhas lidas.").wait_for()
    # as colunas foram adivinhadas pelo título, sem modelo
    assert [page.locator("select").nth(i).input_value() for i in range(4)] == ["name", "phone", "email", "skip"]
    # sem conferir as linhas não se importa
    assert page.get_by_role("button", name="Importar 3 clientes").is_disabled()
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Novos: 2").wait_for()
    summary = page.locator("section", has=page.get_by_role("heading", name="3. Veja o que vai acontecer")).inner_text()
    for line in ["Novos: 2", "Já existem (ficam de fora): 1", "Repetidos na planilha (ficam de fora): 1", "Com problema (ficam de fora): 2"]:
        assert line in summary
    assert backend.sql("select count(*) from public.customers where name = 'Maria Souza'")[0][0] == 0  # nada gravado antes de confirmar
    press(page, page.get_by_role("button", name="Importar 2 clientes"))
    page.get_by_role("heading", name="Importação concluída").wait_for()
    tenant = world["accounts"]["a"]["id"]
    imported = sorted(r[0] for r in backend.sql(
        "select name from public.customers where tenant_id = %s and import_id is not null", [tenant]))
    assert imported == ["João Lima", "Maria Souza"]
    assert [r[0] for r in rows_of(backend, world)].count("Rui Antigo") == 1
    assert "Rui" not in [r[0] for r in rows_of(backend, world)]  # o Rui da planilha já existia
    assert backend.sql("select rows_total, rows_skipped from public.customer_imports where tenant_id = %s "
                       "order by at limit 1", [tenant])[0] == (6, 4)
    # a mesma planilha de novo: ninguém novo entra
    page.goto(path(world, "a", "importar"))
    upload(page, CSV)
    page.get_by_text("6 linhas lidas.").wait_for()
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Novos: 0").wait_for()
    assert page.get_by_role("button", name="Importar 0 clientes").is_disabled()
    # desfaz a primeira importação: o que entrou sai; o cadastro antigo fica
    page.goto(path(world, "a", "importar"))
    assert page.get_by_text("2 cadastrados, 4 de fora").is_visible()
    page.goto(path(world, "a", "importar"))
    upload(page, "Nome\nCarla Nova\n")
    page.get_by_text("1 linhas lidas.").wait_for()
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Novos: 1").wait_for()
    press(page, page.get_by_role("button", name="Importar 1 clientes"))
    page.get_by_role("button", name="Desfazer esta importação").click()
    page.get_by_text("Importação desfeita: 1 removidos").wait_for()
    assert "Carla Nova" not in [r[0] for r in rows_of(backend, world)]


def test_import_origin_needs_system_and_recognizes_by_code(open_page, backend, world):
    page = open_page()
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    tenant = world["accounts"]["a"]["id"]
    page.goto(path(world, "a", "importar"))
    upload(page, "Código;Nome\nA-1;Marta Antiga\n")
    page.get_by_text("1 linhas lidas.").wait_for()
    assert page.locator("select").nth(0).input_value() == "code"
    # com coluna de código, sem dizer de que sistema vem, não se confere nem se importa
    page.get_by_text("Informe o sistema de origem para guardar o código dos clientes.").wait_for()
    assert page.get_by_role("button", name="Conferir todas as linhas").is_disabled()
    page.get_by_label("Sistema de onde vêm os clientes", exact=False).fill("Sistema Velho")
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Novos: 1").wait_for()
    press(page, page.get_by_role("button", name="Importar 1 clientes"))
    page.get_by_role("heading", name="Importação concluída").wait_for()
    row = backend.sql("select id::text, source_system, source_code from public.customers "
                      "where tenant_id = %s and name = 'Marta Antiga'", [tenant])[0]
    assert row[1:] == ("Sistema Velho", "A-1")
    # a ficha mostra de onde o cadastro veio
    page.goto(path(world, "a", row[0]))
    page.get_by_text("Origem do cadastro: Sistema Velho, código A-1.").wait_for()
    # a mesma exportação reimportada, com nome e telefone mudados: reconhece pelo código e não duplica
    page.goto(path(world, "a", "importar"))
    upload(page, "Código;Nome;Telefone\nA-1;Marta Mudou o Nome;11 95555-0000\n")
    page.get_by_text("1 linhas lidas.").wait_for()
    page.get_by_label("Sistema de onde vêm os clientes", exact=False).fill("sistema velho")
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Novos: 0").wait_for()
    summary = page.locator("section", has=page.get_by_role("heading", name="3. Veja o que vai acontecer")).inner_text()
    assert "Reconhecidos pelo código do sistema anterior (ficam de fora): 1" in summary
    assert backend.sql("select count(*) from public.customers where tenant_id = %s and name = 'Marta Mudou o Nome'", [tenant])[0][0] == 0


def rows_of(backend, world):
    return backend.sql("select name from public.customers where tenant_id = %s", [world["accounts"]["a"]["id"]])


def test_import_can_complete_empty_fields_of_existing_customers_and_undo_it(open_page, backend, world):
    page = open_page()
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    register(page, world, "Teo Completo", email="teo@exemplo.test")
    tenant = world["accounts"]["a"]["id"]
    page.goto(path(world, "a", "importar"))
    upload(page, "Nome,Telefone,E-mail\nTeo C.,11 95555-1111,teo@exemplo.test\n")
    page.get_by_text("1 linhas lidas.").wait_for()
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Já existem (ficam de fora): 1").wait_for()
    assert page.get_by_role("button", name="Importar 0 clientes").is_disabled()
    # sem marcar a opção, uma importação com gente nova não completa ninguém
    page.goto(path(world, "a", "importar"))
    upload(page, "Nome,Telefone,E-mail\nTeo C.,11 95555-1111,teo@exemplo.test\nPessoa Nova,,\n")
    page.get_by_text("2 linhas lidas.").wait_for()
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Novos: 1").wait_for()
    press(page, page.get_by_role("button", name="Importar 1 clientes"))
    page.get_by_role("heading", name="Importação concluída").wait_for()
    assert backend.sql("select phone from public.customers where tenant_id = %s and name = 'Teo Completo'", [tenant])[0][0] is None
    page.goto(path(world, "a", "importar"))
    upload(page, "Nome,Telefone,E-mail\nTeo C.,11 95555-1111,teo@exemplo.test\n")
    page.get_by_text("1 linhas lidas.").wait_for()
    page.get_by_role("button", name="Conferir todas as linhas").click()
    page.get_by_text("Já existem (ficam de fora): 1").wait_for()
    page.get_by_label("Completar telefone e e-mail vazios de quem já existe", exact=False).check()
    press(page, page.get_by_role("button", name="Importar 1 clientes"))
    page.get_by_text("1 cadastros existentes foram completados.").wait_for()
    assert backend.sql("select phone, email from public.customers where tenant_id = %s and name = 'Teo Completo'", [tenant])[0] == (
        "11 95555-1111", "teo@exemplo.test")
    page.get_by_role("button", name="Desfazer esta importação").click()
    page.get_by_text("Importação desfeita").wait_for()
    assert backend.sql("select phone, email from public.customers where tenant_id = %s and name = 'Teo Completo'", [tenant])[0] == (
        None, "teo@exemplo.test")


def test_the_owner_names_the_team_and_the_screens_follow(open_page, backend, world, newcomer):
    owner_page, colleague_page = open_page(), open_page()
    tenant, owner_email, people = clinic(backend, world, newcomer)
    signed_in(owner_page, world, owner_email)
    owner_page.goto(f"/empresas/{tenant}/clientes/guarda")
    assert owner_page.get_by_role("heading", name="Carteira por profissional").is_visible()
    form = owner_page.locator("form", has=owner_page.get_by_role("button", name="Salvar nome"))
    form.locator("select[name=term]").select_option("seller")
    press(owner_page, form.get_by_role("button", name="Salvar nome"))
    owner_page.get_by_role("heading", name="Carteira por vendedor").wait_for()
    assert owner_page.get_by_role("heading", name="Clientes sem vendedor").is_visible()
    assert owner_page.get_by_role("heading", name="Carteira por profissional").count() == 0
    assert backend.sql("select team_term from public.tenants where id = %s", [tenant])[0][0] == "seller"
    # a ficha também fala do mesmo jeito
    owner_page.goto(f"/empresas/{tenant}/clientes")
    register_form = owner_page.locator("form", has=owner_page.get_by_role("button", name="Cadastrar"))
    register_form.get_by_label("Nome", exact=True).fill("Cliente da Loja")
    press(owner_page, register_form.get_by_role("button", name="Cadastrar"))
    owner_page.get_by_text(SAVED).wait_for()
    customer_id = str(backend.sql("select id from public.customers where tenant_id = %s and name = 'Cliente da Loja'", [tenant])[0][0])
    owner_page.goto(f"/empresas/{tenant}/clientes/{customer_id}")
    assert owner_page.get_by_role("heading", name="Vendedores responsáveis").is_visible()


def test_only_who_may_import_sees_the_import_screen(open_page, backend, world, newcomer):
    page, colleague = open_page(), open_page()
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    page.goto(path(world, "a"))
    assert page.get_by_role("link", name="Importar planilha").is_visible()
    # quem atende clientes mas não importa não vê o link e recebe 404
    tenant, _, people = clinic(backend, world, newcomer)
    signed_in(colleague, world, people["colega"][0])
    colleague.goto(f"/empresas/{tenant}/clientes")
    assert colleague.get_by_role("heading", name="Clientes").is_visible()
    assert colleague.get_by_role("link", name="Importar planilha").count() == 0
    assert colleague.goto(f"/empresas/{tenant}/clientes/importar").status == 404
