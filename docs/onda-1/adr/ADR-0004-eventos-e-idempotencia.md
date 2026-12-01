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

## Complemento de 2026-12-01 (Onda 2, etapa 7)
- O worker é uma função do banco, agendada pelo `pg_cron` a cada minuto: sem servidor nem credencial. Consumidores são registrados só por migração. [Registro](../../onda-2/05-eventos-e-observabilidade.md).
- O papel `bortys_worker` fica reservado ao primeiro consumidor externo.
- Fila parada, atraso e evento morto aparecem no painel da Bortys.

## Pendências
- Prazo de retenção de outbox, inbox e chaves (decisão do responsável). A limpeza precisa preservar o último evento de cada registro.
- Aviso fora do painel, quando houver provedor de envio.
