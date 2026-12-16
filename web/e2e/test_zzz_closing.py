"""Fechamento nas telas: da proposta ao Link de Aceite, o cliente sem login e o que a equipe vê depois. O nome começa com zzz de propósito: o fluxo do sinal deixa recebível e tentativa na empresa A, e os testes de cobrança (zz_payments) contam as tentativas dela, então este roda por último."""
import re
import uuid

from playwright.sync_api import expect

from test_app import signed_in
from test_sales import add_line, new_quote, start, url
from test_stock_finance import prepare

LINK = re.compile(r"/aceite/([0-9a-f]{64})$")


def staff_quote(page, backend, world):
    marker = start(page, backend, world)
    new_quote(page, world, marker)
    add_line(page, description="Revisão completa", price="100,00")
    page.get_by_text("Total: R$ 100,00").wait_for()
    form = page.locator("form", has=page.get_by_role("button", name="Marcar como enviado"))
    with page.expect_response(lambda r: r.request.method == "POST"):
        form.get_by_role("button", name="Marcar como enviado").click()
    page.get_by_text("Enviado ao cliente").first.wait_for()
    return marker, page.url


def press(page, button):
    with page.expect_response(lambda r: r.request.method == "POST"):
        button.click()
    page.wait_for_load_state("networkidle")


def test_link_generated_shared_and_accepted_without_simulating_any_sending(backend, world, page, browser, app):
    marker, quote_url = staff_quote(page, backend, world)
    tenant = world["accounts"]["a"]["id"]
    # 0. regras e termos no quadro: salvar um modelo de termos com duas linhas
    page.goto(url(world, "orcamentos/fechamentos"))
    terms = page.locator("form", has=page.get_by_role("button", name="Salvar nova versão dos termos"))
    terms.get_by_label("Título").fill("Termos da revisão")
    terms.get_by_label("Texto dos termos").fill("Garantia de noventa dias.\nPagamento na entrega.")
    press(page, terms.get_by_role("button", name="Salvar nova versão dos termos"))
    page.get_by_text("Termos salvos.").wait_for()
    # 1. emitir a proposta com esses termos
    page.goto(quote_url)
    page.locator("select[name=terms]").select_option(index=1)
    press(page, page.get_by_role("button", name="Emitir proposta"))
    page.get_by_text("Proposta emitida.").wait_for()
    assert backend.sql("select count(*) from public.quote_proposals where tenant_id = %s", [tenant])[0][0] == 1
    # 2. gerar o link: o código aparece uma vez; ainda não está compartilhado nem enviado
    press(page, page.get_by_role("button", name="Gerar Link de Aceite"))
    card = page.get_by_role("status", name="Link gerado")
    card.wait_for()
    address = card.get_by_label("Endereço do Link de Aceite").input_value()
    token = LINK.search(address).group(1)
    expect(card).to_contain_text("O Bortys não envia este link por conta própria")
    expect(card).not_to_contain_text("Anotado como compartilhado")
    shared_before = backend.sql("select count(*) from public.closing_events where tenant_id = %s and kind = 'link_shared'", [tenant])[0][0]
    # o banco guarda só o resumo do código
    assert backend.sql("select count(*) from public.acceptance_links where tenant_id = %s and token_hash = %s", [tenant, token])[0][0] == 0
    # 3. compartilhar: é uma anotação da equipe, nunca "enviado"
    page.context.grant_permissions(["clipboard-read", "clipboard-write"])
    card.get_by_role("button", name="Copiar link").click()
    card.get_by_text("Anotado como compartilhado").wait_for()
    assert backend.sql("select data ->> 'how' from public.closing_events where tenant_id = %s and kind = 'link_shared' order by seq desc limit 1", [tenant]) == [("copy",)]
    assert backend.sql("select count(*) from public.closing_events where tenant_id = %s and kind = 'link_shared'", [tenant])[0][0] == shared_before + 1
    # 4. o cliente, sem login e com cabeçalhos forjados, abre e aceita
    context = browser.new_context(base_url=app, extra_http_headers={
        "x-forwarded-for": "6.6.6.6", "x-vercel-forwarded-for": "6.6.6.6", "x-bortys-client-ip": "6.6.6.6", "x-bortys-client-ua": "forjado"},
        viewport={"width": 375, "height": 700})
    customer = context.new_page()
    customer.problems = []
    customer.on("console", lambda message: customer.problems.append(message.text) if "Content Security Policy" in message.text else None)
    customer.goto(f"/aceite/{token}")
    customer.get_by_role("heading", name="Sua proposta").wait_for()
    # os termos aparecem com as quebras de linha da empresa (sem estilo em linha, que a CSP recusa)
    assert customer.get_by_text("Garantia de noventa dias.").evaluate("e => getComputedStyle(e).whiteSpace") == "pre-wrap"
    expect(customer.locator("main")).to_contain_text("R$ 100,00")
    expect(customer.locator("main")).to_contain_text("Revisão completa")
    assert "noindex" in customer.locator("meta[name=robots]").get_attribute("content")
    # no celular a página cabe na largura da tela
    assert customer.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    customer.get_by_label("Seu nome completo").fill("Maria Souza")
    customer.get_by_label("Li a proposta e os termos e aceito.").check()
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Aceitar", exact=True).click()
    customer.get_by_role("heading", name="Proposta aceita").wait_for()
    expect(customer.locator("main")).to_contain_text("Aceita por Maria Souza")
    evidence = backend.sql("select evidence from public.acceptances where tenant_id = %s order by accepted_at desc limit 1", [tenant])[0][0]
    # fora da hospedagem que sobrescreve o cabeçalho, nenhum endereço é aceito, e o que o cliente mandou como "x-bortys" é ignorado
    assert evidence["ip_hash"] is None and evidence["source"] == "declared_by_app"
    assert evidence["ua_hash"] is not None
    # 5. a equipe vê o aceite e o histórico, sem mensagem "enviada" em lugar nenhum
    page.goto(quote_url)
    expect(page.locator("main")).to_contain_text("Aceito por Maria Souza")
    expect(page.locator("main")).to_contain_text("Cliente abriu o link pela primeira vez")
    expect(page.locator("main")).to_contain_text("Link compartilhado (declarado pela equipe)")
    expect(page.locator("main")).not_to_contain_text("Mensagem enviada")
    assert customer.problems == []
    context.close()
    assert page.problems == []


def test_unavailable_links_are_uniform_and_tracked_and_changes_can_be_requested(backend, world, page, browser, app):
    marker, quote_url = staff_quote(page, backend, world)
    tenant = world["accounts"]["a"]["id"]
    press(page, page.get_by_role("button", name="Emitir proposta"))
    page.get_by_text("Proposta emitida.").wait_for()
    press(page, page.get_by_role("button", name="Gerar Link de Aceite"))
    card = page.get_by_role("status", name="Link gerado")
    card.wait_for()
    token = LINK.search(card.get_by_label("Endereço do Link de Aceite").input_value()).group(1)
    accepted_before = backend.sql("select count(*) from public.acceptances where tenant_id = %s", [tenant])[0][0]
    context = browser.new_context(base_url=app)
    customer = context.new_page()
    customer.goto(f"/aceite/{token}")
    # pedir um ajuste não aceita nada: só registra o recado
    customer.get_by_label("Seu recado").fill("Pode incluir a limpeza do filtro?")
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Enviar pedido de ajuste").click()
    customer.get_by_text("Pedido enviado. A empresa verá o seu recado.").wait_for()
    assert backend.sql("select count(*) from public.acceptances where tenant_id = %s", [tenant])[0][0] == accepted_before
    # a equipe vê o recado e o quadro destaca
    page.goto(quote_url)
    expect(page.locator("main")).to_contain_text("Pode incluir a limpeza do filtro?")
    page.goto(url(world, "orcamentos/fechamentos"))
    expect(page.locator("main")).to_contain_text("O cliente pediu um ajuste")
    # revogar: o cliente vê a mesma página de qualquer link que não vale, e a equipe fica sabendo da tentativa
    page.goto(quote_url)
    form = page.locator("li", has_text="Ativo").locator("form")
    form.get_by_placeholder("Motivo para revogar").fill("Preço mudou")
    press(page, form.get_by_role("button", name="Revogar"))
    page.get_by_text("Link revogado.").wait_for()
    customer.goto(f"/aceite/{token}")
    revoked = customer.locator("main").inner_text()
    customer.goto(f"/aceite/{'0' * 64}")
    never = customer.locator("main").inner_text()
    customer.goto("/aceite/nao-e-um-codigo")
    malformed = customer.locator("main").inner_text()
    assert revoked == never == malformed and "indisponível" in revoked
    page.goto(quote_url)
    expect(page.locator("main")).to_contain_text("Cliente tentou abrir um link que já não vale")
    context.close()
    assert page.problems == []


def test_deposit_through_the_link_is_paid_only_by_the_signed_provider_event(backend, world, page, browser, app):
    prepare(backend, world)
    try:
        deposit_flow(backend, world, page, browser, app)
    finally:
        # o mundo do teste é compartilhado: a conta de teste deste fluxo não pode sobrar ativa para os testes seguintes
        backend.sql("update public.provider_accounts set status = 'disabled' where provider = 'teste_fechamento'")


def deposit_flow(backend, world, page, browser, app):
    marker, quote_url = staff_quote(page, backend, world)
    tenant = world["accounts"]["a"]["id"]
    press(page, page.get_by_role("button", name="Emitir proposta"))
    page.get_by_text("Proposta emitida.").wait_for()
    press(page, page.get_by_role("button", name="Gerar Link de Aceite"))
    card = page.get_by_role("status", name="Link gerado")
    card.wait_for()
    token = LINK.search(card.get_by_label("Endereço do Link de Aceite").input_value()).group(1)
    context = browser.new_context(base_url=app, viewport={"width": 375, "height": 700})
    customer = context.new_page()
    customer.goto(f"/aceite/{token}")
    customer.get_by_label("Seu nome completo").fill("Maria Souza")
    customer.get_by_label("Li a proposta e os termos e aceito.").check()
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Aceitar", exact=True).click()
    customer.get_by_role("heading", name="Proposta aceita").wait_for()
    # sem sinal aberto a página não mostra seção de sinal
    assert customer.get_by_role("heading", name="Sinal").count() == 0
    # a equipe efetiva e cobra o sinal (recebível do financeiro)
    page.goto(quote_url)
    press(page, page.get_by_role("button", name="Efetivar orçamento"))
    page.get_by_text("Orçamento efetivado.").first.wait_for()
    form = page.locator("form", has=page.get_by_role("button", name="Cobrar sinal"))
    form.get_by_label("Valor do sinal").fill("30,00")
    form.get_by_label("Vence em").fill(backend.sql("select (app.tenant_today(%s) + 5)::text", [tenant])[0][0])
    press(page, form.get_by_role("button", name="Cobrar sinal"))
    page.get_by_text("Sinal cobrado.").first.wait_for()
    rec = backend.sql("select id::text, status from public.receivables where tenant_id = %s and kind = 'deposit'", [tenant])
    assert len(rec) == 1 and rec[0][1] == "open"
    # sem conta de provedor: a página diz que o pagamento online não existe, e nada é fingido
    customer.reload()
    customer.get_by_role("heading", name="Sinal").wait_for()
    expect(customer.locator("main")).to_contain_text("R$ 30,00")
    # (o mundo do teste é compartilhado: outro teste pode já ter deixado uma conta de provedor da mesma empresa)
    accounts = backend.sql("select count(*) from public.provider_accounts where tenant_id = %s and channel = 'payments' and status = 'active'", [tenant])[0][0]
    if accounts == 0:
        expect(customer.locator("main")).to_contain_text("O pagamento online ainda não está disponível")
        assert customer.get_by_role("button", name="Pagar o sinal").count() == 0
        # com uma conta de provedor (simulador) o botão aparece
        unit = backend.sql("select unit_id::text, legal_entity_id::text from public.receivables where id = %s", [rec[0][0]])[0]
        backend.sql("""insert into public.provider_accounts (tenant_id, unit_id, legal_entity_id, provider, channel, mode, secret_ref, secret_fingerprint)
                       values (%s, %s, %s, 'teste_fechamento', 'payments', 'simulator', 'cofre/simulador', %s) returning id""", [tenant, unit[0], unit[1], "a" * 16])
    customer.reload()
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Pagar o sinal").click()
    customer.get_by_text("Pedido registrado.").wait_for()
    expect(customer.locator("main")).to_contain_text("Preparando o seu pagamento")
    attempts = backend.sql("select id::text, method, amount_cents, status from public.payment_attempts where receivable_id = %s", [rec[0][0]])
    assert [(r[1], r[2], r[3]) for r in attempts] == [("link", 3000, "created")]
    # o trabalhador cria a cobrança no provedor simulado e grava o endereço
    claimed = backend.sql("select id::text, lease_token::text from public.worker_payments_claim(10, 60)")
    lease = [r[1] for r in claimed if r[0] == attempts[0][0]][0]
    backend.sql("select public.worker_payments_checkout(%s::uuid, %s::uuid, 'https://pagamento.simulado.invalid/e2e')", [attempts[0][0], lease])
    backend.sql("select public.worker_payments_created(%s::uuid, %s::uuid, 'sim_e2e', null)", [attempts[0][0], lease])
    customer.reload()
    link = customer.get_by_role("link", name="Ir para o pagamento")
    assert link.get_attribute("href") == "https://pagamento.simulado.invalid/e2e"
    assert "noopener" in link.get_attribute("rel")
    # voltar à página, recarregar ou repetir o pedido não paga nada
    customer.reload()
    expect(customer.locator("main")).not_to_contain_text("O sinal está pago")
    assert backend.sql("select status, paid_cents from public.receivables where id = %s", [rec[0][0]]) == [("open", 0)]
    # só o evento do provedor, com assinatura conferida, quita
    acc = backend.sql("select provider_account_id::text from public.payment_attempts where id = %s", [attempts[0][0]])[0][0]
    forged = backend.sql("select public.worker_payments_ingest(%s::uuid, 'e2e_forged', 'payment.confirmed', now(), %s::jsonb, false)::text",
                         [acc, '{"attempt": "sim_e2e", "amount_cents": 3000}'])[0][0]
    assert '"accepted": false' in forged
    backend.sql("select public.worker_payments_process(10, 60)::text")
    assert backend.sql("select status from public.receivables where id = %s", [rec[0][0]]) == [("open",)]
    backend.sql("select public.worker_payments_ingest(%s::uuid, 'e2e_ok', 'payment.confirmed', now(), %s::jsonb, true)::text",
                [acc, '{"attempt": "sim_e2e", "amount_cents": 3000, "fee_cents": 90}'])
    backend.sql("select public.worker_payments_process(10, 60)::text")
    customer.reload()
    expect(customer.locator("main")).to_contain_text("O sinal está pago")
    assert customer.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    # a equipe vê o resultado do orçamento: recebido pelo provedor, ordem ainda não concluída, então parcial
    page.goto(quote_url)
    result = page.get_by_role("heading", name="Resultado")
    result.wait_for()
    summary = page.get_by_label("Resultado do orçamento")
    expect(summary).to_contain_text("Recebido")
    expect(summary).to_contain_text("R$ 30,00")
    expect(summary).to_contain_text("Em aberto")
    expect(page.locator("main")).to_contain_text("Resultado parcial")
    context.close()
    assert page.problems == []
