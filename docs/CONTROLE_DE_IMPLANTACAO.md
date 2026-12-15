# Controle de implantação: código × banco × produção

Atualizado em 2026-12-11 (após o merge da PR #102); **§8 (nivelamento de infraestrutura) em 2026-12-15**; **§6 atualizado em 2026-12-12** (medição pós-PR #107, com a origem das aplicações no banco). Só o que foi **medido** nesta data entra como fato; o resto está marcado. As tabelas dos §1 e §2 refletem 2026-12-11; o estado de 2026-12-12 está no §6.

## 1. Ambientes reais (não há homologação separada)

| Ambiente | O que é | Estado medido (2026-12-11; o de 2026-12-12 está no §6) |
|---|---|---|
| Desenvolvimento | sandbox da sessão: PostgreSQL **16** descartável + testes; CI do GitHub com PostgreSQL **17** | `main` = `1b137b8` |
| Banco hospedado | projeto Supabase único `bortys-teste` (PG 17.12), com dados sintéticos, uma empresa | 69 migrations; última `20261210170000` |
| Produção (aplicação) | projeto Vercel `bortys`, deploy de produção | commit `89dcb5f` (2026-12-09), ou seja, **33 commits atrás da main** |

O modelo é de um repositório, um projeto Vercel e um projeto Supabase. Logo, **o banco hospedado é compartilhado pela aplicação de produção e pelos testes externos**: toda migration aplicada nele já vale para a produção. É por isso que cada migration precisa ser compatível com a versão da aplicação que está no ar (expandir antes, contrair depois). Não existe um segundo projeto Supabase de homologação; a "homologação" é a CI (PG17 descartável, ataques contra um Supabase descartável de verdade e e2e no navegador) mais a conferência no banco hospedado descrita abaixo. Criar um ambiente separado exigiria projeto novo (despesa/estrutura), decisão sua.

## 2. Levantamento (2026-12-11)

**Migrations:** repositório 69, hospedado 69, nenhuma pendente, nenhuma extra, nenhum nome divergente. As três últimas (`custom_fields`, `activity_presets`, `automation_rules`) **já estão aplicadas** no banco hospedado, embora a sessão de desenvolvimento nunca as tenha aplicado; a origem dessa aplicação não está registrada no repositório (ver §5).

**Esquema real × esperado:** a impressão digital do catálogo (576 funções, 1323 colunas, 1011 restrições, 457 índices, 362 gatilhos, 81 políticas, 137 tabelas com RLS, 69 permissões de tabela) é idêntica entre o banco construído das migrations e o hospedado. Comentários de linha dentro de funções são ignorados na comparação: quatro funções de compras (`receive_purchase_order`, `bill_purchase_receipt`, `payables_overview`, `app.guard_payable_ledger`) diferem só por comentários, porque a migration de compras foi aplicada por uma versão sem eles. É ruído, mas mostra que "conteúdo idêntico" de um arquivo não é garantia sem esta verificação.

**Commits na main que não estão em produção:** 33, 89 arquivos, +7,4 mil linhas, desde `89dcb5f`.

**Funcionalidades concluídas e ainda não implantadas na aplicação** (o banco já as suporta):
- Etapa 3A: materiais por ordem de serviço, baixa de estoque, custo real e margem (migration `20261210122536`).
- Janela de idempotência e classificação de repetição do e-mail (`122523`, `124417`) e jitter do outbox (`001226`).
- Inventário de segurança, filas e outbox (Etapa 2).
- I-1 campos configuráveis, I-2 presets de atividade, I-3 automações por evento, e F3 registro de entidades extensíveis, com as telas correspondentes.
- Correção do `purge_customer` (orçamento enviado) e tratamento de tarefas de automação na exclusão e na exportação do titular.

**Dependências migration → funcionalidade:** `122536` → telas de materiais, custo e margem; `150000` → campos configuráveis (cliente, ordem e item de catálogo); `160000` → presets (depende de `150000`: aplica definições e receitas); `170000` → automações (depende de `150000` pelos eventos do registro, e recria `customer_data_export`/`purge` do ciclo de titulares). A ordem por versão já respeita essas dependências.

**Compatibilidade entre versões:** `schema_check.py gate 89dcb5f` (esquema atual contra o da produção) só encontrou entidades, relações e campos **novos**; nenhum removido ou alterado de forma incompatível; `migration_check.py gate 89dcb5f` com 0 problemas. Portanto a aplicação de produção atual convive com o esquema atual. **Não verificado:** a suíte e2e da versão antiga contra o esquema novo, e o efeito de funções recriadas (por exemplo, o tratamento de repetição de e-mail) sobre o comportamento da versão antiga em uso real. Risco residual baixo, mas é uma suposição até esse teste existir.

**Segurança do banco hospedado (consultor do Supabase):** pendente apenas a proteção contra senha vazada (exige plano Pro). Os demais avisos estão em `docs/` de segurança; este levantamento não os reabre.

## 3. O ciclo (cada entrega pequena percorre tudo)

1. **Migration e versão:** arquivo com versão de 14 dígitos; compatível com a aplicação em produção (aditiva primeiro).
2. **Descartável:** testes de banco, sabotagens, ataques e e2e na CI; `migration_check` e `schema_check` verdes.
3. **Banco hospedado (somente o que a CI aprovou):** aplicar com `apply_migration` pelo número exato; **sem** SQL solto. Uma migration por vez, com a versão do arquivo.
4. **Conferência no banco:** `python3 tools/drift_check.py local out.json` e a mesma consulta de `tools/drift/fingerprint.sql` (somente SELECT) no hospedado; `python3 tools/drift_check.py compare out.json hospedado.json` deve dar "sem divergência"; mais `ledger` para o histórico. Depois, os testes de leitura que a migration pede (RLS, permissões, gatilhos, funções) por consulta de catálogo, sem alterar dados.
5. **Promoção à produção:** deploy da aplicação pelo SHA exato da `main`, **somente com sua autorização específica para aquele SHA**. Antes, confirmar a CI da `main` verde e que a aplicação nova é compatível com o banco já migrado.
6. **Registro:** atualizar este documento (tabela do §2) e o Roadmap no mesmo envio.

Regras: nenhuma escrita em produção ou no banco hospedado sem a autorização aplicável; migrations não se acumulam (se uma entrega fica pronta, o banco e a aplicação seguem juntos na mesma janela); toda aplicação no banco é rastreada por nome, versão e conferência de impressão digital.

## 4. Ferramentas

- `tools/drift_check.py ledger <migrations_hospedadas.json>`: pendentes, extras e nomes divergentes (saída do `list_migrations`).
- `tools/drift_check.py local <saida.json>`: sobe PostgreSQL descartável, aplica todas as migrations e grava a impressão digital (`PG_BIN` aponta o PostgreSQL).
- `tools/drift/fingerprint.sql`: a mesma impressão digital, só leitura, para rodar no banco hospedado (o shell da sessão não alcança o Supabase; usa-se MCP ou SQL Editor).
- `tools/drift_check.py compare <local.json> <hospedado.json>`: sai com 1 se houver divergência. Aceita a saída bruta do MCP.

## 5. Pontos abertos

- **Quem aplicou `150000/160000/170000` no hospedado:** o registro não é o de `apply_migration` (sem `created_by`, versão igual à do arquivo). O conteúdo confere com o repositório. Em 2026-12-12 (§6) formulou-se uma **hipótese não comprovada** (aplicação disparada pelo merge, via integração Supabase↔GitHub); para essas três não há log (anteriores à janela consultada), só o formato igual do registro e a data do merge da PR #102 (2026-12-11 às 19:22 UTC). Autoria e mecanismo seguem **não identificados**.
- **Ambiente de homologação:** decidir se basta a CI mais o banco único (situação atual) ou se um segundo projeto compensa a despesa. Enquanto for único, vale a regra de compatibilidade do §1.
- **CI instável por fora:** o repositório de pacotes da Microsoft, presente na imagem do runner, devolveu 403 e derrubou jobs de banco duas vezes hoje (infraestrutura, não código). Os fluxos agora removem essa fonte antes do `apt`.

## Decisão de infraestrutura (2026-12-11) e origem das três migrations

**Decisão do responsável:** um único projeto Supabase (o atual) e um único projeto Vercel até o Bortys estar construído, validado e perto do mercado; só então upgrade de planos e avaliação de homologação separada. Até lá: Supabase atual = banco principal; PostgreSQL local = desenvolvimento; PostgreSQL descartável na CI = testes. **Todo ato no banco hospedado é ato de produção**: só com autorização específica, pela versão exata, aditivo e compatível com o app implantado.

**Origem das migrations `150000`, `160000`, `170000` (investigado, sem causa fechada):** no registro do hospedado (`supabase_migrations.schema_migrations`) as 6 migrations anteriores aplicadas por `apply_migration` trazem `created_by` = e-mail da proprietária e versão gerada por carimbo de data. As três em questão têm `created_by` **vazio** e a **versão idêntica à do arquivo do repositório**, sem `idempotency_key`. Isso as distingue do caminho `apply_migration`: foram registradas por outro meio (aplicação direta com a versão do arquivo, p.ex. CLI ou SQL com inserção no registro). O conteúdo aplicado é equivalente ao do repositório (impressão digital do catálogo sem divergência). O registro não guarda quem nem de onde; não há como provar mais sem o log de auditoria do projeto (não acessível por aqui). Efeito prático: nenhum dano; regra daqui em diante: **toda aplicação usa `apply_migration` pelo nome exato e é anotada neste documento com data, versão do commit e resultado do `drift_check`**.

## 6. Medição de 2026-12-12 e origem das aplicações das migrations da carteira

Medido em 2026-12-12 (somente leitura; nada foi aplicado, implantado ou alterado nesta verificação).

| Item | Estado medido |
|---|---|
| `main` | `02ec2c4f81e15af38578d000abfdcb93988d11c8` (PR #107, mergeada em 2026-12-12 às 19:35:18 UTC) |
| Banco hospedado | 71 migrations; última `20261212000000` (`wallet_closure`); `20261211200000` (`customer_wallet`) também aplicada; lista de versões+nomes idêntica à do repositório |
| Esquema | impressão digital do catálogo **idêntica** à construída das migrations da `main` nas 8 categorias (colunas 1387, restrições 1077, funções 622, índices 488, políticas 81, RLS 141, grants 69, gatilhos 379); local em PG16, hospedado em PG 17.12; **não cobre dados, configuração de Auth nem Storage** |
| Dados da carteira | 0 instrumentos, 0 movimentos, 0 eventos de serviço; 1 empresa, 8 usuários (sintéticos) |
| Agendador | job `bortys-wallet-expiry` (diário, 05:25 UTC) **ativo** no hospedado, criado pela `customer_wallet`; sem instrumentos, portanto sem efeito |
| Produção (aplicação) | Vercel em `89dcb5f`, **37 commits atrás** da `main`; nenhuma tela ou ação da carteira está implantada |

**Origem das aplicações (investigação de 2026-12-12): fatos, hipótese e confirmação pendente.**

*Fatos comprovados por registros do banco e do GitHub:*
- `20261211200000_customer_wallet`: uma sessão do usuário `postgres` no banco, iniciada em **2026-12-12 03:46:22 UTC**, que executou o preâmbulo do registro de migrations (`CREATE SCHEMA IF NOT EXISTS supabase_migrations` e ajustes em `schema_migrations`) e as instruções do arquivo. A PR #106 foi mergeada às **03:45:47 UTC**, cerca de 36 s antes.
- `20261212000000_wallet_closure`: sessão análoga, iniciada em **2026-12-12 19:35:54 UTC**, com o mesmo preâmbulo e o texto do arquivo. A PR #107 foi mergeada às **19:35:18 UTC**, cerca de 36 s antes.
- Nos dois commits de merge consta a verificação **"Supabase Preview"** do aplicativo `supabase` no GitHub, concluída na mesma janela de segundos (03:46:17–03:46:24 e 19:35:49–19:35:55 UTC).
- Na janela de logs consultada (2026-12-11 20:02 UTC a 2026-12-12 20:00 UTC) **não foi identificado outro processo de DDL** além dessas duas sessões.
- No `schema_migrations`, as duas linhas têm `created_by` vazio, versão igual à do arquivo e sem `idempotency_key`. Esse formato é o de 59 das 71 migrations; as 12 aplicadas por `apply_migration` trazem o e-mail da proprietária em `created_by` e versão por carimbo de data.
- O repositório não contém workflow que aplique migrations (`app.yml` e `auditoria.yml`).
- As duas PRs constam como mergeadas pela conta `gusborba9-star` na API do GitHub.
- Documentação anterior: o [ADR-0012](onda-1/adr/ADR-0012-banco-unico-provisorio-e-migracoes.md) (aprovado em 2026-12-01) descreve a integração Supabase↔GitHub como o mecanismo de entrega das migrations ao banco principal e registra, em 2026-12-06, uma aplicação sem passo manual minutos depois do merge da PR #72. Isso mostra que o mecanismo foi **desenhado e já observado antes**; **não** prova que foi ele quem aplicou as duas migrations da carteira.

*Hipótese mais provável (não comprovada):* a integração Supabase↔GitHub aplicou as migrations quando o merge chegou à `main`. É a explicação que melhor combina com a proximidade de cerca de 36 s, o mesmo padrão de sessão, a verificação "Supabase Preview" na mesma janela e o ADR-0012, mas **nenhum registro consultado nomeia o mecanismo**: os logs do Postgres não identificam a ferramenta cliente e o painel de integrações não é legível pelas ferramentas desta sessão. A associação das migrations `150000/160000/170000` ao mesmo mecanismo é mais fraca, porque ocorreram antes da janela de logs (só o formato do registro é igual e o merge da PR #102 foi em 2026-12-11 às 19:22 UTC).

*Confirmação ainda necessária (não feita):* abrir o painel do Supabase (Integrations → GitHub: se o repositório está conectado, qual a branch de produção e se a aplicação automática de migrations está ligada) e as configurações de aplicativos instalados do repositório no GitHub. Sem isso, outros mecanismos ou clientes com a mesma conexão não ficam excluídos.

*Autoria:* **não identificada.** Os registros mostram apenas que as aplicações ocorreram cerca de 36 s depois dos merges das PRs #106 e #107 (mergeadas pela conta `gusborba9-star`); isso é coincidência temporal, e o **mecanismo executor ainda não foi identificado**, assim como quem ou o que executou o DDL. Nenhuma atribuição a pessoa, ferramenta de IA ou sessão anterior é sustentada pelas evidências; essas hipóteses ficam **não confirmadas**.

**Governança: decisão pendente, nada alterado.** Se a hipótese se confirmar, todo merge na `main` com arquivo em `supabase/migrations/` é aplicado sozinho no banco único, antes de qualquer autorização específica, o que diverge da regra do §3 (aplicar só após autorização, pela versão exata). O ADR-0012 já anota que torná-lo controlado exige desligar a implantação automática no painel do Supabase, ação do responsável. **A aplicação automática precisa ser investigada** e a decisão de governança (manter, restringir ou desligar) **está pendente do responsável**. Até lá não há autorização para desligar integrações, alterar configurações do Supabase, alterar permissões do GitHub, aplicar migrations ou fazer deploy, e nada disso foi feito. A PR #108 não traz migration.

Estado por camada da carteira em 2026-12-12: código **integrado na `main`**; migrations **aplicadas no banco hospedado** (aplicadas cerca de 36 s depois dos merges das PRs #106 e #107; mecanismo executor e autoria não identificados; a integração Supabase↔GitHub é a hipótese mais provável, não um fato comprovado); aplicação **não implantada na Vercel**; **não homologada** com usuário real; **não liberada para uso real**.


## 7. Etapa C — backup e restauração verificáveis (2026-12-14)

Estado real, sem confundir os níveis: **IMPLEMENTADA** e **TESTADA** (PostgreSQL 17.12: 64 testes; Supabase local real, CLI 3.6.0: 52 verificações com Auth, TOTP, Storage e pg_cron reais; volume: 5 verificações; autoteste do verificador) no CI do GitHub, que passa a rodar também no próprio PR #111; **HOMOLOGADA** no escopo local/CI; **não INTEGRADA** (PR #111 aberto, sem merge, `main` intacta); **não IMPLANTADA** (scripts operacionais, sem migration nem deploy). Nenhuma execução no Supabase hospedado nem na Vercel. É backup lógico do Postgres, não backup integral do projeto Supabase: binários do Storage, Auth externo, Edge Functions, secrets e PITR ficam fora. Detalhes, SHAs, execuções de CI e pendências: `etapa_c/RELATORIO_FINAL_ETAPA_C.md` e `etapa_c/ESTADO_ETAPA_C.md`. Pendências externas: comparar papéis e extensões do hospedado (leitura), primeira conexão e primeiro backup no hospedado, e o merge, cada um só com autorização específica.

## 8. Nivelamento integrado GitHub × Vercel × Supabase (2026-12-14/15)

Medido só em leitura (nada foi aplicado, implantado ou gravado no Supabase hospedado nem na Vercel). Níveis: **IMPLEMENTADO**, **TESTADO**, **HOMOLOGADO**, **INTEGRADO**, **IMPLANTADO** não se confundem.

### 8.1 Inventário de ambientes (finalidade documentada)

| Ambiente | Identificação | Finalidade (fonte) | Dados |
|---|---|---|---|
| Supabase `bortys-teste` | `hexapzvbhqqlpuglbjla`, sa-east-1, PG 17.12, ACTIVE_HEALTHY | banco **único e definitivo provisório** da Bortys (ADR-0012); recebe só dado sintético | 8 usuários de teste, 33 MB, Storage vazio (sem buckets), 0 Edge Functions, 8 jobs de pg_cron |
| Supabase `IleConecta` | `filsjhnfrpnqukedlkhf`, us-east-1, PG 17.11 | **outro produto** (Ilê Conecta); fora do escopo da Bortys, **não tocado** | não inspecionado |
| Vercel `bortys` | `prj_Yo1izBUEPHWGQU5QtSfJDkqkYlp9`, Next.js, Node 24, `gru1` | aplicação Bortys; `ssoProtection: all` (nada público); deploy automático só em `previa/**` (`web/vercel.json`) | variáveis `SUPABASE_URL`/`SUPABASE_PUBLISHABLE_KEY` em Production e em Preview, ambas apontando para o banco único (ADR-0012); nenhuma chave secreta |
| Vercel `ile-conecta`, `tysvora` | outros produtos | fora do escopo; **não tocados** | — |
| GitHub `gusborba9-star/Bortys-` | público; `main` protegida por ruleset | fonte única do código, CI e migrations | secret scanning e push protection ligados |

Production e Preview compartilham o mesmo banco sintético: **não há isolamento entre eles**, por decisão registrada (ADR-0012). Dado real em Preview continua proibido até a separação de ambientes (itens obrigatórios do ADR-0012).

### 8.2 GitHub: proteção da `main`
- A leitura anterior ("required status checks: enforcement off") estava errada: a API de proteção clássica responde "Branch not protected" porque a proteção é um **ruleset** (id 28759445), **ativo**, sem bypass: bloqueia exclusão e force-push, exige PR e o check `resultado`.
- **Falha real encontrada:** `app.yml` e `auditoria.yml` tinham, cada um, um job chamado `resultado`; o contexto exigido era ambíguo (dois checks com o mesmo nome) e **`etapa-c-validacao` não era exigido**, então uma falha dela não bloquearia o merge.
- **Correção (PR #112):** agregadores com nome único por workflow: `resultado` (`app`, mantido para não quebrar a proteção atual), `resultado-auditoria` e `resultado-etapa-c` (novo; depende dos três jobs da Etapa C); `etapa-c-validacao` também roda em push na `main`. `tools/ci_governance_check.py` (na CI, com autoteste negativo de cada regra) garante agregadores únicos e completos com `if: always()`, actions por SHA de 40 hex, `permissions: contents: read`, sem filtro `paths` em pull_request e sem `latest`.
- **Estado esperado do ruleset:** `.github/rulesets/main.json` (exige `resultado`, `resultado-auditoria` e `resultado-etapa-c`, GitHub Actions, com `strict_required_status_checks_policy` ligado; sem bypass; recuperação administrativa = editar o ruleset, ação auditada do dono). `tools/ruleset_check.py` compara o ruleset ativo com esse arquivo e com os nomes reais dos jobs (só leitura).
- **NÃO aplicado:** a conexão desta sessão não tem permissão de escrita em rulesets (HTTP 403 do proxy). Hoje o ruleset ativo exige só `resultado` e `strict` desligado, então **a Etapa C ainda não é exigida para merge**. **Pendente do responsável (2 minutos):** Settings → Rules → Rulesets → `main` → Edit → em "Require status checks" acrescentar `resultado-auditoria` e `resultado-etapa-c` (fonte GitHub Actions) e ligar "Require branches to be up to date before merging"; depois `python3 tools/ruleset_check.py` deve imprimir "IGUAL ao esperado".
- Não verificável por esta conexão (a ferramenta bloqueia a API de Actions/segredos/colaboradores): permissões padrão do `GITHUB_TOKEN` no repositório, aprovação de workflows de forks, lista de secrets e variáveis. Os workflows não usam secrets nem `GITHUB_TOKEN` com escrita (todos `contents: read`). **Pendente do responsável:** conferir em Settings → Actions → General que o padrão é "Read repository contents" e em Settings → Code security que Dependabot alerts está ligado (hoje desligado; o `dependabot.yml` agenda atualizações mensais, e a ferramenta não consegue ligar alertas).

### 8.3 Supabase `bortys-teste` (somente leitura)
- **Migrations:** repositório 71 = hospedado 71, versão e nome idênticos.
- **Segurança (catálogo):** 0 funções `SECURITY DEFINER` sem `search_path`; 0 permissões de tabela para `anon`; RLS ligado em 135 das 141 tabelas de `public`/`app`; as 6 sem RLS são registros internos de `app` (`block_registry`, `closing_transitions`, `quota_locks`, `state_initial`, `state_transitions`, `write_grants`) sem nenhuma permissão para `anon`/`authenticated`; 0 chaves estrangeiras sem índice.
- **Avisos do Supabase (4 grupos):** (a) `anon` executa 5 funções `SECURITY DEFINER` (`public_profile`, `public_booking_slots`, `public_booking_status`, `request_public_booking`, `request_public_contact`): **intencional** (perfil e agendamento públicos; cobertas por `test_public_*`, `test_isolation` e pelo registro de contratos); (b) `authenticated` executa funções `SECURITY DEFINER`: desenho do projeto (RPC com checagem de papel dentro da função; revisadas em `restore_reviewed_rpc_authenticated_execute`); (c) 95 tabelas com RLS e sem política: **intencional**, acesso só por RPC (negação por padrão); (d) **proteção contra senha vazada desativada** (Auth): configuração externa, pendente do responsável (recurso do plano Pro, ver §8.6).
- **Migrations automáticas:** o ramo `main` do Supabase está ligado ao Git (`git_branch: main`); a integração aplica ao banco, sem passo manual, toda migration que entra na `main` (ADR-0012 e §6). Isso **contradiz** a regra "SQL em produção só com autorização específica" e não é controlável por API: **pendente do responsável**: desligar a aplicação automática no painel (Integrations → GitHub). Enquanto isso, a única barreira é o ciclo do §3 (CI verde e revisão antes do merge) e `tools/migration_check.py`.
- **Logs (24 h):** 4.284 linhas de `postgres_logs`, todas de severidade LOG (0 ERROR/FATAL); alertas e retenção além do padrão não configurados.
- **Auth/Storage/Edge:** 8 usuários sintéticos; sem buckets nem objetos; sem Edge Functions (a aplicação roda na Vercel); MFA/SMTP/URLs não são legíveis por esta conexão (não verificado).

### 8.4 Vercel `bortys` (somente leitura)
- Produção em `89dcb5f` (2026-12-09), **51 commits atrás da `main`** (era 33 em 2026-12-11); promoção só com autorização específica para o SHA (§3). Último deploy READY; **0 erros de runtime em 7 dias**.
- Deploys da `main` desligados (`deploymentEnabled`), só `previa/**` publica sozinho: proteção contra publicação acidental confirmada. `ssoProtection: all`; sem domínio próprio (apenas `*.vercel.app`); **firewall: a regra "Limite de envios por IP" existe (POST em `/login`, `/convite`, `/canal`, `/compartilhados`), mas com ação `log` e sem limite de taxa, portanto NÃO bloqueia**; as regras gerais (SQLi, XSS, RCE) também estão só em `log`. `docs/onda-2/02-hospedagem.md` previa limite de 10 requisições por IP em 300 s com resposta 429. Passar para limite de taxa altera o comportamento do login: **depende de autorização específica** (e é obrigatório antes de acesso externo).
- Variáveis: valores criptografados, não lidos; nenhuma chave secreta no frontend (a chave `PUBLISHABLE` é pública por desenho).

### 8.5 Cadeia completa (o que está e o que não está comprovado)

| Elo | Estado | Evidência |
|---|---|---|
| Alteração de código → workflows esperados | **INTEGRADO** | PR dispara `app`, `auditoria`, `etapa-c-validacao` sem filtro de caminhos |
| Validação obrigatória bloqueia merge inválido | **parcial**: bloqueio por `resultado` TESTADO (§8.8); Etapa C e `strict` dependem da edição do ruleset | `tools/ruleset_check.py` |
| `main` → rastreabilidade | **INTEGRADO** | merge `c762217`, PRs numerados, histórico linear de commits assinados por sessão |
| Vercel identifica o commit certo | **INTEGRADO** | `githubCommitSha` nos deploys; produção em `89dcb5f` |
| Preview × Production → banco | **não isolados** | mesmo banco sintético (ADR-0012) |
| Migrations rastreáveis e controladas | **PARCIAL** | rastreáveis (71 = 71); **aplicação automática pela integração** (pendência do responsável) |
| Auth/permissões | **TESTADO** (CI com Supabase local real) e **não homologado** no hospedado/Vercel | |
| Logs entre app, infra e banco | disponíveis (Vercel runtime errors: 0 em 7 dias; Supabase: 0 ERROR em 24 h) | sem alertas configurados |
| Recuperação | **IMPLEMENTADA e TESTADA** (Etapa C, local); **não executada no hospedado** | `etapa_c/`; 3A/3B pendentes |

### 8.6 Riscos (criticidade)
| Risco | Criticidade | Tratamento |
|---|---|---|
| Aplicação automática de migrations na `main` sem autorização específica | **Alto** | desligar no painel do Supabase (responsável); até lá, ciclo do §3 |
| Sem backup real nem plano com cópia/PITR (Supabase gratuito); Etapa C nunca rodou no hospedado | **Alto** (crítico antes de dado real) | 3A/3B com autorização; plano Pro antes dos pilotos |
| Preview e Production no mesmo banco; produção 51 commits atrás | Moderado | decisão do ADR-0012; promoção por SHA |
| Etapa C não exigida para merge e `strict` desligado | **Alto** | nomes únicos e `main.json` prontos; edição do ruleset é do responsável (§8.2) |
| Dependabot alerts desligado; permissões de Actions não verificáveis | Moderado | pendência do responsável |
| Firewall do login em modo `log` (sem limite de taxa) | Moderado (Alto antes de acesso externo) | alteração depende de autorização específica |
| Senha vazada (HIBP) desativada; sem alertas | Moderado | plano Pro (Auth) e alertas antes de acesso externo |
| 6 tabelas internas sem RLS, 12 tabelas de `app` sem FORCE RLS | Baixo | sem permissão de API; revisar na auditoria de segurança |

### 8.8 Testes do bloqueio de merge (GitHub)
- **Incompleto:** PR #112 com checks em andamento: `mergeable_state = blocked` (o merge não foi tentado; a prova é o estado informado pelo GitHub).
- **Falha real:** PR descartável #113 (erro de tipos proposital; fechada sem merge): execução com `resultado` **failure**, jobs `tipos, lint, testes…`, `ataques no navegador`, `ataques contra um Supabase descartável` e as 4 `sabotagens` vermelhos, `mergeable_state = blocked`.
- **Aprovada:** PR #112 com os três agregadores `resultado`, `resultado-auditoria`, `resultado-etapa-c` em sucesso: `mergeable_state = clean`.
- **Antes da correção** (main `667f81e` → merge da #111): dois checks com o nome `resultado` e nenhum exigindo a Etapa C.
- **Não testável aqui (ruleset):** o bloqueio por `resultado-auditoria`/`resultado-etapa-c` só passa a valer depois que o responsável editar o ruleset (§8.2). O branch `teste-bloqueio-merge` ficou no remoto (a ferramenta não deleta branches): **excluir pelo GitHub**.

### 8.9 Preparação do primeiro backup real (3A leitura e 3B backup) — nada foi executado
- **Origem inequívoca:** projeto `bortys-teste`, ref `hexapzvbhqqlpuglbjla`, sa-east-1, PostgreSQL 17.12 (idêntico ao local; papéis e extensões idênticos: `etapa_c/ensaio/ci_resultados/COMPAT_LOCAL_X_HOSPEDADO.txt`). O outro projeto Supabase da conta (`IleConecta`) **não** é origem.
- **Escopo do que será copiado** (lógico, não é backup integral do projeto): public, app, auth, metadados do storage, supabase_migrations, papéis/ACL/donos, extensões, lista de pg_cron. **Fora:** binários do Storage (hoje 0 buckets, 0 objetos), Edge Functions (0), secrets, configuração do Auth (MFA, SMTP, URLs, senha vazada), domínios e Vercel, senhas dos papéis, PITR (o plano atual não oferece).
- **Pronto e testado localmente:** `etapa_c/backup_full.sh` (snapshot `pg_export_snapshot`, `INCOMPLETO` até o fim, SHA-256 e manifesto, cifra age), `restore_verify.sh` (destino descartável comprovado, verificação linha a linha), `verify.sql`; 64 testes PG17, 52 Supabase local real, volume 5, negativos.
- **Roteiro:** `etapa_c/ROTEIRO_VALIDACAO_LOCAL.md` (3A: conexão pelo Session pooler com `PGSSLMODE=require` e `PGPASSFILE` 0600, só `select version()`, `pg_is_in_recovery()`, `current_user`, `pg_extension`, tamanho e `pg_export_snapshot()` sem ler tabelas).
- **O que só o responsável pode fornecer (credenciais nunca em argumentos, logs nem repositório):** senha do banco (`PGPASSFILE`), par de chaves age (privada guardada fora da origem), local de armazenamento separado da origem. **Pergunta aberta que só a 3A responde:** o papel `postgres` do Supabase hospedado não é superusuário; ainda não está provado que ele lê `auth` e `storage` no `pg_dump`.
- **Autorizações distintas:** 3A (conexão somente leitura) e 3B (primeiro backup, gera artefato sensível); nenhuma foi dada.

### 8.10 Supabase 3A — diagnóstico somente leitura (preparado, testado local, NÃO executado no hospedado)
- **Ferramenta:** `etapa_c/diagnostico_3a.sh` + `.sql`. Sessão forçada a somente leitura e conferida no servidor; sem leitura de linhas de negócio; veredito `OK` (0) ou `BLOQUEIO` (3). Testes D1–D4 no ensaio: papel mínimo conclui; `PGOPTIONS` tentando desligar o somente-leitura não funciona; papel insuficiente é barrado com os motivos; o papel mínimo não consegue gravar.
- **Permissão mínima:** `LOGIN` + `BYPASSRLS` + membro de `pg_read_all_data` (sem superusuário, sem `CREATE`). No hospedado o papel `postgres` (não superusuário, `bypassrls`, membro de `pg_read_all_data`) tem SELECT em `auth.users`, `auth.identities`, `auth.refresh_tokens`, `auth.mfa_factors`, `storage.objects`, `storage.buckets` e `supabase_migrations.schema_migrations` (**privilégio comprovado por `has_table_privilege`; leitura por `pg_dump` ainda não comprovada, só a 3B/3A real comprova**). Não pedir chave `service_role` nem credencial administrativa da plataforma.
- **Verificado hoje no hospedado (consultas somente leitura pela ferramenta do projeto, 2026-12-15):** migrations repo 71 = hospedado 71; nove papéis dinâmicos e extensões (btree_gist, pg_cron, pg_stat_statements, pgcrypto, plpgsql, supabase_vault, uuid-ossp) iguais ao local; 141 tabelas em public/app, 135 com RLS; 0 funções SECURITY DEFINER sem `search_path`; 0 grants de tabela para anon; storage 0 buckets/objetos; 8 usuários em auth; 0 large objects, 0 slots, 0 servidores externos, 0 segredos no vault; banco 33 MB; pg_cron 8 jobs.
- **Diferenças do ensaio local (limitações conhecidas):** schemas de plataforma (`auth`, `storage`, `cron`, `vault`, `realtime`, `graphql*`) pertencem a `supabase_admin`, não ao usuário da cópia; existem event triggers da plataforma (`pgrst_*`, `issue_*`) e a publicação `supabase_realtime`, que o `pg_dump` lógico **não** restaura como objetos do usuário; a configuração de Auth (MFA, SMTP, provedores), Edge Functions, segredos e arquivos do Storage ficam fora (já declarado em `LEIAME_ESCOPO.md`). O restauro roda em destino descartável com `supabase_admin`, o que o hospedado não permite.
- **Não verificado:** leitura efetiva por `pg_dump` no hospedado; lista de schemas expostos na API (`db_schemas`) por não ser legível por SQL; limite real de conexões do pooler para o dump.

### 8.11 Supabase 3B — procedimento (NÃO executar sem autorização específica e escrita)
**Pré-requisitos (responsável):** 3A revisada com `veredito|OK`; chave pública age (`age1…`; a privada fica só com ele, fora da origem e fora desta sessão); `PGPASSFILE` 0600 com o papel mínimo; pasta de destino fora do repositório e fora do banco de origem; data, executor e ambiente (`bortys-teste`) informados.
**Passos:** (1) `diagnostico_3a.sh` imediatamente antes; (2) `backup_full.sh` com `BACKUP_AGE_RECIPIENT` público: cria `INCOMPLETO`, snapshot único, cifra tudo ao gravar, gera SHA-256 e manifesto (origem, data, versão do servidor, escopo, contagens); (3) só a remoção de `INCOMPLETO` marca como concluído; (4) cópia cifrada para local externo à origem; (5) conferir SHA-256 do que foi copiado; (6) `restore_verify.sh` em destino **descartável e selado** (nunca a origem), com `verify.sql` aprovando; (7) registrar o que foi e o que **não** foi preservado (Storage binário, Auth config, Edge Functions, segredos, PITR; a origem é Free, sem PITR).
**Critério de aprovação:** `DADOS: APROVADO`, manifesto igual ao da origem, nenhum `INCOMPLETO`, hash conferido. Qualquer falha = backup inválido, nada é declarado como cópia. Sem a restauração aprovada a classificação continua TESTADO (local), nunca HOMOLOGADO.

### 8.12 Seis tabelas `app.*` sem RLS — prova de ausência de acesso indevido (hospedado, somente leitura, 2026-12-15)
Tabelas: `block_registry`, `closing_transitions`, `quota_locks`, `state_initial`, `state_transitions`, `write_grants`.
- **Privilégios:** ACL padrão (somente o dono `postgres`); `has_table_privilege` falso para `anon`, `authenticated`, `service_role`, `authenticator` em select/insert/update/delete/truncate/references/trigger; 0 colunas legíveis por `anon`/`authenticated`; sem ACL padrão de objetos no schema `app`.
- **Exposição de schema:** `anon` sem USAGE em `app`; `authenticated` e `bortys_worker` têm USAGE em `app` (necessário às funções), mas sem privilégio nas seis tabelas.
- **Teste negativo:** bloco que assume cada papel (`anon`, `authenticated`, `service_role`, `authenticator`, `bortys_worker`) e tenta `select` em cada tabela: **30 de 30 tentativas negadas (`insufficient_privilege`)**; o bloco terminou em exceção proposital, portanto nada foi gravado.
- **Conclusão:** sem acesso por papéis de API ou de aplicação; RLS seria defesa em profundidade, não correção de brecha. **Residual:** alguém com papel `postgres`/administrador (dono) lê as tabelas por desenho; uma migration futura que conceda privilégio a essas tabelas as exporia, por isso o item B (não bloqueador) é um teste de contrato que reprove qualquer grant em tabela sem RLS (registrado no Roadmap como melhoria, sem alterar o banco agora).

### 8.13 Vercel `main` × Production (51 commits; Production = `89dcb5f`)
**Classificação (`git diff 89dcb5f..origin/main`: 174 arquivos, +17.629/−151):**
- **Documentação:** 33 arquivos em `docs/` (inclui Blueprint 1.3, Controle de Implantação, matriz de compatibilidade) — sem efeito em runtime.
- **CI e ferramentas:** 3 workflows e 4 arquivos em `tools/`; `etapa_c/` (44 arquivos) — não entram no build da aplicação.
- **Banco/migrations (9 novas):** jitter do outbox, janela de idempotência de e-mail, materiais da ordem de serviço, classificação de retry, campos personalizados, presets de atividade, regras de automação, carteira do cliente e fechamento da carteira. **Todas já estão aplicadas no hospedado** (repo 71 = hospedado 71); a Production atual roda contra um banco mais novo que ela.
- **Aplicação (`web/src`, 44 arquivos):** 29 telas em `app/empresas`, camadas `lib/data`, `email`, `wallet`, `retry`, `payments`, `operations`, `materials`, `custom-fields`, i18n; 7 testes.
- **Dependências/config:** `package.json`, `package-lock.json`, `vercel.json` e `next.config.ts` **sem alteração** → sem risco de build novo por dependência.
- **Incompatibilidades:** `schema_check gate 89dcb5f` e `migration_check gate 89dcb5f`: somente mudanças aditivas/compatíveis, 0 problemas.
- **Precisa de homologação funcional (não só de teste automatizado):** carteira (crédito, vale, sinal, pacote), materiais/baixa de estoque na OS, automações, campos personalizados e fluxos de e-mail com retry.
**Sequência segura (nada foi publicado):** (1) fechar o ruleset (Etapa C exigida) e integrar o PR #112; (2) gerar um Preview da `main` em `previa/**` e rodar a homologação manual das cinco frentes acima com dados sintéticos; (3) conferir `drift_check` (código × banco) e `get_runtime_errors` do Preview; (4) **com autorização específica**, publicar um deploy de Production a partir de commit conhecido da `main`, em um único passo (como o app já é compatível com o banco, não há ordem de migration a respeitar); (5) validar em Production: login, tela inicial, uma venda sintética, carteira, e-mail; erros de runtime em 30 minutos; (6) **rollback:** promover de volta `dpl_3b7q…` (commit `89dcb5f`, candidato a rollback), sem tocar no banco (migrations são aditivas). **Critério de aprovação:** homologação das cinco frentes OK, 0 erros de runtime no Preview, CI verde, autorização escrita. Não publicar “os 51 de uma vez” sem a homologação: o que se publica é um único commit da `main` já homologado.

### 8.14 Segurança e configurações pendentes
| Item | Risco real | Correção | Dependências / impacto | Executável com segurança por mim? |
|---|---|---|---|---|
| Proteção contra senha vazada (Auth) | Médio: usuário pode escolher senha já vazada | Ligar no painel Auth | Recurso de plano Pro; nenhum impacto em dados | Não (painel + plano) |
| Firewall: limite de envios em modo `log` | Médio: tentativas de força bruta em `/login`, `/convite`, `/canal`, `/compartilhados` não são barradas | Regra "Limite de envios por IP" com `rateLimit` 10 req/300 s e ação 429 (docs/onda-2/02-hospedagem.md), POST nas rotas citadas; regras CRS de `log` para `deny` só depois de observar falsos positivos | Pode bloquear usuário legítimo atrás de NAT; reversível pela própria regra | **Não sem sua autorização** (configuração de produção); payload pronto abaixo |
| Dependabot alerts | Médio: vulnerabilidade de dependência não avisada | Ativar alertas e security updates em Settings → Code security | Gera PRs de atualização; `dependabot.yml` mensal já existe | Não (API bloqueada pelo proxy) |
| Permissão padrão do `GITHUB_TOKEN` | Baixo: todos os workflows declaram `permissions: contents: read` e a regra G4 do `ci_governance_check` reprova qualquer desvio | Conferir Settings → Actions → "Read repository contents" | Sem impacto | Não verificável (API bloqueada) |
| Auth MFA/SMTP | Médio: sem SMTP próprio o limite de e-mails do provedor é baixo e o MFA não é obrigatório | Configurar SMTP próprio e política de MFA para administradores | Depende do domínio e do provedor de e-mail | Não (painel + decisões) |
| 6 tabelas sem RLS | Baixo, **provado** (seção 8.12) | Teste de contrato como melhoria B | Nenhum | Sim (já provado; teste de contrato fica no Roadmap) |
| Aplicação automática de migrations ao merge (integração Supabase↔GitHub) | **Alto para a regra "SQL só com autorização"**: o merge aplica no hospedado | Desligar em Integrations → GitHub | Migrations passam a ser aplicadas por procedimento explícito | Não (painel) |
**Payload do firewall (não aplicado):** regra de nome "Limite de envios por IP", condições `method = POST` e `path` casando `^/(login|convite|canal|compartilhados)(/.*)?$`, ação `rate_limit` com janela 300 s, limite 10 por IP, resposta 429, chave por IP.

### 8.15 Ruleset — verificação reforçada e instruções ao responsável
`tools/ruleset_check.py` agora aplica invariantes próprias (enforcement ativo, sem bypass, deleção e force-push bloqueados, PR obrigatório, **todo** agregador `resultado*` dos workflows exigido, fonte GitHub Actions, branch atualizada) além de comparar com `.github/rulesets/main.json`; `--autoteste` (12 casos, no CI) prova que cada violação é detectada. **Instruções (Settings → Rules → Rulesets → main → Edit):** (1) em "Require status checks to pass" adicionar `resultado-auditoria` e `resultado-etapa-c` com a fonte "GitHub Actions" (o `resultado` já existe); (2) marcar "Require branches to be up to date before merging"; (3) salvar; (4) rodar `python3 tools/ruleset_check.py` — esperado "IGUAL ao esperado". Prova de bloqueio: PR #113 (descartável, fechado) com erro deliberado ficou `blocked` com `resultado=failure`; com o ruleset corrigido, a falta ou falha de qualquer dos três agregadores também bloqueia. O PR #112 permanece aberto, sem merge.

### 8.16 Arquitetura definitiva (diretriz de 2026-12-15) — ver ADR-0013
Banco principal = `bortys-teste` (fonte oficial); desenvolvimento e homologação em Supabase/PostgreSQL local descartável com dados sintéticos; **sem segundo projeto hospedado**. Decisão registrada; **pendentes (não ativos):** desligar a aplicação automática de migrations ao merge; Preview sem as credenciais do banco principal. A seção 8.13 deixa de recomendar "Preview da `main` com homologação no hospedado": a homologação passa a ser local/CI. Estados: IMPLEMENTADO e TESTADO (isolamento do desenvolvimento); NÃO implantado (controle de migrations e Preview).

### 8.17 Reconciliação das nove migrations posteriores a `89dcb5f`
Legenda das fontes: **[R]** confirmado pelo repositório (git); **[H]** confirmado no banco hospedado em 2026-12-15 (consulta somente leitura); **[Hist]** histórico anterior, não reconfirmado.
| Migration | Blob git [R] | Entrou na main [R] | Objetos [R] | Registrada no hospedado [H] | `created_by` no registro [H] | Origem da aplicação |
|---|---|---|---|---|---|---|
| 20261210001226 outbox_backoff_jitter | 056744e3e087 | 2026-12-09 | 1 função substituída | sim, nome igual | e-mail do responsável | aplicação feita pela conta do responsável (painel/ferramenta) |
| 20261210122523 email_idempotency_window | 5954e69d4b24 | 2026-12-10 | 1 função + 1 coluna (`email_queue.first_claimed_at`, anulável) | sim | e-mail do responsável | idem |
| 20261210122536 work_order_materials | 4ea4e8fb9c30 | 2026-12-10 | 3 tabelas, 7 funções | sim | e-mail do responsável | idem |
| 20261210124417 email_retry_window_classification | 41a881b5e451 | 2026-12-10 | 1 função substituída | sim | e-mail do responsável | idem |
| 20261210150000 custom_fields | bffbc09726ab | 2026-12-11 | 2 tabelas, 8 funções, colunas `attributes*` com default | sim | **nulo** | **inferência:** integração GitHub ao merge |
| 20261210160000 activity_presets | 978478e5d2da | 2026-12-11 | 4 tabelas, 2 funções | sim | nulo | idem (inferência) |
| 20261210170000 automation_rules | b56f96dc4ce9 | 2026-12-11 | 4 tabelas, 12 funções | sim | nulo | idem (inferência) |
| 20261211200000 customer_wallet | 8406b1c9d147 | 2026-12-12 | 3 tabelas, 35 funções; troca as regras de `receivable_payments` (aceita método/origem `wallet`, torna `ledger_entry_id` opcional) | sim | nulo | idem (inferência) |
| 20261212000000 wallet_closure | 4fb10e02bf9e | 2026-12-12 | 1 tabela, 22 funções, 1 coluna | sim | nulo | idem (inferência) |
- **[H]** O registro hospedado tem as 71 versões com os mesmos nomes do repositório e **não guarda data de aplicação** (colunas: version, statements, name, created_by, idempotency_key, rollback). A data exata só existe no painel/log da plataforma: **não verificado**. `rollback` e `idempotency_key` estão vazios nas nove.
- **[Hist]** "Origem = integração GitHub" para as cinco últimas é inferência pelo `created_by` nulo; a comprovação exige o histórico de deploys da integração no painel (responsável).
- **Não comparado byte a byte:** o texto armazenado em `statements` não foi comparado com o arquivo do repositório (o `drift_check` da Etapa A compara objetos, não texto). Nenhuma correção foi feita no hospedado.

### 8.18 Compatibilidade da aplicação anterior (`89dcb5f`) com o banco atual e rollback
A conclusão anterior ("gates aditivos bastam") foi **revista**: os gates comparam registros e arquivos, não provam que o código antigo funciona contra o banco novo. Prova feita agora por **análise de código + contrato + hospedado**:
1. **Código [R]:** `tools/rollback_compat_extract.py` extraiu do `web/src` de `89dcb5f` 251 funções chamadas por `.rpc()` (com os nomes dos argumentos passados) e 24 tabelas lidas por `.from()` (com as colunas dos `select` literais).
2. **Funções [H]:** das 251, 251 existem no hospedado (0 ausentes, 0 sobrecargas ambíguas), 251 executáveis por `authenticated` ou `anon`, 0 argumento passado desconhecido. 2 acusaram "argumento obrigatório faltando" (`open_receivable`, `open_receivable_plan`): limitação do extrator (o objeto de argumentos é montado com `...common`); **conferido à mão**: o código antigo passa todos os parâmetros obrigatórios (`p_tenant`, `p_unit`, `p_source_type`, `p_source`, `p_kind`, `p_title`, `p_total`, `p_due`/`p_dues`; `p_customer` e `p_amounts` têm default).
3. **Tabelas [H]:** as 24 existem, `authenticated` tem SELECT, RLS ligado com política de leitura, 0 colunas ausentes.
4. **Funções antigas redefinidas pelas nove [R]:** 9 (3 internas e 6 usadas ou de fila). Assinatura e retorno **iguais** em todas. As quatro chamadas pelo app antigo mudaram só por **acréscimo**: `cash_report` (+ `wallet_applied_cents`, `wallet_refund`, `wallet_refunded_cents`), `customer_data_export` (+ automações), `request_public_booking` (+ `add`), `customer_finance` (sem chave nova; corpo ajustado). Nenhuma chave removida.
5. **Escritas do app antigo [R]:** colunas novas em tabelas existentes são anuláveis ou têm default (`first_claimed_at`, `attributes*`, `wallet_entry_id`, `settle_cents`); a única regra alterada em tabela existente é `receivable_payments` (aceita mais valores, e `ledger_entry_id` passou a ser opcional).
**Conclusão revista:** o app anterior **é compatível com o banco atual quanto a contrato e esquema** (é o estado de hoje em Production). **Condição para o rollback ser seguro:** não existirem dados criados pelas funcionalidades novas, porque o app antigo não sabe interpretá-los (baixa por carteira com `ledger_entry_id` nulo e método `wallet`, campos personalizados, presets, automações, materiais por OS). **[H] hoje:** 0 linhas em `wallet_instruments`, `wallet_entries`, `wallet_policies`, `booking_service_events`, `field_definitions`, `applied_activity_presets`, `automation_*`, `work_order_materials`, `service_recipes` e 0 baixas por carteira (1 empresa de teste). **Portanto, enquanto essas contagens forem 0, o rollback é seguro; depois que passarem a existir, o rollback de aplicação exige antes uma avaliação por funcionalidade** (verificação obrigatória pré-rollback: reexecutar essas contagens). Limites: testes de integração do app antigo contra o banco novo **não foram executados** (a CI do repositório testa a aplicação nova); a prova acima é por análise estática + hospedado somente leitura.

### 8.19 Desenho do limite de envios do login (NÃO aplicado)
- **Endpoints:** POST em `/login`, `/convite`, `/canal`, `/compartilhados` (já em `log`). Considerar também o endpoint de recuperação de acesso quando existir.
- **Identificação de IP:** chave por IP do cliente fornecido pela Vercel; atenção a NAT/CGNAT e redes móveis (muitos usuários legítimos por IP) e a redes de proxy: por isso começar generoso.
- **Distribuição:** o limite por IP não detém ataque distribuído; complementar com limite por identificador (e-mail) no aplicativo e MFA para administradores.
- **Falsos positivos:** começar com ação `log` observando 7 dias (já está), medir o 99º percentil de envios por IP/300 s em uso legítimo, definir o limite acima disso com folga, e só então mudar para 429; resposta 429 com mensagem clara e `Retry-After`.
- **Monitoramento:** painel de firewall + alerta quando a regra dispara; revisar semanalmente no início.
- **Testes:** (1) teste de integração que dispara N+1 envios e espera 429 apenas no último; (2) teste de que GET e rotas fora da lista não são afetados; (3) teste no Preview de que um usuário legítimo com um envio por vez nunca é bloqueado; (4) reversão: desativar a regra em um passo.
- **Estado:** não aplicado; aguarda sua aprovação do desenho e autorização para alterar a configuração de Production.

### 8.20 Preview da Vercel sem acesso ao banco principal (inventário e variáveis)
**Inventário das variáveis (Vercel `bortys`, leitura de 2026-12-15, valores não decifrados):** 4 variáveis criptografadas: `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY` em **Production** (comentário "banco do ambiente oficial") e as mesmas duas no alvo **Preview** (comentário "banco definitivo provisório"). Development não tem nenhuma. As variáveis opcionais do app (`BORTYS_WORKER_DATABASE_URL`, `CRON_SECRET`, `RESEND_API_KEY`, `EMAIL_SENDING`, `PAYMENTS_PROCESSING`, `APP_URL`, `PAYMENTS_SIMULATOR_*`) não estão cadastradas.
**Barreira de código (desde o PR #114):** com `VERCEL_ENV=preview` ou `BORTYS_BACKEND=off`, `readSupabaseEnv` recusa a configuração **mesmo que as variáveis existam**; e-mail e cobrança ficam desligados; o endereço do worker é ignorado. Não existe volta automática para as variáveis de Production.
**O que o Preview faz:** não é uma página vazia. É a demonstração navegável do §8.21 (API simulada, dados sintéticos, nada persiste). O desenho anterior ("prévia sem funcionalidades", só uma página explicativa) ficou apenas como o modo `BORTYS_BACKEND=off` (desligamento total).
**Dependência das variáveis:** nenhuma funcionalidade do Preview depende de `SUPABASE_URL`/`SUPABASE_PUBLISHABLE_KEY`; a homologação roda nos dois cenários (com e sem elas) e prova zero conexão. **Nada foi removido na Vercel.** A remoção só ocorre após o PR #114 integrado, deploy de Preview concluído, telas e isolamento comprovados nesse deploy e autorização específica, exclusivamente no alvo Preview.

### 8.21 Preview com API simulada (padrão do Ilê Conecta)
**Padrão do Ilê Conecta (leitura, sem tocar nada dele):** sem variáveis do Supabase o app usa dados sintéticos locais; os testes de interface simulam a API na rede; sem segredos na CI. Reaproveitado conceitualmente: o Bortys renderiza no servidor, então a simulação fica no ponto único que cria o cliente de dados. Detalhes no ADR-0013.
**Cobertura de telas (todas renderizadas e navegadas na homologação, nos dois cenários):** início, empresa, módulos, acessos e papéis, acompanhamento, agenda e disponibilidade, automações, campo, canal (fila, indicadores, sentinela), catálogo (campos, receitas), clientes (lista, ficha, duplicados, guarda, importar), configuração de atividade, estoque e compras, exportar, financeiro (caixa, carteira, cobrança, pagar, recebíveis), orçamentos e ordens (lista e detalhe), pedidos de contato, perfil público, privacidade, solicitações, suporte, preferências. Telas da equipe da Bortys (`/plataforma/*`, `/seguranca`) permanecem fechadas (404) na demonstração.
**Dados sintéticos coerentes:** uma empresa, uma unidade, 4 clientes, 3 serviços/produtos; orçamento aprovado → ordem concluída → lançamento no caixa e recebível pago; orçamento enviado com recebível vencido; ração em estoque com movimentos. Datas fixas; e-mails `.invalid`.
**Estados:** com dados (módulos acima), ausência de dados (listas vazias válidas: canal, automações, compras…), sucesso simulado (formulários respondem sem erro), e **indisponibilidade explícita** (`/previa-indisponivel`) para tudo que a prévia não simula; nunca resultado inventado. Carregamento: as páginas são renderizadas no servidor, sem indicador próprio. Erro: o do banco não existe na prévia; a falha de leitura real segue a tela de erro padrão.
**Identificação visual:** faixa fixa em todas as telas: "Demonstração: dados fictícios, nada é salvo e nenhuma operação é real."
**Formulários:** o aviso de sucesso da própria tela continua aparecendo, mas logo abaixo da faixa fixa uma segunda faixa diz que a última operação foi apenas simulada e que nenhum registro foi salvo. **Limite conhecido:** o que se "cadastra" não aparece depois (nada persiste), e a ficha de um registro novo responde não encontrada; é a consequência intencional de não persistir.
| Item | IMPLEMENTADO | TESTADO | HOMOLOGADO | INTEGRADO | IMPLANTADO |
|---|---|---|---|---|---|
| API simulada, dados, faixa, indisponibilidade | sim | sim (unitários; 16 sabotagens da prévia) | **parcial**: páginas reais no app compilado, em Chromium, local; falta o deploy de Preview da Vercel | não (PR #114 aberto, base `infra-nivelamento`) | não |
| Isolamento (com/sem variáveis, Production de controle, `off`) | sim | sim (Playwright com soquete-armadilha: 0 conexões) | local sim; CI em execução | não | não |
**Ordem de integração:** PR #112 antes; depois base do #114 para `main`, CI completo e os três agregadores; #114 permanece sem merge até a homologação exigida. **Prática:** a cada grupo de validações, nivelar a stack (docs, contratos, ambientes).
