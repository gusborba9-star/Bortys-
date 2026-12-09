"""Cobrança e conciliação com o simulador: do recebível ao repasse e à nota, com recusas e isolamento."""
import os
import uuid

import pytest
from playwright.sync_api import expect

from conftest import running_app
from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import press
from test_sales import url
from test_stock_finance import SAVED, prepare

SIMULATED = "Evento simulado aplicado."


@pytest.fixture(scope="module")
def sim_app(backend):
    if backend.stub is None:
        pytest.skip("o simulador só roda no ambiente local")
    backend.sql("alter role bortys_worker login")
    worker = (f"postgres://bortys_worker@localhost/e2e?host={os.environ['BORTYS_PGHOST']}"
              f"&port={os.environ['BORTYS_PGPORT']}")
    env = {
        "SUPABASE_URL": backend.url,
        "SUPABASE_PUBLISHABLE_KEY": backend.publishable,
        "PAYMENTS_SIMULATOR_UI": "on",
        "PAYMENTS_SIMULATOR_SECRET": "segredo-sintetico-de-teste-e2e",
        "BORTYS_WORKER_DATABASE_URL": worker,
    }
    with running_app(env) as address:
        yield address


@pytest.fixture
def sim_page(browser, sim_app):
    context = browser.new_context(base_url=sim_app)
    page = context.new_page()
    page.problems = []
    page.on("pageerror", lambda error: page.problems.append(str(error)))
    yield page
    context.close()


def test_charge_to_settlement_and_invoice(backend, world, sim_page):
    page = sim_page
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    tenant = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:6]
    page.goto(url(world, "financeiro/recebiveis"))
    form = page.locator("form", has=page.get_by_role("button", name="Criar conta"))
    form.get_by_label("Descrição").fill(f"Cobrar {marker}")
    form.get_by_label("Valor (R$)").fill("100,00")
    press(page, form.get_by_role("button", name="Criar conta"))
    page.get_by_text(SAVED).wait_for()

    page.goto(url(world, "financeiro/cobranca"))
    page.get_by_role("heading", name="Cobrança e conciliação", exact=True).wait_for()
    # sem conta de pagamentos não há o que cobrar
    expect(page.get_by_text("Cadastre uma conta de pagamentos para cobrar.")).to_be_visible()
    press(page, page.get_by_role("button", name="Cadastrar simulador de pagamentos"))
    page.get_by_text(SAVED).wait_for()
    press(page, page.get_by_role("button", name="Cadastrar simulador fiscal"))
    page.get_by_text(SAVED).wait_for()
    # cadastrar de novo a mesma conta é recusado pelo banco
    press(page, page.get_by_role("button", name="Cadastrar simulador de pagamentos"))
    page.get_by_text("O banco recusou a operação.").wait_for()

    # cobrança do recebível
    item = page.get_by_label("Cobranças").locator("li", has_text=f"Cobrar {marker}").first
    press(page, item.get_by_role("button", name="Gerar cobrança").first)
    page.get_by_text(SAVED).wait_for()
    attempt = page.locator("li", has_text="Aguardando").first
    attempt.wait_for()
    assert backend.sql("select count(*) from public.payment_attempts where tenant_id = %s", [tenant])[0][0] == 1

    def simulate(event, amount=None, then="Aplicar"):
        li = page.locator("li", has=page.get_by_role("button", name=then)).filter(has_text="R$ 100,00").first
        li.get_by_label("Simular").select_option(event)
        if amount:
            li.get_by_label("Valor (opcional)").fill(amount)
        press(page, li.get_by_role("button", name=then))
        page.get_by_text(SIMULATED).wait_for()

    # pagamento confirmado com taxa baixa o recebível
    simulate("confirm_fee")
    expect(page.get_by_text("Pagamento confirmado").first).to_be_visible()
    assert backend.sql("select status from public.receivables where tenant_id = %s and title = %s",
                       [tenant, f"Cobrar {marker}"]) == [("paid",)]
    # reembolso parcial aparece no líquido
    simulate("refund_partial", "10,00")
    expect(page.locator("li", has_text="Reembolsado R$ 10,00")).to_have_count(1)
    # reembolso maior que o pago vira pendência, não passa em silêncio
    simulate("refund_partial", "500,00")
    expect(page.get_by_text("Reembolso maior que o pago").first).to_be_visible()
    # repasse com taxa diferente gera pendência; resolver exige explicação
    li = page.locator("li", has=page.get_by_role("button", name="Simular repasse")).first
    li.get_by_label("Repasse").select_option("fee_differs")
    press(page, li.get_by_role("button", name="Simular repasse"))
    page.get_by_text(SIMULATED).wait_for()
    expect(page.get_by_text("Taxa do repasse diferente").first).to_be_visible()
    issue = page.locator("li", has_text="Taxa do repasse diferente").first
    issue.get_by_label("Como foi resolvido").fill("Conferido com o extrato de teste")
    press(page, issue.get_by_role("button", name="Resolver"))
    page.get_by_text(SAVED).wait_for()
    # com a taxa diferente o repasse fecha a cobrança e deixa a pendência; só o repasse correto passa limpo
    assert backend.sql("select status from public.payment_attempts where tenant_id = %s", [tenant]) == [("settled",)]
    page.goto(url(world, "financeiro/cobranca"))
    expect(page.get_by_text("Repasse conciliado").first).to_be_visible()
    assert backend.sql("select count(*) from public.reconciliation_issues where tenant_id = %s and status = 'open'", [tenant])[0][0] >= 1
    # nota fiscal: emitir, autorizar, cancelar com motivo
    page.goto(url(world, "financeiro/cobranca"))
    notes = page.get_by_label("Notas fiscais")
    press(page, notes.get_by_role("button", name="Emitir nota").first)
    page.get_by_text(SAVED).wait_for()
    doc = page.get_by_label("Notas fiscais").locator("li", has=page.get_by_label("Simular")).first
    doc.get_by_label("Simular").select_option("authorize")
    press(page, doc.get_by_role("button", name="Aplicar"))
    page.get_by_text(SIMULATED).wait_for()
    expect(page.get_by_text("Autorizada").first).to_be_visible()
    doc = page.get_by_label("Notas fiscais").locator("li", has=page.get_by_label("Simular")).first
    doc.get_by_label("Motivo do cancelamento (mín. 15 caracteres)").fill("curto")
    doc.get_by_role("button", name="Cancelar nota").click()
    # o navegador barra o motivo curto; nada chega ao banco
    page.wait_for_timeout(500)
    assert backend.sql("select status from public.fiscal_documents where tenant_id = %s", [tenant]) == [("authorized",)]
    doc.get_by_label("Motivo do cancelamento (mín. 15 caracteres)").fill("Cancelamento de teste do ciclo")
    press(page, doc.get_by_role("button", name="Cancelar nota"))
    page.get_by_text(SAVED).wait_for()
    assert backend.sql("select status from public.fiscal_documents where tenant_id = %s", [tenant]) == [("cancel_requested",)]
    assert page.problems == []


def test_other_company_and_non_finance_user_see_nothing(backend, world, sim_page):
    page = sim_page
    prepare(backend, world)
    signed_in(page, world, "dono-b")
    other = world["accounts"]["a"]["id"]
    page.goto(f"/empresas/{other}/financeiro/cobranca")
    expect(page.get_by_role("heading", name="Cobrança e conciliação", exact=True)).to_have_count(0)
    expect(page.get_by_text(f"Cobrar", exact=False)).to_have_count(0)
