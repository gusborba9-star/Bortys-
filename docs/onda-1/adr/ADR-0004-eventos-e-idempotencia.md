# ADR-0004 — Eventos, repetição e idempotência

- **Data:** 2026-11-29
- **Estado:** aceito; implementado no modelo de referência

## Decisão
- Evento gravado na outbox na mesma transação da mudança. Contrato: [`event-envelope.schema.json`](../../../contracts/event-envelope.schema.json).
- Entrega pelo menos uma vez, com efeito idempotente. Não se promete entrega exatamente única.
- Consumidor registra o evento na inbox na mesma transação do efeito.
- Trabalho reservado por prazo (*lease*): quem perdeu o prazo não conclui.
- Ordem por agregado: um evento só sai depois de os anteriores concluírem.
- Até 8 tentativas com espera crescente; depois, o evento fica morto, **segura os seguintes do mesmo registro** e exige reprocessamento autorizado, com motivo e auditoria.
- Pedidos que criam efeito devem usar chave de idempotência por empresa e pessoa; a mesma chave com conteúdo diferente é recusada. O mecanismo está pronto e testado; nenhuma operação de aplicação o usa ainda.

## Pendências (Onda 2)
Retenção e limpeza de outbox, inbox e chaves; alerta de fila parada ou evento morto; worker de aplicação.
