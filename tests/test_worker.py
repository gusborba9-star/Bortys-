"""Worker da outbox no banco (falha, repetição, ordem, concorrência), saúde da fila e correlação."""
import json
import threading
import time
import uuid

import psycopg
import pytest

from conftest import SUPPORT, uid

OPERATOR = uid(3)
EVENT = "tests.happened"

HARNESS = """
create table app.t_effects (n bigint generated always as identity, consumer text, event_id uuid, aggregate uuid,
                            seq bigint, correlation text);
create table app.t_rules (consumer text, aggregate uuid, action text);
create function app.t_effect(p_consumer text, e public.outbox_events) returns void language plpgsql as $f$
declare v_action text;
begin
  insert into app.t_effects (consumer, event_id, aggregate, seq, correlation)
  values (p_consumer, e.id, e.aggregate_id, e.aggregate_seq, app.correlation_id());
  select r.action into v_action from app.t_rules r
  where r.consumer = p_consumer and (r.aggregate is null or r.aggregate = e.aggregate_id) limit 1;
  if v_action = 'raise' then
    raise exception 'falhou para maria@exemplo.invalid' using errcode = 'P0001';
  elsif v_action = 'constraint' then
    raise exception 'x' using errcode = '23505', constraint = 'regra_violada';
  elsif v_action = 'assert' then
    assert false, 'maria@exemplo.invalid';
  elsif v_action = 'sleep' then
    perform pg_sleep(2);
  elsif v_action = 'nap' then
    perform pg_sleep(0.6);
  elsif v_action = 'lock' then
    perform 1 from app.t_lock for update;
  elsif v_action = 'deferred' then
    insert into app.t_child (parent) values (999);
  elsif v_action = 'die' then
    perform pg_terminate_backend(pg_backend_pid());
  end if;
end $f$;
create function app.t_first(e public.outbox_events) returns void language sql as $f$ select app.t_effect('t.first', e) $f$;
create function app.t_second(e public.outbox_events) returns void language sql as $f$ select app.t_effect('t.second', e) $f$;
create table app.t_lock (x int);
insert into app.t_lock values (1);
create table app.t_parent (id int primary key);
create table app.t_child (parent int references app.t_parent deferrable initially deferred);
"""


@pytest.fixture
def queue(db, a):
    """Empresa semeada, fila limpa e um consumidor de teste registrado como o dono o registraria."""
    with db.owner() as conn:
        conn.execute(HARNESS)
        conn.execute("insert into app.event_handlers values (%s, 't.first', 't_first')", [EVENT])
    # os eventos que a própria semeadura gerou saem da frente
    run(db, 500)
    db.admin("delete from app.t_effects")
    return Queue(db, a)


def run(db, limit=None, seconds=None, settings=()):
    """Uma rodada, como o agendador a faz: pelo dono do banco, sem identidade de pessoa."""
    with db.owner() as conn:
        for setting in settings:
            conn.execute(setting)
        return conn.execute("select app.run_outbox(%s, %s)", [limit, seconds]).fetchone()[0]


class Queue:
    def __init__(self, db, a):
        self.db, self.a = db, a

    def emit(self, aggregate=None, count=1, event=EVENT, correlation=None):
        aggregate = aggregate or str(uuid.uuid4())
        with self.db.connect() as conn, conn.transaction():
            if correlation:
                conn.execute("select set_config('app.correlation_id', %s, true)", [correlation])
            for _ in range(count):
                conn.execute("select app.emit_event(%s, %s, 'tests', %s, '{\"segredo\": \"conteudo\"}')",
                             [self.a["tenant"], event, aggregate])
        return aggregate

    def rule(self, action, consumer="t.first", aggregate=None):
        self.db.admin("insert into app.t_rules values (%s, %s, %s)", [consumer, aggregate, action])

    def heal(self):
        self.db.admin("delete from app.t_rules")
        self.db.admin("update public.outbox_events set next_attempt_at = now() where status = 'pending'")

    def rows(self, aggregate):
        return self.db.admin("""select status, attempts, last_error from public.outbox_events
            where aggregate_id = %s order by aggregate_seq""", [aggregate])

    def effects(self, aggregate=None):
        return self.db.admin("""select consumer, seq from app.t_effects
            where %s::uuid is null or aggregate = %s order by n""", [aggregate, aggregate])

    def inbox(self, aggregate):
        return self.db.admin("""select i.consumer, o.aggregate_seq from public.inbox_events i
            join public.outbox_events o on o.id = i.event_id where o.aggregate_id = %s order by 2, 1""",
                             [aggregate])


def test_each_event_is_delivered_once_in_order_and_the_run_is_recorded(queue):
    one, two = queue.emit(count=3), queue.emit(count=1)
    assert run(queue.db) == {"done": 4, "failed": 0, "stopped": False}
    assert queue.effects(one) == [("t.first", 1), ("t.first", 2), ("t.first", 3)]
    assert queue.effects(two) == [("t.first", 1)]
    assert queue.rows(one) == [("done", 1, None)] * 3
    assert run(queue.db) == {"done": 0, "failed": 0, "stopped": False}
    assert len(queue.effects()) == 4
    last, done, total = queue.db.admin(
        "select last_run_at > now() - interval '1 minute', last_done, total_done from app.worker_heartbeat")[0]
    assert (last, done) == (True, 0) and total >= 4


def test_event_without_a_consumer_is_concluded_and_kept(queue):
    aggregate = queue.emit(event="tests.ignored")
    assert run(queue.db)["done"] == 1
    assert queue.rows(aggregate) == [("done", 1, None)]
    assert queue.effects(aggregate) == [] and queue.inbox(aggregate) == []


@pytest.mark.parametrize("action,error", [("raise", "P0001 t.first"), ("constraint", "23505 t.first regra_violada"),
                                          ("assert", "P0004 t.first")])
def test_failure_undoes_the_effect_and_keeps_no_message(queue, action, error):
    queue.rule(action)
    aggregate = queue.emit()
    assert run(queue.db) == {"done": 0, "failed": 1, "stopped": False}
    assert queue.rows(aggregate) == [("pending", 1, error)]
    assert queue.effects(aggregate) == [] and queue.inbox(aggregate) == []
    # a nova tentativa espera: a rodada seguinte não a pega
    assert run(queue.db) == {"done": 0, "failed": 0, "stopped": False}
    queue.heal()
    assert run(queue.db)["done"] == 1
    assert queue.effects(aggregate) == [("t.first", 1)]


def test_failure_of_one_consumer_undoes_the_others_and_all_apply_once(queue):
    queue.db.admin("insert into app.event_handlers values (%s, 't.second', 't_second')", [EVENT])
    queue.rule("raise", consumer="t.second")
    aggregate = queue.emit()
    run(queue.db)
    assert queue.rows(aggregate) == [("pending", 1, "P0001 t.second")]
    assert queue.effects(aggregate) == [] and queue.inbox(aggregate) == []
    queue.heal()
    run(queue.db)
    assert sorted(queue.effects(aggregate)) == [("t.first", 1), ("t.second", 1)]
    assert queue.inbox(aggregate) == [("t.first", 1), ("t.second", 1)]


def test_consumer_already_served_is_not_called_again(queue):
    queue.db.admin("insert into app.event_handlers values (%s, 't.second', 't_second')", [EVENT])
    aggregate = queue.emit()
    queue.db.admin("""insert into public.inbox_events (consumer, event_id)
        select 't.first', id from public.outbox_events where aggregate_id = %s""", [aggregate])
    run(queue.db)
    assert queue.effects(aggregate) == [("t.second", 1)]


def test_eighth_failure_kills_the_event_holds_the_followers_and_replay_frees_them(queue):
    broken = str(uuid.uuid4())
    queue.rule("raise", aggregate=broken)
    queue.emit(broken, count=3)
    healthy = queue.emit(count=2)
    for attempt in range(1, 9):
        run(queue.db)
        assert queue.rows(broken)[0][:2] == ("dead" if attempt == 8 else "pending", attempt)
        queue.db.admin("update public.outbox_events set next_attempt_at = now() where status = 'pending'")
    run(queue.db)
    assert [r[:2] for r in queue.rows(broken)] == [("dead", 8), ("pending", 0), ("pending", 0)]
    assert queue.effects(healthy) == [("t.first", 1), ("t.first", 2)]
    dead = queue.db.admin("select id from public.outbox_events where status = 'dead'")[0][0]
    queue.db.fails("42501", SUPPORT, "select public.platform_replay_event(%s, 'x')", [dead], aal="aal2")
    queue.heal()
    queue.db.platform("select public.platform_replay_event(%s, 'causa corrigida')", [dead])
    assert run(queue.db)["done"] == 3
    assert queue.effects(broken) == [("t.first", 1), ("t.first", 2), ("t.first", 3)]


def test_missing_handler_function_is_a_failure_and_not_a_silent_delivery(queue):
    queue.db.admin("update app.event_handlers set handler = 't_nao_existe'")
    aggregate = queue.emit()
    assert run(queue.db)["failed"] == 1
    assert queue.rows(aggregate) == [("pending", 1, "42883 t.first")]
    assert queue.inbox(aggregate) == []


def test_run_out_of_time_is_recorded_and_ends_the_run(queue):
    slow = str(uuid.uuid4())
    queue.rule("sleep", aggregate=slow)
    queue.emit(slow)
    after = queue.emit()
    assert run(queue.db, settings=["set statement_timeout = '700ms'"]) == {"done": 0, "failed": 1, "stopped": True}
    assert queue.rows(slow) == [("pending", 1, "57014 t.first")]
    assert queue.rows(after) == [("pending", 0, None)]
    assert queue.db.admin("select last_failed from app.worker_heartbeat")[0][0] == 1
    assert run(queue.db)["done"] == 1


def test_locked_row_does_not_hang_the_queue(queue):
    stuck = str(uuid.uuid4())
    queue.rule("lock", aggregate=stuck)
    queue.emit(stuck)
    after = queue.emit()
    with queue.db.connect(autocommit=False) as holder:
        holder.execute("select * from app.t_lock for update")
        started = time.monotonic()
        assert run(queue.db, settings=["set statement_timeout = '30s'"]) == {"done": 1, "failed": 1, "stopped": False}
        assert time.monotonic() - started < 15
        holder.rollback()
    assert queue.rows(stuck) == [("pending", 1, "55P03 t.first")]
    assert queue.rows(after) == [("done", 1, None)]


def test_rule_checked_at_commit_fails_only_its_event(queue):
    late = str(uuid.uuid4())
    queue.rule("deferred", aggregate=late)
    queue.emit(late)
    after = queue.emit()
    assert run(queue.db) == {"done": 1, "failed": 1, "stopped": False}
    assert queue.rows(late)[0][:2] == ("pending", 1) and queue.rows(late)[0][2].startswith("23503 t.first")
    assert queue.rows(after) == [("done", 1, None)]


def test_connection_lost_in_the_middle_leaves_nothing_half_done(queue):
    first = queue.emit()
    fatal = str(uuid.uuid4())
    queue.rule("die", aggregate=fatal)
    queue.emit(fatal)
    with queue.db.owner() as conn, pytest.raises(psycopg.OperationalError):
        conn.execute("select app.run_outbox()")
    assert queue.rows(first) == [("pending", 0, None)] and queue.rows(fatal) == [("pending", 0, None)]
    assert queue.effects() == []
    queue.heal()
    assert run(queue.db)["done"] == 2
    assert len(queue.effects()) == 2


@pytest.mark.parametrize("limit,done", [(1, 1), (0, 0), (-5, 0), (None, 3)])
def test_run_limit(queue, limit, done):
    queue.emit(count=3)
    assert run(queue.db, limit)["done"] == done


def test_run_stops_when_its_time_budget_ends(queue):
    queue.rule("nap")
    queue.emit(count=4)
    result = run(queue.db, seconds=1)
    assert result["done"] == 2 and not result["stopped"]
    assert [r[0] for r in queue.db.admin(
        "select status from public.outbox_events where aggregate_type = 'tests' order by aggregate_seq")] == [
            "done", "done", "pending", "pending"]


def test_two_runners_never_repeat_and_never_pass_the_order(queue):
    aggregates = [queue.emit(count=6) for _ in range(15)]
    results, errors = [], []

    def work():
        try:
            for _ in range(200):
                result = run(queue.db, 7)
                results.append(result)
                if not queue.db.admin("select 1 from public.outbox_events where status <> 'done' limit 1"):
                    return
        except Exception as error:  # noqa: BLE001 - o teste mostra qualquer falha da linha paralela
            errors.append(error)

    threads = [threading.Thread(target=work) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=120)
    assert errors == []
    assert sum(r["done"] for r in results) == 90 and sum(r["failed"] for r in results) == 0
    for aggregate in aggregates:
        assert queue.effects(aggregate) == [("t.first", n) for n in range(1, 7)]


@pytest.mark.parametrize("role", ["anon", "authenticated", "service_role", "bortys_worker"])
@pytest.mark.parametrize("sql", [
    "select app.run_outbox()",
    "select app.correlation_id()",
    "select * from app.event_handlers",
    "insert into app.event_handlers values ('a.b', 'x', 'y')",
    "select * from app.worker_heartbeat",
    "update app.worker_heartbeat set last_run_at = now()",
])
def test_worker_internals_are_closed_to_every_api_role(queue, role, sql):
    queue.db.fails("42501", queue.a["owner"], sql, role=role)


@pytest.mark.parametrize("values", [
    ("a.b", "x", "t_first(null); drop table app.t_effects; --"),
    ("a.b", "x", "public.platform_replay_event"),
    ("a.b", "x y", "t_first"),
    ("a.b", "x", ""),
    ("SemPonto", "x", "t_first"),
])
def test_handler_registry_refuses_anything_that_is_not_a_plain_name(queue, values):
    queue.db.admin_fails("23514", "insert into app.event_handlers values (%s, %s, %s)", list(values))


def test_what_the_consumer_writes_is_tied_to_the_original_request(queue):
    tied = queue.emit(correlation="pedido-original-1")
    loose = queue.emit()
    run(queue.db)
    got = dict(queue.db.admin("select aggregate::text, correlation from app.t_effects"))
    assert got == {tied: "pedido-original-1", loose: None}


# ───────────────────────── correlação ─────────────────────────


def correlated(db, a, headers=None, inside=None):
    """Muda um chamado como a API o faria e devolve a correlação gravada no evento e na auditoria."""
    with db.session(a["owner"]) as conn:
        if headers is not None:
            conn.execute("select set_config('request.headers', %s, true)", [json.dumps(headers)])
        if inside:
            conn.execute("select set_config('app.correlation_id', %s, true)", [inside])
        conn.execute("update public.service_requests set status = 'triaged' where id = %s", [a["request"]])
    event = db.admin("select correlation_id from public.outbox_events where aggregate_id = %s", [a["request"]])
    audit = db.admin("""select correlation_id from public.audit_events where entity_id = %s
        order by id desc limit 1""", [a["request"]])
    return event[-1][0], audit[0][0]


def test_request_header_ties_event_and_audit(db, a):
    request = "6f1c2d9e-0000-4000-8000-00000000abcd"
    assert correlated(db, a, {"x-correlation-id": request}) == (request, request)


@pytest.mark.parametrize("value", ["curto", "x" * 65, "com espaco aqui", "linha\nnova-aqui", "<script>alert1</script>",
                                   "maria@exemplo.invalid", ""])
def test_odd_request_header_is_ignored(db, a, value):
    assert correlated(db, a, {"x-correlation-id": value}) == (None, None)


def test_value_set_inside_the_database_beats_the_header(db, a):
    assert correlated(db, a, {"x-correlation-id": "cabecalho-do-cliente"}, "valor-do-banco") == (
        "valor-do-banco", "valor-do-banco")


# ───────────────────────── saúde da fila ─────────────────────────

QUEUE = "select health, waiting, retrying, held, dead, oldest_wait_seconds, scheduled from public.platform_queue()"
EVENTS = "select * from public.platform_queue_events(%s, %s, %s, %s)"


def staff(db, user, sql, params=None):
    return db.run(user, sql, params, aal="aal2")


def health(db):
    return staff(db, SUPPORT, QUEUE)[0]


@pytest.fixture
def operator(db):
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'operator')", [OPERATOR])
    return OPERATOR


def test_queue_health_follows_the_worker(queue, operator):
    db = queue.db
    db.admin("delete from app.worker_heartbeat")
    assert health(db) == ("stopped", 0, 0, 0, 0, 0, False)
    run(db)
    assert health(db) == ("ok", 0, 0, 0, 0, 0, False)
    queue.emit(count=2)
    db.admin("""update public.outbox_events set next_attempt_at = now() - interval '10 minutes'
        where aggregate_type = 'tests'""")
    state = health(db)
    assert state[:5] == ("late", 2, 0, 0, 0) and 590 <= state[5] <= 700
    db.admin("update app.worker_heartbeat set last_run_at = now() - interval '6 minutes'")
    assert health(db)[0] == "stopped"
    assert staff(db, operator, "select last_run_age_seconds from public.platform_queue()")[0][0] >= 360


def test_queue_health_counts_the_dead_and_what_waits_behind_them(queue):
    db = queue.db
    broken = str(uuid.uuid4())
    queue.rule("raise", aggregate=broken)
    queue.emit(broken, count=3)
    queue.emit()
    run(db)
    assert health(db)[:5] == ("ok", 3, 1, 0, 0)
    db.admin("update public.outbox_events set status = 'dead', attempts = 8 where aggregate_id = %s "
             "and aggregate_seq = 1", [broken])
    # o retido não envelhece a fila: quem pede atenção é o morto
    db.admin("update public.outbox_events set next_attempt_at = now() - interval '1 hour' where status = 'pending'")
    assert health(db) == ("dead", 2, 0, 2, 1, 0, False)


def test_queue_lists_dead_and_retrying_without_the_content(queue):
    db = queue.db
    dead, retrying = str(uuid.uuid4()), str(uuid.uuid4())
    queue.rule("raise")
    queue.emit(dead, count=2)
    queue.emit(retrying)
    run(db)
    db.admin("update public.outbox_events set status = 'dead', attempts = 8 where aggregate_id = %s "
             "and aggregate_seq = 1", [dead])
    cursor = None
    with db.session(SUPPORT, aal="aal2") as conn:
        cursor = conn.execute(EVENTS, ["dead", None, None, 50])
        columns = [c.name for c in cursor.description]
        rows = [dict(zip(columns, r)) for r in cursor.fetchall()]
    assert columns == ["id", "tenant_id", "tenant_name", "event_type", "aggregate_id", "attempts", "occurred_at",
                       "next_attempt_at", "error", "held"]
    assert [(str(r["aggregate_id"]), r["error"], r["held"], r["tenant_name"]) for r in rows] == [
        (dead, "P0001 t.first", 1, "Empresa a")]
    assert [str(r[4]) for r in staff(db, SUPPORT, EVENTS, ["retrying", None, None, 50])] == [retrying]
    assert "conteudo" not in str(rows) and "maria@" not in str(rows)


@pytest.mark.parametrize("written", [
    "falha ao avisar maria@exemplo.invalid", "P0001 maria@exemplo.invalid", "23505 Key (cpf)=(12345678901)",
    "P0001\nmaria", "P0001 um dois tres",
])
def test_error_text_from_an_outside_worker_is_hidden(queue, written):
    db = queue.db
    queue.emit()
    event, lease = db.run(None, "select id, lease_token from public.worker_claim_events(1, 30)",
                          role="bortys_worker")[0]
    db.run(None, "select public.worker_fail_event(%s, %s, %s)", [event, lease, written], role="bortys_worker")
    assert [r[8] for r in staff(db, SUPPORT, EVENTS, ["retrying", None, None, 50])] == ["hidden"]


def test_expired_lease_is_shown_as_such(queue):
    db = queue.db
    queue.emit()
    db.admin("""update public.outbox_events set status = 'dead', attempts = 8, last_error = 'lease expired'
        where aggregate_type = 'tests'""")
    assert [r[8] for r in staff(db, SUPPORT, EVENTS, ["dead", None, None, 50])] == ["lease expired"]


def test_queue_pages_without_skipping_and_bounds_the_size(queue):
    db = queue.db
    for _ in range(105):
        queue.emit()
    db.admin("update public.outbox_events set status = 'dead', attempts = 8 where aggregate_type = 'tests'")
    assert len(staff(db, SUPPORT, EVENTS, ["dead", None, None, 1000])) == 100
    assert len(staff(db, SUPPORT, EVENTS, ["dead", None, None, 0])) == 1
    assert len(staff(db, SUPPORT, EVENTS, ["dead", None, None, None])) == 50
    seen, after = [], (None, None)
    while len(seen) <= 105:
        page = staff(db, SUPPORT, EVENTS, ["dead", *after, 40])
        if not page:
            break
        seen += [r[0] for r in page]
        after = (page[-1][6], page[-1][0])
    assert len(seen) == len(set(seen)) == 105


@pytest.mark.parametrize("state", ["done", "all", "", None, "dead' or '1'='1"])
def test_unknown_queue_state_is_refused(queue, state):
    queue.db.fails("22023", SUPPORT, EVENTS, [state, None, None, 50], aal="aal2")


@pytest.mark.parametrize("sql", [QUEUE, "select * from public.platform_queue_events()"])
def test_only_the_platform_team_with_second_factor_sees_the_queue(queue, operator, sql):
    db = queue.db
    for user in (SUPPORT, operator):
        staff(db, user, sql)
    db.platform(sql)
    db.fails("42501", SUPPORT, sql)
    db.fails("42501", queue.a["owner"], sql, aal="aal2")
    db.fails("42501", uid(999), sql, aal="aal2")
    db.fails("42501", None, sql, aal="aal2")
    db.fails("42501", None, sql, role="anon")
    db.fails("42501", None, sql, role="bortys_worker")
    db.admin("update public.platform_staff set active = false where user_id = %s", [SUPPORT])
    db.fails("42501", SUPPORT, sql, aal="aal2")


# ───────────────────────── volume ─────────────────────────


def test_large_backlog_is_read_and_drained_in_reasonable_time(queue):
    db = queue.db
    db.admin("""insert into public.outbox_events (tenant_id, event_type, version, source, aggregate_type,
            aggregate_id, aggregate_seq, payload)
        select %s, 'tests.ignored', 1, 'tests', 'bulk', md5((n / 5)::text)::uuid, n %% 5 + 1, '{}'
        from generate_series(0, 19999) n""", [queue.a["tenant"]])
    db.admin("analyze public.outbox_events")
    started = time.monotonic()
    assert health(db)[1] == 20000
    assert time.monotonic() - started < 3
    started = time.monotonic()
    result = run(db, 500)
    assert result["done"] == 500 and time.monotonic() - started < 15
