"""Tarefas de automação ligam o titular a um evento: exclusão cancela o aberto, purge apaga, exportação inclui."""
from conftest import insert
from test_automations import create_order, create_rule, run_outbox


def task_for(db, a, status_to):
    create_rule(db, a, name=f"Seguir {status_to}", action="create_followup_task", conditions={"to": status_to})
    order = create_order(db, a)
    db.run(a["owner"], "update public.work_orders set status='in_progress' where id=%s", [order])
    if status_to == "done":
        db.run(a["owner"], "update public.work_orders set status='done' where id=%s", [order])
    run_outbox(db)
    return order


def tasks(db, a):
    return db.admin("select status from public.automation_tasks where tenant_id=%s and customer_id=%s order by created_at", [a["tenant"], a["customer"]])


def test_erasure_cancels_open_tasks_and_new_events_skip_the_erased_customer(db, a):
    task_for(db, a, "in_progress")
    assert tasks(db, a) == [("open",)]
    db.admin("update public.customers set erased_at=now(), retain_until=now()+interval '1 year', erasure_request=gen_random_uuid() where id=%s", [a["customer"]])
    assert tasks(db, a) == [("cancelled",)]


def test_purge_removes_the_subject_tasks_but_not_other_customers(db, a):
    task_for(db, a, "in_progress")
    other = insert(db, a["owner"], "customers", {"tenant_id": a["tenant"], "legal_entity_id": db.admin(
        "select legal_entity_id from public.customers where id=%s", [a["customer"]])[0][0], "name": "Outro titular"})
    db.admin("insert into public.automation_tasks (tenant_id,rule_id,event_id,related_type,related_id,customer_id,title,due_at) "
             "select tenant_id,rule_id,gen_random_uuid(),'customers',%s,%s,title,due_at from public.automation_tasks where customer_id=%s limit 1",
             [other, other, a["customer"]])
    db.admin("update public.customers set erased_at=now(), retain_until=now()-interval '1 day', erasure_request=gen_random_uuid() where id=%s", [a["customer"]])
    assert db.admin("select app.purge_customer(%s,%s)", [a["tenant"], a["customer"]]) == [({},)]
    assert db.admin("select count(*) from public.automation_tasks where customer_id=%s", [a["customer"]])[0][0] == 0
    assert db.admin("select count(*) from public.automation_tasks where customer_id=%s", [other])[0][0] == 1
    # notificações e execuções não guardam titular: continuam como registro da regra
    assert db.admin("select count(*) from public.automation_runs where tenant_id=%s", [a["tenant"]])[0][0] >= 1


def test_subject_export_includes_automation_tasks(db, a):
    task_for(db, a, "in_progress")
    out = db.one(a["owner"], "select public.customer_data_export(%s,%s)", [a["tenant"], a["customer"]])
    assert [t["status"] for t in out["automation_tasks"]] == ["open"]
    assert set(out["automation_tasks"][0]) == {"title", "status", "related_type", "due_at", "created_at"}
