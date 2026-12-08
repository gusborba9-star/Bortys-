"""O3-11/C2: agendamento público com disponibilidade real. Uma só regra de horário livre, conflito no banco, reserva
provisória que vence, idempotência, confirmação revalidada e vínculo com o fluxo C1a/C1b."""
import datetime as dt
import json
import threading
import uuid
import zoneinfo

import psycopg
import pytest

from test_customer_portfolio import clinic, patient, provision  # noqa: F401
from test_public_contact import contact_on, inbox, open_form, reset_counters  # noqa: F401
from test_public_profile import SERVICES, public, service  # noqa: F401

TZ = zoneinfo.ZoneInfo("America/Sao_Paulo")
FEATURE = "select public.platform_set_tenant_feature(%s, 'scheduling.public_booking', %s, null, 'motivo de teste')"
SLOTS = "select public.public_booking_slots(%s, %s, %s, %s, %s)"
BOOK = "select public.request_public_booking(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"
STATUS = "select public.public_booking_status(%s, %s)"
DECIDE = "select public.decide_public_booking(%s, %s, %s, %s, %s)"
LIST = "select contact_id, booking_id, booking_status, contact_status, customer_id, name from public.public_booking_requests(%s)"
ALL_DAYS = [{"weekday": d, "opens": "09:00", "closes": "12:00"} for d in range(7)]
_n = [0]


def key():
    return uuid.uuid4().hex + "ab"


def day(offset=3):
    return (dt.datetime.now(TZ) + dt.timedelta(days=offset)).date()


def at(d, hh, mm=0):
    return dt.datetime(d.year, d.month, d.day, hh, mm, tzinfo=TZ)


@pytest.fixture
def shop(db, clinic):
    c = clinic
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [c["tenant"]])
    db.run(c["owner"], "select public.set_tenant_module(%s, 'scheduling', true)", [c["tenant"]])
    db.platform(FEATURE, [c["tenant"], True])
    open_form(db, c)
    c["item"] = service(db, c, name="Consulta")
    db.run(c["owner"], SERVICES, [c["tenant"], [c["item"]]])
    c["res"] = add_resource(db, c, "Sala 1", "Dra. Ana")
    c["res2"] = add_resource(db, c, "Sala 2", "Dr. Beto")
    db.run(c["owner"], "select public.set_public_booking_policy(%s, %s, 'book', 120, 60, 60, 30)", [c["tenant"], c["unit"]])
    return c


def add_resource(db, c, name, label, hours=ALL_DAYS, items=None):
    rid = str(uuid.uuid4())
    db.admin("insert into public.resources (tenant_id, unit_id, id, name) values (%s, %s, %s, %s)", [c["tenant"], c["unit"], rid, name])
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, %s)",
           [c["tenant"], c["unit"], rid, items if items is not None else [c["item"]], label])
    db.run(c["owner"], "select public.set_agenda_hours(%s, %s, %s, %s)", [c["tenant"], c["unit"], rid, json.dumps(hours)])
    return rid


def slots(db, c, resource=None, d=None, days=1, service_pos=1):
    return db.run(None, SLOTS, ["casa-azul", service_pos, resource, d or day(), days], role="anon")[0][0]


def book(db, c, start, resource=None, k=None, **kw):
    a = dict(name="Maria Souza", phone="(11) 97777-6666", email=None, message="Primeira consulta", consent=True, trap=None)
    a.update(kw)
    return db.run(None, BOOK, ["casa-azul", 1, resource, start, a["name"], a["phone"], a["email"], a["message"],
                               a["consent"], a["trap"], k or key()], role="anon")[0][0]


def starts(result):
    return [dt.datetime.fromisoformat(s["starts_at"]).astimezone(TZ).strftime("%H:%M") for s in result["slots"]]


def bookings(db, c, where="true"):
    return db.admin(f"select status, customer_id, resource_id::text from public.bookings where tenant_id = %s and {where}", [c["tenant"]])


def test_offered_slots_follow_hours_duration_and_step_and_hide_who_is_behind(db, shop):
    r = slots(db, shop)
    assert r["ok"] and r["mode"] == "book" and r["duration_min"] == 30
    assert starts(r) == ["09:00", "09:30", "10:00", "10:30", "11:00", "11:30"]
    assert {x["label"] for x in r["resources"]} == {"Dra. Ana", "Dr. Beto"}
    dump = json.dumps(r)
    assert shop["tenant"] not in dump and "Sala" not in dump and "customer" not in dump and shop["unit"] not in dump
    one = slots(db, shop, resource=shop["res"])
    assert starts(one) == starts(r) and all(x["resource_id"] == shop["res"] for x in one["slots"])


def test_a_booking_takes_the_slot_off_the_offer_for_that_professional_only(db, shop):
    c = shop
    got = book(db, c, at(day(), 9), resource=c["res"])
    assert got["ok"] and got["state"] == "held"
    assert "09:00" not in starts(slots(db, c, resource=c["res"]))
    # o outro profissional ainda atende, e "qualquer" continua oferecendo
    assert "09:00" in starts(slots(db, c, resource=c["res2"])) and "09:00" in starts(slots(db, c))
    assert bookings(db, c) == [("held", None, c["res"])]


def test_any_professional_is_allocated_and_the_second_visitor_goes_to_the_other_one(db, shop):
    c = shop
    assert book(db, c, at(day(), 10))["ok"]
    assert book(db, c, at(day(), 10), phone="(11) 95555-4444", message="Outra consulta")["ok"]
    assert sorted(b[2] for b in bookings(db, c)) == sorted([c["res"], c["res2"]])
    # os dois profissionais ocupados: nada de terceira reserva
    r = book(db, c, at(day(), 10), phone="(11) 94444-3333", message="Mais uma consulta")
    assert r == {"ok": False, "error": "unavailable"}
    assert "10:00" not in starts(slots(db, c))


def test_concurrent_requests_for_the_same_slot_make_exactly_one_booking(db, shop):
    c = shop
    solo = add_resource(db, c, "Sala 3", "Dra. Clara")
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, null)", [c["tenant"], c["unit"], c["res"], [c["item"]]])
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, null)", [c["tenant"], c["unit"], c["res2"], [c["item"]]])
    out, barrier = [], threading.Barrier(6)

    def go(i):
        barrier.wait()
        try:
            out.append(book(db, c, at(day(), 11), resource=solo, phone=f"(11) 9{i}000-1111", name=f"Pessoa {i}", message=f"Consulta numero {i}"))
        except psycopg.Error as e:
            out.append({"err": e.sqlstate})
    threads = [threading.Thread(target=go, args=(i,)) for i in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sum(1 for o in out if o.get("ok") and o.get("state") == "held") == 1, out
    assert all(o.get("error") in (None, "taken", "unavailable") for o in out if not o.get("ok")), out
    assert len(bookings(db, c, f"resource_id = '{solo}'")) == 1


def test_the_same_key_never_makes_a_second_booking_even_when_resent_or_expired(db, shop):
    c = shop
    k = key()
    first = book(db, c, at(day(), 9), resource=c["res"], k=k)
    again = book(db, c, at(day(), 9), resource=c["res"], k=k)
    assert first["ok"] and again["ok"] and again["state"] == "held" and again["hold_expires_at"] == first["hold_expires_at"]
    assert len(bookings(db, c)) == 1
    # mesmo vencida, a chave devolve o estado e não cria outra
    expire(db, c)
    assert db.run(None, STATUS, ["casa-azul", k], role="anon")[0][0]["state"] == "expired"
    assert book(db, c, at(day(), 9), resource=c["res"], k=k)["state"] == "expired"
    assert len(bookings(db, c)) == 1


def expire(db, c):
    """Vence a retenção sem passar pela guarda (que proíbe vencer reserva ainda válida)."""
    db.admin("alter table public.bookings disable trigger user")
    try:
        db.admin("update public.bookings set hold_expires_at = now() - interval '1 minute' where tenant_id = %s and status = 'held'", [c["tenant"]])
    finally:
        db.admin("alter table public.bookings enable trigger user")


def test_an_expired_hold_frees_the_slot_cannot_be_confirmed_and_is_audited(db, shop):
    c = shop
    k = key()
    assert book(db, c, at(day(), 9), resource=c["res"], k=k)["ok"]
    expire(db, c)
    assert "09:00" in starts(slots(db, c, resource=c["res"]))
    listed = db.run(c["owner"], LIST, [c["tenant"]])
    assert listed[0][2] == "expired"
    assert db.run(None, STATUS, ["casa-azul", k], role="anon")[0][0]["state"] == "expired"
    db.fails("22023", c["owner"], DECIDE, [c["tenant"], str(listed[0][0]), "confirm", None, True])
    # outra pessoa já pode reservar o mesmo horário
    assert book(db, c, at(day(), 9), resource=c["res"], phone="(11) 95555-4444", message="Outra consulta")["ok"]
    assert sorted(b[0] for b in bookings(db, c)) == ["expired", "held"]


def test_confirming_links_the_customer_once_without_a_quote_and_keeps_the_origin(db, shop):
    c = shop
    assert book(db, c, at(day(), 9), resource=c["res"])["ok"]
    row = db.run(c["owner"], LIST, [c["tenant"]])[0]
    done = db.run(c["owner"], DECIDE, [c["tenant"], str(row[0]), "confirm", None, False])[0][0]
    assert done["repeated"] is False
    status, customer = db.admin("select status, customer_id::text from public.bookings where id = %s", [str(row[1])])[0]
    assert status == "confirmed" and customer == done["customer_id"]
    assert db.admin("select source_system from public.customers where id = %s", [customer])[0][0] == "perfil_publico"
    assert db.admin("select count(*) from public.quotes where tenant_id = %s", [c["tenant"]])[0][0] == 0
    again = db.run(c["owner"], DECIDE, [c["tenant"], str(row[0]), "confirm", None, False])[0][0]
    assert again["repeated"] is True
    assert db.admin("select count(*) from public.customers where tenant_id = %s", [c["tenant"]])[0][0] == 1
    assert "09:00" not in starts(slots(db, c, resource=c["res"]))


def test_confirmation_reuses_an_existing_customer_only_when_chosen(db, shop):
    c = shop
    existing = patient(db, c, "owner", "Maria S.")
    db.run(c["owner"], "update public.customers set phone = '(11) 97777-6666' where id = %s", [existing])
    assert book(db, c, at(day(), 9), resource=c["res"])["ok"]
    row = db.run(c["owner"], LIST, [c["tenant"]])[0]
    assert row[0] and db.run(c["owner"], LIST, [c["tenant"]])[0][4] is None
    db.fails("22023", c["owner"], DECIDE, [c["tenant"], str(row[0]), "confirm", None, False])
    assert bookings(db, c)[0][0] == "held"
    done = db.run(c["owner"], DECIDE, [c["tenant"], str(row[0]), "confirm", existing, False])[0][0]
    assert done["customer_id"] == existing
    assert db.admin("select count(*) from public.customers where tenant_id = %s", [c["tenant"]])[0][0] == 1


def test_refusing_releases_the_slot_and_closes_the_request(db, shop):
    c = shop
    k = key()
    assert book(db, c, at(day(), 9), resource=c["res"], k=k)["ok"]
    row = db.run(c["owner"], LIST, [c["tenant"]])[0]
    db.run(c["owner"], DECIDE, [c["tenant"], str(row[0]), "refuse", None, False])
    assert bookings(db, c)[0][0] == "cancelled"
    assert db.admin("select status from public.public_contact_requests where id = %s", [str(row[0])])[0][0] == "dismissed"
    assert db.run(None, STATUS, ["casa-azul", k], role="anon")[0][0]["state"] == "cancelled"
    assert "09:00" in starts(slots(db, c, resource=c["res"]))


def test_confirmation_is_revalidated_against_a_new_absence(db, shop):
    c = shop
    assert book(db, c, at(day(), 9), resource=c["res"])["ok"]
    row = db.run(c["owner"], LIST, [c["tenant"]])[0]
    db.run(c["owner"], "select public.add_agenda_absence(%s, %s, %s, %s, %s, 'férias')",
           [c["tenant"], c["unit"], c["res"], at(day(), 8), at(day(), 18)])
    db.fails("23514", c["owner"], DECIDE, [c["tenant"], str(row[0]), "confirm", None, True])
    assert bookings(db, c)[0][0] == "held"
    assert db.admin("select count(*) from public.customers where tenant_id = %s", [c["tenant"]])[0][0] == 0


def test_absences_unit_hours_buffers_notice_and_habilitation_shape_the_offer(db, shop):
    c = shop
    d = day()
    db.run(c["owner"], "select public.add_agenda_absence(%s, %s, null, %s, %s, 'feriado')", [c["tenant"], c["unit"], at(d, 0), at(d, 23, 59)])
    assert slots(db, c, d=d)["slots"] == []
    assert starts(slots(db, c, d=day(4)))[0] == "09:00"
    # horário da unidade mais curto limita a escala dos profissionais
    db.run(c["owner"], "select public.set_agenda_hours(%s, %s, null, %s)",
           [c["tenant"], c["unit"], json.dumps([{"weekday": w, "opens": "10:00", "closes": "11:00"} for w in range(7)])])
    assert starts(slots(db, c, d=day(4))) == ["10:00", "10:30"]
    # sem habilitação, ninguém atende
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, 'Dra. Ana')", [c["tenant"], c["unit"], c["res"], []])
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, 'Dr. Beto')", [c["tenant"], c["unit"], c["res2"], []])
    assert slots(db, c, d=day(4))["slots"] == []
    # buffer: serviço com 30 min depois bloqueia o próximo horário
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, 'Dra. Ana')", [c["tenant"], c["unit"], c["res"], [c["item"]]])
    db.admin("update public.catalog_items set buffer_after = 30 where id = %s", [c["item"]])
    assert book(db, c, at(day(4), 10), resource=c["res"])["ok"]
    assert starts(slots(db, c, resource=c["res"], d=day(4))) == []
    # antecedência mínima: hoje, dentro de 60 min, nada é oferecido
    db.run(c["owner"], "select public.set_agenda_hours(%s, %s, null, '[]')", [c["tenant"], c["unit"]])
    assert slots(db, c, d=dt.datetime.now(TZ).date())["slots"] == [] or all(
        dt.datetime.fromisoformat(s["starts_at"]) > dt.datetime.now(dt.timezone.utc) for s in slots(db, c, d=dt.datetime.now(TZ).date())["slots"])


def test_a_time_that_was_not_offered_is_refused(db, shop):
    c = shop
    for start in (at(day(), 9, 15), at(day(), 8, 0), at(day(), 12, 0), at(day(-1), 9), at(day(200), 9)):
        assert book(db, c, start, resource=c["res"])["ok"] is False
    assert bookings(db, c) == []


def test_modes_per_service_and_the_channel_switch(db, shop):
    c = shop
    assert slots(db, c)["mode"] == "book"
    db.run(c["owner"], "select public.set_public_booking_mode(%s, %s, 'request')", [c["tenant"], c["item"]])
    r = slots(db, c)
    assert r["mode"] == "request" and r["slots"] == []
    assert book(db, c, at(day(), 9))["ok"] is False
    db.run(c["owner"], "select public.set_public_booking_mode(%s, %s, 'off')", [c["tenant"], c["item"]])
    assert slots(db, c) == {"ok": False, "error": "unavailable"}
    db.run(c["owner"], "select public.set_public_booking_mode(%s, %s, null)", [c["tenant"], c["item"]])
    assert slots(db, c)["mode"] == "book"
    db.platform(FEATURE, [c["tenant"], False])
    assert slots(db, c) == {"ok": False, "error": "unavailable"}
    assert book(db, c, at(day(), 9)) == {"ok": False, "error": "unavailable"}


def test_the_public_never_sees_other_peoples_data_and_status_needs_the_secret_key(db, shop):
    c = shop
    k = key()
    book(db, c, at(day(), 9), resource=c["res"], k=k)
    s = db.run(None, STATUS, ["casa-azul", k], role="anon")[0][0]
    assert set(s) == {"ok", "state", "starts_at", "ends_at", "hold_expires_at"}
    for wrong in (key(), "curta", None):
        assert db.run(None, STATUS, ["casa-azul", wrong], role="anon")[0][0]["ok"] is False
    assert db.run(None, STATUS, ["outra-casa", k], role="anon")[0][0]["ok"] is False


def test_abuse_layers_trap_quarantine_cap_and_format(db, shop):
    c = shop
    reset_counters(db)
    assert book(db, c, at(day(), 9), trap="x")["state"] == "review" and bookings(db, c) == []
    assert book(db, c, at(day(), 9), consent=False)["ok"] is False
    assert book(db, c, at(day(), 9), name="a")["ok"] is False
    assert book(db, c, at(day(), 9), phone=None, email=None)["ok"] is False
    # link na mensagem: quarentena e nenhuma reserva (não segura o horário)
    r = book(db, c, at(day(), 9), message="veja www.promo.com")
    assert r == {"ok": True, "state": "review"} and bookings(db, c) == []
    assert db.admin("select status, reason from public.public_contact_requests where tenant_id = %s", [c["tenant"]])[0] == ("quarantine", "link")
    # a mesma pessoa não acumula horários
    for i in range(3):
        assert book(db, c, at(day(), 9 + i), resource=c["res"])["ok"]
    with pytest.raises(psycopg.Error) as err:
        book(db, c, at(day(), 11), resource=c["res"])
    assert err.value.sqlstate == "53400"


def test_permissions_and_isolation_of_the_staff_functions(db, shop):
    c = shop
    book(db, c, at(day(), 9), resource=c["res"])
    row = db.run(c["owner"], LIST, [c["tenant"]])[0]
    outsider = provision(db, "by_professional")
    db.fails("42501", outsider[1], LIST, [c["tenant"]])
    db.fails("42501", outsider[1], DECIDE, [c["tenant"], str(row[0]), "refuse", None, False])
    db.fails("42501", outsider[1], "select public.set_agenda_hours(%s, %s, null, '[]')", [c["tenant"], c["unit"]])
    db.fails("42501", c["d1"], "select public.set_public_booking_policy(%s, %s, 'book', 60, 0, 30, 30)", [c["tenant"], c["unit"]])
    # o recurso de outra unidade/empresa não é aceito
    db.fails("22023", c["owner"], "select public.set_agenda_hours(%s, %s, %s, '[]')", [c["tenant"], c["unit"], str(uuid.uuid4())])
    for bad in ('{"a":1}', '[{"weekday":9,"opens":"09:00","closes":"10:00"}]', '[{"weekday":1,"opens":"10:00","closes":"09:00"}]',
                '[{"weekday":1,"opens":"09:00","closes":"11:00"},{"weekday":1,"opens":"10:00","closes":"12:00"}]'):
        db.fails("22023", c["owner"], "select public.set_agenda_hours(%s, %s, %s, %s)", [c["tenant"], c["unit"], c["res"], bad])


def test_a_booking_without_customer_is_only_allowed_while_provisional(db, shop):
    c = shop
    book(db, c, at(day(), 9), resource=c["res"])
    bid = db.admin("select id::text from public.bookings where tenant_id = %s", [c["tenant"]])[0][0]
    db.admin_fails("23514", "update public.bookings set status = 'confirmed' where id = %s", [bid])
    # o anônimo não escreve direto na agenda
    db.fails("42501", None, "update public.bookings set status = 'cancelled' where id = %s", [bid], role="anon")


def test_the_setup_screen_reads_policy_services_resources_hours_and_absences(db, shop):
    c = shop
    db.run(c["owner"], "select public.add_agenda_absence(%s, %s, %s, %s, %s, 'férias')", [c["tenant"], c["unit"], c["res"], at(day(5), 8), at(day(6), 8)])
    got = db.run(c["owner"], "select public.agenda_setup(%s, %s)", [c["tenant"], c["unit"]])[0][0]
    assert got["policy"]["default_mode"] == "book" and got["policy"]["hold_minutes"] == 120
    assert [s["name"] for s in got["services"]] == ["Consulta"] and got["services"][0]["mode"] is None
    mine = [r for r in got["resources"] if r["id"] == c["res"]][0]
    assert mine["public_label"] == "Dra. Ana" and mine["items"] == [c["item"]] and len(mine["hours"]) == 7
    assert len(got["absences"]) == 1 and got["absences"][0]["reason"] == "férias"
    outsider = provision(db, "by_professional")
    db.fails("42501", outsider[1], "select public.agenda_setup(%s, %s)", [c["tenant"], c["unit"]])
