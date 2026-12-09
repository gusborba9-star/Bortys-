"""Ciclo de vida do acesso e da empresa: matriz completa de transições (Etapa 1 do fechamento).

Os demais arquivos cobrem cada caso importante; aqui a matriz é percorrida inteira, para que
nenhuma combinação de estado de origem × destino dependa de ter sido lembrada.
"""
import pytest

from conftest import uid

STATUS = "select public.set_membership_status(%s, %s, %s)"
COUNT = "select count(*) from public.customers"
PERMS = ["customers.read", "customers.write"]


def put(db, a, n, status):
    """Cria o acesso 'n' no estado pedido, por caminhos legítimos; devolve (usuário, acesso)."""
    t = a["tenant"]
    if status == "invited":
        user = uid(n)
        return user, db.one(a["owner"], "select public.invite_member(%s, %s)", [t, user])
    user, member, _ = db.member(t, a["owner"], n, PERMS)
    if status in ("suspended", "revoked"):
        db.run(a["owner"], STATUS, [t, member, "suspended"])
    if status == "revoked":
        db.run(a["owner"], STATUS, [t, member, "revoked"])
    return user, member


# estado de origem → destino → resultado esperado (None = aceito; senão o código recusado)
MATRIX = {
    "invited":   {"active": "22023", "suspended": "22023", "revoked": None},
    "active":    {"active": "22023", "suspended": None, "revoked": None},
    "suspended": {"active": None, "suspended": None, "revoked": None},
    "revoked":   {"active": "22023", "suspended": "22023", "revoked": "22023"},
}
CASES = [(src, dst, want) for src, row in MATRIX.items() for dst, want in row.items()]


@pytest.mark.parametrize("src,dst,want", CASES)
def test_every_membership_transition_is_decided(db, a, src, dst, want):
    t = a["tenant"]
    _, member = put(db, a, 300, src)
    if want:
        db.fails(want, a["owner"], STATUS, [t, member, dst])
        assert db.admin("select status from public.memberships where id = %s", [member])[0][0] == src
    else:
        db.run(a["owner"], STATUS, [t, member, dst])
        assert db.admin("select status from public.memberships where id = %s", [member])[0][0] == dst


@pytest.mark.parametrize("status,sees", [("active", 1), ("suspended", 0), ("revoked", 0), ("invited", 0)])
def test_each_status_gives_exactly_the_access_it_names(db, a, status, sees):
    user, _ = put(db, a, 310, status)
    assert db.one(user, COUNT) == sees
    if not sees:
        db.fails("42501", user, "insert into public.customers (tenant_id, name) values (%s, 'x')", [a["tenant"]])


@pytest.mark.parametrize("status,occupies", [("invited", True), ("active", True), ("suspended", True), ("revoked", False)])
def test_seat_occupancy_follows_the_status(db, a, status, occupies):
    t = a["tenant"]
    before = db.one(a["owner"], "select in_use from public.account_capacity(%s) where kind = 'member'", [t])
    put(db, a, 320, status)
    after = db.one(a["owner"], "select in_use from public.account_capacity(%s) where kind = 'member'", [t])
    assert after - before == (1 if occupies else 0)


@pytest.mark.parametrize("state", ["suspended", "closed", "provisioning"])
def test_company_state_stops_everyone_and_active_restores(db, a, state):
    t = a["tenant"]
    user, _, _ = db.member(t, a["owner"], 330, PERMS)
    assert db.one(user, COUNT) == 1
    db.platform("select public.platform_set_tenant_status(%s, %s, 'teste de matriz')", [t, state])
    for who in (user, a["owner"]):
        assert db.one(who, COUNT) == 0
        db.fails("42501", who, "insert into public.customers (tenant_id, name) values (%s, 'x')", [t])
    db.fails("42501", a["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [t, db.admin(
        "select id from public.memberships where tenant_id = %s and user_id = %s", [t, user])[0][0]])
    db.platform("select public.platform_set_tenant_status(%s, 'active', 'volta da matriz')", [t])
    assert db.one(user, COUNT) == 1
    audited = db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'status' and entity_type = 'tenants'", [t])[0][0]
    assert audited == 2


def test_an_unknown_company_state_or_company_is_refused(db, a):
    db.fails("23514", uid(1), "select public.platform_set_tenant_status(%s, 'apagada', 'estado inexistente')",
             [a["tenant"]], aal="aal2")
    db.fails("22023", uid(1), "select public.platform_set_tenant_status(%s, 'active', 'empresa inexistente')",
             ["00000000-0000-0000-0000-000000000000"], aal="aal2")


def test_a_pending_invitation_is_not_accepted_while_the_company_is_not_active(db, a):
    t = a["tenant"]
    user, _ = put(db, a, 340, "invited")
    db.platform("select public.platform_set_tenant_status(%s, 'closed', 'teste de matriz')", [t])
    db.fails("42501", user, "select public.accept_invitation(%s)", [t])
    db.platform("select public.platform_set_tenant_status(%s, 'active', 'volta da matriz')", [t])
    db.run(user, "select public.accept_invitation(%s)", [t])
