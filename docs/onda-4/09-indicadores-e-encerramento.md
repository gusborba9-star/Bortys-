# Onda 4, fatia C7 — Indicadores do canal e encerramento do vínculo com aviso

Estado: construída e testada (banco, telas, sabotagens e auditoria); canal continua desligado por padrão (módulo `channel`, sem liberação).
Origem: plano ampliado em [06](06-plano-ampliado-saude-e-campo.md). Migração `20261204000028_channel_indicators_closure.sql`.

## Problema
1. A empresa não sabe se está respondendo bem: sem número, atraso vira sensação. E o número que existe costuma virar ranking de pessoas, que estimula responder rápido e mal.
2. Encerrar um acompanhamento costuma ser «sumir» ou apagar o acesso: a pessoa descobre quando precisa e não encontra a empresa, e ninguém lhe diz como continuar o cuidado.

## O que a fatia entrega
- **Indicadores do canal** (`channel_indicators`, janela de 7, 30 ou 90 dias): mensagens recebidas, conversas respondidas, respondidas no prazo (o prazo vigente da empresa), tempo mediano e 9 em cada 10, esperando agora, atrasadas e muito atrasadas, check-ins enviados e respondidos, sinais da sentinela por regra e encerramentos. Tudo **sobre os clientes que a pessoa enxerga** (a mesma carteira da fila e da sentinela), calculado na leitura.
- **Carga da equipe** (`channel_capacity`): tarefas abertas, atrasadas e vindas do canal **por pessoa, só para quem gere o canal**, apresentada como carga para distribuir trabalho, não como ranking. Nenhum indicador de produtividade individual é exposto a colegas.
- **Encerramento com aviso** (`announce_care_closure`, `cancel_care_closure`, `complete_care_closure`):
  - motivo codificado (alta, pedido da pessoa, mudou de região, empresa encerra o atendimento, mudança na equipe) e aviso de 0 a 90 dias;
  - **quando a decisão é da empresa** (mudou de região, empresa encerra, mudança na equipe): no mínimo 30 dias **e** um plano de continuidade (até 300 caracteres) que a pessoa lê no canal. Regra de produto; a confirmação jurídica do mínimo está pendente e o número é fácil de mudar;
  - o paciente vê, no canal, o motivo, a data e como continuar o cuidado; nada interno;
  - só conclui **depois da data do aviso**; ao concluir, o vínculo é encerrado e a conversa fica no histórico da empresa; um aviso por vínculo; cancelar é possível enquanto aberto;
  - quem pode: a gestão do canal ou quem acompanha e atende o cliente; tudo vai para a trilha de auditoria.
- **Aviso vencido** (`due_care_closures`): lista na sentinela os encerramentos cujo prazo terminou e o vínculo continua aberto. Não há agendador que possa parar de rodar: a pendência aparece para quem trabalha.
- **Ficha do cliente**: histórico de encerramentos, anúncio, concluir (só vencido) e cancelar.

## Decisões e limites
- Sem ranking, sem comparação entre pessoas, sem nota por atendimento. O texto da página diz isso.
- Indicadores não leem o conteúdo das conversas.
- Tabela nova sem acesso direto do cliente; texto livre com limite no banco; um encerramento aberto por vínculo.

## Teste
- Banco: 16 testes novos (`tests/test_channel_closure.py`) — permissões, mínimo e plano para decisão da empresa, um aberto por vínculo, o que o paciente vê, conclusão só após a data, vínculo encerrado, histórico, indicadores sobre a carteira visível, janela, capacidade só para gestão, isolamento entre empresas.
- Telas: 7 testes de unidade novos, 2 ponta a ponta (aviso chega ao paciente, conclusão só após a data, aparece na sentinela; indicadores com janela e fechados a quem não acompanha), 8 sabotagens detectadas.
- Auditoria de proteções: 31 mutações na migração (YM19); a auditoria apontou 15 lacunas nos testes de primeira versão (trilha, carga, janelas, percentis, cliente unido, pausa ao concluir), todas fechadas, e 2 mutantes equivalentes (defesa em profundidade) registrados.
- Correção de teste antigo: o botão «Salvar» do prazo (C5) ficou ambíguo com «Salvar regras» (C6); o teste passou a usar nome exato (a CI apontou).
