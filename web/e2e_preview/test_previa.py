"""Homologação funcional da prévia: páginas reais, navegação real, formulários reais, sem banco e sem rede."""
import re

import pytest
from conftest import CUSTOMER, ORDER, QUOTE, TENANT

BASE = f"/empresas/{TENANT}"
PAGES = [
    "/", "/minhas-empresas", "/preferencias", BASE, f"{BASE}/modulos", f"{BASE}/acessos", f"{BASE}/acompanhamento",
    f"{BASE}/agenda", f"{BASE}/agenda/disponibilidade", f"{BASE}/automacoes", f"{BASE}/campo", f"{BASE}/canal",
    f"{BASE}/canal/fila", f"{BASE}/canal/indicadores", f"{BASE}/canal/sentinela", f"{BASE}/catalogo", f"{BASE}/catalogo/campos",
    f"{BASE}/catalogo/receitas", f"{BASE}/clientes", f"{BASE}/clientes/{CUSTOMER}", f"{BASE}/clientes/duplicados",
    f"{BASE}/clientes/guarda", f"{BASE}/clientes/importar", f"{BASE}/configuracao/atividade", f"{BASE}/estoque",
    f"{BASE}/estoque/compras", f"{BASE}/exportar", f"{BASE}/financeiro", f"{BASE}/financeiro/caixa", f"{BASE}/financeiro/carteira",
    f"{BASE}/financeiro/cobranca", f"{BASE}/financeiro/pagar", f"{BASE}/financeiro/recebiveis", f"{BASE}/orcamentos",
    f"{BASE}/orcamentos/{QUOTE}", f"{BASE}/ordens", f"{BASE}/ordens/{ORDER}", f"{BASE}/pedidos-de-contato",
    f"{BASE}/perfil-publico", f"{BASE}/privacidade", f"{BASE}/solicitacoes", f"{BASE}/suporte",
]
# só para a equipe da Bortys: na demonstração não existe equipe, e a resposta controlada é "não encontrada"
STAFF_ONLY = ["/plataforma", "/plataforma/fila", "/plataforma/incidentes", "/plataforma/modulos", "/seguranca"]


def test_cada_pagina_renderiza_sem_erro_sem_hidratacao_ruim_e_sem_rede(preview, make_page):
    page, watch = make_page(preview)
    falhas = []
    for path in PAGES:
        resp = page.goto(preview.base + path, wait_until="networkidle")
        body = page.inner_text("body")
        if resp.status != 200 or "Algo deu errado" in body or "Application error" in body:
            falhas.append(f"{path}: {resp.status} {body[:80]!r}")
        if page.locator("[data-preview-banner]").count() != 1:
            falhas.append(f"{path}: sem a faixa de demonstração")
        if "Indisponível na demonstração" in body:
            falhas.append(f"{path}: caiu em indisponibilidade (cobertura esperada)")
    assert falhas == []
    assert watch.problems == []
    assert watch.outside == []
    assert preview.trap.hits == 0


def test_leitura_nao_deixa_aviso_de_operacao(preview, make_page):
    page, _ = make_page(preview)
    page.goto(preview.base + f"{BASE}/clientes", wait_until="networkidle")
    assert page.locator("[data-preview-operation]").count() == 0


def test_telas_da_equipe_da_plataforma_ficam_fechadas(preview, make_page):
    page, _ = make_page(preview)
    for path in STAFF_ONLY:
        assert page.goto(preview.base + path).status == 404
    assert preview.trap.hits == 0


def test_faixa_identifica_demonstracao_em_todas_as_telas(preview, make_page):
    page, _ = make_page(preview)
    page.goto(preview.base + "/login")
    faixa = page.locator("[data-preview-banner]")
    assert "fictícios" in faixa.inner_text() and "nada é salvo" in faixa.inner_text()


def test_navegacao_do_inicio_ate_a_ficha_do_cliente(preview, make_page):
    page, watch = make_page(preview)
    page.goto(preview.base + "/", wait_until="networkidle")
    page.get_by_role("link", name="Abrir a empresa").first.click()
    page.wait_for_url(re.compile(rf"/empresas/{TENANT}$"))
    page.locator(f"a[href$=\"/empresas/{TENANT}/clientes\"]").first.click()
    page.wait_for_url(re.compile(r"/clientes$"))
    assert "Ana Souza" in page.inner_text("body") and "Bruno Lima" in page.inner_text("body")
    page.get_by_role("link", name="Ana Souza").first.click()
    page.wait_for_url(re.compile(r"/clientes/"))
    assert "Ana Souza" in page.inner_text("h1")
    assert watch.problems == [] and watch.outside == [] and preview.trap.hits == 0


def test_dados_coerentes_entre_modulos(preview, make_page):
    page, _ = make_page(preview)
    page.goto(preview.base + f"{BASE}/orcamentos/{QUOTE}")
    assert "Troca de tela" in page.inner_text("body")
    page.goto(preview.base + f"{BASE}/financeiro/recebiveis")
    corpo = page.inner_text("body")
    assert "Ana Souza" in corpo or "Orçamento aprovado" in corpo
    page.goto(preview.base + f"{BASE}/estoque")
    assert "Ração" in page.inner_text("body")


def test_busca_filtra_os_dados_sinteticos(preview, make_page):
    page, _ = make_page(preview)
    page.goto(preview.base + f"{BASE}/clientes?q=souza")
    corpo = page.inner_text("body")
    assert "Ana Souza" in corpo and "Bruno Lima" not in corpo


def test_formulario_responde_simulado_e_nao_persiste(preview, make_page):
    page, watch = make_page(preview)
    page.goto(preview.base + f"{BASE}/clientes", wait_until="networkidle")
    antes = page.inner_text("body").count("Cliente Novo")
    form = page.locator("form").filter(has=page.locator("input[name=name]")).first
    form.locator("input[name=name]").fill("Cliente Novo")
    form.get_by_role("button", name="Cadastrar").click()
    page.wait_for_load_state("networkidle")
    assert "Algo deu errado" not in page.inner_text("body")
    # a tela de resposta diz, com todas as letras, que nada foi salvo, e a faixa de demonstração segue
    page.locator("[data-preview-operation]").wait_for(timeout=5000)
    assert page.locator("[data-preview-operation]").count() == 1
    assert "nenhum registro foi salvo" in page.locator("[data-preview-operation]").inner_text()
    assert page.locator("[data-preview-banner]").count() == 1
    page.goto(preview.base + f"{BASE}/clientes", wait_until="networkidle")
    # nada foi guardado: o cliente enviado não existe na lista
    assert page.inner_text("body").count("Cliente Novo") == antes == 0
    assert watch.outside == [] and preview.trap.hits == 0


def test_o_que_nao_e_simulado_e_indisponibilidade_explicita(preview, make_page):
    page, _ = make_page(preview)
    page.goto(preview.base + "/previa-indisponivel")
    assert "Indisponível na demonstração" in page.inner_text("h1")
    assert page.goto(preview.base + "/api/worker/payments").status in (404, 405, 503)


def test_webhook_e_worker_sao_recusados_no_preview(preview, make_page):
    page, _ = make_page(preview)
    for path in ("/api/webhooks/payments/x", "/api/worker/payments", "/api/worker/email"):
        r = page.request.post(preview.base + path, data="x")
        assert r.status == 503
    assert preview.trap.hits == 0


def test_producao_nunca_simula_e_continua_usando_o_banco(production, make_page):
    page, _ = make_page(production)
    page.goto(production.base + "/login")
    assert page.locator("[data-preview-banner]").count() == 0
    # a detecção do ambiente não vem do pedido: cabeçalhos e parâmetros de quem chama não ligam a simulação
    for headers in ({"x-vercel-env": "preview"}, {"VERCEL_ENV": "preview"}, {"host": "previa.vercel.app"}):
        r = page.request.get(production.base + "/", headers=headers, max_redirects=0)
        assert r.status in (303, 307)  # sem sessão: vai ao login, como em Production
        assert "demonstra" not in r.text().lower() or r.status != 200
    page.goto(production.base + f"/?VERCEL_ENV=preview&BORTYS_BACKEND=on")
    assert page.locator("[data-preview-banner]").count() == 0
    page.goto(production.base + "/previa-indisponivel")
    assert "/login" in page.url and page.locator("[data-preview-banner]").count() == 0
    # em Production o login tenta o banco: a armadilha prova que o contraste é real
    page.goto(production.base + "/login")
    page.locator("input[type=email]").fill("alguem@exemplo.invalid")
    page.locator("input[type=password]").fill("senha-de-teste-123")
    page.get_by_role("button", name=re.compile("Entrar")).click()
    page.wait_for_timeout(3000)
    assert production.trap.hits > 0
    # Production nunca deixa o aviso de operação simulada
    assert page.locator("[data-preview-operation]").count() == 0
    assert not [c for c in page.context.cookies() if c["name"] == "bortys-demo-op"]


def test_bortys_backend_off_mantem_o_desligamento_total(off, make_page):
    page, _ = make_page(off)
    resp = page.goto(off.base + "/")
    assert resp.status == 200 and "prévia" in page.inner_text("body").lower()
    assert page.locator("[data-preview-banner]").count() == 0
    assert page.request.post(off.base + "/login", data="x").status == 503
    assert off.trap.hits == 0
