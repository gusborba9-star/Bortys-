"""Lembretes automáticos de agendamento por e-mail: só com função ligada, consentimento no canal e agendamento confirmado."""
import uuid

import pytest

from test_channel_thread import started
from test_customer_channel import case  # noqa: F401
from test_data_requests import erase, open_request, priv  # noqa: F401


def prepare(db, c, hours=5, consent=True, on=True):
    unit = db.admin("select id from public.units where tenant_id = %s limit 1", [c["tenant"]])[0][0]
    entity = db.admin("select legal_entity_id from public.customers where tenant_id = %s and id = %s", [c["tenant"], c["customer"]])[0][0]
    db.admin("update public.customers set email = %s where tenant_id = %s and id = %s", [c["email"], c["tenant"], c["customer"]])
    resource = str(uuid.uuid4())
    db.admin("insert into public.resources (tenant_id, unit_id, id, name) values (%s, %s, %s, 'Sala')", [c["tenant"], unit, resource])
    c.update(unit=unit, entity=entity, resource=resource)
    # o lembrete é um recurso do módulo de agenda: a empresa precisa tê-lo valendo
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [c["tenant"]])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'scheduling', true)", [c["tenant"]])
    if consent:
        grant(db, c, True)
    if on:
        db.run(c["owner"], "select public.set_company_booking_reminders(%s, true)", [c["tenant"]])
    return book(db, c, hours)


def grant(db, c, granted, channel="email", purpose="service_updates"):
    db.admin("insert into public.consent_records (tenant_id, legal_entity_id, customer_id, purpose, channel, version, granted, origin) "
             "values (%s, %s, %s, %s, %s, 'v', %s, 'teste')", [c["tenant"], c["entity"], c["customer"], purpose, channel, granted])


def book(db, c, hours, status="confirmed", resource=None):
    bid = str(uuid.uuid4())
    db.admin("insert into public.bookings (tenant_id, unit_id, legal_entity_id, resource_id, customer_id, id, starts_at, ends_at, status, hold_expires_at) "
             "values (%s, %s, %s, %s, %s, %s, now() + %s::numeric * interval '1 hour', now() + (%s::numeric + 1) * interval '1 hour', %s, "
             "case when %s = 'held' then now() + interval '1 hour' end)",
             [c["tenant"], c["unit"], c["entity"], resource or c["resource"], c["customer"], bid, hours, hours,
              "held" if status == "held" else "confirmed", status])
    if status not in ("held", "confirmed"):
        db.admin("update public.bookings set status = %s where id = %s", [status, bid])
    return bid


def queue(db):
    return db.admin("select app.queue_booking_reminders()")[0][0]


def rows(db, c):
    return db.admin("select kind, stage, to_scope, to_email, status from public.email_queue "
                    "where tenant_id = %s and kind = 'booking_reminder' order by created_at", [c["tenant"]])


def claim(db, limit=10):
    return db.run(None, "select * from public.worker_claim_emails(%s, 120)", [limit], role="bortys_worker")


def test_nothing_is_queued_until_the_company_turns_it_on(db, priv):
    c = priv
    prepare(db, c, on=False)
    assert queue(db) == 0 and rows(db, c) == []
    assert db.admin("select booking_reminders from public.tenants where id = %s", [c["tenant"]]) == [(False,)]


def test_a_confirmed_booking_inside_the_window_is_queued_once_for_the_customer(db, priv):
    c = priv
    prepare(db, c)
    assert queue(db) == 1
    assert queue(db) == 0
    assert rows(db, c) == [("booking_reminder", "day_before", "customer", c["email"], "pending")]


@pytest.mark.parametrize("hours", [0.5, 30])
def test_the_window_is_between_one_and_twenty_four_hours(db, priv, hours):
    c = priv
    prepare(db, c, hours=hours)
    assert queue(db) == 0


@pytest.mark.parametrize("status", ["held", "cancelled", "in_progress"])
def test_only_confirmed_bookings_get_a_reminder(db, priv, status):
    c = priv
    bid = prepare(db, c)
    db.admin("delete from public.bookings where id = %s", [bid])
    book(db, c, 5, status=status)
    assert queue(db) == 0


def test_consent_must_be_granted_for_service_updates_on_the_email_channel(db, priv):
    c = priv
    prepare(db, c, consent=False)
    assert queue(db) == 0
    grant(db, c, True, channel="portal")                 # consentimento vale por canal
    grant(db, c, True, purpose="marketing")              # e por finalidade
    assert queue(db) == 0
    grant(db, c, True)
    grant(db, c, False)                                  # o último registro vale
    assert queue(db) == 0
    grant(db, c, True)
    assert queue(db) == 1


def test_a_customer_without_email_gets_nothing(db, priv):
    c = priv
    prepare(db, c)
    db.admin("update public.customers set email = null where tenant_id = %s and id = %s", [c["tenant"], c["customer"]])
    assert queue(db) == 0


def test_the_worker_receives_company_and_time_and_can_finish_it(db, priv):
    c = priv
    bid = prepare(db, c)
    queue(db)
    got = claim(db)
    assert len(got) == 1
    item = got[0]
    assert item[3] == "booking_reminder" and item[4] == "day_before" and item[5] == "customer" and item[6] == c["email"]
    assert item[2] and item[8] is not None
    assert db.one(None, "select public.worker_finish_email(%s, %s, true, null)", [item[0], item[7]], role="bortys_worker") is True
    assert rows(db, c)[0][4] == "sent"
    assert claim(db) == []
    assert bid


@pytest.mark.parametrize("change", ["consent", "cancel", "off", "email", "past"])
def test_a_reminder_that_stopped_being_valid_never_leaves_the_queue(db, priv, change):
    c = priv
    bid = prepare(db, c)
    queue(db)
    if change == "consent":
        grant(db, c, False)
    elif change == "cancel":
        db.admin("update public.bookings set status = 'cancelled' where id = %s", [bid])
    elif change == "off":
        db.run(c["owner"], "select public.set_company_booking_reminders(%s, false)", [c["tenant"]])
    elif change == "email":
        db.admin("update public.customers set email = null where tenant_id = %s and id = %s", [c["tenant"], c["customer"]])
    elif change == "past":
        db.admin("alter table public.bookings disable trigger user")
        db.admin("update public.bookings set starts_at = now() - interval '2 hours', ends_at = now() - interval '1 hour', busy = tstzrange(now() - interval '2 hours', now() - interval '1 hour') where id = %s", [bid])
        db.admin("alter table public.bookings enable trigger user")
    assert claim(db) == []
    assert db.admin("select status, last_error from public.email_queue where booking_id = %s", [bid]) == [("failed", "no longer valid")]


def test_erasing_the_customer_removes_the_address_from_the_queue_sent_or_not(db, priv):
    c = priv
    bid = prepare(db, c)
    queue(db)
    item = claim(db)[0]
    db.one(None, "select public.worker_finish_email(%s, %s, true, null)", [item[0], item[7]], role="bortys_worker")
    assert rows(db, c)[0][4] == "sent"
    db.admin("update public.bookings set status = 'cancelled' where id = %s", [bid])
    lid = started(db, c)
    erase(db, c, open_request(db, c, lid, "deletion"))
    assert db.admin("select count(*) from public.email_queue where kind = 'booking_reminder' and tenant_id = %s", [c["tenant"]]) == [(0,)]


def test_a_deleted_booking_takes_its_reminder_with_it(db, priv):
    c = priv
    bid = prepare(db, c)
    queue(db)
    db.admin("delete from public.bookings where id = %s", [bid])
    assert rows(db, c) == []


def test_only_the_company_owner_side_can_turn_it_on_and_it_is_recorded(db, priv):
    c = priv
    db.fails("42501", c["pro"], "select public.set_company_booking_reminders(%s, true)", [c["tenant"]])
    db.fails("22023", c["owner"], "select public.set_company_booking_reminders(%s, null)", [c["tenant"]])
    db.fails("42501", c["owner"], "select public.set_company_booking_reminders(%s, true)", [str(uuid.uuid4())])
    db.run(c["owner"], "select public.set_company_booking_reminders(%s, true)", [c["tenant"]])
    db.run(c["owner"], "select public.set_company_booking_reminders(%s, true)", [c["tenant"]])
    db.run(c["owner"], "select public.set_company_booking_reminders(%s, false)", [c["tenant"]])
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'company_booking_reminders_set'", [c["tenant"]]) == [(2,)]


def test_the_reminder_routines_are_closed_to_the_app(db, priv):
    c = priv
    prepare(db, c)
    queue(db)
    db.fails("42501", c["owner"], "select app.queue_booking_reminders()")
    db.fails("42501", c["owner"], "select app.reminder_valid(%s, %s)", [c["tenant"], str(uuid.uuid4())])
    db.fails("42501", c["owner"], "select * from public.email_queue")
    db.fails("42501", c["owner"], "select * from public.worker_claim_emails(1, 1)")
    db.fails("42501", None, "select app.queue_booking_reminders()", role="bortys_worker")


def test_alerts_to_the_owners_carry_the_owner_addresses(db, priv):
    c = priv
    db.admin("create schema if not exists auth")
    db.admin("create table if not exists auth.users (id uuid primary key, email text)")
    db.admin("grant usage on schema auth to bortys_dono")
    db.admin("grant select on auth.users to bortys_dono")
    db.admin("insert into auth.users (id, email) select m.user_id, 'Dono@Empresa.Exemplo.com' from public.memberships m "
             "join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id "
             "join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id and r.is_owner "
             "where m.tenant_id = %s on conflict do nothing", [c["tenant"]])
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    db.admin("update public.data_requests set created_at = now() - interval '11 days', due_at = now() + interval '4 days' where id = %s", [rid])
    db.admin("select app.queue_privacy_alerts()")
    got = claim(db)
    assert len(got) == 1 and got[0][5] == "owners" and got[0][6] is None
    assert got[0][9] == ["dono@empresa.exemplo.com"]


def test_a_contact_alert_is_addressed_to_the_contact_only(db, priv):
    c = priv
    db.run(c["owner"], "select public.set_company_privacy_contact(%s, 'dpo@exemplo.com')", [c["tenant"]])
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    db.admin("update public.data_requests set created_at = now() - interval '11 days', due_at = now() + interval '4 days' where id = %s", [rid])
    db.admin("select app.queue_privacy_alerts()")
    got = claim(db)
    assert len(got) == 1 and got[0][9] == ["dpo@exemplo.com"]


def test_a_reminder_whose_lease_expired_is_checked_again_before_it_is_retaken(db, priv):
    c = priv
    bid = prepare(db, c)
    queue(db)
    assert len(claim(db)) == 1                           # reservado e não concluído
    db.admin("update public.email_queue set locked_until = now() - interval '1 minute' where booking_id = %s", [bid])
    grant(db, c, False)
    assert claim(db) == []
    assert db.admin("select status from public.email_queue where booking_id = %s", [bid]) == [("failed",)]


def test_a_reminder_still_in_flight_is_not_cancelled_by_the_check(db, priv):
    c = priv
    bid = prepare(db, c)
    queue(db)
    assert len(claim(db)) == 1
    grant(db, c, False)                                  # a concessão ainda vale: o envio em curso não é tocado
    assert claim(db) == []
    assert db.admin("select status from public.email_queue where booking_id = %s", [bid]) == [("sending",)]


def test_owner_addresses_come_only_from_active_owners_within_validity(db, priv):
    c = priv
    db.admin("create schema if not exists auth")
    db.admin("create table if not exists auth.users (id uuid primary key, email text)")
    db.admin("grant usage on schema auth to bortys_dono")
    db.admin("grant select on auth.users to bortys_dono")
    db.admin("insert into auth.users (id, email) select m.user_id, 'u' || m.user_id::text || '@x.exemplo.com' from public.memberships m "
             "where m.tenant_id = %s on conflict do nothing", [c["tenant"]])
    everyone = db.admin("select app.owner_emails(%s)", [c["tenant"]])[0][0]
    all_users = db.admin("select count(*) from public.memberships where tenant_id = %s", [c["tenant"]])[0][0]
    assert 1 <= len(everyone) < all_users                # os que não são proprietários ficam de fora
    priv_email = db.admin("select 'u' || %s::text || '@x.exemplo.com'", [c["priv"]])[0][0]
    assert priv_email not in everyone
    db.admin("insert into public.role_assignments (tenant_id, membership_id, role_id) "
             "select %s, %s, r.id from public.roles r where r.tenant_id = %s and r.is_owner", [c["tenant"], c["priv_m"], c["tenant"]])
    assert priv_email in db.admin("select app.owner_emails(%s)", [c["tenant"]])[0][0]
    db.admin("update public.memberships set status = 'suspended' where tenant_id = %s and id = %s", [c["tenant"], c["priv_m"]])
    assert priv_email not in db.admin("select app.owner_emails(%s)", [c["tenant"]])[0][0]
    db.admin("update public.memberships set status = 'active', valid_from = now() - interval '2 days', valid_until = now() - interval '1 day' where tenant_id = %s and id = %s", [c["tenant"], c["priv_m"]])
    assert priv_email not in db.admin("select app.owner_emails(%s)", [c["tenant"]])[0][0]


def test_the_same_owner_address_is_listed_once(db, priv):
    c = priv
    db.admin("create schema if not exists auth")
    db.admin("create table if not exists auth.users (id uuid primary key, email text)")
    db.admin("grant usage on schema auth to bortys_dono")
    db.admin("grant select on auth.users to bortys_dono")
    db.admin("insert into public.role_assignments (tenant_id, membership_id, role_id) "
             "select %s, %s, r.id from public.roles r where r.tenant_id = %s and r.is_owner", [c["tenant"], c["priv_m"], c["tenant"]])
    db.admin("insert into auth.users (id, email) select m.user_id, case when m.id = %s then 'Dono@Empresa.Exemplo.com' else 'dono@empresa.exemplo.com' end "
             "from public.memberships m where m.tenant_id = %s on conflict (id) do update set email = excluded.email", [c["priv_m"], c["tenant"]])
    assert db.admin("select app.owner_emails(%s)", [c["tenant"]])[0][0] == ["dono@empresa.exemplo.com"]
