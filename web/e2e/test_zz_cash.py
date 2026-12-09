"""Financeiro ligado ao cliente e caixa: ficha, relatório do período, CSV, permissões e período inválido."""
import uuid

from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import press, register
from test_sales import url
from test_stock_finance import SAVED, prepare


def test_customer_finance_and_cash_report(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    tenant = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:6]
    name = f"Cliente caixa {marker}"
    register(page, world, name)
    page.goto(url(world, "financeiro/recebiveis"))
    # a conta avulsa acha o cliente pela busca (não só entre os primeiros da lista)
    page.get_by_placeholder("Buscar cliente").fill(marker)
    page.get_by_role("button", name="Buscar", exact=True).click()
    page.wait_for_url("**cliente=*")
    page.wait_for_load_state("networkidle")
    expect(page.get_by_placeholder("Buscar cliente")).to_have_value(marker)
    form = page.locator("form", has=page.get_by_role("button", name="Criar conta"))
    form.get_by_label("Descrição").fill(f"Caixa {marker}")
    form.get_by_label("Cliente (opcional)").select_option(label=name)
    form.get_by_label("Valor (R$)").fill("80,00")
    press(page, form.get_by_role("button", name="Criar conta"))
    page.get_by_text(SAVED).wait_for()
    row = page.locator("li", has_text=f"Caixa {marker}").first
    pay = row.locator("form", has=page.get_by_role("button", name="Registrar baixa")).first
    pay.get_by_label("Valor (R$)").fill("30,00")
    press(page, pay.get_by_role("button", name="Registrar baixa"))
    page.get_by_text(SAVED).wait_for()

    # ficha: o que deve, o que pagou e o atalho para a cobrança
    page.goto(url(world, "clientes"))
    page.get_by_role("link", name=name).first.click()
    section = page.get_by_label("Financeiro do cliente")
    section.wait_for()
    expect(section).to_contain_text("R$ 50,00")
    expect(section).to_contain_text("R$ 30,00")
    expect(section).to_contain_text(f"Caixa {marker}")
    expect(section.get_by_role("link", name="Abrir cobrança e conciliação")).to_be_visible()

    # caixa: recebido e forma de pagamento; período inválido é recusado sem derrubar a tela
    page.goto(url(world, "financeiro/caixa"))
    page.get_by_role("heading", name="Caixa", exact=True).wait_for()
    summary = page.get_by_label("Resumo do período")
    expect(summary).to_contain_text("R$ 30,00")
    expect(page.get_by_label("Por forma de pagamento")).to_contain_text("Pix")
    expect(page.get_by_label("Previsão das próximas 8 semanas")).to_contain_text("R$ 50,00")
    page.goto(url(world, "financeiro/caixa") + "?de=2020-01-01&ate=2026-12-31")
    page.get_by_text("Período inválido (máximo de um ano).").wait_for()
    # CSV: o arquivo traz reais e nada de fórmula; data inválida é recusada
    page.goto(url(world, "financeiro/caixa"))
    href = page.get_by_role("link", name="Baixar CSV").get_attribute("href")
    response = page.request.get(href)
    assert response.status == 200 and response.headers["content-type"].startswith("text/csv")
    body = response.text()
    assert "total;" in body and "30.00" in body and "semana;" in body
    unit = href.split("unidade=")[1].split("&")[0]
    assert page.request.get(url(world, "financeiro/caixa/csv") + f"?unidade={unit}&de=nao-e-data").status == 400


def test_other_company_cannot_open_cash_or_csv(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dono-b")
    other = world["accounts"]["a"]["id"]
    assert page.goto(f"/empresas/{other}/financeiro/caixa").status == 404
    assert page.request.get(f"/empresas/{other}/financeiro/caixa/csv?unidade={uuid.uuid4()}").status == 404
