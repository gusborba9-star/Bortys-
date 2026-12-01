"""Segundo fator da equipe Bortys pelas telas, e os ataques contra elas."""
import base64
import json
import time
import uuid

import pytest

from stub import totp
from test_access import captured, cookie_of, home, open_page  # noqa: F401
from test_app import access_token, claims_of, fetch, session_cookies, signed_in

LINK = "Segundo fator da equipe Bortys"
CONFIRMED = "Ativo e confirmado nesta sessão"
REFUSED = "Código recusado"


@pytest.fixture
def staff(backend, world):
    """Uma pessoa nova da equipe Bortys, ainda sem segundo fator."""
    def make(role="owner", active=True):
        email = f"equipe-{uuid.uuid4().hex[:10]}@exemplo.test"
        world["people"][email] = email
        world["ids"][email] = backend.create_user(email)
        backend.sql("insert into public.platform_staff (user_id, role, active) values (%s, %s, %s)",
                    [world["ids"][email], role, active])
        return email
    return make


def session_of(page):
    """A sessão guardada nos cookies deste navegador (inteira ou em pedaços)."""
    parts = sorted(session_cookies(page), key=lambda c: c["name"])
    value = "".join(c["value"] for c in parts).removeprefix("base64-")
    return json.loads(base64.urlsafe_b64decode(value + "=" * (-len(value) % 4)))


def factors(backend, world, who):
    """O que o servidor de autenticação guarda: (identificador, situação)."""
    status, user = backend.api("/auth/v1/user", token=access_token(backend, world, who))
    assert status == 200, user
    return sorted((f["id"], f["status"]) for f in user.get("factors") or [])


def wrong(secret):
    right = {totp(secret, time.time() + step) for step in (-60, -30, 0, 30, 60)}
    return next(code for code in (f"{n:06d}" for n in range(10)) if code not in right)


def confirm(page, code):
    page.get_by_label("Código de 6 dígitos").fill(code)
    page.get_by_role("button", name="Confirmar código").click()


def begin(page):
    page.goto("/")
    page.get_by_role("link", name=LINK).click()
    page.get_by_role("button", name="Ativar segundo fator").click()
    field = page.get_by_label("Chave", exact=True)
    field.wait_for()
    return field.input_value()


def activate(page):
    secret = begin(page)
    confirm(page, totp(secret))
    page.get_by_text(CONFIRMED).wait_for()
    return secret


# ───────── fluxo ─────────

@pytest.mark.parametrize("scripts", [True, False])
def test_activate_and_confirm_the_second_factor(open_page, backend, world, staff, scripts):
    who = staff()
    page = open_page(scripts)
    signed_in(page, world, who)
    assert claims_of(session_of(page)["access_token"])["aal"] == "aal1"
    secret = begin(page)
    confirm(page, wrong(secret))
    page.get_by_text(REFUSED).wait_for()
    assert [status for _, status in factors(backend, world, who)] == ["unverified"]
    assert secret not in page.content(), "a chave só aparece uma vez"
    confirm(page, totp(secret))
    page.get_by_text(CONFIRMED).wait_for()
    assert claims_of(session_of(page)["access_token"])["aal"] == "aal2"
    assert [status for _, status in factors(backend, world, who)] == ["verified"]
    assert secret not in page.content()
    assert all(c["httpOnly"] and c["secure"] for c in session_cookies(page))

    # entrar de novo: só a senha não confirma, e não há como cadastrar outro por aqui
    again = open_page(scripts)
    signed_in(again, world, who)
    again.goto("/seguranca")
    assert again.get_by_role("button", name="Ativar segundo fator").count() == 0
    assert claims_of(session_of(again)["access_token"])["aal"] == "aal1"
    confirm(again, wrong(secret))
    again.get_by_text(REFUSED).wait_for()
    assert claims_of(session_of(again)["access_token"])["aal"] == "aal1"
    again.goto("/seguranca")
    confirm(again, totp(secret))
    again.get_by_text(CONFIRMED).wait_for()
    assert claims_of(session_of(again)["access_token"])["aal"] == "aal2"
    assert page.problems == [] and again.problems == []


def test_an_abandoned_enrollment_does_not_stay_valid(open_page, backend, world, staff):
    who = staff("support")
    page = open_page()
    signed_in(page, world, who)
    first = begin(page)
    [(old, _)] = factors(backend, world, who)
    page.get_by_role("button", name="Gerar outra chave").click()
    page.wait_for_function("first => document.querySelector('input[readonly]')?.value !== first", arg=first)
    [(new, status)] = factors(backend, world, who)
    assert new != old and status == "unverified"
    confirm(page, totp(page.get_by_label("Chave", exact=True).input_value()))
    page.get_by_text(CONFIRMED).wait_for()


# ───────── o que não pode ─────────

def test_the_page_exists_only_for_the_bortys_team(open_page, world, staff):
    for who in ["dona-a", staff(active=False)]:
        page = open_page()
        signed_in(page, world, who)
        assert LINK not in home(page)
        assert page.goto("/seguranca").status == 404, who
        assert page.get_by_role("button", name="Ativar segundo fator").count() == 0


def test_strangers_never_reach_it(app):
    status, headers, _ = fetch(app + "/seguranca")
    assert status == 303 and "/login" in headers["location"]
    status, _, _ = fetch(app + "/seguranca", {"content-type": "text/plain", "origin": app}, b"x")
    assert status == 303


def test_notice_and_factor_from_the_address_show_nothing(open_page, world, staff):
    who = staff()
    page = open_page()
    signed_in(page, world, who)
    for query in ["aviso=%3Cimg%20src%3Dx%3E", "aviso=__proto__", f"fator={uuid.uuid4()}", "fator=<script>"]:
        page.goto("/seguranca?" + query)
        page.get_by_role("button", name="Ativar segundo fator").wait_for()
        assert page.locator("main [role=status]").count() == 0, query
        assert page.get_by_label("Código de 6 dígitos").count() == 0, query


@pytest.mark.parametrize("scripts", [True, False])
@pytest.mark.parametrize("form", ["enroll", "confirm"])
def test_replayed_second_factor_forms_obey_who_is_sending(open_page, app, backend, world, staff, scripts, form):
    who = staff()
    page = open_page(scripts)
    signed_in(page, world, who)
    if form == "enroll":
        page.goto("/seguranca")
        click = page.get_by_role("button", name="Ativar segundo fator").click
    else:
        secret = begin(page)
        page.get_by_label("Código de 6 dígitos").fill(totp(secret))
        click = page.get_by_role("button", name="Confirmar código").click
    path, headers, body = captured(page, click)
    assert path == "/seguranca"
    mine = "; ".join(f"{c['name']}={c['value']}" for c in page.context.cookies())
    outsiders = [cookie_of(open_page, world, "dono-b"), cookie_of(open_page, world, staff())]
    before = factors(backend, world, who)
    for target in [path, "/", "/login", "/convite"]:
        for cookie in [None, *outsiders]:
            sender = {"cookie": cookie} if cookie else {}
            fetch(app + target, {**headers, "origin": app, **sender}, body)
            assert factors(backend, world, who) == before, (target, bool(cookie))
    assert factors(backend, world, "dono-b") == [], "quem não é da equipe não cadastra fator por aqui"
    for origin in ["https://exemplo.invalid", "null"]:
        status, _, _ = fetch(app + path, {**headers, "origin": origin, "cookie": mine}, body)
        assert status >= 400 and factors(backend, world, who) == before, origin
    if form == "confirm":
        # o código certo, enviado por quem pode, mas por outro endereço: não conta
        for target in ["/", "/convite", "/login"]:
            fetch(app + target, {**headers, "origin": app, "cookie": mine}, body)
            assert factors(backend, world, who) == before, target
    fetch(app + path, {**headers, "origin": app, "cookie": mine}, body)
    assert factors(backend, world, who) != before


def test_password_alone_cannot_add_a_factor_through_the_screen(open_page, app, backend, world, staff):
    """O envio de "ativar", guardado antes, repetido depois que o fator já existe."""
    who = staff()
    page = open_page()
    signed_in(page, world, who)
    page.goto("/seguranca")
    path, headers, body = captured(page, page.get_by_role("button", name="Ativar segundo fator").click)
    page.goto("/seguranca")
    activate(page)
    before = factors(backend, world, who)
    thief = cookie_of(open_page, world, who)
    _, _, answer = fetch(app + path, {**headers, "origin": app, "cookie": thief}, body)
    assert factors(backend, world, who) == before and "otpauth" not in answer
    # nem a própria sessão já confirmada acrescenta um segundo fator por este envio
    confirmed = "; ".join(f"{c['name']}={c['value']}" for c in page.context.cookies())
    _, _, answer = fetch(app + path, {**headers, "origin": app, "cookie": confirmed}, body)
    assert factors(backend, world, who) == before and "otpauth" not in answer


def test_too_many_codes_say_so(open_page, world, staff, stub_only):
    page = open_page()
    signed_in(page, world, staff())
    secret = begin(page)
    stub_only.throttle = True
    try:
        confirm(page, totp(secret))
        page.get_by_text("Muitas tentativas").wait_for()
    finally:
        stub_only.throttle = False


def test_the_public_key_alone_learns_no_platform_role(backend):
    status, body = backend.api("/rest/v1/rpc/my_platform_role", {})
    assert status in (401, 403, 404), (status, body)
    assert json.dumps(body).find('"owner"') == -1
