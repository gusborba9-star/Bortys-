# ADR-0005 — Módulos e ativação pelo painel admin

- **Data:** 2026-11-29
- **Estado:** aceito; regras implementadas no modelo de referência (sem tela)

## Decisão
Um módulo só funciona para uma empresa quando **tudo** é verdadeiro, para ele e para cada dependência:

1. ciclo de vida `released`, alcançado um passo por vez (`designed → implemented → tested → security_reviewed → homologated → released`);
2. distribuição `general`, ou `allowlist` com a empresa na lista (usada nos pilotos);
3. direito contratado e vigente;
4. ativado na empresa;
5. não suspenso.

- Desativar ou suspender bloqueia escrita e mantém a leitura do histórico.
- Não se desativa um módulo do qual outro ativo depende; dependência circular é recusada.
- Proprietário (ou papel com `modules.manage`) ativa o que foi contratado; a plataforma controla ciclo de vida, distribuição e direito.
- Estados `operational` e `degraded` (Blueprint §44.4) serão derivados de monitoramento na Onda 2.

Dependências iniciais: `sales`, `scheduling`, `service` e `inventory` dependem de `crm`; `finance` e `connect` são independentes.

Os módulos nascem como `designed`. O modelo de referência **não** libera nenhum: os testes liberam apenas em banco descartável.

## Pendências
- Aprovação por duas pessoas em operações críticas (Blueprint §44.6).
- Motivo obrigatório ao mudar direito e lista de pilotos (hoje se registra quem mudou).

## Divergência no Blueprint
A seção 28 lista estados de maturidade diferentes dos da seção 44.4. Este ADR segue a 44.4, mais específica. Proposta: alinhar a seção 28 em uma revisão do Blueprint.
