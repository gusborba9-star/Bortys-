# Aproximação incremental entre produção e desenvolvimento

**Medido em 2026-12-16** (API do GitHub, Vercel e Supabase, somente leitura). Autoridade sobre o estado de infraestrutura: [CONTROLE_DE_IMPLANTACAO §0](CONTROLE_DE_IMPLANTACAO.md). Merge, aplicação de migrations no banco hospedado e deploy em Production são **três autorizações distintas**, nenhuma executada por este plano; ele deixa cada grupo pronto e com critério objetivo de liberação.

## 1. Estado comprovado

| Ponto | Valor | Evidência |
|---|---|---|
| Produção | `89dcb5ff827c3fa8032a382f01fc3820492dfa18` (PR #98, 2026-12-09), `dpl_3b7qbx4Y…` READY, candidato a rollback | `list_deployments(target=production)` |
| `main` | `c762217`, **51 commits** à frente da produção (174 arquivos: web 58, supabase 10, tests 19, tools 4, .github 3, docs 33, etapa_c 44) | `compare/89dcb5f...c762217` |
| Ponta da cadeia | `4dde05b` (#124), 74 commits à frente da produção; 23 deles fora da `main` | `compare` e `git rev-list origin/main..origin/canal-operacional` |
| Banco hospedado | 71 migrations, última `20261212000000`; a `main` tem exatamente essas 71 | `list_migrations` × árvore da `main` |
| Dependências | `web/package.json`, `package-lock.json`, `vercel.json` e `next.config.ts` **idênticos** entre a produção e a `main` (Next 16.4.6, React 19.3.1, TypeScript 5.9.3, Node 24.x) | `git diff --stat 89dcb5f origin/main` vazio para esses arquivos |
| Runtime | produção em Node 24.x; `engines.node` = `24.x`; todos os jobs web do CI usam `node-version: 24` | `app.yml`, `package.json`, `get_project` |
| Deploy | `vercel.json` desliga o deploy automático por Git (só `previa/**`): produção só muda por ação manual | `web/vercel.json` |

**Conclusão central:** os 51 commits da `main` trazem 9 migrations e **todas já estão aplicadas no banco hospedado**. Atualizar a produção para a `main` é um deploy de aplicação **sem migration pendente**, sem mudança de dependências e sem mudança de runtime. É o maior passo de redução de defasagem e o de menor risco de banco.

## 2. Grafo real: a defasagem não é 74 alterações independentes

A cadeia empilhada tem 7 PRs reais (#116 → #117 → #118 → #119 → #120 → #122 → #124), cada um com a base no anterior; o conteúdo de cada passo é pequeno e as migrations são aditivas. Nenhuma migration pendente altera tabela existente na `main`, exceto uma coluna anulável em `payment_attempts`; só três funções que já existiam são redefinidas (verificado por varredura dos arquivos contra as migrations da `main`):

| Migration | Redefine objeto da `main` | Altera tabela da `main` |
|---|---|---|
| `20261215120000` Solo | nenhum | nenhuma |
| `20261215190000` Fechamento | `app.enforce_state` (exceção nomeada do aceite) | nenhuma |
| `20261216100000` telas | nenhum (descarta `closing_board`, criada na migration anterior da própria cadeia) | nenhuma |
| `20261216150000` sinal | nenhum | `payment_attempts` + coluna `checkout_url` anulável, com CHECK |
| `20261216200000` Central de Links | nenhum | nenhuma |
| `20261217100000` Canal | `app.export_sections`, `app.guard_booking` (compatíveis; o rollback restaura as versões anteriores e é testado) | nenhuma |

Nenhum `DROP` de objeto da `main`, nenhum `TRUNCATE` e nenhum `DELETE` fora de corpos de função.

## 3. Grupos de liberação (ordem e critérios)

| Grupo | Conteúdo | Commits novos | Migrations | Risco | Depende de | Estado |
|---|---|---|---|---|---|---|
| **R0** | `main` inteira (Etapa 2, Etapa 3 adaptativa, materiais e margem, carteira, Etapa C só docs e ferramentas) | 51 | nenhuma pendente (9 já hospedadas) | **médio**: telas e regras novas chegam à produção, mas o banco já as suporta; dependências idênticas | nada | **pronto para decisão**: CI verde na `main`; falta o smoke pós-deploy |
| **R1** | Solo: modalidades e medição (#116) | +3 | `20261215120000` (aditiva) | baixo | R0 | CI verde (`e196acf`) |
| **R2** | Fechamento, Link de Aceite, sinal, resultado (#117–#120) | +11 | `20261215190000`, `20261216100000`, `20261216150000` | médio (toca `enforce_state` e `payment_attempts`) | R1 | CI verde (`b607fc0`); sem provedor de pagamento: sinal só gera pedido de cobrança, sem cobrança real |
| **R3** | Central de Links e Documentos (#122) | +5 | `20261216200000` | baixo (tabelas e funções novas) | R2 | CI verde (`a9b97c8`) |
| **R4** | Canal operacional do cliente (#124) e consolidação (#126) | +4 (+2) | `20261217100000` | médio (redefine `guard_booking` e `export_sections`) | R3 | CI verde (`4dde05b`, `4043758`) |
| **Infra** | agregadores de CI (#112), Preview sem banco (#114) | independentes da cadeia | nenhuma | baixo | nada | abertos, CI próprio |

Cada grupo se integra na ordem R0 → R4. Um grupo só entra quando o anterior está **integrado, aplicado no banco hospedado e implantado** (ou explicitamente dispensado), e é por isso que a distância deixa de crescer: depois de R0, a produção fica a no máximo uma PR de distância por passo.

### Critérios objetivos de liberação por grupo

1. CI verde no SHA exato que será integrado (todos os checks, incluindo `resultado`).
2. Antes da migration: `python3 tools/drift_check.py ledger <hospedado.json>` sem pendência inesperada; `python3 tools/migration_check.py gate <base>` com 0 problemas; teste de desfazer e refazer da migration quando houver rollback (`tests/test_channel_rollback.py` para o R4).
3. Aplicação da migration no hospedado **sempre antes** do deploy do código que a usa (o código antigo ignora objetos novos; o novo exige a migration).
4. Depois: impressão digital do hospedado (`tools/drift/fingerprint.sql`, só SELECT) comparada com a do banco construído das migrations (`drift_check.py compare`) sem divergência.
5. Smoke pós-deploy: entrar, abrir a ficha de um cliente, criar e cancelar um agendamento, abrir uma cobrança e uma ordem, conferir `/aceite/<inválido>` e `/link/<inválido>` (resposta uniforme, noindex, sem sessão) e `get_runtime_errors` sem erro novo.
6. Rollback de aplicação: Vercel reverte para o deployment anterior (`isRollbackCandidate`); as migrations são aditivas e o código anterior as ignora, então o banco não precisa voltar. Rollback de banco só com o arquivo `rollbacks/` correspondente e somente se não houver dado dos tipos novos.

### Feature flags e ativação

As capacidades novas nascem no catálogo `features` por migration e são resolvidas por empresa (`tenant_features`, `app.feature_effective`): publicar o código não ativa o recurso para uma empresa que não o tem. Os links só existem quando a empresa gera um; a fila de mensagens só enfileira e **nada é enviado** enquanto não houver provedor.

## 4. O que ainda impede cada passo (verdadeiro, não previsível)

- **R0 a R4:** merge e deploy dependem de autorização do proprietário; a aplicação das seis migrations no hospedado também. Nenhum bloqueio técnico aberto.
- **R2 em diante, uso real:** cobrança e pagamento reais dependem de provedor e credenciais (decisão externa); aceite e termos dependem da revisão jurídica já registrada no Roadmap.
- **R4 em diante, mensagens reais:** dependem de provedor de WhatsApp, e-mail e SMS.

## 5. Próximo marco

R0: deixar a `main` pronta para o deploy, com o smoke da seção 3 escrito como checklist e executado em Preview (sem banco, conforme #114). Depois, uma PR por grupo, na ordem acima, sem acumular.
