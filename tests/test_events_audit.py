"""Entrega de eventos (falha e repetição), idempotência e auditoria."""
import json
import threading

import psycopg
import pytest
from jsonschema import Draft202012Validator, FormatChecker

from conftest import ROOT, uid

# Campos do contrato DomainEvent do Tysvora (src/core/domain/event.ts), reutilizado como especificação.
TYSVORA_FIELDS = {"eventId", "eventType", "version", "occurredAt", "tenantId", "actorId", "source",
                  "correlationId", "payload"}
SCHEMA = json.loads((ROOT / "contracts" / "event-envelope.schema.json").read_text())


def change(db, a, status="triaged"):
    db.run(a["owner"], "update public.service_requests set status = %s where id = %s", [status, a["request"]])


def events(db, where="true"):
    return db.admin(f"select id, status, attempts, aggregate_seq from public.outbox_events where {where} "
                    "order by aggregate_type, aggregate_seq")


def claim(db, limit=100, lease=30):
    return db.run(None, "select id, lease_token, aggregate_seq from public.worker_claim_events(%s, %s)",
                  [limit, lease], role="bortys_worker")


def worker(db, fn, *args):
    marks = ", ".join(["%s"] * len(args))
    return db.one(None, f"select public.worker_{fn}({marks})", list(args), role="bortys_worker")


def test_event_is_written_with_the_change_and_vanishes_with_a_rollback(db, a):
    with pytest.raises(RuntimeError):
        with db.session(a["owner"]) as conn:
            conn.execute("update public.service_requests set status = 'triaged' where id = %s", [a["request"]])
            raise RuntimeError("falha depois da escrita")
    assert events(db) == []
    change(db, a)
    assert len(events(db)) == 1


def test_envelope_follows_the_contract(db, a):
    with db.session(a["owner"]) as conn:
        conn.execute("select set_config('app.correlation_id', 'req-123', true)")
        conn.execute("update public.service_requests set status = 'triaged' where id = %s", [a["request"]])
    row = db.admin("""select jsonb_strip_nulls(jsonb_build_object('eventId', id, 'eventType', event_type,
        'version', version, 'occurredAt', occurred_at, 'tenantId', tenant_id, 'actorId', actor_id, 'source', source,
        'correlationId', correlation_id, 'aggregateType', aggregate_type, 'aggregateId', aggregate_id,
        'aggregateSeq', aggregate_seq, 'payload', payload)) from public.outbox_events""")[0][0]
    contract = Draft202012Validator(SCHEMA, format_checker=FormatChecker())
    contract.validate(row)
    # sem o pacote de validação de datas o jsonschema aceita qualquer texto; isto impede que passe calado
    assert not contract.is_valid({**row, "occurredAt": "ontem"})
    assert row["correlationId"] == "req-123" and row["actorId"] == a["owner"]
    assert TYSVORA_FIELDS <= set(SCHEMA["properties"])
    assert TYSVORA_FIELDS - {"actorId", "correlationId"} <= set(SCHEMA["required"])


def test_workers_never_share_an_event_and_order_is_kept(db, a, b):
    for company in (a, b):
        change(db, company, "triaged")
        change(db, company, "converted")
    barrier, got = threading.Barrier(6), []

    def run():
        barrier.wait()
        got.extend(claim(db))

    threads = [threading.Thread(target=run) for _ in range(6)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(got) == 2 and len({g[0] for g in got}) == 2
    assert {g[2] for g in got} == {1}
    assert claim(db) == []
    for event, lease, _ in got:
        assert worker(db, "complete_event", event, lease)
    assert {g[2] for g in claim(db)} == {2}


def test_crashed_worker_is_replaced_and_cannot_finish_late(db, a):
    change(db, a)
    [(event, old, _)] = claim(db, lease=1)
    db.admin("select pg_sleep(1.2)")
    [(again, new, _)] = claim(db)
    assert again == event and new != old
    assert worker(db, "complete_event", event, old) is False
    assert worker(db, "fail_event", event, old, "tarde") is False
    assert worker(db, "complete_event", event, new) is True
    assert worker(db, "complete_event", event, new) is False


def test_retry_backoff_dead_letter_and_audited_replay(db, a):
    change(db, a)
    change(db, a, "converted")
    for attempt in range(1, 9):
        [(event, lease, _)] = claim(db)
        assert worker(db, "fail_event", event, lease, "fornecedor fora do ar")
        assert claim(db) == [], "deve respeitar a espera"
        db.admin("update public.outbox_events set next_attempt_at = now() where id = %s", [event])
    assert events(db, "aggregate_seq = 1")[0][1:3] == ("dead", 8)
    assert claim(db) == [], "evento morto segura os seguintes do mesmo agregado"
    db.fails("22023", uid(1), "select public.platform_replay_event(%s, '')", [event], aal="aal2")
    db.platform("select public.platform_replay_event(%s, 'fornecedor voltou')", [event])
    assert claim(db)[0][0] == event
    assert db.admin("select count(*) from public.audit_events where action = 'replay'")[0][0] == 1


def test_retry_wait_has_bounded_jitter_and_never_exceeds_the_cap(db, a):
    for _ in range(12):  # 12 registros diferentes: nenhum segura o outro
        db.admin("select app.emit_event(%s, 'item.changed', 'item', gen_random_uuid(), '{}'::jsonb)", [a["tenant"]])

    def fail_all(attempts):
        db.admin("update public.outbox_events set status = 'processing', attempts = %s,"
                 " lease_token = gen_random_uuid(), locked_until = now() + interval '1 minute'", [attempts])
        for event, lease in db.admin("select id, lease_token from public.outbox_events"):
            assert worker(db, "fail_event", event, lease, "fornecedor fora do ar")
        return [w for (w,) in db.admin("select extract(epoch from next_attempt_at - clock_timestamp())::float"
                                       " from public.outbox_events")]

    first = fail_all(1)  # 2^1 s, com até 25% a mais
    assert all(1.5 <= w <= 2.6 for w in first), first
    # na mesma transação now() é um só: valores diferentes só podem vir do jitter
    db.admin("update public.outbox_events set status = 'processing', attempts = 1, lease_token = gen_random_uuid(),"
             " locked_until = now() + interval '1 minute'")
    with pytest.raises(psycopg.Error) as err:
        db.admin("""do $$ begin
          perform public.worker_fail_event(id, lease_token, 'x') from public.outbox_events;
          if (select count(distinct next_attempt_at) from public.outbox_events) < 2 then
            raise exception 'sem jitter' using errcode = 'P0001'; end if;
          raise exception 'com jitter' using errcode = 'P0002'; end $$""")
    assert err.value.sqlstate == "P0002", "12 falhas juntas não podem voltar no mesmo instante"
    capped = fail_all(7)  # 2^7 s ainda abaixo do teto
    assert all(100 <= w <= 161 for w in capped), capped
    top = fail_all(7 + 5)  # tentativas altas: o teto de 3600 s vale também com jitter
    assert all(w <= 3600.5 for w in top), top


def test_the_documented_rollback_of_the_jitter_runs_and_restores_the_exact_wait(db, a):
    sql = (ROOT / "supabase" / "rollbacks" / "20261210001226_outbox_backoff_jitter.down.sql").read_text()
    db.admin(sql)
    change(db, a)
    [(event, lease, _)] = claim(db, limit=1)
    assert worker(db, "fail_event", event, lease, "x")
    wait = db.admin("select next_attempt_at - now() from public.outbox_events where id = %s", [event])[0][0]
    assert 1.9 <= wait.total_seconds() <= 2.0, wait           # 2^1 s, sem jitter
    acl = db.admin("""select has_function_privilege('anon', p.oid, 'execute'), has_function_privilege('authenticated', p.oid, 'execute'),
                      has_function_privilege('bortys_worker', p.oid, 'execute'), p.prosecdef
                      from pg_proc p where p.proname = 'worker_fail_event'""")[0]
    assert acl == (False, False, True, True)


def test_crash_on_last_attempt_goes_to_dead_letter(db, a):
    change(db, a)
    db.admin("update public.outbox_events set attempts = 7")
    claim(db, lease=1)
    db.admin("select pg_sleep(1.2)")
    assert claim(db) == []
    assert events(db)[0][1] == "dead"


def test_consumer_processes_each_event_once(db, a):
    change(db, a)
    event = events(db)[0][0]
    results, barrier = [], threading.Barrier(10)

    def run():
        barrier.wait()
        results.append(worker(db, "consume_once", "notificacoes", event))

    threads = [threading.Thread(target=run) for _ in range(10)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert sorted(results) == [False] * 9 + [True]
    assert worker(db, "consume_once", "financeiro", event) is True


def test_consume_and_effect_roll_back_together(db, a):
    change(db, a)
    event = events(db)[0][0]
    with pytest.raises(RuntimeError):
        with db.session(None, role="bortys_worker") as conn:
            conn.execute("select public.worker_consume_once('c', %s)", [event])
            raise RuntimeError("efeito falhou")
    assert worker(db, "consume_once", "c", event) is True


def test_worker_and_client_roles_are_confined(db, a):
    db.fails("42501", None, "select * from public.outbox_events", role="bortys_worker")
    db.fails("42501", None, "select * from public.customers", role="bortys_worker")
    db.fails("42501", a["owner"], "select * from public.worker_claim_events(10, 30)")
    db.fails("42501", a["owner"], "select * from public.outbox_events")


def idem(db, user, tenant, key, request_hash, effect, barrier=None):
    """Padrão de uso: reservar a chave, executar e guardar a resposta na mesma transação."""
    with db.connect() as conn, conn.transaction():
        conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps({"sub": user})])
        if barrier:
            barrier.wait()
        state = conn.execute("select app.idem_begin(%s, 'test', %s, %s)", [tenant, key, request_hash]).fetchone()[0]
        if state["replay"]:
            return state["response"]
        response = effect(conn)
        conn.execute("select app.idem_finish(%s, 'test', %s, %s)", [tenant, key, json.dumps(response)])
        return response


def test_idempotency_under_concurrency(db, a):
    barrier, done, responses = threading.Barrier(12), [], []

    def effect(conn):
        done.append(1)
        conn.execute("select pg_sleep(0.05)")
        return {"n": len(done)}

    threads = [threading.Thread(target=lambda: responses.append(
        idem(db, a["owner"], a["tenant"], "chave-0001", "h1", effect, barrier))) for _ in range(12)]
    [t.start() for t in threads]
    [t.join() for t in threads]
    assert len(done) == 1 and responses == [{"n": 1}] * 12


def test_idempotency_failure_frees_the_key_and_other_payload_is_refused(db, a, b):
    def boom(conn):
        raise RuntimeError("falhou")

    with pytest.raises(RuntimeError):
        idem(db, a["owner"], a["tenant"], "chave-0002", "h1", boom)
    assert idem(db, a["owner"], a["tenant"], "chave-0002", "h1", lambda c: {"ok": 1}) == {"ok": 1}
    with pytest.raises(psycopg.errors.InvalidParameterValue):
        idem(db, a["owner"], a["tenant"], "chave-0002", "h2", lambda c: {})
    with pytest.raises(psycopg.errors.InsufficientPrivilege):
        idem(db, b["owner"], a["tenant"], "chave-0002", "h1", lambda c: {})


def test_audit_is_append_only_even_for_the_database_owner(db):
    for sql in ["update public.audit_events set action = 'x'", "delete from public.audit_events",
                "truncate public.audit_events"]:
        db.admin_fails("42501", sql)


def test_audit_records_who_and_what_without_personal_values(db, a):
    db.run(a["owner"], "update public.customers set phone = '11 98888-7777' where id = %s", [a["customer"]])
    rows = db.admin("""select actor_user_id::text, action, before, after from public.audit_events
        where entity_type = 'customers' and entity_id = %s order by id desc limit 1""", [a["customer"]])
    assert rows == [(a["owner"], "update", None, {"changed": ["phone"]})]
    dump = db.admin("select coalesce(string_agg(a::text, ' '), '') from public.audit_events a")[0][0]
    dump += db.admin("select coalesce(string_agg(o::text, ' '), '') from public.outbox_events o")[0][0]
    for secret in ["Cliente secreto", "90000-0000", "98888-7777", "Rex", "olá"]:
        assert secret not in dump, secret


def test_audit_is_visible_only_with_permission_and_only_own_company(db, a, b):
    seen = db.run(a["owner"], "select distinct tenant_id::text from public.audit_events")
    assert seen == [(a["tenant"],)]
    reader, _, _ = db.member(a["tenant"], a["owner"], 180, ["customers.read"])
    assert db.one(reader, "select count(*) from public.audit_events") == 0
