# Controle de implantação: código × banco × produção

Atualizado em 2026-12-11 (após o merge da PR #102); **§6 atualizado em 2026-12-12** (medição pós-PR #107, com a origem das aplicações no banco). Só o que foi **medido** nesta data entra como fato; o resto está marcado. As tabelas dos §1 e §2 refletem 2026-12-11; o estado de 2026-12-12 está no §6.

## 1. Ambientes reais (não há homologação separada)

| Ambiente | O que é | Estado medido |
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

- **Quem aplicou `150000/160000/170000` no hospedado:** não foi a sessão de desenvolvimento por `apply_migration`. O conteúdo confere com o repositório. **Origem provável esclarecida em 2026-12-12 (§6):** a integração Supabase↔GitHub, que aplica no banco hospedado as migrations que entram na `main`; para essas três os registros de 2026-12-11 anteriores à janela de logs não permitem prova direta, apenas o mesmo padrão de registro e a proximidade com o merge da PR #102 (19:22 UTC).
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

**Origem das aplicações (investigação de 2026-12-12).**

Fatos comprovados por registros:
- `20261211200000_customer_wallet`: sessão de banco do usuário `postgres`, iniciada **2026-12-12 03:46:22 UTC**, por uma única conexão, que executou `CREATE SCHEMA IF NOT EXISTS supabase_migrations`, ajustou `schema_migrations` e rodou as instruções do arquivo (74 comandos DDL entre 03:46:23 e 03:46:24). A PR #106 foi mergeada em **03:45:47 UTC**, 36 s antes.
- `20261212000000_wallet_closure`: sessão análoga, iniciada **2026-12-12 19:35:54 UTC**, com o mesmo preâmbulo e o texto do arquivo (o comentário de cabeçalho do arquivo, "NÃO aplicada no banco hospedado", aparece no SQL executado). A PR #107 foi mergeada às **19:35:18 UTC**, 36 s antes. Nenhuma outra sessão de DDL existe na janela de logs (2026-12-11 20:02 UTC a 2026-12-12 20:00 UTC) além dessas duas.
- Em ambos os commits de merge existe a verificação **"Supabase Preview"** do aplicativo `supabase` do GitHub, iniciada e concluída durante essa mesma janela (03:46:17–03:46:24 e 19:35:49–19:35:55 UTC). O mesmo aplicativo executa a verificação em todos os commits da `main` verificados (ex.: PR #104 e #105 em 2026-12-11).
- No registro `supabase_migrations.schema_migrations`, as duas linhas têm `created_by` vazio, versão igual à do arquivo, sem `idempotency_key` e instruções divididas em várias (89 e 70). Das 71 migrations, 59 têm esse mesmo formato; as 12 de `apply_migration` trazem o e-mail da proprietária em `created_by` e versão por carimbo de data (de `20261206120342` a `20261210124417`).
- O repositório não tem workflow que aplique migrations (`app.yml` e `auditoria.yml`) e as duas PRs foram mergeadas pela conta `gusborba9-star`.

Conclusão: **aplicação automática no momento do merge, pela integração Supabase↔GitHub ligada ao banco hospedado** (branch Git `main` associada ao projeto, conforme `list_branches`). É a explicação coerente com todos os registros; **não foi possível provar o mecanismo por um log que o nomeie** (os logs do Postgres não identificam a ferramenta cliente e o painel de integrações não é legível por aqui). Confirmação a fazer no painel do Supabase (Integrations → GitHub) e nas configurações do aplicativo no GitHub.

Hipótese de uma sessão anterior de outra ferramenta de IA: **não há registro que a sustente**; as duas aplicações ocorreram logo após o merge, sem sessão de DDL independente do merge. Nada impede que outra sessão tenha feito o merge; isso não altera o fato de que a aplicação foi disparada pelo merge. A autoria pessoal da aplicação (quem) fica **não identificada**; o disparo (merge das PRs #106 e #107 pela conta `gusborba9-star`) é identificado.

Informações **não comprovadas**: quem clicou no merge em cada caso além do nome da conta; o mecanismo exato (integração versus outro cliente com a mesma conexão); a hora exata do início de `150000/160000/170000` (anterior à janela de logs).

**Consequência de processo (decisão pendente do responsável, nada foi alterado):** enquanto a integração estiver ligada, **todo merge na `main` que traga arquivo em `supabase/migrations/` é aplicado sozinho no banco único**, antes de qualquer deploy ou autorização específica. Isso contradiz a regra do §3 (aplicar só após autorização, pela versão exata). Opções para o responsável decidir: desligar a aplicação automática (configuração do Supabase), ou mantê-la e tratar o merge como a autorização da migration; até lá, **a PR #108 (somente documentação) não traz migration e não dispara aplicação**.

Estado por camada da carteira em 2026-12-12: código **integrado na `main`**; migrations **aplicadas no banco hospedado** (origem do disparo: merge, autoria pessoal não identificada); aplicação **não implantada na Vercel**; **não homologada** com usuário real; **não liberada para uso real**.

