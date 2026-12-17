# Matriz de rastreabilidade: capacidade → PR → migration → testes → estado

**Medida em 2026-12-16.** Complementa a [matriz de maturidade](MATRIZ_CAPACIDADES.md) (notas de maturidade) e o [painel](PAINEL_DE_PROGRESSO.md) (estados e contagens); o estado de GitHub, Vercel e Supabase está no [Controle de Implantação §0](CONTROLE_DE_IMPLANTACAO.md). Cada linha só afirma o que foi verificado; o que não foi, está marcado "não verificado".

**Estados** (cada um exige prova e nenhum implica o seguinte): PLANEJADO · IMPLEMENTADO (código existe) · TESTADO (testes de banco, web e e2e verdes no CI do SHA) · INTEGRADO NA MAIN · NO BANCO HOSPEDADO (migration aplicada no `bortys-teste`) · EM PREVIEW · HOMOLOGADO (uso operacional sob supervisão) · IMPLANTADO EM PRODUÇÃO · OPERACIONALMENTE COMPROVADO (uso real).

Em 2026-12-16 **nenhuma** capacidade abaixo está HOMOLOGADA, implantada em produção ou operacionalmente comprovada. Preview não usa banco (decisão do #114, ainda aberto), então "em Preview" não se aplica a nenhuma.

## 1. Trilhas antecipadas (cadeia de PRs abertos)

| Capacidade | Módulo | PR (base ← cabeça) | SHA da cabeça · CI | Migration | Testes principais | Segurança verificada | Estado | Falta para a operação real |
|---|---|---|---|---|---|---|---|---|
| Modalidades Individual, Essencial, Operacional; direitos e medição de uso | Solo | #116 (`main` ← `solo-modalidades`) | `e196acf` · 30 sem falha | `20261215120000` | `tests/test_solo_modalities.py` | RLS por empresa; reservas e liquidação com trava | IMPLEMENTADO, TESTADO; fora da main e do banco hospedado | decisão comercial de preços e limites; merge, migration, deploy |
| Proposta, Aceite (Link de Aceite), formalização, termos | Fechamento | #117 (`solo-modalidades` ← `fechamento`) | `3bf8d6f` | `20261215190000` | `tests/test_closing.py`, `test_closing_security.py` | token só em resumo, vencimento, revogação, resposta uniforme | IMPLEMENTADO, TESTADO | revisão jurídica dos termos; merge, migration, deploy |
| Telas do Fechamento e quadro | Fechamento | #118 | `b245009` | `20261216100000` | `tests/test_closing_screens.py`, `web/e2e/test_zzz_closing.py` | permissões por módulo | IMPLEMENTADO, TESTADO | idem |
| Sinal pelo Link de Aceite | Fechamento, recebíveis | #119 | `94b05f5` | `20261216150000` | `tests/test_closing_deposit.py` | idempotência e valor fixado no banco | IMPLEMENTADO, TESTADO; cobrança real depende de provedor | provedor e credenciais; merge, migration, deploy |
| Resultado do orçamento nas telas | Fechamento, financeiro | #120 | `b607fc0` · 30 sem falha | sem migration própria | testes do fechamento | só leitura por permissão | IMPLEMENTADO, TESTADO | idem |
| Central de Links e Documentos (cobrança por link, acompanhamento) | Links | #122 | `a9b97c8` · 30 sem falha | `20261216200000` | `tests/test_document_links.py`, `web/e2e/test_zzz_links.py` | código de 256 bits, resumo guardado, vencimento, revogação, limites, histórico imutável | IMPLEMENTADO, TESTADO | `/aceite/*` e `/link/*` sem regra de firewall (decisão externa); merge, migration, deploy |
| Canal operacional: andamento, pedidos e respostas por link, remarcação e cancelamento, fila de mensagens | Links, ordens, agenda, mensagens | #124 (`central-links` ← `canal-operacional`) | `4dde05b` · 30 sem falha | `20261217100000` (+ rollback testado) | `tests/test_channel_links.py`, `test_channel_rollback.py`, `web/e2e/test_zzzz_channel.py`, `web/tests/channel-links.test.ts` | sabotagens: 36 de 36 detectadas; 30 de 30 das `central:` reapontadas; `dead_check` 1783 de 1783 | IMPLEMENTADO, TESTADO; mensagens só enfileiram (sem provedor) | provedores de mensagem; download de documento pelo cliente (armazenamento privado e varredura); merge, migration, deploy |
| Estado e plano de aproximação | Documentação | #126 (`canal-operacional` ← `consolidacao-estado`) | ver PR | nenhuma | CI | `secret_scan` 0 achados | IMPLEMENTADO, TESTADO | — |

## 2. Já na `main` (`c762217`), banco hospedado atualizado, produção ainda em `89dcb5f`

| Capacidade | Módulo | Origem na main | Migration (hospedada) | Testes principais | Estado |
|---|---|---|---|---|---|
| Inventário de segurança, filas e outbox de e-mail, jitter e janela de repetição | Infra, mensagens | Etapa 2 | `20261210001226`, `122523`, `124417` | `tests/test_email_queue.py`, `test_email_dispatch.py` | INTEGRADO NA MAIN, NO BANCO HOSPEDADO; não implantado |
| Materiais por ordem, baixa de estoque, custo e margem | Ordens, estoque | Etapa 3 (#102) | `20261210122536` | `tests/test_work_order_materials.py`, `web/e2e/test_zz_materials.py` | idem |
| Campos configuráveis, presets de atividade, automações por evento, entidades extensíveis | Núcleo adaptativo | Etapa 3 (#102) | `20261210150000`, `160000`, `170000` | `tests/test_custom_fields.py`, `test_activity_presets.py`, `test_automations.py`, `web/e2e/test_zz_extensible.py` | idem |
| Carteira do cliente: crédito, vale, sinal, pacote pré-pago, fechamento | Carteira | #106, #107 | `20261211200000`, `20261212000000` | `tests/test_wallet.py`, `test_wallet_closure.py`, `web/e2e/test_zz_wallet.py` | idem |
| Etapa C: fechamento de memberships transitivas, backup | Infra | #111 | sem migration de produto | `etapa_c/` (PG17) e `tests/test_backup_restore.py` | INTEGRADO NA MAIN |

Capacidades anteriores a `89dcb5f` (CRM, agenda, financeiro, estoque, compras, recebíveis, perfil público): ver [matriz de maturidade](MATRIZ_CAPACIDADES.md) e [painel](PAINEL_DE_PROGRESSO.md); estão **implantadas** em produção como código, mas não homologadas nem comprovadas em operação real.

## 3. Dependências entre linhas

`#116 → #117 → #118 → #119 → #120 → #122 → #124 → #126`, por versão de migration e por base de PR. Nada da seção 1 funciona sem a anterior, porque cada migration assume as tabelas da anterior. A seção 2 é independente e já suportada pelo banco hospedado: ver [APROXIMACAO_DE_PRODUCAO](APROXIMACAO_DE_PRODUCAO.md).
