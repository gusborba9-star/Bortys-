"""Painel da empresa e painel da Bortys para módulos, e os ataques contra eles."""
import datetime
import json
import pathlib
import re
import time
import uuid

import pytest

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import alert, fetch, sign_in, signed_in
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


# ───────────────────────── fila de eventos ─────────────────────────

QUEUE = "/plataforma/fila"
SECRET_CONTENT = "conteudo-que-nao-aparece"


def parked(backend, world, company="a", status="dead", attempts=8, error="P0001 t.consumidor", aggregate=None,
           seq=1):
    """Um evento já com problema, como o worker o deixaria. A nova tentativa fica longe: nada o consome."""
    return str(backend.sql(
        """insert into public.outbox_events (tenant_id, event_type, version, source, aggregate_type, aggregate_id,
               aggregate_seq, payload, status, attempts, next_attempt_at, last_error)
           values (%s, 'tests.panel', 1, 'tests', 'tests', coalesce(%s::uuid, gen_random_uuid()), %s,
               jsonb_build_object('nota', %s::text), %s, %s, now() + interval '1 day', %s) returning id""",
        [world["accounts"][company]["id"], aggregate, seq, SECRET_CONTENT, status, attempts, error])[0][0])


def event_state(backend, event):
    return backend.sql("select status, attempts, last_error from public.outbox_events where id = %s", [event])[0]


def replays(backend, event):
    return backend.sql("""select reason from public.audit_events
        where action = 'replay' and entity_id = %s""", [event])


def event_card(page, event):
    return page.get_by_role("region", name=f"Evento {event}", exact=True)


def open_replay(page, event, reason=REASON):
    block = event_card(page, event).locator("details")
    block.locator("summary").click()
    block.get_by_label("Motivo").fill(reason)
    return block.get_by_role("button", name="Reprocessar evento")


def clear_queue(backend):
    backend.sql("update public.outbox_events set status = 'done' where aggregate_type = 'tests'")


@pytest.fixture
def queue(backend):
    clear_queue(backend)
    yield
    clear_queue(backend)


@pytest.mark.parametrize("scripts", [True, False])
def test_the_team_sees_the_queue_and_replays_with_a_reason(staff_page, backend, world, queue, scripts):
    event = parked(backend, world)
    follower = parked(backend, world, status="pending", attempts=0, error=None, seq=2,
                      aggregate=backend.sql("select aggregate_id from public.outbox_events where id = %s",
                                            [event])[0][0])
    backend.sql("select app.run_outbox()")
    page = staff_page("operator", scripts)
    page.goto("/plataforma")
    page.get_by_role("link", name="Fila de eventos").click()
    page.get_by_role("heading", name="Fila de eventos").wait_for()
    health = page.get_by_role("region", name="Situação da fila").inner_text()
    assert "só voltam com reprocessamento" in health and "Retidos atrás de um parado: 1" in health
    shown = event_card(page, event).inner_text()
    assert world["accounts"]["a"]["name"] in shown and "código P0001 t.consumidor" in shown
    assert "esperando por este: 1" in shown
    assert event_card(page, follower).count() == 0
    assert SECRET_CONTENT not in page.content()

    open_replay(page, event).click()
    page.get_by_text(SAVED).wait_for()
    assert event_card(page, event).count() == 0
    status, attempts, error = event_state(backend, event)
    # no Supabase de verdade o agendador pode já ter entregue o evento
    assert status in ("pending", "processing", "done") and attempts <= 1 and error is None
    assert replays(backend, event) == [(REASON,)]
    assert page.problems == []


def test_a_stale_queue_screen_and_a_missing_reason_replay_nothing(staff_page, backend, world, queue):
    event = parked(backend, world)
    page = staff_page("owner")
    for reason in ["    ab    ", "     "]:
        page.goto(QUEUE)
        open_replay(page, event, reason).click()
        page.get_by_text("Escreva o motivo").wait_for()
        assert event_state(backend, event)[:2] == ("dead", 8) and replays(backend, event) == []
    page.goto(QUEUE)
    button = open_replay(page, event)
    # outra pessoa resolve o evento enquanto o formulário está aberto
    backend.sql("update public.outbox_events set status = 'done' where id = %s", [event])
    button.click()
    page.get_by_text("Outra mudança aconteceu antes").wait_for()
    assert event_state(backend, event)[0] == "done" and replays(backend, event) == []


def test_support_reads_the_queue_without_replaying_or_seeing_free_text(staff_page, backend, world, queue):
    event = parked(backend, world, error="falha ao avisar maria@exemplo.invalid")
    retrying = parked(backend, world, "b", status="pending", attempts=2, error="23505 t.consumidor regra")
    support = staff_page("support")
    support.goto(QUEUE)
    shown = event_card(support, event).inner_text()
    assert "texto não exibido" in shown and "maria@" not in support.content()
    assert support.locator("main details").count() == 0
    assert support.get_by_role("button", name="Reprocessar evento").count() == 0
    support.get_by_role("link", name="Em nova tentativa").click()
    shown = event_card(support, retrying)
    shown.wait_for()
    assert "código 23505 t.consumidor regra" in shown.inner_text() and "próxima:" in shown.inner_text()
    assert event_card(support, event).count() == 0
    assert SECRET_CONTENT not in support.content()


def test_the_queue_has_the_same_door_as_the_rest_of_the_panel(open_page, staff_page, app, backend, world, queue):
    event = parked(backend, world)
    for path in [QUEUE, QUEUE + "?lista=tentativas"]:
        status, headers, body = fetch(app + path)
        assert status == 303 and "/login" in headers["location"] and event not in body
    owner = open_page()
    signed_in(owner, world, "dona-a")
    assert owner.goto(QUEUE).status == 404 and event not in owner.content()
    unconfirmed = open_page()
    signed_in(unconfirmed, world, "plataforma")
    unconfirmed.goto(QUEUE)
    unconfirmed.get_by_text("pede o segundo fator").wait_for()
    assert event not in unconfirmed.content()
    staff = staff_page("owner")
    for query in ["lista=%3Cscript%3E", "em=agora&id=nada", f"em=2026-02-30T00:00:00Z&id={event}",
                  f"em=2026-01-01T00:00:00Z&em=2&id={event}", "aviso=__proto__", "lista=tentativas&lista=x"]:
        assert staff.goto(f"{QUEUE}?{query}").status == 200, query
        staff.get_by_role("heading", name="Fila de eventos").wait_for()
        assert staff.locator("main [role=status]").count() == 0


def test_the_queue_pages_from_where_it_stopped(staff_page, backend, world, queue):
    events = [parked(backend, world) for _ in range(53)]
    page = staff_page("owner")
    page.goto(QUEUE)
    cards = page.get_by_role("region", name=re.compile("^Evento "))
    first = [cards.nth(n).get_attribute("aria-label") for n in range(cards.count())]
    assert first == [f"Evento {event}" for event in events[:50]]
    page.get_by_role("link", name="Próximos eventos").click()
    event_card(page, events[50]).wait_for()
    assert [cards.nth(n).get_attribute("aria-label") for n in range(cards.count())] == [
        f"Evento {event}" for event in events[50:]]
    assert page.get_by_role("link", name="Próximos eventos").count() == 0


@pytest.mark.parametrize("scripts", [True, False])
def test_a_replayed_replay_form_obeys_who_is_sending(open_page, staff_page, app, backend, world, queue, scripts):
    event = parked(backend, world)
    staff = staff_page("owner", scripts)
    staff.goto(QUEUE)
    sent_to, headers, body = captured(staff, open_replay(staff, event).click)
    assert sent_to == QUEUE
    outsiders = [cookie_of(open_page, world, "dona-a"),
                 cookie_of(open_page, world, "plataforma"),  # proprietário sem segundo fator nesta sessão
                 cookies(staff_page("support"))]             # segundo fator, mas só consulta

    def untouched():
        return event_state(backend, event)[:2] == ("dead", 8) and replays(backend, event) == []

    for target in [QUEUE, "/", "/login", "/convite", "/plataforma"]:
        for cookie in [None, *outsiders]:
            sender = {"cookie": cookie} if cookie else {}
            fetch(app + target, {**headers, "origin": app, **sender}, body)
            assert untouched(), (target, bool(cookie))
    status, _, _ = fetch(app + QUEUE, {**headers, "origin": app, "cookie": outsiders[0]}, body)
    assert status == 404
    mine = cookies(staff)
    for origin in ["https://exemplo.invalid", "null"]:
        status, _, _ = fetch(app + QUEUE, {**headers, "origin": origin, "cookie": mine}, body)
        assert status >= 400 and untouched(), origin
    for target in ["/", "/login", "/convite"]:
        fetch(app + target, {**headers, "origin": app, "cookie": mine}, body)
        assert untouched(), target
    fetch(app + QUEUE, {**headers, "origin": app, "cookie": mine}, body)
    assert replays(backend, event) == [(REASON,)], "o envio guardado vale para quem podia"
    # o mesmo envio de novo não vale: o evento já não está parado
    fetch(app + QUEUE, {**headers, "origin": app, "cookie": mine}, body)
    assert replays(backend, event) == [(REASON,)]


# ───────────────────────── registro e correlação ─────────────────────────

FORGED = "forjado-pelo-navegador-123"


def logged(app, wanted, seconds=10):
    """As linhas em JSON que o servidor registrou e que batem com o pedido. Espera chegarem."""
    deadline = time.time() + seconds
    while True:
        lines = []
        for line in pathlib.Path(app.log_path).read_text(errors="replace").splitlines():
            if line.startswith("{"):
                entry = json.loads(line)
                if all(entry.get(key) == value for key, value in wanted.items()):
                    lines.append(entry)
        if lines or time.time() > deadline:
            return lines
        time.sleep(0.2)


def is_uuid(value):
    return str(uuid.UUID(value)) == value


def test_what_the_team_does_is_tied_to_a_request_the_browser_cannot_choose(staff_page, backend, world, queue):
    events = [parked(backend, world), parked(backend, world)]
    page = staff_page("owner")
    page.set_extra_http_headers({"x-correlation-id": FORGED})
    for event in events:
        page.goto(QUEUE)
        open_replay(page, event).click()
        page.get_by_text(SAVED).wait_for()
    recorded = [backend.sql("""select correlation_id from public.audit_events
        where action = 'replay' and entity_id = %s""", [event])[0][0] for event in events]
    assert FORGED not in recorded and all(is_uuid(value) for value in recorded)
    assert recorded[0] != recorded[1], "um identificador por pedido"


def test_a_refused_action_is_logged_with_the_request_and_without_content(staff_page, app, backend, world, queue):
    event = parked(backend, world)
    page = staff_page("owner")
    page.set_extra_http_headers({"x-correlation-id": FORGED})
    page.goto(QUEUE)
    button = open_replay(page, event, "motivo-que-nao-vai-para-o-registro")
    backend.sql("update public.outbox_events set status = 'done' where id = %s", [event])
    wanted = {"event": "database_error", "operation": "platform_action", "code": "22023"}
    before = len(logged(app, wanted, seconds=0))
    button.click()
    page.get_by_text("Outra mudança aconteceu antes").wait_for()
    deadline = time.time() + 10
    while len(logged(app, wanted, seconds=0)) == before and time.time() < deadline:
        time.sleep(0.2)
    (line,) = logged(app, wanted, seconds=0)[before:]
    assert set(line) == {"time", "level", "event", "operation", "code", "requestId"}
    assert is_uuid(line["requestId"])
    text = pathlib.Path(app.log_path).read_text(errors="replace")
    assert "motivo-que-nao-vai-para-o-registro" not in text and SECRET_CONTENT not in text and FORGED not in text


def test_a_refused_login_is_logged_without_the_address(open_page, app, backend, world):
    page = open_page()
    page.set_extra_http_headers({"x-correlation-id": FORGED})
    sign_in(page, world, "dona-a", password="senha-errada-de-teste")
    assert alert(page)
    assert logged(app, {"event": "auth_error", "operation": "sign_in"})
    text = pathlib.Path(app.log_path).read_text(errors="replace")
    assert world["people"]["dona-a"] not in text and "senha-errada-de-teste" not in text and FORGED not in text


def test_a_broken_page_gives_a_support_code_and_leaves_a_trace(staff_page, app, backend, world, queue):
    page = staff_page("owner")
    backend.sql("revoke execute on function public.platform_queue() from authenticated")
    try:
        page.goto(QUEUE)
        page.get_by_role("heading", name="Algo deu errado").wait_for()
        code = page.get_by_text("Código para o suporte:").inner_text().rsplit(" ", 1)[1]
        (traced,) = logged(app, {"event": "request_error", "digest": code})[-1:]
        assert traced["route"] == "/plataforma/fila" and is_uuid(traced["requestId"])
        # o código que a pessoa informa leva ao erro do banco do mesmo pedido
        assert logged(app, {"event": "database_error", "operation": "platform_queue",
                            "requestId": traced["requestId"]})
        assert "permission denied" not in page.content()
    finally:
        backend.sql("grant execute on function public.platform_queue() to authenticated")


def test_the_database_scheduler_runs_the_worker(real_only, world, queue):
    """Só o Supabase de verdade tem o agendador: aqui se vê o worker rodando sozinho."""
    backend = real_only
    jobs = backend.sql("select jobname, schedule, active from cron.job where jobname like 'bortys-%' order by 1")
    assert jobs == [("bortys-adulthood", "10 6 * * *", True), ("bortys-booking-reminders", "*/15 * * * *", True), ("bortys-cron-log", "17 6 * * *", True), ("bortys-email-dispatch", "*/5 * * * *", True), ("bortys-outbox", "* * * * *", True), ("bortys-privacy-alerts", "25 * * * *", True), ("bortys-purge", "40 6 * * *", True), ("bortys-wallet-expiry", "25 5 * * *", True)]
    (event,), = backend.sql("""insert into public.outbox_events (tenant_id, event_type, version, source,
            aggregate_type, aggregate_id, aggregate_seq, payload)
        values (%s, 'tests.panel', 1, 'tests', 'tests', gen_random_uuid(), 1, '{}') returning id""",
                            [world["accounts"]["a"]["id"]])
    deadline = time.time() + 150
    while event_state(backend, str(event))[0] != "done" and time.time() < deadline:
        time.sleep(3)
    assert event_state(backend, str(event))[:2] == ("done", 1)
    assert backend.sql("""select health, scheduled from public.platform_queue()""",
                       user=world["ids"]["plataforma"], aal="aal2") == [("ok", True)]
    runs = backend.sql("""select distinct d.status from cron.job_run_details d join cron.job j using (jobid)
        where j.jobname = 'bortys-outbox' and d.end_time is not null""")
    assert runs == [("succeeded",)]
    # a limpeza diária é executada aqui para não depender de esperar a hora dela
    (cleanup,), = backend.sql("select command from cron.job where jobname = 'bortys-cron-log'")
    backend.sql(cleanup)
    for role in ("anon", "authenticated", "service_role"):
        assert backend.sql("select has_schema_privilege(%s, 'cron', 'usage')", [role]) == [(False,)], role


def staffer(backend, world, newcomer, permissions, label):
    """Uma pessoa da empresa A com um papel só dela."""
    tenant, by = world["accounts"]["a"]["id"], world["ids"]["dona-a"]
    email = newcomer(label)
    role = backend.sql("select public.save_role(%s, %s, %s, %s)",
                       [tenant, "m_" + uuid.uuid4().hex, f"Papel {uuid.uuid4().hex[:6]}", permissions], user=by)[0][0]
    member = backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][email]], user=by)[0][0]
    backend.sql("select public.assign_role(%s, %s, %s)", [tenant, member, role], user=by)
    backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][email])
    return email


def test_a_manager_is_not_offered_what_the_server_would_refuse_on_an_owner(open_page, backend, world, newcomer):
    email = staffer(backend, world, newcomer, ["access.manage"], "gestora")
    page = open_page()
    signed_in(page, world, email)
    page.goto(f"/empresas/{world['accounts']['a']['id']}/acessos")
    note = "Só um proprietário altera o acesso de outro proprietário."
    page.get_by_text(note).first.wait_for()
    for card in page.locator("section.card", has=page.get_by_text(note)).all():
        assert card.get_by_role("button", name="Suspender").count() == 0
        assert card.get_by_role("button", name="Revogar acesso").count() == 0
        assert card.get_by_text("Mudar papéis", exact=True).count() == 0
    # o proprietário, ao contrário, continua vendo os comandos sobre ela
    boss = open_page()
    signed_in(boss, world, "dona-a")
    boss.goto(f"/empresas/{world['accounts']['a']['id']}/acessos")
    assert boss.get_by_text("Só um proprietário altera o acesso de outro proprietário.").count() == 0
    assert boss.get_by_role("button", name="Suspender").count() >= 1


def test_someone_with_nothing_to_open_is_told_so_and_can_still_leave(open_page, backend, world, newcomer):
    email = staffer(backend, world, newcomer, ["customers.read"], "leitora")
    page = open_page()
    signed_in(page, world, email)
    page.goto("/")
    page.get_by_text("Seu acesso está ativo. Ainda não há módulos liberados para o seu papel.").wait_for()
    assert page.get_by_role("button", name="Sair").count() == 1
    assert page.get_by_role("link", name="Idioma e tema").count() == 1


# ───────── direitos avulsos por empresa (T-10) ─────────

def feature_override(backend, world, company, feature="channel.checkin"):
    rows = backend.sql("select granted, valid_until is not null from public.tenant_features "
                       "where tenant_id = %s and feature_key = %s", [world["accounts"][company]["id"], feature])
    return rows[0] if rows else None


@pytest.mark.parametrize("scripts", [True, False])
def test_the_team_turns_a_feature_off_for_one_company_and_back(open_page, staff_page, backend, world, scripts):
    staff = staff_page("owner", scripts)
    path = staff_company_path(world, "a")

    def act(choice, until=None):
        staff.goto(path)
        block = staff.get_by_label("Check-in pelo canal")
        block.locator("summary", has_text="Alterar recurso").click()
        block.get_by_label(choice, exact=True).check()
        if until:
            block.get_by_label("Último dia (horário de Brasília)").fill(until)
        block.get_by_label("Motivo").fill(REASON)
        block.get_by_role("button", name="Salvar recurso").click()
        staff.get_by_text(SAVED).wait_for()

    act("Desligar para a empresa")
    assert feature_override(backend, world, "a") == (False, False)
    assert "Exceção da empresa: desligado" in staff.get_by_label("Check-in pelo canal").inner_text()
    assert feature_override(backend, world, "b") is None, "a exceção é só de uma empresa"
    act("Ligar para a empresa", (datetime.date.today() + datetime.timedelta(days=365)).isoformat())
    assert feature_override(backend, world, "a") == (True, True)
    act("Voltar ao padrão")
    assert feature_override(backend, world, "a") is None
    reasons = backend.sql("select count(*) from public.audit_events where reason = %s and entity_id = 'channel.checkin'",
                          [REASON])[0][0]
    assert reasons >= 3
    assert staff.problems == []


def test_support_reads_features_and_only_the_owner_changes_the_default(staff_page, backend, world):
    support, owner = staff_page("support"), staff_page("owner")
    support.goto(staff_company_path(world, "a"))
    assert support.get_by_label("Check-in pelo canal").count() == 1
    assert support.get_by_role("button", name="Salvar recurso").count() == 0
    support.goto("/plataforma/modulos")
    assert support.get_by_role("button", name="Desligar por padrão").count() == 0
    owner.goto("/plataforma/modulos")
    block = owner.get_by_label("Check-in pelo canal")
    block.locator("summary", has_text="Mudar o padrão").click()
    block.get_by_label("Motivo").fill(REASON)
    block.get_by_role("button", name="Desligar por padrão").click()
    owner.get_by_text(SAVED).wait_for()
    try:
        assert backend.sql("select default_on from public.features where key = 'channel.checkin'")[0][0] is False
    finally:
        backend.sql("update public.features set default_on = true where key = 'channel.checkin'")
