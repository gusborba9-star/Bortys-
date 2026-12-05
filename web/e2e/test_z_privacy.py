"""Privacidade, de ponta a ponta: pedido do titular, base legal por tipo de empresa, menor com responsável e incidente.

Fica depois do canal (z_): usa o mesmo vínculo de teste e deixa cadastros na empresa."""
import datetime
import uuid

from test_access import home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import path, press, register
from test_z_channel import enable_channel


def linked_patient(owner, client, backend, world, email, name):
    """Cadastra o paciente, cria o convite do canal e vincula a conta `email`. Devolve (cliente, URL do canal)."""
    register(owner, world, name, "", "")
    customer, = backend.sql("select id from public.customers where name = %s", [name])[0]
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Canal do cliente")
    section.get_by_label("E-mail do cliente").fill(email)
    press(owner, section.get_by_role("button", name="Criar convite do canal"))
    link = owner.get_by_label("Link do convite").input_value()
    signed_in(client, world, email)
    client.goto(link)
    client.get_by_role("button", name="Criar vínculo").click()
    client.get_by_role("button", name="Sim, sou eu: vincular").click()
    client.get_by_text("Vínculo criado.").wait_for()
    client.get_by_role("status").get_by_role("link", name="Abrir meu canal").click()
    client.wait_for_url("**/canal/*")
    return customer, client.url.split("?")[0]


def test_patient_request_is_answered_and_the_outcome_reaches_the_patient(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    customer, channel = linked_patient(owner, client, backend, world, newcomer("titular"), f"Titular {marker}")

    client.goto(channel + "/privacidade")
    assert "Responsável legal" not in client.locator("main").inner_text()  # adulto sem data de nascimento: não é dependente
    assert "tutela da saúde" in client.locator("main").inner_text()
    client.get_by_label("O que você quer?").select_option("access")
    press(client, client.get_by_role("button", name="Enviar pedido"))
    client.get_by_text("Pedido registrado.").wait_for()
    # duas vezes o mesmo pedido: aviso próprio, sem erro
    press(client, client.get_by_role("button", name="Enviar pedido"))
    client.get_by_text("Você já tem um pedido igual em análise.").wait_for()

    owner.goto(f"/empresas/{world['accounts']['a']['id']}/privacidade")
    box = owner.get_by_role("region", name="Pedidos dos titulares")
    assert f"Titular {marker}" in box.inner_text()
    form = box.locator("article", has_text=f"Titular {marker}")
    form.get_by_label("Resultado").select_option("refused")
    form.get_by_label("Motivo").select_option("identity_unconfirmed")
    press(owner, form.get_by_role("button", name="Responder pedido"))
    # recusa sem explicação não passa: o formulário exige texto
    assert "Pedido respondido." not in owner.content()
    form = owner.get_by_role("region", name="Pedidos dos titulares").locator("article", has_text=f"Titular {marker}")
    form.get_by_label("Resultado").select_option("done")
    form.get_by_label("Motivo").select_option("answered")
    form.get_by_label("Explicação para o titular").fill("Enviamos por e-mail.")
    press(owner, form.get_by_role("button", name="Responder pedido"))
    owner.get_by_text("Pedido respondido.").wait_for()

    client.goto(channel + "/privacidade")
    mine = client.get_by_role("region", name="Meus pedidos").inner_text()
    assert "Enviamos por e-mail." in mine
    status, = backend.sql("select status from public.data_requests where customer_id = %s", [customer])[0]
    assert status == "done"
    for page in (owner, client):
        assert page.problems == []


def test_a_company_outside_health_needs_the_patient_consent(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    backend.sql("update public.tenants set care_sector = 'other' where id = %s", [world["accounts"]["a"]["id"]])
    marker = uuid.uuid4().hex[:6]
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    _, channel = linked_patient(owner, client, backend, world, newcomer("consente"), f"Consente {marker}")
    client.goto(channel)
    client.get_by_label("Mensagem").fill("Oi")
    press(client, client.get_by_role("button", name="Enviar à empresa"))
    client.get_by_text("conclua a página de privacidade").wait_for()
    client.goto(channel + "/privacidade")
    press(client, client.get_by_role("button", name="Autorizar o uso do canal"))
    client.get_by_text("Escolha salva.").wait_for()
    client.goto(channel)
    client.get_by_label("Mensagem").fill("Agora vai")
    press(client, client.get_by_role("button", name="Enviar à empresa"))
    client.get_by_text("Mensagem enviada.").wait_for()
    backend.sql("update public.tenants set care_sector = 'health' where id = %s", [world["accounts"]["a"]["id"]])
    for page in (owner, client):
        assert page.problems == []


def test_a_minor_needs_the_guardian_declaration_with_the_ip_logged(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    customer, channel = linked_patient(owner, client, backend, world, newcomer("menor"), f"Menor {marker}")
    born = datetime.date.today().replace(year=datetime.date.today().year - 10)
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Menor, curatela e pedidos de dados")
    section.get_by_label("Data de nascimento").fill(born.isoformat())
    press(owner, section.get_by_role("button", name="Guardar data de nascimento"))
    owner.get_by_text("Data de nascimento salva.").wait_for()

    client.goto(channel + "/privacidade")
    form = client.get_by_role("region", name="Responsável legal")
    form.get_by_label("Nome completo do responsável").fill("Maria Souza")
    form.get_by_label("CPF do responsável").fill("529.982.247-25")
    form.get_by_label("Telefone ou e-mail do responsável").fill("11 99999-0000")
    form.get_by_label("Declaro, sob as penas da lei").check()
    # sem um IP válido vindo da hospedagem a declaração não é gravada (aqui o cabeçalho chega estragado)
    client.set_extra_http_headers({"x-forwarded-for": "lixo"})
    press(client, form.get_by_role("button", name="Declarar e liberar o canal"))
    client.get_by_text("Não foi possível concluir.").wait_for()
    assert backend.sql("select count(*) from public.customer_guardians where customer_id = %s", [customer])[0][0] == 0
    client.set_extra_http_headers({"x-forwarded-for": "203.0.113.9"})
    client.goto(channel + "/privacidade")
    form = client.get_by_role("region", name="Responsável legal")
    form.get_by_label("Nome completo do responsável").fill("Maria Souza")
    form.get_by_label("CPF do responsável").fill("529.982.247-25")
    form.get_by_label("Telefone ou e-mail do responsável").fill("11 99999-0000")
    form.get_by_label("Relação com o cadastro").select_option("parent")
    # sem marcar a declaração o navegador nem envia
    form.get_by_role("button", name="Declarar e liberar o canal").click()
    assert backend.sql("select count(*) from public.customer_guardians where customer_id = %s", [customer])[0][0] == 0
    form.get_by_label("Declaro, sob as penas da lei").check()
    press(client, form.get_by_role("button", name="Declarar e liberar o canal"))
    client.get_by_text("Declaração registrada.").wait_for()
    ip, cpf = backend.sql("select host(declared_ip), cpf from public.customer_guardians where customer_id = %s", [customer])[0]
    assert ip == "203.0.113.9" and cpf == "52998224725"
    # o CPF não aparece inteiro para a equipe
    owner.goto(path(world, "a", str(customer)))
    text = owner.get_by_role("region", name="Menor, curatela e pedidos de dados").inner_text()
    assert "Maria Souza" in text and "52998224725" not in text and "529.982.247-25" not in text
    for page in (owner, client):
        assert page.problems == []


def test_privacy_pages_are_closed_to_outsiders(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    page = open_page()
    signed_in(page, world, "dono-b")
    assert page.goto(f"/empresas/{world['accounts']['a']['id']}/privacidade").status == 404
    assert page.goto(f"/canal/{uuid.uuid4()}/privacidade").status == 404
    assert page.goto("/plataforma/incidentes").status == 404
    assert page.goto(f"/empresas/{world['accounts']['a']['id']}/privacidade/exportar/{uuid.uuid4()}").status == 404


def test_a_member_without_the_privacy_permission_sees_no_controls(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    account = world["accounts"]["a"]["id"]
    email = newcomer("semprivacidade")
    user = world["ids"][email]
    backend.sql("select public.invite_member(%s, %s)", [account, user], user=world["ids"]["dona-a"])
    backend.sql("select public.accept_invitation(%s)", [account], user=user)
    member = open_page()
    signed_in(member, world, email)
    assert member.goto(f"/empresas/{account}/privacidade").status == 200
    text = member.locator("main").inner_text()
    assert "Prazos de guarda" in text
    assert "Tipo da empresa" not in text and "Pedidos dos titulares" not in text and "Encarregado de dados" not in text
    assert member.problems == []
