"""Suporte da Bortys: a proprietária libera, vê o uso e revoga; a Bortys só enxerga com a liberação vigente."""
import psycopg
import pytest
from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import press

REASON = "Erro ao enviar os lembretes da agenda"


def page_url(world, key="a"):
    return f"/empresas/{world['accounts'][key]['id']}/suporte"


def diagnostic(backend, world):
    return backend.sql("select public.platform_support_diagnostic(%s)", [world["accounts"]["a"]["id"]],
                       user=world["ids"]["plataforma"], aal="aal2")


def test_the_owner_grants_sees_the_use_and_revokes(backend, world, page):
    tenant = world["accounts"]["a"]["id"]
    plat = world["ids"]["plataforma"]
    signed_in(page, world, "dona-a")
    page.goto(page_url(world))
    page.get_by_role("heading", name="Suporte da Bortys").wait_for()
    assert page.get_by_role("navigation", name="Menu da empresa").get_by_role("link", name="Suporte", exact=True).is_visible()
    # sem liberação, a Bortys não vê nada — mesmo depois de pedir
    with pytest.raises(psycopg.Error):
        diagnostic(backend, world)
    backend.sql("select public.platform_request_support_access(%s, %s)", [tenant, REASON], user=plat, aal="aal2")
    with pytest.raises(psycopg.Error):
        diagnostic(backend, world)
    page.reload()
    section = page.locator("section", has=page.get_by_role("heading", name="Pedido do suporte"))
    assert REASON in section.inner_text()
    press(page, section.get_by_role("button", name="Liberar o diagnóstico"))
    page.get_by_text("Acesso liberado ao suporte pelo prazo escolhido.").wait_for()
    page.get_by_role("heading", name="Acesso liberado", exact=True).wait_for()
    # com a liberação, a Bortys consulta; cada consulta fica visível à proprietária
    out = diagnostic(backend, world)[0][0]
    assert set(out) == {"modules", "members", "units", "customers", "emails_failed", "emails_pending"}
    page.reload()
    page.get_by_text("1 consultas").first.wait_for()
    press(page, page.get_by_role("button", name="Revogar agora"))
    page.get_by_text("Acesso revogado: o suporte não vê mais nada.").wait_for()
    with pytest.raises(psycopg.Error):
        diagnostic(backend, world)
    assert page.get_by_role("button", name="Revogar agora").count() == 0
    page.get_by_text("Revogado").first.wait_for()


def test_the_owner_can_grant_on_her_own_and_decline_a_request(backend, world, page):
    tenant = world["accounts"]["a"]["id"]
    signed_in(page, world, "dona-a")
    page.goto(page_url(world))
    form = page.locator("form", has=page.get_by_role("button", name="Liberar o diagnóstico"))
    form.get_by_label("Motivo").fill(REASON)
    press(page, form.get_by_role("button", name="Liberar o diagnóstico"))
    page.get_by_text("Acesso liberado ao suporte pelo prazo escolhido.").wait_for()
    assert diagnostic(backend, world)
    press(page, page.get_by_role("button", name="Revogar agora"))
    page.get_by_text("Acesso revogado: o suporte não vê mais nada.").wait_for()
    # pedido recusado não libera nada
    backend.sql("select public.platform_request_support_access(%s, %s)", [tenant, REASON], user=world["ids"]["plataforma"], aal="aal2")
    page.reload()
    press(page, page.get_by_role("button", name="Recusar"))
    page.get_by_text("Pedido recusado.").wait_for()
    with pytest.raises(psycopg.Error):
        diagnostic(backend, world)
    expect(page.get_by_role("heading", name="Pedido do suporte")).to_have_count(0)


def test_only_the_owner_of_that_company_opens_the_screen(backend, world, page):
    signed_in(page, world, "dono-b")
    assert page.goto(page_url(world, "a")).status == 404
    assert page.goto(page_url(world, "b")).status == 200


def test_a_member_who_is_not_the_owner_gets_nothing(backend, world, page):
    # aceita o convite: passa a ser da empresa, sem ser a proprietária
    backend.sql("select public.accept_invitation(%s)", [world["accounts"]["a"]["id"]], user=world["ids"]["convidada"])
    signed_in(page, world, "convidada")
    assert page.goto(page_url(world, "a")).status == 404
    page.goto(f"/empresas/{world['accounts']['a']['id']}")
    assert page.get_by_role("navigation", name="Menu da empresa").get_by_role("link", name="Suporte", exact=True).count() == 0
