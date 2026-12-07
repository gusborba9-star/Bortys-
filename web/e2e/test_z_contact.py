"""Captação protegida, de ponta a ponta: a Bortys libera o formulário, quem está de fora pede contato sem login e a equipe trata o pedido.

O nome do arquivo o põe por último: ele cria serviços e pedidos na empresa de teste."""
import time
import urllib.error
import urllib.request
import uuid

from test_access import open_page  # noqa: F401
from test_app import NoRedirect, signed_in
from test_customers import prepare


def test_visitor_asks_for_contact_and_the_team_handles_it(open_page, backend, world):
    company = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:8]
    slug = f"vitrine-{marker}"
    service = str(uuid.uuid4())
    backend.sql("insert into public.catalog_items (tenant_id, id, kind, name, price_cents, duration_min, active) "
                "values (%s, %s, 'service', %s, 9000, 30, true)", [company, service, f"Corte {marker}"])
    prepare(backend, world)
    platform = world["ids"]["plataforma"]
    backend.sql("select public.platform_set_tenant_feature(%s, 'crm.public_profile', true, null, 'preparo do teste')", [company], user=platform, aal="aal2")
    owner, visitor = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    admin = f"/empresas/{company}/perfil-publico"
    inbox = f"/empresas/{company}/pedidos-de-contato"

    owner.goto(admin)
    form = owner.locator("form", has=owner.get_by_role("button", name="Salvar rascunho"))
    form.get_by_label("Endereço da página").fill(slug)
    form.get_by_label("Nome", exact=True).fill(f"Loja {marker}")
    form.get_by_label("WhatsApp (opcional)").fill("11 98888-7777")
    with owner.expect_response(lambda r: r.request.method == "POST"):
        form.get_by_role("button", name="Salvar rascunho").click()
    owner.wait_for_load_state("networkidle")
    owner.goto(admin)
    services = owner.locator("form", has=owner.get_by_role("button", name="Salvar serviços"))
    services.get_by_label(f"Corte {marker}").check()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        services.get_by_role("button", name="Salvar serviços").click()
    owner.wait_for_load_state("networkidle")
    with owner.expect_response(lambda r: r.request.method == "POST"):
        owner.get_by_role("button", name="Publicar").click()
    owner.wait_for_load_state("networkidle")

    # recurso do formulário desligado: a página existe, o formulário não
    assert visitor.goto(f"/p/{slug}").status == 200
    assert visitor.get_by_role("button", name="Enviar pedido").count() == 0
    backend.sql("select public.platform_set_tenant_feature(%s, 'crm.public_contact', true, null, 'preparo do teste')", [company], user=platform, aal="aal2")

    def fill(page, name, message, phone="11 97777-6666", consent=True, wait=0.0):
        page.goto(f"/p/{slug}")
        assert page.locator("form", has=page.get_by_role("button", name="Enviar pedido")).count() == 1
        page.get_by_label("Seu nome").fill(name)
        page.get_by_label("Telefone ou WhatsApp").fill(phone)
        page.get_by_label("Mensagem").fill(message)
        page.get_by_label("Serviço de interesse").select_option(label=f"Corte {marker}")
        if consent:
            page.get_by_label("Concordo que a empresa use meu nome e meu contato apenas para responder a este pedido.").check()
        time.sleep(wait)
        with page.expect_response(lambda r: r.request.method == "POST"):
            page.get_by_role("button", name="Enviar pedido").click()
        page.wait_for_load_state("networkidle")

    # sem pressa de robô, com consentimento: o pedido chega
    fill(visitor, f"Ana {marker}", f"Quero um horário na quinta {marker}", wait=3.2)
    assert "/login" not in visitor.url
    visitor.get_by_text("Recebemos seu pedido.").wait_for()
    assert "contato=ok" in visitor.url

    # depressa demais: a mesma resposta de sucesso, mas nada é guardado
    fill(visitor, f"Robo {marker}", f"Mensagem de robô {marker}", phone="11 96666-5555")
    visitor.get_by_text("Recebemos seu pedido.").wait_for()

    # link na mensagem: vai para a quarentena, não para a caixa
    fill(visitor, f"Spam {marker}", f"Veja https://promo.example/{marker}", phone="11 95555-4444", wait=3.2)
    visitor.get_by_text("Recebemos seu pedido.").wait_for()

    owner.goto(inbox)
    text = owner.get_by_role("main").inner_text()
    assert f"Ana {marker}" in text and f"Quero um horário na quinta {marker}" in text and f"Corte {marker}" in text
    assert f"Robo {marker}" not in text and f"Spam {marker}" not in text
    owner.goto(f"{inbox}?aba=quarentena")
    assert f"Spam {marker}" in owner.get_by_role("main").inner_text() and "Contém link" in owner.get_by_role("main").inner_text()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        owner.get_by_role("button", name="Descartar").first.click()
    owner.wait_for_load_state("networkidle")
    owner.get_by_text("Pedido descartado.").wait_for()
    owner.goto(inbox)
    card = owner.locator("li", has_text=f"Ana {marker}")
    # a equipe converte: cliente + solicitação + orçamento em rascunho, sem digitar de novo; cadastro parecido pede escolha
    if card.get_by_label("É outra pessoa: criar cadastro novo").count():
        card.get_by_label("É outra pessoa: criar cadastro novo").check()
    card.get_by_label("Gerar orçamento em rascunho").check()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        card.get_by_role("button", name="Converter em cliente").click()
    owner.wait_for_load_state("networkidle")
    owner.get_by_text("Pedido convertido em cliente e solicitação.").wait_for(timeout=5000)
    owner.goto(f"{inbox}?aba=aceitos")
    done = owner.locator("li", has_text=f"Ana {marker}")
    assert f"Ana {marker}" in owner.get_by_role("main").inner_text()
    done.get_by_role("link", name="Abrir orçamento").click()
    owner.wait_for_load_state("networkidle")
    assert "/orcamentos/" in owner.url and f"Corte {marker}" in owner.get_by_role("main").inner_text()
    assert backend.sql("select count(*) from public.customers where tenant_id = %s and source_system = 'perfil_publico' "
                       "and name = %s", [company, f"Ana {marker}"])[0][0] == 1
    assert backend.sql("select count(*) from public.service_requests where tenant_id = %s and source_channel = 'public_profile' "
                       "and status = 'converted'", [company])[0][0] >= 1

    # a empresa vizinha não vê a caixa, e quem está de fora não chega nela
    other = open_page()
    signed_in(other, world, "dono-b")
    assert other.goto(inbox).status == 404
    anon = open_page()
    anon.goto(inbox)
    assert "/login" in anon.url

    # retirar o direito fecha o formulário na hora; o que já chegou fica
    backend.sql("select public.platform_set_tenant_feature(%s, 'crm.public_contact', false, null, 'fim do teste')", [company], user=platform, aal="aal2")
    assert visitor.goto(f"/p/{slug}").status == 200
    assert visitor.get_by_role("button", name="Enviar pedido").count() == 0
    owner.goto(f"{inbox}?aba=aceitos")
    assert f"Ana {marker}" in owner.get_by_role("main").inner_text()
    # deixa a empresa como estava: fora do ar (o endereço de uma página no ar não muda) e sem o direito
    owner.goto(admin)
    with owner.expect_response(lambda r: r.request.method == "POST"):
        owner.get_by_role("button", name="Tirar do ar").click()
    owner.wait_for_load_state("networkidle")
    backend.sql("select public.platform_set_tenant_feature(%s, 'crm.public_profile', false, null, 'fim do teste')", [company], user=platform, aal="aal2")
    for p in (owner, visitor, other):
        assert p.problems == []


def test_the_public_page_takes_only_reads_and_the_contact_post(app):
    def send(method, path):
        request = urllib.request.Request(app + path, method=method, data=b"x" if method != "GET" else None,
                                         headers={"origin": app, "content-type": "text/plain"})
        try:
            with urllib.request.build_opener(NoRedirect).open(request, timeout=20) as response:
                return response.status, response.headers
        except urllib.error.HTTPError as error:
            return error.code, error.headers

    # nenhum outro método de escrita, nem outro caminho sob /p/, passa sem sessão
    for method in ("PUT", "PATCH", "DELETE"):
        status, headers = send(method, "/p/qualquer-uma")
        assert status == 303 and "/login" in headers["location"], (method, status)
    for path in ("/p/uma/outra", "/p", "/pp/x"):
        status, headers = send("POST", path)
        assert status in (303, 308) and ("/login" in headers["location"] or path == "/p"), (path, status)
    # o envio do pedido (POST) chega à página, que responde sem pedir login
    status, headers = send("POST", "/p/qualquer-uma")
    assert "/login" not in (headers.get("location") or ""), status
