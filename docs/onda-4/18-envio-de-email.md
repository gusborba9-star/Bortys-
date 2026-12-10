# Onda 4.1 — envio dos avisos por e-mail

**Estado:** construído e testado com provedor e banco falsos. **Envio real desligado** (`EMAIL_SENDING` não é `on`).

## O que faz
`/api/worker/email` (GET e POST) é chamada pelo **agendador do banco** (`bortys-email-dispatch`, a cada 5 minutos, só quando há aviso pronto na fila), porque o plano gratuito da hospedagem só aceita agendamento diário. A função `app.dispatch_email_worker` lê a URL e o segredo do cofre do banco (`email_worker_url`, `email_worker_secret`) e não faz nada sem eles, sem https ou com segredo curto. Exige `Authorization: Bearer ${CRON_SECRET}` (comparação em tempo constante): 401 sem segredo ou errado, 503 sem `CRON_SECRET`. Com `EMAIL_SENDING` diferente de `on`, responde 200 `{sent:0, disabled:true}` sem tocar na fila. Ligado, reserva até 20 avisos (`worker_claim_emails`), envia por Resend e conclui cada um com a própria concessão (`worker_finish_email`). Erro do provedor 4xx (exceto 408/429) é falha permanente; 408, 429, 5xx e falhas de rede/internas podem ser repetidos inicialmente. Porém, após 20 h desde o primeiro claim, só HTTP 429 permanece repetível: 408, 5xx, rede, erro interno e resultados desconhecidos são encerrados para conferência, evitando reenvio quando a chave da Resend já pode ter expirado. Registros legados com tentativa sem timestamp confiável também falham de forma conservadora, exceto uma recusa HTTP 429 explícita. A regra está em `20261210122523` e sua correção em `20261210124417`. Texto genérico: só a etapa, a empresa e link ao painel; HTML escapado; tipo ou etapa desconhecidos falham sem enviar. O registro nunca grava e-mail, segredo ou mensagem de erro.

## Variáveis (todas opcionais; ausência = desligado)
`EMAIL_SENDING` (`on` liga), `CRON_SECRET`, `RESEND_API_KEY`, `EMAIL_FROM`, `BORTYS_WORKER_DATABASE_URL`, `APP_URL` (para o link).

## Como ligar
0. Ativar a extensão `pg_net` e guardar `email_worker_url` e `email_worker_secret` (o mesmo valor de `CRON_SECRET`, 24+ caracteres) no cofre do banco.
1. Definir as variáveis acima na hospedagem. 2. Conferir uma execução com `EMAIL_SENDING=off` (200 `disabled`). 3. Trocar para `on`.

## Destinatários
O banco entrega os endereços: o do encarregado, o do cliente (lembrete) ou os dos proprietários ativos, sem repetição; o primeiro vai em `to` e os demais em cópia oculta.

## O que falta do dono
Domínio próprio, verificação do domínio no Resend, chave dedicada do Resend, URL do papel `bortys_worker` (com senha) e `CRON_SECRET` longo e aleatório.
