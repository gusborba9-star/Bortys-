# ADR-0006 — Reuso com o Tysvora

- **Data:** 2026-11-29
- **Estado:** aceito

## Decisão
Reutilizar no nível de **especificação**. Nada de biblioteca, pacote, serviço, banco, empresa, deploy ou dado compartilhado entre os dois produtos.

## Motivo
O Core do Tysvora hoje é um conjunto de contratos em memória, sem banco nem autenticação (`docs/core/CORE-FOUNDATION.md` daquele repositório). Extrair um pacote agora criaria acoplamento antes de existir contrato estável.

## Revisão
Reavaliar quando os dois produtos tiverem o mesmo contrato em uso real. Extração exige dono, versionamento, teste de compatibilidade e isolamento (Blueprint §26.8).
