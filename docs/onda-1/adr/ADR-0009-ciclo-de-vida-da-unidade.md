# ADR-0009 — Ciclo de vida da unidade, redução de limites, CNPJ e operações após o encerramento

- **Data:** 2026-11-29
- **Estado:** aprovado pelo responsável (decisões finais e complementares do PR #1, reabertura para resolver pendências e as três brechas sobre encerramento forçado, orçamento aprovado e novos ciclos); implementado e testado no modelo de referência (`db/reference`). Não está em produção.
- **Substitui:** no [ADR-0008](ADR-0008-hierarquia-e-limites.md), o que tratava de desativação de unidade, redução de limites, CNPJ opcional e pendências correspondentes.

## Estados da unidade
`ativa (active) → em encerramento (closing) → encerrada (closed)`

As voltas possíveis e a função que faz cada passagem estão em `unitLifecycle`, em [`state-machines.json`](../../../contracts/state-machines.json); um teste compara o contrato com o banco.

| Estado | Ocupa vaga | O que aceita |
|---|---|---|
| Ativa | sim | operação normal |
| Em encerramento | sim | só o que resolve algo que já existe |
| Encerrada | vaga **retida** por 30 dias a partir do encerramento efetivo | só as operações financeiras nomeadas, ligadas a registro preexistente |

- Datas de início, prazo, encerramento e retenção são gravadas pelo banco.
- Em encerramento, a lista permitida é fechada: mudanças de estado marcadas com `closing` em [`state-machines.json`](../../../contracts/state-machines.json); retirada ou consumo de estoque; estorno; recebimento de ordem concluída no valor aprovado; referência de pagamento ligada a lançamento existente; mensagem em conversa aberta; uma ordem de serviço para orçamento aprovado que nunca teve ordem. O que não está na lista é recusado.
- A ordem de serviço guarda o orçamento que a originou: o vínculo, depois de gravado, não muda nem é desfeito.
- **Prazo de encerramento:** 30 dias; só a Bortys prorroga (até 365 dias). Vencido, restam cancelar, concluir o que está em execução, encerrar conversa e acertar valores. Nada fecha nem é apagado sozinho.
- Quem atua só na unidade em encerramento lê os cadastros da empresa legal, sem alterá-los. Na unidade encerrada perde esse acesso.

### Encerramento normal e forçado
- O **normal** é recusado enquanto houver solicitação, orçamento, orçamento aprovado sem ordem, reserva, ordem, conversa ou saldo de estoque em aberto.
- Pagamento pendente e ordem concluída sem recebimento não impedem; ficam registrados e se resolvem pelas operações nomeadas.
- O **forçado** é só da Bortys (equipe autorizada, com MFA e justificativa). Grava cada pendência, valores, data, responsável e motivo em registro somente de inclusão. Não extingue obrigações, direitos de terceiros nem contestações.
- O registro de encerramento, que tem valores, exige gestão de unidades **e** leitura financeira. A auditoria guarda só os nomes dos campos.

### Cada encerramento efetivo é um ciclo
- Cada encerramento efetivo abre uma **nova retenção de 30 dias**, contada da data em que ele acontece, não da solicitação.
- O registro do ciclo (somente inclusão) guarda início e prazo do encerramento, data efetiva, fim da retenção, se encerrou uma reabertura para pendências, se foi forçado, pendências, responsável e motivo. Liberar a vaga depois não reescreve o registro.
- Reaberturas, prorrogações, liberações e revogações ficam na auditoria, com responsável, data e, nos atos da Bortys, motivo.
- A unidade conta uma única vez nos limites, em qualquer ciclo.

### Retorno à operação depois de encerramento forçado
Decisão aprovada: a conta não volta a operar sozinha.

| Ato | Quem | Efeito |
|---|---|---|
| Encerramento forçado (`platform_close_unit`) | proprietário ou operador da Bortys | grava `operation_release = required` |
| Reabrir para pendências (`reopen_unit_for_closing`) | conta, `units.manage` | em encerramento, **com o prazo vencido** |
| Prorrogar o prazo (`platform_extend_unit_closing`) | proprietário ou operador da Bortys | permite resolver pendências; não libera operação; vale só até o próximo encerramento |
| Liberar o retorno (`platform_release_unit_operation`) | **só o proprietário** da Bortys, com MFA e motivo | `granted`; não reativa nem dá prazo |
| Revogar liberação não usada (`platform_revoke_unit_operation_release`) | só o proprietário da Bortys | volta a `required` |
| Reativar (`reopen_unit`) | conta, `units.manage` | exige a liberação e a consome; limites e empresa ativa continuam valendo |

- O bloqueio atravessa novos ciclos até ser liberado; um novo encerramento forçado anula liberação não usada; liberar a vaga retida não libera a operação.
- O gatilho do banco recusa a reativação por qualquer caminho, não só pelas funções.
- **Autônomo** tem uma só operação: com unidade bloqueada, também não cria outra, não reativa outra mais antiga e não se regulariza sozinho como empresa. A Bortys continua podendo corrigir o tipo.

### Reabertura
Há duas saídas de "encerrada". As duas preservam identificador, histórico e transações, exigem permissão de gestão de unidades e empresa legal ativa, e ficam auditadas. Dentro da retenção a unidade usa a própria vaga, contada uma única vez; depois, precisa de vaga livre.

| Saída | Função | Para quê |
|---|---|---|
| Encerrada → Ativa | `reopen_unit` | voltar a operar (depois de encerramento forçado, só com liberação) |
| Encerrada → Em encerramento | `reopen_unit_for_closing` | resolver pendências sem voltar a vender |

Na reabertura **para resolver pendências**:
- vale a lista fechada de "em encerramento", sem venda, solicitação, orçamento, reserva, ordem ou conversa nova;
- **nem o orçamento aprovado sem ordem ganha ordem** (no encerramento comum ganha, dentro do prazo);
- o prazo **não recomeça**: continua o do encerramento anterior; depois de encerramento forçado, o prazo vem sempre vencido, ainda que houvesse um em andamento. Vencido, só a Bortys prorroga, com motivo e auditoria;
- **orçamento aprovado sem ordem pode ser cancelado** (abaixo);
- a marca (`resolution_only`) é gravada pelo banco e só muda junto com o estado;
- ao encerrar de novo, começa uma nova retenção de 30 dias.

#### Cancelamento de orçamento aprovado
`cancel_approved_quote` é o único caminho de "aprovado" para "cancelado":
- só em unidade reaberta para pendências, com ou sem prazo;
- só orçamento aprovado que nunca teve ordem de serviço, nem cancelada;
- permissão `quotes.approve` na unidade, módulo de vendas ativo e motivo obrigatório;
- registro próprio, somente de inclusão (`quote_cancellations`), com responsável e data;
- a aprovação original continua no orçamento (`approved_at`, `approved_by`, gravados pelo banco);
- nenhum lançamento, pagamento ou registro financeiro é criado, alterado ou apagado;
- cancelado é estado final: não volta a aprovado nem vira ordem, mesmo com a unidade operando de novo.

Após uma redução, a unidade só reabre se **unidades em operação mais vagas retidas** couberem no novo limite. Sem essa regra, uma conta poderia revezar mais lojas do que contratou.

## Vagas e redução de limites
A conta distingue **contratado, em uso, retido e disponível**.

- Redução imediata abaixo da **ocupação** é recusada. Unidade em encerramento, convite pendente e acesso suspenso ocupam; vaga retida não impede reduzir, mas não pode ser usada por outra unidade.
- Redução agendada: uma por conta; só se efetiva na data e se a ocupação couber. Se não couber, fica pendente. Nada é apagado, suspenso ou encerrado.
- Aumento confirmado cancela a redução agendada, registrando responsável, data, limite anterior, novo limite e a redução cancelada. Redução imediata só a cancela quando ela deixa de ser uma redução.
- A efetivação é uma chamada da Bortys; **não há agendador automático**.
- A Bortys pode liberar uma vaga retida por erro de cadastro, com motivo.

## CNPJ
- Dígitos verificadores validados no banco, nos formatos numérico e [alfanumérico](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf).
- Unidade de empresa precisa de CNPJ próprio com a raiz da empresa legal.
- **Autônomo** sem CNPJ: uma empresa legal e uma unidade, qualquer que seja o contratado. Para expandir, regulariza o CNPJ.
- Dado cadastral preenchido não é reescrito pela conta. Correção, desassociação e mudança de tipo são da Bortys, com motivo, valor anterior e novo, responsável e auditoria.
- Usar raiz de CNPJ presente em outra conta numa correção exige confirmação explícita.

## Operações financeiras após o encerramento
| Operação | Parte de |
|---|---|
| Estornar (reembolso, contestação ou reversão), valor integral | lançamento existente |
| Restaurar contestação ganha | estorno por contestação de um recebimento |
| Registrar recebimento | ordem concluída com orçamento aprovado |
| Registrar referência de pagamento | lançamento existente |
| Liquidar referência (confirmação, falha, reembolso) | referência existente |
| Conciliar | referência sem lançamento e lançamento existente |

Cada uma exige módulo financeiro ativo, permissão `finance.post_closure`, escrita financeira (e estorno quando for o caso) na unidade, motivo e chave de idempotência; confere a autorização antes de consultar qualquer registro. Repetir o mesmo pedido devolve o mesmo resultado sem novo efeito; a mesma chave para outro pedido é recusada. Não existe escrita genérica: o gatilho da unidade só aceita a gravação autorizada pela própria operação, uma única vez.

## Critérios de aceitação e testes
Arquivos em [`tests/`](../../../tests): `L` = `test_unit_lifecycle.py`, `P` = `test_post_closure.py`, `R` = `test_limit_reductions.py`, `C` = `test_cnpj.py`, `O` = `test_organization_limits.py`, `F` = `test_forced_closure.py`.

| Critério | Teste |
|---|---|
| Redução não é bloqueada por vaga retida quando a ocupação cabe | R `retained_slots_do_not_block_a_reduction` |
| Redução abaixo da ocupação é recusada | R `immediate_reduction_below_occupation_is_refused` |
| Em encerramento ocupa vaga | L `closing_unit_keeps_occupying_its_slot` |
| Retenção começa no encerramento efetivo | L `retention_starts_at_the_effective_closure` |
| Sem substituição durante a retenção; liberação em 30 dias | L `retained_slot_cannot_be_used_by_a_substitute_until_it_expires` |
| Prazo vencido restringe | L `expired_deadline_only_cancels_concludes_and_settles` |
| Encerrada não inicia transação nem tem escrita genérica | P `closed_unit_has_no_generic_write_even_for_the_owner` |
| Exceção processa só registros vinculados | P `operations_only_reach_existing_records_of_that_unit` |
| Repetição não duplica efeito | P `repeating_a_request_returns_the_same_result_and_writes_nothing`, `concurrent_requests_produce_one_effect` |
| Aumento cancela a redução agendada | R `increase_cancels_the_pending_reduction_and_says_what_changed` |
| Redução agendada não apaga nada | R `scheduled_reduction_never_removes_anything` |
| Reabertura mantém identidade, sem vaga extra | L `reopening_within_retention_uses_the_same_slot_and_keeps_identity`, `closing_and_reopening_never_creates_an_extra_slot` |
| Reabertura após a liberação exige capacidade | L `reopening_after_the_slot_was_released_needs_free_capacity` |
| Reabrir para resolver pendências preserva identidade, histórico, auditoria e prazo | L `resume_keeps_identity_history_and_the_deadline`, `resume_never_restarts_an_expired_deadline` |
| Forçado sem encerramento anterior reabre com prazo vencido; só a Bortys prorroga | L `resume_after_a_forced_closure_starts_expired_until_bortys_extends`, `resume_forgets_the_deadline_of_a_closing_that_was_abandoned` |
| Nada de novo na unidade reaberta, com ou sem prazo | L `resumed_unit_starts_nothing_new` |
| Resolve o que existia e encerra de novo, com nova retenção | L `resumed_unit_resolves_pendings_and_closes_again_with_new_retention` |
| Vaga retida reaproveitada uma única vez; sem retenção, exige capacidade | L `resumed_unit_occupies_its_own_retained_slot_once`, `resume_after_the_slot_was_released_needs_free_capacity` |
| Não contorna limites, nem em disputa | L `resume_cannot_get_around_a_reduced_contract`, `concurrent_resumptions_cannot_exceed_the_limit` |
| Só quem gerencia unidades, só a partir de encerrada | L `only_closed_units_can_be_resumed_by_who_manages_units`; O `unit_state_is_not_revealed_to_outsiders` |
| Encerramento forçado com autorização, motivo, auditoria e pendências | L `forced_closure_is_restricted_and_records_every_pending_item` |
| Depois do forçado a conta não volta a operar nem ganha prazo | F `customer_cannot_return_a_force_closed_unit_to_operation`, `forced_closure_leaves_no_open_deadline_for_the_customer`, `no_path_changes_the_block_without_the_named_function` |
| Liberação separada, só do proprietário da Bortys, com motivo e auditoria | F `release_is_a_separate_action_of_the_bortys_owner_only`, `released_unit_returns_once_and_the_release_is_consumed`, `release_can_be_revoked_before_it_is_used`, `revocation_and_return_cannot_both_win` |
| Autônomo não contorna o bloqueio | F `self_employed_cannot_replace_a_force_closed_unit`, `self_employed_cannot_return_through_an_older_unit` |
| Cancelar aprovado sem ordem, preservando aprovação e valores | F `cancelling_ends_the_pending_item_and_keeps_approval_and_money`, `cancelled_quote_never_becomes_an_order_again`, `the_approval_record_cannot_be_forged_or_edited` |
| Cancelamento só na reabertura para pendências e sem ordem | F `cancellation_exists_only_in_a_unit_reopened_for_pendings`, `quote_that_originated_an_order_is_not_cancelled`, `work_order_keeps_the_quote_that_originated_it` |
| Cada ciclo com retenção e histórico próprios, uma vaga só | F `each_effective_closure_opens_its_own_window_and_keeps_its_history`, `authorizations_between_cycles_stay_audited` |
| Autônomo limitado a uma unidade | C `self_employed_has_exactly_one_unit_whatever_was_contracted` |
| CNPJ alfanumérico validado | C `database_agrees_with_an_independent_implementation` |
| Correção preserva histórico, com auditoria | C `unit_correction_keeps_the_old_value_and_the_history` |
| Concorrência preservada | L `concurrent_reopenings_cannot_exceed_the_limit`, R `reduction_and_new_units_never_end_over_the_limit`, O `write_cannot_slip_past_a_closing_in_progress` |
| Nenhuma exceção enfraquece isolamento ou limites | P `authorization_is_specific_and_comes_before_any_lookup`, `permission_alone_gives_no_write_in_a_closed_unit`; `test_isolation.py`, `test_authorization.py` |
| Reembolso parcial fora do PR, registrado no Roadmap | [Roadmap §30.3](../../ROADMAP.md) |

## Limitações conhecidas
- Estorno só pelo valor integral; reembolso parcial não existe.
- Em unidade encerrada à força, receber por ordem **não concluída** exige reabrir (de preferência para resolver pendências), o que precisa de vaga.
- No encerramento **comum** com prazo vencido, um orçamento aprovado sem ordem não tem saída pela conta: a ordem é recusada e o cancelamento só existe na reabertura para pendências. Resta a Bortys prorrogar ou encerrar à força.
- O bloqueio do encerramento forçado é **da unidade**. Uma empresa (com CNPJ) ainda pode abrir ou reativar outro estabelecimento dentro do contratado; o banco valida os dígitos do CNPJ, não a existência dele. Para impedir a conta inteira, a Bortys a suspende.
- A liberação de retorno não expira; vale até ser usada, revogada ou anulada por novo encerramento forçado.
- O recebimento não é alocado formalmente à obrigação: um recebimento lançado antes de forma solta não impede o registro por ordem. **O financeiro deste modelo não está homologado para operações reais.** Antes delas, é obrigatória a alocação explícita entre recebimentos e obrigações, sem comparar valores iguais, sem ultrapassar o recebido nem o saldo, com histórico de alocações, estornos e conciliação e testes de concorrência e duplicidade ([Roadmap §30.3](../../ROADMAP.md)).
- Cliente que digita CNPJ de outra empresa só é sinalizado à Bortys (`platform_shared_tax_roots`); não há consulta a cadastro oficial.
- A validação por um serviço de aplicação (assinatura de provedor, conferência de valores externos) entra na Onda 2; hoje a validação é a do banco.
- Os privilégios padrão do Supabase foram conferidos e fechados num projeto real de teste; o que ainda depende da aplicação está em [validação no Supabase](../09-validacao-supabase.md).
- Fechar unidade exige isolamento `read committed`.
- Não há avisos de prazo nem de fim de retenção.

## Decisões em aberto
1. **Alcance do bloqueio em empresas.** Hoje vale para a unidade encerrada à força (e, no autônomo, para a conta). Estender a outras unidades da mesma empresa é decisão comercial.
2. **Encerramento comum vencido com orçamento aprovado sem ordem.** Hoje depende de a Bortys prorrogar ou encerrar à força. Dar uma saída à própria conta (por exemplo, o mesmo cancelamento com motivo) muda a regra aprovada e precisa de decisão.
