# Onda 2 — Fundação

> **Status oficial:** [Painel de progresso](../PAINEL_DE_PROGRESSO.md). Este README registra o detalhe da trilha; porcentagens e estados de homologação são mantidos apenas no painel.

- **Data:** 2026-12-01
- **Status:** etapas 1 a 8 da fundação concluídas em 2026-12-01; a Onda 2 foi fechada como fundação técnica com prévia restrita. Isso não equivale a homologação pré-produção atual nem a autorização de acesso externo. Em 2026-12-06, a auditoria da Onda 1 reabriu os gates de autenticação, e-mail, revisão independente, carga e implantação. Nenhuma produção liberada.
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
- Regra de firewall no login, no segundo fator e no painel da Bortys ([etapa 4](02-hospedagem.md)); ainda não criada; proposta de limites por tipo de caminho versionada e testada, não aplicada ([etapa 8.1](08-limite-de-requisicoes-e-previa.md)).
- Prévia com banco próprio: isolamento da prévia não comprovado (usa o banco único do ADR-0012); obrigatório antes de dado real ([etapa 8.1](08-limite-de-requisicoes-e-previa.md)).
- Limite de tentativas por visitante: hoje o limite Supabase é compartilhado porque o IP do visitante não é repassado; configurar a chave secreta e a regra de firewall ([etapa 3](01-aplicacao.md)).
- Cadastro público: status atual não revalidado no projeto conectado; confirmar que está desligado e que e-mails exigem confirmação.
- Provedor de e-mail e credenciais transacionais: não configurados; convites, recuperação e alertas não têm entrega real homologada.
- MFA: exigir e verificar AAL2 para toda a equipe Bortys; decidir e implementar política para proprietários/gestores, que hoje não têm MFA obrigatório.
- Revisão independente externa de segurança/LGPD, validação jurídica das bases/prazos e plano de backup do plano contratado.
- Prazo de retenção de eventos, caixa de entrada e chaves de idempotência (hoje nada é apagado).
- Canal de aviso fora do painel para fila parada e incidentes: não homologado; os avisos de incidente hoje ficam no portal.
- Credenciais do worker e variáveis de e-mail (`CRON_SECRET`, `RESEND_API_KEY`, `EMAIL_FROM`, `BORTYS_WORKER_DATABASE_URL`, `APP_URL`, `EMAIL_SENDING=on`), além de `email_worker_url`/`email_worker_secret` no Vault: configurar e testar antes de ativar envio.

## Riscos acompanhados
- Banco único (ADR-0012); revisão independente e LGPD antes de dado real.
- Limite de tentativas de login compartilhado, a resolver antes de usuário externo ([etapa 3](01-aplicacao.md)).
- Cadastro público no projeto Supabase: status atual não revalidado; os documentos históricos divergem. Confirmar no painel e manter desligado até a liberação.
- Plano pago: decidido para o fim da construção ([etapa 4](02-hospedagem.md)). Decidido em 2026-12-01: a restauração foi ensaiada com cópia própria; o plano com cópia só entra no mercado real. Regra de publicação: uma prévia fechada na Vercel ao fim de cada onda; produção e plano pago só para o mercado real.
- A documentação de 2026-12-01 registrava ausência de proteção de ramo; a PR #69 atualmente exige o check `resultado`, mas a configuração global de proteção de `main` não foi revalidada. Em repositório privado, o GitHub só oferece [regras de ramo em plano pago](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/about-rulesets).
