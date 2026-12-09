# Dívida da auditoria por sabotagem: triagem única dos 66 sobreviventes

Data: 2026-12-09. Branch `triagem-sobreviventes`. Origem: `tools/audit/known_survivors.json` (66 mutações que nenhum teste detectava).
Método: para cada entrada, localizar a migration mais recente que define o objeto, conferir se a proteção existe, escrever o teste que a prova e confirmar com `tools/audit/audit.py --only ... --update-detectors` que o teste reprova com a mutação. Nenhuma suíte inteira foi rodada.

## Resultado

| Veredito | Quantidade | Significado aqui |
|---|---|---|
| P0 | 0 | Nenhum acesso indevido, quebra de isolamento, bypass ou perda de dados reproduzível. Todas as proteções existem no código vigente. |
| P1 | 0 | Nenhuma falha comprovada de integridade ou regra essencial no produto: nenhum teste novo revelou defeito, nenhuma migration nova foi necessária. |
| P2 | 66 | Lacuna de cobertura (guarda existente sem teste), mutação equivalente ou limite do método. |

Destino das 66: 58 mortas por teste (9 delas já eram detectadas pelos testes existentes assim que a mutação passou a apontar para a definição vigente; 49 por testes novos), 6 equivalentes removidas com justificativa técnica, 2 mutações obsoletas da área de recebíveis mantidas na lista (fora do escopo desta triagem).

## Achados do motor de auditoria (a causa de a lista estar errada)

| Achado | Gravidade | Correção |
|---|---|---|
| F1. `detectors.json` guardava um detector falso para 41 dos sobreviventes (30 apontavam para `test_schema_registry.py::test_every_next_route_page_and_handler_is_registered`). Com detector registrado, o `audit.py` não rodava o teste novo (`--first` só vale sem detector) e o arquivo do detector passava. A dívida ficava invisível e imune a teste novo. | P1 de processo | Detectores falsos removidos; os verdadeiros foram regravados por `--update-detectors`. |
| F2. Nove mutações de importação apontavam para `customer_match` e `start_customer_import` do arquivo antigo (migration 21 e importação), funções que a migration `20261206150000_customer_origin.sql` descarta e recria. A mutação mexia em código morto e o que está em produção não era testado pela auditoria. | P1 de processo | Reapontadas para a definição vigente; os testes existentes já as detectam. |
| F3. Seis proteções são redundantes por construção (ver "Equivalentes"). | P2 | Mutações removidas com justificativa. |

## Tabela por mutação

Legenda do veredito: todas P2; "seg" marca guarda de segurança, isolamento ou permissão. Ação: "morta" = teste novo reprova com a mutação; "morta (existente)" = teste que já existia reprova depois do reapontamento; "equivalente" = mutação removida; "mantida" = segue na lista.

### Anexos (`20261207100000_attachments.sql`)

| Mutação | Comportamento | Proteção | Teste | Veredito | Ação |
|---|---|---|---|---|---|
| anexos: abertura sem permissão de leitura | abrir arquivo sem `customers.read` | `require_perm` em `open_attachment` (a visibilidade da ficha já exige leitura, então só o código de erro diferia) | `test_each_attachment_function_asks_for_its_own_permission_before_anything_else` | P2 seg | morta |
| anexos: registro sem permissão de escrita | quem só lê registra anexo | `require_perm(customers.write)` em `register_attachment` | mesmo teste | P2 seg | morta |
| anexos: remoção sem permissão de escrita | quem só lê remove anexo | `require_perm(customers.write)` em `remove_attachment` | mesmo teste | P2 seg | morta |
| anexos: cadastro sem auditoria de linha | registro sem trilha de linha | trigger `zz_audit` | `test_registering_is_audited_by_row_and_the_trail_names_columns_not_values` | P2 seg | morta |
| anexos: chave do arquivo muda | trocar a chave de armazenamento por função | gatilho de identidade `guard_attachment_change` | `test_even_through_the_functions_key_name_and_retention_never_change` | P2 | morta |
| anexos: nome muda | renomear anexo por função | mesmo gatilho | mesmo teste | P2 | morta |
| anexos: validade da retenção muda | encurtar ou estender a retenção | mesmo gatilho | mesmo teste | P2 | morta |
| anexos: tabela legível pela empresa | `authenticated` lê a tabela | `revoke` explícito (os privilégios padrão do esquema já negam; este é a segunda camada) | `test_the_explicit_revokes_close_the_attachment_tables_on_their_own` (concede de volta, executa o comando da migration e exige acesso fechado) | P2 seg | morta |
| anexos: catálogo de tipos legível pela empresa | idem, no catálogo | idem | mesmo teste | P2 seg | morta |

### Atendimento em campo (`20261207110000_field_visits.sql`)

| Mutação | Comportamento | Proteção | Teste | Veredito | Ação |
|---|---|---|---|---|---|
| campo: anônimo agenda | `anon` executa a confirmação de orientação | `revoke ... from public, anon` | `test_the_explicit_revokes_close_the_visit_table_and_the_anonymous_confirmation` | P2 seg | morta |
| campo: tabela legível pela empresa | `authenticated` lê a tabela | `revoke` explícito | mesmo teste | P2 seg | morta |
| campo: cadastro sem auditoria de linha | visita sem trilha de linha | trigger `zz_audit` | `test_scheduling_is_audited_by_row_and_the_customer_list_hides_cancelled_visits` | P2 seg | morta |
| campo: lista do cliente mostra canceladas | o cliente vê visita cancelada | filtro em `my_field_visits` | mesmo teste | P2 | morta |
| campo: confirmação por outro cliente | um cliente confirma a orientação de visita de outro (a mesma empresa) | `customer_id = l.customer_id` em `confirm_field_visit_guidance` | `test_a_customer_confirms_only_the_guidance_of_their_own_visit` (visita de outro cliente com orientação pendente) | P2 seg | morta |
| campo: pendência fora da carteira | quem tem a guarda lista pendência de cliente que não enxerga | `can_see_customer` em `field_visits_pending` | `test_the_pending_queue_never_shows_a_customer_outside_the_callers_portfolio` | P2 seg | morta |

### Pedido de contato e conversão (`20261207150000_public_contact_convert.sql`, `20261207160000_public_booking.sql`)

| Mutação | Comportamento | Proteção | Teste | Veredito | Ação |
|---|---|---|---|---|---|
| contato: limpeza apaga pedido aceito | a limpeza oportunista apagaria pedido aceito sem conversão | filtro de status em `request_public_contact` | `test_the_cleanup_removes_converted_requests_but_keeps_the_accepted_ones_that_never_became_anything` | P2 | morta |
| conversão: casamento por nome parecido ou qualquer | qualquer telefone casa, vazando cadastros alheios na lista de "parecidos" | comparação por chave de telefone em `public_contact_matches` | `test_a_match_needs_the_same_phone_not_just_any_phone` | P2 seg | morta |
| conversão: cliente de outra pessoa jurídica | cliente de uma empresa legal ligado a unidade de outra | conferência em `convert_public_contact` (a chave estrangeira de `service_requests` é a segunda camada) | `test_a_customer_of_another_legal_entity_cannot_be_attached_to_a_unit_of_this_one` | P2 seg | morta |
| conversão: descartado converte | pedido descartado converte (a trigger de pedido tratado também barra, com outra mensagem) | conferência de status na função | `test_a_dismissed_or_expired_request_is_refused_by_the_conversion_itself` | P2 | morta |
| conversão: vencido converte | pedido vencido converte | conferência de validade | mesmo teste | P2 | morta |
| conversão: orçamento sem permissão de orçamentos | orçamento sem `quotes.write` | `has_perm(quotes.write)` | `test_conversion_asks_for_each_permission_it_uses_before_creating_anything` | P2 seg | morta |
| conversão: sem permissão de clientes | cria cliente sem `customers.write` (a função é definer) | `require_perm(customers.write)` | mesmo teste (cliente novo, sem passar pelo casamento) | P2 seg | morta |
| conversão: sem permissão de solicitações na unidade | cria solicitação sem `requests.write` | `has_perm(requests.write, unidade)` | mesmo teste | P2 seg | morta |
| conversão: vínculo reescrito | reescrever o instante da conversão | `guard_public_contact` | `test_the_conversion_link_and_its_time_cannot_be_rewritten` | P2 | morta |

### Direitos, lembrete e perfil público

| Mutação | Comportamento | Proteção | Teste | Veredito | Ação |
|---|---|---|---|---|---|
| direitos: tabela de exceções legível pela empresa | `authenticated` lê `features` e `tenant_features` | `revoke` explícito (privilégio padrão já nega) | `test_the_explicit_revoke_closes_the_feature_tables_on_its_own` | P2 seg | morta |
| lembrete: ligar aberto a anônimos | `anon` liga o lembrete de reservas | a migration `20261206120804_restore_reviewed_rpc_authenticated_execute.sql` revoga `anon` da função e aborta se sobrar privilégio; a allowlist de `anon` em `test_isolation.py` cobre o estado final | `test_isolation.py::test_anon_and_public_have_nothing` | P2 | equivalente: o `grant` da mutação é anulado pela migration posterior; a mutação roda antes dela (confirmado: arquivo de isolamento e de lembretes passam) |
| perfil: contador aberto a anon | `anon` ou `authenticated` zeram o contador da leitura pública | `revoke` explícito de `app.public_read_guard` | `test_the_explicit_revoke_closes_the_counter_function_on_its_own` | P2 seg | morta |
| perfil: cor fora da lista na tabela | cor livre gravada direto | `check (accent in ...)` | `test_the_table_itself_refuses_a_color_outside_the_list` | P2 | morta |
| perfil: sem trava de truncate | `truncate` do perfil | trigger `no_truncate` por tabela | `test_each_table_trigger_refuses_the_truncate_on_its_own` (desliga o gatilho da tabela irmã e exige 42501) | P2 seg | morta |
| perfil: serviços sem teto | mais de 30 serviços | `cardinality > 30` em `set_public_services` | `test_every_service_up_to_the_ceiling_is_accepted_and_one_more_is_not` | P2 | morta |
| perfil: publicar empresa suspensa | publicar com a empresa suspensa | `app.require_perm` já exige empresa ativa (`member_active`), então a conferência de situação em `publish_public_profile` é inalcançável | `test_a_suspended_company_cannot_be_published_even_by_its_owner` (comportamento ponta a ponta: 42501, nada publicado) | P2 | equivalente |
| perfil: salvar sem o recurso | salvar perfil sem o direito `crm.public_profile` | o gatilho `a_feature_gate` (insert ou update) exige o recurso com o mesmo erro e a mesma mensagem | `test_the_right_is_off_by_default_so_nothing_is_published_until_the_platform_decides` | P2 | equivalente |
| perfil: serviços repetidos | lista com serviço repetido | a contagem de serviços ativos distintos (`count(*) <> cardinality`) já recusa repetido com o mesmo código 22023 | `test_services_are_chosen_one_by_one_and_prices_show_only_when_asked` | P2 | equivalente |

### Importação (`20261206150000_customer_origin.sql`, reapontadas; ver F2)

| Mutação | Comportamento | Proteção | Teste | Veredito | Ação |
|---|---|---|---|---|---|
| importação: conferência sem permissão de importar | `customer_match` sem `customers.import` | `has_perm` em `customer_match` | `test_only_who_may_import_imports_and_only_in_their_own_company` | P2 seg | morta (existente) |
| importação: início sem permissão de importar | iniciar importação sem permissão | `require_perm` em `start_customer_import` | mesmo teste | P2 seg | morta (existente) |
| importação: conferência vê clientes de outras carteiras | a conferência passa a rodar com poder do banco e vê carteiras alheias | `security invoker` + RLS | `test_in_a_clinic_the_importer_owns_what_was_imported_and_never_learns_about_other_portfolios` | P2 seg | morta (existente) |
| importação: conferência grande demais aceita | mais de 1000 linhas por chamada | limite de 1000 | `test_the_limits_and_the_bad_rows_are_refused` | P2 | morta (existente) |
| importação: total absurdo aceito | total acima de 100000 | limite de 100000 (a restrição da tabela também reprova) | mesmo teste | P2 | morta (existente) |
| importação: e-mail repetido não é visto | e-mail igual não é reconhecido | ramo `email` do casamento | `test_the_match_rules_email_phone_with_name_and_phone_alone` | P2 | morta (existente) |
| importação: telefone sem nome igual vira repetido | telefone igual com nome diferente vira "repetido" | ramo `phone_same_name` | mesmo teste | P2 | morta (existente) |
| importação: só nome casa com quem tem contato | linha só com nome casa com cadastro que tem contato | exigência de cadastro sem contato | mesmo teste | P2 | morta (existente) |
| importação: só nome não repete | linha só com nome não é detectada como repetida | ramo `name_only` | `test_a_spreadsheet_is_imported_and_the_repeated_rows_are_not` | P2 | morta (existente) |

### Reserva pública (`20261207160000_public_booking.sql`)

| Mutação | Comportamento | Proteção | Teste | Veredito | Ação |
|---|---|---|---|---|---|
| reserva: lista de pedidos de outra empresa | a lista da equipe mostra pedidos (nome, telefone) de outra empresa | `r.tenant_id = p_tenant` em `public_booking_requests` (a permissão da unidade sozinha vale para toda a empresa) | `test_the_list_of_requests_never_shows_another_company_even_to_a_staff_member_with_wide_rights` | P2 seg | morta |
| reserva: decidir sem permissão de agenda | confirmar ou recusar sem `schedule.write` (a confirmação repetida devolvia o cliente) | `require_write(schedule.write)` | `test_staff_decisions_need_schedule_and_customer_rights_and_a_confirmed_booking_is_not_refused` | P2 seg | morta |
| reserva: decidir sem permissão de clientes | decidir sem `customers.write`; erro de validação antes da permissão | `require_perm(customers.write)` | mesmo teste | P2 seg | morta |
| reserva: recusar confirmada | "recusar" reserva confirmada devolve sucesso sem cancelar | conferência de status | mesmo teste | P2 | morta |
| reserva: guarda libera inserção sem condição | com a bandeira pública ligada, qualquer inserção passa sem permissão de agenda | `guard_booking` (só provisória, sem cliente, do canal público) | `test_the_public_flag_lets_through_only_a_provisional_booking_without_customer_and_its_expiry` (tabela de prova com o mesmo gatilho, chamada por quem não tem escrita; o administrador do banco passa pela permissão e não distingue) | P2 seg | morta |
| reserva: guarda libera qualquer vencimento | com a bandeira ligada, qualquer reserva "vence" sem permissão | idem | mesmo teste | P2 seg | morta |
| reserva: horário fora da escala | `slot_fits` ignora a escala do profissional | `opens <= início and fim <= closes` | `test_the_single_definition_of_a_free_time_refuses_what_the_grid_would_never_offer` | P2 | morta |
| reserva: atendimento atravessa a meia-noite | atendimento que termina no dia seguinte | conferência de data | mesmo teste | P2 | morta |
| reserva: recurso inativo atende | recurso desativado ainda atende | `r.active` | mesmo teste | P2 | morta |
| reserva: unidade encerrada atende | unidade encerrada ainda atende | `u.state = 'active'` | `test_a_closed_unit_serves_nobody_even_with_hours_and_a_professional` | P2 | morta |
| reserva: folga do serviço ignorada | a folga do serviço pedido não conta contra o que já está reservado | intervalo com `buffer_before`/`buffer_after` | `test_the_buffer_of_the_requested_service_counts_against_what_is_already_booked` | P2 | morta |
| reserva: recurso sem nome público é oferecido | profissional sem nome público é oferecido | `public_label is not null` | `test_only_professionals_with_a_public_name_and_services_that_are_on_are_offered` | P2 | morta |
| reserva: serviço desligado aparece | serviço desligado aparece na lista do perfil | filtro de modo `off` | mesmo teste | P2 | morta |
| reserva: antecedência máxima ignorada | oferece horário além do máximo na borda do último dia | `v_ts <= now() + max_advance_days` | `test_the_offer_stops_at_the_maximum_advance_to_the_minute` (passo de 5 minutos; só deixa de detectar nos últimos 5 minutos do dia) | P2 | morta |
| reserva: chave frouxa | chave de idempotência curta ou com símbolos | regex da chave (a restrição da tabela também reprova) | `test_the_key_must_be_long_and_plain_and_the_hold_follows_the_policy` | P2 | morta |
| reserva: validade ilimitada | retenção de 23 horas em vez da política | `hold_minutes` da política | mesmo teste | P2 | morta |
| reserva: sem teto de provisórias abertas | uma empresa acumula reservas provisórias | teto de 50 | `test_a_company_cannot_be_filled_with_open_provisional_bookings` | P2 seg | morta |
| reserva: conflito não vira recusa | perder a disputa devolve erro 23P01 em vez de "indisponível" | `exception when exclusion_violation` | `test_losing_the_race_for_a_chosen_professional_is_a_polite_refusal_not_an_error` (transação concorrente real) | P2 | morta |
| reserva: sem tentar o próximo profissional | perder a disputa pelo primeiro profissional encerra, sem tentar o seguinte | laço de candidatos | `test_losing_the_race_for_the_first_candidate_moves_on_to_the_next_professional` | P2 | morta |
| reserva: sem política o canal abre | sem política de reserva, pedido suspeito é gravado na quarentena | `v_pol.tenant_id is null` | `test_a_company_without_a_booking_policy_stores_nothing_even_with_a_service_switched_on` | P2 seg | morta |
| reserva: confirmar vencida | confirmar reserva com retenção vencida | a conferência da função e o gatilho `guard_booking` levantam o mesmo erro (23514, mesma mensagem) e a transação inteira volta atrás | `test_a_hold_that_ran_out_is_never_confirmed_even_before_anyone_swept_it` (documenta o comportamento; a suíte inteira do arquivo passa com a mutação) | P2 | equivalente |
| reserva: serviço sem duração atende | serviço sem duração aceito em `slot_fits` | com duração nula, o fim do atendimento é nulo e a conferência de horário da escala falha fechada | `test_the_single_definition_of_a_free_time_refuses_what_the_grid_would_never_offer` (duração nula devolve falso) | P2 | equivalente (por propagação de nulo; frágil, mas coberto) |

### Recebíveis (fora do escopo desta triagem, mantidas)

| Mutação | Comportamento | Proteção | Teste | Veredito | Ação |
|---|---|---|---|---|---|
| recebível: cancelar com baixas | cancelar cobrança com baixa | a guarda vigente está em `20261208200000_receivables_installments.sql`; a mutação aponta para a definição substituída do A1 | `test_receivables.py::test_cancel_only_without_payments` (reprova ao reproduzir a mutação na migration vigente) | P2 | mantida: reapontar a mutação (área de recebíveis) |
| recebível: duas cobranças ativas da mesma origem | índice único de origem | o índice foi descartado e recriado com o número da parcela; a mutação vigente é `parcelas: mais de um plano ativo da mesma origem` | mesmo detector da mutação vigente | P2 | mantida: remover quando a área for reaberta |

## Equivalentes removidas de `mutations.py` (justificativa resumida)

1. `lembrete: ligar aberto a anônimos`: a migration posterior revoga `anon` e aborta se sobrar privilégio.
2. `perfil: publicar empresa suspensa`: inalcançável, a permissão já exige empresa ativa.
3. `perfil: salvar sem o recurso`: o gatilho de tabela exige o mesmo recurso, com o mesmo erro.
4. `perfil: serviços repetidos`: subsumida pela contagem de serviços válidos (mesmo código).
5. `reserva: confirmar vencida`: o gatilho levanta o mesmo erro e a transação desfaz tudo.
6. `reserva: serviço sem duração atende`: fecha por propagação de nulo.

Cada uma tem teste de comportamento ponta a ponta no arquivo do módulo; o que se perde é só o aviso de que a camada redundante foi retirada.

## Limites do método registrados

- Revogações explícitas (`revoke`) são camada extra sobre os privilégios padrão do esquema; o teste `explicit_revoke_holds` (em `tests/test_attachments.py`) concede o privilégio de volta, executa o comando exato da migration e exige o acesso fechado, para a retirada do comando não passar despercebida.
- O administrador do banco passa por `app.require_write` sem identidade; guardas de gatilho que dependem dela só se provam com uma sessão sem a permissão (tabela de prova com o gatilho).
