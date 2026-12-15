# ADR-0013 — Separação Preview × Produção (estado final exigido)

**Status:** proposto (2026-12-15). **Nada foi criado nem alterado**; depende de autorização do responsável para os itens com custo ou impacto externo.
**Relação:** complementa o ADR-0012 (banco único definitivo provisório). O ADR-0012 vale enquanto houver **somente dados sintéticos**; este ADR define o que precisa existir **antes do primeiro dado real**.

## Problema
Hoje a Vercel `bortys` usa o mesmo projeto Supabase (`bortys-teste`) em Production e Preview (variáveis distintas por ambiente, mas apontando para o mesmo banco). Com dados sintéticos o risco é aceito. Com dados reais, um Preview (ou teste) com escrita no banco de Production é inaceitável. Além disso, a integração Supabase↔GitHub aplica no banco hospedado toda migration que entra na `main`, o que contradiz "SQL em produção só com autorização específica".

## Estado final exigido (critérios)
1. Production com **banco próprio**, credenciais próprias, acessível somente por Production.
2. Preview com banco independente, **dados sintéticos**, nunca credenciais de Production.
3. Migrations controladas **por ambiente** (promoção explícita; nada automático ao entrar na `main`).
4. Segredos separados por ambiente (variáveis Vercel com escopo Production × Preview; nenhuma compartilhada).
5. Nenhum teste automatizado com permissão de escrever no banco de Production (CI usa Supabase local descartável; já é assim).
6. Cada ambiente com cópia (backup) própria e restauração testada (Etapa C).

## Alternativas avaliadas
| # | Alternativa | Isolamento | Custo (preços públicos consultados em 2026-12-15) | Risco/observação |
|---|---|---|---|---|
| A | **Manter `bortys-teste` como Preview/sintético e criar um projeto Supabase novo só para Production, no momento do primeiro dado real** | Total (banco, chaves, URL, backup) | O plano Free permite 2 projetos ativos entre todas as organizações do responsável; hoje existem 2 (`IleConecta` e `bortys-teste`), então um terceiro exige plano pago. Pro: US$ 25/mês por organização + computação US$ 10/mês por projeto, com crédito de US$ 10 (exemplo oficial: 2 projetos Micro = US$ 35/mês). Planos diferentes não se misturam na mesma organização. | Recomendada. É a mais simples e a que satisfaz todos os critérios. Pro também traz backups diários e sem pausa por inatividade (necessário para produção). |
| B | Supabase Branching (um branch por PR/Preview) | Alto para Preview; Production fica no projeto principal | Só em plano pago; ~US$ 0,01344 por branch/hora | Útil depois; não resolve sozinho o isolamento de Production hoje (continua exigindo o projeto Pro). Pode complementar A. |
| C | Banco descartável local/CI para todos os testes (já existe) | Total para testes | US$ 0 | Já adotado; não substitui um Preview manual com Auth/Storage reais. |
| D | Reaproveitar `IleConecta` | — | — | **Rejeitada**: é outro produto; proibido tocar. |
| E | Manter banco único para tudo | Nenhum | US$ 0 | **Rejeitada como estado final.** Aceita apenas enquanto os dados forem 100% sintéticos (ADR-0012). |

## Decisão proposta
**A + C** (e B opcional depois): `bortys-teste` vira oficialmente o ambiente Preview/sintético; Production recebe projeto novo **somente** quando houver o primeiro dado real ou cliente real. Até lá, vale ADR-0012 com os controles abaixo, que não custam nada:
- Desligar, no painel do projeto Supabase (Integrations → GitHub), a aplicação automática de migrations ao merge; migrations passam a ser aplicadas por ação explícita e rastreada (ADR-0012, Etapa B).
- Manter `deploymentEnabled` da Vercel só para `previa/**` e a proteção SSO.
- Nenhuma variável de Production reutilizada em Preview quando o projeto de Production existir (criar variáveis novas com escopo Production).

## Sequência de execução (quando autorizada)
1. (Responsável) Decidir plano/organização; criar o projeto Supabase de Production (região `sa-east-1`), guardar a senha fora do repositório. **Impacto financeiro:** de US$ 0 para ~US$ 35/mês (Pro + 2 projetos Micro com crédito), ou ~US$ 25/mês se `bortys-teste` for pausado/removido da organização paga. Não confirmei o câmbio nem impostos.
2. (Claude, com autorização) Aplicar as migrations versionadas no projeto novo por procedimento explícito; conferir com `drift_check` e `diagnostico_3a`; sem dados.
3. (Responsável) Cadastrar na Vercel `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY` com escopo **somente Production** apontando ao projeto novo; Preview mantém `bortys-teste`.
4. (Claude) Validar: Production lê só o projeto novo; nenhum Preview consegue escrever nele; backup 3A/3B no novo ambiente.
5. Só então liberar dados reais.

## Riscos residuais enquanto não executado
Production e Preview compartilham o mesmo banco sintético; a aplicação automática de migrations ao merge continua ligada até o responsável desligá-la. Ambos aceitos apenas com dados sintéticos.
