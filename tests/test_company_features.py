"""Trilha de direitos por empresa: recurso avulso checado no banco; retirar só impede registro novo."""
import psycopg
import pytest

from conftest import PLATFORM, uid
from test_attachments import explicit_revoke_holds
from test_booking_reminders import book, prepare, queue, rows
from test_channel_sentinel import answer, checkin, old_customer, pending
from test_channel_thread import started
from test_customer_channel import case  # noqa: F401
from test_data_requests import age, open_request, priv  # noqa: F401
from test_email_queue import queue_alerts

SET = "select public.platform_set_tenant_feature(%s, %s, %s, %s, 'motivo de teste')"
DEFAULT = "select public.platform_set_feature_default(%s, %s, 'motivo de teste')"
FEATURES = ["channel.checkin", "channel.sentinel", "scheduling.reminders"]


def revoke(db, tenant, features=FEATURES):
    for feature in features:
        db.platform(SET, [tenant, feature, False, None])


def status(db, c, who="boss"):
    return {r[0]: r for r in db.run(c[who], "select * from public.tenant_features_status(%s)", [c["tenant"]])}


def test_every_feature_is_on_by_default_so_nothing_changes_until_the_platform_decides(db, case):
    c = case
    assert {k: v[4] for k, v in status(db, c).items()} == {"channel.checkin": True, "channel.sentinel": True, "scheduling.reminders": False,
                                                                              "crm.attachments": True, "scheduling.field_visits": False, "crm.public_profile": False, "crm.public_contact": False,
                                                                              "scheduling.public_booking": False, "sales.acceptance_link": True,
                                                                              "finance.charge_link": False, "service.order_tracking": False,
                                                                              "service.order_channel": False, "service.booking_link": False, "service.customer_messages": False}
    # os lembretes dependem do módulo de agenda, que esta empresa não ligou: a origem diz isso
    assert status(db, c)["scheduling.reminders"][5] == "module"
    assert status(db, c)["channel.checkin"][5] == "default"


def test_withdrawing_the_right_blocks_a_new_checkin_but_keeps_and_answers_the_old_one(db, case):
    c = case
    lid = started(db, c)
    old = checkin(db, c, lid)
    revoke(db, c["tenant"], ["channel.checkin"])
    with pytest.raises(psycopg.Error) as err:
        checkin(db, c, lid)
    assert err.value.sqlstate == "0A000"
    # o que já foi registrado continua: a pessoa responde e a empresa consulta
    assert len(pending(db, c, lid)) == 1
    answer(db, c, lid, old, "ok")
    assert db.run(c["boss"], "select count(*) from public.channel_checkins(%s, %s)", [c["tenant"], c["customer"]])[0][0] == 1
    assert db.admin("select count(*) from public.channel_checkins where tenant_id = %s", [c["tenant"]])[0][0] == 1


def test_withdrawing_the_sentinel_right_blocks_new_decisions_only(db, case):
    c = case
    started(db, c)
    old_customer(db, c)
    revoke(db, c["tenant"], ["channel.sentinel"])
    assert db.run(c["boss"], "select count(*) from public.channel_sentinel(%s)", [c["tenant"]])[0][0] == 1  # o sinal continua visível
    with pytest.raises(psycopg.Error) as err:
        db.run(c["boss"], "select public.resolve_sentinel(%s, %s, 'no_return', 'not_needed')", [c["tenant"], c["customer"]])
    assert err.value.sqlstate == "0A000"
    db.platform(SET, [c["tenant"], "channel.sentinel", None, None])  # volta ao padrão
    db.run(c["boss"], "select public.resolve_sentinel(%s, %s, 'no_return', 'not_needed')", [c["tenant"], c["customer"]])


def test_the_worker_batch_never_fails_and_simply_skips_a_company_without_the_right(db, priv):
    c = priv
    book_id = prepare(db, c)
    revoke(db, c["tenant"], ["scheduling.reminders"])
    assert queue(db) == 0 and rows(db, c) == []
    db.platform(SET, [c["tenant"], "scheduling.reminders", True, None])
    assert queue(db) == 1 and len(rows(db, c)) == 1
    assert book_id


def test_the_patient_rights_the_urgent_notice_and_the_queue_deadline_never_sit_behind_a_step(db, priv):
    c = priv
    revoke(db, c["tenant"])
    lid = started(db, c)
    # direito do titular: pedir e ser atendido continua valendo com todos os direitos retirados
    request = open_request(db, c, lid, "access", "Quero uma cópia")
    assert request
    # prazo básico da fila: o aviso de prazo da solicitação continua indo para a fila de e-mail
    age(db, request, 13)
    assert queue_alerts(db) == 1
    assert db.admin("select count(*) from public.email_queue where tenant_id = %s and kind = 'privacy_due'", [c["tenant"]])[0][0] == 1
    # nenhum gatilho de bloqueio existe fora das três tabelas de registro novo
    gated = {r[0] for r in db.admin("select tgrelid::regclass::text from pg_trigger where tgname = 'a_feature_gate'")}
    assert gated == {"channel_checkins", "sentinel_decisions", "email_queue", "attachments", "field_visits", "public_profiles", "public_contact_requests"}


def test_the_exception_has_validity_and_falls_back_to_the_default_when_it_ends(db, case):
    c = case
    db.platform(DEFAULT, ["channel.checkin", False])
    assert status(db, c)["channel.checkin"][4] is False
    db.platform(SET, [c["tenant"], "channel.checkin", True, "2027-12-01"])
    assert status(db, c)["channel.checkin"][4] is True and status(db, c)["channel.checkin"][5] == "company"
    db.admin("update public.tenant_features set valid_until = now() - interval '1 minute' where tenant_id = %s", [c["tenant"]])
    assert status(db, c)["channel.checkin"][4] is False  # venceu: volta ao padrão
    assert status(db, c)["channel.checkin"][5] == "default" and status(db, c)["channel.checkin"][6] is None
    db.platform(DEFAULT, ["channel.checkin", True])
    assert status(db, c)["channel.checkin"][4] is True


def test_a_feature_needs_its_module_to_be_effective(db, case):
    c = case
    db.run(c["owner"], "select public.set_tenant_module(%s, 'channel', false)", [c["tenant"]])
    assert status(db, c)["channel.checkin"][4] is False and status(db, c)["channel.checkin"][5] == "module"


def test_only_the_platform_decides_and_with_reason_second_factor_and_valid_input(db, case):
    c = case
    for who in (c["boss"], c["owner"]):
        db.fails("42501", who, SET, [c["tenant"], "channel.checkin", False, None])
        db.fails("42501", who, DEFAULT, ["channel.checkin", False])
    db.fails("42501", uid(900001), SET, [c["tenant"], "channel.checkin", False, None], aal="aal2")
    for args, state in (([c["tenant"], "nao.existe", False, None], "22023"),
                        ([uid(900009), "channel.checkin", False, None], "22023"),
                        ([c["tenant"], "channel.checkin", False, "2000-01-01"], "22023"),
                        ([c["tenant"], "channel.checkin", False, "2099-12-01"], "22023"),
                        ([c["tenant"], "channel.checkin", None, "2030-01-01"], "22023")):
        db.fails(state, PLATFORM, SET, args, aal="aal2")
    db.fails("22023", PLATFORM, "select public.platform_set_tenant_feature(%s, %s, false, null, 'x')",
             [c["tenant"], "channel.checkin"], aal="aal2")  # motivo curto
    db.fails("22023", PLATFORM, DEFAULT, ["channel.checkin", None], aal="aal2")
    db.fails("22023", PLATFORM, DEFAULT, ["nao.existe", True], aal="aal2")
    # a operadora e o suporte não mudam o padrão; o suporte também não muda a exceção; motivo é obrigatório
    operator, support = uid(900021), uid(900022)
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'operator')", [operator])
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'support')", [support])
    db.fails("42501", operator, DEFAULT, ["channel.checkin", False], aal="aal2")
    db.fails("42501", support, DEFAULT, ["channel.checkin", False], aal="aal2")
    db.fails("42501", support, SET, [c["tenant"], "channel.checkin", False, None], aal="aal2")
    db.run(operator, SET, [c["tenant"], "channel.checkin", False, None], aal="aal2")
    for reason in ("", "oi"):
        db.fails("22023", PLATFORM, "select public.platform_set_feature_default('channel.checkin', true, %s)",
                 [reason], aal="aal2")
        db.fails("22023", PLATFORM, "select public.platform_set_tenant_feature(%s, 'channel.checkin', false, null, %s)",
                 [c["tenant"], reason], aal="aal2")
    # sem segundo fator a equipe também não age
    db.fails("42501", PLATFORM, SET, [c["tenant"], "channel.checkin", False, None], aal="aal1")


def test_a_company_cannot_read_or_write_the_tables_and_each_change_is_audited(db, case):
    c = case
    for table in ("features", "tenant_features"):
        db.fails("42501", c["owner"], f"select count(*) from public.{table}")
        for role in ("anon", "authenticated", "service_role"):
            for right in ("select", "insert", "update", "delete"):
                assert db.admin("select has_table_privilege(%s, %s, %s)", [role, f"public.{table}", right])[0][0] is False
    db.platform(SET, [c["tenant"], "channel.checkin", False, None])
    assert db.admin("select count(*) from public.audit_events where action = 'platform_feature' and tenant_id = %s and reason = 'motivo de teste'",
                    [c["tenant"]])[0][0] == 1
    # outra empresa não vê a exceção desta
    other = case  # mesma fixture: a leitura é só do próprio tenant
    assert status(db, other)["channel.checkin"][5] == "company"
    db.fails("42501", uid(900002), "select * from public.tenant_features_status(%s)", [c["tenant"]])
    rows_ = db.run(PLATFORM, "select * from public.platform_tenant_features(%s)", [c["tenant"]], aal="aal2")
    assert {r[0]: r[5] for r in rows_}["channel.checkin"] is False


def test_the_company_copy_carries_the_exceptions(db, case):
    c = case
    db.platform(SET, [c["tenant"], "channel.checkin", False, None])
    assert db.admin("select count(*) from app.export_sections() where section = 'tenant_features'")[0][0] == 1


def test_an_exception_belongs_to_one_company_only(db, case):
    c = case
    other_owner = uid(900031)
    other = str(db.platform("select public.platform_provision_tenant('Outra', 'outra900031', %s, 2, 2)", [other_owner])[0][0])
    for module in ("crm", "channel"):
        db.platform("select public.platform_set_entitlement(%s, %s, null, 'teste')", [other, module])
        db.run(other_owner, "select public.set_tenant_module(%s, %s, true)", [other, module])
    check = "select app.feature_effective(%s, 'channel.checkin')"
    assert db.admin(check, [other])[0][0] is True
    db.platform(SET, [c["tenant"], "channel.checkin", False, None])
    assert db.admin(check, [c["tenant"]])[0][0] is False
    assert db.admin(check, [other])[0][0] is True, "a exceção de uma empresa não vale para outra"
    assert db.admin("select count(*) from public.tenant_features where tenant_id = %s", [other])[0][0] == 0


def test_changing_the_default_is_audited_without_a_company(db, case):
    before = db.admin("select count(*) from public.audit_events where action = 'platform_feature_default'")[0][0]
    db.platform(DEFAULT, ["channel.sentinel", False])
    db.platform(DEFAULT, ["channel.sentinel", True])
    rows = db.admin("select tenant_id, entity_id, reason from public.audit_events "
                    "where action = 'platform_feature_default' order by id desc limit 2")
    assert db.admin("select count(*) from public.audit_events where action = 'platform_feature_default'")[0][0] == before + 2
    assert all(r[0] is None and r[1] == "channel.sentinel" and r[2] == "motivo de teste" for r in rows)


def test_no_feature_function_is_open_to_the_anonymous_or_the_public(db):
    for fn in ("tenant_features_status(uuid)", "platform_tenant_features(uuid)", "platform_features()",
               "platform_set_tenant_feature(uuid, text, boolean, timestamptz, text)",
               "platform_set_feature_default(text, boolean, text)"):
        for role in ("anon", "service_role"):
            assert db.admin("select has_function_privilege(%s, %s, 'execute')", [role, f"public.{fn}"])[0][0] is False, (role, fn)
        assert db.admin("select has_function_privilege('authenticated', %s, 'execute')", [f"public.{fn}"])[0][0] is True


def test_the_explicit_revoke_closes_the_feature_tables_on_its_own(db):
    for table in ("public.features", "public.tenant_features"):
        explicit_revoke_holds(db, "20261206170000_company_features.sql", table, ("anon", "authenticated", "bortys_worker", "service_role"))
