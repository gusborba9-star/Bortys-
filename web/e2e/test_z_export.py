"""Cópia completa da empresa: só a proprietária baixa; o arquivo é completo, sem credenciais e sem dados de outra empresa."""
import json
import uuid

import psycopg
import pytest

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import signed_in


def url(world, key="a", tail=""):
    return f"/empresas/{world['accounts'][key]['id']}/exportar{tail}"


def lines(response):
    assert response.status == 200
    return [json.loads(x) for x in response.text().splitlines()]


def test_the_owner_downloads_a_complete_copy(backend, world, page):
    tenant = world["accounts"]["a"]["id"]
    other = world["accounts"]["b"]["id"]
    mine = str(uuid.uuid4())
    theirs = str(uuid.uuid4())
    backend.sql("insert into public.customers (tenant_id, id, name) values (%s, %s, 'Cliente da cópia')", [tenant, mine])
    backend.sql("insert into public.customers (tenant_id, id, name) values (%s, %s, 'Cliente de outra empresa')", [other, theirs])
    signed_in(page, world, "dona-a")
    page.goto(url(world))
    page.get_by_role("heading", name="Cópia dos dados da empresa").wait_for()
    assert page.get_by_role("navigation", name="Menu da empresa").get_by_role("link", name="Cópia dos dados", exact=True).is_visible()
    link = page.get_by_role("link", name="Baixar a cópia completa")
    assert link.get_attribute("href") == url(world, tail="/baixar")
    response = page.request.get(url(world, tail="/baixar"))
    assert response.headers["content-type"].startswith("application/x-ndjson")
    assert "no-store" in response.headers["cache-control"]
    assert response.headers["content-disposition"].startswith(f'attachment; filename="bortys-copia-{tenant}-')
    rows = lines(response)
    assert rows[0]["type"] == "manifest" and rows[0]["format"] == "bortys-export/1" and rows[0]["tenant"]["id"] == tenant
    end = rows[-1]
    assert end["type"] == "end" and end["complete"] is True and end["sections"] == len(rows[0]["sections"])
    assert end["snapshot_consistent"] is True and end["changed_sections"] == [] and end["mismatches"] == 0
    assert not [r for r in rows if r["type"] == "error"]
    # cada seção fecha com a contagem do plano
    closes = {r["section"]: r for r in rows if r["type"] == "section_end"}
    assert set(closes) == {s["section"] for s in rows[0]["sections"]}
    assert all(c["matches"] and c["consistent"] for c in closes.values()), [c for c in closes.values() if not (c["matches"] and c["consistent"])]
    customers = [r["row"] for r in rows if r["type"] == "row" and r["section"] == "customers"]
    assert mine in {c["id"] for c in customers} and theirs not in {c["id"] for c in customers}
    assert {str(r["row"]["tenant_id"]) for r in rows if r["type"] == "row" and "tenant_id" in r["row"]} == {tenant}
    assert not [r for r in rows if r["type"] == "row" and "token_hash" in r["row"]]
    assert "Cliente de outra empresa" not in response.text()
    # a retirada ficou registrada
    log = backend.sql("select count(*) from public.audit_events where tenant_id = %s and action in ('company_export_plan', 'company_export_section')", [tenant])
    assert log[0][0] > 1


def test_outsiders_and_members_get_a_404_and_no_data(backend, world, page):
    signed_in(page, world, "dono-b")
    assert page.goto(url(world, "a")).status == 404
    assert page.request.get(url(world, "a", "/baixar")).status == 404
    assert page.request.get(f"/empresas/{uuid.uuid4()}/exportar/baixar").status == 404
    assert page.request.get("/empresas/nao-e-uuid/exportar/baixar").status == 404


def test_a_member_who_is_not_the_owner_gets_nothing(backend, world, page):
    try:  # a convidada pode já ter aceitado em outro teste desta sessão
        backend.sql("select public.accept_invitation(%s)", [world["accounts"]["a"]["id"]], user=world["ids"]["convidada"])
    except psycopg.Error:
        pass
    signed_in(page, world, "convidada")
    assert page.goto(url(world)).status == 404
    assert page.request.get(url(world, tail="/baixar")).status == 404
    page.goto(f"/empresas/{world['accounts']['a']['id']}")
    assert page.get_by_role("navigation", name="Menu da empresa").get_by_role("link", name="Cópia dos dados", exact=True).count() == 0


def test_the_download_requires_a_session(backend, world, page):
    response = page.request.get(url(world, tail="/baixar"), max_redirects=0)
    assert response.status in (302, 303, 307)
    assert "/login" in response.headers["location"]
