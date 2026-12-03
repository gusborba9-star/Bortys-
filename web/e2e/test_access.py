"""Convite, aceite e revogação de ponta a ponta, com duas empresas, e os ataques contra as telas."""
import re
import urllib.parse
import uuid

import pytest

from test_app import COOKIE, fetch, signed_in

REFUSED = "Este convite não vale para esta conta"
NOT_MANAGER = "Você não administra os acessos desta conta"
STORED = "sessionStorage.getItem('bortys-convite')"


@pytest.fixture(scope="session")
def roles(backend, world):
    """Um papel só de leitura em cada empresa."""
    found = {}
    for key, owner in [("a", "dona-a"), ("b", "dono-b")]:
        found[key] = str(backend.sql("select public.save_role(%s, 'leitor', 'Leitor', array['customers.read'])",
                                     [world["accounts"][key]["id"]], user=world["ids"][owner])[0][0])
    return found


@pytest.fixture
def newcomer(backend, world):
    """Uma pessoa com conta e nenhum vínculo."""
    def make(label="nova"):
        email = f"{label}-{uuid.uuid4().hex[:10]}@exemplo.test"
        world["people"][email] = email
        world["ids"][email] = backend.create_user(email)
        return email
    return make


@pytest.fixture
def open_page(browser, app):
    contexts = []

    def make(scripts=True):
        context = browser.new_context(base_url=app, java_script_enabled=scripts)
        contexts.append(context)
        page = context.new_page()
        page.problems, page.addresses = [], []
        page.on("pageerror", lambda error: page.problems.append(str(error)))
        page.on("console", lambda message: page.problems.append(message.text)
                if "Content Security Policy" in message.text else None)
        # o que sai do navegador para o servidor: o fragmento nunca vai junto
        page.on("request", lambda request: page.addresses.append(urllib.parse.urldefrag(request.url)[0]))
        return page

    yield make
    for context in contexts:
        context.close()


def access_path(world, key):
    return f"/empresas/{world['accounts'][key]['id']}/acessos"


def memberships(backend, world, key):
    return sorted((str(i), str(u), s) for i, u, s in backend.sql(
        "select id, user_id, status from public.memberships where tenant_id = %s", [world["accounts"][key]["id"]]))


def person(page, email):
    return page.get_by_role("region", name=email)


def fill_invite(page, email, role="Leitor"):
    page.get_by_label("E-mail da pessoa").fill(email)
    page.get_by_role("region", name="Convidar pessoa").get_by_label("Papel").select_option(label=role)
    page.get_by_role("button", name="Criar convite").click()


def invite(page, world, key, email):
    """Com a pessoa que administra já logada nesta página: devolve o link mostrado."""
    page.goto("/")
    section = page.get_by_role("region", name=world["accounts"][key]["name"])
    section.get_by_role("link", name="Gerir acessos").click()
    page.get_by_role("heading", name="Convidar pessoa").wait_for()
    fill_invite(page, email)
    field = page.get_by_label("Link do convite")
    field.wait_for()
    page.wait_for_function("() => document.querySelector('input[readonly]').value.startsWith('http')")
    return field.input_value()


def accept(page, company):
    page.get_by_role("button", name="Ver convite").click()
    page.get_by_role("heading", name=company).wait_for()
    page.get_by_role("button", name="Aceitar convite").click()
    page.get_by_text("Convite aceito").wait_for()


def home(page):
    page.goto("/")
    page.get_by_role("button", name="Sair").wait_for()
    return page.locator("main").inner_text()


def revoke(page, world, key, email):
    page.goto(access_path(world, key))
    card = person(page, email)
    confirm = card.get_by_role("button", name="Confirmar: revogar acesso")
    assert not confirm.is_visible(), "revogar precisa de um segundo toque"
    card.get_by_text("Revogar acesso", exact=True).click()
    confirm.click()
    page.get_by_text("Acesso atualizado.").wait_for()


# ───────── fluxo ponta a ponta com duas empresas ─────────

def test_invite_accept_and_revoke_with_two_companies(open_page, app, world, roles, newcomer):
    a, b = world["accounts"]["a"]["name"], world["accounts"]["b"]["name"]
    email = newcomer()
    owner_a, owner_b, guest = open_page(), open_page(), open_page()
    signed_in(owner_a, world, "dona-a")
    link = invite(owner_a, world, "a", email)
    assert re.fullmatch(re.escape(app) + r"/convite#[0-9a-f]{64}", link), link
    token = link.split("#")[1]
    assert "Convite pendente" in person(owner_a, email).inner_text()
    owner_a.reload()
    assert token not in owner_a.content(), "o código só aparece uma vez"

    guest.goto(link)
    guest.get_by_role("link", name="Entrar").wait_for()
    assert guest.url == app + "/convite", "o código sai da barra de endereço"
    guest.get_by_role("link", name="Entrar").click()
    guest.get_by_label("E-mail").fill(email)
    guest.get_by_label("Senha").fill(world["password"])
    guest.get_by_role("button", name="Entrar").click()
    guest.get_by_role("button", name="Ver convite").wait_for()
    assert guest.get_by_label("Código ou link do convite").input_value() == token
    accept(guest, a)
    assert guest.evaluate(STORED) is None, "código usado não fica no navegador"
    text = home(guest)
    assert a in text and b not in guest.content() and "Gerir acessos" not in text

    signed_in(owner_b, world, "dono-b")
    guest.goto(invite(owner_b, world, "b", email))
    guest.get_by_role("button", name="Ver convite").wait_for()
    accept(guest, b)
    text = home(guest)
    assert a in text and b in text

    revoke(owner_a, world, "a", email)
    assert person(owner_a, email).count() == 0
    text = home(guest)
    assert a not in guest.content() and b in text, "a revogação vale na página seguinte e só na empresa dela"

    # o código usado não serve de novo
    guest.goto("/convite")
    guest.get_by_label("Código ou link do convite").fill(token)
    guest.get_by_role("button", name="Ver convite").click()
    guest.get_by_text(REFUSED).wait_for()
    for page in (owner_a, owner_b, guest):
        assert not any(token in address for address in page.addresses), "o código foi num endereço"
        assert page.problems == []


def test_wrong_account_is_refused_and_can_be_switched(open_page, app, world, roles, newcomer):
    invited, other = newcomer("certa"), newcomer("outra")
    owner, guest = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    link = invite(owner, world, "a", invited)

    guest.goto("/login")
    guest.get_by_label("E-mail").fill(other)
    guest.get_by_label("Senha").fill(world["password"])
    guest.get_by_role("button", name="Entrar").click()
    guest.get_by_role("button", name="Sair").wait_for()
    guest.goto(link)
    guest.get_by_role("button", name="Ver convite").click()
    guest.get_by_text(REFUSED).wait_for()
    assert world["accounts"]["a"]["name"] not in guest.content()

    guest.get_by_role("button", name="Sair e entrar com outro e-mail").click()
    guest.get_by_label("E-mail").fill(invited)
    guest.get_by_label("Senha").fill(world["password"])
    guest.get_by_role("button", name="Entrar").click()
    guest.get_by_role("button", name="Ver convite").wait_for()
    assert guest.url == app + "/convite"
    accept(guest, world["accounts"]["a"]["name"])


def test_the_flow_works_without_javascript(open_page, world, roles, newcomer):
    email = newcomer("semjs")
    owner, guest = open_page(scripts=False), open_page(scripts=False)
    signed_in(owner, world, "dona-a")
    owner.goto(access_path(world, "a"))
    fill_invite(owner, email)
    owner.get_by_label("Link do convite").wait_for()
    path = owner.get_by_label("Link do convite").input_value()
    assert re.fullmatch(r"/convite#[0-9a-f]{64}", path), path

    signed_in(guest, world, email)
    guest.goto("/convite")
    guest.get_by_label("Código ou link do convite").fill("https://exemplo.invalid" + path)
    accept(guest, world["accounts"]["a"]["name"])
    assert world["accounts"]["a"]["name"] in home(guest)
    revoke(owner, world, "a", email)
    assert world["accounts"]["a"]["name"] not in home(guest)


def test_suspend_reactivate_and_cancel(open_page, backend, world, roles, newcomer):
    company = world["accounts"]["a"]["name"]
    member, pending = newcomer("membro"), newcomer("pendente")
    owner, guest = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    link = invite(owner, world, "a", member)
    signed_in(guest, world, member)
    guest.goto(link)
    accept(guest, company)

    owner.goto(access_path(world, "a"))
    person(owner, member).get_by_role("button", name="Suspender").click()
    owner.get_by_text("Acesso atualizado.").wait_for()
    assert "Suspenso" in person(owner, member).inner_text()
    assert company not in home(guest)
    owner.goto(access_path(world, "a"))
    person(owner, member).get_by_role("button", name="Reativar").click()
    owner.get_by_text("Acesso atualizado.").wait_for()
    assert company in home(guest)

    link = invite(owner, world, "a", pending)
    fill_invite(owner, pending)
    owner.get_by_text("Já existe um convite pendente").wait_for()
    owner.goto(access_path(world, "a"))
    card = person(owner, pending)
    card.get_by_text("Cancelar convite", exact=True).click()
    card.get_by_role("button", name="Confirmar: cancelar convite").click()
    owner.get_by_text("Acesso atualizado.").wait_for()
    cancelled = open_page()
    signed_in(cancelled, world, pending)
    cancelled.goto(link)
    cancelled.get_by_role("button", name="Ver convite").click()
    cancelled.get_by_text(REFUSED).wait_for()


def test_nobody_changes_their_own_access_here(open_page, world, roles):
    owner = open_page()
    signed_in(owner, world, "dona-a")
    owner.goto(access_path(world, "a"))
    card = person(owner, world["people"]["dona-a"])
    assert "É você" in card.inner_text()
    assert card.get_by_role("button").count() == 0 and card.get_by_text("Revogar acesso").count() == 0
    assert card.get_by_text("Mudar papéis").count() == 0


def test_each_access_page_lists_only_its_company(open_page, backend, world, roles, newcomer):
    """Quem administra as duas empresas não vê as pessoas de uma na tela da outra."""
    both, only_b = newcomer("duas"), newcomer("so-b")
    for key, owner in [("a", "dona-a"), ("b", "dono-b")]:
        tenant, by = world["accounts"][key]["id"], world["ids"][owner]
        member = backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][both]], user=by)[0][0]
        role = backend.sql("select id from public.roles where tenant_id = %s and is_owner", [tenant])[0][0]
        backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, role], user=by)
        backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][both])
    tenant, by = world["accounts"]["b"]["id"], world["ids"]["dono-b"]
    other = str(backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][only_b]], user=by)[0][0])
    page = open_page()
    signed_in(page, world, both)
    page.goto(access_path(world, "b"))
    assert other[:8] in page.content()
    page.goto(access_path(world, "a"))
    assert other[:8] not in page.content()
    rows = backend.sql("""select count(*) from public.memberships where tenant_id = %s and status <> 'revoked'""",
                       [world["accounts"]["a"]["id"]])[0][0]
    assert page.locator("main section.card").count() == rows + 2  # mais os formulários de convite e de convite de contador


# ───────── o que não pode ─────────

def test_who_does_not_manage_sees_no_people(open_page, backend, world, roles, newcomer):
    email = newcomer("leitora")
    tenant, by = world["accounts"]["a"]["id"], world["ids"]["dona-a"]
    member = backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][email]], user=by)[0][0]
    backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, roles["a"]], user=by)
    backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][email])
    page = open_page()
    signed_in(page, world, email)
    assert "Gerir acessos" not in home(page)
    page.goto(access_path(world, "a"))
    text = page.locator("main").inner_text()
    assert NOT_MANAGER in text and "Convidar pessoa" not in text
    assert world["people"]["dona-a"] not in page.content()


def test_foreign_and_unknown_accounts_answer_the_same(open_page, world, roles):
    page = open_page()
    signed_in(page, world, "dono-b")
    for path in [access_path(world, "a"), f"/empresas/{uuid.uuid4()}/acessos", "/empresas/1/acessos",
                 "/empresas/'%20or%201=1/acessos"]:
        response = page.goto(path)
        assert response.status == 404, path
        content = page.content()
        assert world["accounts"]["a"]["name"] not in content and world["people"]["dona-a"] not in content


def test_text_from_the_address_and_from_the_database_is_not_markup(open_page, backend, world, roles, newcomer):
    page = open_page()
    dialogs = []
    page.on("dialog", lambda dialog: (dialogs.append(dialog.message), dialog.dismiss()))
    hostile = '<img src=x onerror="alert(1)">'
    backend.sql("select public.save_role(%s, 'hostil', %s, array['customers.read'])",
                [world["accounts"]["a"]["id"], hostile], user=world["ids"]["dona-a"])
    signed_in(page, world, "dona-a")
    for notice in ["%3Cscript%3Ealert(1)%3C/script%3E", "__proto__", "constructor", "feito&aviso=dono"]:
        page.goto(access_path(world, "a") + "?aviso=" + notice)
        page.get_by_role("heading", name="Convidar pessoa").wait_for()
        assert page.locator("main [role=status]").count() == 0, notice
    assert page.get_by_role("region", name="Convidar pessoa").get_by_label("Papel").locator("option", has_text=hostile).count() == 1
    assert page.locator("main img").count() == 0 and dialogs == [] and page.problems == []


def captured(page, click):
    """O envio de um formulário, interceptado antes de sair."""
    found = {}

    def keep(route, request):
        if request.method == "POST":
            found.update(url=request.url, headers=request.all_headers(), body=request.post_data_buffer)
            route.abort()
        else:
            route.continue_()

    page.route("**/*", keep)
    click()
    for _ in range(100):
        if found:
            break
        page.wait_for_timeout(100)
    page.unroute("**/*")
    assert found
    headers = {k: v for k, v in found["headers"].items()
               if not k.startswith(":") and k not in ("content-length", "origin", "referer", "host", "cookie",
                                                     "accept-encoding")}
    return urllib.parse.urlsplit(found["url"]).path, headers, found["body"]


def cookie_of(open_page, world, who):
    page = open_page()
    signed_in(page, world, who)
    return "; ".join(f"{c['name']}={c['value']}" for c in page.context.cookies())


@pytest.mark.parametrize("scripts", [True, False])
@pytest.mark.parametrize("form", ["invite", "revoke"])
def test_replayed_management_forms_obey_who_is_sending(open_page, app, backend, world, roles, newcomer, scripts,
                                                       form):
    victim, target = newcomer("alvo"), newcomer("forjada")
    tenant, by = world["accounts"]["a"]["id"], world["ids"]["dona-a"]
    member = backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][victim]], user=by)[0][0]
    backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, roles["a"]], user=by)
    backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][victim])
    owner = open_page(scripts)
    signed_in(owner, world, "dona-a")
    owner.goto(access_path(world, "a"))
    if form == "invite":
        owner.get_by_label("E-mail da pessoa").fill(target)
        owner.get_by_role("region", name="Convidar pessoa").get_by_label("Papel").select_option(label="Leitor")
        click = owner.get_by_role("button", name="Criar convite").click
    else:
        card = owner.get_by_role("region", name=re.compile(str(member)[:8]))
        card.get_by_text("Revogar acesso", exact=True).click()
        click = card.get_by_role("button", name="Confirmar: revogar acesso").click
    path, headers, body = captured(owner, click)
    assert path == access_path(world, "a")
    outsiders = [cookie_of(open_page, world, "dono-b"), cookie_of(open_page, world, victim)]
    before = memberships(backend, world, "a")

    for target_path in [path, "/", "/convite", "/login"]:
        # sem sessão e com sessão de quem não pode
        for cookie in [None, *outsiders]:
            extra = {"cookie": cookie} if cookie else {}
            fetch(app + target_path, {**headers, "origin": app, **extra}, body)
            assert memberships(backend, world, "a") == before, (target_path, bool(cookie))
    owner_cookie = "; ".join(f"{c['name']}={c['value']}" for c in owner.context.cookies())
    for origin in ["https://exemplo.invalid", "null"]:
        status, _, _ = fetch(app + path, {**headers, "origin": origin, "cookie": owner_cookie}, body)
        assert status >= 400 and memberships(backend, world, "a") == before, origin
    # controle: o mesmo envio, de quem pode, vale
    fetch(app + path, {**headers, "origin": app, "cookie": owner_cookie}, body)
    assert memberships(backend, world, "a") != before


def test_signed_out_posts_to_the_invitation_page_stop_at_the_door(app):
    for headers in [{"content-type": "text/plain"}, {"content-type": "text/plain", "next-action": "0" * 40}]:
        status, answer, _ = fetch(app + "/convite", {**headers, "origin": app}, b"x")
        assert status == 303 and "/login" in answer["location"], status


def test_the_invitation_page_is_read_only_for_strangers(app, world):
    status, headers, body = fetch(app + "/convite")
    assert status == 200 and headers["cache-control"] == "private, no-store"
    for account in world["accounts"].values():
        assert account["name"] not in body and account["id"] not in body
    for path in ["/convite/x", "/CONVITE", "/empresas", f"/empresas/{world['accounts']['a']['id']}/acessos"]:
        assert fetch(app + path)[0] in (303, 308), path


def test_the_public_key_alone_calls_no_access_function(backend, world):
    tenant = world["accounts"]["a"]["id"]
    for function, arguments in [
        ("invitation_directory", {"p_tenant": tenant}),
        ("invitation_preview", {"p_token": "0" * 64}),
        ("accept_invitation_link", {"p_token": "0" * 64}),
        ("create_invitation", {"p_tenant": tenant, "p_email": "x@exemplo.test", "p_role": tenant}),
        ("set_membership_status", {"p_tenant": tenant, "p_membership": tenant, "p_status": "revoked"}),
        ("save_role", {"p_tenant": tenant, "p_key": "x", "p_name": "x", "p_permissions": []}),
        ("assign_role", {"p_tenant": tenant, "p_membership": tenant, "p_role": tenant}),
        ("unassign_role", {"p_tenant": tenant, "p_assignment": tenant}),
    ]:
        status, body = backend.api(f"/rest/v1/rpc/{function}", arguments)
        assert status in (401, 403, 404), (function, status, body)
        assert COOKIE not in str(body)
