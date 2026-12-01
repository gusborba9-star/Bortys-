# Onda 2 — Fundação

- **Data:** 2026-12-01
- **Status:** em execução; esqueleto do app sem hospedagem; nada em produção
- **Autoridade superior:** Blueprint, Roadmap, [Plano de Ondas](../ROADMAP_ONDAS.md), [governança](../EXECUTION_GOVERNANCE.md)
- **Banco:** [ADR-0012](../onda-1/adr/ADR-0012-banco-unico-provisorio-e-migracoes.md)

Gate (Plano de Ondas): dois tenants de teste isolados; permissões no servidor; login, convite e revogação; backup restaurado; CI bloqueando falhas; módulo de exemplo ativa e desativa sem vazamento nem perda de histórico; revisão LGPD antes de dado real.

## Etapas, em ordem de dependência

| # | Etapa | Pronto quando | Estado |
|---|---|---|---|
| 1 | Modelo como migrações; instalação por dono sem superusuário; trava de migrações; correções da revisão | CI no PostgreSQL 17 aprovada | concluída |
| 2 | Primeira aplicação no Supabase | estrutura igual à local; ataques em transação desfeita; avisos de segurança e desempenho conferidos; schema `app` fora da API; login anônimo desligado | concluída em 2026-12-01 ([registro](../onda-1/09-validacao-supabase.md)) |
| 3 | Aplicação Next.js: login real, sessão no servidor, cabeçalhos de segurança | `request.jwt.claims` e `aal` conferidos; testes; varredura de dependências e de segredos na CI | concluída em 2026-12-01 ([definição, provas e limites](01-aplicacao.md)) |
| 4 | Hospedagem: Vercel ligada ao GitHub, prévias controladas, mesma região do banco | prévia acessível só a quem deve; produção apenas ao fim da etapa; plano comercial aprovado pelo responsável | em andamento ([situação](02-hospedagem.md)) |
| 5 | Convite, aceite e revogação; segundo fator para a plataforma | fluxo ponta a ponta com dois tenants | pendente |
| 6 | Painel administrativo e ativação de módulos | módulo de exemplo ativa e desativa sem vazamento nem perda | pendente |
| 7 | Worker da outbox, observabilidade, temas e idiomas | falha e repetição testadas | pendente |
| 8 | Cópia de segurança e restauração; fechamento da onda | restauração ensaiada; Roadmap atualizado | pendente (exige plano com cópia) |

## Riscos acompanhados
Banco único (ADR-0012); revisão independente e LGPD antes de dado real; custos de plano são decisão do responsável; limite de tentativas de login compartilhado, a resolver antes de usuário externo ([etapa 3](01-aplicacao.md)).
