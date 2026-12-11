# Núcleo adaptativo: implementação e fechamento da Etapa 3

**Atualização:** 2026-12-10  
**Estado:** I-1, I-2 e I-3 implementados na branch `etapa-3-adaptativo`; PR #102 em Draft; validação integrada ainda pendente. Não está integrado à `main`, não foi homologado e não foi aplicado ao Supabase hospedado.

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

| Controle | Estado em 2026-12-10 |
|---|---|
| Branch `etapa-3-adaptativo` | Implementação I-1/I-2/I-3 presente |
| PR #102 | Draft, não aprovado e não mesclado |
| CI de aplicação, banco e proteções | Em 2026-12-11: 16 falhas do PG17 corrigidas localmente (registro de exportação, allowlist de funções, índices de FK, trava de unidade e de titular apagado, 3 testes); suíte completa local verde; CI da nova rodada em acompanhamento |
| `main` | PR #101 já integrado; Etapa 3 adaptativa ainda fora da main |
| Supabase hospedado | 66 migrations; última `20261210124417` (igual à main); nenhuma migration aplicada nesta rodada |
| Migrations desta etapa | `20261210150000`, `20261210160000`, `20261210170000` ausentes no histórico hospedado |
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
- Limite conhecido (B): `purge_customer` não remove `automation_tasks`; as linhas não guardam dado pessoal (apenas ids e o título da regra).
- F3 **não** declarada concluída: ver `21-universalidade-e-segmentos-novos.md` e `22-matriz-competitiva-f3.md`.
