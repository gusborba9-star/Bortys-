# Onda 2 — Fundação

- **Data:** 2026-12-01
- **Status:** em execução; etapas 1 a 3 concluídas; etapas 4 (prévia na Vercel com acesso restrito), 5 (acessos), 6 (painéis) e 7 (worker, observabilidade, temas e idiomas) concluídas; etapa 8 (cópia de segurança e restauração, ensaiada com cópia própria) concluída; Onda 2 fechada em 2026-12-01 com a prévia da onda na Vercel (ramo `previa/onda-2`, commit d05b037, estado READY, região gru1, tela de entrada servida com os cabeçalhos de segurança; acesso fechado a quem não entra na Vercel); nenhuma produção liberada
- **Autoridade superior:** Blueprint, Roadmap, [Plano de Ondas](../ROADMAP_ONDAS.md), [governança](../EXECUTION_GOVERNANCE.md)
- **Banco:** [ADR-0012](../onda-1/adr/ADR-0012-banco-unico-provisorio-e-migracoes.md)

Gate (Plano de Ondas): dois tenants de teste isolados; permissões no servidor; login, convite e revogação; backup restaurado; CI bloqueando falhas; módulo de exemplo ativa e desativa sem vazamento nem perda de histórico; revisão LGPD antes de dado real.

## Etapas, em ordem de dependência

| # | Etapa | Pronto quando | Estado |
|---|---|---|---|
| 1 | Modelo como migrações; instalação por dono sem superusuário; trava de migrações; correções da revisão | CI no PostgreSQL 17 aprovada | concluída |
| 2 | Primeira aplicação no Supabase | estrutura igual à local; ataques em transação desfeita; avisos de segurança e desempenho conferidos; schema `app` fora da API; login anônimo desligado | concluída em 2026-12-01 ([registro](../onda-1/09-validacao-supabase.md)) |
| 3 | Aplicação Next.js: login real, sessão no servidor, cabeçalhos de segurança | `request.jwt.claims` e `aal` conferidos; testes; varredura de dependências e de segredos na CI | concluída em 2026-12-01 ([definição, provas e limites](01-aplicacao.md)) |
| 4 | Hospedagem: Vercel ligada ao GitHub, prévias controladas, mesma região do banco | prévia acessível só a quem deve; produção apenas ao fim da etapa; plano comercial aprovado pelo responsável | concluída em 2026-12-01: prévia conferida e fechada a quem não entra na Vercel; firewall passou a condição para acesso externo ([registro](02-hospedagem.md)) |
| 5 | Convite, aceite e revogação; segundo fator para a plataforma | fluxo ponta a ponta com dois tenants | concluída em 2026-12-01: CI aprovada, merge e banco do projeto conferido ([registro](03-acessos.md)) |
| 6 | Painel administrativo e ativação de módulos | módulo de exemplo ativa e desativa sem vazamento nem perda | concluída em 2026-12-01: CI aprovada, merge e banco do projeto conferido ([registro](04-paineis.md)) |
| 7 | Worker da outbox, observabilidade, temas e idiomas | falha e repetição testadas | concluída em 2026-12-01: CI aprovada, merges (PR #22 e #23) e banco do projeto conferido, com o agendador rodando ([worker e observabilidade](05-eventos-e-observabilidade.md), [temas e idiomas](06-temas-e-idiomas.md)) |
| 8 | Cópia de segurança e restauração; fechamento da onda | restauração ensaiada; Roadmap atualizado | restauração concluída em 2026-12-01 com cópia própria em banco descartável ([receita e provas](07-copia-e-restauracao.md)); onda fechada com a prévia `previa/onda-2` conferida; só a tela de entrada foi vista, sem usuário de teste no banco |

## Antes de liberar acesso a pessoa de fora
Nada disto trava a construção; tudo trava o primeiro usuário externo.
- Regra de firewall no login, no segundo fator e no painel da Bortys ([etapa 4](02-hospedagem.md)).
- Limite de tentativas por visitante, com chave secreta configurada pelo responsável ([etapa 3](01-aplicacao.md)).
- Cadastro público desligado no Supabase, confirmado.
- Provedor de e-mail decidido (convite e recuperação de acesso).
- Segundo fator ativado por toda a equipe da Bortys e decidido para proprietários e gestores de empresa.
- Revisão independente de segurança, LGPD e plano com cópia de segurança.
- Prazo de retenção de eventos, caixa de entrada e chaves de idempotência (hoje nada é apagado).
- Canal de aviso fora do painel para a fila parada (depende do provedor de e-mail).
- Credencial do `bortys_worker`: só quando houver o primeiro consumidor externo.

## Riscos acompanhados
- Banco único (ADR-0012); revisão independente e LGPD antes de dado real.
- Limite de tentativas de login compartilhado, a resolver antes de usuário externo ([etapa 3](01-aplicacao.md)).
- Cadastro público no Supabase do projeto: desligamento pelo responsável ainda não confirmado.
- Plano pago: decidido para o fim da construção ([etapa 4](02-hospedagem.md)). Decidido em 2026-12-01: a restauração foi ensaiada com cópia própria; o plano com cópia só entra no mercado real. Regra de publicação: uma prévia fechada na Vercel ao fim de cada onda; produção e plano pago só para o mercado real.
- A `main` não tem proteção de ramo (conferido em 2026-12-01): a CI reprova, mas não impede o merge; hoje a trava é o processo. Em repositório privado, o GitHub só oferece [regras de ramo em plano pago](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets).
