"""Telas de Estoque e Financeiro: saldo, movimentos sem duplicar, lançamentos, estorno e recebimento de ordem."""
import re
import uuid

from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import fetch, signed_in
from test_customers import press, register
from test_operations import add_item
from test_sales import MODULES, add_line, new_quote, prepare as prepare_sales, url
from test_team_panels import entitle

SAVED = "Salvo."


def prepare(backend, world, key="a"):
    prepare_sales(backend, world, key)
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key in ('inventory', 'finance')")
    owner = world["ids"]["dona-a" if key == "a" else "dono-b"]
    for module in ("inventory", "finance"):
        entitle(backend, world, key, {"key": module})
        backend.sql("select public.set_tenant_module(%s, %s, true)", [world["accounts"][key]["id"], module], user=owner)


def test_stock_balance_movements_and_duplicates(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    marker = uuid.uuid4().hex[:6]
    add_item(page, world, f"Ração {marker}", kind="product", price="30,00", duration="")
    page.get_by_text(SAVED).wait_for()
    page.goto(url(world, "estoque"))
    form = page.locator("form", has=page.get_by_role("button", name="Começar a controlar"))
    form.get_by_label("Produto").select_option(label=f"Ração {marker}")
    press(page, form.get_by_role("button", name="Começar a controlar"))
    page.get_by_text(SAVED).wait_for()
    tenant = world["accounts"]["a"]["id"]

    def move(kind, quantity):
        f = page.locator("form", has=page.get_by_role("button", name="Registrar", exact=True))
        expect(f.get_by_label("Quantidade")).to_have_value("")
        f.get_by_label("Tipo de movimento").select_option(label=kind)
        f.get_by_label("Quantidade").fill(quantity)
        expect(f.get_by_label("Quantidade")).to_have_value(quantity)
        press(page, f.get_by_role("button", name="Registrar", exact=True))

    move("Entrada (recebimento)", "10")
    page.get_by_text(SAVED).wait_for()
    page.get_by_text("saldo 10").wait_for()
    move("Saída por venda", "4")
    page.get_by_text("saldo 6").wait_for()
    # saída maior que o saldo: recusada, saldo intacto
    move("Saída por consumo", "7")
    page.get_by_text("Saldo insuficiente").wait_for()
    assert backend.sql("select on_hand from public.stock_items where tenant_id = %s", [tenant]) == [(6,)]
    # quantidade inválida não chega ao banco
    move("Entrada (recebimento)", "0")
    page.get_by_text("Confira os dados informados.").wait_for()
    assert backend.sql("select count(*) from public.stock_movements where tenant_id = %s", [tenant])[0][0] == 2
    # o mesmo formulário enviado duas vezes não duplica o movimento
    key = backend.sql("select source_id from public.stock_movements where tenant_id = %s limit 1", [tenant])[0][0]
    stock_id = backend.sql("select id from public.stock_items where tenant_id = %s", [tenant])[0][0]
    unit_id = backend.sql("select unit_id from public.stock_items where tenant_id = %s", [tenant])[0][0]
    page.goto(url(world, "estoque"))
    page.evaluate("""([key]) => { document.querySelector('input[name=key]').value = key; }""", [key])
    f = page.locator("form", has=page.get_by_role("button", name="Registrar", exact=True))
    f.get_by_label("Quantidade").fill("5")
    press(page, f.get_by_role("button", name="Registrar", exact=True))
    page.get_by_text("Este lançamento já foi registrado. Nada foi duplicado.").wait_for()
    assert backend.sql("select on_hand from public.stock_items where tenant_id = %s", [tenant]) == [(6,)]
    assert stock_id and unit_id


def cents(page):
    """Saldo exibido na tela, em centavos."""
    text = page.get_by_text("Saldo da unidade:").first.inner_text()
    m = re.search(r"R\$\s*(-?)([\d.]+),(\d\d)", text)
    return (-1 if m.group(1) else 1) * int(m.group(2).replace(".", "") + m.group(3))


def brl(value):
    sign = "-" if value < 0 else ""
    whole, frac = divmod(abs(value), 100)
    return f"Saldo da unidade: {sign}R$ {whole:,}".replace(",", ".") + f",{frac:02d}"


def test_ledger_reversal_duplicates_and_order_payment(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    marker = uuid.uuid4().hex[:6]
    tenant = world["accounts"]["a"]["id"]
    # lançamento manual (o mundo é compartilhado: os saldos são relativos ao ponto de partida)
    page.goto(url(world, "financeiro"))
    page.get_by_text("Saldo da unidade:").wait_for()
    base = cents(page)
    reversed_before = page.locator("li", has_text="estornado").count()
    reversals_before = backend.sql("select count(*) from public.ledger_entries where tenant_id = %s and reverses_id is not null", [tenant])[0][0]
    f = page.locator("form", has=page.get_by_role("button", name="Lançar"))
    f.get_by_label("Valor (R$)").fill("100,00")
    press(page, f.get_by_role("button", name="Lançar"))
    page.get_by_text(brl(base + 10000)).wait_for()
    f = page.locator("form", has=page.get_by_role("button", name="Lançar"))
    expect(f.get_by_label("Valor (R$)")).to_have_value("")
    f.get_by_label("Sentido").select_option(label="Saída")
    f.get_by_label("Valor (R$)").fill("30,00")
    press(page, f.get_by_role("button", name="Lançar"))
    page.get_by_text(brl(base + 7000)).wait_for()
    # valor zero e negativo não passam
    for bad in ("0", "-5"):
        f = page.locator("form", has=page.get_by_role("button", name="Lançar"))
        expect(f.get_by_label("Valor (R$)")).to_have_value("")
        f.get_by_label("Valor (R$)").fill(bad)
        press(page, f.get_by_role("button", name="Lançar"))
        page.get_by_text("Confira os dados informados.").wait_for()
    # estorno devolve o saldo e não se estorna duas vezes
    press(page, page.locator("li", has_text="R$ 30,00").first.get_by_role("button", name="Estornar"))
    page.get_by_text(brl(base + 10000)).wait_for()
    assert page.locator("li", has_text="estornado").count() == reversed_before + 1
    assert backend.sql("select count(*) from public.ledger_entries where tenant_id = %s and reverses_id is not null", [tenant])[0][0] == reversals_before + 1
    # recebimento de ordem concluída com orçamento aprovado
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
    press(page, page.get_by_role("button", name="Gerar ordem de serviço"))
    page.get_by_role("heading", name="Ordens de serviço", exact=True).wait_for()
    press(page, page.get_by_role("button", name="Iniciar"))
    page.get_by_text("Em execução").wait_for()
    press(page, page.get_by_role("button", name="Concluir"))
    page.locator("li", has_text=f"Cliente {marker}").get_by_text("Concluída").wait_for()
    page.goto(url(world, "financeiro"))
    page.get_by_text("Ordens concluídas a receber").wait_for()
    mine = page.locator("li", has_text=f"Cliente {marker}")
    received_before = backend.sql("select count(*) from public.ledger_entries where tenant_id = %s and source_type = 'work_order'", [tenant])[0][0]
    press(page, mine.get_by_role("button", name="Registrar recebimento"))
    page.get_by_text(brl(base + 10000 + 16000)).wait_for()
    # o recebimento não se repete: a ordem sai da lista
    assert mine.count() == 0 or mine.get_by_role("button", name="Registrar recebimento").count() == 0
    assert backend.sql("select count(*) from public.ledger_entries where tenant_id = %s and source_type = 'work_order'", [tenant])[0][0] == received_before + 1


def test_another_company_cannot_open_these_screens(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dono-b")
    for section in ("estoque", "financeiro"):
        assert page.goto(url(world, section, "a")).status == 404, section
