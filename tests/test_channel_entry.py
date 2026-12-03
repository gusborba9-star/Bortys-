"""Canal do cliente, fatia C3: QR fixo da recepção, pedido do paciente e aprovação da equipe."""
import itertools
import uuid

from conftest import uid
from test_customer_channel import CH, as_email, case, provision  # noqa: F401

_k = itertools.count(1)


def entry(db, c, label="Recepção", unit=None, member=None, who="boss"):
    row = db.run(c[who], "select * from public.create_channel_entry(%s, %s, %s, %s)", [c["tenant"], label, unit, member])[0]
    return str(row[0]), row[1]


def ask(db, user, email, code, name="Joana Souza", phone="11 97777-6666"):
    return str(as_email(db, user, email, "select public.request_channel_link(%s, %s, %s)", [code, name, phone])[0][0])


def pending(db, c):
    return db.run(c["boss"], "select * from public.channel_requests(%s)", [c["tenant"]])


def test_entry_flow_creates_customer_link_and_lets_the_patient_write(db, case):
    c = case
    eid, code = entry(db, c)
    assert len(code) == 32
    prev = as_email(db, c["client"], "joana@exemplo.com", "select * from public.preview_channel_entry(%s)", [code])
    assert prev[0][1] == "Recepção"
    rid = ask(db, c["client"], "joana@exemplo.com", code)
    rows = pending(db, c)
    assert len(rows) == 1 and str(rows[0][0]) == rid and rows[0][1] == "Joana Souza" and rows[0][3] == "joana@exemplo.com"
    # antes da aprovação a pessoa não enxerga nada
    assert as_email(db, c["client"], "joana@exemplo.com", "select * from public.my_channel_companies()") == []
    link = str(db.run(c["boss"], "select public.approve_channel_request(%s, %s)", [c["tenant"], rid])[0][0])
    comp = as_email(db, c["client"], "joana@exemplo.com", "select link_id, customer_name from public.my_channel_companies()")
    assert [(str(r[0]), r[1]) for r in comp] == [(link, "Joana Souza")]
    cust = db.admin("select name, phone, email from public.customers where name = 'Joana Souza'")
    assert cust == [("Joana Souza", "11 97777-6666", "joana@exemplo.com")]
    st = db.admin("select mode, status, linked_email from public.customer_links where id = %s", [link])[0]
    assert st == ("entry", "active", "joana@exemplo.com")
    as_email(db, c["client"], "joana@exemplo.com", "select public.send_channel_report(%s, 'question', 'Oi')", [link])
    assert pending(db, c) == []
    db.fails("22023", c["boss"], "select public.approve_channel_request(%s, %s)", [c["tenant"], rid])


def test_approval_can_link_to_an_existing_customer_without_duplicating(db, case):
    c = case
    eid, code = entry(db, c)
    db.run(c["pro"], "update public.customers set email = 'maria@exemplo.com', phone = '11 95555-4444' where id = %s", [c["customer"]])
    rid = ask(db, c["client"], "maria@exemplo.com", code, name="Maria Cliente", phone="11 95555-4444")
    matches = db.run(c["boss"], "select customer_id::text, match_by from public.channel_request_matches(%s, %s)", [c["tenant"], rid])
    assert matches == [(c["customer"], "email")]
    before = db.admin("select count(*) from public.customers where tenant_id = %s", [c["tenant"]])[0][0]
    link = str(db.run(c["boss"], "select public.approve_channel_request(%s, %s, %s)", [c["tenant"], rid, c["customer"]])[0][0])
    assert db.admin("select count(*) from public.customers where tenant_id = %s", [c["tenant"]])[0][0] == before
    assert db.admin("select customer_id::text from public.customer_links where id = %s", [link])[0][0] == c["customer"]
    # quem já está vinculado e pede de novo não cria segundo vínculo
    rid2 = ask(db, c["client"], "maria@exemplo.com", code, name="Maria Cliente")
    assert str(db.run(c["boss"], "select public.approve_channel_request(%s, %s, %s)", [c["tenant"], rid2, c["customer"]])[0][0]) == link
    assert db.admin("select count(*) from public.customer_links where customer_id = %s and status = 'active'", [c["customer"]])[0][0] == 1


def test_matches_only_show_customers_the_approver_can_see(db):
    tenant, owner, unit = provision(db, "by_professional")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [tenant])
    db.run(owner, "select public.set_tenant_module(%s, 'channel', true)", [tenant])
    k = next(_k) * 10
    d1, d1m, _ = db.member(tenant, owner, 770001 + k, CH, role_key=f"ea{k}")
    d2, _, _ = db.member(tenant, owner, 770002 + k, CH, role_key=f"eb{k}")
    mine, theirs = str(uuid.uuid4()), str(uuid.uuid4())
    db.run(d1, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Ana Lima')", [tenant, mine])
    db.run(d2, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Ana Lima')", [tenant, theirs])
    code = db.run(d1, "select entry_code from public.create_channel_entry(%s, 'Sala 1', null, %s)", [tenant, d1m])[0][0]
    client = uid(770900 + k)
    rid = str(as_email(db, client, "ana@exemplo.com", "select public.request_channel_link(%s, 'Ana Lima', null)", [code])[0][0])
    got = db.run(d1, "select customer_id::text from public.channel_request_matches(%s, %s)", [tenant, rid])
    assert got == [(mine,)]
    db.fails("22023", d1, "select public.approve_channel_request(%s, %s, %s)", [tenant, rid, theirs])
    # cadastro novo: o profissional do QR passa a enxergar quem vai atender
    link = db.run(d2, "select public.approve_channel_request(%s, %s)", [tenant, rid])[0][0]
    created = db.admin("select customer_id::text from public.customer_links where id = %s", [link])[0][0]
    assert db.run(d1, "select count(*) from public.customers where id = %s", [created])[0][0] == 1
    assert str(db.admin("select created_member::text from public.customer_links where id = %s", [link])[0][0]) == str(d1m)


def test_unavailable_codes_answer_the_same(db, case):
    c = case
    eid, code = entry(db, c)
    for bad in ("0" * 32, "", "../", code[:-1], code.upper() + "x"):
        db.fails("22023", c["client"], "select * from public.preview_channel_entry(%s)", [bad], email="a@exemplo.com")
        db.fails("22023", c["client"], "select public.request_channel_link(%s, 'Nome', null)", [bad], email="a@exemplo.com")
    # maiúsculas do mesmo código valem (o celular pode capitalizar)
    assert as_email(db, c["client"], "a@exemplo.com", "select count(*) from public.preview_channel_entry(%s)", [code.upper()])[0][0] == 1
    db.fails("42501", None, "select * from public.preview_channel_entry(%s)", [code])
    db.run(c["boss"], "select public.revoke_channel_entry(%s, %s)", [c["tenant"], eid])
    db.fails("22023", c["client"], "select * from public.preview_channel_entry(%s)", [code], email="a@exemplo.com")
    db.fails("22023", c["client"], "select public.request_channel_link(%s, 'Nome', null)", [code], email="a@exemplo.com")
    db.run(c["boss"], "select public.revoke_channel_entry(%s, %s)", [c["tenant"], eid])  # repetir não quebra
    db.fails("22023", c["boss"], "select public.revoke_channel_entry(%s, %s)", [c["tenant"], str(uuid.uuid4())])


def test_module_off_closes_the_entry(db, case):
    c = case
    eid, code = entry(db, c)
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    db.fails("22023", c["client"], "select * from public.preview_channel_entry(%s)", [code], email="a@exemplo.com")
    db.fails("22023", c["client"], "select public.request_channel_link(%s, 'Nome', null)", [code], email="a@exemplo.com")
    db.fails("42501", c["boss"], "select * from public.create_channel_entry(%s, 'Outro', null, null)", [c["tenant"]])


def test_request_validation_and_limits(db, case):
    c = case
    eid, code = entry(db, c)
    for name, phone in (("", None), ("   ", None), ("x" * 121, None), ("Nome", "9" * 41)):
        db.fails("22023", c["client"], "select public.request_channel_link(%s, %s, %s)", [code, name, phone], email="a@exemplo.com")
    db.fails("22023", c["client"], "select public.request_channel_link(%s, 'Nome', null)", [code])  # sem e-mail na sessão
    first = ask(db, c["client"], "a@exemplo.com", code, name="Nome Um")
    again = ask(db, c["client"], "a@exemplo.com", code, name="Outro Nome")
    assert first == again and len(pending(db, c)) == 1
    assert pending(db, c)[0][1] == "Nome Um"


def test_pending_requests_cap_per_person_and_per_company(db, case):
    c = case
    eid, code = entry(db, c)
    db.admin("""insert into public.channel_requests (tenant_id, entry_id, user_id, linked_email, name)
                select %s, %s, gen_random_uuid(), 'x' || g || '@exemplo.com', 'Fulano ' || g from generate_series(1, 200) g""",
             [c["tenant"], eid])
    db.fails("53400", c["client"], "select public.request_channel_link(%s, 'Nome', null)", [code], email="a@exemplo.com")
    db.admin("delete from public.channel_requests where tenant_id = %s", [c["tenant"]])
    # a mesma pessoa não deixa mais de 10 pedidos abertos, em empresas diferentes
    for _ in range(10):
        t2, _o, _u = provision(db, "shared")
        e2 = db.admin("insert into public.channel_entries (tenant_id, code, label, created_by) values (%s, replace(gen_random_uuid()::text, '-', ''), 'X', gen_random_uuid()) returning id", [t2])[0][0]
        db.admin("insert into public.channel_requests (tenant_id, entry_id, user_id, linked_email, name) values (%s, %s, %s, 'a@exemplo.com', 'N')", [t2, e2, c["client"]])
    db.fails("53400", c["client"], "select public.request_channel_link(%s, 'Nome', null)", [code], email="a@exemplo.com")


def test_stale_pending_expires_and_the_person_can_ask_again(db, case):
    c = case
    eid, code = entry(db, c)
    first = ask(db, c["client"], "a@exemplo.com", code)
    db.admin("update public.channel_requests set created_at = now() - interval '15 days' where id = %s", [first])
    assert pending(db, c) == []
    second = ask(db, c["client"], "a@exemplo.com", code)
    assert second != first
    assert db.admin("select status from public.channel_requests where id = %s", [first])[0][0] == "rejected"


def test_reject_cancel_and_what_the_person_sees(db, case):
    c = case
    eid, code = entry(db, c)
    rid = ask(db, c["client"], "a@exemplo.com", code)
    mine = as_email(db, c["client"], "a@exemplo.com", "select company, request_status from public.my_channel_requests()")
    assert len(mine) == 1 and mine[0][1] == "pending"
    db.run(c["boss"], "select public.reject_channel_request(%s, %s)", [c["tenant"], rid])
    assert as_email(db, c["client"], "a@exemplo.com", "select request_status from public.my_channel_requests()") == [("rejected",)]
    db.fails("22023", c["boss"], "select public.reject_channel_request(%s, %s)", [c["tenant"], rid])
    assert as_email(db, c["client"], "a@exemplo.com", "select * from public.my_channel_companies()") == []
    rid2 = ask(db, c["client"], "a@exemplo.com", code)
    stranger = uid(771000)
    db.fails("22023", stranger, "select public.cancel_channel_request(%s)", [rid2], email="b@exemplo.com")
    as_email(db, c["client"], "a@exemplo.com", "select public.cancel_channel_request(%s)", [rid2])
    assert pending(db, c) == []
    db.fails("22023", c["client"], "select public.cancel_channel_request(%s)", [rid2], email="a@exemplo.com")


def test_only_channel_managers_of_the_company_decide(db, case):
    c = case
    eid, code = entry(db, c)
    rid = ask(db, c["client"], "a@exemplo.com", code)
    for sql in ("select * from public.channel_requests(%s)", "select * from public.channel_entries(%s)"):
        db.fails("42501", c["pro"], sql, [c["tenant"]])
    db.fails("42501", c["pro"], "select * from public.create_channel_entry(%s, 'X', null, null)", [c["tenant"]])
    db.fails("42501", c["pro"], "select public.approve_channel_request(%s, %s)", [c["tenant"], rid])
    db.fails("42501", c["pro"], "select public.reject_channel_request(%s, %s)", [c["tenant"], rid])
    db.fails("42501", c["pro"], "select * from public.channel_request_matches(%s, %s)", [c["tenant"], rid])
    db.fails("42501", c["pro"], "select public.revoke_channel_entry(%s, %s)", [c["tenant"], eid])
    other_tenant, other_owner, _ = provision(db, "shared")
    db.platform("select public.platform_set_entitlement(%s, 'channel', null, 'teste')", [other_tenant])
    db.run(other_owner, "select public.set_tenant_module(%s, 'channel', true)", [other_tenant])
    db.fails("42501", other_owner, "select * from public.channel_requests(%s)", [c["tenant"]])
    db.fails("42501", other_owner, "select public.approve_channel_request(%s, %s)", [c["tenant"], rid])
    # nenhuma tabela nova é lida direto
    for table in ("channel_entries", "channel_requests"):
        db.fails("42501", c["boss"], f"select * from public.{table}")
        db.fails("42501", c["client"], f"select * from public.{table}", email="a@exemplo.com")


def test_entry_labels_unit_and_member_checks_and_cap(db, case):
    c = case
    for label in ("", "   ", "x" * 81):
        db.fails("22023", c["boss"], "select * from public.create_channel_entry(%s, %s, null, null)", [c["tenant"], label])
    db.fails("22023", c["boss"], "select * from public.create_channel_entry(%s, 'A', %s, null)", [c["tenant"], str(uuid.uuid4())])
    db.fails("22023", c["boss"], "select * from public.create_channel_entry(%s, 'A', null, %s)", [c["tenant"], str(uuid.uuid4())])
    for i in range(20):
        entry(db, c, f"QR {i}")
    db.fails("53400", c["boss"], "select * from public.create_channel_entry(%s, 'a mais', null, null)", [c["tenant"]])
    rows = db.run(c["boss"], "select entry_label, entry_active from public.channel_entries(%s)", [c["tenant"]])
    assert len(rows) == 20


def test_entry_of_a_professional_names_him_and_counts_pending(db, case):
    c = case
    db.run(c["pro"], "select public.set_my_display_name(%s, 'Dr. Paulo')", [c["tenant"]])
    pro_m = db.admin("select m.id::text from public.memberships m where m.tenant_id = %s and m.user_id = %s", [c["tenant"], c["pro"]])[0][0]
    eid, code = entry(db, c, "Sala do Dr. Paulo", member=pro_m)
    prev = as_email(db, c["client"], "a@exemplo.com", "select professional from public.preview_channel_entry(%s)", [code])
    assert prev == [("Dr. Paulo",)]
    ask(db, c["client"], "a@exemplo.com", code)
    row = db.run(c["boss"], "select entry_professional, entry_pending, entry_code from public.channel_entries(%s)", [c["tenant"]])[0]
    assert row == ("Dr. Paulo", 1, code)
    rid = pending(db, c)[0][0]
    link = db.run(c["boss"], "select public.approve_channel_request(%s, %s)", [c["tenant"], rid])[0][0]
    assert db.admin("select created_member::text from public.customer_links where id = %s", [link])[0][0] == pro_m
    as_email(db, c["client"], "a@exemplo.com", "select public.send_channel_report(%s, 'report', 'Estou bem')", [link])
    who = db.admin("select t.assignee_id::text from public.care_tasks t join public.customer_reports r on r.task_id = t.id where r.link_id = %s", [link])[0][0]
    assert who == pro_m


def test_entry_of_a_unit_stops_when_the_unit_is_not_active(db, case):
    c = case
    unit = str(db.admin("select id from public.units where tenant_id = %s limit 1", [c["tenant"]])[0][0])
    eid, code = entry(db, c, "Da unidade", unit=unit)
    assert as_email(db, c["client"], "u@exemplo.com", "select * from public.preview_channel_entry(%s)", [code])
    db.admin("update public.units set state = 'closing', closing_deadline = now() + interval '1 day' where id = %s", [unit])
    db.fails("22023", c["client"], "select * from public.preview_channel_entry(%s)", [code], email="u@exemplo.com")
    db.fails("22023", c["client"], "select public.request_channel_link(%s, 'Nome', null)", [code], email="u@exemplo.com")


def test_entry_refuses_a_professional_who_left_and_a_closing_unit(db, case):
    c = case
    db.admin("update public.memberships set status = 'suspended' where id = %s", [c["boss_m"]])
    db.fails("22023", c["owner"], "select * from public.create_channel_entry(%s, 'A', null, %s)", [c["tenant"], c["boss_m"]])
    unit = str(db.admin("select id from public.units where tenant_id = %s limit 1", [c["tenant"]])[0][0])
    db.admin("update public.units set state = 'closing', closing_deadline = now() + interval '1 day' where id = %s", [unit])
    db.fails("22023", c["owner"], "select * from public.create_channel_entry(%s, 'A', %s, null)", [c["tenant"], unit])


def test_approval_refuses_a_merged_customer(db, case):
    c = case
    eid, code = entry(db, c)
    other = str(uuid.uuid4())
    db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Outra Pessoa')", [c["tenant"], other])
    db.admin("update public.customers set merged_into = %s, merged_at = now() where id = %s", [other, c["customer"]])
    rid = ask(db, c["client"], "m@exemplo.com", code, name="Maria Cliente")
    db.fails("22023", c["boss"], "select public.approve_channel_request(%s, %s, %s)", [c["tenant"], rid, c["customer"]])


def test_suggestions_are_capped_at_five(db, case):
    c = case
    eid, code = entry(db, c)
    for i in range(7):
        db.run(c["pro"], "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Joana Souza')", [c["tenant"], str(uuid.uuid4())])
    rid = ask(db, c["client"], "j@exemplo.com", code, name="Joana Souza")
    assert len(db.run(c["boss"], "select * from public.channel_request_matches(%s, %s)", [c["tenant"], rid])) == 5
