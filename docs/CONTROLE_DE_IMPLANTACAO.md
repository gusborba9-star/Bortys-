# Controle de implantação: código × banco × produção

Atualizado em 2026-12-11 (após o merge da PR #102); **§6 atualizado em 2026-12-12** (medição pós-PR #107, com a origem das aplicações no banco). Só o que foi **medido** nesta data entra como fato; o resto está marcado. As tabelas dos §1 e §2 refletem 2026-12-11; o estado de 2026-12-12 está no §6.

## 0. Estado medido em 2026-12-16 (fonte de verdade; os §1 a §6 abaixo são histórico até serem reconciliados)

Medido por API do GitHub, Vercel e Supabase (somente leitura). Nada foi aplicado em produção nem no banco hospedado nesta medição.

| Item | Valor medido | Evidência |
|---|---|---|
| Repositório | `gusborba9-star/Bortys-`, **público** por decisão do proprietário (2026-12-16): permanece público até a construção total; a mudança para privado foi adiada | `GET /repos/...` → `private: false`; decisão registrada aqui |
| `main` | `c76221702d7850c3441d7235ccafdcbb6a180dab` (PR #111, 2026-12-14) | `GET /commits/main` |
| Ruleset da `main` | id 28759445, ativo: bloqueia exclusão e não fast-forward, exige PR e o check agregador `resultado`; sem bypass | `GET /rulesets/28759445` |
| Produção (Vercel `bortys`, `prj_Yo1izBUEPHWGQU5QtSfJDkqkYlp9`, equipe `team_YpETl8VTprdnelFt86Gjmll7`) | deployment `dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`, READY, SHA `89dcb5ff827c3fa8032a382f01fc3820492dfa18` ("Migrations: alinha versões... (#98)"), Next.js, Node 24.x, domínio `bortys.vercel.app`, proteção SSO ligada nos deployments | API da Vercel (get_project, list_deployments) |
| Produção × `main` | produção está **51 commits atrás** da `main` (`ahead_by: 51`, 174 arquivos) e 74 atrás da ponta da cadeia (`4dde05b`) | `compare/89dcb5f...c762217` e `...4dde05b` |
| Supabase `bortys-teste` (`hexapzvbhqqlpuglbjla`) | 71 migrations aplicadas, última `20261212000000`; a `main` tem exatamente essas 71 (nenhuma pendente, nenhuma extra) | `list_migrations` × `git ls-tree origin/main supabase/migrations` |
| Migrations fora da `main` e não hospedadas | **seis** (a ordem de 2026-12-16 listava cinco; faltava `20261215190000_closing`): `20261215120000` (Solo, #116), `20261215190000` (Fechamento, #117), `20261216100000` (telas, #118), `20261216150000` (sinal, #119), `20261216200000` (Central de Links, #122), `20261217100000` (canal do cliente, #124) | introdução de cada arquivo por `git log --diff-filter=A`; nenhuma é ancestral da `main` |
| Alertas de segurança do Supabase (hospedado) | 3 WARN + 1 INFO: 5 funções `SECURITY DEFINER` executáveis por `anon` (todas intencionais: `public_booking_slots`, `public_booking_status`, `public_profile`, `request_public_booking`, `request_public_contact`, cada uma com limite e validação no banco); 326 executáveis por `authenticated` (camada RPC, cada função confere tenant e permissão); 95 tabelas com RLS e sem política (negação total; o acesso é só por RPC); proteção contra senhas vazadas **desligada** | `get_advisors(security)` |
| PostgreSQL | hospedado 17.12; CI em PostgreSQL 17 (suíte, proteções, Etapa C); desenvolvimento local em PostgreSQL 16 | `.github/workflows/*.yml`; `tools/test_db.sh` |

### Cadeia de PRs abertos (bases e SHAs reais)

| PR | Base ← cabeça | SHA | Papel |
|---|---|---|---|
| #116 | `main` ← `solo-modalidades` | `e196acf` | Solo: modalidades e medição |
| #117 | `solo-modalidades` ← `fechamento` | `3bf8d6f` | Link de Aceite e Fechamento |
| #118 | `fechamento` ← `fechamento-telas` | `b245009` | telas do Fechamento |
| #119 | `fechamento-telas` ← `fechamento-sinal` | `94b05f5` | sinal pelo Link de Aceite |
| #120 | `fechamento-sinal` ← `fechamento-resultado` | `b607fc0` | resultado do orçamento nas telas |
| #122 | `fechamento-resultado` ← `central-links` | `a9b97c8` | Central de Links e Documentos |
| #124 | `central-links` ← `canal-operacional` | `4dde05b` | Canal operacional do cliente |
| #121, #123, #125 | `main` | — | rascunhos só de validação (não mesclar) |
| #112, #114 | `main` / `infra-nivelamento` | `db6dd16`, `507a91a` | infraestrutura: agregadores de CI e Preview sem banco |
| #115, #90, #70 | `main` | `03107d0`, `9465301`, `6d3492d` | documentação |

A integração da cadeia é sequencial, de baixo para cima, e é decisão do proprietário. PR aberto ou CI verde **não** é integrado.

### Decisão técnica registrada: PostgreSQL 16 local × 17 no CI

A sandbox de desenvolvimento não alcança o repositório de pacotes do PostgreSQL 17 (host bloqueado pela rede), então os testes locais usam PG16 (`PG_BIN` permite apontar outro binário). A **autoridade é o CI em PG17** (todos os workflows instalam `postgresql-17`); nenhuma entrega é declarada TESTADA sem o CI verde no SHA final. Risco residual: diferença de comportamento entre 16 e 17 só aparece no CI, que é o gate.

### Autoridade documental

| Tipo de informação | Documento de referência |
|---|---|
| Visão, arquitetura e capacidades | `BLUEPRINT.md` |
| Prioridades e backlog | `ROADMAP.md` |
| Ordem e gates das ondas | `ROADMAP_ONDAS.md` |
| Rastreabilidade capacidade → PR → migration → teste | `MATRIZ_CAPACIDADES.md` (e `MATRIZ_FECHAMENTO.md` para o fechamento das Ondas 1 a 3) |
| Estados 1 a 8 e contagem | `PAINEL_DE_PROGRESSO.md` |
| Estado de GitHub, Vercel e Supabase (código × banco × produção) | **este documento**, §0 |
| Diferenciais e superioridade | `DIFERENCIAIS.md`, `SUPERIORIDADE_FUNCIONAL.md`, `COMPETITIVE_AUDIT.md` |

Quando dois documentos divergirem sobre estado de infraestrutura, vale o §0 deste documento; sobre estado de capacidade, vale o painel.


### 0.x Integração GitHub–Supabase: risco e procedimento (2026-12-19)

- **Evidência (leitura, sem alteração):** a listagem de branches do projeto hospedado mostra o branch padrão `main` com `git_branch: "main"` e estado `FUNCTIONS_DEPLOYED`, criado em 2026-12-01. Isso indica que a integração com o GitHub está conectada a `main`. **Não confirmado no painel** (só o proprietário vê a opção "deploy to production").
- **Risco:** se a opção estiver ativa, **mesclar em `main` uma PR com migration pode aplicá-la ao banco hospedado** (observado antes como ~36 s após merges). Logo, **autorização de merge de PR com migration = autorização de migration**, e as duas devem ser pedidas juntas, nunca separadas.
- **Procedimento (não executado; depende do proprietário):** no painel do Supabase, Integrations → GitHub, desligar a aplicação automática em produção (ou trocar para o fluxo manual); só então liberar merges de PRs com migration. Enquanto isso não for confirmado, as seis migrations pendentes (`20261215120000`, `20261215190000_closing`, `20261216100000`, `20261216150000`, `20261216200000`, `20261217100000`, mais `20261218100000_booking_link_public_label`, que só corrige a função do link de agendamento e vem na PR #126) **não** devem chegar a `main`.
- **Pendências do banco (só painel):** proteção contra senhas vazadas desligada.

### 0.y Prévia sem banco: divergência de nome de ramo corrigida (2026-12-19)

A Vercel só constrói a Prévia para `previa/**`; o ramo da PR #114 é `previa-sem-backend`. Criado o ramo espelho `previa/sem-backend` no mesmo commit (nada apagado ou renomeado). Variáveis da Vercel intactas. Ver `docs/onda-2/08-limite-de-requisicoes-e-previa.md`.

### 0.z Ruleset: declarado × aplicado

Declarado em `.github/rulesets/main.json` (não altera o ruleset externo). Aplicado (id 28759445, ativo): exige PR e o check `resultado`, bloqueia exclusão e non-fast-forward, sem bypass. Diferenças além disso: **não verificado** (a API de escrita e a de Actions são negadas); conferir no painel.

## 1. Ambientes reais (não há homologação separada) — SNAPSHOT HISTÓRICO de 2026-12-11 (69 migrations, `main` = `1b137b8`); o estado atual está no §0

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

## 6. Medição de 2026-12-12 e origem das aplicações das migrations da carteira — SNAPSHOT HISTÓRICO (`main` = `02ec2c4`, 37 commits à frente da produção); o estado atual está no §0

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
