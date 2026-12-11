# Controle de implantação: código × banco × produção

Atualizado em 2026-12-11 (após o merge da PR #102). Só o que foi **medido** nesta data entra como fato; o resto está marcado.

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

- **Quem aplicou `150000/160000/170000` no hospedado:** não foi esta sessão de desenvolvimento. O conteúdo confere com o repositório (verificado). Para rastreabilidade, a próxima aplicação deve ser sempre registrada neste documento no mesmo dia.
- **Ambiente de homologação:** decidir se basta a CI mais o banco único (situação atual) ou se um segundo projeto compensa a despesa. Enquanto for único, vale a regra de compatibilidade do §1.
- **CI instável por fora:** o repositório de pacotes da Microsoft, presente na imagem do runner, devolveu 403 e derrubou jobs de banco duas vezes hoje (infraestrutura, não código). Os fluxos agora removem essa fonte antes do `apt`.

## Decisão de infraestrutura (2026-12-11) e origem das três migrations

**Decisão do responsável:** um único projeto Supabase (o atual) e um único projeto Vercel até o Bortys estar construído, validado e perto do mercado; só então upgrade de planos e avaliação de homologação separada. Até lá: Supabase atual = banco principal; PostgreSQL local = desenvolvimento; PostgreSQL descartável na CI = testes. **Todo ato no banco hospedado é ato de produção**: só com autorização específica, pela versão exata, aditivo e compatível com o app implantado.

**Origem das migrations `150000`, `160000`, `170000` (investigado, sem causa fechada):** no registro do hospedado (`supabase_migrations.schema_migrations`) as 6 migrations anteriores aplicadas por `apply_migration` trazem `created_by` = e-mail da proprietária e versão gerada por carimbo de data. As três em questão têm `created_by` **vazio** e a **versão idêntica à do arquivo do repositório**, sem `idempotency_key`. Isso as distingue do caminho `apply_migration`: foram registradas por outro meio (aplicação direta com a versão do arquivo, p.ex. CLI ou SQL com inserção no registro). O conteúdo aplicado é equivalente ao do repositório (impressão digital do catálogo sem divergência). O registro não guarda quem nem de onde; não há como provar mais sem o log de auditoria do projeto (não acessível por aqui). Efeito prático: nenhum dano; regra daqui em diante: **toda aplicação usa `apply_migration` pelo nome exato e é anotada neste documento com data, versão do commit e resultado do `drift_check`**.
