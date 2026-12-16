"""Modalidades do Solo e medição de uso: catálogo, troca para cima e para baixo, complementos, ledger e concorrência."""
import json
import threading
from concurrent.futures import ThreadPoolExecutor

import psycopg
import pytest

from conftest import PLATFORM, SUPPORT, uid

OPERATOR = uid(3)
SET = "select public.platform_set_modality(%s, %s, 'teste de modalidade', %s)::text"
PREVIEW = "select public.platform_modality_preview(%s, %s)::text"
ALLOW = "select public.platform_set_allowance(%s, 'ai_credit', %s, 'teste de franquia')"
MLIMITS = "select public.platform_set_modality_limits(%s, %s, %s, %s, 'teste de limites')"
TERMS = "select public.platform_set_meter_terms(%s, 'ai_credit', %s, %s, 'teste de condições')"
GRANT = "select public.platform_grant_credits(%s, 'ai_credit', %s, %s, %s, %s, 'teste de crédito')"
RESERVE = "select app.reserve_usage(%s, 'ai_credit', %s, %s, 'teste')"
SETTLE = "select app.settle_usage(%s)"
RELEASE = "select app.release_usage(%s)"
USAGE = "select public.platform_tenant_usage(%s)::text"
FUTURE = "now() + interval '30 days'"


@pytest.fixture(autouse=True)
def operator(db):
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'operator')", [OPERATOR])


def as_json(text):
    return json.loads(text)


def usage(db, tenant):
    return as_json(db.platform(USAGE, [tenant])[0][0])["meters"][0]


def effective(db, tenant, module):
    return db.admin("select app.module_effective(%s, %s)", [tenant, module])[0][0]


def entitlement(db, tenant, module):
    rows = db.admin("select valid_until from public.tenant_entitlements where tenant_id = %s and module_key = %s",
                    [tenant, module])
    return rows[0][0] if rows else "none"


def reserve(db, tenant, qty, key):
    return str(db.admin(RESERVE, [tenant, qty, key])[0][0])


def future(db, days=30):
    return db.admin("select now() + make_interval(days => %s)", [days])[0][0]


# ───────────────────────── catálogo ─────────────────────────

def test_catalog_has_three_solo_modalities_closed_over_dependencies_and_no_commercial_values(db):
    assert db.admin("select key from public.modalities where line = 'solo' order by sort_order") == [
        ("individual",), ("essencial",), ("operacional",)]
    for key in ("individual", "essencial", "operacional"):
        assert db.admin("select app.modality_closed(%s)", [key])[0][0]
    individual = {r[0] for r in db.admin("select module_key from public.modality_modules where modality_key = 'individual'")}
    essencial = {r[0] for r in db.admin("select module_key from public.modality_modules where modality_key = 'essencial'")}
    operacional = {r[0] for r in db.admin("select module_key from public.modality_modules where modality_key = 'operacional'")}
    assert individual < essencial < operacional
    # nenhum valor comercial presumido: sem limite, sem franquia, sem complemento
    assert db.admin("select count(*) from public.modalities where max_units is not null or max_members is not null "
                    "or max_legal_entities is not null")[0][0] == 0
    assert db.admin("select count(*) from public.modality_allowances")[0][0] == 0
    assert db.admin("select count(*) from public.addons")[0][0] == 0


def test_a_modality_missing_a_dependency_cannot_be_applied(db, a):
    db.admin("delete from public.modality_modules where modality_key = 'individual' and module_key = 'crm'")
    message = db.fails("22023", PLATFORM, SET, [a["tenant"], "individual", False], aal="aal2")
    assert "dependency" in message
    assert db.admin("select count(*) from public.tenant_modality")[0][0] == 0


# ───────────────────────── quem pode ─────────────────────────

def test_only_platform_staff_changes_modalities_and_only_the_owner_changes_the_catalog(db, a, b):
    t = a["tenant"]
    db.fails("42501", a["owner"], SET, [t, "individual", False], aal="aal2")
    db.fails("42501", SUPPORT, SET, [t, "individual", False], aal="aal2")
    db.fails("42501", PLATFORM, SET, [t, "individual", False], aal="aal1")  # sem segundo fator
    db.fails("42501", OPERATOR, ALLOW, ["individual", 5], aal="aal2")
    db.fails("42501", a["owner"], ALLOW, ["individual", 5], aal="aal2")
    db.fails("42501", OPERATOR, TERMS, [t, None, 3], aal="aal2")
    db.fails("42501", OPERATOR, MLIMITS, ["individual", 1, 1, 1], aal="aal2")
    assert db.run(OPERATOR, SET, [t, "individual", False], aal="aal2")  # operadora troca
    # a equipe de suporte lê, mas não altera
    assert db.run(SUPPORT, "select public.platform_tenant_modality(%s)::text", [t], aal="aal2")
    # a empresa vê o próprio consumo só com a permissão certa
    assert db.run(a["owner"], "select public.my_usage(%s)::text", [t])
    db.fails("42501", b["owner"], "select public.my_usage(%s)::text", [t])
    user, _, _ = db.member(t, a["owner"], 701, ["catalog.read"])
    db.fails("42501", user, "select public.my_usage(%s)::text", [t])


def test_tables_and_internal_functions_are_not_reachable_by_users(db, a):
    for table in ("modalities", "usage_ledger", "usage_reservations", "tenant_modality", "tenant_addons"):
        db.fails("42501", a["owner"], f"select count(*) from public.{table}")
    db.fails("42501", a["owner"], RESERVE, [a["tenant"], 1, "k"])
    db.fails("42501", a["owner"], "select app.usage_buckets(%s, 'ai_credit')", [a["tenant"]])


# ───────────────────────── trocar de modalidade ─────────────────────────

def test_first_assignment_grants_modules_records_history_and_changes_nothing_else(db, a):
    t = a["tenant"]
    db.admin("delete from public.tenant_entitlements where tenant_id = %s and module_key in ('scheduling', 'inventory')", [t])
    before_limits = db.admin("select max_units, max_members, max_legal_entities from public.tenant_limits where tenant_id = %s", [t])
    plan = as_json(db.platform(PREVIEW, [t, "essencial"])[0][0])
    assert plan["from"] is None and plan["fits"] and "scheduling" in plan["modules_granted"]
    assert db.admin("select count(*) from public.tenant_modality")[0][0] == 0  # a prévia não grava
    result = as_json(db.platform(SET, [t, "essencial", False])[0][0])
    assert result["changed"] and result["modules_granted"] == plan["modules_granted"]
    assert entitlement(db, t, "scheduling") is None and entitlement(db, t, "inventory") is None
    assert db.admin("select max_units, max_members, max_legal_entities from public.tenant_limits where tenant_id = %s", [t]) == before_limits
    hist = db.admin("select from_modality, to_modality from public.tenant_modality_history where tenant_id = %s", [t])
    assert hist == [(None, "essencial")]
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'modality'", [t])[0][0] == 1
    # repetir a mesma modalidade não muda nada nem duplica o histórico
    again = as_json(db.platform(SET, [t, "essencial", False])[0][0])
    assert again["changed"] is False
    assert db.admin("select count(*) from public.tenant_modality_history where tenant_id = %s", [t])[0][0] == 1


def test_enable_flag_turns_the_new_modules_on_for_the_company(db, a):
    t = a["tenant"]
    db.admin("delete from public.tenant_modules where tenant_id = %s and module_key = 'scheduling'", [t])
    db.admin("delete from public.tenant_entitlements where tenant_id = %s and module_key = 'scheduling'", [t])
    db.platform(SET, [t, "essencial", False])
    assert not effective(db, t, "scheduling")  # concedido, mas a empresa ainda não ligou
    db.platform(SET, [t, "operacional", True])
    assert effective(db, t, "scheduling")


def test_downgrade_keeps_every_record_and_upgrade_brings_the_modules_back(db, a):
    t = a["tenant"]
    db.platform(SET, [t, "essencial", False])
    counts = db.admin("select (select count(*) from public.bookings where tenant_id = %s), "
                      "(select count(*) from public.stock_items where tenant_id = %s), "
                      "(select count(*) from public.quotes where tenant_id = %s)", [t, t, t])
    assert effective(db, t, "scheduling") and effective(db, t, "inventory")
    result = as_json(db.platform(SET, [t, "individual", False])[0][0])
    assert set(result["modules_expired"]) == {"inventory", "scheduling", "channel"}
    assert not effective(db, t, "scheduling") and not effective(db, t, "inventory")
    assert effective(db, t, "crm") and effective(db, t, "finance")
    # nada foi apagado: as linhas continuam e o direito só ganhou fim de vigência
    assert db.admin("select (select count(*) from public.bookings where tenant_id = %s), "
                    "(select count(*) from public.stock_items where tenant_id = %s), "
                    "(select count(*) from public.quotes where tenant_id = %s)", [t, t, t]) == counts
    assert entitlement(db, t, "scheduling") is not None and entitlement(db, t, "scheduling") != "none"
    db.platform(SET, [t, "essencial", False])
    assert effective(db, t, "scheduling") and effective(db, t, "inventory")
    assert db.admin("select count(*) from public.tenant_modality_history where tenant_id = %s", [t])[0][0] == 3


def test_downgrade_keeps_a_manual_entitlement_outside_the_old_modality(db, a):
    t = a["tenant"]
    db.platform(SET, [t, "essencial", False])
    db.platform("select public.platform_set_entitlement(%s, 'connect', null, 'exceção combinada')", [t])
    db.platform(SET, [t, "individual", False])
    assert entitlement(db, t, "connect") is None  # a exceção manual não era da modalidade: intacta


def test_downgrade_that_does_not_fit_is_refused_whole(db, a):
    t = a["tenant"]
    db.platform(SET, [t, "essencial", False])
    db.member(t, a["owner"], 702, ["catalog.read"])
    db.platform(MLIMITS, ["individual", 10, 1, 3])
    plan = as_json(db.platform(PREVIEW, [t, "individual"])[0][0])
    assert not plan["fits"] and "member" in " ".join(plan["limits_exceeded_by_occupation"])
    message = db.fails("55000", PLATFORM, SET, [t, "individual", False], aal="aal2")
    assert "occupation exceeds" in message
    assert db.admin("select modality_key from public.tenant_modality where tenant_id = %s", [t]) == [("essencial",)]
    assert effective(db, t, "scheduling")  # nenhum direito mudou
    assert db.admin("select max_members from public.tenant_limits where tenant_id = %s", [t]) == [(60,)]


def test_modality_limits_are_applied_through_the_existing_limit_mechanism(db, a):
    t = a["tenant"]
    db.platform(MLIMITS, ["essencial", 4, 20, 2])
    db.platform(SET, [t, "essencial", False])
    assert db.admin("select max_units, max_members, max_legal_entities from public.tenant_limits where tenant_id = %s", [t]) == [(4, 20, 2)]
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and action = 'limits'", [t])[0][0] == 1
    # o limite contratado continua valendo na trava que já existia
    db.platform("select public.platform_set_limits(%s, 2, 20, 2, 'teste')", [t])
    db.fails("53400", a["owner"], "select public.create_unit(%s, 'x', null, %s)",
             [t, db.unit_args(t)[3]])


def test_history_and_ledger_cannot_be_rewritten(db, a):
    t = a["tenant"]
    db.platform(SET, [t, "individual", False])
    db.platform(ALLOW, ["individual", 3])
    reserve(db, t, 1, "k1")
    for sql in ("update public.tenant_modality_history set reason = 'x'", "delete from public.tenant_modality_history",
                "truncate public.tenant_modality_history", "update public.usage_ledger set delta = 99",
                "delete from public.usage_ledger", "truncate public.usage_ledger",
                "delete from public.usage_reservations", "update public.usage_reservations set quantity = 9"):
        db.admin_fails("42501", sql)


# ───────────────────────── complementos ─────────────────────────

def test_module_addon_grants_and_revoke_respects_the_modality(db, a):
    t = a["tenant"]
    db.platform(SET, [t, "individual", False])
    db.admin("delete from public.tenant_entitlements where tenant_id = %s and module_key = 'scheduling'", [t])
    db.platform("select public.platform_upsert_addon('agenda_extra', 'module', 'Agenda', 'scheduling', null, null, true, 'catálogo')")
    grant = db.platform("select public.platform_grant_addon(%s, 'agenda_extra', null, 'cortesia')", [t])[0][0]
    assert effective(db, t, "scheduling")
    # trocar de modalidade não derruba o que um complemento vigente concede
    db.platform(SET, [t, "essencial", False])
    db.platform(SET, [t, "individual", False])
    assert effective(db, t, "scheduling")
    db.platform("select public.platform_revoke_addon(%s, 'fim da cortesia')", [str(grant)])
    assert not effective(db, t, "scheduling")
    db.fails("22023", PLATFORM, "select public.platform_revoke_addon(%s, 'de novo')", [str(grant)], aal="aal2")


def test_addon_definition_cannot_be_turned_into_something_else(db):
    db.platform("select public.platform_upsert_addon('pack200', 'pack', 'Pacote', null, 'ai_credit', 200, true, 'catálogo')")
    db.fails("22023", PLATFORM, "select public.platform_upsert_addon('pack200', 'pack', 'Pacote', null, 'ai_credit', 999, true, 'x motivo')", aal="aal2")
    db.platform("select public.platform_upsert_addon('pack200', 'pack', 'Pacote 200', null, 'ai_credit', 200, false, 'desativa')")
    assert db.admin("select name, active from public.addons where key = 'pack200'") == [("Pacote 200", False)]
    db.fails("22023", PLATFORM, "select public.platform_grant_addon(%s, 'pack200', null, 'inativo')",
             ["00000000-0000-0000-0000-000000000000"], aal="aal2")


def test_pack_addon_adds_credits_and_revoke_takes_only_what_is_left(db, a):
    t = a["tenant"]
    db.platform("select public.platform_upsert_addon('pack5', 'pack', 'Pacote 5', null, 'ai_credit', 5, true, 'catálogo')")
    grant = db.platform("select public.platform_grant_addon(%s, 'pack5', null, 'compra')", [t])[0][0]
    assert usage(db, t)["pack_left"] == 5
    reserve(db, t, 2, "p1")
    db.platform("select public.platform_revoke_addon(%s, 'estorno')", [str(grant)])
    report = usage(db, t)
    assert report["pack_left"] == 0 and report["used"] == 2  # o que já foi usado fica registrado


# ───────────────────────── medição ─────────────────────────

def test_without_allowance_nothing_is_consumed(db, a):
    t = a["tenant"]
    db.platform(SET, [t, "individual", False])
    db.admin_fails("53400", RESERVE, [t, 1, "k"])
    assert usage(db, t)["exhausted"] is True


def test_reserve_settle_release_and_idempotency(db, a):
    t = a["tenant"]
    db.platform(ALLOW, ["individual", 5])
    db.platform(SET, [t, "individual", False])
    first = reserve(db, t, 3, "msg-1")
    assert reserve(db, t, 3, "msg-1") == first  # mesma chave, mesma reserva, um só débito
    assert usage(db, t)["franchise_left"] == 2
    db.admin_fails("22023", RESERVE, [t, 2, "msg-1"])  # chave reaproveitada com outra quantidade
    db.admin_fails("53400", RESERVE, [t, 3, "msg-2"])  # só restam 2
    assert usage(db, t)["franchise_left"] == 2  # a recusa não deixou rastro
    db.admin(SETTLE, [first])
    db.admin(SETTLE, [first])  # liquidar de novo é inofensivo
    db.admin_fails("55000", RELEASE, [first])
    second = reserve(db, t, 2, "msg-3")
    db.admin(RELEASE, [second])  # falha técnica: devolve
    db.admin(RELEASE, [second])
    assert usage(db, t)["franchise_left"] == 2
    db.admin_fails("55000", SETTLE, [second])
    db.admin_fails("22023", RESERVE, [t, 0, "zero"])
    db.admin_fails("22023", RESERVE, [t, 1, ""])
    db.admin_fails("22023", RESERVE, ["00000000-0000-0000-0000-000000000000", 1, "k"])


def test_consumption_order_is_franchise_then_promo_then_pack(db, a):
    t = a["tenant"]
    db.platform(ALLOW, ["individual", 2])
    db.platform(SET, [t, "individual", False])
    soon, later = future(db, 5), future(db, 60)
    db.platform(GRANT, [t, "pack", 4, later, "pack-a"])
    db.platform(GRANT, [t, "promo", 3, soon, "promo-a"])
    rid = reserve(db, t, 6, "big")
    rows = db.admin("select bucket, -delta from public.usage_ledger where reservation_id = %s order by created_at, bucket", [rid])
    assert dict(rows) == {"franchise": 2, "promo": 3, "pack": 1}
    report = usage(db, t)
    assert (report["franchise_left"], report["promo_left"], report["pack_left"]) == (0, 0, 3)
    # a concessão avulsa é idempotente pela referência
    db.platform(GRANT, [t, "pack", 4, later, "pack-a"])
    assert usage(db, t)["pack_left"] == 3


def test_expired_credits_are_not_spent_and_promo_needs_expiry(db, a):
    t = a["tenant"]
    db.platform(SET, [t, "individual", False])
    db.fails("22023", PLATFORM, GRANT, [t, "promo", 3, None, "sem-validade"], aal="aal2")
    db.fails("22023", PLATFORM, GRANT, [t, "pack", 0, None, "zero"], aal="aal2")
    db.fails("22023", PLATFORM, GRANT, [t, "franchise", 3, None, "balde-errado"], aal="aal2")
    grant = db.platform(GRANT, [t, "promo", 3, future(db, 1), "vence"])[0][0]
    assert usage(db, t)["promo_left"] == 3
    db.admin("alter table public.usage_ledger disable trigger user")
    db.admin("update public.usage_ledger set expires_at = now() - interval '1 second' where id = %s", [grant])
    db.admin("alter table public.usage_ledger enable trigger user")
    assert usage(db, t)["promo_left"] == 0
    db.admin_fails("53400", RESERVE, [t, 1, "k"])


def test_overage_exists_only_when_authorized_and_is_capped(db, a):
    t = a["tenant"]
    db.platform(ALLOW, ["individual", 1])
    db.platform(SET, [t, "individual", False])
    db.admin_fails("53400", RESERVE, [t, 2, "sem-autorizacao"])
    db.platform(TERMS, [t, None, 2])
    reserve(db, t, 3, "com-teto")
    report = usage(db, t)
    assert report["overage_used"] == 2 and report["overage_cap"] == 2 and report["exhausted"]
    db.admin_fails("53400", RESERVE, [t, 1, "alem-do-teto"])


def test_contract_change_inside_the_cycle_follows_the_new_franchise_without_negative_balance(db, a):
    t = a["tenant"]
    db.platform(ALLOW, ["individual", 5])
    db.platform(SET, [t, "individual", False])
    reserve(db, t, 4, "u1")
    db.platform(ALLOW, ["individual", 8])
    assert usage(db, t)["franchise_left"] == 4 and usage(db, t)["franchise_included"] == 8
    db.platform(ALLOW, ["individual", 2])  # abaixo do que já foi usado
    report = usage(db, t)
    assert report["franchise_left"] == 0 and report["used"] == 4
    db.admin_fails("53400", RESERVE, [t, 1, "u2"])
    assert db.admin("select min(s) from (select sum(delta) s from public.usage_ledger group by grant_id) x")[0][0] >= 0
    # franquia própria da empresa vale mais que a da modalidade
    db.platform(TERMS, [t, 9, 0])
    assert usage(db, t)["franchise_included"] == 9


def test_alert_fires_at_the_threshold(db, a):
    t = a["tenant"]
    db.platform(ALLOW, ["individual", 10])
    db.platform(SET, [t, "individual", False])
    reserve(db, t, 7, "a1")
    assert usage(db, t)["alert"] is False
    reserve(db, t, 1, "a2")
    assert usage(db, t)["alert"] is True


def test_usage_is_isolated_between_companies(db, a, b):
    ta, tb = a["tenant"], b["tenant"]
    db.platform(ALLOW, ["individual", 3])
    db.platform(SET, [ta, "individual", False])
    db.platform(SET, [tb, "individual", False])
    reserve(db, ta, 3, "same-key")
    assert usage(db, ta)["franchise_left"] == 0 and usage(db, tb)["franchise_left"] == 3
    reserve(db, tb, 3, "same-key")  # a chave é por empresa
    assert usage(db, tb)["franchise_left"] == 0
    mine = as_json(db.run(a["owner"], "select public.my_usage(%s)::text", [ta])[0][0])
    assert mine["modality"] == "individual" and mine["meters"][0]["franchise_left"] == 0


def test_concurrent_reservations_never_overspend(db, a):
    t = a["tenant"]
    db.platform(ALLOW, ["individual", 5])
    db.platform(SET, [t, "individual", False])
    barrier = threading.Barrier(12)

    def work(n):
        barrier.wait(timeout=20)
        try:
            db.admin(RESERVE, [t, 1, f"c{n}"])
            return True
        except psycopg.Error as err:
            assert err.sqlstate == "53400"
            return False

    with ThreadPoolExecutor(12) as pool:
        won = sum(pool.map(work, range(12)))
    assert won == 5
    assert usage(db, t)["franchise_left"] == 0
    assert db.admin("select min(s) from (select sum(delta) s from public.usage_ledger group by grant_id) x")[0][0] >= 0


def test_concurrent_repeats_of_one_key_debit_once(db, a):
    t = a["tenant"]
    db.platform(ALLOW, ["individual", 5])
    db.platform(SET, [t, "individual", False])
    barrier = threading.Barrier(8)

    def work(_):
        barrier.wait(timeout=20)
        return str(db.admin(RESERVE, [t, 2, "mesma"])[0][0])

    with ThreadPoolExecutor(8) as pool:
        ids = set(pool.map(work, range(8)))
    assert len(ids) == 1
    assert usage(db, t)["franchise_left"] == 3
