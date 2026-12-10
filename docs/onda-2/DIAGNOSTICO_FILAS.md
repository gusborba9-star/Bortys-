# Diagnóstico de filas, workers e outbox (Etapa 2B, 2026-12-10)

Método: leitura do código e das migrations, mapa dos testes existentes, leitura do estado hospedado (somente `select`), e então testes novos só onde havia lacuna. Nada foi reescrito que já atendesse.

| Requisito | Já existia? | Onde / teste | Resultado |
|---|---|---|---|
| Atomicidade operação + evento | Sim | `app.emit_event` na mesma transação; `test_event_is_written_with_the_change_and_vanishes_with_a_rollback` | OK |
| Evento não se perde | Sim | Linha na outbox antes de qualquer consumidor; falha desfaz só o efeito do evento (`test_failure_undoes_the_effect…`, `test_connection_lost_in_the_middle…`) | OK |
| Idempotência do consumidor | Sim | `inbox_events` + `worker_consume_once`; `test_consumer_processes_each_event_once`, `test_consume_and_effect_roll_back_together` | OK |
| Idempotência de pedidos de API | Sim | chave de idempotência com payload (`test_idempotency_*`) | OK |
| Tentativas, espera e morte | Sim | 8 tentativas, espera 2^n s com teto de 3600 s; `test_retry_backoff_dead_letter…` | OK |
| **Jitter** na espera | **Não** | Espera determinística: falhas simultâneas voltavam juntas | **Corrigido**: 0–25%, teto mantido (migration `20261210001226`, `test_retry_wait_has_bounded_jitter…`; falha sem a migration, passa com ela) |
| Recuperação após queda do worker | Sim | lease expira e outro worker assume; o antigo não conclui (`test_crashed_worker_is_replaced…`, `test_crash_on_last_attempt…`) | OK |
| Concorrência entre workers | Sim | `for update skip locked`; `test_workers_never_share_an_event…`, `test_two_runners_never_repeat…` | OK |
| Mensagem envenenada | Sim | handler inexistente = falha (não entrega silenciosa); erro de regra no commit só falha o seu evento; texto de erro externo é escondido na tela da equipe | OK |
| Dead-letter e reprocesso | Sim | `platform_replay_event` com motivo e auditoria; mortos seguram os seguintes do mesmo registro | OK |
| Ordenação | Sim | `aggregate_seq` por registro; nada passa à frente de um anterior não concluído | OK |
| Rastreabilidade e saúde | Sim | correlação pedido→evento→auditoria; `platform_queue` (ok/late/dead/stopped), heartbeat, listas sem conteúdo | OK |
| Agendador em produção | Verificado em leitura | `bortys-outbox` ativo a cada minuto; heartbeat com menos de 1 min; 0 eventos pendentes ou mortos | OK |
| **E-mail: envio sem duplicar** | **Não** | O provedor não recebia chave de idempotência: envio aceito + baixa perdida (ou timeout de 8 s após aceitar) reenviava o mesmo e-mail quando a concessão vencia | **Corrigido e endurecido**: chave `bortys-email-<id do item>`; janela interna de 20 h; após ela, somente HTTP 429 é retryável; 408/5xx/rede/erro interno falham fechados para conferência; migrations `20261210122523` e `20261210124417`; testes de banco cobrem legado e respostas ambíguas |
| Pagamentos: retomada sem cobrança dupla | Parcial | `reference` estável por tentativa; simulador determinístico | **Contrato documentado** (adaptador real deve usar `reference` como chave) e teste de repetição; adaptador real é externo (F3-8) |
| Alerta ativo de incidente de fila | Não | Só a tela da equipe; sem canal | **EXT** (canal e credenciais do responsável; F1-5) |
| Worker externo agendado (e-mail/pagamentos por HTTP) | Não agendado de propósito | Quem chama é o banco (`bortys-email-dispatch`); pagamentos desligados | Sem ação |

Limite: os testes de banco rodam em PostgreSQL local descartável; nada mutou o Supabase hospedado (a migration foi aplicada por procedimento explícito e conferida em leitura).
