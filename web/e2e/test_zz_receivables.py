"""Contas a receber: conta avulsa, orçamento aprovado cobrado em sinal e saldo, baixa parcial, estorno e recusas do banco."""
import uuid

from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import press, register
from test_operations import add_item
from test_sales import add_line, new_quote, url
from test_stock_finance import SAVED, prepare


def card(page, title):
    return page.locator("li", has_text=title).first


def test_receivable_flow_from_quote_to_reversal(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    tenant = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:6]
    # conta avulsa
    page.goto(url(world, "financeiro/recebiveis"))
    page.get_by_role("heading", name="Contas a receber", exact=True).wait_for()
    form = page.locator("form", has=page.get_by_role("button", name="Criar conta"))
    form.get_by_label("Descrição").fill(f"Avulso {marker}")
    form.get_by_label("Valor (R$)").fill("50,00")
    press(page, form.get_by_role("button", name="Criar conta"))
    page.get_by_text(SAVED).wait_for()
    row = card(page, f"Avulso {marker}")
    expect(row).to_contain_text("R$ 0,00 / R$ 50,00")
    # baixa parcial, depois o restante; excesso é recusado pelo banco
    pay = row.locator("form", has=page.get_by_role("button", name="Registrar baixa")).first
    pay.get_by_label("Valor (R$)").fill("20,00")
    press(page, pay.get_by_role("button", name="Registrar baixa"))
    page.get_by_text(SAVED).wait_for()
    row = card(page, f"Avulso {marker}")
    expect(row).to_contain_text("R$ 20,00 / R$ 50,00")
    expect(row).to_contain_text("Parcial")
    pay = row.locator("form", has=page.get_by_role("button", name="Registrar baixa")).first
    pay.get_by_label("Valor (R$)").fill("30,01")
    press(page, pay.get_by_role("button", name="Registrar baixa"))
    page.get_by_text("O banco recusou").wait_for()
    assert backend.sql("select paid_cents from public.receivables where tenant_id = %s and title = %s", [tenant, f"Avulso {marker}"]) == [(2000,)]
    # valor inválido não chega ao banco
    pay = card(page, f"Avulso {marker}").locator("form", has=page.get_by_role("button", name="Registrar baixa")).first
    pay.get_by_label("Valor (R$)").fill("0")
    press(page, pay.get_by_role("button", name="Registrar baixa"))
    page.get_by_text("Confira os dados informados.").wait_for()
    # a baixa aparece no financeiro, mas só se estorna pela conta: estornar o lançamento direto deixaria o saldo errado
    page.goto(url(world, "financeiro"))
    paid = page.locator("li", has_text="Baixa de conta a receber").first
    paid.wait_for()
    assert paid.get_by_role("button", name="Estornar").count() == 0
    page.goto(url(world, "financeiro/recebiveis"))
    # estorno da baixa devolve o saldo e o lançamento espelhado entra no ledger
    press(page, card(page, f"Avulso {marker}").get_by_role("button", name="Estornar baixa"))
    page.get_by_text(SAVED).wait_for()
    expect(card(page, f"Avulso {marker}")).to_contain_text("R$ 0,00 / R$ 50,00")
    assert backend.sql("""select count(*) from public.ledger_entries where tenant_id = %s
                          and source_type = 'receivable_reversal'""", [tenant])[0][0] >= 1
    # orçamento aprovado vira cobrança pelo total
    register(page, world, f"Cliente {marker}")
    add_item(page, world, f"Banho {marker}", price="80,00", duration="60")
    page.get_by_text(SAVED).wait_for()
    new_quote(page, world, marker)
    add_line(page, item=f"Banho {marker} (R$ 80,00)", quantity="2")
    page.get_by_text(SAVED).wait_for()
    press(page, page.get_by_role("button", name="Marcar como enviado"))
    page.get_by_text("Enviado ao cliente").first.wait_for()
    press(page, page.get_by_role("button", name="Registrar aprovação"))
    page.get_by_text("Aprovado").first.wait_for()
    page.goto(url(world, "financeiro/recebiveis"))
    page.get_by_text("Orçamentos aprovados sem cobrança").wait_for()
    quote = page.locator("li", has_text=f"Cliente {marker}").first
    press(page, quote.get_by_role("button", name="Gerar cobrança"))
    page.get_by_text(SAVED).wait_for()
    row = card(page, "Cobrança do orçamento")
    expect(row).to_contain_text("R$ 160,00")
    # a mesma cobrança não se gera de novo: o orçamento sai da lista
    assert page.locator("li", has_text=f"Cliente {marker}").get_by_role("button", name="Gerar cobrança").count() == 0
    assert backend.sql("select count(*) from public.receivables where tenant_id = %s and source_type = 'quote' and status <> 'cancelled'", [tenant])[0][0] >= 1


def test_another_company_cannot_open_receivables(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dono-b")
    page.goto(url(world, "financeiro/recebiveis", key="a"))
    expect(page.get_by_text("Contas a receber", exact=True)).to_have_count(0)
