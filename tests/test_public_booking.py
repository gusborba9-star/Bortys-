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


def slots(db, c, resource=None, d=None, days=1, service_pos=1, slug="casa-azul"):
    return db.run(None, SLOTS, [slug, service_pos, resource, d or day(), days], role="anon")[0][0]


def book(db, c, start, resource=None, k=None, slug="casa-azul", **kw):
    a = dict(name="Maria Souza", phone="(11) 97777-6666", email=None, message="Primeira consulta", consent=True, trap=None)
    a.update(kw)
    return db.run(None, BOOK, [slug, 1, resource, start, a["name"], a["phone"], a["email"], a["message"],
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


FULL_DAY_HOURS = [{"weekday": d, "opens": "00:00", "closes": "23:59"} for d in range(7)]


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
    # antecedência mínima (60 min por padrão): com a escala aberta o dia todo, nenhum horário oferecido começa antes dela,
    # a qualquer hora do dia em que o teste rode (dois dias de janela garantem candidatos na próxima hora)
    db.run(c["owner"], "select public.set_agenda_hours(%s, %s, null, %s)", [c["tenant"], c["unit"], json.dumps(FULL_DAY_HOURS)])
    for r in (c["res"], c["res2"]):
        db.run(c["owner"], "select public.set_agenda_hours(%s, %s, %s, %s)", [c["tenant"], c["unit"], r, json.dumps(FULL_DAY_HOURS)])
    db.admin("update public.catalog_items set buffer_after = 0, buffer_before = 0 where id = %s", [c["item"]])
    offered = slots(db, c, d=dt.datetime.now(TZ).date(), days=2)["slots"]
    assert offered, "a janela de dois dias precisa ter horários"
    limit = dt.datetime.now(dt.timezone.utc) + dt.timedelta(minutes=55)
    assert all(dt.datetime.fromisoformat(s["starts_at"]) > limit for s in offered)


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


FULL_DAY = [{"weekday": d, "opens": "00:00", "closes": "23:59"} for d in range(7)]


def fits(db, c, start, resource, unit=None):
    """A definição única de horário livre, chamada direto: oferta, reserva e confirmação dependem dela."""
    return db.admin("select app.slot_fits(%s, %s, %s, %s, %s)", [c["tenant"], unit or c["unit"], c["item"], resource, start])[0][0]


def test_the_single_definition_of_a_free_time_refuses_what_the_grid_would_never_offer(db, shop):
    c = shop
    d = day()
    assert fits(db, c, at(d, 9), c["res"]) is True
    for start in (at(d, 8, 30), at(d, 11, 45), at(d, 13), at(d, 12)):  # fora da escala, ou terminando depois do fechamento
        assert fits(db, c, start, c["res"]) is False, start
    # o atendimento nunca atravessa a meia-noite, mesmo que a escala vá até o fim do dia
    night = add_resource(db, c, "Sala 3", "Plantão", hours=FULL_DAY)
    assert fits(db, c, at(d, 23, 15), night) is True and fits(db, c, at(d, 23, 45), night) is False
    # recurso desativado e serviço sem duração não atendem
    db.admin("update public.resources set active = false where id = %s", [c["res2"]])
    assert fits(db, c, at(d, 9), c["res2"]) is False
    db.admin("update public.catalog_items set duration_min = null where id = %s", [c["item"]])
    assert fits(db, c, at(d, 9), c["res"]) is False


def test_a_closed_unit_serves_nobody_even_with_hours_and_a_professional(db, shop):
    c = shop
    other = db.new_unit(c["tenant"], c["owner"], "Filial")
    rid = str(uuid.uuid4())
    db.admin("insert into public.resources (tenant_id, unit_id, id, name) values (%s, %s, %s, 'Sala F')", [c["tenant"], other, rid])
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, 'Dra. Filial')", [c["tenant"], other, rid, [c["item"]]])
    db.run(c["owner"], "select public.set_agenda_hours(%s, %s, %s, %s)", [c["tenant"], other, rid, json.dumps(ALL_DAYS)])
    assert fits(db, c, at(day(), 9), rid, unit=other) is True
    db.admin("update public.units set state = 'closed' where id = %s", [other])
    assert fits(db, c, at(day(), 9), rid, unit=other) is False


def test_the_buffer_of_the_requested_service_counts_against_what_is_already_booked(db, shop):
    c = shop
    d = day()
    assert book(db, c, at(d, 10), resource=c["res"])["ok"]  # nasce sem folga alguma
    db.admin("update public.catalog_items set buffer_before = 30 where id = %s", [c["item"]])
    assert fits(db, c, at(d, 10, 30), c["res"]) is False  # a folga do novo serviço invade o horário anterior
    assert fits(db, c, at(d, 11), c["res"]) is True
    assert "10:30" not in starts(slots(db, c, resource=c["res"], d=d))


def test_only_professionals_with_a_public_name_and_services_that_are_on_are_offered(db, shop):
    c = shop
    d = day()
    assert book(db, c, at(d, 10), resource=c["res"])["ok"]
    db.run(c["owner"], "select public.set_resource_booking(%s, %s, %s, %s, null)", [c["tenant"], c["unit"], c["res2"], [c["item"]]])  # sem nome público
    assert "10:00" not in starts(slots(db, c, d=d))
    assert book(db, c, at(d, 10), phone="(11) 95555-4444", message="Outra consulta")["ok"] is False
    listing = db.run(None, SLOTS, ["casa-azul", None, None, None, 7], role="anon")[0][0]
    assert listing == {"ok": True, "services": [{"position": 1, "mode": "book"}]}
    db.run(c["owner"], "select public.set_public_booking_mode(%s, %s, 'off')", [c["tenant"], c["item"]])
    assert db.run(None, SLOTS, ["casa-azul", None, None, None, 7], role="anon")[0][0] == {"ok": True, "services": []}


def test_the_offer_stops_at_the_maximum_advance_to_the_minute(db, shop):
    c = shop
    # O limite (agora + 1 dia) só separa horários da mesma data se ainda restarem horários depois dele naquele dia. Perto do fim do
    # dia local não restam, e a proteção seria indistinguível da fronteira por data (teste instável entre 23h e 24h em São Paulo).
    # Por isso a empresa usa, só neste teste, um fuso fixo em que agora são ~12h: o resultado não depende mais do horário da execução.
    shift = (12 - dt.datetime.now(dt.timezone.utc).hour) % 24
    shift = shift - 24 if shift > 12 else shift
    zone = "Etc/GMT" if shift == 0 else f"Etc/GMT{'-' if shift > 0 else '+'}{abs(shift)}"
    tz = zoneinfo.ZoneInfo(zone)
    db.admin("update public.tenants set timezone = %s where id = %s", [zone, c["tenant"]])
    db.run(c["owner"], "select public.set_agenda_hours(%s, %s, %s, %s)", [c["tenant"], c["unit"], c["res"], json.dumps(FULL_DAY)])
    db.run(c["owner"], "select public.set_public_booking_policy(%s, %s, 'book', 60, 0, 1, 5)", [c["tenant"], c["unit"]])
    limit = dt.datetime.now(dt.timezone.utc) + dt.timedelta(days=1)
    tomorrow = (dt.datetime.now(tz) + dt.timedelta(days=1)).date()
    after = (dt.datetime.now(tz) + dt.timedelta(days=2)).date()
    offered = slots(db, c, resource=c["res"], d=tomorrow)["slots"]
    assert offered and all(dt.datetime.fromisoformat(x["starts_at"]) <= limit for x in offered)
    assert slots(db, c, resource=c["res"], d=after)["slots"] == []


def test_the_key_must_be_long_and_plain_and_the_hold_follows_the_policy(db, shop):
    c = shop
    for weak in ("curta", "a" * 21, "a" * 22 + "!", "a b" * 10):
        assert book(db, c, at(day(), 9), resource=c["res"], k=weak) == {"ok": False, "error": "invalid"}
    assert bookings(db, c) == []
    got = book(db, c, at(day(), 9), resource=c["res"])
    left = dt.datetime.fromisoformat(got["hold_expires_at"]) - dt.datetime.now(dt.timezone.utc)
    assert dt.timedelta(minutes=115) < left <= dt.timedelta(minutes=120)  # a política manda: 120 minutos


def test_a_company_cannot_be_filled_with_open_provisional_bookings(db, shop):
    c = shop
    entity = db.admin("select legal_entity_id::text from public.units where id = %s", [c["unit"]])[0][0]
    db.admin(f"""do $$ begin perform set_config('app.public_booking', 'on', true);
      for i in 1..50 loop
        insert into public.bookings (tenant_id, unit_id, legal_entity_id, resource_id, customer_id, starts_at, ends_at, status,
                                     hold_expires_at, source_channel)
        values ('{c['tenant']}', '{c['unit']}', '{entity}', '{c['res']}', null, now() + interval '40 days' + i * interval '1 hour',
                now() + interval '40 days' + i * interval '1 hour' + interval '30 minutes', 'held', now() + interval '1 hour', 'public_profile');
      end loop; end $$""")
    assert book(db, c, at(day(), 9), resource=c["res"]) == {"ok": False, "error": "busy"}


def hold_elsewhere(db, c, resource, start):
    """Outra transação, ainda não confirmada, segura o horário do profissional: quem chega agora espera e perde a disputa."""
    entity = db.admin("select legal_entity_id::text from public.units where id = %s", [c["unit"]])[0][0]
    conn = db.owner(autocommit=False)
    conn.execute("select set_config('app.public_booking', 'on', true)")
    conn.execute("insert into public.bookings (tenant_id, unit_id, legal_entity_id, resource_id, customer_id, starts_at, ends_at, status, "
                 "hold_expires_at, source_channel) values (%s, %s, %s, %s, null, %s, %s, 'held', now() + interval '1 hour', 'public_profile')",
                 [c["tenant"], c["unit"], entity, resource, start, start + dt.timedelta(minutes=30)])
    return conn


def race(db, c, start, resource):
    reset_counters(db)
    holder = hold_elsewhere(db, c, resource if resource else min(c["res"], c["res2"]), start)
    out = []
    worker = threading.Thread(target=lambda: out.append(book(db, c, start, resource=resource)))
    worker.start()
    worker.join(1.5)
    assert worker.is_alive() and not out  # está esperando a outra transação
    holder.commit()
    holder.close()
    worker.join(20)
    return out[0]


def test_losing_the_race_for_a_chosen_professional_is_a_polite_refusal_not_an_error(db, shop):
    c = shop
    first = min(c["res"], c["res2"])
    assert race(db, c, at(day(), 10), first) == {"ok": False, "error": "taken"}


def test_losing_the_race_for_the_first_candidate_moves_on_to_the_next_professional(db, shop):
    c = shop
    got = race(db, c, at(day(), 10), None)
    assert got["ok"] and got["state"] == "held", got
    assert sorted(b[2] for b in bookings(db, c)) == sorted([c["res"], c["res2"]])


def test_staff_decisions_need_schedule_and_customer_rights_and_a_confirmed_booking_is_not_refused(db, shop):
    c = shop
    t = c["tenant"]
    assert book(db, c, at(day(), 9), resource=c["res"])["ok"]
    row = db.run(c["owner"], LIST, [t])[0]
    contact, booking = str(row[0]), str(row[1])
    no_agenda, _, _ = db.member(t, c["owner"], 792001, ["customers.read", "customers.write", "schedule.read"], role_key="sem_agenda")
    no_customers, _, _ = db.member(t, c["owner"], 792002, ["schedule.read", "schedule.write"], role_key="sem_clientes_ag")
    db.run(c["owner"], DECIDE, [t, contact, "confirm", None, True])
    # confirmada, a repetição devolve o cliente: só a quem tem os dois direitos
    db.fails("42501", no_agenda, DECIDE, [t, contact, "confirm", None, False])
    db.fails("42501", no_customers, DECIDE, [t, contact, "confirm", None, False])
    db.fails("42501", no_customers, DECIDE, [t, contact, "talvez", None, False])  # a permissão vem antes da validação
    # confirmada, a reserva só se cancela na agenda
    db.fails("22023", c["owner"], DECIDE, [t, contact, "refuse", None, False])
    assert db.admin("select status from public.bookings where id = %s", [booking])[0][0] == "confirmed"
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'public_booking_refused'", [t])[0][0] == 0


def test_the_list_of_requests_never_shows_another_company_even_to_a_staff_member_with_wide_rights(db, shop):
    c = shop
    reset_counters(db)
    other, other_owner, other_unit = provision(db, "by_professional")
    c2 = {"tenant": other, "owner": other_owner, "unit": other_unit}
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [other])
    db.run(other_owner, "select public.set_tenant_module(%s, 'scheduling', true)", [other])
    db.platform(FEATURE, [other, True])
    open_form(db, c2, slug="casa-verde")
    c2["item"] = service(db, c2, name="Consulta")
    db.run(other_owner, SERVICES, [other, [c2["item"]]])
    c2["res"] = add_resource(db, c2, "Sala V", "Dra. Zeca")
    db.run(other_owner, "select public.set_public_booking_policy(%s, %s, 'book', 120, 60, 60, 30)", [other, other_unit])
    assert book(db, c2, at(day(), 9), resource=c2["res"], slug="casa-verde", name="Cliente Verde")["ok"]
    assert book(db, c, at(day(), 9), resource=c["res"])["ok"]
    mine = db.run(c["owner"], LIST, [c["tenant"]])
    assert [r[5] for r in mine] == ["Maria Souza"]
    theirs = db.run(other_owner, LIST, [other])
    assert [r[5] for r in theirs] == ["Cliente Verde"]


def test_the_public_flag_lets_through_only_a_provisional_booking_without_customer_and_its_expiry(db, shop):
    """O guarda da agenda, isolado numa tabela de prova com o mesmo gatilho, chamado por quem não tem permissão de escrita
    na agenda: o administrador do banco passa pela conferência de permissão, então ele não distingue nada."""
    c = shop
    t = c["tenant"]
    entity = db.admin("select legal_entity_id::text from public.units where id = %s", [c["unit"]])[0][0]
    nowrite, _, _ = db.member(t, c["owner"], 792003, ["customers.read", "customers.write", "schedule.read"], role_key="sem_escrita_agenda")
    customer = patient(db, c, "owner", "Cliente")
    cols = ("tenant_id, unit_id, legal_entity_id, resource_id, customer_id, starts_at, ends_at, status, hold_expires_at, source_channel")

    def put(conn, label, customer_id, status, source, hours):
        return conn.execute(
            f"insert into probe ({cols}) values (%s, %s, %s, %s, %s, now() + interval '{label} days', now() + interval '{label} days 30 minutes', "
            f"%s, now() + interval '{hours} hours', %s) returning id", [t, c["unit"], entity, c["res"], customer_id, status, source]).fetchone()[0]

    with db.owner() as conn:
        with conn.transaction(force_rollback=True):
            conn.execute("create temp table probe (like public.bookings including defaults)")
            conn.execute("create trigger g before insert or update on probe for each row execute function app.guard_booking()")
            confirmed = put(conn, "60", customer, "confirmed", "manual", 1)
            manual_held = put(conn, "61", None, "held", "manual", 1)
            conn.execute("grant all on probe to authenticated")
            conn.execute("set local role authenticated")
            conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": nowrite, "aal": "aal1"})])
            conn.execute("select set_config('app.public_booking', 'on', true)")
            put(conn, "62", None, "held", "public_profile", 1)  # o que a reserva pública pode fazer
            for args in (("63", customer, "held", "public_profile", 1), ("64", None, "held", "manual", 1),
                         ("65", None, "confirmed", "public_profile", 1)):
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with conn.transaction():
                        put(conn, *args)
            for victim in (confirmed, manual_held):  # nem tudo que vira "vencida" é uma reserva pública vencendo
                with pytest.raises(psycopg.errors.InsufficientPrivilege):
                    with conn.transaction():
                        conn.execute("update probe set status = 'expired' where id = %s", [victim])


def test_a_company_without_a_booking_policy_stores_nothing_even_with_a_service_switched_on(db, shop):
    c = shop
    reset_counters(db)
    other, other_owner, other_unit = provision(db, "by_professional")
    c2 = {"tenant": other, "owner": other_owner, "unit": other_unit}
    db.platform("select public.platform_set_entitlement(%s, 'scheduling', null, 'teste')", [other])
    db.run(other_owner, "select public.set_tenant_module(%s, 'scheduling', true)", [other])
    db.platform(FEATURE, [other, True])
    open_form(db, c2, slug="casa-verde")
    c2["item"] = service(db, c2, name="Consulta")
    db.run(other_owner, SERVICES, [other, [c2["item"]]])
    db.run(other_owner, "select public.set_public_booking_mode(%s, %s, 'book')", [other, c2["item"]])
    got = book(db, c2, at(day(), 9), slug="casa-verde", message="veja www.promo.com")  # suspeito: iria para a quarentena
    assert got == {"ok": False, "error": "unavailable"}
    assert db.admin("select count(*) from public.public_contact_requests where tenant_id = %s", [other])[0][0] == 0


def test_a_hold_that_ran_out_is_never_confirmed_even_before_anyone_swept_it(db, shop):
    c = shop
    assert book(db, c, at(day(), 9), resource=c["res"])["ok"]
    contact = db.admin("select id::text from public.public_contact_requests where tenant_id = %s", [c["tenant"]])[0][0]
    expire(db, c)  # vencida, mas ainda marcada como provisória: ninguém recolheu
    assert bookings(db, c)[0][0] == "held"
    assert "expired" in db.fails("23514", c["owner"], DECIDE, [c["tenant"], contact, "confirm", None, True])
    assert db.admin("select count(*) from public.customers where tenant_id = %s", [c["tenant"]])[0][0] == 0
    assert bookings(db, c)[0][0] == "held"


def test_a_public_booking_records_the_service_the_visitor_chose(db, shop):
    """O agendamento nasce com o serviço escolhido no histórico: depois de confirmado, a reserva de pacote confere esse serviço."""
    c = shop
    assert book(db, c, at(day(), 9), resource=c["res"])["ok"]
    rows = db.admin("select e.catalog_item_id, e.action from public.booking_service_events e where e.tenant_id = %s", [c["tenant"]])
    assert rows == [(uuid.UUID(c["item"]), "add")]
