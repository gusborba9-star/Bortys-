"""Canal do cliente nas telas: pedido de aprovação com link próprio, remarcação por link e fila de mensagens. O nome começa com zzzz
de propósito: cria ordens, reservas e links no mundo compartilhado."""
import datetime as dt
import re
import uuid
import zoneinfo

from playwright.sync_api import expect

from test_app import signed_in
from test_stock_finance import prepare
from test_team_panels import entitle

LINK = re.compile(r"/link/([0-9a-f]{64})$")
TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")


def press(page, button):
    with page.expect_response(lambda r: r.request.method == "POST"):
        button.click()
    page.wait_for_load_state("networkidle")


def unit_of(backend, tenant):
    return backend.sql("select id::text from public.units where tenant_id = %s and state = 'active' order by created_at limit 1", [tenant])[0][0]


def test_order_channel_update_approval_answer_and_queued_message(backend, world, page, browser, app):
    prepare(backend, world)
    tenant = world["accounts"]["a"]["id"]
    unit = unit_of(backend, tenant)
    person, marker = str(uuid.uuid4()), uuid.uuid4().hex[:6]
    backend.sql("insert into public.customers (tenant_id, id, name, phone) values (%s, %s, %s, '(11) 91234-5678')", [tenant, person, f"Cliente canal {marker}"])
    order = backend.sql("insert into public.work_orders (tenant_id, unit_id, customer_id) values (%s, %s, %s) returning id::text", [tenant, unit, person])[0][0]
    signed_in(page, world, "dona-a")
    page.goto(f"/empresas/{tenant}/ordens/{order}/canal")
    page.get_by_role("heading", name="Canal com o cliente").wait_for()
    # andamento publicado para o cliente
    page.get_by_label("O que o cliente vai ler").fill(f"Peça chegou {marker}")
    press(page, page.get_by_role("button", name="Publicar para o cliente"))
    page.get_by_text("Atualização publicada para o cliente.").wait_for()
    # pedido de aprovação com link próprio
    page.get_by_label("Tipo").nth(1).select_option("approval")
    page.get_by_label("Título").fill(f"Trocar peça {marker}")
    page.get_by_label("O que você precisa do cliente").fill("A peça extra é necessária.")
    page.get_by_label("Valor da aprovação (só para aprovação, opcional)").fill("150,00")
    press(page, page.get_by_role("button", name="Criar pedido"))
    card = page.get_by_role("status", name="Link gerado")
    card.wait_for()
    token = LINK.search(card.get_by_label("Endereço do link").input_value()).group(1)
    expect(card).to_contain_text("Ainda não enviado")
    # a mensagem que leva o link entra na fila com o modelo do pedido; o corpo traz o código e some quando sair da fila
    card.get_by_text("Colocar a mensagem na fila").click()
    press(page, card.get_by_role("button", name="Colocar na fila"))
    card.get_by_text("Nenhum provedor de envio está ligado: ela só sai quando houver um.").wait_for()
    assert backend.sql("select template, status, position(%s in body) > 0, link_id is not null from public.outbound_messages where customer_id = %s", [token, person]) == [("link_approval", "queued", True, True)]
    assert backend.sql("select count(*) from public.document_links where token_hash = %s", [token])[0][0] == 0
    context = browser.new_context(base_url=app, viewport={"width": 375, "height": 700})
    customer = context.new_page()
    customer.goto(f"/link/{token}")
    customer.get_by_role("heading", name="Pedido de aprovação").wait_for()
    expect(customer.locator("main")).to_contain_text(f"Trocar peça {marker}")
    expect(customer.locator("main")).to_contain_text("R$ 150,00")
    expect(customer.locator("main")).not_to_contain_text("Margem")
    assert customer.evaluate("document.documentElement.scrollWidth <= window.innerWidth")
    customer.get_by_label("Comentário (opcional)").fill("Pode trocar")
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Aprovar").click()
    customer.get_by_text("Resposta registrada. A empresa foi avisada.").wait_for()
    assert backend.sql("select state, answer_text from public.order_requests where order_id = %s", [order]) == [("approved", "Pode trocar")]
    # uma resposta só: o formulário some e recarregar não responde de novo
    customer.reload()
    assert customer.get_by_role("button", name="Aprovar").count() == 0
    # a equipe vê a resposta
    page.goto(f"/empresas/{tenant}/ordens/{order}/canal")
    expect(page.locator("main")).to_contain_text("Aprovado")
    expect(page.locator("main")).to_contain_text("Pode trocar")
    # fila de mensagens: colocar na fila não é enviar
    page.get_by_label("Mensagem", exact=True).fill(f"Sua ordem {marker} foi atualizada.")
    press(page, page.get_by_role("button", name="Colocar na fila"))
    page.get_by_text("Nenhum provedor de envio está ligado: ela só sai quando houver um.").wait_for()
    assert backend.sql("select template, status, attempts, sent_at is null from public.outbound_messages where customer_id = %s order by created_at", [person]) == [
        ("link_approval", "queued", 0, True), ("order_update", "queued", 0, True)]
    expect(page.locator("main")).to_contain_text("Na fila")
    context.close()


def test_booking_link_reschedule_and_cancel_by_the_customer(backend, world, page, browser, app):
    prepare(backend, world)
    tenant = world["accounts"]["a"]["id"]
    owner = world["ids"]["dona-a"]
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'scheduling'")
    entitle(backend, world, "a", {"key": "scheduling"})
    backend.sql("select public.set_tenant_module(%s, 'scheduling', true)", [tenant], user=owner)
    unit = unit_of(backend, tenant)
    marker = uuid.uuid4().hex[:6]
    service, room, person = str(uuid.uuid4()), str(uuid.uuid4()), str(uuid.uuid4())
    backend.sql("insert into public.catalog_items (tenant_id, id, kind, name, price_cents, duration_min, active) values (%s, %s, 'service', %s, 9000, 30, true)",
                [tenant, service, f"Consulta {marker}"])
    backend.sql("insert into public.resources (tenant_id, unit_id, id, name, public_label) values (%s, %s, %s, %s, %s)", [tenant, unit, room, f"Sala {marker}", f"Dra. {marker}"])
    backend.sql("insert into public.resource_services (tenant_id, unit_id, resource_id, item_id) values (%s, %s, %s, %s)", [tenant, unit, room, service])
    for weekday in range(7):
        backend.sql("insert into public.agenda_hours (tenant_id, unit_id, resource_id, weekday, opens, closes) values (%s, %s, %s, %s, '09:00', '12:00')", [tenant, unit, room, weekday])
    backend.sql("insert into public.customers (tenant_id, id, name) values (%s, %s, %s)", [tenant, person, f"Cliente agenda {marker}"])
    day = (dt.datetime.now(TZ) + dt.timedelta(days=4)).date()
    start = dt.datetime(day.year, day.month, day.day, 9, 0, tzinfo=TZ)
    booking = backend.sql("insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status) "
                          "values (%s, %s, %s, %s, %s, %s, 'confirmed') returning id::text", [tenant, unit, room, person, start, start + dt.timedelta(minutes=30)])[0][0]
    backend.sql("select public.set_booking_services(%s, %s, %s, %s, null)", [tenant, unit, booking, [service]], user=owner)
    signed_in(page, world, "dona-a")
    page.goto(f"/empresas/{tenant}/agenda/remarcacao?unidade={unit}&dia={day.isoformat()}")
    page.get_by_role("heading", name="Remarcação por link").wait_for()
    # as regras da unidade
    page.get_by_label("Antecedência mínima, em minutos").fill("30")
    page.get_by_label("Máximo de remarcações por horário").fill("2")
    press(page, page.get_by_role("button", name="Salvar regras"))
    page.get_by_text("Regras de remarcação salvas.").wait_for()
    row = page.locator("li", has_text=f"Cliente agenda {marker}")
    press(page, row.get_by_role("button", name="Gerar link de remarcação"))
    card = page.get_by_role("status", name="Link gerado")
    card.wait_for()
    token = LINK.search(card.get_by_label("Endereço do link").input_value()).group(1)
    context = browser.new_context(base_url=app, viewport={"width": 375, "height": 700})
    customer = context.new_page()
    customer.goto(f"/link/{token}")
    customer.get_by_role("heading", name="Seu horário").wait_for()
    expect(customer.locator("main")).to_contain_text(f"Consulta {marker}")
    customer.get_by_label("Dia", exact=True).fill(day.isoformat())
    customer.get_by_role("button", name="Ver horários").click()
    customer.get_by_label("Novo horário").wait_for()
    options = customer.get_by_label("Novo horário").locator("option")
    assert options.count() > 0
    chosen = customer.get_by_label("Novo horário").locator("option").nth(1).get_attribute("value")
    customer.get_by_label("Novo horário").select_option(chosen)
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Remarcar para este horário").click()
    customer.get_by_text("Horário remarcado. Guarde o novo horário.").wait_for()
    moved = backend.sql("select starts_at from public.bookings where id = %s", [booking])[0][0]
    assert moved != start and dt.datetime.fromisoformat(chosen) == moved
    assert backend.sql("select count(*) from public.booking_changes where booking_id = %s and kind = 'rescheduled'", [booking])[0][0] == 1
    # cancelar libera o horário e o link para de valer
    with customer.expect_response(lambda r: r.request.method == "POST"):
        customer.get_by_role("button", name="Cancelar o horário").click()
    customer.get_by_text("Horário cancelado.").wait_for()
    assert backend.sql("select status from public.bookings where id = %s", [booking]) == [("cancelled",)]
    customer.reload()
    assert customer.get_by_role("button", name="Remarcar para este horário").count() == 0
    context.close()
