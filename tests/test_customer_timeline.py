"""Ficha única: uma linha do tempo do cliente que respeita carteira, permissões e unidade."""
import uuid

import pytest

from conftest import insert
from test_customer_portfolio import WORK, clinic, patient, provision  # noqa: F401

TIMELINE = "select kind, status, amount_cents, detail from public.customer_timeline(%s, %s)"


def fill(db, c, customer):
    base = {"tenant_id": c["tenant"]}
    unit = {**base, "unit_id": c["unit"]}
    insert(db, c["d1"], "consent_records", {**base, "customer_id": customer, "purpose": "marketing", "channel": "email",
                                            "version": "1", "granted": True, "origin": "balcao"})
    request = insert(db, c["d1"], "service_requests", {**unit, "customer_id": customer, "summary": "Consulta de rotina"})
    insert(db, c["d1"], "quotes", {**unit, "customer_id": customer, "request_id": request})
    insert(db, c["d1"], "conversations", {**unit, "customer_id": customer, "channel": "phone"})


def kinds(rows):
    return sorted(r[0] for r in rows)


def test_the_timeline_gathers_everything_about_the_customer_newest_first(db, clinic):
    c = clinic
    customer = patient(db, c)
    fill(db, c, customer)
    rows = db.run(c["d1"], TIMELINE, [c["tenant"], customer])
    assert kinds(rows) == ["consent", "conversation", "customer", "quote", "request", "responsible"]
    assert db.run(c["d1"], "select at from public.customer_timeline(%s, %s)", [c["tenant"], customer]) == sorted(
        db.run(c["d1"], "select at from public.customer_timeline(%s, %s)", [c["tenant"], customer]), reverse=True)
    request = [r for r in rows if r[0] == "request"][0]
    assert request[3] == "Consulta de rotina"


def test_other_professionals_and_the_owner_get_an_empty_timeline(db, clinic):
    c = clinic
    customer = patient(db, c)
    fill(db, c, customer)
    for other in (c["d2"], c["owner"]):
        assert db.run(other, TIMELINE, [c["tenant"], customer]) == []
    # nem com id inventado
    assert db.run(c["d1"], TIMELINE, [c["tenant"], str(uuid.uuid4())]) == []


def test_what_the_person_cannot_read_does_not_show_up(db, clinic):
    c = clinic
    customer = patient(db, c)
    fill(db, c, customer)
    db.run(c["d1"], "select public.add_customer_professional(%s, %s, %s)", [c["tenant"], customer, c["m2"]])
    # a segunda profissional só lê clientes: sem permissão de orçamentos e conversas, eles não aparecem
    limited, limited_member, _ = db.member(c["tenant"], c["owner"], 730001, ["customers.read"], role_key="so_clientes")
    db.run(c["d1"], "select public.add_customer_professional(%s, %s, %s)", [c["tenant"], customer, limited_member])
    assert kinds(db.run(limited, TIMELINE, [c["tenant"], customer])) == ["consent", "customer", "responsible", "responsible", "responsible"]


def test_another_company_never_gets_anything(db, clinic):
    c = clinic
    customer = patient(db, c)
    fill(db, c, customer)
    _, stranger, _ = provision(db, "shared")  # dona de outra empresa, que compartilha os clientes dela
    assert db.run(stranger, TIMELINE, [c["tenant"], customer]) == []


def test_the_page_size_is_capped_and_paging_walks_back_in_time(db, clinic):
    c = clinic
    customer = patient(db, c)
    fill(db, c, customer)
    assert len(db.run(c["d1"], "select * from public.customer_timeline(%s, %s, null, 3)", [c["tenant"], customer])) == 3
    assert len(db.run(c["d1"], "select * from public.customer_timeline(%s, %s, null, 100000)", [c["tenant"], customer])) == 6
    last = db.run(c["d1"], "select min(at) from public.customer_timeline(%s, %s, null, 3)", [c["tenant"], customer])[0][0]
    older = db.run(c["d1"], "select at from public.customer_timeline(%s, %s, %s, 50)", [c["tenant"], customer, last])
    assert all(row[0] < last for row in older)
    assert db.run(None, "select * from public.customer_timeline(%s, %s)", [c["tenant"], customer]) == []


def test_a_huge_page_is_cut_at_the_cap(db, clinic):
    c = clinic
    customer = patient(db, c)
    db.admin("insert into public.conversations (tenant_id, unit_id, customer_id, channel) "
             "select %s, %s, %s, 'phone' from generate_series(1, 230)", [c["tenant"], c["unit"], customer])
    assert len(db.run(c["d1"], "select * from public.customer_timeline(%s, %s, null, 100000)", [c["tenant"], customer])) == 200
    assert len(db.run(c["d1"], "select * from public.customer_timeline(%s, %s)", [c["tenant"], customer])) == 50
    assert len(db.run(c["d1"], "select * from public.customer_timeline(%s, %s, null, 0)", [c["tenant"], customer])) == 1
