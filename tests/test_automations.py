"""I-3: regras por evento, ações internas fixas, limites e idempotência."""
import json

from conftest import insert


def create_order(db, a):
    owner = a["owner"]
    quote = insert(db, owner, "quotes", {
        "tenant_id": a["tenant"], "unit_id": a["unit"], "customer_id": a["customer"],
    })
    insert(db, owner, "quote_lines", {
        "tenant_id": a["tenant"], "unit_id": a["unit"], "quote_id": quote,
        "description": "Serviço", "quantity": 1, "unit_price_cents": 2500,
    })
    db.run(owner, "update public.quotes set status='sent',valid_until=now()+interval '1 day' where id=%s", [quote])
    db.run(owner, "update public.quotes set status='approved' where id=%s", [quote])
    return insert(db, owner, "work_orders", {
        "tenant_id": a["tenant"], "unit_id": a["unit"], "customer_id": a["customer"], "quote_id": quote,
    })


def create_rule(db, a, *, name="Avisar sobre a ordem", action="notify_internal",
                conditions=None, config=None, event="work_orders.status_changed", user=None):
    if config is None:
        config = (
            {"title": "Ordem atualizada", "severity": "info"}
            if action == "notify_internal"
            else {"title": "Acompanhar ordem", "description": "Confirmar continuidade do atendimento.", "due_in_hours": 24}
        )
    return db.one(
        user or a["owner"],
        "select public.save_automation_rule(%s,null,%s,%s,%s::jsonb,%s,%s::jsonb)",
        [a["tenant"], name, event, json.dumps(conditions or {}), action, json.dumps(config)],
    )


def run_outbox(db):
    db.admin("select app.run_outbox(200,50)")


def test_status_event_creates_one_internal_notification_without_cycle(db, a):
    rule = create_rule(db, a)
    order_id = create_order(db, a)
    before = db.admin("select count(*) from public.outbox_events")[0][0]
    db.run(a["owner"], "update public.work_orders set status='in_progress' where id=%s", [order_id])
    event_id = db.admin(
        "select id from public.outbox_events where tenant_id=%s and event_type='work_orders.status_changed' "
        "and aggregate_id=%s order by occurred_at desc limit 1",
        [a["tenant"], order_id],
    )[0][0]

    run_outbox(db)
    assert db.admin("select count(*) from public.automation_notifications where tenant_id=%s and rule_id=%s",
                    [a["tenant"], rule])[0][0] == 1
    assert db.admin("select outcome from public.automation_runs where tenant_id=%s and rule_id=%s and event_id=%s",
                    [a["tenant"], rule, event_id])[0][0] == "succeeded"
    after = db.admin("select count(*) from public.outbox_events")[0][0]
    assert after == before + 1, "tarefas e notificações não podem emitir eventos de domínio"

    db.admin("select app.process_automation_event(o) from public.outbox_events o where o.id=%s", [event_id])
    assert db.admin("select count(*) from public.automation_notifications where tenant_id=%s and rule_id=%s",
                    [a["tenant"], rule])[0][0] == 1
    assert db.admin("select count(*) from public.automation_runs where tenant_id=%s and rule_id=%s and event_id=%s",
                    [a["tenant"], rule, event_id])[0][0] == 1


def test_followup_task_is_linked_to_the_source_and_uses_event_time(db, a):
    rule = create_rule(
        db, a, name="Acompanhar ordem concluída", action="create_followup_task",
        conditions={"to": "done"},
        config={"title": "Confirmar satisfação", "description": "Verificar se o cliente precisa de suporte.", "due_in_hours": 12},
    )
    order_id = create_order(db, a)
    db.run(a["owner"], "update public.work_orders set status='in_progress' where id=%s", [order_id])
    db.run(a["owner"], "update public.work_orders set status='done' where id=%s", [order_id])
    event = db.admin(
        "select id,occurred_at from public.outbox_events where tenant_id=%s and event_type='work_orders.status_changed' "
        "and aggregate_id=%s and payload->>'to'='done' order by occurred_at desc limit 1",
        [a["tenant"], order_id],
    )[0]
    run_outbox(db)
    task = db.admin(
        "select related_type,related_id,unit_id,customer_id,title,status,due_at from public.automation_tasks "
        "where tenant_id=%s and rule_id=%s and event_id=%s",
        [a["tenant"], rule, event[0]],
    )[0]
    assert [str(x) for x in task[:4]] == ["work_orders", str(order_id), str(a["unit"]), str(a["customer"])]
    assert task[4:6] == ("Confirmar satisfação", "open")
    assert abs((task[6] - event[1]).total_seconds() - 12 * 3600) < 2


def test_conditions_skip_nonmatching_events_and_rule_toggle_is_audited(db, a):
    rule = create_rule(db, a, conditions={"from": "waiting", "to": "done"})
    order_id = create_order(db, a)
    db.run(a["owner"], "update public.work_orders set status='in_progress' where id=%s", [order_id])
    event_id = db.admin(
        "select id from public.outbox_events where tenant_id=%s and event_type='work_orders.status_changed' and aggregate_id=%s "
        "order by occurred_at desc limit 1",
        [a["tenant"], order_id],
    )[0][0]
    run_outbox(db)
    assert db.admin("select outcome from public.automation_runs where tenant_id=%s and rule_id=%s and event_id=%s",
                    [a["tenant"], rule, event_id])[0][0] == "skipped"
    assert db.admin("select count(*) from public.automation_notifications where tenant_id=%s and rule_id=%s",
                    [a["tenant"], rule])[0][0] == 0
    assert db.one(a["owner"], "select public.set_automation_rule_enabled(%s,%s,false)", [a["tenant"], rule]) is True
    assert db.admin("select enabled from public.automation_rules where tenant_id=%s and id=%s",
                    [a["tenant"], rule])[0][0] is False


def test_rule_validation_limits_and_permission_boundaries(db, a, b):
    reader, _, _ = db.member(a["tenant"], a["owner"], 783101, ["catalog.read"], role_key="automation_reader")
    dashboard = db.one(reader, "select public.automation_dashboard(%s)", [a["tenant"]])
    assert set(dashboard) == {"can_manage", "rules", "runs", "tasks", "notifications"}
    assert dashboard["can_manage"] is False
    db.fails("42501", reader,
             "select public.save_automation_rule(%s,null,'Regra','work_orders.status_changed','{}'::jsonb,'notify_internal','{\"title\":\"Aviso\"}'::jsonb)",
             [a["tenant"]])
    db.fails("42501", b["owner"],
             "select public.automation_dashboard(%s)", [a["tenant"]])
    db.fails("22023", a["owner"],
             "select public.save_automation_rule(%s,null,'Regra','unknown.event','{}'::jsonb,'notify_internal','{\"title\":\"Aviso\"}'::jsonb)",
             [a["tenant"]])
    db.fails("22023", a["owner"],
             "select public.save_automation_rule(%s,null,'Regra','work_orders.status_changed','{\"sql\":\"drop table x\"}'::jsonb,'notify_internal','{\"title\":\"Aviso\"}'::jsonb)",
             [a["tenant"]])
    for n in range(20):
        create_rule(db, a, name=f"Regra {n:02d}")
    db.fails("23514", a["owner"],
             "select public.save_automation_rule(%s,null,'Regra excedente','work_orders.status_changed','{}'::jsonb,'notify_internal','{\"title\":\"Aviso\"}'::jsonb)",
             [a["tenant"]])


def test_tenant_hourly_execution_limit_is_enforced_before_creating_actions(db, a):
    rule = create_rule(db, a, name="Limite por hora")
    order_id = create_order(db, a)
    db.admin(
        "select app.emit_event(%s::uuid,'work_orders.status_changed','work_orders',%s::uuid,"
        "jsonb_build_object('from','open','to','in_progress','unit_id',%s::text)) from generate_series(1,200)",
        [str(a["tenant"]), str(order_id), str(a["unit"])],
    )
    db.admin(
        "insert into public.automation_runs (tenant_id,rule_id,event_id,event_type,rule_version,outcome,details) "
        "select %s::uuid,%s::uuid,e.id,e.event_type,1,'succeeded','{}'::jsonb from public.outbox_events e "
        "where e.tenant_id=%s::uuid and e.aggregate_type='work_orders' and e.aggregate_id=%s::uuid "
        "and e.event_type='work_orders.status_changed'",
        [a["tenant"], rule, a["tenant"], order_id],
    )
    assert db.admin("select count(*) from public.automation_runs where tenant_id=%s and rule_id=%s and outcome='succeeded'",
                    [a["tenant"], rule])[0][0] == 200

    db.admin(
        "select app.emit_event(%s::uuid,'work_orders.status_changed','work_orders',%s::uuid,"
        "jsonb_build_object('from','open','to','in_progress','unit_id',%s::text))",
        [str(a["tenant"]), str(order_id), str(a["unit"])],
    )
    event_id = db.admin(
        "select id from public.outbox_events where tenant_id=%s and aggregate_type='work_orders' "
        "and aggregate_id=%s and event_type='work_orders.status_changed' order by aggregate_seq desc limit 1",
        [a["tenant"], order_id],
    )[0][0]
    db.admin("select app.process_automation_event(e) from public.outbox_events e where e.id=%s", [event_id])
    assert db.admin("select outcome from public.automation_runs where tenant_id=%s and rule_id=%s and event_id=%s",
                    [a["tenant"], rule, event_id])[0][0] == "rate_limited"
    assert db.admin("select count(*) from public.automation_notifications where tenant_id=%s and rule_id=%s",
                    [a["tenant"], rule])[0][0] == 0


def test_dashboard_exposes_only_internal_history_and_task_status_can_change(db, a):
    rule = create_rule(db, a, action="create_followup_task")
    order_id = create_order(db, a)
    db.run(a["owner"], "update public.work_orders set status='in_progress' where id=%s", [order_id])
    run_outbox(db)
    dashboard = db.one(a["owner"], "select public.automation_dashboard(%s)", [a["tenant"]])
    assert len(dashboard["rules"]) == 1
    assert dashboard["runs"][0]["outcome"] == "succeeded"
    assert dashboard["tasks"][0]["status"] == "open"
    task_id = db.admin("select id from public.automation_tasks where tenant_id=%s and rule_id=%s",
                       [a["tenant"], rule])[0][0]
    assert db.one(a["owner"], "select public.set_automation_task_status(%s,%s,'done')", [a["tenant"], task_id]) is True
    assert db.admin("select status from public.automation_tasks where tenant_id=%s and id=%s",
                    [a["tenant"], task_id])[0][0] == "done"
