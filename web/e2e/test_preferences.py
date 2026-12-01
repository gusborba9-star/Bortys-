"""Idioma e tema pelas telas: a escolha, o que ela cobre e os ataques contra ela."""
import re
import time
import uuid

import pytest

from test_access import captured, cookie_of, fill_invite, newcomer, open_page, roles  # noqa: F401
from test_app import alert, fetch, sign_in
from test_team_panels import (QUEUE, entitle, make_module, parked, queue, staff_page,  # noqa: F401
                              staff_sessions)

COOKIE = "__Host-bortys-pref"
PAGE = "/preferencias"
LIGHT = "rgb(247, 247, 245)"
DARK = "rgb(17, 18, 20)"
DEFAULT = ("pt-BR", None)


@pytest.fixture(autouse=True)
def forget_choices(backend):
    """As pessoas do cenário são as mesmas de todos os testes: nenhuma escolha sobra para o seguinte."""
    yield
    backend.sql("delete from public.user_preferences")


def stored(backend, user):
    rows = backend.sql("select locale, theme from public.user_preferences where user_id = %s", [user])
    return tuple(rows[0]) if rows else None


def keep(backend, world, who, locale="en", theme="system"):
    backend.sql("select public.set_my_preferences(%s, %s)", [locale, theme], user=world["ids"][who])


def enter(page, world, who):
    """Entra pela tela em português; o que vem depois está no idioma de quem entrou."""
    sign_in(page, world, who)
    page.get_by_role("button", name=re.compile("^(Sair|Sign out)$")).wait_for()


def marks(page):
    root = page.locator("html")
    return root.get_attribute("lang"), root.get_attribute("data-theme")


def background(page):
    return page.evaluate("getComputedStyle(document.body).backgroundColor")


def choose(page, locale, theme):
    page.goto(PAGE)
    page.locator("select[name=locale]").select_option(locale)
    page.locator("select[name=theme]").select_option(theme)
    page.locator("form button[type=submit]").click()
    page.get_by_role("status").wait_for()


def pref_cookies(page):
    return [c for c in page.context.cookies() if c["name"] == COOKIE]


# ───────── a escolha ─────────

@pytest.mark.parametrize("device, colour", [("light", LIGHT), ("dark", DARK)])
def test_who_never_chose_reads_portuguese_and_follows_the_device(open_page, world, device, colour):
    page = open_page()
    page.emulate_media(color_scheme=device)
    page.goto("/login")
    assert marks(page) == DEFAULT and background(page) == colour
    enter(page, world, "dona-a")
    assert marks(page) == DEFAULT and background(page) == colour
    assert pref_cookies(page) == []


@pytest.mark.parametrize("scripts", [True, False])
def test_the_choice_applies_at_once_and_stays(open_page, backend, world, newcomer, scripts):
    who = newcomer("idioma")
    page = open_page(scripts)
    page.emulate_media(color_scheme="light")
    enter(page, world, who)
    page.get_by_role("link", name="Idioma e tema").click()
    page.get_by_role("heading", name="Idioma e tema").wait_for()
    page.get_by_label("Idioma").select_option(label="English")
    page.get_by_label("Tema").select_option(label="Escuro")
    page.get_by_role("button", name="Salvar preferências").click()
    # a própria confirmação já sai no idioma escolhido
    page.get_by_text("Preferences saved.").wait_for()
    assert marks(page) == ("en", "dark") and background(page) == DARK
    assert page.get_by_label("Language").input_value() == "en"
    assert page.get_by_label("Theme").input_value() == "dark"
    assert stored(backend, world["ids"][who]) == ("en", "dark")
    page.goto("/")
    page.get_by_role("button", name="Sign out").wait_for()
    assert marks(page) == ("en", "dark") and background(page) == DARK

    # claro escolhido vale mesmo num aparelho escuro, e "automático" volta a segui-lo
    page.emulate_media(color_scheme="dark")
    choose(page, "pt-BR", "light")
    assert marks(page) == ("pt-BR", "light") and background(page) == LIGHT
    page.get_by_text("Preferências salvas.").wait_for()
    choose(page, "pt-BR", "system")
    assert marks(page) == DEFAULT and background(page) == DARK
    assert stored(backend, world["ids"][who]) == ("pt-BR", "system")
    assert page.problems == []


def test_the_choice_follows_the_person_to_another_device(open_page, backend, world, newcomer):
    who = newcomer("outro")
    first = open_page()
    enter(first, world, who)
    choose(first, "en", "dark")
    second = open_page()
    second.goto("/login")
    assert marks(second) == DEFAULT
    enter(second, world, who)
    second.get_by_role("button", name="Sign out").wait_for()
    assert marks(second) == ("en", "dark")


def test_the_form_shows_what_the_account_keeps_not_what_this_device_wears(open_page, backend, world, newcomer):
    who = newcomer("conta")
    keep(backend, world, who, "en", "dark")
    page = open_page()
    enter(page, world, who)
    # outro aparelho muda a escolha da conta; este continua como estava até o próximo login
    keep(backend, world, who, "pt-BR", "light")
    page.goto(PAGE)
    assert marks(page) == ("en", "dark")
    assert page.locator("select[name=locale]").input_value() == "pt-BR"
    assert page.locator("select[name=theme]").input_value() == "light"


def test_the_next_person_on_the_same_device_gets_their_own_choice(open_page, backend, world, newcomer):
    first, never, other = newcomer("primeira"), newcomer("nunca"), newcomer("terceira")
    keep(backend, world, first, "en", "dark")
    keep(backend, world, other, "pt-BR", "light")
    page = open_page()
    enter(page, world, first)
    page.get_by_role("button", name="Sign out").click()
    page.get_by_role("heading", name="Sign in to Bortys").wait_for()
    # quem nunca escolheu não herda a escolha de quem usou o aparelho antes
    page.get_by_label("Email").fill(never)
    page.get_by_label("Password").fill(world["password"])
    page.get_by_role("button", name="Sign in").click()
    page.get_by_role("button", name="Sair").wait_for()
    assert marks(page) == DEFAULT and pref_cookies(page) == []
    page.get_by_role("button", name="Sair").click()
    enter(page, world, other)
    assert marks(page) == ("pt-BR", "light")


def test_the_choice_is_kept_out_of_reach_of_scripts_and_other_sites(open_page, world, newcomer):
    page = open_page()
    enter(page, world, newcomer("cookie"))
    choose(page, "en", "dark")
    (cookie,) = pref_cookies(page)
    assert (cookie["httpOnly"], cookie["secure"], cookie["sameSite"], cookie["path"]) == (True, True, "Lax", "/")
    assert cookie["value"] == "en~dark"
    assert 300 * 86_400 < cookie["expires"] - time.time() <= 366 * 86_400
    assert "bortys-pref" not in page.evaluate("document.cookie")


@pytest.mark.parametrize("value", ["en~dark~x", "es~dark", "en~blue", "en", "~", "__proto__~dark",
                                   "en~dark%22%3E%3Cscript%3Ealert(1)%3C/script%3E", "a" * 3000])
def test_a_forged_cookie_changes_nothing(app, value):
    status, _, body = fetch(app + "/login", {"cookie": f"{COOKIE}={value}"})
    assert status == 200
    opening = re.search(r"<html[^>]*>", body).group(0)
    assert 'lang="pt-BR"' in opening and "data-theme" not in opening, opening
    assert "alert(1)" not in body and "Entrar na Bortys" in body


def test_a_well_formed_cookie_changes_only_how_the_page_looks(app):
    status, _, body = fetch(app + "/login", {"cookie": f"{COOKIE}=en~light"})
    assert status == 200 and "Sign in to Bortys" in body
    assert re.search(r'<html lang="en" data-theme="light"', body)
    # o cookie de preferência não é sessão
    status, headers, _ = fetch(app + PAGE, {"cookie": f"{COOKIE}=en~light"})
    assert status == 303 and "/login" in headers["location"]


def test_a_tampered_form_saves_nothing(open_page, backend, world, newcomer):
    who = newcomer("adulterado")
    page = open_page()
    enter(page, world, who)
    for field, value in [("locale", "es"), ("theme", "blue")]:
        page.goto(PAGE)
        page.evaluate("""([field, value]) => {
            const option = document.querySelector(`select[name=${field}] option`);
            option.value = value;
            option.parentElement.value = value;
        }""", [field, value])
        page.get_by_role("button", name="Salvar preferências").click()
        page.get_by_text("Confira os dados informados.").wait_for()
        assert stored(backend, world["ids"][who]) is None and pref_cookies(page) == []
    page.goto(PAGE + "?aviso=__proto__")
    assert page.get_by_role("status").count() == 0


def test_a_refused_save_does_not_change_the_screen(open_page, backend, world, newcomer):
    who = newcomer("recusado")
    page = open_page()
    enter(page, world, who)
    backend.sql("revoke execute on function public.set_my_preferences(text, text) from authenticated")
    try:
        choose(page, "en", "dark")
        page.get_by_text("Não foi possível concluir. Tente de novo.").wait_for()
        assert marks(page) == DEFAULT and pref_cookies(page) == []
    finally:
        backend.sql("grant execute on function public.set_my_preferences(text, text) to authenticated")


def test_a_failed_read_does_not_keep_anyone_out(open_page, backend, world, newcomer):
    who = newcomer("leitura")
    keep(backend, world, who, "en", "dark")
    page = open_page()
    backend.sql("revoke execute on function public.my_preferences() from authenticated")
    try:
        enter(page, world, who)
        assert marks(page) == DEFAULT
        page.goto(PAGE)
        page.get_by_role("heading", name="Idioma e tema").wait_for()
    finally:
        backend.sql("grant execute on function public.my_preferences() to authenticated")


@pytest.mark.parametrize("scripts", [True, False])
def test_a_replayed_choice_only_ever_changes_the_sender_s_own(open_page, app, backend, world, newcomer, scripts):
    victim, other = newcomer("autora"), newcomer("terceiro")
    page = open_page(scripts)
    enter(page, world, victim)
    page.goto(PAGE)
    page.get_by_label("Idioma").select_option("en")
    path, headers, body = captured(page, page.get_by_role("button", name="Salvar preferências").click)
    assert path == PAGE
    own = "; ".join(f"{c['name']}={c['value']}" for c in page.context.cookies())
    for target in [path, "/", "/convite", "/login"]:
        fetch(app + target, {**headers, "origin": app}, body)
        assert stored(backend, world["ids"][victim]) is None, target
    for origin in ["https://exemplo.invalid", "null"]:
        status, _, _ = fetch(app + path, {**headers, "origin": origin, "cookie": own}, body)
        assert status >= 400 and stored(backend, world["ids"][victim]) is None, origin
    # o mesmo envio por outra pessoa grava a escolha dela, nunca a de quem preparou o formulário
    fetch(app + path, {**headers, "origin": app, "cookie": cookie_of(open_page, world, other)}, body)
    assert stored(backend, world["ids"][other]) == ("en", "system")
    assert stored(backend, world["ids"][victim]) is None
    # controle: de quem preparou, vale
    fetch(app + path, {**headers, "origin": app, "cookie": own}, body)
    assert stored(backend, world["ids"][victim]) == ("en", "system")


# ───────── todas as telas, nos dois idiomas ─────────

#: palavras e letras que, numa tela em inglês, só podem ter vindo de uma frase esquecida
PORTUGUESE = re.compile(
    r"[ãõçáéíóúâêô]|\b(de|da|que|para|com|uma|você|conta|contas|papel|papéis|motivo|voltar|salvar|criar|ligar|"
    r"desligar|nenhum|nenhuma|todas|unidade|unidades|empresa|acesso|acessos|convite|evento|eventos|senha|entrar|"
    r"sair|pessoa|pessoas|ativo|suspenso|direito|oferta|etapa|fila)\b", re.IGNORECASE)

READ = """() => {
  document.querySelectorAll('details').forEach((block) => { block.open = true; });
  const spoken = [...document.querySelectorAll('[aria-label],[alt],[title],[placeholder]')].flatMap((node) =>
    ['aria-label', 'alt', 'title', 'placeholder'].map((name) => node.getAttribute(name)));
  const options = [...document.querySelectorAll('option:not([lang])')].map((node) => node.textContent);
  // o nome de cada idioma aparece no próprio idioma, marcado com `lang`
  let body = document.body.innerText;
  document.querySelectorAll('option[lang]').forEach((node) => { body = body.replace(node.textContent, ''); });
  return [document.title, body, ...spoken, ...options].filter(Boolean).join('\\n');
}"""

OVERFLOW = "() => document.documentElement.scrollWidth - document.documentElement.clientWidth"


def typed_by_people(backend):
    """O que empresas e testes escreveram: não é texto do app e não se traduz."""
    rows = backend.sql("""select name from public.tenants union select slug from public.tenants
        union select name from public.units union select name from public.roles where not is_owner
        union select name from public.modules where key like 't\\_%%'""")
    return sorted((row[0] for row in rows), key=len, reverse=True)


def leftovers(page, backend):
    text = page.evaluate(READ)
    text = re.sub(r"\S+@\S+", "", text)
    # nome próprio: a cidade se escreve igual em inglês
    text = text.replace("Brasília", "")
    for written in typed_by_people(backend):
        text = text.replace(written, "")
    return [line for line in text.splitlines() if PORTUGUESE.search(line)]


@pytest.fixture
def scene(backend, world, newcomer, roles):
    """Uma conta com o bastante para cada tela ter o que mostrar."""
    base = make_module(backend)
    child = make_module(backend, depends=[base])
    entitle(backend, world, "a", base, child)
    tenant, owner = world["accounts"]["a"]["id"], world["ids"]["dona-a"]
    member = newcomer("membro")
    membership = backend.sql("select public.invite_member(%s, %s)", [tenant, world["ids"][member]], user=owner)[0][0]
    backend.sql("select public.assign_role(%s, %s, %s)", [tenant, membership, roles["a"]], user=owner)
    backend.sql("select public.accept_invitation(%s)", [tenant], user=world["ids"][member])
    waiting = newcomer("esperando")
    backend.sql("select * from public.create_invitation(%s, %s, %s, null, 7)", [tenant, waiting, roles["a"]],
                user=owner)
    return {"tenant": tenant}


def company_pages(tenant):
    access = f"/empresas/{tenant}/acessos"
    return ["/", PAGE, "/convite", access, access + "/papeis", f"/empresas/{tenant}/modulos",
            *[f"{access}?aviso={code}" for code in ["feito", "negado", "dono", "mudou", "repetido", "falha"]],
            *[f"{access}/papeis?aviso={code}" for code in ["salvo", "negado", "nome", "invalido", "falha"]],
            *[f"/empresas/{tenant}/modulos?aviso={code}" for code in ["salvo", "negado", "regra", "invalido"]],
            *[f"{PAGE}?aviso={code}" for code in ["salvo", "invalido", "falha"]],
            f"/empresas/{uuid.uuid4()}/acessos", "/pagina-que-nao-existe"]


def platform_pages(tenant):
    return ["/", "/seguranca", "/plataforma", "/plataforma/modulos", f"/plataforma/empresas/{tenant}",
            "/plataforma/fila", "/plataforma/fila?lista=tentativas", "/plataforma?busca=nada-com-este-nome",
            *[f"/plataforma/modulos?aviso={code}"
              for code in ["salvo", "negado", "regra", "mudou", "motivo", "invalido", "falha"]],
            *[f"/seguranca?aviso={code}" for code in ["confirmado", "exigido", "codigo", "espera", "falha"]]]


def walk(page, backend, addresses, locale):
    found = {}
    for address in addresses:
        page.goto(address)
        page.locator("h1").first.wait_for()
        assert marks(page)[0] == locale, address
        if locale == "en" and (rest := leftovers(page, backend)):
            found[address] = rest
        else:
            page.evaluate(READ)
        # no celular estreito, nada empurra a página para o lado, em nenhum idioma
        assert page.evaluate(OVERFLOW) <= 0, (address, locale)
    return found


@pytest.mark.parametrize("locale", ["en", "pt-BR"])
def test_every_company_screen_speaks_the_chosen_language_and_fits_a_narrow_phone(open_page, backend, world, scene,
                                                                                 locale):
    keep(backend, world, "dona-a", locale, "dark")
    page = open_page()
    page.set_viewport_size({"width": 320, "height": 700})
    enter(page, world, "dona-a")
    assert walk(page, backend, company_pages(scene["tenant"]), locale) == {}
    assert page.problems == []


def test_the_signed_out_screens_speak_english(open_page, backend, world, scene):
    page = open_page()
    page.set_viewport_size({"width": 320, "height": 700})
    page.context.add_cookies([{"name": COOKIE, "value": "en~system", "domain": "localhost", "path": "/",
                               "secure": True}])
    assert walk(page, backend, ["/login", "/convite"], "en") == {}
    page.goto("/login")
    page.get_by_label("Email").fill(world["people"]["dona-a"])
    page.get_by_label("Password").fill("senha-errada-de-teste")
    page.get_by_role("button", name="Sign in").click()
    assert alert(page) == "Invalid email or password."


def test_an_invitation_reads_in_english_without_translating_what_the_company_wrote(open_page, backend, world, roles,
                                                                                  newcomer):
    guest_email, owner_email = newcomer("guest"), "dona-a"
    keep(backend, world, owner_email, "en")
    keep(backend, world, guest_email, "en")
    tenant = world["accounts"]["a"]["id"]
    owner = open_page()
    enter(owner, world, owner_email)
    owner.goto(f"/empresas/{tenant}/acessos")
    owner.get_by_label("Person's email").fill(guest_email)
    owner.get_by_role("region", name="Invite a person").get_by_label("Role").select_option(label="Leitor")
    owner.get_by_role("button", name="Create invitation").click()
    field = owner.get_by_label("Invitation link")
    field.wait_for()
    owner.get_by_text("Invitation created for").wait_for()
    owner.wait_for_function("() => document.querySelector('input[readonly]').value.startsWith('http')")
    assert leftovers(owner, backend) == []
    guest = open_page()
    enter(guest, world, guest_email)
    guest.goto(field.input_value())
    guest.get_by_role("button", name="View invitation").click()
    guest.get_by_role("heading", name=world["accounts"]["a"]["name"]).wait_for()
    # o nome do papel foi escrito pela empresa
    guest.get_by_text("Leitor").wait_for()
    assert leftovers(guest, backend) == []
    guest.get_by_role("button", name="Accept invitation").click()
    guest.get_by_text("Invitation accepted.").wait_for()


def test_permissions_and_the_owner_role_are_translated(open_page, backend, world, roles):
    keep(backend, world, "dona-a", "en")
    page = open_page()
    enter(page, world, "dona-a")
    page.goto(f"/empresas/{world['accounts']['a']['id']}/acessos/papeis")
    page.get_by_role("region", name="Owner", exact=True).wait_for()
    create = page.get_by_role("region", name="Create role")
    create.get_by_label("Manage units").wait_for()
    assert create.get_by_role("checkbox").count() == backend.sql("select count(*)::int from public.permissions")[0][0]
    page.get_by_role("region", name="Leitor", exact=True).wait_for()


def test_the_bortys_console_speaks_english_and_fits_a_narrow_phone(staff_page, backend, world, scene, queue):
    parked(backend, world)
    parked(backend, world, status="pending", attempts=2, error="hidden words")
    page = staff_page("owner")
    page.set_viewport_size({"width": 320, "height": 700})
    choose(page, "en", "dark")
    try:
        assert walk(page, backend, platform_pages(scene["tenant"]), "en") == {}
        backend.sql("revoke execute on function public.platform_queue() from authenticated")
        try:
            page.goto(QUEUE)
            page.get_by_role("heading", name="Something went wrong").wait_for()
            page.get_by_text("Support code:").wait_for()
            assert leftovers(page, backend) == []
        finally:
            backend.sql("grant execute on function public.platform_queue() to authenticated")
        choose(page, "pt-BR", "light")
        walk(page, backend, platform_pages(scene["tenant"]), "pt-BR")
    finally:
        choose(page, "pt-BR", "system")


def test_the_second_factor_enrolment_reads_in_english(open_page, backend, world, newcomer):
    who = newcomer("fator")
    backend.sql("insert into public.platform_staff (user_id, role) values (%s, 'support')", [world["ids"][who]])
    keep(backend, world, who, "en", "dark")
    page = open_page()
    page.set_viewport_size({"width": 320, "height": 700})
    enter(page, world, who)
    page.goto("/seguranca")
    page.get_by_role("button", name="Turn on second factor").click()
    page.get_by_label("Key", exact=True).wait_for()
    assert leftovers(page, backend) == []
    assert page.evaluate(OVERFLOW) <= 0
    code = page.get_by_alt_text("QR code for the key")
    assert code.evaluate("node => getComputedStyle(node).backgroundColor") == "rgb(255, 255, 255)"
    assert page.problems == []


def test_a_role_cannot_pass_for_the_owner_in_english(open_page, backend, world, roles):
    keep(backend, world, "dona-a", "en")
    page = open_page()
    enter(page, world, "dona-a")
    tenant = world["accounts"]["a"]["id"]
    count = "select count(*)::int from public.roles where tenant_id = %s"
    before = backend.sql(count, [tenant])[0][0]
    for name in ["Owner", "  owner "]:
        page.goto(f"/empresas/{tenant}/acessos/papeis")
        create = page.get_by_role("region", name="Create role")
        create.get_by_label("Role name").fill(name)
        create.get_by_label("Manage units").check()
        create.get_by_role("button", name="Create role").click()
        page.get_by_text("A role with this name already exists.").wait_for()
        assert backend.sql(count, [tenant])[0][0] == before, name
