"""Materiais da ordem de serviço: receita → baixa → custo e margem → devolução, e a recusa por saldo."""
import uuid

from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import press
from test_operations import add_item
from test_sales import SAVED, add_line, new_quote, prepare as prepare_sales, start, url
from test_stock_finance import prepare


def on_hand(backend, tenant, product):
    """Saldo do produto desta execução (a empresa pode ter outros itens de testes anteriores)."""
    return float(backend.sql("select s.on_hand from public.stock_items s join public.catalog_items c on c.tenant_id = s.tenant_id "
                             "and c.id = s.catalog_item_id where s.tenant_id = %s and c.name = %s", [tenant, product])[0][0])


def test_recipe_materials_cost_margin_and_return(backend, world, page):
    marker = start(page, backend, world)
    prepare(backend, world)  # liga estoque e financeiro
    tenant = world["accounts"]["a"]["id"]
    product = f"Shampoo {marker}"
    add_item(page, world, product, kind="product", price="30,00", duration="")
    page.get_by_text(SAVED).wait_for()
    page.goto(url(world, "estoque"))
    form = page.locator("form", has=page.get_by_role("button", name="Começar a controlar"))
    form.get_by_label("Produto").select_option(label=product)
    press(page, form.get_by_role("button", name="Começar a controlar"))
    page.get_by_text(SAVED).wait_for()
    f = page.locator("form", has=page.get_by_role("button", name="Registrar", exact=True))
    f.get_by_label("Produto").select_option(label=product)
    f.get_by_label("Tipo de movimento").select_option(label="Entrada (recebimento)")
    f.get_by_label("Quantidade").fill("10")
    expect(f.get_by_label("Quantidade")).to_have_value("10")
    press(page, f.get_by_role("button", name="Registrar", exact=True))
    page.get_by_text(f"{product}").first.wait_for()
    expect(page.get_by_label("Últimos movimentos")).to_contain_text("10")
    assert on_hand(backend, tenant, product) == 10
    # custo médio vem das compras; aqui o dado de partida é gravado direto (as compras têm teste próprio)
    backend.sql("insert into public.stock_rules (tenant_id, unit_id, stock_item_id, avg_cost_cents) "
                "select s.tenant_id, s.unit_id, s.id, 2000 from public.stock_items s join public.catalog_items c on c.tenant_id = s.tenant_id "
                "and c.id = s.catalog_item_id where s.tenant_id = %s and c.name = %s", [tenant, product])

    # receita do serviço: 0,25 de shampoo por banho
    page.goto(url(world, "catalogo/receitas"))
    page.get_by_role("heading", name="Receitas de serviço", exact=True).wait_for()
    recipe = page.locator("form", has_text=f"Banho {marker}")
    recipe.get_by_label("Material").first.select_option(label=product)
    recipe.get_by_label("Quantidade por unidade do serviço").first.fill("0,25")
    press(page, recipe.get_by_role("button", name="Salvar receita"))
    page.get_by_text(SAVED).wait_for()
    assert backend.sql("select r.qty from public.service_recipes r join public.catalog_items c on c.tenant_id = r.tenant_id "
                       "and c.id = r.material_item_id where r.tenant_id = %s and c.name = %s", [tenant, product]) == [(0.25,)]

    # orçamento de 2 banhos aprovado → ordem → em execução
    new_quote(page, world, marker)
    add_line(page, item=f"Banho {marker} (R$ 80,00)", quantity="2")
    page.get_by_text("Total: R$ 160,00").wait_for()
    sent = page.locator("form", has=page.get_by_role("button", name="Marcar como enviado"))
    sent.get_by_label("Validade em dias").fill("10")
    press(page, sent.get_by_role("button", name="Marcar como enviado"))
    page.get_by_text("Enviado ao cliente").first.wait_for()
    press(page, page.get_by_role("button", name="Registrar aprovação"))
    page.get_by_text("Aprovado").first.wait_for()
    press(page, page.get_by_role("button", name="Gerar ordem de serviço"))
    page.get_by_role("heading", name="Ordens de serviço", exact=True).wait_for()
    mine = page.locator("li", has_text=f"Cliente {marker}")
    press(page, mine.get_by_role("button", name="Iniciar"))
    expect(mine).to_contain_text("Em execução")

    # materiais da ordem: a receita expande para 0,5 e a margem sai do custo congelado
    mine.get_by_role("link", name="Materiais e margem").click()
    page.get_by_role("heading", name="Materiais da ordem", exact=True).wait_for()
    press(page, page.get_by_role("button", name="Baixar materiais da receita"))
    page.get_by_text(SAVED).wait_for()
    expect(page.get_by_label("Materiais lançados")).to_contain_text(f"{product} × 0.5")
    margin = page.get_by_label("Custo e margem parcial")
    expect(margin).to_contain_text("R$ 10,00")   # 0,5 × R$ 20,00
    expect(margin).to_contain_text("R$ 150,00")  # R$ 160,00 − R$ 10,00
    assert on_hand(backend, tenant, product) == 9.5
    # a receita não se aplica duas vezes: o botão some e o banco recusaria
    assert page.get_by_role("button", name="Baixar materiais da receita").count() == 0

    # saldo insuficiente: nada muda
    manual = page.locator("form", has=page.get_by_role("button", name="Baixar materiais informados"))
    manual.get_by_label(f"{product} (saldo 9.5)").fill("50")
    press(page, manual.get_by_role("button", name="Baixar materiais informados"))
    page.get_by_text("Não há saldo suficiente em estoque para este material.").wait_for()
    assert on_hand(backend, tenant, product) == 9.5

    # devolução com motivo: estoque volta, custo sai da margem, e não devolve duas vezes
    line = page.get_by_label("Materiais lançados").locator("li", has_text=product)
    line.get_by_label("Motivo da devolução").fill("sobrou na bancada")
    press(page, line.get_by_role("button", name="Devolver ao estoque"))
    page.get_by_text(SAVED).wait_for()
    assert on_hand(backend, tenant, product) == 10
    expect(page.get_by_label("Custo e margem parcial")).to_contain_text("R$ 160,00")
    assert page.get_by_role("button", name="Devolver ao estoque").count() == 0
    assert backend.sql("select count(*) from public.stock_movements m join public.stock_items s on s.tenant_id = m.tenant_id and s.id = m.stock_item_id "
                       "join public.catalog_items c on c.tenant_id = s.tenant_id and c.id = s.catalog_item_id "
                       "where m.tenant_id = %s and c.name = %s and m.source_type = 'work_order_material_return'", [tenant, product])[0][0] == 1
