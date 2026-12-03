"""Compartilhar a ficha de um cliente com alguém de fora: só leitura, só o escolhido, com prazo, revogável e registrado."""
import itertools
import uuid

import psycopg
import pytest

from conftest import insert, uid
from test_customer_portfolio import WORK, provision  # noqa: F401

SHARER = WORK + ["customers.share", "schedule.read", "workorders.read"]
CREATE = "select public.create_customer_share(%s, %s, %s, %s, %s)::text"
VIEW = "select kind, detail, status, amount_cents from public.shared_customer_timeline(%s)"
MINE = "select share_id::text, company, customer, sections from public.my_customer_shares()"
_n = itertools.count(1)


def mail(n):
    return f"externo{n}@exemplo.test"


@pytest.fixture
def case(db):
    tenant, owner, unit = provision(db, "shared")
    sharer, _, _ = db.member(tenant, owner, 740001 + next(_n) * 10, SHARER, role_key=f"compart{next(_n)}")
    base = {"tenant_id": tenant}
    scope = {**base, "unit_id": unit}
    customer = str(uuid.uuid4())
    db.run(sharer, "insert into public.customers (tenant_id, id, name, email, phone) values (%s, %s, 'Maria Cliente', "
                   "'maria@exemplo.test', '11999990000')", [tenant, customer])
    insert(db, sharer, "consent_records", {**base, "customer_id": customer, "purpose": "marketing", "channel": "email",
                                           "version": "1", "granted": True, "origin": "balcao"})
    request = insert(db, sharer, "service_requests", {**scope, "customer_id": customer, "summary": "Revisão do contrato"})
    insert(db, sharer, "quotes", {**scope, "customer_id": customer, "request_id": request})
    conversation = insert(db, sharer, "conversations", {**scope, "customer_id": customer, "channel": "phone"})
    insert(db, sharer, "messages", {**scope, "conversation_id": conversation, "direction": "inbound", "body": "segredo"})
    entity = db.admin("select legal_entity_id from public.units where id = %s", [unit])[0][0]
    resource = str(uuid.uuid4())
    db.admin("insert into public.resources (tenant_id, unit_id, id, name) values (%s, %s, %s, 'Sala')", [tenant, unit, resource])
    db.admin("insert into public.bookings (tenant_id, unit_id, legal_entity_id, resource_id, customer_id, starts_at, ends_at, status) "
             "values (%s, %s, %s, %s, %s, now() + interval '1 day', now() + interval '1 day 1 hour', 'confirmed')",
             [tenant, unit, entity, resource, customer])
    db.admin("insert into public.work_orders (tenant_id, unit_id, legal_entity_id, customer_id) values (%s, %s, %s, %s)",
             [tenant, unit, entity, customer])
    return {"tenant": tenant, "owner": owner, "unit": unit, "sharer": sharer, "customer": customer}


def share(db, c, who, sections=("requests", "quotes"), days=7, by=None):
    return db.one(by or c["owner"], CREATE, [c["tenant"], c["customer"], mail(who), list(sections), days])


def see(db, who, share_id):
    return db.run(uid(who), VIEW, [share_id], email=mail(who))


def test_the_outside_person_sees_the_chosen_sections_and_nothing_personal(db, case):
    c = case
    sid = share(db, c, 740101)
    rows = see(db, 740101, sid)
    assert sorted(r[0] for r in rows) == ["customer", "quote", "request"]
    assert [r[1] for r in rows if r[0] == "request"] == ["Revisão do contrato"]
    # não vê contato, conversas, mensagens nem consentimentos: a função só devolve o que está nas seções
    assert all("maria@" not in str(r) and "segredo" not in str(r) and "11999990000" not in str(r) for r in rows)
    mine = db.run(uid(740101), MINE, email=mail(740101))
    assert mine == [(sid, mine[0][1], "Maria Cliente", ["quotes", "requests"])]
    # só as seções pedidas
    only = share(db, c, 740102, sections=["quotes"])
    assert sorted(r[0] for r in see(db, 740102, only)) == ["customer", "quote"]
    nothing = share(db, c, 740103, sections=[])
    assert [r[0] for r in see(db, 740103, nothing)] == ["customer"]
    everything = share(db, c, 740104, sections=["requests", "quotes", "bookings", "work_orders"])
    assert sorted(r[0] for r in see(db, 740104, everything)) == ["booking", "customer", "quote", "request", "work_order"]
    for who, sections, expected in [(740105, ["bookings"], ["booking", "customer"]), (740106, ["work_orders"], ["customer", "work_order"]),
                                    (740107, ["requests"], ["customer", "request"])]:
        assert sorted(r[0] for r in see(db, who, share(db, c, who, sections=sections))) == expected


def test_nothing_else_is_reachable_for_the_outside_person(db, case):
    c = case
    sid = share(db, c, 740111)
    person = uid(740111)
    for table in ("customer_shares", "customer_share_views"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(person, f"select count(*) from public.{table}", email=mail(740111))
    for table in ("service_requests", "quotes", "messages"):
        assert db.run(person, f"select count(*) from public.{table}", email=mail(740111)) == [(0,)]
    assert db.run(person, "select count(*) from public.customers", email=mail(740111)) == [(0,)]
    for fn in ("public.customer_share_list(%s, %s)", "public.revoke_customer_share(%s, %s)"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(person, f"select * from {fn}", [c["tenant"], c["customer"]], email=mail(740111))
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(person, CREATE, [c["tenant"], c["customer"], mail(1), [], 7], email=mail(740111))
    assert sid


def test_only_the_person_named_opens_it(db, case):
    c = case
    sid = share(db, c, 740121)
    assert see(db, 740122, sid) == []                       # outra pessoa, outro e-mail
    assert db.run(uid(740121), VIEW, [sid], email=mail(740122)) == []   # conta certa, e-mail trocado
    assert db.run(uid(740121), VIEW, [sid]) == []           # sem e-mail na sessão
    assert len(db.run(uid(740121), VIEW, [sid], email=mail(740121).upper())) == 3  # caixa não diferencia a mesma pessoa
    assert db.run(uid(740122), MINE, email=mail(740122)) == []
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(None, VIEW, [sid])
    assert db.run(uid(740121), VIEW, [str(uuid.uuid4())], email=mail(740121)) == []


def test_it_expires_by_itself_and_can_be_revoked_and_the_company_can_see_the_openings(db, case):
    c = case
    sid = share(db, c, 740131)
    assert len(see(db, 740131, sid)) == 3
    listing = db.run(c["owner"], "select id::text, email, views from public.customer_share_list(%s, %s)", [c["tenant"], c["customer"]])
    assert listing == [(sid, mail(740131), 1)]
    see(db, 740131, sid)  # mesma janela de 10 minutos: não conta de novo
    assert db.run(c["owner"], "select views from public.customer_share_list(%s, %s)", [c["tenant"], c["customer"]]) == [(1,)]
    db.run(c["owner"], "select public.revoke_customer_share(%s, %s)", [c["tenant"], sid])
    assert see(db, 740131, sid) == [] and db.run(uid(740131), MINE, email=mail(740131)) == []
    db.run(c["owner"], "select public.revoke_customer_share(%s, %s)", [c["tenant"], sid])  # repetir não faz mal
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'customer_share_revoked'",
                    [c["tenant"]])[0][0] == 1
    # vencimento
    other = share(db, c, 740132)
    db.admin("update public.customer_shares set created_at = now() - interval '2 days', expires_at = now() - interval '1 second' "
             "where id = %s", [other])
    assert see(db, 740132, other) == [] and db.run(uid(740132), MINE, email=mail(740132)) == []


def test_company_suspension_closes_every_share(db, case):
    c = case
    sid = share(db, c, 740141)
    assert len(see(db, 740141, sid)) == 3
    db.admin("update public.tenants set status = 'suspended' where id = %s", [c["tenant"]])
    assert see(db, 740141, sid) == [] and db.run(uid(740141), MINE, email=mail(740141)) == []


def test_who_may_share_and_what_they_may_give_away(db, case):
    c = case
    # sem a permissão de compartilhar
    plain, _, _ = db.member(c["tenant"], c["owner"], 740151, WORK, role_key="sem_compartilhar")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(plain, CREATE, [c["tenant"], c["customer"], mail(2), [], 7])
    # outra empresa
    _, stranger, _ = provision(db, "shared")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(stranger, CREATE, [c["tenant"], c["customer"], mail(3), [], 7])
    # não entrega o que não lê: sem agenda, não compartilha agenda
    limited, _, _ = db.member(c["tenant"], c["owner"], 740152, WORK + ["customers.share"], role_key="sem_agenda")
    db.fails("22023", limited, CREATE, [c["tenant"], c["customer"], mail(4), ["bookings"], 7])
    db.fails("22023", limited, CREATE, [c["tenant"], c["customer"], mail(4), ["work_orders"], 7])
    assert db.run(limited, CREATE, [c["tenant"], c["customer"], mail(4), ["requests"], 7])
    # seções e entradas fora do combinado
    for sections in (["conversations"], ["consents"], ["requests", "x"], ["*"]):
        db.fails("22023", c["owner"], CREATE, [c["tenant"], c["customer"], mail(5), sections, 7])
    for days in (0, 31, -1, None):
        db.fails("22023", c["owner"], CREATE, [c["tenant"], c["customer"], mail(5), [], days])
    for email in ("", "sem-arroba", None, "a b@x.com", "a@b"):
        db.fails("22023", c["owner"], CREATE, [c["tenant"], c["customer"], email, [], 7])
    # cliente inexistente ou de outra empresa
    db.fails("22023", c["owner"], CREATE, [c["tenant"], str(uuid.uuid4()), mail(6), [], 7])
    # gravar direto na tabela não funciona
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(c["owner"], "insert into public.customer_shares (tenant_id, customer_id, email, created_by, expires_at) "
                           "values (%s, %s, 'x@y.zz', %s, now() + interval '1 day')", [c["tenant"], c["customer"], c["owner"]])
    # nem o administrador do banco passa do limite de 31 dias
    with pytest.raises(psycopg.errors.CheckViolation):
        db.admin("insert into public.customer_shares (tenant_id, customer_id, email, created_by, expires_at) "
                 "values (%s, %s, 'x@y.zz', %s, now() + interval '40 days')", [c["tenant"], c["customer"], c["owner"]])
    # e a auditoria registra o compartilhamento sem o e-mail
    rows = db.admin("select after::text from public.audit_events where tenant_id = %s and action = 'customer_shared'", [c["tenant"]])
    assert rows and all("exemplo.test" not in r[0] for r in rows)


def test_a_clinic_professional_cannot_share_a_customer_that_is_not_theirs(db):
    tenant, owner, unit = provision(db, "by_professional")
    one, _, _ = db.member(tenant, owner, 740161, SHARER, role_key="medico_a")
    two, _, _ = db.member(tenant, owner, 740162, SHARER, role_key="medico_b")
    customer = str(uuid.uuid4())
    db.run(one, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Paciente')", [tenant, customer])
    # a outra profissional não enxerga o cliente: não compartilha, e o dono também não (não herda a carteira)
    for who in (two, owner):
        db.fails("22023", who, CREATE, [tenant, customer, mail(7), [], 7])
    assert db.run(one, CREATE, [tenant, customer, mail(7), [], 7])
    # quem não enxerga o cliente também não lista nem revoga o que ele compartilhou
    assert db.run(two, "select * from public.customer_share_list(%s, %s)", [tenant, customer]) == []


def test_the_active_shares_of_a_customer_are_capped(db, case):
    c = case
    for i in range(20):
        share(db, c, 740200 + i)
    db.fails("53400", c["owner"], CREATE, [c["tenant"], c["customer"], mail(9), [], 7])
    # revogar libera uma vaga
    first = db.run(c["owner"], "select id::text from public.customer_share_list(%s, %s) order by created_at limit 1",
                   [c["tenant"], c["customer"]])[0][0]
    db.run(c["owner"], "select public.revoke_customer_share(%s, %s)", [c["tenant"], first])
    assert share(db, c, 740300)


def test_the_viewing_log_cannot_be_changed(db, case):
    c = case
    sid = share(db, c, 740171)
    see(db, 740171, sid)
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.admin("update public.customer_share_views set bucket = 0")
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.admin("delete from public.customer_share_views")
