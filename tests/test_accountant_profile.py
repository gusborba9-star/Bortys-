"""Perfil de contador: convite num passo, papel só de leitura, prazo de acesso e visão de várias empresas."""
import itertools

import psycopg
import pytest

from conftest import uid
from test_customer_portfolio import WORK, provision  # noqa: F401

INVITE = "select invitation_id::text, invitation_token from public.invite_accountant(%s, %s, %s, %s)"
ACCEPT = "select public.accept_invitation_link(%s)::text"
OVERVIEW = "select company, currency, in_cents, out_cents, entries from public.advisor_companies(%s)"
_n = itertools.count(1)


def mail(n):
    return f"contador{n}@exemplo.test"


def entry(db, tenant, unit, direction, cents, currency="BRL", days_ago=0):
    n = next(_n)
    entity = db.admin("select legal_entity_id from public.units where id = %s", [unit])[0][0]
    db.admin("insert into public.ledger_entries (tenant_id, unit_id, legal_entity_id, direction, amount_cents, "
             "currency, source_type, source_id) values (%s, %s, %s, %s, %s, %s, 'teste', %s)",
             [tenant, unit, entity, direction, cents, currency, f"e{n}"])
    if days_ago:
        db.admin("alter table public.ledger_entries disable trigger user")
        db.admin("update public.ledger_entries set created_at = now() - make_interval(days => %s) "
                 "where tenant_id = %s and unit_id = %s and source_id = %s", [days_ago, tenant, unit, f"e{n}"])
        db.admin("alter table public.ledger_entries enable trigger user")


def hire(db, tenant, owner, who, access_days=None):
    """Convida o contador e ele aceita; devolve o id do vínculo."""
    _, token = db.run(owner, INVITE, [tenant, mail(who), 7, access_days])[0]
    db.one(uid(who), ACCEPT, [token], email=mail(who))
    return db.admin("select id from public.memberships where tenant_id = %s and user_id = %s", [tenant, uid(who)])[0][0]


def test_the_accountant_reads_finance_and_nothing_personal(db):
    tenant, owner, unit = provision(db, "shared")
    entry(db, tenant, unit, "in", 5000)
    hire(db, tenant, owner, 720001)
    acc = uid(720001)
    assert db.run(acc, OVERVIEW, [30]) == [("Clínica " + db.admin("select name from public.tenants where id = %s", [tenant])[0][0].split()[-1],
                                           "BRL", 5000, 0, 1)]
    # lê o razão, mas não lê cliente, conversa nem auditoria, e não grava nada
    assert db.one(acc, "select count(*) from public.ledger_entries") == 1
    for table in ("customers", "conversations", "messages", "audit_events", "service_requests", "quotes"):
        assert db.one(acc, f"select count(*) from public.{table}") == 0, table
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        db.run(acc, "select public.invite_accountant(%s, 'x@exemplo.test', 7, null)", [tenant])
    with pytest.raises(psycopg.Error):
        db.run(acc, "insert into public.ledger_entries (tenant_id, unit_id, legal_entity_id, direction, amount_cents, "
                    "source_type, source_id) select %s, id, legal_entity_id, 'in', 1, 'x', 'y' from public.units "
                    "where id = %s", [tenant, unit])
    perms = {r[0] for r in db.admin("select rp.permission_code from public.role_permissions rp join public.roles r "
                                    "on r.tenant_id = rp.tenant_id and r.id = rp.role_id where r.tenant_id = %s "
                                    "and r.key = 'accountant'", [tenant])}
    assert perms == {"finance.read", "catalog.read", "stock.read"}


def test_the_role_is_created_once_and_the_invite_is_audited_without_the_email(db):
    tenant, owner, _ = provision(db, "shared")
    hire(db, tenant, owner, 720011)
    hire(db, tenant, owner, 720012)
    assert db.admin("select count(*) from public.roles where tenant_id = %s and key = 'accountant'", [tenant])[0][0] == 1
    rows = db.admin("select after::text from public.audit_events where tenant_id = %s and action = 'accountant_invited'",
                    [tenant])
    assert len(rows) == 2 and all("exemplo.test" not in r[0] for r in rows)


def test_access_with_a_deadline_ends_by_itself(db):
    tenant, owner, unit = provision(db, "shared")
    entry(db, tenant, unit, "out", 700)
    member = hire(db, tenant, owner, 720021, access_days=30)
    acc = uid(720021)
    until = db.admin("select valid_until - now() from public.memberships where id = %s", [member])[0][0]
    assert 29 <= until.days <= 30
    assert len(db.run(acc, OVERVIEW, [30])) == 1
    db.admin("update public.memberships set valid_from = now() - interval '40 days', "
             "valid_until = now() - interval '1 second' where id = %s", [member])
    assert db.run(acc, OVERVIEW, [30]) == []
    assert db.one(acc, "select count(*) from public.ledger_entries") == 0
    # sem prazo informado, o acesso segue sem vencer (comportamento de sempre)
    other = hire(db, tenant, owner, 720022)
    assert db.admin("select valid_until from public.memberships where id = %s", [other])[0][0] is None


def test_the_overview_lists_every_company_and_only_what_the_person_may_read(db):
    a, owner_a, unit_a = provision(db, "shared")
    b, owner_b, unit_b = provision(db, "shared")
    c, owner_c, unit_c = provision(db, "shared")
    entry(db, a, unit_a, "in", 1000)
    entry(db, a, unit_a, "in", 250, currency="USD")
    entry(db, a, unit_a, "out", 400)
    entry(db, a, unit_a, "in", 9999, days_ago=60)  # fora da janela
    entry(db, b, unit_b, "out", 300)
    entry(db, c, unit_c, "in", 123456)
    hire(db, a, owner_a, 720031)
    hire(db, b, owner_b, 720031)
    # na empresa C a pessoa é só atendente: sem financeiro, a empresa não aparece
    db.member(c, owner_c, 720031, ["customers.read"], role_key="atendente")
    rows = db.run(uid(720031), "select tenant_id::text, currency, in_cents, out_cents, entries from public.advisor_companies(30)")
    by = {(r[0], r[1]): r[2:] for r in rows}
    assert by == {(a, "BRL"): (1000, 400, 2), (a, "USD"): (250, 0, 1), (b, "BRL"): (0, 300, 1)}
    # janela maior inclui o lançamento antigo
    wide = {(r[0], r[1]): r[2:] for r in db.run(uid(720031), "select tenant_id::text, currency, in_cents, out_cents, entries "
                                                  "from public.advisor_companies(90)")}
    assert wide[(a, "BRL")] == (10999, 400, 3)
    # outra pessoa não vê nada de ninguém
    assert db.run(uid(720099), OVERVIEW, [30]) == []


def test_a_company_without_movement_still_appears_and_bad_periods_are_refused(db):
    tenant, owner, _ = provision(db, "shared")
    hire(db, tenant, owner, 720041)
    rows = db.run(uid(720041), "select currency, in_cents, out_cents, entries, last_entry_at from public.advisor_companies(30)")
    assert rows == [(None, 0, 0, 0, None)]
    for bad in (0, -1, 367, None):
        db.fails("22023", uid(720041), OVERVIEW, [bad])
    # sem login não há empresa nenhuma
    assert db.run(None, OVERVIEW, [30]) == []


def test_only_access_managers_invite_and_nobody_gives_more_than_they_hold(db):
    tenant, owner, _ = provision(db, "shared")
    reader, _, _ = db.member(tenant, owner, 720051, WORK, role_key="leitor")
    db.fails("42501", reader, INVITE, [tenant, mail(1), 7, None])
    stranger_tenant, stranger_owner, _ = provision(db, "shared")
    db.fails("42501", stranger_owner, INVITE, [tenant, mail(2), 7, None])
    db.fails("42501", None, INVITE, [tenant, mail(3), 7, None])
    # gestor de acessos sem financeiro não consegue dar o papel de contador, e o papel nem chega a existir
    manager, _, _ = db.member(tenant, owner, 720052, ["access.manage"], role_key="gestor_acessos")
    db.fails("42501", manager, INVITE, [tenant, mail(4), 7, None])
    assert db.admin("select count(*) from public.roles where tenant_id = %s and key = 'accountant'", [tenant])[0][0] == 0
    # entradas ruins
    for days in (0, 366, -5):
        db.fails("22023", owner, INVITE, [tenant, mail(5), 7, days])
    for email in ("", "sem-arroba", None, "a b@x.com"):
        db.fails("22023", owner, INVITE, [tenant, email, 7, None])
    db.fails("22023", owner, INVITE, [tenant, mail(6), 31, None])
    # convite pendente repetido
    db.run(owner, INVITE, [tenant, mail(7), 7, None])
    db.fails("23505", owner, INVITE, [tenant, mail(7), 7, None])


def test_the_deadline_can_be_extended_shortened_or_removed_and_is_audited(db):
    tenant, owner, _ = provision(db, "shared")
    member = str(hire(db, tenant, owner, 720061, access_days=10))
    SET = "select public.set_access_deadline(%s, %s, %s)"
    db.run(owner, SET, [tenant, member, 90])
    days = db.admin("select extract(day from valid_until - now()) from public.memberships where id = %s", [member])[0][0]
    assert 89 <= days <= 90
    assert db.run(owner, "select member_id::text from public.access_deadlines(%s)", [tenant]) == [(member,)]
    db.run(owner, SET, [tenant, member, None])
    assert db.admin("select valid_until from public.memberships where id = %s", [member])[0][0] is None
    assert db.run(owner, "select member_id::text from public.access_deadlines(%s)", [tenant]) == []
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'access_deadline_changed'",
                    [tenant])[0][0] == 2
    for bad in (0, 366, -1):
        db.fails("22023", owner, SET, [tenant, member, bad])


def test_deadlines_cannot_be_set_by_the_wrong_people_or_on_the_wrong_targets(db):
    tenant, owner, _ = provision(db, "shared")
    member = str(hire(db, tenant, owner, 720071))
    SET = "select public.set_access_deadline(%s, %s, %s)"
    owner_member = str(db.admin("select m.id from public.memberships m where m.tenant_id = %s and m.user_id = %s",
                                [tenant, owner])[0][0])
    # o próprio contador não prolonga nem encurta o seu acesso, e quem não administra acessos também não
    db.fails("42501", uid(720071), SET, [tenant, member, 365])
    reader, _, _ = db.member(tenant, owner, 720072, WORK, role_key="leitor")
    db.fails("42501", reader, SET, [tenant, member, 365])
    db.fails("42501", uid(720071), "select * from public.access_deadlines(%s)", [tenant])
    # a proprietária não pode pôr prazo em si mesma nem deixar a empresa sem proprietário
    db.fails("42501", owner, SET, [tenant, owner_member, 5])
    # vínculo de outra empresa ou inexistente
    other, other_owner, _ = provision(db, "shared")
    other_member = str(hire(db, other, other_owner, 720073))
    db.fails("22023", owner, SET, [tenant, other_member, 5])
    db.fails("22023", owner, SET, [tenant, "00000000-0000-0000-0000-000000000000", 5])
    # gestor de acessos não mexe no prazo de quem tem papel que ele não cobre
    manager, _, _ = db.member(tenant, owner, 720074, ["access.manage"], role_key="gestor_acessos")
    db.fails("42501", manager, SET, [tenant, member, 5])
    db.fails("42501", manager, SET, [tenant, owner_member, 5])
    # um segundo proprietário também não ganha prazo: a regra de proprietário ativo sem prazo vale para todos
    assert db.admin("select valid_until from public.memberships where id = %s", [owner_member])[0][0] is None


def test_a_returning_accountant_gets_the_new_deadline_and_a_suspended_one_cannot_be_given_one(db):
    tenant, owner, unit = provision(db, "shared")
    entry(db, tenant, unit, "in", 100)
    member = str(hire(db, tenant, owner, 720081, access_days=30))
    db.run(owner, "select public.set_membership_status(%s, %s, 'revoked')", [tenant, member])
    assert db.run(uid(720081), OVERVIEW, [30]) == []
    # volta com outro convite e outro prazo
    _, token = db.run(owner, INVITE, [tenant, mail(720081), 7, 90])[0]
    db.one(uid(720081), ACCEPT, [token], email=mail(720081))
    days = db.admin("select extract(day from valid_until - now()) from public.memberships where id = %s", [member])[0][0]
    assert 89 <= days <= 90 and len(db.run(uid(720081), OVERVIEW, [30])) == 1
    # e sem prazo, volta sem prazo
    db.run(owner, "select public.set_membership_status(%s, %s, 'revoked')", [tenant, member])
    _, token = db.run(owner, INVITE, [tenant, mail(720081), 7, None])[0]
    db.one(uid(720081), ACCEPT, [token], email=mail(720081))
    assert db.admin("select valid_until from public.memberships where id = %s", [member])[0][0] is None
    # suspenso, revogado ou convite pendente não ganham prazo
    db.run(owner, "select public.set_membership_status(%s, %s, 'suspended')", [tenant, member])
    db.fails("22023", owner, "select public.set_access_deadline(%s, %s, 5)", [tenant, member])
