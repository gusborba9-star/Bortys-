# Núcleo adaptativo: implementação e fechamento da Etapa 3

**Atualização:** 2026-12-10  
**Estado em 2026-12-12:** integrado à `main` (PR #102, mergeada em 2026-12-11 às 19:22 UTC); as três migrations constam como aplicadas no banco hospedado ([controle](../CONTROLE_DE_IMPLANTACAO.md) §6); aplicação não implantada na Vercel; não homologado. **Estado histórico de 2026-12-10/11 (preservado):** I-1, I-2 e I-3 implementados na branch `etapa-3-adaptativo`; PR #102 em Draft; validação integrada ainda pendente. Não está integrado à `main`, não foi homologado e não foi aplicado ao Supabase hospedado.

Referência de produto: [BLUEPRINT §15](../BLUEPRINT.md). Este documento substitui o diagnóstico anterior que descrevia I-1/I-2/I-3 apenas como proposta.

## 1. Objetivo e invariantes

A Etapa 3 fecha a lacuna entre um núcleo operacional compartilhado e uma plataforma realmente adaptável. O objetivo não é criar versões verticais, mas permitir que empresas de segmentos diferentes configurem seus dados, serviços e acompanhamentos sobre os mesmos contratos e telas.

- Nenhum fork de código por segmento.
- Definições validadas no banco; o frontend não é a autoridade de integridade.
- Presets versionados, aditivos e idempotentes.
- Automações limitadas a eventos e ações autorizados.
- Histórico, isolamento por empresa e auditoria preservados.

## 2. I-1 — Campos configuráveis

**Migration:** `20261210150000_custom_fields.sql`.

- Registro de definições por empresa, entidade e tipo de ativo, com chave estável, tipo, obrigatoriedade, opções, estado ativo e versão.
- Entidades iniciais: `customer_assets` e `work_orders`.
- Tipos: texto, número, data, booleano e escolha controlada.
- Validação no banco, inclusive datas reais, limites, opções e campos obrigatórios.
- Versão do valor preservada junto ao registro; alterações de definição não reescrevem valores antigos.
- Desativação impede novos usos sem apagar histórico.
- ACL, isolamento por tenant, auditoria e formulários integrados às telas de ativos do cliente e ordens de serviço.
- Schema Registry e testes de banco/web atualizados.

**Estado:** implementação na branch; não contar como concluída até CI verde, merge e validação integrada.

## 3. I-2 — Presets versionados

**Migration:** `20261210160000_activity_presets.sql`.

Catálogo inicial: clínica, pet shop, oficina e lavanderia.

- Cada empresa registra a versão aplicada por preset.
- Aplicação idempotente: reaplicar a versão atual é um no-op.
- Aplicação aditiva: cria apenas campos e itens ausentes; não altera preços, nomes, durações, definições ou escolhas existentes.
- Mapeamento persistente dos itens criados pelo preset.
- Versões posteriores podem acrescentar campos e serviços sem impor mudanças.
- A configuração inicial é apresentada na entrada da empresa; o usuário escolhe aplicar ou seguir sem preset.

**Limite deliberado:** os presets iniciais não inventam consumo de materiais nem mínimos de estoque. Essas quantidades dependem do procedimento, produto, porte, equipamento, fornecedor e unidade. A estrutura admite receitas quando houver composição validada; regras de estoque dependem de dados reais por unidade. Os serviços de referência começam com preço zero.

**Estado:** implementação na branch; testes de aplicação, preservação e idempotência adicionados; validação integrada pendente.

## 4. I-3 — Automações configuráveis

**Migration:** `20261210170000_automation_rules.sql`.

Eventos iniciais de mudança de status: ordens de serviço, orçamentos, agendamentos, solicitações e clientes.

- Condições exatas e limitadas (`from`, `to`, `unit_id`).
- Ações autorizadas: criar tarefa interna ou notificação interna.
- Idempotência por tenant/regra/evento; histórico append-only com versão da regra.
- Auditoria de cadastro, ativação, execução e mudança de tarefa.
- Limite de 20 regras e 200 execuções bem-sucedidas por empresa por hora.
- Pausa/ativação e monitoramento na interface.
- Ações não emitem eventos de domínio; não há ciclo.
- Nenhuma execução de SQL, URL, webhook ou código arbitrário; não há envio externo ao cliente nem alteração de ordem, estoque ou financeiro.

**Estado:** implementação na branch; testes de execução, idempotência, limite, permissões e ausência de ciclos adicionados; validação integrada pendente.

## 5. Segurança e limites de acesso

- Tabelas internas sem acesso direto do cliente; operações expostas por funções com `SECURITY DEFINER`, `search_path` fixo e validação de permissão.
- Leitura exige `catalog.read`; criação/alteração exige `catalog.write`.
- Tenant suspenso e unidade inativa não recebem novas ações operacionais.
- Execuções são registradas em tabela append-only; tarefas e notificações têm chaves únicas por regra/evento.
- Nenhuma migration desta etapa foi aplicada ao banco hospedado.

## 6. Estado de integração e validação

| Controle | Estado em 2026-12-10 (histórico; o atual está no **Estado em 2026-12-12** acima) |
|---|---|
| Branch `etapa-3-adaptativo` | Implementação I-1/I-2/I-3 presente |
| PR #102 | Draft, não aprovado e não mesclado |
| CI de aplicação, banco e proteções | Em 2026-12-11: 16 falhas do PG17 corrigidas localmente (registro de exportação, allowlist de funções, índices de FK, trava de unidade e de titular apagado, 3 testes); suíte completa local verde; CI da nova rodada em acompanhamento |
| `main` | PR #101 já integrado; Etapa 3 adaptativa ainda fora da main |
| Supabase hospedado | 66 migrations; última `20261210124417` (igual à main); nenhuma migration aplicada nesta rodada |
| Migrations desta etapa | `20261210150000`, `20261210160000`, `20261210170000` ausentes no histórico hospedado em 2026-12-10 (aplicadas em 2026-12-11, ver [controle](../CONTROLE_DE_IMPLANTACAO.md) §6) |
| Produção | Sem deploy desta etapa |

## 7. Critérios para fechar a Etapa 3

1. I-1: migration válida; tipos, obrigatoriedade, opções, datas, versionamento, histórico, ACL, RLS, auditoria e formulários aprovados.
2. I-2: quatro presets aplicáveis; reaplicação sem escrita; atualização aditiva; personalizações preservadas; pelo menos dois segmentos diferentes configurados sem alteração de código.
3. I-3: eventos e condições validados; ações autorizadas; idempotência; limite por empresa; histórico e auditoria; nenhuma emissão cíclica.
4. Integração: I-1/I-2/I-3 funcionando em conjunto; testes PostgreSQL 17, web, build, CI de proteções, schema registry e migrations verdes.
5. Homologação em banco descartável/ambiente representativo antes de qualquer aplicação no Supabase hospedado.
6. Merge e eventual aplicação no banco hospedado somente após os gates e autorização explícita. Nenhum deploy de produção é autorizado por este documento.

## 8. Decisões deliberadas

- Não criar construtor visual de fluxos.
- Não permitir SQL, código, URLs ou ações livres.
- Não criar preços, receitas de consumo ou níveis mínimos de estoque sem dados confiáveis.
- Não forçar a escolha de preset: a configuração inicial oferece a seleção, mas a empresa pode seguir sem aplicar um modelo.
- Entrevistas, disposição a pagar e revisão jurídica permanecem gates comerciais/externos, não substituem a validação técnica desta etapa.

## 9. Rodada de 2026-12-11 (correções e F3)

- Tabelas de configuração (campos, presets, regras, avisos) seguem a convenção do catálogo: sem trava de conta/unidade; só `automation_tasks` (tem unidade e cliente) usa fila, estado da unidade e trava de titular apagado. Execução pula tarefa de cliente apagado (`customer_erased`).
- `automation_*.event_id` deixou de ser FK para `outbox_events` (a tabela não tem unicidade por empresa; o contrato de isolamento exige chave composta); o vínculo é lógico e a idempotência segue pela unicidade `(tenant, rule, event)`.
- `app.export_sections()` inclui as oito tabelas novas; `app.activity_presets` entrou como catálogo global em NO_TENANT.
- **Decisão de privacidade (supera o limite anterior):** `automation_tasks` liga um titular a um evento (ids de cliente e título da regra) e por isso é dado pessoal. Ao apagar o titular (`erased_at`) as tarefas abertas são canceladas; ao expurgar (`purged_at`, `purge_customer`) as tarefas dele são excluídas, sem tocar nas de outros titulares; a exportação do titular (`customer_data_export`) inclui a seção `automation_tasks`. Avisos (`automation_notifications`) e execuções (`automation_runs`) não guardam id de titular e ficam como estão. Teste: `tests/test_automation_privacy.py`.
- **Defeito pré-existente corrigido (classe A):** `purge_customer` de quem tinha orçamento não rascunho falhava com 23514 (`guard_quote_line` barrava a exclusão da linha e `recompute_quote_total` esbarrava no congelamento do orçamento). Ambas as funções passaram a liberar a exclusão apenas quando `app.erasing = 'on'`. Coberto no mesmo teste, com orçamento aprovado.
- **F3 — registro declarativo:** `app.extensible_entities` (migration `20261210150000`) com `customer_asset`, `work_order` e `catalog_item`; nova entidade = uma linha + `app.enable_extensible_entity`. Detalhes e limites em `21-universalidade-e-segmentos-novos.md`. A UI de definição lista as entidades do registro; o item de catálogo ganhou a tela "Campos do item".
- **Defeitos de ponta a ponta achados e corrigidos:** (a) `save_field_definition` rejeitava `p_options` JSON `null` (enviado pelo cliente web para campos que não são lista); passou a tratá-lo como ausente (teste novo); (b) `deactivate_field_definition` no web só aceitava duas entidades fixas; agora aceita qualquer entidade do registro (o banco valida); (c) o stub do e2e não serializava objetos em PATCH.
- **Onde cada validação foi feita:** localmente, em PostgreSQL 16 descartável (o sandbox só tem a 16; a CI roda a 17): `test_custom_fields`, `test_automations`, `test_activity_presets`, `test_extensible_entities`, `test_universality`, `test_automation_privacy`, `test_schema_registry`, `test_isolation`, `test_company_export`, `test_block_scopes`; e2e `test_zz_extensible`, `test_operations`, `test_customers`; `tsc`, `eslint`, `vitest`, `npm run build`, `dead_check` (1638/1638), `migration_check`, `schema_check`. Na CI (commit `2e533ac`): todos os jobs verdes (PG17 1/2 e 2/2, sabotagens, ataques de navegador e de Supabase descartável, Gitleaks, tipos/lint/testes/build). A CI do commit desta rodada ainda precisa ser conferida. Nada foi aplicado ao Supabase hospedado.
- **Estado:** I-1, I-2 e I-3 implementados e testados; F3 implementada e provada para o registro de atributos; especializações de segmentos (lote/validade, BOM/ordem de produção, caixa) **não construídas** — apenas a viabilidade de ligação ao núcleo foi provada (doc 21).
