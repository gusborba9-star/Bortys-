"""Carteira do cliente de ponta a ponta: venda pela cobrança, pagamento, reserva na agenda, conclusão e cancelamento."""
import uuid

from playwright.sync_api import expect

from test_app import signed_in
from test_customers import press
from test_operations import DAY, agenda, book, prepare as prepare_operations, setup_day
from test_stock_finance import prepare as prepare_finance

SAVED = "Salvo."


def wallet_state(backend, instrument):
    return backend.sql("select s.balance, s.held from public.wallet_instruments w cross join lateral app.wallet_state(w.tenant_id, w.id) s where w.id = %s",
                       [instrument])[0]


def test_package_sale_payment_booking_use_and_cancellation(backend, world, page):
    prepare_operations(backend, world)
    prepare_finance(backend, world)
    signed_in(page, world, "dona-a")
    tenant = world["accounts"]["a"]["id"]
    owner = world["ids"]["dona-a"]
    marker = uuid.uuid4().hex[:6]
    setup_day(page, backend, world, marker)
    # venda do pacote pela tela da carteira: abre a cobrança e o instrumento pendente
    page.goto(f"/empresas/{tenant}/financeiro/carteira")
    page.get_by_label("Buscar cliente").fill(f"Ana {marker}")
    page.get_by_role("button", name="Buscar").click()
    page.get_by_role("link", name=f"Ana {marker}").click()
    form = page.locator("form", has=page.get_by_role("button", name="Vender e cobrar"))
    form.get_by_label("Tipo").select_option("package")
    form.get_by_label("Título").fill(f"Pacote {marker}")
    form.get_by_label("Unidades do pacote").fill("3")
    form.get_by_label("Serviço do pacote").select_option(label=f"Banho {marker}")
    form.get_by_label("Valor cobrado").fill("120,00")
    form.get_by_label("Vencimento da cobrança").fill("2031-12-31")
    press(page, form.get_by_role("button", name="Vender e cobrar"))
    page.get_by_text(SAVED).wait_for()
    instrument, receivable, status = backend.sql(
        "select w.id, w.receivable_id, w.status from public.wallet_instruments w where w.tenant_id = %s and w.title = %s", [tenant, f"Pacote {marker}"])[0]
    assert status == "pending" and wallet_state(backend, instrument) == (0, 0)
    assert backend.sql("select total_cents, paid_cents, status from public.receivables where id = %s", [receivable]) == [(12000, 0, "open")]
    # o pagamento da cobrança libera o saldo (o caixa entra uma vez só)
    unit = backend.sql("select unit_id from public.receivables where id = %s", [receivable])[0][0]
    today = backend.sql("select app.tenant_today(%s)", [tenant])[0][0]
    backend.sql("select public.receive_receivable(%s, %s, %s, 12000, 'pix', %s, %s, null)",
                [tenant, unit, receivable, today, uuid.uuid4().hex + uuid.uuid4().hex[:8]], user=owner)
    assert wallet_state(backend, instrument) == (3, 0)
    cash = backend.sql("select count(*), coalesce(sum(amount_cents), 0) from public.ledger_entries where tenant_id = %s and source_type like 'receivable_%%'", [tenant])[0]
    # agenda: a cliente com pacote ganha o botão; quem não tem não ganha
    page.goto(agenda(world))
    book(page, f"Ana {marker}", f"{DAY}T09:00", service=f"Banho {marker}")
    page.get_by_text(SAVED).wait_for()
    book(page, f"Bia {marker}", f"{DAY}T11:00", service=f"Banho {marker}")
    page.get_by_text(SAVED).wait_for()
    ana = page.locator("li", has_text=f"Ana {marker}")
    bia = page.locator("li", has_text=f"Bia {marker}")
    expect(bia.get_by_role("button", name="Reservar do pacote")).to_have_count(0)
    try:
        expect(ana.get_by_role("button", name="Reservar do pacote")).to_have_count(1)
    except AssertionError:
        raise AssertionError(("sem botão para a Ana", [x.inner_text() for x in page.locator("li").all()],
                              backend.sql("select b.status, b.customer_id, (select count(*) from public.booking_service_events e where e.booking_id = b.id) from public.bookings b where b.tenant_id = %s order by b.starts_at", [tenant]),
                              backend.sql("select kind, amount from public.wallet_entries where tenant_id = %s", [tenant])))
    press(page, ana.get_by_role("button", name="Reservar do pacote"))
    page.get_by_text(SAVED).wait_for()
    expect(page.locator("li", has_text=f"Ana {marker}").get_by_text("Pacote reservado")).to_be_visible()
    assert wallet_state(backend, instrument) == (3, 1)
    # concluir consome a unidade
    press(page, page.locator("li", has_text=f"Ana {marker}").get_by_role("button", name="Iniciar atendimento"))
    press(page, page.locator("li", has_text="Em atendimento").get_by_role("button", name="Concluir"))
    assert wallet_state(backend, instrument) == (2, 0)
    # o serviço do agendamento aparece na agenda e ficou no histórico
    assert backend.sql("""select count(*) from public.booking_service_events e join public.bookings b on b.tenant_id = e.tenant_id and b.id = e.booking_id
                           join public.customers c on c.tenant_id = b.tenant_id and c.id = b.customer_id
                           where e.tenant_id = %s and e.action = 'add' and c.name = %s""", [tenant, f"Ana {marker}"])[0][0] >= 1
    # agendamento antigo, de antes do registro de serviço: a agenda pede o serviço antes de reservar; depois reserva e cancela no prazo
    backend.sql("""insert into public.bookings (tenant_id, unit_id, resource_id, customer_id, starts_at, ends_at, status)
                   select b.tenant_id, b.unit_id, b.resource_id, b.customer_id, b.starts_at + interval '8 hours', b.ends_at + interval '8 hours', 'confirmed'
                   from public.bookings b join public.customers c on c.tenant_id = b.tenant_id and c.id = b.customer_id
                   where b.tenant_id = %s and b.status = 'completed' and c.name = %s limit 1""", [tenant, f"Ana {marker}"])
    page.goto(agenda(world))
    old = page.locator("li", has_text=f"Ana {marker}").filter(has=page.get_by_role("button", name="Registrar serviço"))
    expect(old).to_have_count(1)
    expect(old.get_by_role("button", name="Reservar do pacote")).to_have_count(0)
    press(page, old.get_by_role("button", name="Registrar serviço"))
    page.get_by_text(SAVED).wait_for()
    second = page.locator("li", has_text=f"Ana {marker}").filter(has=page.get_by_role("button", name="Reservar do pacote"))
    expect(second).to_have_count(1)
    press(page, second.get_by_role("button", name="Reservar do pacote"))
    page.get_by_text(SAVED).wait_for()
    assert wallet_state(backend, instrument) == (2, 1)
    press(page, page.locator("li", has_text=f"Ana {marker}").filter(has=page.get_by_role("button", name="Cancelar")).get_by_role("button", name="Cancelar"))
    assert wallet_state(backend, instrument) == (2, 0)
    assert backend.sql("select kind, reason from public.wallet_entries where instrument_id = %s and kind in ('consume', 'release') order by created_at",
                       [instrument]) == [("consume", "atendimento concluído"), ("release", "cancelamento dentro do prazo")]
    # usar o pacote não criou caixa nem baixa nova
    assert backend.sql("select count(*), coalesce(sum(amount_cents), 0) from public.ledger_entries where tenant_id = %s and source_type like 'receivable_%%'", [tenant])[0] == cash
    # a tela da carteira mostra o saldo e a conferência fecha
    page.goto(f"/empresas/{tenant}/financeiro/carteira?cliente={backend.sql('select customer_id from public.wallet_instruments where id = %s', [instrument])[0][0]}")
    expect(page.get_by_text(f"Pacote {marker}").first).to_be_visible()
    inconsistent = backend.sql("select public.wallet_integrity(%s, %s)", [tenant, unit], user=owner)[0][0]
    assert inconsistent["checked"] == 1 and not inconsistent["inconsistent"] and not inconsistent["cash_inconsistent"] and not inconsistent["payments_inconsistent"], inconsistent
