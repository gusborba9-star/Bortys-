# Onda 4, fatia C5 — fila com prazo, escalonamento e orientação confirmada

Estado: construída e testada (banco, telas e sabotagens); canal continua desligado por padrão (módulo `channel`, sem liberação).
Origem: plano ampliado em [06](06-plano-ampliado-saude-e-campo.md). Migração `20261203000026_channel_sla.sql`.

## Problema
O cliente manda mensagem e não sabe em quanto tempo será respondido; a equipe tem uma caixa sem ordem; ninguém enxerga o que está atrasado; silenciar ou «adiar» esconde o problema; orientação do profissional some sem prova de que foi entendida.

## O que a fatia entrega
- **Política do canal por empresa** (`channel_policies`): prazo da primeira resposta (1 a 168 h, padrão 24 h), texto do horário de atendimento e aviso de urgência próprio. Quem gere o canal altera; quem acompanha lê.
- **Fila da equipe** (`channel_queue`): conversas com mensagem do cliente sem resposta, ordenadas pelo prazo. O nível é **calculado na leitura**, sem tarefa agendada que possa falhar: no prazo, vence em breve (último quarto), atrasada, muito atrasada (um prazo inteiro além) e pausada. Só aparece o que a pessoa enxerga pela carteira; cliente unido e vínculo encerrado saem da fila.
- **Pausa justificada** (`hold_channel`): motivo codificado (aguardando paciente, exame ou documento, outra pessoa, outro), 1 a 7 dias, vence sozinha, responder a encerra; a tabela também barra pausa acima de 7 dias.
- **Silenciar sem esconder** (`set_channel_mute`): cala só o aviso de quem silenciou; ao atrasar, o aviso volta (`notify` é decidido no banco).
- **Transferir** (`transfer_channel`): passa as tarefas abertas da conversa a outra pessoa, com motivo codificado; só a quem pode receber (membro ativo com acompanhamento e, em carteira por profissional, responsável pelo cliente); quem não é o responsável só transfere com a gestão do acompanhamento. Registro na trilha e no histórico do vínculo.
- **Tipos de mensagem da equipe**: resposta, orientação e confirmação. Orientação pede **confirmação do paciente** (`confirm_channel_guidance`); a equipe vê «entendimento confirmado» ou «aguardando confirmação». Nunca diagnóstico ou receita.
- **Lado do paciente** (`my_channel_sla`): vê o prazo, o horário e o aviso de urgência da empresa; vê quando passou do prazo; quando a pausa vale, vê só «a empresa está acompanhando», nunca o motivo interno.

## Decisões e limites
- Prazo e fila são **operacionais**: não classificam gravidade nem substituem a avaliação de quem atende. O aviso de urgência segue como texto fixo mais o texto da empresa.
- Nada é calculado por tarefa agendada; atraso e escalonamento vêm da data da mensagem e do prazo vigente, então não podem «parar de rodar».
- Tabelas novas sem acesso direto do cliente; texto livre só em horário (200) e aviso (300).

## Teste
23 testes de banco (`tests/test_channel_sla.py`), 25 mutações da auditoria (YM17), 10 sabotagens de tela, 2 testes ponta a ponta (prazo, fila, pausa, silenciar, orientação confirmada; acesso fechado a quem não tem permissão), testes de unidade das leituras de formulário.
