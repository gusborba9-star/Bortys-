"""Painel da empresa e painel da Bortys para módulos, e os ataques contra eles."""
import re
import time
import uuid

import pytest

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import fetch, signed_in
from test_security import activate

SAVED = "Alteração registrada."
ON = "Ativo."
OFF = "Desligado."
NOT_MANAGER = "Você não administra os módulos desta conta"
REASON = "pedido registrado no teste"


def make_module(backend, name=None, offered="general", depends=()):
    """Um módulo só deste teste. O catálogo é global: nomes e chaves não se repetem."""
    key = "t_" + uuid.uuid4().hex[:12]
    name = name or f"Exemplo {key[2:8]}"
    backend.sql("insert into public.modules (key, name) values (%s, %s)", [key, name])
    if offered:
        backend.sql("update public.modules set lifecycle = 'released', rollout = %s where key = %s", [offered, key])
    for dependency in depends:
        backend.sql("insert into public.module_dependencies (module_key, depends_on) values (%s, %s)",
                    [key, dependency["key"]])
    return {"key": key, "name": name}


def entitle(backend, world, company, *modules):
    for module in modules:
        backend.sql("select public.platform_set_entitlement(%s, %s, null, 'preparo do teste')",
                    [world["accounts"][company]["id"], module["key"]], user=world["ids"]["plataforma"], aal="aal2")


def enabled(backend, world, company, module):
    rows = backend.sql("select enabled from public.tenant_modules where tenant_id = %s and module_key = %s",
                       [world["accounts"][company]["id"], module["key"]])
    return rows[0][0] if rows else None


def catalogue_state(backend, module):
    return backend.sql("select lifecycle, rollout, suspended from public.modules where key = %s", [module["key"]])[0]


def everything(backend, module):
    """Tudo que as ações de um painel podem mudar sobre um módulo."""
    key = [module["key"]]
    return (catalogue_state(backend, module),
            sorted(map(str, backend.sql(
                "select tenant_id, enabled from public.tenant_modules where module_key = %s", key))),
            sorted(map(str, backend.sql(
                "select tenant_id, valid_until from public.tenant_entitlements where module_key = %s", key))),
            sorted(map(str, backend.sql(
                "select tenant_id from public.module_allowlist where module_key = %s", key))))


def company_path(world, company):
    return f"/empresas/{world['accounts'][company]['id']}/modulos"


def staff_company_path(world, company):
    return f"/plataforma/empresas/{world['accounts'][company]['id']}"


def card(page, module):
    return page.get_by_role("region", name=module["name"], exact=True)


def folded(page, module, title):
    """Um dos blocos que se abrem dentro do cartão do módulo, já aberto."""
    block = card(page, module).locator("details", has=page.locator("summary", has_text=title))
    block.locator("summary").click()
    return block


def switch_on(page, world, company, module):
    page.goto(company_path(world, company))
    card(page, module).get_by_role("button", name="Ligar").click()
    page.get_by_text(SAVED).wait_for()


@pytest.fixture(scope="module")
def staff_sessions(browser, app, backend):
    """Uma sessão com segundo fator por papel, criada uma vez: o servidor limita tentativas de código."""
    found, users = {}, {}

    def state(role):
        if role not in found:
            email = f"painel-{role}-{uuid.uuid4().hex[:10]}@exemplo.test"
            people = {"people": {role: email}, "ids": {role: backend.create_user(email)},
                      "password": "Senha-sintetica-de-teste-1"}
            backend.sql("insert into public.platform_staff (user_id, role) values (%s, %s)",
                        [people["ids"][role], role])
            context = browser.new_context(base_url=app)
            page = context.new_page()
            signed_in(page, people, role)
            for attempt in range(3):
                try:
                    activate(page)
                    break
                except Exception:  # limite de tentativas do servidor de autenticação real
                    if attempt == 2:
                        raise
                    time.sleep(35)
            found[role] = context.storage_state()
            users[role] = people["ids"][role]
            context.close()
        return found[role]

    state.users = users
    return state


@pytest.fixture
def staff_page(browser, app, staff_sessions):
    contexts = []

    def make(role="owner", scripts=True):
        context = browser.new_context(base_url=app, java_script_enabled=scripts, storage_state=staff_sessions(role))
        contexts.append(context)
        page = context.new_page()
        page.problems = []
        page.on("pageerror", lambda error: page.problems.append(str(error)))
        page.on("console", lambda message: page.problems.append(message.text)
                if "Content Security Policy" in message.text else None)
        return page

    yield make
    for context in contexts:
        context.close()


def cookies(page):
    return "; ".join(f"{c['name']}={c['value']}" for c in page.context.cookies())


# ───────── painel da empresa ─────────

@pytest.mark.parametrize("scripts", [True, False])
def test_a_company_switches_its_example_module_on_and_off(open_page, backend, world, scripts):
    module = make_module(backend)
    entitle(backend, world, "a", module)
    owner_a, owner_b = open_page(scripts), open_page(scripts)
    signed_in(owner_a, world, "dona-a")
    signed_in(owner_b, world, "dono-b")
    owner_a.goto("/")
    owner_a.get_by_role("region", name=world["accounts"]["a"]["name"]).get_by_role("link", name="Módulos").click()
    assert OFF in card(owner_a, module).inner_text()

    switch_on(owner_a, world, "a", module)
    assert ON in card(owner_a, module).inner_text() and enabled(backend, world, "a", module) is True
    # a outra empresa não tem direito, não vê botão e não mudou
    owner_b.goto(company_path(world, "b"))
    other = card(owner_b, module)
    assert "Fora do direito contratado" in other.inner_text()
    assert other.get_by_role("button").count() == 0 and enabled(backend, world, "b", module) is None

    owner_a.goto(company_path(world, "a"))
    off = card(owner_a, module).get_by_role("button", name="Confirmar desligamento")
    assert not off.is_visible(), "desligar precisa de um segundo toque"
    folded(owner_a, module, "Desligar")
    off.click()
    owner_a.get_by_text(SAVED).wait_for()
    assert OFF in card(owner_a, module).inner_text() and enabled(backend, world, "a", module) is False
    switch_on(owner_a, world, "a", module)
    assert enabled(backend, world, "a", module) is True
    assert owner_a.problems == [] and owner_b.problems == []


def test_dependencies_are_shown_instead_of_a_button_that_would_fail(open_page, backend, world):
    base = make_module(backend)
    top = make_module(backend, depends=[base])
    entitle(backend, world, "a", base, top)
    page = open_page()
    signed_in(page, world, "dona-a")
    page.goto(company_path(world, "a"))
    assert f"Ligue antes: {base['name']}" in card(page, top).inner_text()
    assert card(page, top).get_by_role("button").count() == 0
    switch_on(page, world, "a", base)
    switch_on(page, world, "a", top)
    assert f"desligue antes: {top['name']}" in card(page, base).inner_text()
    assert card(page, base).get_by_role("button").count() == 0
    # a Bortys suspende a base: o dependente para e a empresa ainda pode desligá-lo
    backend.sql("update public.modules set suspended = true where key = %s", [base["key"]])
    page.goto(company_path(world, "a"))
    assert "Suspenso pela Bortys" in card(page, base).inner_text()
    assert "Parado" in card(page, top).inner_text()
    assert card(page, top).locator("summary", has_text="Desligar").count() == 1


def test_what_is_not_offered_never_appears_and_names_are_only_text(open_page, backend, world):
    hidden = make_module(backend, offered=None)
    pilot = make_module(backend, offered="allowlist")
    hostile = make_module(backend, name=f"<img src=x onerror=window.__x=1> {uuid.uuid4().hex[:6]}")
    entitle(backend, world, "a", hidden, pilot, hostile)
    page = open_page()
    signed_in(page, world, "dona-a")
    page.goto(company_path(world, "a"))
    card(page, hostile).wait_for()
    content = page.content()
    assert hidden["name"] not in content and hidden["key"] not in content and pilot["name"] not in content
    assert page.evaluate("window.__x") is None and page.locator("main img").count() == 0
    for query in ["aviso=__proto__", "aviso=%3Cscript%3E", "aviso=salvo&aviso=negado"]:
        page.goto(company_path(world, "a") + "?" + query)
        assert page.locator("main [role=status]").count() == 0, query


def test_only_the_module_manager_gets_the_company_panel(open_page, app, backend, world, newcomer):
    tenant, by = world["accounts"]["a"]["id"], world["ids"]["dona-a"]
    email = newcomer("leitora")
    role = backend.sql("select public.save_role(%s, %s, %s, array['customers.read'])",
                       [tenant, "m_" + uuid.uuid4().hex, f"Só leitura {uuid.uuid4().hex[:6]}"], user=by)[0][0]
    member = backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][email]], user=by)[0][0]
    backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, role], user=by)
    backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][email])
    module = make_module(backend)
    entitle(backend, world, "a", module)
    page = open_page()
    signed_in(page, world, email)
    assert "Módulos" not in home(page)
    page.goto(company_path(world, "a"))
    page.get_by_text(NOT_MANAGER).wait_for()
    assert module["name"] not in page.content()
    for who in ["dono-b", "suspensa"]:
        stranger = open_page()
        signed_in(stranger, world, who)
        assert stranger.goto(company_path(world, "a")).status == 404, who
    status, headers, _ = fetch(app + company_path(world, "a"))
    assert status == 303 and "/login" in headers["location"]


@pytest.mark.parametrize("scripts", [True, False])
def test_replayed_company_switch_obeys_who_is_sending(open_page, app, backend, world, newcomer, scripts):
    module = make_module(backend)
    entitle(backend, world, "a", module)
    owner = open_page(scripts)
    signed_in(owner, world, "dona-a")
    owner.goto(company_path(world, "a"))
    path, headers, body = captured(owner, card(owner, module).get_by_role("button", name="Ligar").click)
    assert path == company_path(world, "a")
    outsiders = [cookie_of(open_page, world, "dono-b"), cookie_of(open_page, world, "suspensa"),
                 cookie_of(open_page, world, newcomer("fora"))]
    before = everything(backend, module)
    for target in [path, company_path(world, "b"), "/", "/login", "/convite"]:
        for cookie in [None, *outsiders]:
            sender = {"cookie": cookie} if cookie else {}
            fetch(app + target, {**headers, "origin": app, **sender}, body)
            assert everything(backend, module) == before, (target, bool(cookie))
    mine = cookies(owner)
    for origin in ["https://exemplo.invalid", "null"]:
        status, _, _ = fetch(app + path, {**headers, "origin": origin, "cookie": mine}, body)
        assert status >= 400 and everything(backend, module) == before, origin
    fetch(app + path, {**headers, "origin": app, "cookie": mine}, body)
    assert enabled(backend, world, "a", module) is True


# ───────── painel da Bortys ─────────

@pytest.mark.parametrize("scripts", [True, False])
def test_the_team_releases_a_module_to_one_company(open_page, staff_page, backend, world, scripts):
    module = make_module(backend, offered=None)
    staff = staff_page("owner", scripts)
    owner = open_page(scripts)
    signed_in(owner, world, "dona-a")

    def act(title, button, prepare=None):
        staff.goto(path)
        block = folded(staff, module, title)
        if prepare:
            prepare(block)
        block.get_by_label("Motivo").fill(REASON)
        block.get_by_role("button", name=button).click()
        staff.get_by_text(SAVED).wait_for()

    path = "/plataforma/modulos"
    for label in ["Implementado", "Testado", "Segurança revisada", "Homologado", "Liberado"]:
        act("Avançar etapa", f"Avançar para {label}")
    act("Mudar a oferta", "Salvar oferta",
        lambda block: block.get_by_label("Oferecer a").select_option(label="Só empresas piloto"))
    assert catalogue_state(backend, module) == ("released", "allowlist", False)

    staff.goto("/plataforma")
    staff.get_by_label("Buscar por nome ou identificador").fill(world["accounts"]["a"]["name"])
    staff.get_by_role("button", name="Buscar").click()
    staff.get_by_role("link", name=world["accounts"]["a"]["name"]).click()
    staff.get_by_role("heading", name=world["accounts"]["a"]["name"]).wait_for()
    assert staff.get_by_role("link", name=world["accounts"]["b"]["name"]).count() == 0

    path = staff_company_path(world, "a")
    act("Piloto", "Incluir no piloto")
    act("Direito de uso", "Salvar direito", lambda block: block.get_by_label("Sem término").check())
    act("Ligar pela empresa", "Confirmar ativação")
    assert enabled(backend, world, "a", module) is True
    assert "Direito sem término" in card(staff, module).inner_text()
    owner.goto(company_path(world, "a"))
    assert ON in card(owner, module).inner_text()

    path = "/plataforma/modulos"
    act("Suspender", "Suspender agora")
    owner.goto(company_path(world, "a"))
    assert "Suspenso pela Bortys" in card(owner, module).inner_text()
    act("Retomar", "Retomar módulo")

    path = staff_company_path(world, "a")
    act("Direito de uso", "Salvar direito", lambda block: block.get_by_label("Encerrar agora").check())
    owner.goto(company_path(world, "a"))
    assert "Fora do direito contratado" in card(owner, module).inner_text()
    assert enabled(backend, world, "a", module) is True, "perder o direito não apaga a escolha"
    reasons = backend.sql("select count(*) from public.audit_events where reason = %s and entity_id = %s",
                          [REASON, module["key"]])[0][0]
    assert reasons == 12
    assert staff.problems == [] and owner.problems == []


def test_a_stale_screen_and_a_missing_reason_change_nothing(staff_page, backend, world):
    module = make_module(backend)
    page = staff_page("owner")
    page.goto("/plataforma/modulos")
    block = folded(page, module, "Voltar etapa")
    block.get_by_label("Motivo").fill(REASON)
    # outra pessoa muda o módulo enquanto o formulário está aberto
    backend.sql("update public.modules set lifecycle = 'tested', rollout = 'none' where key = %s", [module["key"]])
    block.get_by_role("button", name="Voltar para Homologado").click()
    page.get_by_text("Outra mudança aconteceu antes").wait_for()
    assert catalogue_state(backend, module) == ("tested", "none", False)

    other = make_module(backend, offered="allowlist")
    page.goto("/plataforma/modulos")
    block = folded(page, other, "Mudar a oferta")
    block.get_by_label("Oferecer a").select_option(label="Toda empresa com direito")
    block.get_by_label("Motivo").fill(REASON)
    backend.sql("update public.modules set rollout = 'none' where key = %s", [other["key"]])
    block.get_by_role("button", name="Salvar oferta").click()
    page.get_by_text("Outra mudança aconteceu antes").wait_for()
    assert catalogue_state(backend, other) == ("released", "none", False)

    for reason in ["    ab    ", "     "]:
        page.goto("/plataforma/modulos")
        block = folded(page, module, "Suspender")
        block.get_by_label("Motivo").fill(reason)
        block.get_by_role("button", name="Suspender agora").click()
        page.get_by_text("Escreva o motivo").wait_for()
        assert catalogue_state(backend, module)[2] is False, repr(reason)


def test_support_reads_and_the_operator_stops_at_the_catalogue(staff_page, backend, world):
    module = make_module(backend)
    support, operator = staff_page("support"), staff_page("operator")
    for page in (support, operator):
        page.goto("/plataforma/modulos")
        card(page, module).wait_for()
        assert card(page, module).locator("details").count() == 0
        assert card(page, module).get_by_role("button").count() == 0
    support.goto(staff_company_path(world, "a"))
    card(support, module).wait_for()
    assert support.locator("main details").count() == 0
    operator.goto(staff_company_path(world, "a"))
    assert card(operator, module).locator("summary", has_text="Direito de uso").count() == 1


def test_the_bortys_panel_has_its_own_door(open_page, staff_page, app, backend, world):
    paths = ["/plataforma", "/plataforma/modulos", staff_company_path(world, "a")]
    for path in paths:
        status, headers, _ = fetch(app + path)
        assert status == 303 and "/login" in headers["location"], path
    owner = open_page()
    signed_in(owner, world, "dona-a")
    assert "Painel da Bortys" not in home(owner)
    for path in paths:
        assert owner.goto(path).status == 404, path
    # da equipe, mas sem o segundo fator nesta sessão
    unconfirmed = open_page()
    signed_in(unconfirmed, world, "plataforma")
    for path in paths:
        unconfirmed.goto(path)
        unconfirmed.get_by_text("pede o segundo fator").wait_for()
        assert re.search(r"/seguranca\?aviso=exigido$", unconfirmed.url)
        assert world["accounts"]["b"]["name"] not in unconfirmed.content()
    staff = staff_page("owner")
    assert staff.goto(f"/plataforma/empresas/{uuid.uuid4()}").status == 404
    assert staff.goto("/plataforma/empresas/nada").status == 404
    for query in ["busca=%25", "busca=_", "depois=%3Cscript%3E", "depois=a&depois=b", "aviso=__proto__"]:
        assert staff.goto("/plataforma?" + query).status == 200, query
        assert staff.locator("main [role=status]").count() == 0


def test_whoever_leaves_the_team_loses_the_panel_at_once(staff_page, staff_sessions, backend, world):
    """A sessão confirmada continua aberta no navegador; o que vale é o cadastro da equipe agora."""
    module = make_module(backend)
    page = staff_page("support")
    paths = ["/plataforma", "/plataforma/modulos", staff_company_path(world, "a")]
    assert all(page.goto(path).status == 200 for path in paths)
    who = [staff_sessions.users["support"]]
    backend.sql("update public.platform_staff set active = false where user_id = %s", who)
    try:
        for path in paths:
            assert page.goto(path).status == 404, path
            assert module["name"] not in page.content() and world["accounts"]["a"]["name"] not in page.content()
    finally:
        backend.sql("update public.platform_staff set active = true where user_id = %s", who)


FORMS = {
    "suspensão": ("/plataforma/modulos", "Suspender", "Suspender agora", "operator"),
    "etapa": ("/plataforma/modulos", "Voltar etapa", "Voltar para Homologado", "operator"),
    "oferta": ("/plataforma/modulos", "Mudar a oferta", "Salvar oferta", "operator"),
    "direito": (None, "Direito de uso", "Salvar direito", "support"),
    "piloto": (None, "Piloto", "Incluir no piloto", "support"),
    "ativação": (None, "Ligar pela empresa", "Confirmar ativação", "support"),
}


@pytest.mark.parametrize("scripts", [True, False])
@pytest.mark.parametrize("form", FORMS)
def test_replayed_team_forms_obey_who_is_sending(open_page, staff_page, app, backend, world, form, scripts):
    path, title, button, lesser = FORMS[form]
    module = make_module(backend, offered="allowlist" if form == "piloto" else "general")
    if form == "ativação":
        entitle(backend, world, "a", module)
    path = path or staff_company_path(world, "a")
    staff = staff_page("owner", scripts)
    staff.goto(path)
    block = folded(staff, module, title)
    if form == "direito":
        block.get_by_label("Sem término").check()
    if form == "oferta":
        block.get_by_label("Oferecer a").select_option(label="Ninguém")
    block.get_by_label("Motivo").fill(REASON)
    sent_to, headers, body = captured(staff, block.get_by_role("button", name=button).click)
    assert sent_to == path
    outsiders = [cookie_of(open_page, world, "dona-a"),
                 cookie_of(open_page, world, "plataforma"),  # proprietário sem segundo fator nesta sessão
                 cookies(staff_page(lesser))]                # segundo fator, mas papel insuficiente
    before = everything(backend, module)
    for target in [path, "/", "/login", "/convite", "/plataforma"]:
        for cookie in [None, *outsiders]:
            sender = {"cookie": cookie} if cookie else {}
            fetch(app + target, {**headers, "origin": app, **sender}, body)
            assert everything(backend, module) == before, (target, bool(cookie))
    # para quem não é da equipe, a ação responde como página que não existe
    status, _, _ = fetch(app + path, {**headers, "origin": app, "cookie": outsiders[0]}, body)
    assert status == 404
    mine = cookies(staff)
    for origin in ["https://exemplo.invalid", "null"]:
        status, _, _ = fetch(app + path, {**headers, "origin": origin, "cookie": mine}, body)
        assert status >= 400 and everything(backend, module) == before, origin
    # quem pode, mas por outro endereço: o limite da hospedagem olha o caminho
    for target in ["/", "/login", "/convite"]:
        fetch(app + target, {**headers, "origin": app, "cookie": mine}, body)
        assert everything(backend, module) == before, target
    fetch(app + path, {**headers, "origin": app, "cookie": mine}, body)
    assert everything(backend, module) != before, "o envio guardado vale para quem podia"
