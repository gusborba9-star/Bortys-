"""Convite por e-mail com link de uso único: fluxo com duas empresas e os ataques contra ele."""
import threading
import time

import psycopg
import pytest

from conftest import NEW_UNIT, SUPPORT, cnpj, uid

START, CLOSE = "select public.start_unit_closing(%s, %s)", "select public.close_unit(%s, %s)"

ANA, BIA = uid(900), uid(901)
ANA_MAIL, BIA_MAIL = "ana@exemplo.test", "bia@exemplo.test"
CREATE = "select invitation_id::text, invitation_token from public.create_invitation(%s, %s, %s, %s, %s)"
ACCEPT = "select public.accept_invitation_link(%s)::text"
PREVIEW = "select company, role_name, unit_name from public.invitation_preview(%s)"
DIRECTORY = "select member_id::text, member_email, expires is not null from public.invitation_directory(%s)"
STATUS = "select public.set_membership_status(%s, %s, %s)"
COMPANIES = "select slug from public.tenants order by slug"


def role(db, company, key="leitor", permissions=("customers.read",), by=None):
    return str(db.one(by or company["owner"], "select public.save_role(%s, %s, %s, %s)",
                      [company["tenant"], key, key.title(), list(permissions)]))


def invite(db, company, role_id, email=ANA_MAIL, unit=None, days=7, by=None):
    return db.run(by or company["owner"], CREATE, [company["tenant"], email, role_id, unit, days])[0]


def accept(db, token, user=ANA, email=ANA_MAIL):
    return db.one(user, ACCEPT, [token], email=email)


def refused(db, token, user=ANA, email=ANA_MAIL):
    """Nem ver, nem aceitar."""
    assert db.run(user, PREVIEW, [token], email=email) == []
    db.fails("42501", user, ACCEPT, [token], email=email)


def membership(db, company, member):
    return db.admin("""select user_id::text, status from public.memberships
                       where tenant_id = %s and id = %s""", [company["tenant"], member])[0]


def roles_of(db, company, member):
    return {r[0] for r in db.admin(
        """select r.key from public.role_assignments a join public.roles r
           on r.tenant_id = a.tenant_id and r.id = a.role_id
           where a.tenant_id = %s and a.membership_id = %s""", [company["tenant"], member])}


def in_use(db, company):
    return db.one(company["owner"], "select in_use from public.account_capacity(%s) where kind = 'member'",
                  [company["tenant"]])


# ───────── fluxo com duas empresas ─────────

def test_full_journey_with_two_companies(db, a, b):
    in_a, token_a = invite(db, a, role(db, a))
    assert db.run(ANA, COMPANIES, email=ANA_MAIL) == []  # convite pendente não abre nada
    assert db.run(ANA, PREVIEW, [token_a], email=ANA_MAIL) == [("Empresa a", "Leitor", None)]
    assert accept(db, token_a) == a["tenant"]
    assert db.run(ANA, COMPANIES, email=ANA_MAIL) == [("a",)]
    assert membership(db, a, in_a) == (ANA, "active")

    _, token_b = invite(db, b, role(db, b))
    assert accept(db, token_b) == b["tenant"]
    assert db.run(ANA, COMPANIES, email=ANA_MAIL) == [("a",), ("b",)]

    # quem administra a outra empresa não alcança este vínculo
    db.fails("42501", b["owner"], STATUS, [a["tenant"], in_a, "revoked"])
    db.fails("22023", b["owner"], STATUS, [b["tenant"], in_a, "revoked"])
    db.run(a["owner"], STATUS, [a["tenant"], in_a, "revoked"])
    # vale na consulta seguinte, e só na empresa que revogou
    assert db.run(ANA, COMPANIES, email=ANA_MAIL) == [("b",)]
    assert db.run(ANA, "select count(*) from public.customers where tenant_id = %s", [a["tenant"]],
                  email=ANA_MAIL) == [(0,)]


def test_email_is_compared_without_case_or_spaces(db, a):
    _, token = invite(db, a, role(db, a), email="  Ana@Exemplo.TEST ")
    assert accept(db, token, email="ANA@exemplo.test") == a["tenant"]


def test_owner_can_invite_another_owner(db, a):
    owner_role = db.admin("select id::text from public.roles where tenant_id = %s and is_owner", [a["tenant"]])[0][0]
    _, token = invite(db, a, owner_role)
    accept(db, token)
    assert db.one(ANA, "select app.is_owner(%s)", [a["tenant"]], email=ANA_MAIL) is True


def test_invitation_limited_to_a_unit(db, a):
    _, token = invite(db, a, role(db, a), unit=a["unit"])
    assert db.run(ANA, PREVIEW, [token], email=ANA_MAIL) == [("Empresa a", "Leitor", "Matriz")]
    accept(db, token)
    assert [db.one(ANA, "select app.has_perm(%s, 'customers.read', %s)", [a["tenant"], u], email=ANA_MAIL)
            for u in (a["unit"], a["unit2"], None)] == [True, False, False]


# ───────── o token ─────────

def test_only_a_digest_of_the_token_is_stored_and_nobody_reads_it(db, a):
    _, token = invite(db, a, role(db, a))
    assert len(token) == 64 and set(token) <= set("0123456789abcdef")
    stored = db.admin("select encode(token_hash, 'hex'), row_to_json(i)::text from app.invitations i")[0]
    assert token not in stored[1] and stored[0] != token and len(stored[0]) == 64
    assert db.admin("select count(*) from public.audit_events where after::text like %s", [f"%{token}%"]) == [(0,)]
    for user in (a["owner"], ANA, SUPPORT):
        db.fails("42501", user, "select * from app.invitations")
    other = invite(db, a, role(db, a), email=BIA_MAIL)[1]
    assert other != token


def test_wrong_person_cannot_see_or_use_the_invitation(db, a, b):
    member, token = invite(db, a, role(db, a))
    refused(db, token, BIA, BIA_MAIL)
    refused(db, token, b["owner"], "dono-b@exemplo.test")
    refused(db, token, a["owner"], "dono-a@exemplo.test")
    refused(db, token, ANA, None)  # sessão sem e-mail
    refused(db, token, ANA, "")
    assert membership(db, a, member) == (None, "invited")
    assert accept(db, token) == a["tenant"]


def test_anonymous_and_signed_out_get_nothing(db, a):
    _, token = invite(db, a, role(db, a))
    for sql in (ACCEPT, PREVIEW):
        db.fails("42501", None, sql, [token])
        db.fails("42501", None, sql, [token], role="anon")
    with pytest.raises(psycopg.Error) as err, db.session(ANA, email=ANA_MAIL) as conn:
        conn.execute("""select set_config('request.jwt.claims',
            jsonb_build_object('sub', %s::text, 'email', %s::text, 'is_anonymous', true)::text, true)""",
                     [ANA, ANA_MAIL])
        conn.execute(ACCEPT, [token])
    assert err.value.sqlstate == "42501"


@pytest.mark.parametrize("forged", ["", "0" * 64, None, "' or true --"])
def test_forged_token_is_refused(db, a, forged):
    invite(db, a, role(db, a))
    refused(db, forged)


def test_the_digest_does_not_work_as_the_token(db, a):
    invite(db, a, role(db, a))
    refused(db, db.admin("select encode(token_hash, 'hex') from app.invitations")[0][0])


def test_invitation_works_once(db, a):
    member, token = invite(db, a, role(db, a))
    accept(db, token)
    refused(db, token)
    refused(db, token, BIA, ANA_MAIL)  # outra conta com o mesmo e-mail
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    refused(db, token)  # nem para voltar depois de revogado


def test_expired_invitation_is_refused(db, a):
    _, token = invite(db, a, role(db, a), days=1)
    db.admin("update app.invitations set expires_at = clock_timestamp() - interval '1 second'")
    refused(db, token)


def test_cancelled_invitation_is_refused(db, a):
    member, token = invite(db, a, role(db, a))
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    refused(db, token)
    assert db.run(ANA, COMPANIES, email=ANA_MAIL) == []


def test_pending_invitation_cannot_be_activated_by_the_administrator(db, a):
    member, _ = invite(db, a, role(db, a))
    for status in ("active", "suspended"):
        db.fails("22023", a["owner"], STATUS, [a["tenant"], member, status])
    db.admin_fails("23514", "update public.memberships set status = 'active' where id = %s", [member])
    db.admin_fails("23514", "update public.memberships set status = 'suspended' where id = %s", [member])


def test_suspended_company_does_not_receive_people(db, a):
    _, token = invite(db, a, role(db, a))
    db.platform("select public.platform_set_tenant_status(%s, 'suspended', 'teste de suspensao')", [a["tenant"]])
    refused(db, token)


# ───────── quem pode convidar ─────────

def test_only_who_manages_access_invites(db, a, b):
    reader = role(db, a)
    clerk = db.member(a["tenant"], a["owner"], 910, ["customers.read", "customers.write"])[0]
    local = db.member(a["tenant"], a["owner"], 911, ["access.manage", "customers.read"], unit=a["unit"])[0]
    for user in (clerk, local, b["owner"], SUPPORT, uid(999), None):
        db.fails("42501", user, CREATE, [a["tenant"], ANA_MAIL, reader, None, 7])
    db.fails("42501", None, CREATE, [a["tenant"], ANA_MAIL, reader, None, 7], role="anon")
    assert db.admin("select count(*) from app.invitations") == [(0,)]


def test_cannot_invite_above_own_access(db, a):
    manager = db.member(a["tenant"], a["owner"], 912, ["access.manage", "customers.read"])[0]
    owner_role = db.admin("select id::text from public.roles where tenant_id = %s and is_owner", [a["tenant"]])[0][0]
    finance = role(db, a, "caixa", ["finance.read"])
    for target in (owner_role, finance):
        db.fails("42501", manager, CREATE, [a["tenant"], ANA_MAIL, target, None, 7])
    _, token = invite(db, a, role(db, a), by=manager)
    assert accept(db, token) == a["tenant"]


def test_role_unit_and_company_must_match(db, a, b):
    mine, theirs = role(db, a), role(db, b)
    owner_role = db.admin("select id::text from public.roles where tenant_id = %s and is_owner", [a["tenant"]])[0][0]
    for role_id, unit in [(theirs, None), (uid(999), None), (None, None), (mine, b["unit"]), (mine, uid(999)),
                          (owner_role, a["unit"])]:
        db.fails("22023", a["owner"], CREATE, [a["tenant"], ANA_MAIL, role_id, unit, 7])
    db.fails("42501", a["owner"], CREATE, [b["tenant"], ANA_MAIL, theirs, None, 7])


def test_closed_unit_receives_no_invitation(db, a):
    mine = role(db, a)
    closed = str(db.one(a["owner"], NEW_UNIT, [a["tenant"], "Ponto", None, cnpj(a["tax_root"], "0009")]))
    for sql in (START, CLOSE):
        db.run(a["owner"], sql, [a["tenant"], closed])
    db.fails("22023", a["owner"], CREATE, [a["tenant"], ANA_MAIL, mine, closed, 7])


@pytest.mark.parametrize("email", [
    None, "", "ana", "ana@", "@exemplo.test", "ana@exemplo", "a na@exemplo.test", "ana@exemplo.test,b@x.test",
    "ana@exemplo.test\r\nbcc:x@y.test", "<ana@exemplo.test>", "a" * 250 + "@x.test"])
def test_email_must_look_like_one(db, a, email):
    db.fails("22023", a["owner"], CREATE, [a["tenant"], email, role(db, a), None, 7])


@pytest.mark.parametrize("days", [None, 0, -1, 31, 10000])
def test_validity_is_bounded(db, a, days):
    db.fails("22023", a["owner"], CREATE, [a["tenant"], ANA_MAIL, role(db, a), None, days])


@pytest.mark.parametrize("lose", ["revoked", "suspended", "unassigned", "weakened", "no_manage", "lapsed",
                                  "only_unit"])
def test_invitation_dies_with_the_authority_of_whoever_sent_it(db, a, lose):
    manager, member, manager_role = db.member(a["tenant"], a["owner"], 913, ["access.manage", "customers.read"])
    _, token = invite(db, a, role(db, a), by=manager)
    if lose == "unassigned":
        assignment = db.admin("select id from public.role_assignments where membership_id = %s", [member])[0][0]
        db.run(a["owner"], "select public.unassign_role(%s, %s)", [a["tenant"], assignment])
    elif lose in ("weakened", "no_manage"):
        kept = ["access.manage"] if lose == "weakened" else ["customers.read"]
        db.run(a["owner"], "select public.save_role(%s, 'r913', 'Papel', %s)", [a["tenant"], kept])
    elif lose == "lapsed":
        db.admin("""update public.memberships set valid_from = now() - interval '2 days',
                    valid_until = now() - interval '1 day' where id = %s""", [member])
    elif lose == "only_unit":
        db.admin("update public.role_assignments set unit_id = %s where membership_id = %s", [a["unit"], member])
    else:
        db.run(a["owner"], STATUS, [a["tenant"], member, lose])
    refused(db, token)


def test_invitation_dies_when_the_role_grows_beyond_the_sender(db, a):
    manager = db.member(a["tenant"], a["owner"], 914, ["access.manage", "customers.read"])[0]
    _, token = invite(db, a, role(db, a), by=manager)
    role(db, a, permissions=["customers.read", "finance.read"])
    refused(db, token)


def test_owner_invitation_dies_when_the_sender_stops_being_owner(db, a):
    owner_role = db.admin("select id::text from public.roles where tenant_id = %s and is_owner", [a["tenant"]])[0][0]
    second, member, _ = db.member(a["tenant"], a["owner"], 918, ["access.manage", "customers.read"])
    assignment = db.one(a["owner"], "select public.assign_role(%s, %s, %s, null)", [a["tenant"], member, owner_role])
    _, token = invite(db, a, owner_role, by=second)
    db.run(a["owner"], "select public.unassign_role(%s, %s)", [a["tenant"], assignment])
    refused(db, token)  # continua administrando acessos, mas já não pode dar o papel de proprietário


def test_old_link_does_not_wake_up_with_a_later_invitation_by_id(db, a):
    member, token = invite(db, a, role(db, a))
    accept(db, token)
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    db.run(a["owner"], "select public.invite_member(%s, %s)", [a["tenant"], ANA])
    refused(db, token)
    refused(db, token, BIA, ANA_MAIL)


@pytest.mark.parametrize("again", [None, "by_id"])
def test_link_issued_before_a_revocation_does_not_bring_the_person_back(db, a, again):
    user, member, _ = db.member(a["tenant"], a["owner"], 919, ["finance.read"])
    pending, token = invite(db, a, role(db, a))  # quem convida não sabe que a pessoa já é membro
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    if again:
        db.run(a["owner"], "select public.invite_member(%s, %s)", [a["tenant"], user])
    refused(db, token, user)
    assert membership(db, a, member) == (user, "invited" if again else "revoked")
    assert membership(db, a, pending) == (None, "invited")
    # um convite novo, posterior à revogação, volta a valer
    db.run(a["owner"], STATUS, [a["tenant"], pending, "revoked"])
    _, fresh = invite(db, a, role(db, a))
    assert accept(db, fresh, user) == a["tenant"]
    assert membership(db, a, member) == (user, "active")


def test_revocation_elsewhere_does_not_kill_the_link(db, a, b):
    user, member, _ = db.member(b["tenant"], b["owner"], 920, ["finance.read"])
    _, token = invite(db, a, role(db, a))
    db.run(b["owner"], STATUS, [b["tenant"], member, "revoked"])
    assert accept(db, token, user) == a["tenant"]


# ───────── vagas, repetição e quem já tinha vínculo ─────────

def test_pending_invitation_takes_a_seat(db, a):
    reader = role(db, a)
    used = in_use(db, a)
    db.platform("select public.platform_set_limits(%s, 10, %s, 3, 'teste de vagas')", [a["tenant"], used + 1])
    member, _ = invite(db, a, reader)
    assert in_use(db, a) == used + 1
    db.fails("53400", a["owner"], CREATE, [a["tenant"], BIA_MAIL, reader, None, 7])
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    _, token = invite(db, a, reader, email=BIA_MAIL)
    accept(db, token, BIA, BIA_MAIL)
    assert in_use(db, a) == used + 1


def test_one_pending_invitation_per_email(db, a, b):
    reader = role(db, a)
    member, _ = invite(db, a, reader)
    db.fails("23505", a["owner"], CREATE, [a["tenant"], "ANA@exemplo.test", reader, None, 7])
    invite(db, b, role(db, b))  # em outra empresa é outro convite
    db.admin("update app.invitations set expires_at = clock_timestamp() - interval '1 second'")
    db.fails("23505", a["owner"], CREATE, [a["tenant"], ANA_MAIL, reader, None, 7])  # vencido ainda ocupa
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    _, token = invite(db, a, reader)
    assert accept(db, token) == a["tenant"]


@pytest.mark.parametrize("status", ["active", "suspended"])
def test_invitation_does_not_change_who_already_belongs(db, a, status):
    member, token = invite(db, a, role(db, a))
    accept(db, token)
    if status == "suspended":
        db.run(a["owner"], STATUS, [a["tenant"], member, "suspended"])
    pending, again = invite(db, a, role(db, a, "caixa", ["finance.read"]))
    db.fails("23505", ANA, ACCEPT, [again], email=ANA_MAIL)
    assert membership(db, a, member) == (ANA, status)
    assert roles_of(db, a, member) == {"leitor"}
    assert membership(db, a, pending) == (None, "invited")


def test_whoever_returns_gets_only_what_the_new_invitation_gives(db, a):
    user, member, _ = db.member(a["tenant"], a["owner"], 915, ["finance.read", "finance.write"])
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    used = in_use(db, a)
    pending, token = invite(db, a, role(db, a))
    accept(db, token, user)
    assert membership(db, a, member) == (user, "active")
    assert roles_of(db, a, member) == {"leitor"}
    assert membership(db, a, pending) == (None, "revoked") and roles_of(db, a, pending) == set()
    assert in_use(db, a) == used + 1
    assert db.one(user, "select app.has_perm(%s, 'finance.read')", [a["tenant"]]) is False


def test_old_roles_left_behind_do_not_come_back(db, a):
    user, member, old = db.member(a["tenant"], a["owner"], 916, ["finance.read"])
    db.admin("update public.memberships set status = 'revoked' where id = %s", [member])  # sem a função
    _, token = invite(db, a, role(db, a))
    accept(db, token, user)
    assert roles_of(db, a, member) == {"leitor"}


def test_invitation_by_id_and_by_email_become_one_membership(db, a):
    old = str(db.one(a["owner"], "select public.invite_member(%s, %s)", [a["tenant"], ANA]))
    caixa = role(db, a, "caixa", ["finance.read"])
    db.run(a["owner"], "select public.assign_role(%s, %s, %s)", [a["tenant"], old, caixa])
    used = in_use(db, a)
    pending, token = invite(db, a, role(db, a))
    accept(db, token)
    assert membership(db, a, old) == (ANA, "active") and roles_of(db, a, old) == {"caixa", "leitor"}
    assert membership(db, a, pending) == (None, "revoked")
    assert in_use(db, a) == used


def test_pending_membership_has_no_owner_and_only_pending_may_lack_one(db, a):
    db.fails("22023", a["owner"], "select public.invite_member(%s, null)", [a["tenant"]])
    db.admin_fails("23514", """insert into public.memberships (tenant_id, user_id, status)
        values (%s, null, 'active')""", [a["tenant"]])


# ───────── lista de e-mails ─────────

def test_directory_is_for_who_manages_access(db, a, b):
    member, token = invite(db, a, role(db, a))
    waiting, _ = invite(db, a, role(db, a), email=BIA_MAIL)
    invite(db, b, role(db, b), email="outra@exemplo.test")
    accept(db, token)
    assert sorted(db.run(a["owner"], DIRECTORY, [a["tenant"]])) == sorted(
        [(member, ANA_MAIL, False), (waiting, BIA_MAIL, True)])
    for user in (ANA, b["owner"], SUPPORT, None):
        db.fails("42501", user, DIRECTORY, [a["tenant"]])
    db.fails("42501", None, DIRECTORY, [a["tenant"]], role="anon")


def test_directory_follows_the_membership_that_was_revived(db, a):
    user, member, _ = db.member(a["tenant"], a["owner"], 917, ["customers.read"])
    db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"])
    _, token = invite(db, a, role(db, a))
    accept(db, token, user)
    assert db.run(a["owner"], DIRECTORY, [a["tenant"]]) == [(str(member), ANA_MAIL, False)]


# ───────── disputas ─────────

def race(*calls):
    barrier, results = threading.Barrier(len(calls)), []

    def run(call):
        barrier.wait()
        try:
            call()
            results.append("ok")
        except psycopg.Error as error:
            results.append(error.sqlstate)

    threads = [threading.Thread(target=run, args=[c]) for c in calls]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=60)
    return sorted(results)


def test_two_acceptances_at_once_use_the_invitation_once(db, a):
    _, token = invite(db, a, role(db, a))
    users = [uid(920 + n) for n in range(8)]
    assert race(*[lambda u=u: accept(db, token, u) for u in users]) == ["42501"] * 7 + ["ok"]
    assert db.admin("select count(*) from public.memberships where user_id = any(%s)", [users]) == [(1,)]


def test_cancel_and_accept_at_once_leave_a_consistent_result(db, a):
    reader = role(db, a)
    for n in range(6):
        email = f"disputa{n}@exemplo.test"
        member, token = invite(db, a, reader, email=email)
        user = uid(940 + n)
        race(lambda: accept(db, token, user, email),
             lambda: db.run(a["owner"], STATUS, [a["tenant"], member, "revoked"]))
        # cancelamento é a última palavra: revogado, com ou sem aceitação antes
        assert membership(db, a, member)[1] == "revoked"
        assert roles_of(db, a, member) == set()


def test_two_invitations_for_the_same_email_at_once(db, a):
    reader = role(db, a)
    assert race(*[lambda: invite(db, a, reader) for _ in range(6)]) == ["23505"] * 5 + ["ok"]
    assert db.admin("select count(*) from app.invitations") == [(1,)]


def while_open(db, first_user, sql, params, second, email=None):
    """Roda `second` enquanto a transação de `first_user` ainda não confirmou; devolve o resultado dele."""
    results = []

    def run():
        try:
            second()
            results.append("ok")
        except psycopg.Error as error:
            results.append(error.sqlstate)

    thread = threading.Thread(target=run)
    with db.session(first_user, email=email) as conn:
        conn.execute(sql, params)
        thread.start()
        for _ in range(100):  # até a segunda terminar ou ficar parada numa trava
            if results or db.admin("""select count(*) from pg_stat_activity
                    where datname = current_database() and wait_event_type = 'Lock'""")[0][0]:
                break
            time.sleep(0.05)
    thread.join(timeout=60)
    return results


def test_second_acceptance_waits_and_does_not_take_the_place_of_the_first(db, a):
    member, token = invite(db, a, role(db, a))
    assert while_open(db, ANA, ACCEPT, [token], lambda: accept(db, token, BIA), email=ANA_MAIL) == ["42501"]
    assert membership(db, a, member) == (ANA, "active")


def test_second_invitation_waits_for_the_first(db, a):
    reader = role(db, a)
    assert while_open(db, a["owner"], CREATE, [a["tenant"], ANA_MAIL, reader, None, 7],
                      lambda: invite(db, a, reader)) == ["23505"]
    assert db.admin("select count(*) from app.invitations") == [(1,)]
