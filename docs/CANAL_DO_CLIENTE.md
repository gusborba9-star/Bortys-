# Canal operacional do cliente

Estado de cada parte: **implementado** e **testado em banco descartável**; web e navegador conforme a tabela do fim. Nada está integrado à `main`, homologado ou implantado. A migration `20261217100000_customer_channel_links` **não foi aplicada** no banco hospedado.

O canal deixa o cliente acompanhar e participar da operação por links, sem entrar no ambiente da empresa. Ele **reaproveita** a Central de Links ([CENTRAL_DE_LINKS](CENTRAL_DE_LINKS.md)): mesma tabela de links, mesmo contrato (código de 256 bits com só o resumo guardado, vencimento, revogação, resposta única para link inválido, limites).

## 1. Poderes separados

| Tipo de link | Poder | Assunto | O que o cliente pode |
|---|---|---|---|
| `charge_payment` | pagar | cobrança | pedir o pagamento (quem prova é o provedor) |
| `order_tracking` | ver | ordem de serviço | ler o andamento, a linha do tempo, os pedidos e os documentos compartilhados; deixar um recado |
| `order_response` | responder | **um** pedido da empresa | aprovar, recusar ou responder esse pedido, uma única vez |
| `booking_change` | gerenciar | **uma** reserva confirmada e futura | remarcar para um horário oferecido ou cancelar, dentro das regras da empresa |

O banco impede combinação de tipo, poder e assunto fora desta tabela. Um link de resposta não vê a ordem; um link de acompanhamento não responde nem remarca.

## 2. Andamento da ordem

- A equipe publica **atualização** (andamento, aviso ou conclusão). A conclusão só vale com a ordem concluída. Tudo é histórico imutável.
- **Pedido ao cliente**: informação ou aprovação (com valor opcional só na aprovação). Cada pedido nasce com o **próprio link**, que vale uma resposta; até cinco pedidos abertos por ordem. Cancelar o pedido revoga o link.
- **Resposta**: idempotente pela chave do envio; duas respostas ao mesmo tempo resultam em uma só (a outra recebe "já respondido"). A aprovação ou recusa fica registrada com data e vem do link, nunca de login.
- **Documentos**: a equipe marca anexos **limpos e do mesmo cliente** como visíveis. O cliente vê só nome e data; **o download por link não existe** (não há armazenamento privado nem varredura provisionados; ver pendências).
- O cliente nunca vê custo, margem, equipe, notas internas, fornecedor nem dados de outro cliente.

## 3. Agendamento por link (sobre a agenda existente)

- **Não há segunda agenda.** O link altera a mesma reserva (`bookings`); a restrição de conflito da própria reserva decide corridas.
- Horários oferecidos vêm do mesmo cálculo da reserva pública (`app.slot_fits`, horários, ausências, equipe, duração do serviço, buffers).
- Regras por unidade: antecedência mínima, máximo de remarcações, e se o cliente pode cancelar. Reservas com mais de um serviço não são remarcáveis por link (a equipe remarca).
- O link **nunca vale depois do início** da reserva. Remarcar mantém o histórico (`booking_changes`); repetir o mesmo envio não remarca de novo.
- A guarda da reserva só deixa o link mexer no horário (confirmada → confirmada) ou cancelar (confirmada → cancelada); qualquer outra mudança continua exigindo a permissão de agenda.

## 4. Comunicação independente de provedor

Fila `outbound_messages` com estados `queued → sending → sent → delivered | bounced`, mais `dead`, `cancelled` e `blocked`.

- **Gerar ou copiar um link não é enviar.** Só o relato do trabalhador muda o estado de uma mensagem; nenhum provedor está ligado e nada é simulado como entregue.
- Colocar na fila confere: opt-out (`consent_records`, finalidade `transactional`, por canal), endereço do cadastro (resolvido **no envio**, nunca copiado), limite de 30 mensagens por cliente em 24 h, chave de repetição (duplicada não vira segunda mensagem) e, nos modelos com link, que o código da mensagem bate com o link ativo daquele cliente.
- Reivindicação com **lease**; lease vencido devolve a mensagem à fila (ou a mata, se as tentativas acabaram). Falha passageira recua `tentativas²` minutos; esgotadas as tentativas, `dead`. Reprocessar só vale para `dead`, até três vezes, com texto novo.
- O corpo da mensagem **some** quando ela deixa a fila. Apagar o cliente (direito de apagamento) cancela o que estiver na fila e apaga as respostas e recados dele.
- Funções do trabalhador (`worker_outbox_claim`, `worker_outbox_report`, `worker_outbox_delivery`) existem e são testadas; **não há processo trabalhador nem adaptador de provedor**, porque não há provedor, credencial nem contrato.

## 5. Ciclo de ponta a ponta

Proposta → Aceite → Formalização → Pagamento (sinal e cobranças por link) → Agendamento (remarcação por link) → Execução (andamento publicado) → Aprovações (pedidos) → Conclusão (atualização de conclusão) → Resultado financeiro → Relacionamento posterior (fila de mensagens com opt-out). Cada passo usa o módulo que já existia; o canal só liga o cliente a eles.

## 6. Pendências reais (externas ou dependentes de decisão)

- **Download de documentos pelo cliente**: depende de armazenamento privado com varredura de arquivos, hoje não provisionados. Não foi simulado.
- **Envio real** (WhatsApp, e-mail, SMS): depende de provedor, credenciais, modelos aprovados e contrato.
- **Provedor de pagamento real**: credenciais, taxas e contrato.
- Regra de limite de taxa da Vercel para `/aceite/*` e `/link/*`: recomendada, **não aplicada** (exige autorização).
- Aplicar as migrations no banco hospedado, mesclar e implantar: **três autorizações distintas, não concedidas**.

## Mensagem que leva o link (fila)

Depois de gerar um link (cobrança, acompanhamento, aprovação, remarcação), a equipe pode colocar na fila a mensagem que o leva ao cliente
(modelos `link_charge`, `link_tracking`, `link_approval`, `link_booking`). O código no texto precisa ser o do link ativo daquele cliente
(o banco confere). Colocar na fila NÃO é enviar: nenhum provedor está ligado; o estado real fica na fila da ordem.
