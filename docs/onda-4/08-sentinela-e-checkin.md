# Onda 4, fatia C6 — Sentinela de continuidade e check-in respondido pelo paciente

Estado: construída e testada (banco, telas, sabotagens e auditoria); canal continua desligado por padrão (módulo `channel`, sem liberação).
Origem: plano ampliado em [06](06-plano-ampliado-saude-e-campo.md). Migração `20261204000027_channel_sentinel.sql`.

## Problema
Os sistemas de clínica e de acompanhamento avisam o que está marcado, não o que **deixou de acontecer**: o paciente some, o plano termina sem revisão, a ligação sem resposta cai no esquecimento, a pergunta enviada ao paciente fica sem retorno. A equipe só descobre quando o paciente já foi embora.

## O que a fatia entrega
- **Sentinela** (`channel_sentinel`): um sinal por cliente, na ordem de prioridade, sempre com a regra que o gerou e o tempo parado:
  1. check-in sem resposta (depois da espera da empresa);
  2. contato sem resposta (a última tentativa não foi atendida e nada aconteceu depois);
  3. plano concluído sem revisão (sem plano ativo, tarefa aberta nem atividade depois);
  4. sem retorno (nenhuma tarefa aberta e nenhuma atividade — mensagem, resposta, pedido, atendimento, ordem de serviço ou agendamento — além do limite da empresa).
  Só entram clientes **em acompanhamento** (vínculo ativo, plano ou tarefa concluída) que a pessoa enxerga pela carteira; cliente unido ou inativo sai.
- **Calculada na leitura**, sem tarefa agendada que possa parar de rodar.
- **Decisão registrada** (`resolve_sentinel`): contatado ou agendado adia 30 dias, «não precisa agora» adia 90, «criar tarefa» cria a tarefa para quem decidiu e adia 7. A decisão **só adia por prazo fixo**; vencido o prazo sem solução, o sinal volta. Só vale para um sinal que existe agora (ninguém silencia por antecipação). Tudo vai para a trilha de auditoria.
- **Regras da empresa** (`sentinel_policy`, `set_sentinel_policy`): dias sem retorno (30 a 730) e dias de espera por resposta (1 a 30). Quem gere o canal altera; quem acompanha lê.
- **Check-in** (`send_channel_checkin` → `my_channel_checkins` → `answer_channel_checkin`): pergunta curta da equipe (nota de até 200 caracteres), resposta do paciente por escolha (`está tudo certo`, `preciso falar com a equipe`, `respondo depois`) com nota opcional de até 500. Uma pergunta aberta por vínculo e tipo, no máximo 5 por dia, validade de 14 dias para o paciente (a nova substitui a vencida; o sinal da sentinela continua). A resposta baixa a tarefa de origem (menos «depois»); **«preciso falar com a equipe» entra na fila do canal como pedido**, com o prazo e as travas das outras mensagens.
- **Gancho da confirmação de visita**: o tipo `presence` (`estarei lá` / `não poderei`) já existe e fecha a tarefa como realizada ou reagendada; a fatia de campo o usa antes da visita.
- **Ficha do cliente**: lista de check-ins (enviado, respondido, sem resposta no prazo) e envio.

## Correção de falha anterior (C5)
`my_channel_events` devolvia ao paciente os eventos internos de pausa e transferência, inclusive o motivo (a tela não exibia, mas o dado chegava ao navegador). Agora esses eventos não são entregues, o detalhe só vale para respostas, e os rótulos de resposta e confirmação deixaram de cair em «Vínculo criado».

## Decisões e limites
- Base legal: execução do contrato (acompanhamento que o paciente contratou). Sem finalidade de marketing e sem IA.
- Sinais são de **continuidade operacional**; a sentinela nunca interpreta conteúdo nem classifica gravidade. O paciente é lembrado de que a pergunta não é canal de emergência.
- A resposta do paciente é sensível: só a equipe que acompanha o cliente a lê.
- Tabelas novas sem acesso direto do cliente; texto livre com limite no banco.

## Teste
- Banco: 26 testes novos (`tests/test_channel_sentinel.py`) — regras, prioridades, janela por empresa, atividade que encerra o sinal, decisão com prazo fixo, sinal inventado, carteira, isolamento entre empresas, módulo desligado, fluxo do check-in, limites, validade, outro paciente, vínculo encerrado, eventos do paciente.
- Telas: 7 testes de unidade novos, 2 ponta a ponta (sinal → check-in → pedido de ajuda na fila → sinal some; decisão adia e volta; página fechada a quem não acompanha), 9 sabotagens detectadas.
- Auditoria de proteções: 32 mutações na migração (YM18); a auditoria apontou 9 lacunas nos testes de primeira versão (carteira do check-in, atividade, cliente inativo ou unido, plano ativo), todas fechadas, e um mutante equivalente (defesa em profundidade) registrado.
