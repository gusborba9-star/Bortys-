"""O3-11/C1b: do pedido de contato ao cliente, à solicitação e ao orçamento. Atômico, idempotente, sem duplicar cadastro."""
import uuid

import psycopg
import pytest

from test_customer_portfolio import clinic, patient, provision  # noqa: F401
from test_public_contact import ask, contact_on, open_form, inbox, HANDLE  # noqa: F401
from test_public_profile import SERVICES, service  # noqa: F401

CONVERT = "select public.convert_public_contact(%s, %s, %s, %s, %s, %s)"
MATCHES = "select customer_id, name, matched_by from public.public_contact_matches(%s, %s)"


def convert(db, c, request, who="owner", customer=None, new=False, quote=False, unit=None):
    return db.run(c[who], CONVERT, [c["tenant"], request, unit or c["unit"], customer, new, quote])[0][0]


def pending(db, c, **kw):
    ask(db, **kw)
    return str(inbox(db, c)[0][0])


def test_a_request_becomes_customer_and_request_in_one_step_and_keeps_its_origin(db, clinic):
    c = clinic
    open_form(db, c)
    request = pending(db, c, kind="booking", message="Queria marcar para sexta")
    done = convert(db, c, request)
    assert done["repeated"] is False and done["quote_id"] is None
    name, phone, system, code = db.admin("select name, phone, source_system, source_code from public.customers where id = %s",
                                         [done["customer_id"]])[0]
    assert (name, phone, system, code) == ("Maria Souza", "11977776666", "perfil_publico", request)
    summary, channel, status = db.admin("select summary, source_channel, status from public.service_requests where id = %s",
                                        [done["request_id"]])[0]
    assert summary == "[booking] Queria marcar para sexta" and channel == "public_profile" and status == "new"
    assert db.admin("select status, converted_customer_id::text, converted_request_id::text, converted_at is not null "
                    "from public.public_contact_requests where id = %s", [request])[0] == (
        "accepted", done["customer_id"], done["request_id"], True)
    row = inbox(db, c, "accepted")[0]
    assert str(row[0]) == request
    # o dono da empresa por profissional criou o cadastro e por isso o vê
    assert str(db.run(c["owner"], "select customer_id from public.public_contact_inbox(%s, 'accepted')", [c["tenant"]])[0][0]) == done["customer_id"]


def test_converting_twice_returns_the_same_result_and_creates_nothing(db, clinic):
    c = clinic
    open_form(db, c)
    request = pending(db, c)
    first = convert(db, c, request, quote=True)
    again = convert(db, c, request)
    assert again["repeated"] is True and {k: again[k] for k in ("customer_id", "request_id", "quote_id")} == {
        k: first[k] for k in ("customer_id", "request_id", "quote_id")}
    t = [c["tenant"]]
    assert db.admin("select count(*) from public.customers where source_system = 'perfil_publico' and tenant_id = %s", t)[0][0] == 1
    assert db.admin("select count(*) from public.service_requests where source_channel = 'public_profile' and tenant_id = %s", t)[0][0] == 1
    assert db.admin("select count(*) from public.quotes where tenant_id = %s", t)[0][0] == 1


def test_a_matching_customer_must_be_chosen_on_purpose_and_only_visible_ones_count(db, clinic):
    c = clinic
    open_form(db, c)
    existing = patient(db, c, "owner", "Maria S.")
    db.run(c["owner"], "update public.customers set phone = '(11) 97777-6666' where id = %s", [existing])
    request = pending(db, c)
    assert [(str(a), b, d) for a, b, d in db.run(c["owner"], MATCHES, [c["tenant"], request])] == [(existing, "Maria S.", "phone")]
    # outro profissional que edita clientes não enxerga a carteira do dono: nada de vazamento pelo casamento
    assert db.run(c["d1"], MATCHES, [c["tenant"], request]) == []
    db.fails("22023", c["owner"], CONVERT, [c["tenant"], request, c["unit"], None, False, False])
    assert db.admin("select count(*) from public.service_requests where tenant_id = %s", [c["tenant"]])[0][0] == 0
    done = convert(db, c, request, customer=existing)
    assert done["customer_id"] == existing
    assert db.admin("select count(*) from public.customers where source_system = 'perfil_publico' and tenant_id = %s",
                    [c["tenant"]])[0][0] == 0


def test_the_team_can_confirm_that_it_is_a_new_person(db, clinic):
    c = clinic
    open_form(db, c)
    existing = patient(db, c, "owner", "Maria S.")
    db.run(c["owner"], "update public.customers set email = 'maria@exemplo.com' where id = %s", [existing])
    request = pending(db, c, phone="(11) 90000-0000", email="Maria@Exemplo.com")
    assert db.run(c["owner"], MATCHES, [c["tenant"], request])[0][2] == "email"
    done = convert(db, c, request, new=True)
    assert done["customer_id"] != existing


def test_a_quote_is_born_as_a_draft_with_the_requested_service_and_the_request_is_converted(db, clinic):
    c = clinic
    open_form(db, c)
    item = service(db, c, name="Banho e tosa")
    db.run(c["owner"], SERVICES, [c["tenant"], [item]])
    request = pending(db, c, kind="quote", service_pos=1)
    done = convert(db, c, request, quote=True)
    status, total, request_id = db.admin("select status, total_cents, request_id::text from public.quotes where id = %s",
                                         [done["quote_id"]])[0]
    assert status == "draft" and request_id == done["request_id"]
    assert db.admin("select description, quantity from public.quote_lines where quote_id = %s", [done["quote_id"]])[0][0] == "Banho e tosa"
    assert db.admin("select status from public.service_requests where id = %s", [done["request_id"]])[0][0] == "converted"
    assert db.admin("select summary from public.service_requests where id = %s", [done["request_id"]])[0][0].startswith("[quote] Banho e tosa: ")


def test_quarantined_dismissed_unknown_and_foreign_requests_do_not_convert(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db, message="veja http://x.example")
    bad = inbox(db, c, "quarantine")[0][0]
    db.fails("22023", c["owner"], CONVERT, [c["tenant"], bad, c["unit"], None, False, False])
    good = pending(db, c, phone="(11) 91111-0000", message="outro assunto um")
    db.run(c["owner"], HANDLE, [c["tenant"], good, "dismiss"])
    db.fails("22023", c["owner"], CONVERT, [c["tenant"], good, c["unit"], None, False, False])
    db.fails("22023", c["owner"], CONVERT, [c["tenant"], str(uuid.uuid4()), c["unit"], None, False, False])
    other, other_owner, other_unit = provision(db, "by_professional")
    fresh = pending(db, c, phone="(11) 92222-0000", message="outro assunto dois")
    db.fails("22023", other_owner, CONVERT, [other, fresh, other_unit, None, False, False])
    db.fails("42501", other_owner, CONVERT, [c["tenant"], fresh, c["unit"], None, False, False])
    db.fails("22023", c["owner"], CONVERT, [c["tenant"], fresh, other_unit, None, False, False])
    db.fails("42501", None, CONVERT, [c["tenant"], fresh, c["unit"], None, False, False], role="anon")
    assert db.admin("select count(*) from public.customers where source_system = 'perfil_publico' and tenant_id = %s",
                    [c["tenant"]])[0][0] == 0


def test_a_customer_outside_the_callers_view_or_merged_cannot_be_picked(db, clinic):
    c = clinic
    open_form(db, c)
    hidden = patient(db, c, "d1", "Do doutor")
    request = pending(db, c)
    db.fails("22023", c["owner"], CONVERT, [c["tenant"], request, c["unit"], hidden, False, False])
    other, other_owner, _ = provision(db, "by_professional")
    foreign = patient(db, {"tenant": other, "d1": other_owner}, "d1", "De fora")
    db.fails("22023", c["owner"], CONVERT, [c["tenant"], request, c["unit"], foreign, False, False])


def test_deleting_the_customer_unlinks_the_request_and_old_converted_requests_are_cleaned(db, clinic):
    c = clinic
    open_form(db, c)
    request = pending(db, c)
    done = convert(db, c, request, quote=True)
    t = [c["tenant"]]
    db.admin("delete from public.quote_lines where tenant_id = %s", t)
    db.admin("delete from public.quotes where tenant_id = %s", t)
    db.admin("delete from public.service_requests where tenant_id = %s", t)
    db.admin("delete from public.customer_relationships where customer_id = %s", [done["customer_id"]])
    db.admin("delete from public.customers where id = %s", [done["customer_id"]])
    assert db.admin("select converted_customer_id, converted_request_id, converted_quote_id, converted_at is not null "
                    "from public.public_contact_requests where id = %s", [request])[0] == (None, None, None, True)
    db.admin("alter table public.public_contact_requests disable trigger a_guard")
    db.admin("update public.public_contact_requests set expires_at = now() - interval '1 minute', created_at = now() - interval '91 days' where id = %s", [request])
    db.admin("alter table public.public_contact_requests enable trigger a_guard")
    ask(db, phone="(11) 93333-0000", message="mais um")
    assert db.admin("select count(*) from public.public_contact_requests where id = %s", [request])[0][0] == 0


def test_the_conversion_link_cannot_be_rewritten_and_it_is_audited_without_personal_data(db, clinic):
    c = clinic
    open_form(db, c)
    request = pending(db, c)
    done = convert(db, c, request)
    db.admin_fails("22023", "update public.public_contact_requests set converted_customer_id = %s where id = %s",
                   [str(uuid.uuid4()), request])
    events = db.admin("select after::text from public.audit_events where tenant_id = %s and action = 'public_contact_converted'",
                      [c["tenant"]])
    assert len(events) == 1 and "Maria" not in events[0][0] and "11977776666" not in events[0][0]
    assert done["customer_id"] in events[0][0]


def test_the_physical_purge_of_the_customer_also_removes_the_contact_requests_that_became_it(db, clinic):
    c = clinic
    open_form(db, c)
    request = pending(db, c)
    done = convert(db, c, request, quote=True)
    other = pending(db, c, phone="(11) 94444-0000", message="outro pedido, outra pessoa")
    db.admin("update public.customers set erased_at = now(), retain_until = now() - interval '1 day', erasure_request = gen_random_uuid() "
             "where tenant_id = %s and id = %s", [c["tenant"], done["customer_id"]])
    assert db.admin("select app.purge_customer(%s, %s)", [c["tenant"], done["customer_id"]]) == [({},)]
    assert db.admin("select count(*) from public.public_contact_requests where id = %s", [request])[0][0] == 0
    assert db.admin("select count(*) from public.public_contact_requests where id = %s", [other])[0][0] == 1


def test_conversion_asks_for_each_permission_it_uses_before_creating_anything(db, clinic):
    c = clinic
    open_form(db, c)
    t = c["tenant"]
    only_customers, _, _ = db.member(t, c["owner"], 791001, ["customers.write"], role_key="so_clientes")
    no_customers, _, _ = db.member(t, c["owner"], 791002, ["requests.write", "quotes.write"], role_key="sem_clientes")
    no_quotes, _, _ = db.member(t, c["owner"], 791003, ["customers.write", "requests.write"], role_key="sem_orcamento")
    request = pending(db, c)
    args = [t, request, c["unit"], None, False]
    db.fails("42501", only_customers, CONVERT, [*args, False])  # sem permissão de solicitações na unidade
    db.fails("42501", no_customers, CONVERT, [t, request, c["unit"], None, True, False])  # sem permissão de clientes (cliente novo, sem passar pelo casamento)
    db.fails("42501", no_quotes, CONVERT, [*args, True])  # pediu orçamento sem poder criá-lo
    for table in ("customers", "service_requests", "quotes"):
        assert db.admin(f"select count(*) from public.{table} where tenant_id = %s and source_system is not distinct from source_system", [t])[0][0] == 0 \
            if table == "customers" else db.admin(f"select count(*) from public.{table} where tenant_id = %s", [t])[0][0] == 0
    assert db.admin("select status from public.public_contact_requests where id = %s", [request])[0][0] == "new"
    done = db.run(no_quotes, CONVERT, [*args, False])[0][0]  # sem pedir orçamento, a mesma pessoa converte
    assert done["quote_id"] is None and done["repeated"] is False


def test_a_customer_of_another_legal_entity_cannot_be_attached_to_a_unit_of_this_one(db, clinic):
    c = clinic
    open_form(db, c)
    t = c["tenant"]
    existing = patient(db, c, "owner", "Maria S.")  # nasce na única empresa legal que existe
    entity2 = str(db.one(c["owner"], "select public.create_legal_entity(%s, 'Segunda empresa', null)", [t]))
    unit2 = db.new_unit(t, c["owner"], "Filial", entity=entity2)
    request = pending(db, c)
    db.fails("22023", c["owner"], CONVERT, [t, request, unit2, existing, False, False])
    assert db.admin("select count(*) from public.service_requests where tenant_id = %s", [t])[0][0] == 0
    done = db.run(c["owner"], CONVERT, [t, request, c["unit"], existing, False, False])[0][0]
    assert done["customer_id"] == existing


def test_a_dismissed_or_expired_request_is_refused_by_the_conversion_itself(db, clinic):
    c = clinic
    open_form(db, c)
    t = c["tenant"]
    good = pending(db, c, phone="(11) 91111-0000", message="para descartar")
    db.run(c["owner"], HANDLE, [t, good, "dismiss"])
    assert "dismissed request" in db.fails("22023", c["owner"], CONVERT, [t, good, c["unit"], None, False, False])
    old = pending(db, c, phone="(11) 92222-0000", message="vai vencer")
    db.admin("alter table public.public_contact_requests disable trigger a_guard")
    db.admin("update public.public_contact_requests set expires_at = now() - interval '1 minute', created_at = now() - interval '2 days' where id = %s", [old])
    db.admin("alter table public.public_contact_requests enable trigger a_guard")
    assert "expired" in db.fails("22023", c["owner"], CONVERT, [t, old, c["unit"], None, False, False])
    assert db.admin("select count(*) from public.customers where tenant_id = %s and source_system = 'perfil_publico'", [t])[0][0] == 0


def test_a_match_needs_the_same_phone_not_just_any_phone(db, clinic):
    c = clinic
    open_form(db, c)
    other = patient(db, c, "owner", "Outra Pessoa")
    db.run(c["owner"], "update public.customers set phone = '(21) 98888-1111' where id = %s", [other])
    request = pending(db, c)  # o telefone do pedido é outro
    assert db.run(c["owner"], MATCHES, [c["tenant"], request]) == []
    assert db.run(c["owner"], CONVERT, [c["tenant"], request, c["unit"], None, False, False])[0][0]["customer_id"] != other


def test_the_conversion_link_and_its_time_cannot_be_rewritten(db, clinic):
    c = clinic
    open_form(db, c)
    request = pending(db, c)
    done = convert(db, c, request, quote=True)
    for column, value in (("converted_at", "now() + interval '1 day'"), ("converted_request_id", f"'{uuid.uuid4()}'"),
                          ("converted_quote_id", f"'{uuid.uuid4()}'")):
        with pytest.raises(psycopg.Error) as err:
            db.admin(f"update public.public_contact_requests set {column} = {value} where id = %s", [request])
        assert err.value.sqlstate == "22023", column
    assert db.admin("select converted_request_id::text from public.public_contact_requests where id = %s", [request])[0][0] == done["request_id"]


def test_the_cleanup_removes_converted_requests_but_keeps_the_accepted_ones_that_never_became_anything(db, clinic):
    c = clinic
    open_form(db, c)
    kept = pending(db, c, phone="(11) 91111-0000", message="aceito sem conversão")
    db.run(c["owner"], HANDLE, [c["tenant"], kept, "accept"])
    db.admin("alter table public.public_contact_requests disable trigger a_guard")
    db.admin("update public.public_contact_requests set expires_at = now() - interval '1 minute', created_at = now() - interval '91 days' where id = %s", [kept])
    db.admin("alter table public.public_contact_requests enable trigger a_guard")
    ask(db, phone="(11) 95555-4444", message="dispara a limpeza")
    assert db.admin("select status from public.public_contact_requests where id = %s", [kept])[0][0] == "accepted"
