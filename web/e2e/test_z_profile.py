"""Perfil público, de ponta a ponta: o recurso é liberado pela Bortys, a empresa monta e publica, e qualquer pessoa, sem login, abre a página.

O nome do arquivo o põe por último: ele cria serviços na empresa de teste."""
import uuid

from test_access import open_page  # noqa: F401
from test_app import signed_in
from test_customers import prepare


def test_company_publishes_a_page_that_anyone_opens_without_signing_in(open_page, backend, world):
    company = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:8]
    slug = f"loja-{marker}"
    service = str(uuid.uuid4())
    backend.sql("insert into public.catalog_items (tenant_id, id, kind, name, price_cents, duration_min, active) "
                "values (%s, %s, 'service', %s, 15000, 30, true)", [company, service, f"Banho {marker}"])
    prepare(backend, world)
    owner, visitor = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    admin = f"/empresas/{company}/perfil-publico"

    # sem o recurso a empresa não monta nada
    owner.goto(admin)
    assert "não está liberado" in owner.get_by_role("main").inner_text()
    assert owner.get_by_role("button", name="Salvar rascunho").count() == 0
    backend.sql("select public.platform_set_tenant_feature(%s, 'crm.public_profile', true, null, 'preparo do teste')", [company],
                user=world["ids"]["plataforma"], aal="aal2")

    owner.goto(admin)
    form = owner.locator("form", has=owner.get_by_role("button", name="Salvar rascunho"))
    form.get_by_label("Endereço da página").fill(slug)
    form.get_by_label("Nome", exact=True).fill(f"Loja {marker}")
    form.get_by_label("WhatsApp (opcional)").fill("11 98888-7777")
    form.get_by_label("Cor de destaque").select_option("vinho")
    form.get_by_label("Cidade (opcional)").fill("São Paulo")
    form.get_by_label("Estado, sigla (opcional)").fill("SP")
    with owner.expect_response(lambda r: r.request.method == "POST"):
        form.get_by_role("button", name="Salvar rascunho").click()
    owner.wait_for_load_state("networkidle")
    owner.get_by_text("Salvo. A página só muda para o público depois de publicada.").wait_for()

    # rascunho: quem está de fora recebe a mesma resposta de uma página que não existe
    response = visitor.goto(f"/p/{slug}")
    assert response.status == 404
    assert "/login" not in visitor.url

    owner.goto(admin)
    services = owner.locator("form", has=owner.get_by_role("button", name="Salvar serviços"))
    services.get_by_label(f"Banho {marker}").check()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        services.get_by_role("button", name="Salvar serviços").click()
    owner.wait_for_load_state("networkidle")
    owner.get_by_text("Serviços atualizados.").wait_for()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        owner.get_by_role("button", name="Publicar").click()
    owner.wait_for_load_state("networkidle")
    owner.get_by_text("A página está no ar.").wait_for()

    response = visitor.goto(f"/p/{slug}")
    assert response.status == 200
    assert "/login" not in visitor.url
    page = visitor.get_by_role("main").inner_text()
    assert f"Loja {marker}" in page and "(11) 98888-7777" in page and f"Banho {marker}" in page
    assert "R$" not in page  # preço só aparece se a empresa marcar
    assert visitor.locator("main.vitrine").get_attribute("data-accent") == "vinho"
    assert visitor.get_by_role("link", name="Chamar no WhatsApp").get_attribute("href") == "https://wa.me/11988887777"
    assert visitor.get_by_role("button", name="Compartilhar").count() == 1
    assert visitor.locator("script[type='application/ld+json']").count() == 0  # só quando a empresa libera a indexação
    assert visitor.title() == f"Loja {marker}"
    assert "noindex" in visitor.locator("meta[name=robots]").first.get_attribute("content")

    # quem tem conta vê a mesma página
    other = open_page()
    signed_in(other, world, "dono-b")
    assert other.goto(f"/p/{slug}").status == 200
    assert f"Loja {marker}" in other.get_by_role("main").inner_text()

    # a empresa vizinha não administra esta página
    assert other.goto(admin).status == 404

    # com a indexação liberada a página ganha dados estruturados e deixa de pedir noindex; ao sair do ar, some tudo
    owner.goto(admin)
    form = owner.locator("form", has=owner.get_by_role("button", name="Salvar rascunho"))
    form.get_by_label("Permitir que buscadores como o Google indexem a página").check()
    with owner.expect_response(lambda r: r.request.method == "POST"):
        form.get_by_role("button", name="Salvar rascunho").click()
    owner.wait_for_load_state("networkidle")
    visitor.goto(f"/p/{slug}")
    assert visitor.locator("script[type='application/ld+json']").count() == 1
    assert "index" in visitor.locator("meta[name=robots]").first.get_attribute("content")
    assert "noindex" not in visitor.locator("meta[name=robots]").first.get_attribute("content")

    # fora do ar e com o recurso retirado, a página some
    owner.goto(admin)
    with owner.expect_response(lambda r: r.request.method == "POST"):
        owner.get_by_role("button", name="Tirar do ar").click()
    owner.wait_for_load_state("networkidle")
    assert visitor.goto(f"/p/{slug}").status == 404
    owner.goto(admin)
    with owner.expect_response(lambda r: r.request.method == "POST"):
        owner.get_by_role("button", name="Publicar").click()
    owner.wait_for_load_state("networkidle")
    assert visitor.goto(f"/p/{slug}").status == 200
    backend.sql("select public.platform_set_tenant_feature(%s, 'crm.public_profile', false, null, 'fim do teste')", [company],
                user=world["ids"]["plataforma"], aal="aal2")
    assert visitor.goto(f"/p/{slug}").status == 404
    assert visitor.goto("/p/nao-existe-" + marker).status == 404
    # endereço fora do formato: 404 da página, nunca o login
    for bad in ("..%2Fadmin", "Casa-Azul", "ab", "-x-", "a%20b"):
        assert visitor.goto(f"/p/{bad}").status == 404, bad
        assert "/login" not in visitor.url, bad
    assert "noindex" in visitor.locator("meta[name=robots]").first.get_attribute("content")
    for p in (owner, visitor, other):
        assert p.problems == []
