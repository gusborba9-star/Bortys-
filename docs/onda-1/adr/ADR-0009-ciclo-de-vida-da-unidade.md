# ADR-0009 — Ciclo de vida da unidade, redução de limites, CNPJ e operações após o encerramento

- **Data:** 2026-11-29
- **Estado:** regras aprovadas, incluídas as três decisões de borda fechadas em 2026-11-30, implementadas e testadas no modelo de referência (`supabase/migrations`). A homologação na aplicação e no Supabase pertence à Onda 2. Não está em produção.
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
- O **forçado** é só da Bortys (equipe autorizada, com MFA e justificativa), que escolhe o [alcance do bloqueio](#alcance-do-bloqueio-forçado). Grava cada pendência, valores, data, responsável e motivo em registro somente de inclusão. Não extingue obrigações, direitos de terceiros nem contestações.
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
| Encerramento forçado (`platform_close_unit`) | proprietário ou operador da Bortys (alcance ampliado: só o proprietário) | grava `operation_release = required` na unidade |
| Reabrir para pendências (`reopen_unit_for_closing`) | conta, `units.manage` | em encerramento, **com o prazo vencido** |
| Prorrogar o prazo (`platform_extend_unit_closing`) | proprietário ou operador da Bortys | permite resolver pendências; não libera operação; vale só até o próximo encerramento |
| Liberar o retorno (`platform_release_unit_operation`) | **só o proprietário** da Bortys, com MFA e motivo | `granted`; não reativa nem dá prazo |
| Revogar liberação não usada (`platform_revoke_unit_operation_release`) | só o proprietário da Bortys | volta a `required` |
| Reativar (`reopen_unit`) | conta, `units.manage` | exige a liberação e a consome; limites e empresa ativa continuam valendo |

- Essa liberação é a da **unidade**. Bloqueio de empresa legal ou de conta tem liberação própria; para a unidade encerrada voltar sob um deles, são necessárias as duas.
- O bloqueio atravessa novos ciclos até ser liberado; um novo encerramento forçado anula liberação não usada; liberar a vaga retida não libera a operação.
- O gatilho do banco recusa a reativação por qualquer caminho, não só pelas funções.
- Em unidade sob bloqueio, mesmo com liberação ainda sem uso, a conta **não grava CNPJ**: o número estenderia o bloqueio a quem também o usa. Se uma correção deixou a unidade sem CNPJ, quem o grava é o proprietário da Bortys.
- **Autônomo** tem uma só operação: com unidade bloqueada, também não cria outra, não reativa outra mais antiga e não se regulariza sozinho como empresa, nem ganha conta nova — vale para quem é proprietário hoje e para quem era no momento do encerramento, mesmo que a conta troque de dono.
- Os proprietários de um forçado anterior continuam alcançados enquanto a unidade não voltar a operar, mesmo que ela seja encerrada à força de novo já sob outro dono.
- Unidade **liberada** pode voltar mesmo que outra com o mesmo CNPJ continue bloqueada; a outra depende da liberação dela.
- A liberação usada fica registrada na unidade, para aquele CNPJ (`released_tax_id`, `released_at`): nos ciclos seguintes ela não volta a ser presa por bloqueio **anterior** ao retorno. Bloqueio do mesmo CNPJ decidido **depois** a alcança; a saída é a Bortys forçar de novo esta unidade e liberá-la. O registro não passa a outra unidade nem a outro número.
- **Correção cadastral que mexe em bloqueio é só do proprietário** da Bortys: CNPJ, raiz ou tipo, quando o valor anterior ou o novo está sob bloqueio de qualquer conta, quando a correção toca unidade bloqueada (mesmo sem CNPJ; a troca de tipo toca todas da conta), ou quando a conta corrigida tem bloqueio ampliado ainda sem uso. O operador não libera nem estende, por correção, o que não pode liberar ou aplicar diretamente. A permissão de atravessar o bloqueio da própria conta vem da função de correção, não do cargo de quem chama.

### Bloqueio sobre unidade já encerrada
Aplicado pelo proprietário da Bortys, com a mesma função (`platform_close_unit`). Não reabre a unidade, não cria ciclo e não altera retenção, vaga ou pendências. A decisão é gravada em `closed_unit_blocks` (somente inclusão, que a conta não lê): data, proprietários, responsável e motivo. Para a memória de proprietários e para o mesmo CNPJ, vale como um encerramento forçado:
- os proprietários do momento ficam alcançados mesmo que a conta troque de dono; os de um bloqueio ainda pendente são mantidos, e os de um ciclo já encerrado pelo retorno à operação não voltam;
- alcança outro cadastro do mesmo CNPJ liberado antes da decisão.

### Alcance do bloqueio forçado
A Bortys escolhe no próprio encerramento (`p_scope`), com justificativa e auditoria. Sem escolha, vale **unidade**; nenhum encerramento amplia o bloqueio sozinho.

| Alcance | Quem aplica e libera | O que recusa |
|---|---|---|
| Unidade (`unit`, padrão) | aplica: operador ou proprietário; libera: proprietário | reativar aquela unidade; abrir ou reativar outra com o mesmo CNPJ, em qualquer conta; no autônomo, outra unidade ou outra conta |
| Empresa legal (`legal_entity`) | só o proprietário da Bortys | o acima e: abrir ou reativar unidade daquela empresa; registrar a raiz do CNPJ dela em outro cadastro; conta nova do mesmo proprietário com a mesma raiz, ou sem CNPJ que mostre ser outra empresa |
| Conta (`account`) | só o proprietário da Bortys | o acima, para todas as empresas da conta, e: criar empresa legal ou unidade, reativar qualquer uma, qualquer conta nova do proprietário e **operação comercial nova** em todas as unidades, inclusive as que seguem ativas |

- Sob bloqueio de empresa legal, quem já operava segue operando. Sob bloqueio de conta, as unidades ativas só **resolvem o que existe** (a mesma lista fechada do encerramento); cadastros de cliente e catálogo continuam permitidos. Em encerramento comum, o orçamento aprovado não ganha ordem.
- O que identifica o bloqueado é gravado em `operation_blocks` no momento: raízes de CNPJ e proprietários (ativos ou suspensos; convite não aceito não conta), somados aos atuais. Entram também os proprietários de um bloqueio anterior da unidade que ainda não voltou a operar. Tirar o CNPJ ou trocar o dono não abre atalho.
- **CNPJ presente em outra conta** pode ser de terceiro: em qualquer alcance, **inclusive no da unidade** (desde 2026-12-01), o bloqueio só é gravado depois de o **proprietário** da Bortys dizer se o alcança (`p_include_shared_roots`). Sem a resposta, nada é encerrado; a resposta fica na auditoria. Quando a decisão é poupar, são poupadas **só as contas que já tinham a raiz** naquele momento, cada uma só nas raízes que já tinha: conta nova, outro cadastro ou outra raiz bloqueada continuam recusados.
- **Quem chega depois** é recusado com mensagem neutra (`tax id requires verification by Bortys`), que não menciona bloqueio. Verificada a titularidade fora do sistema, o proprietário da Bortys poupa **aquela conta naquela raiz** (`platform_set_block_exception`, com motivo e segundo fator), sem liberar o bloqueado, e pode desfazer. A conta bloqueada e quem tem proprietário em comum com ela continuam recebendo a mensagem de bloqueio.
- A exceção vale só enquanto as contas não tiverem proprietário em comum (conferido a cada uso) e a titularidade da poupada for conhecida; **bloqueio novo exige decisão nova**. O registro (`block_exceptions`, somente inclusão) e a auditoria dele são da plataforma: nenhuma das duas contas vê a outra.
- Cada bloqueio é liberado sozinho (`platform_release_operation_block`) e a liberação pode ser revogada (`platform_revoke_operation_block_release`) **enquanto não usada**. Uso é a primeira operação que o bloqueio teria recusado; resolver pendências, inclusive pelas operações nomeadas, não conta. Liberar um não libera outro, nem a unidade.
- Liberar vaga retida ou prorrogar prazo não levanta bloqueio.
- Decisão e cadastro não se cruzam: quem cria ou libera um bloqueio, ou corrige identificação, passa na frente na fila (trava de transação) e atualiza uma linha única (`app.block_registry`) que todo registro e reativação leem travada. Cadastros que chegam em sequência não adiam a decisão.
- **Fila por conta:** cada gravação operacional entra compartilhada numa fila da própria conta antes de travar a unidade (`a0_account_gate`, nas mesmas 12 tabelas do controle de estado). Quem decide sobre unidades — encerramento forçado, liberação de bloqueio, correção cadastral, ciclo da unidade e preenchimento de CNPJ — entra sozinho, depois da trava da empresa e antes da fila geral. Assim um lote em várias unidades não empata com a decisão, e a espera por uma conta não segura os cadastros das outras.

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
- só em unidade em encerramento que já não pode dar ordem a ele: **reaberta para pendências** (com ou sem prazo) ou em **encerramento comum com o prazo vencido**. Unidade ativa, encerrada ou em encerramento comum dentro do prazo recusa;
- só orçamento aprovado que nunca teve ordem de serviço, nem cancelada;
- permissão `quotes.approve` na unidade, módulo de vendas ativo e motivo obrigatório;
- registro próprio, somente de inclusão (`quote_cancellations`), com responsável e data;
- a aprovação original continua no orçamento (`approved_at`, `approved_by`, gravados pelo banco);
- nenhum lançamento, pagamento ou registro financeiro é criado, alterado ou apagado;
- cancelado é estado final: não volta a aprovado nem vira ordem, mesmo com a unidade operando de novo;
- o cancelamento e a criação da ordem travam o mesmo orçamento: em disputa, só um dos dois acontece. Exige isolamento `read committed`.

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
Arquivos em [`tests/`](../../../tests): `L` = `test_unit_lifecycle.py`, `P` = `test_post_closure.py`, `R` = `test_limit_reductions.py`, `C` = `test_cnpj.py`, `O` = `test_organization_limits.py`, `F` = `test_forced_closure.py`, `B` = `test_block_scopes.py`.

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
| Cancelamento só na reabertura para pendências ou no prazo vencido, e sem ordem | F `cancellation_is_refused_outside_overdue_or_resolution_closing`, `quote_that_originated_an_order_is_not_cancelled`, `work_order_keeps_the_quote_that_originated_it` |
| Prazo vencido: a conta cancela, com as mesmas restrições | B `account_cancels_its_approved_quote_after_the_deadline`, `overdue_cancellation_keeps_every_other_restriction`, `overdue_quote_with_any_order_is_not_cancelled`, `quote_cancelled_after_the_deadline_never_becomes_an_order`, `extension_closes_the_door_on_a_normal_closing` |
| Cancelamento e ordem em disputa: um só vence | B `order_started_before_the_deadline_wins_over_the_cancellation`, `order_attempted_during_the_cancellation_is_refused` |
| Bloqueio em unidade encerrada guarda os proprietários e só os do bloqueio pendente | B `block_on_a_closed_unit_remembers_who_owned_the_account`, `owners_of_a_closed_unit_block_follow_later_decisions`, `block_on_a_closed_unit_does_not_revive_owners_of_a_finished_cycle` |
| Alcança o mesmo CNPJ liberado antes; registro privado e imutável | B `block_on_a_closed_unit_reaches_a_registration_released_earlier`, `closed_unit_block_decisions_are_private_and_immutable` |
| Unidade é o padrão; ampliar é só do proprietário da Bortys | B `unit_scope_is_the_default_and_creates_no_wider_block`, `only_the_bortys_owner_applies_a_wider_block`, `invalid_scope_or_reason_closes_nothing` |
| Empresa legal: abertura, reativação e outros cadastros recusados | B `entity_block_refuses_opening_and_reopening_in_that_company_only`, `entity_block_follows_the_tax_root_into_other_registrations`, `entity_block_and_new_accounts_of_the_same_owner` |
| Conta: nada novo, pendências resolvíveis | B `account_block_stops_new_commercial_operations_in_active_units`, `account_block_stops_commitments_on_what_already_exists`, `account_block_still_lets_the_account_resolve_what_exists`, `account_block_does_not_leak_through_a_normal_closing` |
| Liberação no mesmo alcance, revogável só sem uso | B `releasing_the_block_does_not_release_the_closed_unit_and_vice_versa`, `each_block_is_released_on_its_own`, `first_commercial_operation_uses_an_account_release`, `unused_block_release_can_be_revoked` |
| Outro cadastro, dono ou CNPJ não contorna | B `co_owner_added_after_the_block_is_covered_and_the_original_stays_covered`, `unit_scope_keeps_that_establishment_out_of_other_accounts`, `replacing_the_owner_does_not_free_a_blocked_self_employed`, `operator_cannot_free_the_tax_id_of_a_blocked_unit`, `operator_cannot_change_the_kind_of_a_blocked_account`, `account_cannot_put_a_tax_id_on_its_blocked_unit`, `account_still_fills_the_tax_id_of_an_unblocked_unit` |
| CNPJ compartilhado exige decisão | B `shared_tax_root_needs_an_explicit_decision`, `shared_tax_root_reached_by_the_block_when_decided`, `a_spared_root_is_spared_only_for_who_already_had_it`; S (`test_shared_tax_root.py`) `shared_root_asks_the_bortys_owner_even_for_the_unit_scope`, `sparing_at_closing_frees_who_already_had_the_root_and_nobody_else` |
| Titular verdadeiro não fica preso, sem libertar o bloqueado | S `the_true_holder_is_refused_neutrally_and_freed_without_freeing_the_blocked_account`, `wider_blocks_also_accept_the_individual_decision`, `a_later_block_needs_a_new_decision`, `the_exception_dies_when_the_accounts_come_to_share_an_owner`, `only_the_bortys_owner_with_mfa_decides`, `the_decision_is_audited_only_for_the_platform` |
| Correção cadastral não libera nem estende bloqueio pelo operador | B `operator_cannot_free_another_account_by_correcting_it`, `operator_cannot_free_another_account_by_changing_its_kind`, `operator_cannot_extend_a_block_to_a_third_party`, `staff_who_is_also_a_customer_gets_no_shortcut`, `a_correction_that_moves_a_block_cannot_be_overtaken` |
| Quem tem direito não fica preso | B `both_released_twins_return_in_any_order`, `sparing_a_shared_root_does_not_trap_the_owner_in_new_companies`, `named_operations_under_a_block_do_not_use_up_the_release`, `operator_authority_returns_once_the_release_is_used` |
| Gravação em lote não empata com a decisão nem a segura para os outros | B `writes_across_units_do_not_deadlock_with_a_decision`, `using_a_release_does_not_deadlock_with_a_change_to_another_unit`, `a_decision_waiting_for_an_account_does_not_hold_up_the_others`, `writes_of_the_same_account_do_not_queue_behind_each_other`, `every_operational_table_goes_through_the_account_queue` |
| Liberação usada vale nos ciclos seguintes, só contra bloqueios anteriores | B `a_returned_unit_keeps_its_release_in_later_cycles`, `a_block_decided_after_the_return_reaches_the_unit_again`, `a_release_does_not_travel_to_another_registration_of_the_same_tax_id`, `a_release_memory_holds_only_for_the_number_it_was_given_for`, `release_memory_is_written_only_by_the_lifecycle` |
| Poupar vale por conta e raiz; donos anteriores acompanham o bloqueio ampliado; operador não grava CNPJ em unidade bloqueada | B `a_spared_account_is_spared_only_for_the_roots_it_had`, `a_wider_block_on_a_second_closure_remembers_the_first_owners`, `operator_cannot_put_a_tax_id_on_a_blocked_unit` |
| A decisão não é adiada nem cruzada | B `registrations_arriving_after_a_decision_wait_behind_it`, `third_party_registration_cannot_slip_past_a_revocation`, `cancellation_locks_the_unit_in_a_way_an_order_in_progress_accepts` |
| Decisão e cadastro não se cruzam, em qualquer isolamento | B `commercial_write_cannot_slip_past_an_account_block`, `registration_in_another_account_cannot_slip_past_a_block`, `new_account_cannot_slip_past_a_block`, `revocation_waits_for_the_operation_that_uses_the_release` |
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
- **Pessoa nova com CNPJ novo não é identificável.** O banco reconhece raiz de CNPJ e identificador de usuário, não a pessoa nem a existência do CNPJ.
- Não são alcançados: dar papel de proprietário a quem está bloqueado numa conta de terceiro, nem contas que essa pessoa já tinha (salvo pelo CNPJ).
- A recusa a quem só coincide no CNPJ não cita bloqueio, mas ainda indica que o número precisa de verificação. Não há registro das tentativas recusadas: o contato chega pelo suporte.
- **Regra do SQL de referência:** raiz compartilhada exige escolha explícita; a opção de poupar só exclui pares existentes com conjuntos de titulares ativos conhecidos e disjuntos. Contas com titular coincidente/desconhecido e novos cadastros permanecem alcançados até decisão individual (`platform_set_block_exception`); a tela dessa decisão fica no Control Center da Onda 2.
- A resposta dada no encerramento não é reescrita; muda-se por decisão individual posterior, conta a conta.
- O proprietário de conta bloqueada que dá o papel de proprietário a um membro o coloca sob o bloqueio de conta nova.
- O proprietário da Bortys, ao corrigir a raiz dentro de uma conta bloqueada para uma raiz usada por outra, estende o bloqueio a ela (com a confirmação de raiz compartilhada).
- Enquanto uma decisão espera a fila de uma conta, as gravações novas daquela conta esperam atrás dela.
- Só uma transação com **vários comandos** que misture gravações e uma função de decisão (ou grave cadastro depois de consumir uma liberação) pode terminar em impasse: o banco aborta um lado e a operação se repete, sem nada pela metade. Cada chamada da API é uma transação; a aplicação não deve juntar essas duas coisas numa só.
- Co-proprietário convidado e que ainda não aceitou não é alcançado pelo bloqueio de conta nova.
- Enquanto a conta tiver bloqueio ampliado sem uso, mesmo já liberado, o operador não corrige cadastro nenhum dela.
- Uma transação mantida aberta durante um cadastro faz a decisão de bloqueio esperar. A aplicação não deve manter transação aberta entre chamadas, e precisa de tempo limite de transação (Onda 2).
- Sob bloqueio de conta, um orçamento aprovado sem ordem em unidade **ativa** não ganha ordem nem é cancelado ali: a saída é iniciar o encerramento e cancelar com o prazo vencido, ou a liberação.
- A liberação de retorno não expira; vale até ser usada, revogada ou anulada por novo encerramento forçado.
- O recebimento não é alocado formalmente à obrigação: um recebimento lançado antes de forma solta não impede o registro por ordem. **O financeiro deste modelo não está homologado para operações reais.** Antes delas, é obrigatória a alocação explícita entre recebimentos e obrigações, sem comparar valores iguais, sem ultrapassar o recebido nem o saldo, com histórico de alocações, estornos e conciliação e testes de concorrência e duplicidade ([Roadmap §30.3](../../ROADMAP.md)).
- Cliente que digita CNPJ de outra empresa só é sinalizado à Bortys (`platform_shared_tax_roots`); não há consulta a cadastro oficial.
- A validação por um serviço de aplicação (assinatura de provedor, conferência de valores externos) entra na Onda 2; hoje a validação é a do banco.
- Os privilégios padrão do Supabase foram conferidos e fechados num projeto real de teste; o que ainda depende da aplicação está em [validação no Supabase](../09-validacao-supabase.md).
- Fechar unidade exige isolamento `read committed`.
- Não há avisos de prazo nem de fim de retenção.

## Decisões fechadas em 2026-11-30

As três decisões abaixo encerram as lacunas de política. A implementação no SQL de referência e nos testes foi concluída na Onda 1 (ver o estado abaixo).

1. **Mesmo CNPJ em outra conta — conflito explícito, sem bloqueio silencioso de terceiro.**
   - A coincidência de CNPJ/raiz entre contas é um sinal de conflito, não prova suficiente de identidade do titular, controle comum ou fraude.
   - Antes de bloquear, impedir abertura/reativação ou propagar bloqueio para outra conta por causa de uma raiz compartilhada, a Bortys deve registrar uma decisão explícita e auditada sobre as contas/unidades alcançadas.
   - A decisão de alcance exige ação explícita e auditada do proprietário da Bortys. Quando a opção for poupar contas já existentes, o modelo só as exclui se ambas as contas tiverem titulares ativos conhecidos e os conjuntos de titulares forem disjuntos; a exclusão fica registrada por par conta/raiz. Titularidade coincidente ou desconhecida não recebe exceção automática.
   - Cadastro futuro não herda exceção de conta poupada anteriormente: fica sujeito ao bloqueio até análise. O Control Center da Onda 2 deverá oferecer adjudicação individual por conta/raiz, com motivo e trilha de auditoria, para resolver casos ambíguos sem liberar o bloqueio inteiro.
   - A liberação de uma unidade continua específica à unidade, à conta e ao conjunto de titulares considerados no ato. Um bloqueio posterior só alcança a unidade liberada após decisão explícita posterior, nunca por efeito colateral silencioso.

2. **Uso da liberação — vinculação à conta e aos titulares alcançados.**
   - A liberação é consumida somente por uma operação da conta bloqueada ou de proprietário abrangido pelo registro do bloqueio, dentro do escopo autorizado.
   - Cadastro, correção ou operação iniciado por terceiro não consome a liberação e não impede sua revogação.
   - A identidade da conta e dos proprietários considerados é congelada no registro de decisão; alterações posteriores de titularidade não transferem nem ampliam a liberação.
   - A primeira operação elegível da conta/titular autorizado consome a liberação de forma atômica e idempotente. A revogação só é possível enquanto não houver esse uso.

3. **Bloqueio sobre unidade já encerrada — permitido sem reabertura.**
   - A Bortys pode registrar ou ampliar administrativamente um bloqueio sobre unidade já encerrada, respeitando as mesmas regras de alcance, titularidade, justificativa, MFA e auditoria aplicáveis ao bloqueio.
   - O ato não reabre a unidade, não reinicia nem estende os 30 dias de retenção, não libera vaga e não altera ou elimina pendências, obrigações ou direitos de terceiros.
   - O bloqueio passa a ser verificado em qualquer tentativa futura de reativação, abertura de unidade substituta ou operação que esteja dentro do alcance decidido.
   - Reabrir a unidade para resolver pendências continua sendo uma operação separada e restrita; não é pré-requisito para registrar o bloqueio.

## Estado de implementação

- **Decisão de produto/política:** concluída nesta ADR em 2026-11-30.
- **CNPJ compartilhado:** escolha explícita, exclusão apenas de titulares ativos disjuntos e não propagação de exceção para novos cadastros implementadas no SQL de referência; adjudicação individual pela interface é Onda 2.
- **Consumo e alcance da liberação:** restritos à conta bloqueada ou a titulares abrangidos; terceiro com raiz coincidente e titularidade distinta continua bloqueado e não consome a liberação — implementado no SQL de referência.
- **Unidade encerrada:** bloqueio administrativo sem novo ciclo, retenção ou mudança de estado, com memória própria da decisão (`closed_unit_blocks`) para proprietários e mesmo CNPJ — implementado no SQL de referência. A primeira versão não guardava essa memória; corrigido em 2026-11-30.
- **Testes:** validação em 2026-11-30: 596/596 testes PostgreSQL 17 e 290/290 sabotagens detectadas na CI `auditoria`, run [46541133521](https://github.com/gusborba9-star/Bortys-/actions/runs/46541133521). A matriz cobre regressão, autorização, concorrência e sabotagem.
- **Homologação no Supabase e na aplicação:** pertence à Onda 2, após migrations, autenticação real e implementação do serviço de aplicação.
- A política e o modelo de referência estão implementados e validados; isso não declara aplicação, banco Supabase, integração ou operação real homologados.
