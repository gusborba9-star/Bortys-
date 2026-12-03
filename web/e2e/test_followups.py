"""Acompanhamento depois do atendimento, de ponta a ponta: modelo, plano na ficha, fila e desfecho."""
import uuid

from test_app import signed_in
from test_access import home, open_page  # noqa: F401
from test_customers import path, prepare, press, register


def queue(world, who="a"):
    return f"/empresas/{world['accounts'][who]['id']}/acompanhamento"


def test_template_plan_queue_and_outcome(open_page, backend, world):
    prepare(backend, world)
    marker = uuid.uuid4().hex[:6]
    page = open_page()
    signed_in(page, world, "dona-a")
    register(page, world, f"Paciente {marker}", "11 98888-7777", f"paciente{marker}@exemplo.test")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Paciente {marker}"])[0]

    page.goto(queue(world))
    form = page.get_by_role("region", name="Modelos de acompanhamento")
    form.get_by_label("Nome do modelo").fill(f"Pós {marker}")
    form.get_by_label("O que fazer").first.fill("Ligar para saber como foi")
    press(page, form.get_by_role("button", name="Salvar modelo"))
    page.get_by_text("Salvo.").wait_for()
    assert f"Pós {marker}" in page.locator("main").inner_text()

    page.goto(path(world, "a", str(customer)))
    section = page.get_by_role("region", name="Acompanhamento")
    section.get_by_label("Iniciar um plano").select_option(label=f"Pós {marker}")
    press(page, section.get_by_role("button", name="Iniciar plano"))
    page.get_by_text("Plano de acompanhamento iniciado.").wait_for()
    assert "Ligar para saber como foi" in page.get_by_role("region", name="Acompanhamento").inner_text()

    page.goto(queue(world))
    assert f"Paciente {marker}" in page.locator("main").inner_text()
    press(page, page.get_by_role("button", name="Concluir").first)
    page.get_by_text("Salvo.").wait_for()
    assert f"Paciente {marker}" not in page.get_by_role("region", name="Fila de trabalho").inner_text()
    assert page.problems == []


def test_a_person_without_the_permission_has_no_followup(open_page, backend, world):
    prepare(backend, world)
    page = open_page()
    signed_in(page, world, "suspensa")
    assert page.goto(queue(world)).status == 404
    assert "Compartilhar com alguém de fora" not in page.content()
