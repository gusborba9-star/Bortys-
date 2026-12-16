"""Central de Links nas telas: cobrança e acompanhamento da ordem, o cliente sem login e o que a equipe vê. O nome começa com zzz de
propósito: o link de cobrança deixa recebível e tentativa no mundo compartilhado, que `test_zz_payments` contaria."""
import re
import uuid

from playwright.sync_api import expect

from test_app import signed_in
from test_stock_finance import prepare

LINK = re.compile(r"/link/([0-9a-f]{64})$")


def press(page, button):
    with page.expect_response(lambda r: r.request.method == "POST"):
        button.click()
    page.wait_for_load_state("networkidle")


def seed(backend, world):
    tenant = world["accounts"]["a"]["id"]
    owner = world["ids"]["dona-a"]
    unit = backend.sql("select id::text from public.units where tenant_id = %s and state = 'active' order by created_at limit 1", [tenant])[0][0]
    title = f"Cobrança {uuid.uuid4().hex[:6]}"
    due = backend.sql("select (app.tenant_today(%s) + 5)::text", [tenant])[0][0]
    rec = backend.sql("select public.open_receivable(%s, %s, 'manual', null, 'charge', %s, 5000, %s::date, null)::text",
                      [tenant, unit, title, due], user=owner)[0][0]
    return tenant, unit, title, rec


def test_charge_link_staff_creates_customer_sees_balance_and_nothing_pays_without_the_provider(backend, world, page, browser, app):
    prepare(backend, world)
    tenant, unit, title, rec = seed(backend, world)
    signed_in(page, world, "dona-a")
    page.goto(f"/empresas/{tenant}/financeiro/recebiveis?unidade={unit}")
    item = page.locator("li", has_text=title)
    item.locator("summary", has_text="Link de cobrança").click()
    item.get_by_label("Valor parcial (deixe vazio para cobrar o saldo)").fill("20,00")
    press(page, item.get_by_role("button", name="Gerar link de cobrança"))
    card = page.get_by_role("status", name="Link gerado")
    card.wait_for()
    token = LINK.search(card.get_by_label("Endereço do link").input_value()).group(1)
    expect(card).to_contain_text("O Bortys não envia este link por conta própria")
    # o banco guarda só o resumo do código
    assert backend.sql("select count(*) from public.document_links where tenant_id = %s and token_hash = %s", [tenant, token])[0][0] == 0
    # compartilhar é anotação da equipe
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    card.get_by_role("button", name="Copiar link").click()
    card.get_by_text("Anotado como compartilhado").wait_for()
    assert backend.sql("select share_count, last_shared_how from public.document_links where tenant_id = %s and subject_id = %s", [tenant, rec]) == [(1, "copy")]
    # o cliente, no celular e sem login
    context = browser.new_context(base_url=app, viewport={"width": 375, "height": 700})
    customer = context.new_page()
    customer.goto(f"/link/{token}")
    customer.get_by_role("heading", name="Sua cobrança").wait_for()
    expect(customer.locator("main")).to_contain_text("R$ 50,00")
    expect(customer.locator("main")).to_contain_text("R$ 20,00")
    expect(customer.locator("main")).to_contain_text("pagamento parcial")
    assert customer.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    # a página do cliente não traz o painel interno nem o código de outro link
    assert customer.get_by_text("Margem").count() == 0
    accounts = backend.sql("select count(*) from public.provider_accounts where tenant_id = %s and channel = 'payments' and status = 'active'", [tenant])[0][0]
    if accounts == 0:
        expect(customer.locator("main")).to_contain_text("O pagamento online ainda não está disponível")
        assert customer.get_by_role("button", name="Pagar", exact=True).count() == 0
    # voltar para a página não baixa a cobrança
    customer.reload()
    assert backend.sql("select status, paid_cents from public.receivables where id = %s", [rec]) == [("open", 0)]
    # a Central lista o link, com o poder dele, e a equipe revoga
    page.goto(f"/empresas/{tenant}/links?unidade={unit}")
    row = page.locator("li", has_text="Cobrança").filter(has_text="valor parcial").first
    expect(row).to_contain_text("Pode pedir o pagamento")
    expect(row).to_contain_text("aberto 2 vez(es)")
    row.get_by_label("Motivo").fill("enviado ao cliente errado")
    press(page, row.get_by_role("button", name="Revogar"))
    page.get_by_text("Link revogado.").wait_for()
    customer.goto(f"/link/{token}")
    customer.get_by_role("heading", name="Link indisponível").wait_for()
    context.close()


def test_order_tracking_link_is_read_only_and_takes_a_short_message(backend, world, page, browser, app):
    prepare(backend, world)
    tenant = world["accounts"]["a"]["id"]
    owner = world["ids"]["dona-a"]
    unit = backend.sql("select id::text from public.units where tenant_id = %s and state = 'active' order by created_at limit 1", [tenant])[0][0]
    person = str(uuid.uuid4())
    backend.sql("insert into public.customers (tenant_id, id, name) values (%s, %s, 'Cliente do acompanhamento')", [tenant, person])
    order = backend.sql("insert into public.work_orders (tenant_id, unit_id, customer_id) values (%s, %s, %s) returning id::text", [tenant, unit, person])[0][0]
    signed_in(page, world, "dona-a")
    page.goto(f"/empresas/{tenant}/ordens")
    item = page.locator("li").filter(has=page.locator("summary", has_text="Link de acompanhamento para o cliente")).first
    item.locator("summary").click()
    press(page, item.get_by_role("button", name="Gerar link de acompanhamento"))
    card = page.get_by_role("status", name="Link gerado")
    card.wait_for()
    token = LINK.search(card.get_by_label("Endereço do link").input_value()).group(1)
    context = browser.new_context(base_url=app, viewport={"width": 375, "height": 700})
    customer = context.new_page()
    customer.goto(f"/link/{token}")
    customer.get_by_role("heading", name="Acompanhamento do serviço").wait_for()
    expect(customer.locator("main")).not_to_contain_text("Margem")
    expect(customer.locator("main")).not_to_contain_text("Custo")
    customer.get_by_label("Seu recado").fill("Posso trocar o horário?")
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Enviar recado").click()
    customer.get_by_text("Recado enviado.").wait_for()
    assert backend.sql("select count(*) from public.document_link_events where tenant_id = %s and kind = 'customer_message'", [tenant])[0][0] >= 1
    # o recado aparece no histórico da empresa, e a ordem não mudou
    page.goto(f"/empresas/{tenant}/links?unidade={unit}")
    page.get_by_role("link", name="Ver histórico").first.click()
    page.get_by_text("Posso trocar o horário?").wait_for()
    assert backend.sql("select status from public.work_orders where id = %s", [order]) == [("open",)]
    context.close()
