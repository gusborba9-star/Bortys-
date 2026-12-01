"""O app compilado atacado pelo navegador e por requisições diretas."""
import base64
import json
import re
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid

import pytest

from conftest import running_app
from stub import totp

COOKIE = "__Host-bortys-auth"
REFUSED = "E-mail ou senha inválidos."


def sign_in(page, world, who, password=None, path="/login"):
    page.goto(path)
    page.get_by_label("E-mail").fill(world["people"].get(who, who))
    page.get_by_label("Senha").fill(password or world["password"])
    page.get_by_role("button", name="Entrar").click()


def signed_in(page, world, who, path="/login"):
    sign_in(page, world, who, path=path)
    page.get_by_role("button", name="Sair").wait_for()


def alert(page):
    node = page.locator("p[role=alert]")
    page.wait_for_function("() => document.querySelector('p[role=alert]')?.textContent !== ''")
    return node.inner_text()


def session_cookies(page):
    return [c for c in page.context.cookies() if c["name"].startswith(COOKIE)]


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def fetch(url, headers=None, data=None):
    request = urllib.request.Request(url, headers=headers or {}, data=data)
    try:
        with urllib.request.build_opener(NoRedirect).open(request, timeout=20) as response:
            return response.status, response.headers, response.read().decode(errors="replace")
    except urllib.error.HTTPError as error:
        return error.code, error.headers, error.read().decode(errors="replace")


def segment(data):
    return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()


def forged_cookie(claims, header=None, signature="x" * 43):
    token = f"{segment(header or {'alg': 'HS256', 'typ': 'JWT'})}.{segment(claims)}.{signature}"
    session = {"access_token": token, "refresh_token": "falso", "token_type": "bearer", "expires_in": 3600,
               "expires_at": int(time.time()) + 3600,
               "user": {"id": claims["sub"], "email": "forjado@exemplo.test"}}
    return "base64-" + base64.urlsafe_b64encode(json.dumps(session).encode()).rstrip(b"=").decode()


def forged_claims(user_id):
    return {"sub": user_id, "role": "authenticated", "aud": "authenticated", "aal": "aal2",
            "session_id": "00000000-0000-0000-0000-000000000000", "exp": int(time.time()) + 3600}


# ───────── portas fechadas ─────────

@pytest.mark.parametrize("path", ["/", "/qualquer", "/api/segredo", "/login/extra", "/%2e%2e/login-falso",
                                  "/favicon.icox", "/login.json", "/convite/x", "/convite.json", "/empresas"])
def test_everything_but_login_is_closed_by_default(app, path):
    status, headers, body = fetch(app + path)
    # nem "não existe" sai para quem não entrou: tudo leva à porta
    assert status == 303, (path, status)
    assert urllib.parse.urlsplit(headers["location"]).path == "/login"
    assert "Matriz" not in body


def test_framework_data_address_reveals_nothing(app):
    status, _, body = fetch(app + "/_next/data/x/index.json", {"x-nextjs-data": "1"})
    assert status != 200 or body in ("", "{}"), (status, body[:200])
    assert "Matriz" not in body


def test_framework_internal_header_does_not_skip_the_door(app):
    # falhas antigas do Next deixavam um cabeçalho do cliente pular o intermediário
    for value in ["middleware", "proxy", "src/proxy", ":".join(["proxy"] * 5), ":".join(["src/middleware"] * 5)]:
        status, _, body = fetch(app + "/", {"x-middleware-subrequest": value})
        assert status == 303, (value, status, body[:200])


def test_rsc_and_prefetch_requests_are_closed_too(app):
    for headers in [{"RSC": "1"}, {"RSC": "1", "Next-Router-Prefetch": "1"}, {"purpose": "prefetch"}]:
        status, _, body = fetch(app + "/", headers)
        assert status in (303, 307), (headers, status)
        assert "Matriz" not in body


def test_security_headers_and_no_cache(app):
    nonces = set()
    for path in ["/login", "/login", "/", "/convite"]:
        _, headers, body = fetch(app + path)
        policy = headers["content-security-policy"]
        for part in ["default-src 'self'", "frame-ancestors 'none'", "object-src 'none'", "base-uri 'none'",
                     "form-action 'self'", "connect-src 'self'", "'strict-dynamic'"]:
            assert part in policy, (path, part)
        assert "unsafe-inline" not in policy and "unsafe-eval" not in policy
        nonce = re.search(r"'nonce-([^']+)'", policy).group(1)
        nonces.add(nonce)
        if "<script" in body:
            assert all(f'nonce="{nonce}"' in tag for tag in re.findall(r"<script\b[^>]*>", body))
        assert headers["cache-control"] == "private, no-store"
        assert headers["x-content-type-options"] == "nosniff"
        assert headers["x-frame-options"] == "DENY"
        assert headers["referrer-policy"] == "same-origin"
        assert headers["cross-origin-opener-policy"] == "same-origin"
        assert "max-age=63072000" in headers["strict-transport-security"]
        assert headers["x-powered-by"] is None
        assert headers["access-control-allow-origin"] is None
    assert len(nonces) == 4, "o nonce se repetiu"


def test_client_supplied_policy_and_nonce_are_ignored(app):
    _, headers, body = fetch(app + "/login", {"x-nonce": "atacante",
                                              "content-security-policy": "script-src 'nonce-atacante'"})
    assert "atacante" not in headers["content-security-policy"] and "atacante" not in body


def test_static_files_carry_headers_and_no_server_settings(app, backend):
    _, _, body = fetch(app + "/login")
    scripts = set(re.findall(r'src="(/_next/static/[^"]+\.js)"', body))
    assert scripts
    for script in scripts:
        status, headers, code = fetch(app + script)
        assert status == 200 and headers["x-content-type-options"] == "nosniff"
        for secret in [backend.publishable, backend.service, backend.url]:
            assert secret not in code
    assert backend.publishable not in body and backend.url not in body


# ───────── entrar ─────────

def test_each_company_sees_only_its_own(page, world):
    signed_in(page, world, "dona-a")
    text = page.locator("main").inner_text()
    a, b = world["accounts"]["a"]["name"], world["accounts"]["b"]["name"]
    assert a in text and "Matriz A" in text and "Filial A" in text
    assert b not in page.content() and "Matriz B" not in page.content()
    assert page.problems == []


def test_the_other_company(page, world):
    signed_in(page, world, "dono-b")
    assert "Matriz B" in page.content() and "Matriz A" not in page.content()


@pytest.mark.parametrize("who", ["sem-conta", "suspensa", "convidada", "plataforma"])
def test_without_an_active_membership_nothing_shows(page, world, who):
    signed_in(page, world, who)
    assert "ainda não tem acesso ativo" in page.locator("main").inner_text()
    assert "Matriz" not in page.content()


def test_session_cookies_are_out_of_reach_of_scripts(page, world):
    signed_in(page, world, "dona-a")
    cookies = session_cookies(page)
    assert cookies
    for cookie in cookies:
        assert cookie["httpOnly"] and cookie["secure"] and cookie["sameSite"] == "Lax" and cookie["path"] == "/"
        assert not cookie["domain"].startswith(".")
    assert page.evaluate("document.cookie") == ""
    assert page.evaluate("JSON.stringify([localStorage, sessionStorage])") == '[{},{}]'


@pytest.mark.parametrize("who,password", [("dona-a", "senha-errada"), ("ninguem@exemplo.test", None)])
def test_refusal_does_not_say_who_exists(page, world, who, password):
    sign_in(page, world, who, password)
    assert alert(page) == REFUSED
    assert session_cookies(page) == []
    assert page.get_by_label("Senha").input_value() == ""


def test_login_form_works_without_javascript(browser, app, world):
    context = browser.new_context(base_url=app, java_script_enabled=False)
    page = context.new_page()
    signed_in(page, world, "dona-a")
    page.get_by_role("button", name="Sair").click()
    page.get_by_label("E-mail").wait_for()
    assert session_cookies(page) == []
    context.close()


@pytest.mark.parametrize("target", ["https://exemplo.invalid/", "//exemplo.invalid", "/\\exemplo.invalid",
                                    "/%2F%2Fexemplo.invalid", "javascript:alert(1)", "/\t/exemplo.invalid",
                                    "/..//exemplo.invalid", "/login?next=//exemplo.invalid"])
def test_login_never_sends_the_person_elsewhere(page, world, app, target):
    visited = []
    page.on("request", lambda request: visited.append(request.url))
    sign_in(page, world, "dona-a", path="/login?next=" + urllib.parse.quote(target, safe=""))
    page.wait_for_url(lambda url: urllib.parse.urlsplit(url).path != "/login")
    page.wait_for_load_state()
    assert session_cookies(page)
    assert page.url.startswith(app + "/")
    assert all(url.startswith(app) for url in visited), visited


def test_forged_hidden_destination_is_checked_on_the_server(page, world, app):
    page.goto("/login")
    page.eval_on_selector("input[name=next]", "node => node.value = '//exemplo.invalid/x'")
    page.get_by_label("E-mail").fill(world["people"]["dona-a"])
    page.get_by_label("Senha").fill(world["password"])
    page.get_by_role("button", name="Entrar").click()
    page.get_by_role("button", name="Sair").wait_for()
    assert page.url == app + "/"


def test_returns_to_the_requested_page_and_skips_login_when_signed_in(page, world, app):
    page.goto("/?aba=unidades")
    assert "next=" in page.url
    signed_in(page, world, "dona-a", path=page.url)
    assert page.url == app + "/?aba=unidades"
    page.goto("/login")
    assert page.url == app + "/"


def captured_login(page, world):
    """O envio do formulário de entrada, interceptado antes de sair, sem os cabeçalhos do navegador."""
    captured = {}

    def keep(route, request):
        if request.method == "POST":
            captured.update(headers=request.all_headers(), body=request.post_data_buffer)
            route.abort()
        else:
            route.continue_()

    page.route("**/login", keep)
    page.goto("/login")
    page.get_by_label("E-mail").fill(world["people"]["dona-a"])
    page.get_by_label("Senha").fill(world["password"])
    page.get_by_role("button", name="Entrar").click()
    for _ in range(100):
        if captured:
            break
        page.wait_for_timeout(100)
    assert captured
    headers = {k: v for k, v in captured["headers"].items()
               if not k.startswith(":") and k not in ("content-length", "origin", "referer", "host", "cookie",
                                                     "accept-encoding")}
    return headers, captured["body"]


@pytest.mark.parametrize("scripts", [True, False])
def test_login_only_runs_at_its_own_address(browser, app, world, scripts):
    """O limite de tentativas da hospedagem olha o caminho /login: o envio não pode valer em outro."""
    context = browser.new_context(base_url=app, java_script_enabled=scripts)
    headers, body = captured_login(context.new_page(), world)
    context.close()
    headers["origin"] = app
    # controle: no endereço certo, entra
    _, answer, _ = fetch(app + "/login", headers, body)
    assert COOKIE in str(answer.get_all("set-cookie"))
    for path in ["/", "/convite", "/qualquer", "/LOGIN", "/%6cogin", "/login.rsc", "/favicon.ico", "/_next/image",
                 "/_next/static/x", "/_next/static/chunks/x.js", "/_next/data/x/login.json"]:
        status, answer, _ = fetch(app + path, headers, body)
        assert COOKIE not in str(answer.get_all("set-cookie")), (path, status)


def test_signed_in_cannot_try_passwords_through_another_address(browser, app, world):
    """Quem já tem conta não contorna o limite testando senhas num caminho que ele não olha."""
    context = browser.new_context(base_url=app)
    headers, body = captured_login(context.new_page(), world)
    context.close()
    wrong = body.replace(world["password"].encode(), b"senha-errada-qualquer")
    assert wrong != body
    other = browser.new_context(base_url=app)
    page = other.new_page()
    signed_in(page, world, "dono-b")
    headers.update(origin=app, cookie="; ".join(f"{c['name']}={c['value']}" for c in other.cookies()))
    other.close()
    # controle: em /login o envio é processado e a senha certa se distingue da errada
    assert fetch(app + "/login", headers, body)[1].get("x-action-redirect")
    for path in ["/", "/convite"]:
        for sent in (body, wrong):
            _, answer, _ = fetch(app + path, headers, sent)
            assert not answer.get("x-action-redirect") and COOKIE not in str(answer.get_all("set-cookie")), path


def test_posts_without_session_stop_at_the_door(app):
    for path in ["/", "/qualquer"]:
        status, headers, _ = fetch(app + path, {"content-type": "text/plain", "origin": app}, b"x")
        assert status == 303 and "/login" in headers["location"], (path, status)


@pytest.mark.parametrize("query", ["", "?url=%2Ffavicon.ico&w=64&q=75"])
def test_image_optimizer_is_not_served(app, query):
    status, _, _ = fetch(app + "/_next/image" + query)
    assert status == 404


def test_login_posted_from_another_site_is_refused(page, world, app):
    headers, body = captured_login(page, world)
    # controle: a mesma requisição, vinda do próprio site, entra
    status, answer, _ = fetch(app + "/login", {**headers, "origin": app}, body)
    assert COOKIE in str(answer.get_all("set-cookie")), status
    # o mesmo envio, inchado além do limite, não é processado
    boundary = body.split(b"\r\n", 1)[0]
    extra = boundary + b'\r\ncontent-disposition: form-data; name="x"\r\n\r\n' + b"x" * 100_000 + b"\r\n"
    status, answer, _ = fetch(app + "/login", {**headers, "origin": app}, extra + body)
    assert status >= 400 and COOKIE not in str(answer.get_all("set-cookie")), status
    for origin in ["https://exemplo.invalid", "null"]:
        status, answer, _ = fetch(app + "/login", {**headers, "origin": origin}, body)
        assert COOKIE not in str(answer.get_all("set-cookie")), (origin, status)
        assert status >= 400, (origin, status)


def test_unknown_action_does_nothing(app):
    status, headers, _ = fetch(app + "/login", {"content-type": "text/plain", "next-action": "0" * 40,
                                                "origin": app}, b"[]")
    assert status >= 400 and COOKIE not in str(headers.get_all("set-cookie"))


# ───────── sessão ─────────

@pytest.mark.parametrize("header", [None, {"alg": "none", "typ": "JWT"}])
def test_forged_token_does_not_open_anything(page, world, app, header):
    claims = forged_claims(world["ids"]["dona-a"])
    page.context.add_cookies([{"name": COOKIE, "url": app.replace("http:", "https:"),
                               "value": forged_cookie(claims, header, "" if header else "x" * 43)}])
    page.goto("/")
    assert urllib.parse.urlsplit(page.url).path == "/login"
    assert "Matriz" not in page.content()


@pytest.mark.parametrize("value", ["lixo", "base64-@@@", "base64-" + "A" * 3000, json.dumps({"access_token": 1})])
def test_garbage_cookie_is_just_signed_out(app, value):
    status, headers, _ = fetch(app + "/", {"cookie": f"{COOKIE}={urllib.parse.quote(value)}"})
    assert status == 303 and "/login" in headers["location"], status


def test_signing_out_removes_the_session_for_good(page, browser, world, app):
    signed_in(page, world, "dona-a")
    stolen = session_cookies(page)
    page.get_by_role("button", name="Sair").click()
    page.get_by_label("E-mail").wait_for()
    assert session_cookies(page) == []
    page.goto("/")
    assert "/login" in page.url
    # quem copiou o cookie antes da saída também fica de fora
    thief = browser.new_context(base_url=app)
    thief.add_cookies(stolen)
    other = thief.new_page()
    other.goto("/")
    assert "/login" in other.url and "Matriz" not in other.content()
    thief.close()


def test_signing_out_clears_the_browser_even_if_the_server_fails(page, world, stub_only):
    signed_in(page, world, "dona-a")
    stub_only.logout_broken = True
    try:
        page.get_by_role("button", name="Sair").click()
        page.get_by_label("E-mail").wait_for()
    finally:
        stub_only.logout_broken = False
    assert session_cookies(page) == []


def test_signing_out_keeps_the_other_device(page, browser, world, app):
    other = browser.new_context(base_url=app)
    second = other.new_page()
    signed_in(page, world, "dona-a")
    signed_in(second, world, "dona-a")
    page.get_by_role("button", name="Sair").click()
    page.get_by_label("E-mail").wait_for()
    second.reload()
    assert "Matriz A" in second.content()
    other.close()


def test_losing_the_membership_takes_effect_on_the_next_page(page, backend, world):
    person = world["ids"]["sem-conta"]
    tenant, owner = world["accounts"]["b"]["id"], world["ids"]["dono-b"]
    membership = backend.sql("select public.invite_member(%s, %s)", [tenant, person], user=owner)[0][0]
    backend.sql("select public.accept_invitation(%s)", [tenant], user=person)
    signed_in(page, world, "sem-conta")
    assert world["accounts"]["b"]["name"] in page.content()
    backend.sql("select public.set_membership_status(%s, %s, 'revoked')", [tenant, membership], user=owner)
    page.reload()
    assert world["accounts"]["b"]["name"] not in page.content()


# ───────── o que o banco recebe de um login ─────────

def access_token(backend, world, who):
    status, body = backend.api("/auth/v1/token?grant_type=password",
                               {"email": world["people"][who], "password": world["password"]})
    assert status == 200, body
    return body["access_token"]


def claims_of(token):
    part = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(part + "=" * (-len(part) % 4)))


def test_database_receives_the_identity_of_the_login(backend, world):
    token = access_token(backend, world, "dona-a")
    claims = claims_of(token)
    assert claims["sub"] == world["ids"]["dona-a"] and claims["aal"] == "aal1"
    assert claims["role"] == "authenticated" and claims.get("is_anonymous") is not True
    status, rows = backend.api("/rest/v1/tenants?select=id", token=token)
    assert status == 200 and [r["id"] for r in rows] == [world["accounts"]["a"]["id"]]


def test_the_public_key_alone_reads_nothing(backend, world):
    for table in ["tenants", "units", "memberships"]:
        status, body = backend.api(f"/rest/v1/{table}?select=id")
        assert status in (401, 403), (table, status, body)


# ───────── só com o substituto: estados que o teste precisa controlar ─────────

def test_throttled_login_says_so(page, world, stub_only):
    stub_only.throttle = True
    try:
        sign_in(page, world, "dona-a")
        assert "Muitas tentativas" in alert(page)
    finally:
        stub_only.throttle = False


def session_cookie(app, session):
    value = "base64-" + base64.urlsafe_b64encode(json.dumps(session).encode()).rstrip(b"=").decode()
    return {"name": COOKIE, "value": value, "url": app.replace("http:", "https:")}


def test_expired_token_is_renewed_and_the_answer_is_not_cacheable(page, world, app, stub_only):
    session = stub_only.issue(stub_only.users[world["people"]["dona-a"]], lifetime=-30)
    old = session_cookie(app, session)
    page.context.add_cookies([old])
    response = page.goto("/")
    assert "Matriz A" in page.content()
    assert response.headers["cache-control"] == "private, no-store"
    renewed = session_cookies(page)
    assert renewed and renewed[0]["value"] != old["value"] and renewed[0]["httpOnly"] and renewed[0]["secure"]
    # o token de renovação usado não serve outra vez
    assert session["refresh_token"] not in stub_only.refresh


def test_expired_token_without_a_valid_renewal_is_signed_out(page, world, app, stub_only):
    session = stub_only.issue(stub_only.users[world["people"]["dona-a"]], lifetime=-30)
    session["refresh_token"] = "inventado"
    cookie = session_cookie(app, session)
    # a própria resposta que fecha a porta já manda o navegador apagar o cookie morto
    status, headers, _ = fetch(app + "/", {"cookie": f"{COOKIE}={cookie['value']}"})
    removal = [c for c in headers.get_all("set-cookie") or [] if c.startswith(COOKIE + "=;")]
    assert status == 303 and removal and "Max-Age=0" in removal[0], headers.get_all("set-cookie")
    page.context.add_cookies([cookie])
    page.goto("/")
    assert "/login" in page.url and "Matriz" not in page.content()
    assert session_cookies(page) == []


def test_anonymous_session_is_nobody(page, app, stub_only):
    stub_only.create_user("anonima@exemplo.test", "x", anonymous=True)
    session = stub_only.issue(stub_only.users["anonima@exemplo.test"])
    page.context.add_cookies([session_cookie(app, session)])
    for path in ["/", "/qualquer"]:
        page.goto(path)
        assert urllib.parse.urlsplit(page.url).path == "/login", path
    # e o próprio login também não a reconhece (sem laço de redirecionamento)
    page.goto("/login")
    page.get_by_role("button", name="Entrar").wait_for()


def test_app_refuses_to_start_with_a_secret_key(backend, stub_only):
    with running_app({"SUPABASE_URL": backend.url, "SUPABASE_PUBLISHABLE_KEY": "sb_secret_nao_pode"}) as url:
        status, _, body = fetch(url + "/login")
        assert status >= 500 and "sb_secret_nao_pode" not in body
    assert not [r for r in stub_only.requests if r[2] == "sb_secret_nao_pode"]


def test_unavailable_auth_server_closes_the_door(world, browser, stub_only):
    from stub import PUBLISHABLE
    with running_app({"SUPABASE_URL": "http://127.0.0.1:9", "SUPABASE_PUBLISHABLE_KEY": PUBLISHABLE}) as url:
        context = browser.new_context(base_url=url)
        page = context.new_page()
        sign_in(page, world, "dona-a")
        assert "Não foi possível entrar agora" in alert(page)
        context.close()


# ───────── só contra o Supabase de verdade ─────────

def test_second_factor_reaches_the_database(real_only, world):
    backend = real_only
    token = access_token(backend, world, "plataforma")
    rpc = "/rest/v1/rpc/platform_shared_tax_roots"
    status, _ = backend.api(rpc, {}, token=token)
    assert status in (401, 403), "operação de plataforma sem segundo fator"
    status, factor = backend.api("/auth/v1/factors", {"factor_type": "totp", "friendly_name": "e2e"}, token=token)
    assert status == 200, factor
    status, challenge = backend.api(f"/auth/v1/factors/{factor['id']}/challenge", {}, token=token)
    assert status == 200, challenge
    status, upgraded = backend.api(f"/auth/v1/factors/{factor['id']}/verify",
                                   {"challenge_id": challenge["id"], "code": totp(factor["totp"]["secret"])},
                                   token=token)
    assert status == 200, upgraded
    assert claims_of(upgraded["access_token"])["aal"] == "aal2"
    status, body = backend.api(rpc, {}, token=upgraded["access_token"])
    assert status == 200, body


def test_password_alone_cannot_replace_or_remove_the_second_factor(real_only, world):
    """Quem só tem a senha de quem já ativou o segundo fator não troca nem retira o fator."""
    backend = real_only
    email = f"fator-{uuid.uuid4().hex[:10]}@exemplo.test"
    backend.create_user(email)
    world["people"][email] = email
    token = access_token(backend, world, email)
    _, factor = backend.api("/auth/v1/factors", {"factor_type": "totp", "friendly_name": "primeiro"}, token=token)
    _, challenge = backend.api(f"/auth/v1/factors/{factor['id']}/challenge", {}, token=token)
    status, upgraded = backend.api(f"/auth/v1/factors/{factor['id']}/verify",
                                   {"challenge_id": challenge["id"], "code": totp(factor["totp"]["secret"])},
                                   token=token)
    assert status == 200, upgraded
    thief = access_token(backend, world, email)
    assert claims_of(thief)["aal"] == "aal1"
    status, body = backend.api("/auth/v1/factors", {"factor_type": "totp", "friendly_name": "do-intruso"},
                               token=thief)
    assert status in (400, 401, 403, 422), (status, body)
    status, body = backend.api(f"/auth/v1/factors/{factor['id']}", token=thief, method="DELETE")
    assert status in (400, 401, 403, 422), (status, body)
    _, user = backend.api("/auth/v1/user", token=thief)
    assert [(f["id"], f["status"]) for f in user["factors"]] == [(factor["id"], "verified")]


def test_public_sign_up_and_anonymous_sign_in_are_off(real_only):
    status, _ = real_only.api("/auth/v1/signup", {"email": "intruso@exemplo.test", "password": "Senha-de-teste-123"})
    assert status >= 400
    status, _ = real_only.api("/auth/v1/signup", {})
    assert status >= 400


def test_internal_schema_is_not_exposed(real_only, world):
    token = access_token(real_only, world, "dona-a")
    status, _ = real_only.api("/rest/v1/rpc/my_tenants", {}, token=token)
    assert status == 404
