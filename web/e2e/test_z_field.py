"""Atendimento em campo, de ponta a ponta: recurso da empresa, agenda, resposta do cliente, chegada, desfecho, orientação e pendência.

O nome do arquivo o põe por último: ele deixa clientes na empresa de teste, e outros testes contam os cadastros."""
import uuid
from datetime import datetime, timedelta, timezone

from test_access import newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import path, press, register
from test_team_panels import entitle
from test_z_channel import enable_channel


def in_hours(hours):
    return (datetime.now(timezone(timedelta(hours=-3))) + timedelta(hours=hours)).strftime("%Y-%m-%dT%H:%M")


def test_field_visit_from_scheduling_to_the_customer_confirming_the_guidance(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    company = world["accounts"]["a"]["id"]
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'scheduling'")
    entitle(backend, world, "a", {"key": "scheduling"})
    backend.sql("select public.set_tenant_module(%s, 'scheduling', true)", [company], user=world["ids"]["dona-a"])
    marker = uuid.uuid4().hex[:6]
    email = newcomer("cliente")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    register(owner, world, f"Paciente {marker}", "11 98888-7777", f"paciente{marker}@exemplo.test")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Paciente {marker}"])[0]
    membership, = backend.sql("select id from public.memberships where tenant_id = %s and user_id = %s", [company, world["ids"]["dona-a"]])[0]

    # o recurso é avulso: sem a decisão da Bortys a empresa não agenda
    owner.goto(path(world, "a", str(customer)))
    assert owner.get_by_role("region", name="Visitas em campo").count() == 0
    backend.sql("select public.platform_set_tenant_feature(%s, 'scheduling.field_visits', true, null, 'preparo do teste')", [company],
                user=world["ids"]["plataforma"], aal="aal2")

    section_name = "Visitas em campo"
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name=section_name)
    form = section.locator("form", has=owner.get_by_role("button", name="Agendar visita"))
    form.get_by_label("Profissional").select_option(str(membership))
    form.get_by_label("Data e hora (horário de Brasília)").fill(in_hours(2))
    form.get_by_label("Endereço ou referência (opcional)").fill("Rua das Flores, 10")
    press(owner, form.get_by_role("button", name="Agendar visita"))
    owner.get_by_text("Visita agendada.").wait_for()
    assert "Rua das Flores, 10" in owner.get_by_role("region", name=section_name).inner_text()

    # o cliente vincula o canal, vê a visita e responde
    owner.goto(path(world, "a", str(customer)))
    channel = owner.get_by_role("region", name="Canal do cliente")
    channel.get_by_label("E-mail do cliente").fill(email)
    press(owner, channel.get_by_role("button", name="Criar convite do canal"))
    link = owner.get_by_label("Link do convite").input_value()
    signed_in(client, world, email)
    client.goto(link)
    client.get_by_role("button", name="Criar vínculo").click()
    client.get_by_role("button", name="Sim, sou eu: vincular").click()
    client.get_by_text("Vínculo criado.").wait_for()
    client.get_by_role("status").get_by_role("link", name="Abrir meu canal").click()
    client.wait_for_url("**/canal/*")
    visits = client.get_by_role("region", name="Visitas")
    visits.get_by_label("Você estará no local?").select_option("present")
    press(client, visits.get_by_role("button", name="Responder"))
    client.get_by_text("Obrigado. A equipe viu a sua resposta sobre a visita.").wait_for()
    assert "Estarei no local" in client.get_by_role("region", name="Visitas").inner_text()

    # a equipe registra a chegada e encerra com orientação
    owner.goto(path(world, "a", str(customer)))
    assert "Estarei no local" in owner.get_by_role("region", name=section_name).inner_text()
    press(owner, owner.get_by_role("region", name=section_name).get_by_role("button", name="Registrar chegada"))
    owner.get_by_text("Chegada registrada.").wait_for()
    finish = owner.get_by_role("region", name=section_name).locator("form", has=owner.get_by_role("button", name="Encerrar visita"))
    finish.get_by_label("Desfecho").select_option("done")
    finish.get_by_label("Orientação para o cliente (só no atendimento realizado)").fill("Não molhar o curativo")
    press(owner, finish.get_by_role("button", name="Encerrar visita"))
    owner.get_by_text("Visita encerrada.").wait_for()
    assert "o cliente ainda não confirmou" in owner.get_by_role("region", name=section_name).inner_text()

    client.reload()
    assert "Não molhar o curativo" in client.get_by_role("region", name="Visitas").inner_text()
    press(client, client.get_by_role("button", name="Entendi a orientação"))
    client.get_by_text("Obrigado. A empresa viu que você entendeu.").wait_for()
    owner.reload()
    assert "o cliente confirmou" in owner.get_by_role("region", name=section_name).inner_text()
    state, = backend.sql("select status || ':' || outcome from public.field_visits where customer_id = %s", [customer])[0]
    assert state == "finished:done"

    # se a Bortys desliga o recurso, o histórico continua visível mas não se agenda mais
    backend.sql("select public.platform_set_tenant_feature(%s, 'scheduling.field_visits', false, null, 'fim do teste')", [company],
                user=world["ids"]["plataforma"], aal="aal2")
    owner.goto(path(world, "a", str(customer)))
    assert owner.get_by_role("region", name=section_name).count() == 1
    assert owner.get_by_role("button", name="Agendar visita").count() == 0
    for page in (owner, client):
        assert page.problems == []


def test_a_missed_visit_opens_a_followup_that_the_team_resolves(open_page, backend, world):
    enable_channel(backend, world)
    company = world["accounts"]["a"]["id"]
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'scheduling'")
    entitle(backend, world, "a", {"key": "scheduling"})
    backend.sql("select public.set_tenant_module(%s, 'scheduling', true)", [company], user=world["ids"]["dona-a"])
    backend.sql("select public.platform_set_tenant_feature(%s, 'scheduling.field_visits', true, null, 'preparo do teste')", [company],
                user=world["ids"]["plataforma"], aal="aal2")
    marker = uuid.uuid4().hex[:6]
    owner = open_page()
    signed_in(owner, world, "dona-a")
    register(owner, world, f"Ausente {marker}", "", "")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Ausente {marker}"])[0]
    membership, = backend.sql("select id from public.memberships where tenant_id = %s and user_id = %s", [company, world["ids"]["dona-a"]])[0]
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Visitas em campo")
    form = section.locator("form", has=owner.get_by_role("button", name="Agendar visita"))
    form.get_by_label("Profissional").select_option(str(membership))
    form.get_by_label("Data e hora (horário de Brasília)").fill(in_hours(3))
    press(owner, form.get_by_role("button", name="Agendar visita"))
    owner.get_by_text("Visita agendada.").wait_for()
    finish = owner.get_by_role("region", name="Visitas em campo").locator("form", has=owner.get_by_role("button", name="Encerrar visita"))
    finish.get_by_label("Desfecho").select_option("absent")
    finish.get_by_label("Observação (opcional)").fill("Ninguém atendeu")
    press(owner, finish.get_by_role("button", name="Encerrar visita"))
    owner.get_by_text("Visita encerrada.").wait_for()

    owner.goto(f"/empresas/{company}/campo")
    assert "Cliente ausente" in owner.get_by_role("region", name="Pendências de visita").inner_text()
    owner.goto(path(world, "a", str(customer)))
    resolve = owner.get_by_role("region", name="Visitas em campo").locator("form", has=owner.get_by_role("button", name="Marcar retorno como feito"))
    resolve.get_by_label("Como o retorno foi resolvido (opcional)").fill("Reagendado por telefone")
    press(owner, resolve.get_by_role("button", name="Marcar retorno como feito"))
    owner.get_by_text("Pendência da visita resolvida.").wait_for()
    owner.goto(f"/empresas/{company}/campo")
    assert "Nenhuma visita aguarda retorno." in owner.get_by_role("region", name="Pendências de visita").inner_text()
    assert owner.problems == []
