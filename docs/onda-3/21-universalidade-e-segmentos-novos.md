# 21 — Universalidade (F3): registro de entidades extensíveis e segmentos novos

Atualizado em 2026-12-11. Fonte de verdade: código e testes. Distingo: **implementado**, **testado**, **arquiteturalmente suportado** (provado em transação descartada, sem tabela real) e **não construído**.

## 1. O que foi construído (F3)

`app.extensible_entities` é o registro declarativo (migration `20261210150000`). Uma entidade entra por **uma linha** e por `app.enable_extensible_entity(entidade)`, que acrescenta `attributes`/`attributes_versions` com limites, e liga o gatilho de validação. Nenhuma função de campos (`field_definitions_list`, `save_field_definition`, `deactivate_field_definition`, `app.validate_custom_fields`) precisa ser reescrita.

| Item do registro | Campo / mecanismo |
|---|---|
| Identificador estável e versão | `entity`, `registry_version` |
| Tabela alvo | `table_name` (precisa de `tenant_id`) |
| Tipos e validações | texto, número, data, lista; validação no banco, com versão da definição gravada em `attributes_versions` |
| Escopo por tipo do registro | `kind_column`, `kind_values` |
| Permissões | catálogo (leitura/escrita de definições) e leitura por escopo (`legal_entity`/`unit` + `scoped_perms`) |
| Obrigatoriedade | `required_mode` (`on_write` ou `on_status` + `required_statuses`) |
| Eventos (contrato com automações) | `events` (validado contra `app.event_handlers`) |
| Compatibilidade com formulários | RPC `extensible_entities_list`; tela de definições lê o registro; tela do item de catálogo é a primeira entidade nova |
| Auditoria, histórico e isolamento | `field_definitions` auditada; versões antigas preservadas; RLS e `tenant_id` |

Entidades registradas: `customer_asset`, `work_order` e **`catalog_item`** (nova). Relacionamentos: o registro **não cria chaves estrangeiras** nem tabelas; relações entre entidades continuam em tabelas especializadas (lote→estoque, BOM→catálogo), por decisão para não perder integridade referencial.

## 2. Testes

| Arquivo | Prova |
|---|---|
| `tests/test_extensible_entities.py` | registro fechado a clientes; entidade desconhecida/escopo inválido recusados nas três operações; campos de `catalog_item` validados, versionados, por tipo, com permissão e isolamento por empresa; eventos do registro ⊆ eventos das automações; núcleo sem dependência dos 4 presets; presets (2 aplicados) combinam com campos próprios sem perder valores; **entidade nova habilitada só com linha de registro** numa transação descartada |
| `tests/test_universality.py` | farmácia: produtos, estoque, fornecedor, mínimo e necessidade de compra; **lote com validade** como especialização ligada ao estoque por chave composta (campo `validade` obrigatório e validado, integridade entre empresas, evento no outbox); supermercado: estoque fracionado, perda, inventário, **unidade de medida e item pesável como campos do item**; indústria: componente, receita de 1 nível, **BOM** como especialização ligada ao catálogo por chaves compostas |
| `web/e2e/test_zz_extensible.py` | definição de campo no catálogo, valor salvo no item |

## 3. O que cada segmento ainda NÃO tem (não declarar como pronto)

- **Farmácia:** tabela real de lotes, consumo por validade, rastreabilidade ponta a ponta, regras de controlados. Só a ligação ao núcleo foi provada.
- **Supermercado:** operação de caixa (sessão, sangria, fechamento), conversão automática de unidades, integração com balança.
- **Indústria:** BOM multinível, ordem de produção, etapas, qualidade, rastreabilidade de lote.
- Para cada uma, o padrão provado é: tabela com `tenant_id`, chave composta para o núcleo, linha no registro (se tiver atributos), `app.emit_event` para eventos, e os registros de teste de contrato (exportação, funções, índices, trava de unidade).

## 4. Respostas diretas

- **Recebe novas entidades extensíveis sem refatorar o mecanismo de campos?** Sim, para entidades com `tenant_id` e tabela própria: uma linha no registro + `enable`. Comprovado em transação descartada e com `catalog_item` (migration real).
- **Núcleo independente dos 4 presets?** Sim (teste com empresa sem preset; presets só inserem catálogo e definições).
- **Combinar especializações?** Presets sim (testado com dois). Especializações com tabela própria: provado o encaixe individual (lote, BOM) **e a coexistência das duas na mesma empresa** (`test_lot_and_bom_specializations_coexist_in_one_organization_without_conflict`): campos de mesma chave com tipos diferentes sem colisão, chaves compostas para o mesmo estoque e catálogo, recusa entre empresas, permissão (42501) e isolamento nas duas, auditoria das definições, eventos distintos no mesmo canal e proteção do núcleo contra exclusão. Foi provado com tabelas de sonda em transação descartada, não com módulos reais.
- **Segurança, permissões e auditoria preservadas?** Sim para os testados: leitura/escrita por permissão, isolamento por empresa, auditoria das definições. Extensão não ganha acesso a tabela sem passar pela RLS e pelo gatilho do núcleo.
- **Limite:** o registro só valida e preserva atributos; não substitui regra transacional de domínio.
