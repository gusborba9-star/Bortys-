"""Transferência de cliente entre profissionais: de uma vez, com motivo, com tarefas, com histórico imutável."""
import uuid

import psycopg
import pytest

from test_customer_portfolio import WORK, clinic, count, doctor, patient, provision, _slug  # noqa: F401

TRANSFER = "select public.transfer_customer(%s, %s, %s, %s, %s, %s)"


def add_task(db, c, customer, assignee, status="open"):
    done = status != "open"
    db.admin("insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by, status, outcome, done_at) "
             f"values (%s, %s, 'Ligar', 'contact', current_date, %s, %s, %s, %s, {'now()' if done else 'null'})",
             [c["tenant"], customer, assignee, c["d1"], status, "reached" if done else None])


def relationships(db, c, customer):
    return {str(r[0]) for r in db.admin("select membership_id from public.customer_relationships "
                                        "where tenant_id = %s and customer_id = %s", [c["tenant"], customer])}


def test_the_responsible_person_hands_the_customer_over_in_one_step(db, clinic):
    c = clinic
    customer = patient(db, c)
    add_task(db, c, customer, c["m1"])
    add_task(db, c, customer, c["m2"])  # de outra pessoa: não vai junto
    moved = db.one(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "absence", "férias"])
    assert moved == 1
    assert relationships(db, c, customer) == {str(c["m2"])}
    assert count(db, c["d1"], "customers", "id = %s", [customer]) == 0  # quem passou deixa de ver
    assert count(db, c["d2"], "customers", "id = %s", [customer]) == 1
    assert db.admin("select count(*) from public.care_tasks where customer_id = %s and assignee_id = %s and status = 'open'",
                    [customer, c["m2"]])[0][0] == 2
    # histórico visível a quem enxerga o cliente agora
    rows = db.run(c["d2"], "select reason, note, tasks_moved from public.customer_transfers where customer_id = %s", [customer])
    assert [tuple(r) for r in rows] == [("absence", "férias", 1)]
    assert db.admin("select count(*) from public.audit_events where action = 'customer_transferred' and entity_id = %s",
                    [customer])[0][0] == 1


def test_only_the_responsible_person_or_custody_may_transfer(db, clinic):
    c = clinic
    customer = patient(db, c)
    with pytest.raises(psycopg.Error) as err:
        db.run(c["d2"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "other", None])
    assert err.value.sqlstate == "42501"
    assert relationships(db, c, customer) == {str(c["m1"])}


def test_custody_may_move_the_customer_of_someone_else(db, clinic):
    c = clinic
    customer = patient(db, c)
    keeper, _, _ = db.member(c["tenant"], c["owner"], 770001 + next(_slug), WORK + ["customers.custody"], role_key="guarda_t")
    db.run(keeper, TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "leaving", None])
    assert relationships(db, c, customer) == {str(c["m2"])}


def test_the_customer_never_loses_the_responsible_and_the_target_must_be_valid(db, clinic):
    c = clinic
    customer = patient(db, c)
    for args, state in (([c["m1"], c["m1"], "other"], "22023"),                      # a mesma pessoa
                        ([c["m2"], c["m2"], "other"], "22023"),
                        ([c["m1"], c["m2"], "porque sim"], "22023"),                 # motivo fora da lista
                        ([c["m1"], "00000000-0000-0000-0000-000000000000", "other"], "22023")):  # destino desconhecido
        with pytest.raises(psycopg.Error) as err:
            db.run(c["d1"], TRANSFER, [c["tenant"], customer, *args, None])
        assert err.value.sqlstate == state
    assert relationships(db, c, customer) == {str(c["m1"])}
    # quem não pode trabalhar com clientes não recebe
    nobody, nobody_m, _ = db.member(c["tenant"], c["owner"], 770100 + next(_slug), ["followups.work"], role_key="sem_clientes")
    with pytest.raises(psycopg.Error) as err:
        db.run(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], nobody_m, "other", None])
    assert err.value.sqlstate == "22023"
    # observação grande demais
    with pytest.raises(psycopg.Error) as err:
        db.run(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "other", "x" * 301])
    assert err.value.sqlstate == "22023"


def test_not_for_companies_that_share_their_customers(db):
    tenant, owner, _ = provision(db, "shared")
    a, am = doctor(db, tenant, owner, next(_slug))
    b, bm = doctor(db, tenant, owner, next(_slug))
    customer = str(uuid.uuid4())
    db.run(a, "insert into public.customers (tenant_id, id, name) values (%s, %s, 'Paciente')", [tenant, customer])
    db.admin("insert into public.customer_relationships (tenant_id, customer_id, membership_id, created_by) values (%s, %s, %s, %s)",
             [tenant, customer, am, a])
    with pytest.raises(psycopg.Error) as err:
        db.run(a, TRANSFER, [tenant, customer, am, bm, "other", None])
    assert err.value.sqlstate == "22023" and "shares its customers" in str(err.value)


def test_another_company_cannot_use_the_function_on_a_foreign_customer(db, clinic):
    c = clinic
    customer = patient(db, c)
    other, other_owner, _ = provision(db, "by_professional")
    o1, o1m = doctor(db, other, other_owner, next(_slug))
    o2, o2m = doctor(db, other, other_owner, next(_slug))
    with pytest.raises(psycopg.Error):
        db.run(o1, TRANSFER, [other, customer, o1m, o2m, "other", None])
    assert relationships(db, c, customer) == {str(c["m1"])}


def test_the_history_is_append_only_and_hidden_from_who_cannot_see_the_customer(db, clinic):
    c = clinic
    customer = patient(db, c)
    db.run(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "workload", None])
    for sql in ("update public.customer_transfers set reason = 'other'", "delete from public.customer_transfers"):
        with pytest.raises(psycopg.Error) as err:
            db.admin(sql)
        assert err.value.sqlstate == "42501"
    for who in (c["d1"], c["owner"]):
        assert count(db, who, "customer_transfers") == 0
    db.admin_fails("42501", "truncate public.customer_transfers")


def test_a_merged_record_cannot_be_transferred(db, clinic):
    c = clinic
    merger, merger_m, _ = db.member(c["tenant"], c["owner"], 770200 + next(_slug), WORK + ["customers.merge"], role_key="une_t")
    c = {**c, "merger": merger}
    a, b = patient(db, c, "merger", "Ana Souza"), patient(db, c, "merger", "Ana S.")
    db.run(merger, "select public.merge_customers(%s, %s, %s, %s)", [c["tenant"], a, b, None])
    with pytest.raises(psycopg.Error) as err:
        db.run(merger, TRANSFER, [c["tenant"], b, merger_m, c["m2"], "other", None])
    assert err.value.sqlstate == "22023"


def test_the_target_must_be_active_and_inside_the_validity_window(db, clinic):
    c = clinic
    customer = patient(db, c)
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'suspended')", [c["tenant"], c["m2"]])
    with pytest.raises(psycopg.Error) as err:
        db.run(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "other", None])
    assert err.value.sqlstate == "22023"
    db.run(c["owner"], "select public.set_membership_status(%s, %s, 'active')", [c["tenant"], c["m2"]])
    db.admin("update public.memberships set valid_until = now() - interval '1 day', valid_from = now() - interval '2 days' "
             "where tenant_id = %s and id = %s", [c["tenant"], c["m2"]])
    with pytest.raises(psycopg.Error) as err:
        db.run(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "other", None])
    assert err.value.sqlstate == "22023"
    assert relationships(db, c, customer) == {str(c["m1"])}


def test_only_open_tasks_of_the_one_who_hands_over_move(db, clinic):
    c = clinic
    customer = patient(db, c)
    add_task(db, c, customer, c["m1"], "open")
    add_task(db, c, customer, c["m1"], "open")
    add_task(db, c, customer, c["m1"], "done")
    add_task(db, c, customer, c["m2"], "open")
    assert db.one(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "workload", None]) == 2
    rows = db.admin("select status, assignee_id::text from public.care_tasks where customer_id = %s order by status, assignee_id", [customer])
    assert sorted(rows) == sorted([("open", str(c["m2"]))] * 3 + [("done", str(c["m1"]))])


def test_the_function_is_closed_to_anonymous_and_requires_a_real_responsible_person(db, clinic):
    c = clinic
    customer = patient(db, c)
    assert db.admin("select has_function_privilege('anon', 'public.transfer_customer(uuid,uuid,uuid,uuid,text,text)', 'execute')")[0][0] is False
    # a pessoa que passa precisa ser responsável de fato: a outra médica não é
    with pytest.raises(psycopg.Error) as err:
        db.run(c["owner"], TRANSFER, [c["tenant"], customer, c["m2"], c["m1"], "other", None])
    assert err.value.sqlstate == "22023"



def test_erasing_the_customer_clears_the_free_note_and_keeps_the_rest_of_the_history(db, clinic):
    c = clinic
    customer = patient(db, c)
    other = patient(db, c, name="Outro")
    db.run(c["d1"], TRANSFER, [c["tenant"], customer, c["m1"], c["m2"], "request", "pediu para trocar de médica"])
    db.run(c["d1"], TRANSFER, [c["tenant"], other, c["m1"], c["m2"], "request", "nota que fica"])
    # a exclusão real liga a chave local `app.erasing` antes de marcar o cadastro
    db.admin(f"""do $$ begin
        perform set_config('app.erasing', 'on', true);
        update public.customers set erased_at = now(), erasure_request = gen_random_uuid(), retain_until = now() + interval '5 years'
        where id = '{customer}';
      end $$""")
    assert db.admin("select reason, note, from_membership = %s from public.customer_transfers where customer_id = %s",
                    [c["m1"], customer]) == [("request", None, True)]
    assert db.admin("select note from public.customer_transfers where customer_id = %s", [other]) == [("nota que fica",)]
    # fora da exclusão, nada da linha muda, nem a observação
    db.admin_fails("42501", "update public.customer_transfers set note = null where customer_id = %s", [other])
    # cliente apagado não ganha transferência nova
    with pytest.raises(psycopg.Error):
        db.run(c["owner"], TRANSFER, [c["tenant"], customer, c["m2"], c["m1"], "other", None])
    # nem na exclusão a linha muda além de zerar a observação
    with pytest.raises(psycopg.Error) as err:
        db.admin(f"""do $$ begin
            perform set_config('app.erasing', 'on', true);
            update public.customer_transfers set note = 'texto novo' where customer_id = '{other}';
          end $$""")
    assert err.value.sqlstate == "42501"
    # o cadastro apagado tranca também o histórico de transferências
    assert db.admin("select count(*) from pg_trigger where tgrelid = 'public.customer_transfers'::regclass and tgname = 'b_guard_erased'")[0][0] == 1
