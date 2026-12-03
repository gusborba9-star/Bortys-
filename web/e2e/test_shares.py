"""Compartilhar a ficha com alguém de fora, de ponta a ponta: só o escolhido, só até revogar, e nada além."""
import uuid

from test_access import home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import SAVED, path, prepare, press, register


def test_share_open_and_revoke(open_page, backend, world, newcomer):
    prepare(backend, world)
    marker = uuid.uuid4().hex[:6]
    email = newcomer("externo")
    owner, guest = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    register(owner, world, f"Cliente {marker}", "11 98888-7777", f"cliente{marker}@exemplo.test")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Cliente {marker}"])[0]
    unit, = backend.sql("select id from public.units where tenant_id = %s limit 1", [world["accounts"]["a"]["id"]])[0]
    backend.sql("insert into public.service_requests (tenant_id, unit_id, customer_id, summary) values (%s, %s, %s, %s)",
                [world["accounts"]["a"]["id"], unit, customer, f"Parecer {marker}"])
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Compartilhar com alguém de fora")
    section.get_by_label("E-mail da pessoa").fill(email)
    section.get_by_label("Pedidos").check()
    press(owner, section.get_by_role("button", name="Compartilhar"))
    owner.get_by_text("Compartilhamento criado.").wait_for()
    assert email in owner.get_by_role("region", name="Compartilhar com alguém de fora").inner_text()

    signed_in(guest, world, email)
    assert "Compartilhados comigo" in home(guest)
    guest.get_by_role("link", name="Compartilhados comigo").click()
    guest.get_by_role("link", name="Abrir ficha").click()
    guest.wait_for_url("**/compartilhados/*")
    guest.get_by_role("heading", name=f"Cliente {marker}").wait_for()
    text = guest.locator("main").inner_text()
    assert f"Parecer {marker}" in text
    for secret in (f"cliente{marker}@exemplo.test", "98888-7777"):
        assert secret not in text and secret not in guest.content()
    shared_url = guest.url
    # a ficha de verdade continua fechada para quem recebeu
    assert guest.goto(path(world, "a", str(customer))).status == 404

    # a empresa vê a abertura e revoga
    owner.goto(path(world, "a", str(customer)))
    assert "1 aberturas" in owner.get_by_role("region", name="Compartilhar com alguém de fora").inner_text()
    press(owner, owner.get_by_role("button", name="Revogar"))
    owner.get_by_text("Compartilhamento revogado.").wait_for()
    assert guest.goto(shared_url).status == 404
    assert "Compartilhados comigo" not in home(guest)
    for page in (owner, guest):
        assert page.problems == []


def test_a_person_without_the_permission_does_not_see_the_share_section(open_page, backend, world, newcomer):
    prepare(backend, world)
    page = open_page()
    signed_in(page, world, "suspensa")
    assert page.goto(path(world, "a")).status in (200, 404)
    assert "Compartilhar com alguém de fora" not in page.content()
