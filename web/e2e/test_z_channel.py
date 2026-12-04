"""Canal do cliente, de ponta a ponta: convite preso ao e-mail, mensagem que vira tarefa, consentimento e saída.

O nome do arquivo o põe por último: ele deixa clientes e tarefas na empresa de teste, e outros testes contam os cadastros."""
import uuid

from test_access import home, newcomer, open_page  # noqa: F401
from test_app import signed_in
from test_customers import path, prepare, press, register
from test_team_panels import entitle


def enable_channel(backend, world):
    prepare(backend, world)
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = 'channel'")
    entitle(backend, world, "a", {"key": "channel"})
    backend.sql("select public.set_tenant_module(%s, 'channel', true)", [world["accounts"]["a"]["id"]],
                user=world["ids"]["dona-a"])
    # empresa de saúde: o canal funciona sem consentimento (a tela de consentimento das outras vem na etapa web da J1)
    backend.sql("update public.tenants set care_sector = 'health' where id = %s", [world["accounts"]["a"]["id"]])


def test_invite_link_report_task_consent_and_leave(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    email = newcomer("cliente")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    register(owner, world, f"Paciente {marker}", "11 98888-7777", f"paciente{marker}@exemplo.test")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Paciente {marker}"])[0]
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Canal do cliente")
    section.get_by_label("E-mail do cliente").fill(email)
    press(owner, section.get_by_role("button", name="Criar convite do canal"))
    link = owner.get_by_label("Link do convite").input_value()
    assert "/canal#" in link

    signed_in(client, world, email)
    client.goto(link)
    client.get_by_role("button", name="Criar vínculo").click()
    client.get_by_text("Você é Paciente").wait_for()
    client.get_by_role("button", name="Sim, sou eu: vincular").click()
    client.get_by_text("Vínculo criado.").wait_for()
    client.get_by_role("status").get_by_role("link", name="Abrir meu canal").click()
    client.wait_for_url("**/canal/*")
    channel_url = client.url.split("?")[0]
    client.get_by_label("Mensagem").fill(f"Estou melhor {marker}")
    press(client, client.get_by_role("button", name="Enviar à empresa"))
    client.get_by_text("Mensagem enviada.").wait_for()
    assert f"Estou melhor {marker}" in client.locator("main").inner_text()
    # a ficha de verdade continua fechada para o cliente
    assert client.goto(path(world, "a", str(customer))).status == 404

    owner.goto(path(world, "a", str(customer)))
    text = owner.get_by_role("region", name="Canal do cliente").inner_text()
    assert f"Estou melhor {marker}" in text and "retorno até" in text and "ativo desde" in text
    queue, = backend.sql("select count(*) from public.care_tasks where customer_id = %s and status = 'open'", [customer])[0]
    assert queue == 1

    client.goto(channel_url)
    client.get_by_role("button", name="Permitir").first.click()
    client.get_by_text("Permissão salva.").wait_for()
    assert "permitido" in client.get_by_role("region", name="O que a empresa pode fazer").inner_text()
    press(client, client.get_by_role("button", name="Encerrar meu vínculo com esta empresa"))
    client.get_by_text("Vínculo encerrado.").wait_for()
    assert "Meu canal com a empresa" not in home(client)
    for page in (owner, client):
        assert page.problems == []


def test_someone_else_cannot_use_the_invitation(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    intended, other = newcomer("certo"), newcomer("errado")
    owner, stranger = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    register(owner, world, f"Cliente {marker}", "", "")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Cliente {marker}"])[0]
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Canal do cliente")
    section.get_by_label("E-mail do cliente").fill(intended)
    press(owner, section.get_by_role("button", name="Criar convite do canal"))
    link = owner.get_by_label("Link do convite").input_value()
    signed_in(stranger, world, other)
    stranger.goto(link)
    stranger.get_by_role("button", name="Criar vínculo").click()
    stranger.get_by_text("Esse convite não vale").wait_for()
    assert "Vínculo criado." not in stranger.content()
    # vínculo que não existe e vínculo de outro respondem igual
    assert stranger.goto(f"/canal/{uuid.uuid4()}").status == 404
    assert stranger.problems == []


def test_a_person_without_the_permission_does_not_see_the_channel_section(open_page, backend, world):
    enable_channel(backend, world)
    page = open_page()
    signed_in(page, world, "suspensa")
    assert page.goto(path(world, "a")).status in (200, 404)
    assert "Canal do cliente" not in page.content()


def test_counter_qr_links_the_patient_after_confirming_the_name(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    email = newcomer("balcao")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    register(owner, world, f"Paciente {marker}", "", "")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Paciente {marker}"])[0]
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Canal do cliente")
    press(owner, section.get_by_role("button", name="Gerar QR Code do atendimento"))
    owner.get_by_role("img", name="QR Code do convite").wait_for()
    link = owner.get_by_label("Link do QR").input_value()
    assert "/canal#" in link
    signed_in(client, world, email)
    client.goto(link)
    client.get_by_role("button", name="Criar vínculo").click()
    client.get_by_text(f"Você é Paciente").wait_for()
    client.get_by_role("button", name="Sim, sou eu: vincular").click()
    client.get_by_text("Vínculo criado.").wait_for()
    client.get_by_role("status").get_by_role("link", name="Abrir meu canal").click()
    client.wait_for_url("**/canal/*")
    body = client.locator("main").inner_text()
    assert "não serve para urgência" in body and "Quem consultou minha ficha" in body and "Compartilhamentos ativos" in body
    owner.goto(path(world, "a", str(customer)))
    text = owner.get_by_role("region", name="Canal do cliente").inner_text()
    assert "QR do atendimento" in text and email in text and "ativo desde" in text
    # o QR vale uma vez: o mesmo link não vincula outra pessoa
    other, third = newcomer("curioso"), open_page()
    signed_in(third, world, other)
    third.goto(link)
    third.get_by_role("button", name="Criar vínculo").click()
    third.get_by_text("Esse convite não vale").wait_for()
    for page in (owner, client, third):
        assert page.problems == []


def test_front_desk_qr_request_is_approved_by_the_team(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    email = newcomer("recepcao")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    owner.goto(f"/empresas/{world['accounts']['a']['id']}/canal")
    owner.get_by_label("Nome do QR (ex.: Recepção)").fill(f"Recepção {marker}")
    press(owner, owner.get_by_role("button", name="Criar QR"))
    owner.get_by_text("QR criado.").wait_for()
    owner.get_by_role("img", name=f"QR Code de Recepção {marker}").wait_for()
    code, = backend.sql("select code from public.channel_entries where label = %s", [f"Recepção {marker}"])[0]

    signed_in(client, world, email)
    client.goto(f"/canal/entrada#{code}")
    client.get_by_role("button", name="Continuar").click()
    client.get_by_label("Seu nome").fill(f"Visitante {marker}")
    press(client, client.get_by_role("button", name="Enviar pedido"))
    client.get_by_text("Pedido enviado.").wait_for()
    # sem aprovação não há acesso à ficha nem vínculo
    pending, = backend.sql("select count(*) from public.channel_requests where name = %s and status = 'pending'", [f"Visitante {marker}"])[0]
    assert pending == 1

    owner.goto(f"/empresas/{world['accounts']['a']['id']}/canal")
    item = owner.get_by_role("listitem").filter(has_text=f"Visitante {marker}")
    press(owner, item.get_by_role("button", name="Aprovar"))
    owner.get_by_text("Vínculo criado.").wait_for()
    client.goto("/canal")
    client.get_by_role("link", name="Abrir meu canal").first.wait_for()
    for page in (owner, client):
        assert page.problems == []


def test_front_desk_qr_with_an_unknown_code_answers_the_same(open_page, backend, world, newcomer):
    page = open_page()
    signed_in(page, world, newcomer("sem-qr"))
    page.goto(f"/canal/entrada#{'0' * 32}")
    page.get_by_role("button", name="Continuar").click()
    page.get_by_text("Esse QR não vale mais").wait_for()
    assert page.problems == []


def test_team_reply_closes_the_task_and_the_patient_reads_it(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    email = newcomer("conversa")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    register(owner, world, f"Paciente {marker}", "", "")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Paciente {marker}"])[0]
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
    channel_url = client.url.split("?")[0]
    client.get_by_label("Mensagem").fill(f"Posso ir amanhã {marker}?")
    press(client, client.get_by_role("button", name="Enviar à empresa"))
    client.get_by_text("Mensagem enviada.").wait_for()

    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Canal do cliente")
    section.get_by_label("Responder ao cliente").fill(f"Pode sim {marker}")
    press(owner, section.get_by_role("button", name="Enviar resposta"))
    owner.get_by_text("Resposta enviada ao cliente.").wait_for()
    text = owner.get_by_role("region", name="Canal do cliente").inner_text()
    assert f"Pode sim {marker}" in text and "ainda não lida" in text
    queue, = backend.sql("select count(*) from public.care_tasks where customer_id = %s and status = 'open'", [customer])[0]
    assert queue == 0

    client.goto("/canal")
    assert "nova" in client.locator("main").inner_text()
    client.goto(channel_url)
    thread = client.get_by_role("region", name="Conversa com a empresa")
    assert f"Pode sim {marker}" in thread.inner_text()
    for _ in range(20):
        read, = backend.sql("select count(*) from public.channel_replies where customer_id = %s and read_at is not null", [customer])[0]
        if read:
            break
        client.wait_for_timeout(250)
    assert read == 1
    owner.goto(path(world, "a", str(customer)))
    assert "lida pelo cliente" in owner.get_by_role("region", name="Canal do cliente").inner_text()
    for page in (owner, client):
        assert page.problems == []


def link_patient(owner, client, backend, world, email, marker):
    register(owner, world, f"Paciente {marker}", "", "")
    customer, = backend.sql("select id from public.customers where name = %s", [f"Paciente {marker}"])[0]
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


def test_deadline_queue_hold_and_guidance_confirmation(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    marker = uuid.uuid4().hex[:6]
    email = newcomer("prazo")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    # a empresa define o prazo e os avisos
    owner.goto(f"/empresas/{world['accounts']['a']['id']}/canal")
    owner.get_by_label("Prazo da primeira resposta").select_option("8")
    owner.get_by_label("Horário de atendimento (opcional)").fill(f"Seg a sex {marker}")
    owner.get_by_label("Aviso de urgência da empresa (opcional)").fill(f"Emergência: ligue 192 {marker}")
    press(owner, owner.get_by_role("button", name="Salvar", exact=True))
    owner.get_by_text("Prazo e avisos do canal salvos.").wait_for()
    customer, channel_url = link_patient(owner, client, backend, world, email, marker)

    # o paciente vê o aviso, o horário e o prazo
    text = client.locator("main").inner_text()
    assert f"Emergência: ligue 192 {marker}" in text and f"Seg a sex {marker}" in text and "até 8 h" in text
    client.get_by_label("Mensagem").fill(f"Preciso de ajuda {marker}")
    press(client, client.get_by_role("button", name="Enviar à empresa"))
    client.get_by_text("Mensagem enviada.").wait_for()
    assert "A empresa responde até" in client.get_by_role("region", name="Prazo de resposta").inner_text()

    # a equipe vê a conversa na fila, ordenada pelo prazo
    owner.goto(f"/empresas/{world['accounts']['a']['id']}/canal/fila")
    item = owner.locator("li.card", has_text=f"Paciente {marker}")
    assert "No prazo" in item.inner_text() and "1 mensagem(ns) sem resposta" in item.inner_text()
    # silenciar só cala o aviso; a conversa continua na fila
    press(owner, item.get_by_role("button", name="Silenciar para mim"))
    owner.get_by_text("Conversa silenciada só para você.").wait_for()
    item = owner.locator("li.card", has_text=f"Paciente {marker}")
    assert "silenciada para você" in item.inner_text()
    # pausar o prazo exige motivo; o paciente não vê o motivo interno
    item.get_by_label("Pausar o prazo: motivo").select_option("awaiting_exam")
    press(owner, item.get_by_role("button", name="Pausar"))
    owner.get_by_text("Prazo pausado.").wait_for()
    item = owner.locator("li.card", has_text=f"Paciente {marker}")
    assert "Prazo pausado" in item.inner_text() and "Aguardando exame ou documento" in item.inner_text()
    client.goto(channel_url)
    sla_text = client.get_by_role("region", name="Prazo de resposta").inner_text()
    assert "acompanhando a sua mensagem" in sla_text and "exame" not in sla_text.lower()
    press(owner, item.get_by_role("button", name="Retomar o prazo"))
    owner.get_by_text("Prazo retomado.").wait_for()

    # atrasar: o aviso volta mesmo silenciado, e o paciente vê que passou do prazo
    backend.sql("update public.customer_reports set created_at = now() - interval '9 hours' where customer_id = %s", [customer])
    owner.goto(f"/empresas/{world['accounts']['a']['id']}/canal/fila")
    assert "Atrasada" in owner.locator("li.card", has_text=f"Paciente {marker}").inner_text()
    client.goto(channel_url)
    assert "passando do prazo" in client.get_by_role("region", name="Prazo de resposta").inner_text()

    # a equipe manda uma orientação; o paciente confirma e a equipe vê a confirmação
    owner.goto(path(world, "a", str(customer)))
    section = owner.get_by_role("region", name="Canal do cliente")
    section.locator('select[name="kind"]').select_option("guidance")
    section.get_by_label("Responder ao cliente").fill(f"Tome com água {marker}")
    press(owner, section.get_by_role("button", name="Enviar resposta"))
    owner.get_by_text("Resposta enviada ao cliente.").wait_for()
    assert "aguardando confirmação do cliente" in owner.get_by_role("region", name="Canal do cliente").inner_text()
    client.goto(channel_url)
    thread = client.get_by_role("region", name="Conversa com a empresa")
    assert f"Tome com água {marker}" in thread.inner_text()
    press(client, thread.get_by_role("button", name="Entendi a orientação"))
    client.get_by_text("Obrigado.").wait_for()
    assert "Você confirmou em" in client.get_by_role("region", name="Conversa com a empresa").inner_text()
    owner.goto(path(world, "a", str(customer)))
    assert "entendimento confirmado" in owner.get_by_role("region", name="Canal do cliente").inner_text()
    owner.goto(f"/empresas/{world['accounts']['a']['id']}/canal/fila")
    assert owner.locator("li.card", has_text=f"Paciente {marker}").count() == 0
    for page in (owner, client):
        assert page.problems == []


def test_queue_and_policy_are_closed_to_people_without_the_permission(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    account = world["accounts"]["a"]["id"]
    # uma pessoa de fora da empresa não vê nada
    outsider = open_page()
    signed_in(outsider, world, "dono-b")
    assert outsider.goto(f"/empresas/{account}/canal/fila").status == 404
    assert outsider.goto(f"/empresas/{account}/canal").status == 404
    # e quem é da empresa, mas sem permissão de acompanhar ou de gerir o canal, também não
    email = newcomer("semperm")
    user = world["ids"][email]
    backend.sql("select public.invite_member(%s, %s)", [account, user], user=world["ids"]["dona-a"])
    backend.sql("select public.accept_invitation(%s)", [account], user=user)
    member = open_page()
    signed_in(member, world, email)
    assert member.goto(f"/empresas/{account}/canal/fila").status == 404
    assert member.goto(f"/empresas/{account}/canal").status == 404
    assert member.goto(f"/empresas/{account}/canal/sentinela").status == 404


def test_sentinel_signal_checkin_answer_and_decision(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    account = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:6]
    email = newcomer("sentinela")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    customer, channel_url = link_patient(owner, client, backend, world, email, marker)
    # a empresa ajusta as regras
    owner.goto(f"/empresas/{account}/canal")
    owner.get_by_label("Dias sem retorno para avisar").select_option("30")
    owner.get_by_label("Dias de espera por uma resposta").select_option("1")
    press(owner, owner.get_by_role("button", name="Salvar regras"))
    owner.get_by_text("Regras da sentinela salvas.").wait_for()
    # cliente em dia: sem sinal
    owner.goto(f"/empresas/{account}/canal/sentinela")
    assert owner.locator("li.card", has_text=f"Paciente {marker}").count() == 0
    # some há 100 dias: aparece o sinal com a regra explicada
    backend.sql("alter table public.customers disable trigger a_immutable")
    backend.sql("update public.customers set created_at = now() - interval '100 days' where id = %s", [customer])
    backend.sql("alter table public.customers enable trigger a_immutable")
    backend.sql("update public.customer_reports set created_at = now() - interval '100 days' where customer_id = %s", [customer])
    owner.goto(f"/empresas/{account}/canal/sentinela")
    item = owner.locator("li.card", has_text=f"Paciente {marker}")
    assert "Sem retorno" in item.inner_text() and "parado há" in item.inner_text()
    assert "Não há tarefa aberta nem atividade" in item.inner_text()
    # a equipe manda um check-in; o paciente responde que precisa de ajuda e isso entra na fila do canal
    item.get_by_label("Pergunta curta (opcional)").fill(f"Tudo bem por aí? {marker}")
    press(owner, item.get_by_role("button", name="Enviar check-in"))
    owner.get_by_text("Check-in enviado.").wait_for()
    client.goto(channel_url)
    questions = client.get_by_role("region", name="Perguntas da empresa")
    assert f"Tudo bem por aí? {marker}" in questions.inner_text()
    questions.get_by_label("Sua resposta").select_option("help")
    questions.get_by_label("Quer acrescentar algo? (opcional)").fill(f"Estou com dúvida {marker}")
    press(client, questions.get_by_role("button", name="Responder"))
    client.get_by_text("A empresa recebeu sua resposta.").wait_for()
    assert client.get_by_role("region", name="Perguntas da empresa").count() == 0
    owner.goto(f"/empresas/{account}/canal/fila")
    assert owner.locator("li.card", has_text=f"Paciente {marker}").count() == 1
    owner.goto(path(world, "a", str(customer)))
    assert "Preciso falar com a equipe" in owner.get_by_role("region", name="Canal do cliente").inner_text()
    # a atividade do paciente encerra o sinal de retorno
    owner.goto(f"/empresas/{account}/canal/sentinela")
    assert owner.locator("li.card", has_text=f"Paciente {marker}").count() == 0
    for page in (owner, client):
        assert page.problems == []


def test_sentinel_decision_postpones_and_the_page_is_closed_to_outsiders(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    account = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:6]
    email = newcomer("sentdec")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    customer, _ = link_patient(owner, client, backend, world, email, marker)
    backend.sql("alter table public.customers disable trigger a_immutable")
    backend.sql("update public.customers set created_at = now() - interval '200 days' where id = %s", [customer])
    backend.sql("alter table public.customers enable trigger a_immutable")
    owner.goto(f"/empresas/{account}/canal/sentinela")
    item = owner.locator("li.card", has_text=f"Paciente {marker}")
    item.get_by_label("O que você decidiu").select_option("not_needed")
    press(owner, item.get_by_role("button", name="Registrar decisão"))
    owner.get_by_text("Decisão registrada.").wait_for()
    assert owner.locator("li.card", has_text=f"Paciente {marker}").count() == 0
    # quando o adiamento vence sem solução, o aviso volta
    backend.sql("update public.sentinel_decisions set decided_at = now() - interval '100 days', until_at = now() - interval '10 days'")
    owner.goto(f"/empresas/{account}/canal/sentinela")
    assert owner.locator("li.card", has_text=f"Paciente {marker}").count() == 1
    outsider = open_page()
    signed_in(outsider, world, "dono-b")
    assert outsider.goto(f"/empresas/{account}/canal/sentinela").status == 404
    assert owner.problems == []


def test_closure_notice_reaches_the_patient_and_completes_only_after_the_date(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    account = world["accounts"]["a"]["id"]
    marker = uuid.uuid4().hex[:6]
    email = newcomer("encerra")
    owner, client = open_page(), open_page()
    signed_in(owner, world, "dona-a")
    customer, channel_url = link_patient(owner, client, backend, world, email, marker)
    owner.goto(path(world, "a", str(customer)))
    owner.get_by_label("Motivo").select_option("company_closing")
    owner.get_by_label("Dias de aviso").select_option("30")
    owner.get_by_label("Como a pessoa continua o cuidado").fill(f"Procure a unidade central {marker}")
    press(owner, owner.get_by_role("button", name="Anunciar encerramento"))
    owner.get_by_text("Encerramento anunciado.").wait_for()
    # o paciente lê o aviso e o caminho para continuar
    client.goto(channel_url)
    notice = client.get_by_role("status", name="Aviso de encerramento")
    assert f"Procure a unidade central {marker}" in notice.inner_text()
    # antes da data não dá para concluir
    owner.goto(path(world, "a", str(customer)))
    assert owner.get_by_role("button", name="Concluir o encerramento").count() == 0
    # aviso vencido: aparece na sentinela e agora conclui
    backend.sql("update public.care_closures set announced_at = now() - interval '40 days', notice_until = now() - interval '10 days'")
    owner.goto(f"/empresas/{account}/canal/sentinela")
    assert f"Paciente {marker}" in owner.get_by_role("region", name="Encerramentos com aviso vencido").inner_text()
    owner.goto(path(world, "a", str(customer)))
    press(owner, owner.get_by_role("button", name="Concluir o encerramento"))
    owner.get_by_text("Vínculo encerrado.").wait_for()
    assert backend.sql("select status from public.care_closures")[0][0] == "completed"
    for page in (owner, client):
        assert page.problems == []


def test_indicators_page_shows_the_window_and_is_closed_to_outsiders(open_page, backend, world, newcomer):
    enable_channel(backend, world)
    account = world["accounts"]["a"]["id"]
    owner = open_page()
    signed_in(owner, world, "dona-a")
    owner.goto(f"/empresas/{account}/canal/indicadores")
    assert "Mensagens recebidas" in owner.inner_text("main")
    owner.goto(f"/empresas/{account}/canal/indicadores?dias=7")
    assert "7 dias" in owner.inner_text("main")
    owner.goto(f"/empresas/{account}/canal/indicadores?dias=9999")
    assert "30 dias" in owner.inner_text("main")
    outsider = open_page()
    signed_in(outsider, world, "dono-b")
    assert outsider.goto(f"/empresas/{account}/canal/indicadores").status == 404
    # quem é da empresa mas não acompanha nem gere o canal também não vê os números
    email = newcomer("semperm2")
    user = world["ids"][email]
    backend.sql("select public.invite_member(%s, %s)", [account, user], user=world["ids"]["dona-a"])
    backend.sql("select public.accept_invitation(%s)", [account], user=user)
    member = open_page()
    signed_in(member, world, email)
    assert member.goto(f"/empresas/{account}/canal/indicadores").status == 404
    assert owner.problems == []
