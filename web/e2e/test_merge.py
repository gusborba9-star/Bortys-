"""Unir cadastros duplicados, de ponta a ponta: aparece como par provável, une sem perder histórico e desfaz."""
import uuid

from test_app import signed_in
from test_access import home, open_page  # noqa: F401
from test_customers import path, prepare, press, register


def test_find_merge_and_undo(open_page, backend, world):
    prepare(backend, world)
    marker = uuid.uuid4().hex[:6]
    email = f"dup{marker}@exemplo.test"
    page = open_page()
    signed_in(page, world, "dona-a")
    register(page, world, f"Ana {marker}", "11 98888-7777", email)
    page.goto(path(world, "a"))
    register(page, world, f"Ana {marker} B", "11 97777-6666", email.upper())
    survivor, = backend.sql("select id from public.customers where name = %s", [f"Ana {marker}"])[0]
    duplicate, = backend.sql("select id from public.customers where name = %s", [f"Ana {marker} B"])[0]

    page.goto(path(world, "a"))
    page.get_by_role("link", name="Possíveis duplicados: 1").click()
    page.get_by_role("button", name=f"Manter «Ana {marker}» e unir o outro").click()
    page.get_by_text("Cadastros unidos. O histórico dos dois aparece na ficha.").wait_for()
    assert f"Ana {marker} B" in page.get_by_role("region", name="Cadastros unidos").inner_text()
    page.goto(path(world, "a"))
    assert f"Ana {marker} B" not in page.get_by_role("list").first.inner_text()

    page.goto(path(world, "a", str(duplicate)))
    page.get_by_text("Este cadastro foi unido a outro e está guardado.").wait_for()
    press(page, page.get_by_role("button", name="Desfazer a união"))
    page.get_by_text("União desfeita.").wait_for()
    assert backend.sql("select merged_into from public.customers where id = %s", [duplicate])[0][0] is None
    assert page.problems == []


def test_a_person_without_the_permission_does_not_see_duplicates(open_page, backend, world):
    prepare(backend, world)
    page = open_page()
    signed_in(page, world, "suspensa")
    assert page.goto(path(world, "a") + "/duplicados").status == 404
