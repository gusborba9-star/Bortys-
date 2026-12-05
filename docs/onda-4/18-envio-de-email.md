# Onda 4.1 — envio dos avisos por e-mail

**Estado:** construído e testado com provedor e banco falsos. **Envio real desligado** (`EMAIL_SENDING` não é `on`).

## O que faz
`/api/worker/email` (GET e POST) é chamada pelo agendamento da hospedagem a cada 5 minutos (`web/vercel.json`). Exige `Authorization: Bearer ${CRON_SECRET}` (comparação em tempo constante): 401 sem segredo ou errado, 503 sem `CRON_SECRET`. Com `EMAIL_SENDING` diferente de `on`, responde 200 `{sent:0, disabled:true}` sem tocar na fila. Ligado, reserva até 20 avisos (`worker_claim_emails`), envia por Resend e conclui cada um com a própria concessão (`worker_finish_email`). Erro do provedor 4xx (exceto 408/429) é falha permanente; o resto é repetível, com espera crescente feita pelo banco. Texto genérico: só a etapa, a empresa e link ao painel; HTML escapado; tipo ou etapa desconhecidos falham sem enviar. O registro nunca grava e-mail, segredo ou mensagem de erro.

## Variáveis (todas opcionais; ausência = desligado)
`EMAIL_SENDING` (`on` liga), `CRON_SECRET`, `RESEND_API_KEY`, `EMAIL_FROM`, `BORTYS_WORKER_DATABASE_URL`, `APP_URL` (para o link).

## Como ligar
1. Definir as variáveis acima na hospedagem. 2. Conferir uma execução com `EMAIL_SENDING=off` (200 `disabled`). 3. Trocar para `on`.

## Limite conhecido
Avisos com destinatário `owners` chegam sem endereço (o contrato da fila não o entrega): falham com "no recipient address" até o banco resolver os proprietários.

## O que falta do dono
Domínio próprio, verificação do domínio no Resend, chave dedicada do Resend, URL do papel `bortys_worker` (com senha) e `CRON_SECRET` longo e aleatório.
