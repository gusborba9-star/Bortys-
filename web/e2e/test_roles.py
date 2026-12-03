"""Tela de papéis e troca de papéis, com duas empresas, e os ataques contra elas."""
import re
import uuid

import pytest

from test_access import (NOT_MANAGER, access_path, accept, captured, cookie_of, home, invite, memberships,  # noqa: F401
                         newcomer, open_page, person, roles)
from test_app import fetch, signed_in

DENIED = "Seu acesso não permite: você só concede o que tem"
SAVED = "Papel salvo."
CHANGED = "Acesso atualizado."


def roles_path(world, key):
    return access_path(world, key) + "/papeis"


def snapshot(backend, world, key):
    """Papéis, o que liberam e quem os tem."""
    tenant = world["accounts"][key]["id"]
    return (
        sorted(map(str, backend.sql("select id, key, name from public.roles where tenant_id = %s", [tenant]))),
        sorted(map(str, backend.sql(
            "select role_id, permission_code from public.role_permissions where tenant_id = %s", [tenant]))),
        sorted(map(str, backend.sql(
            "select membership_id, role_id, unit_id from public.role_assignments where tenant_id = %s", [tenant]))),
    )


def granted(backend, world, key, name):
    return {code for code, in backend.sql(
        """select p.permission_code from public.roles r join public.role_permissions p
           on p.tenant_id = r.tenant_id and p.role_id = r.id where r.tenant_id = %s and r.name = %s""",
        [world["accounts"][key]["id"], name])}


def description(backend, code):
    return backend.sql("select description from public.permissions where code = %s", [code])[0][0]


def make_role(backend, world, key, name, codes):
    tenant = world["accounts"][key]["id"]
    owner = world["ids"]["dona-a" if key == "a" else "dono-b"]
    return str(backend.sql("select public.save_role(%s, %s, %s, %s::text[])",
                           [tenant, "t_" + uuid.uuid4().hex, name, codes], user=owner)[0][0])


def member_with(backend, world, newcomer, codes, label="gestora"):
    """Uma pessoa ativa na empresa A com um papel só dela."""
    email = newcomer(label)
    tenant, by = world["accounts"]["a"]["id"], world["ids"]["dona-a"]
    name = f"Papel de {email.split('@')[0]}"
    role = make_role(backend, world, "a", name, codes)
    member = str(backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][email]], user=by)[0][0])
    backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, role], user=by)
    backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][email])
    return email, member, role, name


def card(page, name):
    return page.get_by_role("region", name=name, exact=True)


def create(page, backend, name, codes):
    form = card(page, "Criar papel")
    form.get_by_label("Nome do papel").fill(name)
    for code in codes:
        form.get_by_label(description(backend, code), exact=True).check()
    form.get_by_role("button", name="Criar papel").click()


def open_editor(page, name):
    card(page, name).get_by_text("Editar", exact=True).click()
    return card(page, name)


def member_card(page, backend, member):
    """O cartão de quem entrou por identificador não tem e-mail: o nome leva o começo do vínculo."""
    return page.get_by_role("region", name=re.compile(str(member)[:8]))


def give(page, region, role, unit=None):
    region.get_by_text("Mudar papéis", exact=True).click()
    region.get_by_label("Papel a dar").select_option(label=role)
    if unit:
        region.get_by_label("Vale em").select_option(label=unit)
    region.get_by_role("button", name="Dar papel").click()


# ───────── fluxo ponta a ponta ─────────

@pytest.mark.parametrize("scripts", [True, False])
def test_create_invite_change_and_remove_a_role(open_page, backend, world, roles, newcomer, scripts):
    suffix = uuid.uuid4().hex[:6]
    attendant, managers = f"Atendente {suffix}", f"Gerente {suffix}"
    email = newcomer("equipe")
    owner, guest = open_page(scripts), open_page(scripts)
    signed_in(owner, world, "dona-a")
    owner.goto(access_path(world, "a"))
    owner.get_by_role("link", name="Papéis e o que cada um libera").click()
    owner.get_by_role("heading", name="Criar papel").wait_for()
    create(owner, backend, attendant, ["customers.read", "requests.write"])
    owner.get_by_text(SAVED).wait_for()
    assert granted(backend, world, "a", attendant) == {"customers.read", "requests.write"}
    # cada ação parte da página sem aviso: o aviso anterior não serve de prova da seguinte
    owner.goto(roles_path(world, "a"))
    create(owner, backend, managers, ["access.manage"])
    owner.get_by_text(SAVED).wait_for()

    owner.goto(roles_path(world, "a"))
    editor = open_editor(owner, attendant)
    assert editor.get_by_label(description(backend, "requests.write"), exact=True).is_checked()
    editor.get_by_label(description(backend, "requests.write"), exact=True).uncheck()
    editor.get_by_label(description(backend, "quotes.read"), exact=True).check()
    editor.get_by_label("Nome do papel").fill(attendant + " II")
    editor.get_by_role("button", name="Salvar papel").click()
    owner.get_by_text(SAVED).wait_for()
    attendant += " II"
    assert granted(backend, world, "a", attendant) == {"customers.read", "quotes.read"}

    owner.goto(access_path(world, "a"))
    owner.get_by_label("E-mail da pessoa").fill(email)
    owner.get_by_role("region", name="Convidar pessoa").get_by_label("Papel").select_option(label=attendant)
    owner.get_by_role("button", name="Criar convite").click()
    link = owner.get_by_label("Link do convite")
    link.wait_for()
    token = link.input_value().split("#")[1]
    # convite pendente muda cancelando e convidando de novo
    owner.goto(access_path(world, "a"))
    assert person(owner, email).get_by_text("Cancelar convite", exact=True).count() == 1
    assert person(owner, email).get_by_text("Mudar papéis").count() == 0
    signed_in(guest, world, email)
    guest.goto("/convite")
    guest.get_by_label("Código ou link do convite").fill(token)
    accept(guest, world["accounts"]["a"]["name"])
    assert "Gerir acessos" not in home(guest)

    owner.goto(access_path(world, "a"))
    give(owner, person(owner, email), managers)
    owner.get_by_text(CHANGED).wait_for()
    assert "Gerir acessos" in home(guest)
    guest.goto(roles_path(world, "a"))
    guest.get_by_role("heading", name="Criar papel").wait_for()

    owner.goto(access_path(world, "a"))
    region = person(owner, email)
    region.get_by_text("Mudar papéis", exact=True).click()
    region.get_by_role("button", name=f"Retirar {managers} · todas as unidades").click()
    owner.get_by_text(CHANGED).wait_for()
    assert "Gerir acessos" not in home(guest)
    guest.goto(roles_path(world, "a"))
    assert NOT_MANAGER in guest.locator("main").inner_text()

    owner.goto(access_path(world, "a"))
    give(owner, person(owner, email), managers, "Filial A")
    owner.get_by_text(CHANGED).wait_for()
    assert f"{managers} · Filial A" in person(owner, email).inner_text()
    # poder de uma unidade só não abre a administração da empresa
    assert "Gerir acessos" not in home(guest)
    owner.goto(access_path(world, "a"))
    give(owner, person(owner, email), managers, "Filial A")
    owner.get_by_text("A pessoa já tem este papel nesse lugar.").wait_for()
    assert owner.problems == [] and guest.problems == []


def test_roles_of_one_company_never_show_in_the_other(open_page, backend, world, roles, newcomer):
    """Quem administra as duas empresas não vê os papéis de uma na tela da outra."""
    both = newcomer("nas-duas")
    for key, owner in [("a", "dona-a"), ("b", "dono-b")]:
        tenant, by = world["accounts"][key]["id"], world["ids"][owner]
        member = backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][both]], user=by)[0][0]
        top = backend.sql("select id from public.roles where tenant_id = %s and is_owner", [tenant])[0][0]
        backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, top], user=by)
        backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][both])
    only_b = f"Só da B {uuid.uuid4().hex[:6]}"
    make_role(backend, world, "b", only_b, ["finance.read"])
    page = open_page()
    signed_in(page, world, both)
    page.goto(roles_path(world, "b"))
    assert card(page, only_b).count() == 1
    for path in [roles_path(world, "a"), access_path(world, "a")]:
        page.goto(path)
        page.locator("main section.card").first.wait_for()
        assert only_b not in page.content()


# ───────── o que não pode ─────────

def test_creating_never_overwrites_a_role(open_page, backend, world, roles):
    name = f"Caixa Único {uuid.uuid4().hex[:6]}"
    make_role(backend, world, "a", name, ["finance.read"])
    page = open_page()
    signed_in(page, world, "dona-a")
    before = snapshot(backend, world, "a")
    for attempt in [name, name.upper(), name.replace("Ú", "U"), f"  {name}  ", "Proprietario", "PROPRIETÁRIO"]:
        page.goto(roles_path(world, "a"))
        create(page, backend, attempt, ["customers.write"])
        page.get_by_text("Já existe um papel com este nome.").wait_for()
        assert snapshot(backend, world, "a") == before, attempt
    page.goto(roles_path(world, "a"))
    create(page, backend, "Proprie​tário", ["customers.write"])
    page.get_by_text("Confira o nome e as permissões.").wait_for()
    assert snapshot(backend, world, "a") == before
    # renomear um papel para o nome de outro também não vale
    page.goto(roles_path(world, "a"))
    editor = open_editor(page, "Leitor")
    editor.get_by_label("Nome do papel").fill(name.lower())
    editor.get_by_role("button", name="Salvar papel").click()
    page.get_by_text("Já existe um papel com este nome.").wait_for()
    assert snapshot(backend, world, "a") == before


def test_the_owner_role_cannot_be_edited(open_page, backend, world, roles):
    page = open_page()
    signed_in(page, world, "dona-a")
    page.goto(roles_path(world, "a"))
    region = card(page, "Proprietário")
    assert "não se altera" in region.inner_text() and region.locator("form").count() == 0
    owner_role = str(backend.sql("select id from public.roles where tenant_id = %s and is_owner",
                                 [world["accounts"]["a"]["id"]])[0][0])
    before = snapshot(backend, world, "a")
    editor = open_editor(page, "Leitor")
    editor.locator("input[name=role]").evaluate("(field, value) => field.value = value", owner_role)
    editor.get_by_label("Nome do papel").fill("Dono rebaixado")
    editor.get_by_role("button", name="Salvar papel").click()
    page.get_by_text(DENIED).wait_for()
    assert snapshot(backend, world, "a") == before


def test_a_limited_manager_cannot_go_beyond_their_own_access(open_page, backend, world, roles, newcomer):
    *_, higher = member_with(backend, world, newcomer, ["finance.write"], "financeiro")
    _, target, *_ = member_with(backend, world, newcomer, ["customers.read"], "alvo")
    email, *_ = member_with(backend, world, newcomer, ["access.manage", "customers.read"])
    page = open_page()
    signed_in(page, world, email)
    before = snapshot(backend, world, "a")

    page.goto(roles_path(world, "a"))
    create(page, backend, f"Tesouraria {uuid.uuid4().hex[:6]}", ["finance.write"])
    page.get_by_text(DENIED).wait_for()
    page.goto(roles_path(world, "a"))
    editor = open_editor(page, higher)
    editor.get_by_label(description(backend, "finance.write"), exact=True).uncheck()
    editor.get_by_role("button", name="Salvar papel").click()
    page.get_by_text(DENIED).wait_for()
    for role in ["Proprietário", higher]:
        page.goto(access_path(world, "a"))
        give(page, member_card(page, backend, target), role)
        page.get_by_text("Seu acesso não permite mudar o desta pessoa.").wait_for()
    page.goto(access_path(world, "a"))
    boss = backend.sql("select id from public.memberships where tenant_id = %s and user_id = %s",
                       [world["accounts"]["a"]["id"], world["ids"]["dona-a"]])[0][0]
    # sobre o proprietário a tela nem oferece o comando; o servidor recusa a mesma coisa nos testes do banco
    owner = member_card(page, backend, boss)
    owner.get_by_text("Só um proprietário altera o acesso de outro proprietário.").wait_for()
    assert owner.get_by_text("Mudar papéis", exact=True).count() == 0
    assert snapshot(backend, world, "a") == before

    # o que está no próprio alcance continua possível
    page.goto(roles_path(world, "a"))
    name = f"Recepção {uuid.uuid4().hex[:6]}"
    create(page, backend, name, ["customers.read"])
    page.get_by_text(SAVED).wait_for()
    assert granted(backend, world, "a", name) == {"customers.read"}


def test_identifiers_from_another_company_change_nothing(open_page, backend, world, roles, newcomer):
    b = world["accounts"]["b"]["id"]
    foreign_role = make_role(backend, world, "b", f"Alheio {uuid.uuid4().hex[:6]}", ["finance.read"])
    foreign_member = str(backend.sql("select id from public.memberships where tenant_id = %s and user_id = %s",
                                     [b, world["ids"]["dono-b"]])[0][0])
    foreign_unit = str(backend.sql("select id from public.units where tenant_id = %s limit 1", [b])[0][0])
    foreign_grant = str(backend.sql("select id from public.role_assignments where tenant_id = %s limit 1", [b])[0][0])
    _, member, *_ = member_with(backend, world, newcomer, ["customers.read"], "forjado")
    page = open_page()
    signed_in(page, world, "dona-a")
    before = snapshot(backend, world, "a"), snapshot(backend, world, "b")

    page.goto(roles_path(world, "a"))
    editor = open_editor(page, "Leitor")
    editor.locator("input[name=role]").evaluate("(field, value) => field.value = value", foreign_role)
    editor.get_by_role("button", name="Salvar papel").click()
    page.get_by_text("Confira o nome e as permissões.").wait_for()

    for field, foreign in [("member", foreign_member), ("role", foreign_role), ("unit", foreign_unit)]:
        page.goto(access_path(world, "a"))
        region = member_card(page, backend, member)
        region.get_by_text("Mudar papéis", exact=True).click()
        swap = "(element, value) => element.value = value"
        if field == "member":
            region.locator("form:has(select[name=role]) input[name=member]").evaluate(swap, foreign)
            region.get_by_label("Papel a dar").select_option(label="Leitor")
        elif field == "role":
            region.locator("select[name=role] option").nth(1).evaluate(swap, foreign)
            region.get_by_label("Papel a dar").select_option(value=foreign)
        else:
            region.locator("select[name=unit] option").nth(1).evaluate(swap, foreign)
            region.get_by_label("Papel a dar").select_option(label="Leitor")
            region.get_by_label("Vale em").select_option(value=foreign)
        region.get_by_role("button", name="Dar papel").click()
        page.locator("main [role=status].error").wait_for()
        assert (snapshot(backend, world, "a"), snapshot(backend, world, "b")) == before, field
    page.goto(access_path(world, "a"))
    region = member_card(page, backend, member)
    region.get_by_text("Mudar papéis", exact=True).click()
    region.locator("input[name=assignment]").first.evaluate("(field, value) => field.value = value", foreign_grant)
    region.get_by_role("button", name=re.compile("^Retirar")).first.click()
    page.locator("main [role=status].error").wait_for()
    assert (snapshot(backend, world, "a"), snapshot(backend, world, "b")) == before


def test_who_does_not_manage_sees_no_roles(open_page, backend, world, roles, newcomer):
    secret = f"Reservado {uuid.uuid4().hex[:6]}"
    make_role(backend, world, "a", secret, ["finance.read"])
    email, *_ = member_with(backend, world, newcomer, ["customers.read"], "curiosa")
    page = open_page()
    signed_in(page, world, email)
    page.goto(roles_path(world, "a"))
    text = page.locator("main").inner_text()
    assert NOT_MANAGER in text and secret not in page.content() and page.locator("main form").count() == 0
    stranger = open_page()
    signed_in(stranger, world, "dono-b")
    for path in [roles_path(world, "a"), f"/empresas/{uuid.uuid4()}/acessos/papeis"]:
        assert stranger.goto(path).status == 404
        assert secret not in stranger.content()


def test_the_roles_address_is_closed_to_strangers(app, world):
    status, headers, _ = fetch(app + roles_path(world, "a"))
    assert status == 303 and "/login" in headers["location"]


def test_role_name_from_the_database_and_notice_from_the_address_are_not_markup(open_page, backend, world, roles):
    hostile = f'"><img src=x onerror="alert(1)">{uuid.uuid4().hex[:4]}'
    make_role(backend, world, "a", hostile, ["customers.read"])
    page = open_page()
    dialogs = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    signed_in(page, world, "dona-a")
    for notice in ["%3Cscript%3Ealert(1)%3C/script%3E", "__proto__", "salvo&aviso=negado"]:
        page.goto(roles_path(world, "a") + "?aviso=" + notice)
        page.get_by_role("heading", name="Criar papel").wait_for()
        assert page.locator("main [role=status]").count() == 0, notice
    assert open_editor(page, hostile).get_by_label("Nome do papel").input_value() == hostile
    assert page.locator("main img").count() == 0 and dialogs == [] and page.problems == []


@pytest.mark.parametrize("scripts", [True, False])
@pytest.mark.parametrize("form", ["save", "give", "take"])
def test_replayed_role_forms_obey_who_is_sending(open_page, app, backend, world, roles, newcomer, scripts, form):
    victim, member, _, held = member_with(backend, world, newcomer, ["customers.read"], "repetida")
    extra = f"Extra {uuid.uuid4().hex[:6]}"
    make_role(backend, world, "a", extra, ["catalog.read"])
    owner = open_page(scripts)
    signed_in(owner, world, "dona-a")
    if form == "save":
        owner.goto(roles_path(world, "a"))
        editor = open_editor(owner, extra)
        editor.get_by_label(description(backend, "stock.read"), exact=True).check()
        click = editor.get_by_role("button", name="Salvar papel").click
    else:
        owner.goto(access_path(world, "a"))
        region = member_card(owner, backend, member)
        region.get_by_text("Mudar papéis", exact=True).click()
        if form == "give":
            region.get_by_label("Papel a dar").select_option(label=extra)
            click = region.get_by_role("button", name="Dar papel").click
        else:
            click = region.get_by_role("button", name=f"Retirar {held} · todas as unidades").click
    path, headers, body = captured(owner, click)
    assert path == (roles_path(world, "a") if form == "save" else access_path(world, "a"))
    outsiders = [cookie_of(open_page, world, "dono-b"), cookie_of(open_page, world, victim)]
    before = snapshot(backend, world, "a")
    for target_path in [path, "/", "/convite", "/login"]:
        for cookie in [None, *outsiders]:
            sender = {"cookie": cookie} if cookie else {}
            fetch(app + target_path, {**headers, "origin": app, **sender}, body)
            assert snapshot(backend, world, "a") == before, (target_path, bool(cookie))
    owner_cookie = "; ".join(f"{c['name']}={c['value']}" for c in owner.context.cookies())
    for origin in ["https://exemplo.invalid", "null"]:
        status, _, _ = fetch(app + path, {**headers, "origin": origin, "cookie": owner_cookie}, body)
        assert status >= 400 and snapshot(backend, world, "a") == before, origin
    fetch(app + path, {**headers, "origin": app, "cookie": owner_cookie}, body)
    assert snapshot(backend, world, "a") != before
    assert len(memberships(backend, world, "a")) > 0


def test_editing_keeps_every_permission_when_the_list_is_long(open_page, backend, world, roles):
    """Mais linhas do que a API entrega de uma vez: salvar não pode apagar o que ficou de fora da primeira parte."""
    tenant = world["accounts"]["b"]["id"]
    codes = [code for code, in backend.sql("select code from public.permissions order by code")]
    names = [f"Largo {index:02d} {uuid.uuid4().hex[:4]}" for index in range(1000 // len(codes) + 3)]
    for name in names:
        make_role(backend, world, "b", name, codes)
    assert backend.sql("select count(*) from public.role_permissions where tenant_id = %s", [tenant])[0][0] > 1000
    last = str(backend.sql("""select r.name from public.roles r join public.role_permissions p
        on p.tenant_id = r.tenant_id and p.role_id = r.id where r.tenant_id = %s and r.name = any(%s)
        order by p.role_id desc, p.permission_code desc limit 1""", [tenant, names])[0][0])
    page = open_page()
    signed_in(page, world, "dono-b")
    page.goto(roles_path(world, "b"))
    open_editor(page, last).get_by_role("button", name="Salvar papel").click()
    page.get_by_text(SAVED).wait_for()
    assert granted(backend, world, "b", last) == set(codes)
