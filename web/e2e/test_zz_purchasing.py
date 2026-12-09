"""Compras e contas a pagar: necessidade → cotação → pedido → recebimento no estoque → conta a pagar → pagamento → caixa."""
import re
import uuid

from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import press
from test_operations import add_item
from test_sales import url
from test_stock_finance import SAVED, prepare


def saved(page):
    """Espera a gravação terminar e recarrega a página: o aviso «Salvo.» da gravação anterior pode ainda estar na tela
    e a lista nova pode demorar a chegar, então só o que a página mostra depois de recarregar prova o resultado.

    Se a gravação foi recusada, o aviso de erro aparece antes e o teste para com ele."""
    page.wait_for_load_state("networkidle")
    expect(page.locator("main p[role=alert]")).to_have_count(0)
    page.reload()
    page.wait_for_load_state("networkidle")


def test_purchasing_cycle_into_stock_payables_and_cash(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    tenant = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:6]
    product = f"Ração {marker}"
    supplier = f"Fornecedor {marker}"
    add_item(page, world, product, kind="product", price="30,00", duration="")
    saved(page)
    page.goto(url(world, "estoque"))
    form = page.locator("form", has=page.get_by_role("button", name="Começar a controlar"))
    form.get_by_label("Produto").select_option(label=product)
    press(page, form.get_by_role("button", name="Começar a controlar"))
    saved(page)

    # cadastro: fornecedor, preço e regra de estoque mínimo
    page.goto(url(world, "estoque/compras"))
    page.get_by_role("heading", name="Compras", exact=True).wait_for()
    new = page.get_by_label("Novo fornecedor")
    new.get_by_label("Nome").fill(supplier)
    press(page, new.get_by_role("button", name="Salvar fornecedor"))
    saved(page)
    price = page.get_by_label("Preço do fornecedor")
    price.get_by_label("Fornecedor").select_option(label=supplier)
    price.get_by_label("Produto").select_option(label=product)
    price.get_by_label("Preço unitário (R$)").fill("8,00")
    press(page, price.get_by_role("button", name="Salvar preço"))
    saved(page)
    page.reload()  # assenta a página do salvamento anterior antes de digitar na regra
    rule = page.get_by_label("Regras de estoque").locator("li", has_text=product)
    rule.get_by_label("Estoque mínimo").fill("5")
    expect(rule.get_by_label("Estoque mínimo")).to_have_value("5")
    press(page, rule.get_by_role("button", name="Salvar regra"))
    saved(page)

    # necessidade: saldo 0 abaixo do mínimo, com o melhor fornecedor sugerido
    page.reload()
    expect(page.get_by_label("Regras de estoque").locator("li", has_text=product).get_by_label("Estoque mínimo")).to_have_value("5")
    # recarrega: o aviso «Salvo.» da gravação anterior pode ainda estar na tela e não prova que a regra foi gravada
    page.goto(url(world, "estoque/compras"))
    needs = page.get_by_label("O que comprar")
    expect(needs).to_contain_text(product, timeout=20000)
    expect(needs).to_contain_text(supplier, timeout=20000)
    needs.get_by_label("Quantidade").fill("10")
    press(page, needs.get_by_role("button", name="Pedir cotação dos marcados"))
    saved(page)

    # cotação e adjudicação
    quotes = page.get_by_label("Cotações abertas")
    quotes.get_by_label(re.compile("Preço unitário · ")).first.fill("8,00")
    press(page, quotes.get_by_role("button", name="Registrar cotação"))
    saved(page)
    expect(page.get_by_label("Comparar e adjudicar")).to_contain_text("menor preço")
    order = page.get_by_label("Pedidos de compra").locator("article", has_text=supplier)
    for _ in range(3):  # o clique pode cair numa página ainda trocando de lista; adjudicar de novo é inofensivo
        award = page.get_by_label("Comparar e adjudicar").get_by_role("button", name="Gerar pedidos")
        if award.count() == 0:
            break
        with page.expect_response(lambda r: r.request.method == "POST") as posted:
            award.click()
        answer = posted.value
        page.wait_for_load_state("networkidle")
        print("DIAG award", answer.status, answer.url, dict(answer.headers).get("x-action-redirect"), page.url,
              page.locator("main p[role=status], main p[role=alert]").all_inner_texts())
        saved(page)
        if order.count() > 0:
            break
    expect(order).to_contain_text("R$ 80,00")

    # recebimento parcial → estoque; depois o resto
    recv = order.get_by_label("Receber mercadoria")
    recv.get_by_label(re.compile("Chegou")).fill("4")
    recv.get_by_label("Número da nota").fill("NF-1")
    press(page, recv.get_by_role("button", name="Receber no estoque"))
    saved(page)
    assert backend.sql("select on_hand from public.stock_items where tenant_id = %s and catalog_item_id = (select id from public.catalog_items where tenant_id = %s and name = %s)", [tenant, tenant, product]) == [(4,)]
    expect(page.get_by_label("Pedidos de compra").locator("article", has_text=supplier)).to_contain_text("Recebido em parte")
    recv = page.get_by_label("Pedidos de compra").locator("article", has_text=supplier).get_by_label("Receber mercadoria")
    recv.get_by_label(re.compile("Chegou")).fill("7")  # acima do que falta: o banco recusa
    press(page, recv.get_by_role("button", name="Receber no estoque"))
    page.get_by_text("A quantidade passa do que ainda falta receber ou o valor passa do saldo.").wait_for()
    recv = page.get_by_label("Pedidos de compra").locator("article", has_text=supplier).get_by_label("Receber mercadoria")
    recv.get_by_label(re.compile("Chegou")).fill("6")
    press(page, recv.get_by_role("button", name="Receber no estoque"))
    saved(page)
    expect(page.get_by_label("Pedidos de compra").locator("article", has_text=supplier)).to_contain_text("Recebido")
    assert backend.sql("select on_hand from public.stock_items where tenant_id = %s and catalog_item_id = (select id from public.catalog_items where tenant_id = %s and name = %s)", [tenant, tenant, product]) == [(10,)]

    # contas a pagar: o primeiro recebimento (R$ 32,00) vira conta; o segundo continua na fila
    page.goto(url(world, "financeiro/pagar"))
    pending = page.get_by_label("Recebido sem conta a pagar")
    expect(pending).to_contain_text(supplier)
    press(page, pending.get_by_label(re.compile(f"{supplier} .*32,00")).get_by_role("button", name="Lançar contas a pagar"))
    saved(page)
    row = page.get_by_label("Contas").locator("li", has_text=f"Compra {supplier}")
    expect(row).to_contain_text("R$ 32,00")
    pay = row.get_by_label("Registrar pagamento")
    pay.get_by_label("Valor (R$)").fill("12,00")
    press(page, pay.get_by_role("button", name="Registrar pagamento"))
    saved(page)
    expect(page.get_by_label("Resumo das contas a pagar")).to_contain_text("R$ 12,00")

    # caixa: o pagamento aparece como saída e reduz o saldo do período
    page.goto(url(world, "financeiro/caixa"))
    summary = page.get_by_label("Resumo do período")
    expect(summary).to_contain_text("Pago a fornecedores e contas")
    expect(summary).to_contain_text("R$ 12,00")
    assert backend.sql("select count(*) from public.ledger_entries where tenant_id = %s and source_type = 'payable_payment'", [tenant])[0][0] == 1
