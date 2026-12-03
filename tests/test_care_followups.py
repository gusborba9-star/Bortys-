"""Acompanhamento depois do atendimento: modelo -> plano -> tarefas com dono e prazo -> fila -> desfecho -> indicador."""
import itertools
from datetime import date, timedelta
import uuid

import psycopg
import pytest

from conftest import uid
from test_customer_portfolio import WORK, provision  # noqa: F401

FOLLOW = WORK + ["followups.work"]
MANAGE = FOLLOW + ["followups.manage"]
STEPS = [
    {"title": "Ligar para saber como foi", "kind": "contact", "offset_days": 1},
    {"title": "Perguntar como está a evolução", "kind": "checkin", "offset_days": 7},
    {"title": "Marcar o retorno", "kind": "return", "offset_days": 30},
]
_n = itertools.count(1)


def jb(v):
    import json
    return json.dumps(v)


@pytest.fixture
def case(db):
    tenant, owner, unit = provision(db, "shared")
    k = next(_n) * 10
    boss, _, _ = db.member(tenant, owner, 750001 + k, MANAGE, role_key=f"gestor{k}")
    pro, pro_m, _ = db.member(tenant, owner, 750002 + k, FOLLOW, role_key=f"profissional{k}")
    other, other_m, _ = db.member(tenant, owner, 750003 + k, FOLLOW, role_key=f"outro{k}")
    customer = str(uuid.uuid4())
    db.run(pro, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Maria Paciente')", [tenant, customer])
    template = db.one(boss, "select public.save_care_template(%s, null, 'Pós-consulta', %s::jsonb)::text", [tenant, jb(STEPS)])
    return dict(tenant=tenant, owner=owner, boss=boss, pro=pro, pro_m=pro_m, other=other, other_m=other_m,
                customer=customer, template=template)


def start(db, c, who="pro", start_on=None):
    return db.one(c[who], "select public.start_care_plan(%s, %s, %s, %s)::text",
                  [c["tenant"], c["customer"], c["template"], start_on])


def tasks(db, c, who="pro"):
    return db.run(c[who], "select task_id::text, title, kind, due_on, status, outcome from public.customer_followups(%s, %s)",
                  [c["tenant"], c["customer"]])


def test_plan_becomes_tasks_with_owner_and_due_dates(db, case):
    c = case
    start(db, c)
    rows = db.run(c["pro"], "select title, kind, (due_on - current_date), mine, state from public.my_followup_queue(%s)",
                  [c["tenant"]])
    assert [(r[0], r[1], r[2], r[3]) for r in rows] == [(s["title"], s["kind"], s["offset_days"], True) for s in STEPS]
    assert [r[4] for r in rows] == ["upcoming"] * 3


def test_done_needs_an_outcome_and_plan_completes_by_itself(db, case):
    c = case
    plan = start(db, c)
    ids = [r[0] for r in tasks(db, c)]
    db.fails("22023", c["pro"], "select public.finish_care_task(%s, %s, 'done', null)", [c["tenant"], ids[0]])
    db.fails("22023", c["pro"], "select public.finish_care_task(%s, %s, 'done', 'cured')", [c["tenant"], ids[0]])
    db.fails("22023", c["pro"], "select public.finish_care_task(%s, %s, 'skipped', 'reached')", [c["tenant"], ids[0]])
    db.fails("22023", c["pro"], "select public.finish_care_task(%s, %s, 'done', 'reached', %s)", [c["tenant"], ids[0], "x" * 501])
    for i in ids[:2]:
        db.run(c["pro"], "select public.finish_care_task(%s, %s, 'done', 'reached', 'ok')", [c["tenant"], i])
    db.run(c["pro"], "select public.finish_care_task(%s, %s, 'done', 'returned')", [c["tenant"], ids[2]])
    assert db.admin("select status from public.care_plans where id = %s", [plan])[0][0] == "completed"
    db.fails("22023", c["pro"], "select public.finish_care_task(%s, %s, 'done', 'reached')", [c["tenant"], ids[2]])


def test_no_direct_access_to_tables(db, case):
    c = case
    start(db, c)
    for t in ("care_templates", "care_template_steps", "care_plans", "care_tasks"):
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(c["pro"], f"select * from public.{t}")
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.run(c["boss"], f"delete from public.{t}")


def test_permissions_are_enforced(db, case):
    c = case
    nobody, _, _ = db.member(c["tenant"], c["owner"], 759001 + next(_n), WORK, role_key=f"sem{next(_n)}")
    db.fails("42501", nobody, "select * from public.my_followup_queue(%s)", [c["tenant"]])
    db.fails("42501", nobody, "select public.start_care_plan(%s, %s, %s)", [c["tenant"], c["customer"], c["template"]])
    db.fails("42501", c["pro"], "select public.save_care_template(%s, null, 'X', %s::jsonb)", [c["tenant"], jb(STEPS)])
    db.fails("42501", c["pro"], "select * from public.followup_metrics(%s)", [c["tenant"]])
    db.fails("42501", c["pro"], "select public.set_care_template_active(%s, %s, false)", [c["tenant"], c["template"]])
    db.fails("42501", nobody, "select * from public.care_templates(%s)", [c["tenant"]])
    stranger = uid(759500 + next(_n))
    db.fails("42501", stranger, "select * from public.my_followup_queue(%s)", [c["tenant"]])


def test_template_validation_and_attacks(db, case):
    c = case
    q = "select public.save_care_template(%s, null, %s, %s::jsonb)"
    bad = [
        ("", STEPS), ("x" * 81, STEPS), ("Ok", []), ("Ok", STEPS * 5),
        ("Ok", [{"title": "a", "kind": "diagnosis", "offset_days": 1}]),
        ("Ok", [{"title": "a", "kind": "contact", "offset_days": -1}]),
        ("Ok", [{"title": "a", "kind": "contact", "offset_days": 731}]),
        ("Ok", [{"title": "a", "kind": "contact", "offset_days": "1"}]),
        ("Ok", [{"title": "a" * 121, "kind": "contact", "offset_days": 1}]),
        ("Ok", [{"kind": "contact", "offset_days": 1}]),
        ("Ok", ["texto"]),
    ]
    for name, steps in bad:
        db.fails("22023", c["boss"], q, [c["tenant"], name, jb(steps)])
    db.fails("22023", c["boss"], "select public.save_care_template(%s, null, 'Ok', '{}'::jsonb)", [c["tenant"]])
    db.fails("23505", c["boss"], q, [c["tenant"], "Pós-consulta", jb(STEPS)])
    # editar troca os passos
    db.run(c["boss"], "select public.save_care_template(%s, %s, 'Pós-consulta', %s::jsonb)",
           [c["tenant"], c["template"], jb(STEPS[:1])])
    rows = db.run(c["pro"], "select jsonb_array_length(steps) from public.care_templates(%s)", [c["tenant"]])
    assert rows == [(1,)]


def test_inactive_template_cannot_start_and_other_tenant_template_is_unknown(db, case):
    c = case
    db.run(c["boss"], "select public.set_care_template_active(%s, %s, false)", [c["tenant"], c["template"]])
    db.fails("22023", c["pro"], "select public.start_care_plan(%s, %s, %s)", [c["tenant"], c["customer"], c["template"]])
    t2, o2, _ = provision(db, "shared")
    b2, _, _ = db.member(t2, o2, 759100 + next(_n), MANAGE, role_key=f"g{next(_n)}")
    foreign = db.one(b2, "select public.save_care_template(%s, null, 'Outro', %s::jsonb)::text", [t2, jb(STEPS)])
    db.run(c["boss"], "select public.set_care_template_active(%s, %s, true)", [c["tenant"], c["template"]])
    db.fails("22023", c["pro"], "select public.start_care_plan(%s, %s, %s)", [c["tenant"], c["customer"], foreign])


def test_start_date_window_and_cap_of_five_plans(db, case):
    c = case
    db.fails("22023", c["pro"], "select public.start_care_plan(%s, %s, %s, current_date - 31)",
             [c["tenant"], c["customer"], c["template"]])
    db.fails("22023", c["pro"], "select public.start_care_plan(%s, %s, %s, current_date + 366)",
             [c["tenant"], c["customer"], c["template"]])
    for _ in range(5):
        start(db, c)
    db.fails("53400", c["pro"], "select public.start_care_plan(%s, %s, %s)", [c["tenant"], c["customer"], c["template"]])


def test_ad_hoc_task_validation(db, case):
    c = case
    q = "select public.add_care_task(%s, %s, %s, %s, %s)::text"
    assert db.one(c["pro"], q, [c["tenant"], c["customer"], "Ligar", "contact", date.today()])
    for title, kind in [("", "contact"), ("x" * 121, "contact"), ("a", "diagnosis")]:
        db.fails("22023", c["pro"], q, [c["tenant"], c["customer"], title, kind, date.today()])
    db.fails("22023", c["pro"], q, [c["tenant"], c["customer"], "a", "contact", None])
    db.fails("22023", c["pro"], q, [c["tenant"], str(uuid.uuid4()), "a", "contact", date.today()])
    db.fails("22023", c["pro"], q, [c["tenant"], c["customer"], "a", "contact", date.today() - timedelta(days=31)])
    db.fails("22023", c["pro"], q, [c["tenant"], c["customer"], "a", "contact", date.today() + timedelta(days=731)])


def test_cap_of_open_tasks_per_customer(db, case):
    c = case
    for i in range(99):
        db.run(c["pro"], "select public.add_care_task(%s, %s, %s, 'contact', current_date)", [c["tenant"], c["customer"], f"t{i}"])
    start(db, c)  # o plano entra mesmo assim: o teto vale para lembretes avulsos
    db.fails("53400", c["pro"], "select public.add_care_task(%s, %s, 'mais um', 'contact', current_date)", [c["tenant"], c["customer"]])


def test_overdue_state_and_ordering(db, case):
    c = case
    start(db, c, start_on=date.today() - timedelta(days=20))
    rows = db.run(c["pro"], "select title, state from public.my_followup_queue(%s)", [c["tenant"]])
    assert [r[1] for r in rows] == ["overdue", "overdue", "upcoming"]


def test_queue_scope_and_reassign(db, case):
    c = case
    start(db, c)
    assert db.run(c["other"], "select 1 from public.my_followup_queue(%s)", [c["tenant"]]) == []
    assert len(db.run(c["other"], "select 1 from public.my_followup_queue(%s, 'all')", [c["tenant"]])) == 3
    tid = tasks(db, c)[0][0]
    db.fails("22023", c["other"], "select public.my_followup_queue(%s, 'x')", [c["tenant"]])
    db.run(c["pro"], "select public.reassign_care_task(%s, %s, %s)", [c["tenant"], tid, c["other_m"]])
    assert len(db.run(c["other"], "select 1 from public.my_followup_queue(%s)", [c["tenant"]])) == 1
    # quem não tem a permissão não recebe
    plain, plain_m, _ = db.member(c["tenant"], c["owner"], 759200 + next(_n), WORK, role_key=f"p{next(_n)}")
    db.fails("22023", c["pro"], "select public.reassign_care_task(%s, %s, %s)", [c["tenant"], tid, plain_m])
    db.fails("22023", c["pro"], "select public.reassign_care_task(%s, %s, %s)", [c["tenant"], tid, str(uuid.uuid4())])


def test_portfolio_hides_customers_from_other_professionals(db):
    tenant, owner, unit = provision(db, "by_professional")
    k = next(_n) * 10
    boss, _, _ = db.member(tenant, owner, 751001 + k, MANAGE, role_key=f"gestor{k}")
    a, a_m, _ = db.member(tenant, owner, 751002 + k, FOLLOW, role_key=f"a{k}")
    b, b_m, _ = db.member(tenant, owner, 751003 + k, FOLLOW, role_key=f"b{k}")
    customer = str(uuid.uuid4())
    db.run(a, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Paciente da A')", [tenant, customer])
    tpl = db.one(boss, "select public.save_care_template(%s, null, 'M', %s::jsonb)::text", [tenant, jb(STEPS)])
    db.run(a, "select public.start_care_plan(%s, %s, %s)", [tenant, customer, tpl])
    # B não enxerga o cliente: nem fila "all", nem ficha, nem iniciar, nem receber tarefa
    assert db.run(b, "select 1 from public.my_followup_queue(%s, 'all')", [tenant]) == []
    assert db.run(b, "select 1 from public.customer_followups(%s, %s)", [tenant, customer]) == []
    db.fails("22023", b, "select public.start_care_plan(%s, %s, %s)", [tenant, customer, tpl])
    tid = db.run(a, "select task_id::text from public.customer_followups(%s, %s)", [tenant, customer])[0][0]
    db.fails("22023", b, "select public.finish_care_task(%s, %s, 'done', 'reached')", [tenant, tid])
    db.fails("22023", b, "select public.reassign_care_task(%s, %s, %s)", [tenant, tid, b_m])
    db.fails("22023", a, "select public.reassign_care_task(%s, %s, %s)", [tenant, tid, b_m])


def test_cancel_plan_and_cross_tenant_task_is_unknown(db, case):
    c = case
    plan = start(db, c)
    t2, o2, _ = provision(db, "shared")
    s2, _, _ = db.member(t2, o2, 759300 + next(_n), FOLLOW, role_key=f"s{next(_n)}")
    db.fails("22023", s2, "select public.cancel_care_plan(%s, %s)", [t2, plan])
    db.run(c["pro"], "select public.cancel_care_plan(%s, %s)", [c["tenant"], plan])
    assert db.run(c["pro"], "select 1 from public.my_followup_queue(%s)", [c["tenant"]]) == []
    db.fails("22023", c["pro"], "select public.cancel_care_plan(%s, %s)", [c["tenant"], plan])


def test_metrics_are_aggregate_and_cancelled_do_not_count(db, case):
    c = case
    start(db, c, start_on=date.today() - timedelta(days=30))
    ids = [r[0] for r in tasks(db, c)]  # ordem: abertas por prazo desc
    for i in ids:
        db.run(c["pro"], "select public.finish_care_task(%s, %s, 'done', 'returned')", [c["tenant"], i])
    plan2 = start(db, c, start_on=date.today() - timedelta(days=30))
    db.run(c["pro"], "select public.cancel_care_plan(%s, %s)", [c["tenant"], plan2])
    rows = db.run(c["boss"], "select template, planned, on_time, late, skipped, overdue_open, returned, return_tasks_done "
                             "from public.followup_metrics(%s, 90)", [c["tenant"]])
    assert rows == [("Pós-consulta", 3, 1, 2, 0, 0, 1, 1)]
    db.fails("22023", c["boss"], "select * from public.followup_metrics(%s, 0)", [c["tenant"]])
    db.fails("22023", c["boss"], "select * from public.followup_metrics(%s, 400)", [c["tenant"]])


def test_module_off_blocks_writes_but_not_reads(db, case):
    c = case
    start(db, c)
    db.admin("update public.tenant_modules set enabled = false where tenant_id = %s and module_key = 'crm'", [c["tenant"]])
    db.fails("42501", c["pro"], "select public.start_care_plan(%s, %s, %s)", [c["tenant"], c["customer"], c["template"]])
    assert len(tasks(db, c)) == 3


def test_audit_has_no_personal_text(db, case):
    c = case
    start(db, c)
    rows = db.admin("select action, coalesce(after::text, '') from public.audit_events where tenant_id = %s "
                    "and action like 'care_%%'", [c["tenant"]])
    assert {r[0] for r in rows} >= {"care_template_saved", "care_plan_started"}
    assert all("Maria" not in r[1] for r in rows)


def test_membership_expired_or_without_customers_read(db, case):
    c = case
    start(db, c)
    tid = tasks(db, c)[0][0]
    expired, expired_m, _ = db.member(c["tenant"], c["owner"], 759400 + next(_n), FOLLOW, role_key=f"v{next(_n)}")
    db.admin("update public.memberships set valid_from = now() - interval '2 days', valid_until = now() - interval '1 day' "
             "where id = %s", [expired_m])
    db.fails("22023", c["pro"], "select public.reassign_care_task(%s, %s, %s)", [c["tenant"], tid, expired_m])
    blind, _, _ = db.member(c["tenant"], c["owner"], 759410 + next(_n), ["followups.work"], role_key=f"b{next(_n)}")
    assert db.run(blind, "select 1 from public.my_followup_queue(%s, 'all')", [c["tenant"]]) == []


def test_every_change_is_audited(db, case):
    c = case
    plan = start(db, c)
    tid = tasks(db, c)[0][0]
    db.run(c["pro"], "select public.reassign_care_task(%s, %s, %s)", [c["tenant"], tid, c["other_m"]])
    db.run(c["other"], "select public.finish_care_task(%s, %s, 'done', 'reached')", [c["tenant"], tid])
    db.run(c["pro"], "select public.cancel_care_plan(%s, %s)", [c["tenant"], plan])
    db.run(c["boss"], "select public.set_care_template_active(%s, %s, false)", [c["tenant"], c["template"]])
    actions = {r[0] for r in db.admin("select action from public.audit_events where tenant_id = %s and action like 'care_%%'",
                                      [c["tenant"]])}
    assert actions == {"care_template_saved", "care_plan_started", "care_task_reassigned", "care_task_finished",
                       "care_plan_cancelled", "care_template_active"}
