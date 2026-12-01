"""Sabotagens: cada uma retira ou enfraquece uma proteção do modelo.

A auditoria (`audit.py`) exige que algum teste reprove com cada uma. Cada trecho original precisa
aparecer exatamente uma vez no arquivo; se o código mudar, atualize o trecho aqui.
Proteção nova no modelo entra com a sua sabotagem no mesmo envio.
"""
F = "supabase/migrations/20261201000001_foundation.sql"
B = "supabase/migrations/20261201000002_operations_contracts.sql"

M={
 'sem cobertura de papel': (F,"  if app.is_owner(p_tenant) then return; end if;","  return;"),
 'sem exigir proprietário': (F,"      and m.status = 'active' and m.valid_from <= now() and m.valid_until is null) then","      and m.status = 'active' and m.valid_from <= now() and m.valid_until is null) and false then"),
 'sem MFA': (F,"  if not app.is_platform(p_roles) or coalesce(app.claims() ->> 'aal', '') <> 'aal2' then","  if not app.is_platform(p_roles) then"),
 'módulo suspenso ignorado': (F,"and not m.suspended\n","\n"),
 'convite contornável': (F,"     or (p_status = 'suspended' and v.status not in ('active', 'suspended')) then"," then"),
 'revogação mantém papéis': (F,"    delete from public.role_assignments where tenant_id = p_tenant and membership_id = p_membership;\n","    null;\n"),
 'lease ignorado': (F,"  update public.outbox_events set status = 'done', lease_token = null, locked_until = null\n  where id = p_event and status = 'processing' and lease_token = p_lease;","  update public.outbox_events set status = 'done', lease_token = null, locked_until = null\n  where id = p_event and status = 'processing';"),
 'hash de idempotência ignorado': (F,"  if v_row.request_hash <> p_hash then","  if false then"),
 'unidade ignorada': (F,"      and (a.unit_id is null or a.unit_id = p_unit)\n","\n"),
 'sem anti-dupla reserva': (B,"    where (status in ('held', 'confirmed', 'in_progress'))\n","    where (false)\n"),
 'estoque negativo': (B,"check (on_hand >= 0),","check (true),"),
 'orçamento editável': (B,"  if old.status <> 'draft' and\n","  if false and\n"),
 'transições livres': (B,"  if v_perm is null then\n","  if v_perm is null then return new; end if;\n  if v_perm is null then\n"),
 'oráculo em linha de orçamento': (B,"  perform app.require_write(v_line.tenant_id, 'quotes.write', v_line.unit_id);\n",""),
 'agenda de outra unidade': (B,"    raise foreign_key_violation using message = 'resource does not belong to this unit';\n","    null;\n"),
 'leitura aberta': (B,"    v_read := format(v_base, r.read_perm);\n","    v_read := case when r.tbl = 'messages' then 'true' else format(v_base, r.read_perm) end;\n"),
 'total do cliente': (B,"  if old.status = 'draft' then\n    --","  if false then\n    --"),
 'estorno repetível': (B,"  unique (tenant_id, reverses_id),\n",""),
 'origem reescrevível': (B,"'unit_id', 'created_at', 'source_channel'] loop","'unit_id', 'created_at'] loop"),
 'consentimento geral': (B,"('email', 'whatsapp', 'sms', 'phone', 'push', 'portal', 'in_person', 'not_applicable'))","('email', 'whatsapp', 'sms', 'phone', 'push', 'portal', 'in_person', 'not_applicable', 'all', 'any', '', 'Email'))"),
 'tipo de conversa livre': (B,"check (kind in ('sales', 'support', 'campaign', 'recovery'))","check (true)"),
 'limite não aplicado': (F,"    if v_limit is null or v_used > v_limit then","    if false then"),
 'sem registro de limite libera': (F,"    if v_limit is null or v_used > v_limit then","    if v_used > v_limit then"),
 'suspensão libera vaga': (F,"    v_is := coalesce(v_new ->> 'status' <> 'revoked', false);","    v_is := coalesce(v_new ->> 'status' in ('active', 'invited'), false);"),
 'suspenso fora da contagem': (F,"into v_used from public.memberships where tenant_id = v_tenant and status <> 'revoked';","into v_used from public.memberships where tenant_id = v_tenant and status in ('active', 'invited');"),
 'empresa legal sem proprietário': (F,"  if not app.is_owner(p_tenant) then raise exception 'owner required' using errcode = '42501'; end if;\n  insert into","  insert into"),
 'histórico de uso aberto': (F,'  using (tenant_id = any ((select app.owner_tenants())::uuid[]));',"  using (true);"),
 'histórico de uso apagável': (F,"create trigger quota_append_only before update or delete on public.quota_events\n  for each row execute function app.forbid_change();",""),
 'fecha empresa com unidades': (F,"  if p_active is false and exists","  if false and exists"),
 'empresa inativa recebe unidade': (F,"and id = p_entity and active) then","and id = p_entity) then"),
 'unidade muda de empresa': (F,"array['tenant_id', 'id', 'legal_entity_id', 'created_at'] loop","array['tenant_id', 'id', 'created_at'] loop"),
 'desativação sem trava': (B,"and id = (v_row ->> 'unit_id')::uuid for share;","and id = (v_row ->> 'unit_id')::uuid;"),
 'empresa inativa recebe cadastro': (B,"  if v_active is false then\n    raise exception 'legal entity is inactive'","  if false then\n    raise exception 'legal entity is inactive'"),
 'revogação bloqueada': (B,"to_jsonb(new) ->> 'granted' = 'false' then return null; end if;","to_jsonb(new) ->> 'granted' = 'nunca' then return null; end if;"),
 'cliente escolhe empresa do registro': (B,"  new.legal_entity_id := (select u.legal_entity_id from public.units u\n                          where u.tenant_id = new.tenant_id and u.id = new.unit_id);\n","  if new.legal_entity_id is null then\n  select u.legal_entity_id into new.legal_entity_id from public.units u\n  where u.tenant_id = new.tenant_id and u.id = new.unit_id;\n  end if;\n"),
 'cliente escolhe empresa do item': (B,"  new.legal_entity_id := (select c.legal_entity_id from public.customers c\n                          where c.tenant_id = new.tenant_id and c.id = new.customer_id);\n","  if new.legal_entity_id is null then\n  select c.legal_entity_id into new.legal_entity_id from public.customers c\n  where c.tenant_id = new.tenant_id and c.id = new.customer_id;\n  end if;\n"),
 'cliente troca de empresa': (B,"'id', 'legal_entity_id', 'unit_id',","'id', 'unit_id',"),
}

def m(name, f, old, new):
    M[name] = (f, old, new)
m('sem trava de empresa', F, "  for no key update;\nend $$;", "  ;\nend $$;")
m('contagem sem trava', F, "  perform app.lock_quota(v_tenant);\n  if v_is then", "  if v_is then")
m('redução sem trava', F, "  perform app.lock_quota(p_tenant);\n  select * into v from public.tenant_limits", "  select * into v from public.tenant_limits")
m('CNPJ incoerente com a raiz', F, "  if new.tax_id is not null and v_root is distinct from left(new.tax_id, 8) then", "  if false then")
m('empresas veem clientes umas das outras', F, "      and (a.unit_id is null or (u.legal_entity_id = p_entity\n", "      and (a.unit_id is null or (true\n")
m('unidade encerrada lê cadastros comuns', F, "      and (a.unit_id is null or u.state = 'active' or (u.state = 'closing' and p_code like '%.read'))\n", "")
m('em encerramento escreve cadastro comum', F, "      and (a.unit_id is null or u.state = 'active' or (u.state = 'closing' and p_code like '%.read'))\n", "      and (a.unit_id is null or u.state in ('active', 'closing'))\n")
m('em encerramento escreve cliente', F, "           and (u.state = 'active' or (u.state = 'closing' and p_code like '%.read'))))", "           and u.state in ('active', 'closing')))")
m('unidade encerrada grava', B, "  if v_state = 'closed' then\n    raise", "  if v_state = 'closed' then return null;\n    raise")
m('em encerramento grava tudo', B, "  if not app.closing_allows(", "  if false and not app.closing_allows(")
m('DV2 ignorado', F, "               and substr(p, 14, 1) = app.cnpj_check_digit(left(p, 13))::text\n", "\n")
m('DV1 ignorado', F, "              then substr(p, 13, 1) = app.cnpj_check_digit(left(p, 12))::text\n               and", "              then")
m('CNPJ zerado', F, " and p <> repeat('0', 14)", "")
m('empresa sem CNPJ opera', F, "  if v_kind = 'company' and new.tax_id is null and new.state <> 'closed' then", "  if false then")
m('autônomo com filiais', F, "  select case when p_kind <> 'member' and app.is_self_employed(p_tenant) then least(v, 1) else v end", "  select v")
m('autônomo burla desativando', F, "        and (active or app.is_self_employed(v_tenant));", "        and active;")
m('retenção ignorada', F, "      v_used := app.units_occupied(v_tenant) + app.units_retained(v_tenant);", "      v_used := app.units_occupied(v_tenant);")
m('em encerramento não ocupa', F, "$$ select count(*) from public.units where tenant_id = p_tenant and state <> 'closed' $$;", "$$ select count(*) from public.units where tenant_id = p_tenant and state = 'active' $$;")
m('retenção curta', F, "create function app.unit_retention() returns interval\nlanguage sql immutable set search_path = '' as $$ select interval '30 days' $$;", "create function app.unit_retention() returns interval\nlanguage sql immutable set search_path = '' as $$ select interval '29 days' $$;")
m('retenção conta do pedido', F, "    new.retain_until := new.closed_at + app.unit_retention();", "    new.retain_until := coalesce(old.closing_started_at, new.closed_at) + app.unit_retention();")
m('unidade nasce encerrada', F, "    if new.state <> 'active' then\n      raise exception 'unit must start active'", "    if false then\n      raise exception 'unit must start active'")
m('redução acima do uso aceita', F, "  if cardinality(v_over) > 0 then\n    raise exception", "  if false then\n    raise exception")
m('efetivação ignora uso', F, "  if cardinality(v_over) > 0 then\n    perform app.audit", "  if false then\n    perform app.audit")
m('efetivação ignora data', F, "  if p.effective_at > clock_timestamp() then", "  if false then")
m('aumento não cancela', F, "  where c.tenant_id = p_tenant and c.status = 'pending'\n    and (", "  where c.tenant_id = p_tenant and c.status = 'pending' and false\n    and (")
m('qualquer mudança cancela', F, "  where c.tenant_id = p_tenant and c.status = 'pending'\n    and (", "  where c.tenant_id = p_tenant and c.status = 'pending'\n    and (true or ")
m('agendamento aceita aumento', F, "     or p_max_units > v.max_units or p_max_members > v.max_members\n     or p_max_legal_entities > v.max_legal_entities\n     or (p_max_units", "     or (p_max_units")
m('histórico de redução editável', F, "create trigger a_history before update or delete on public.limit_changes\n  for each row execute function app.guard_limit_change();", "")
m('redução resolvida editável', F, "  if tg_op = 'DELETE' or old.status <> 'pending'\n", "  if tg_op = 'DELETE'\n")
m('redução pendente reescrevível', F, "     or (to_jsonb(new) - array['status', 'resolved_by', 'resolved_at', 'resolution'])\n        is distinct from (to_jsonb(old) - array['status', 'resolved_by', 'resolved_at', 'resolution']) then\n    raise exception 'limit change", "     then\n    raise exception 'limit change")
m('raiz alheia sem confirmar', F, "  if p_confirm is not true and exists", "  if false and exists")
m('cadastro reescrevível', F, "  if v_changes and not app.consume_grant", "  if false and not app.consume_grant")
m('liberar vaga sem plataforma', F, "declare v_before timestamptz;\nbegin\n  perform app.require_platform(array['owner', 'operator']);", "declare v_before timestamptz;\nbegin")
m('capacidade aberta', F, "  if not (app.is_owner(p_tenant) or", "  if false and not (app.is_owner(p_tenant) or")
m('fechamento visível sem financeiro', F, "\n    and (tenant_id = any ((select app.my_tenants())::uuid[]) and (tenant_id = any ((select app.perm_tenants('finance.read'))::uuid[])\n    or (tenant_id, unit_id) in (select p.tenant_id, p.unit_id from app.perm_units('finance.read') p))));", ");")
m('auditoria duplica valores', F, "create trigger zz_audit after insert on public.unit_closures\n  for each row execute function app.audit_row('keys');", "create trigger zz_audit after insert on public.unit_closures\n  for each row execute function app.audit_row('values');")
m('fechamento apagável', F, "create trigger closures_append_only before update or delete on public.unit_closures\n  for each row execute function app.forbid_change();", "")
m('gerir unidade sem permissão', F, "  perform app.require_perm(p_tenant, 'units.manage');\n  perform app.lock_account_writes(p_tenant, true);\n  select * into v from public.units", '  perform app.lock_account_writes(p_tenant, true);\n  select * into v from public.units')
m('regularizar sem proprietário', F, "  if not app.is_owner(p_tenant) then raise exception 'owner required' using errcode = '42501'; end if;\n  -- virar empresa", "  -- virar empresa")
m('corrigir CNPJ sem plataforma', F, "declare v_before text; v_entity uuid;\nbegin\n  perform app.require_platform(array['owner', 'operator']);", "declare v_before text; v_entity uuid;\nbegin")
m('correção de raiz parcial', F, "  if exists (select 1 from jsonb_object_keys(v_old) k where not v_map ? k)\n     or", "  if")
m('prazo sem limite', F, "  if p_deadline is null or p_deadline <= clock_timestamp()\n     or p_deadline > clock_timestamp() + interval '365 days' then", "  if false then")
m('prazo vencido avança', B, "        and (c.after_deadline or not p_overdue));", "        );")
m('prazo vencido conversa', B, "      return not p_overdue and exists (select 1 from public.conversations c", "      return exists (select 1 from public.conversations c")
m('encerrando entra estoque', B, "      return (p_new ->> 'delta')::numeric < 0 and (", "      return (")
m('consumo de ordem encerrada', B, " and w.status in ('open', 'in_progress', 'waiting'))));", ")));")
m('recebimento com outro valor', B, "                and q.total_cents = (p_new ->> 'amount_cents')::bigint and q.currency = p_new ->> 'currency'));", "                and q.currency = p_new ->> 'currency'));")
m('recebimento com outra moeda', B, "                and q.total_cents = (p_new ->> 'amount_cents')::bigint and q.currency = p_new ->> 'currency'));", "                and q.total_cents = (p_new ->> 'amount_cents')::bigint));")
m('recebimento como saída', B, "        or (p_new ->> 'direction' = 'in' and p_new ->> 'source_type' = 'work_order'", "        or (p_new ->> 'source_type' = 'work_order'")
m('recebimento de ordem aberta', B, "                and w.status = 'done' and q.status = 'approved'\n                and q.total_cents", "                and q.status = 'approved'\n                and q.total_cents")
m('segunda ordem em encerramento', B, "        and not exists (select 1 from public.work_orders w where w.tenant_id = v_tenant\n          and w.quote_id = (p_new ->> 'quote_id')::uuid and w.id <> (p_new ->> 'id')::uuid);", "        ;")
m('ordem nova com prazo vencido', B, "      return not p_overdue and not exists (select 1 from public.units u", "      return not exists (select 1 from public.units u")
m('pagamento solto em encerramento', B, "      return p_new ->> 'ledger_entry_id' is not null;", "      return true;")
m('edição junto da mudança de estado', B, "    return (p_new - 'status') = (p_old - 'status') and exists (", "    return exists (")
m('autorização reutilizável', B, "  if app.consume_grant(tg_table_name, (v_row ->> 'id')::uuid, lower(tg_op)) then return null; end if;", "  if exists (select 1 from app.write_grants g where g.xid = pg_current_xact_id() and g.table_name = tg_table_name and g.row_id = (v_row ->> 'id')::uuid) then return null; end if;")
m('sem permissão pós-encerramento', B, "      and app.has_perm(p_tenant, 'finance.post_closure', p_unit)\n", "")
m('sem permissão de lançar', B, "      and app.has_perm(p_tenant, 'finance.write', p_unit)\n", "")
m('sem permissão de estorno', B, "      and (not p_reversal or app.has_perm(p_tenant, 'finance.reverse', p_unit))) then", "      ) then")
m('sem módulo financeiro', B, "not (app.module_enabled(p_tenant, 'finance')\n      and", "not (true\n      and")
m('chave reutilizada', B, "    if v.unit_id <> p_unit or v.kind <> p_kind or v.request <> p_request then", "    if false then")
m('repetição executa de novo', B, "    return v.target_id;\n", "")
m('operação em unidade ativa', B, "  if v_state = 'active' then\n    raise exception 'unit is operating", "  if false then\n    raise exception 'unit is operating")
m('restaura reembolso', B, "\n     or v.source_type not in ('chargeback', 'post_closure_chargeback') then", " then")
m('restaura saída revertida', B, " or v.direction <> 'out'\n     or v.source_type", "\n     or v.source_type")
m('tipo de estorno livre', B, "  if p_kind is null or p_kind not in ('refund', 'chargeback', 'reversal') then", "  if false then")
m('recebe ordem não concluída', B, "    and w.status = 'done' and q.status = 'approved' and q.total_cents > 0;\n  if not found then", "    and q.status = 'approved' and q.total_cents > 0;\n  if not found then")
m('conciliação sobrescreve', B, " and ledger_entry_id is null for update;", " for update;")
m('liquidação sem mudança', B, "  if not found or p_status is null or p_status = v_status then", "  if not found or p_status is null then")
for k in ['service_requests', 'quotes', 'approved_quotes', 'bookings', 'work_orders', 'conversations', 'stock_items']:
    arr = "$$ select array['service_requests', 'quotes', 'approved_quotes', 'bookings', 'work_orders',\n                'conversations', 'stock_items'] $$;"
    m(f'fecha com pendência: {k}', B, arr, arr.replace(f"'{k}', ", '', 1) if f"'{k}', " in arr else arr.replace(f"'{k}',\n                ", '', 1) if f"'{k}',\n" in arr else arr.replace(f", '{k}'", ''))
m('encerrada conta como pendente liberado', B, "  if v.state <> 'closing' then raise exception 'unit is not closing'", "  if false then raise exception 'unit is not closing'")
m('fecha com leitura antiga', B, "  if current_setting('transaction_isolation') <> 'read committed' then\n    raise exception 'closing", "  if false then\n    raise exception 'closing")
m('encerramento forçado sem plataforma', B, "declare v_state text; v_release text;\nbegin\n  perform app.require_platform(array['owner', 'operator']);", "declare v_state text; v_release text;\nbegin")

m('financeiro editável', B, "  foreach t in array array['stock_movements', 'ledger_entries', 'messages', 'consent_records',", "  foreach t in array array['stock_movements', 'messages', 'consent_records',")
m('cliente altera limite', F, "  v public.tenant_limits; v_over text[]; v_cancelled public.limit_changes;\nbegin\n  perform app.require_platform(array['owner', 'operator']);\n", "  v public.tenant_limits; v_over text[]; v_cancelled public.limit_changes;\nbegin\n")

m('lançamento da referência reapontado', B, "     or (old.ledger_entry_id is not null and new.ledger_entry_id is distinct from old.ledger_entry_id) then", "     then")
m('identidade da referência reescrita', B, "  if new.provider is distinct from old.provider or new.external_id is distinct from old.external_id\n     or", "  if")

m('registro pós-encerramento editável', B, "                           'post_closure_operations', 'quote_cancellations'] loop", "                           'quote_cancellations'] loop")
m('reabre para resolver sem fechar', F, "  if v.state <> 'closed' then raise exception 'unit is not closed' using errcode = '55000'; end if;\n", "")
m('reabre para resolver sem empresa ativa', F, "  perform app.require_active_entity(p_tenant, v.legal_entity_id);\n  update public.units set state = 'closing'", "  update public.units set state = 'closing'")
m('reabrir para resolver sem marca', F, "  new.resolution_only := old.state = 'closed' and new.state = 'closing';", "  new.resolution_only := false;")
m('marca editável no mesmo estado', F, "    new.resolution_only := old.resolution_only;\n", "")
m('prazo reiniciado ao reabrir', F, "    new.closing_deadline := coalesce(old.closing_deadline, old.closed_at);", "    new.closing_deadline := clock_timestamp() + app.unit_closing_period();")
m('prazo antigo perdido ao reabrir', F, "    new.closing_deadline := coalesce(old.closing_deadline, old.closed_at);", "    new.closing_deadline := old.closed_at;")
m('início reiniciado ao reabrir', F, "    new.closing_started_at := coalesce(old.closing_started_at, old.closed_at);", "    new.closing_started_at := clock_timestamp();")
m('ordem nova em unidade reaberta', B, "and (u.resolution_only or u.account_blocked))", "and u.account_blocked)")
m('tabelas nascem concedidas', F, "alter default privileges in schema public revoke all on tables from anon, authenticated, service_role;\n", "")
m('tabelas nascem concedidas ao service_role', F, "alter default privileges in schema public revoke all on tables from anon, authenticated, service_role;\n", "alter default privileges in schema public revoke all on tables from anon, authenticated;\n")
m('sequências nascem concedidas', F, "alter default privileges in schema public revoke all on sequences from anon, authenticated, service_role;\n", "")
m('sequências nascem concedidas ao service_role', F, "alter default privileges in schema public revoke all on sequences from anon, authenticated, service_role;\n", "alter default privileges in schema public revoke all on sequences from anon, authenticated;\n")
m('funções nascem concedidas', F, "alter default privileges in schema public revoke all on functions from anon, authenticated, service_role;\n", "")
m('funções nascem concedidas ao service_role', F, "alter default privileges in schema public revoke all on functions from anon, authenticated, service_role;\n", "alter default privileges in schema public revoke all on functions from anon, authenticated;\n")
# três brechas: bloqueio após encerramento forçado, cancelamento de aprovado, ciclos
m('unidade forçada volta a operar', F, "    if new.operation_release = 'required' or (", "    if false or (")
m('unidade forçada: autônomo volta por outra unidade', F, "          where tenant_id = new.tenant_id and id <> new.id and operation_release is not null)) then", "          where false)) then")
m('unidade forçada: liberação não é consumida', F, "    new.operation_release := null;\n  end if;\n  new.resolution_only", "  end if;\n  new.resolution_only")
m('unidade forçada: bloqueio gravável direto', F, "    new.operation_release := old.operation_release;\n", "    null;\n")
m('unidade forçada: nasce bloqueada', F, "new.retain_until := null; new.operation_release := null;\n", "new.retain_until := null;\n")
m('unidade forçada: prazo aberto ao reabrir', F, "      new.closing_deadline := least(new.closing_deadline, old.closed_at);", "      null;")
m('unidade forçada: autônomo cria outra', F, "         where tenant_id = new.tenant_id and operation_release is not null) then\n      raise exception 'self employed account requires Bortys release' using errcode = '55000';\n    end if;\n    return new;", "         where false) then\n      raise exception 'self employed account requires Bortys release' using errcode = '55000';\n    end if;\n    return new;")
m('unidade forçada: autônomo regulariza', F, "       where tenant_id = p_tenant and operation_release is not null) then", "       where false) then")
m('unidade forçada: encerramento não bloqueia', B, "    operation_release = case when p_forced then 'required' else operation_release end", "    operation_release = operation_release")
m('unidade comum: encerramento normal bloqueia', B, "  if p_forced then\n    perform app.grant_write('units', p_unit, 'operation_release');\n", "  perform app.grant_write('units', p_unit, 'operation_release');\n  update public.units set operation_release = 'required' where tenant_id = p_tenant and id = p_unit;\n  if p_forced then\n    perform app.grant_write('units', p_unit, 'operation_release');\n")
m('unidade forçada: operador libera', F, "  perform app.require_platform(array['owner']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  select operation_release", "  perform app.require_platform(array['owner', 'operator']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  select operation_release")
m('unidade forçada: libera sem justificativa', F, "  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  select operation_release", "  perform app.lock_tenant(p_tenant);\n  select operation_release")
m('unidade forçada: libera em qualquer situação', F, "  if v_current is distinct from p_from then", "  if false then")
m('unidade forçada: libera sem auditoria', F, "  perform app.audit(p_tenant, p_action, 'units', p_unit::text,\n    jsonb_build_object('operation_release', p_from), jsonb_build_object('operation_release', p_to), p_reason);\n", "")
m('orçamento: cancela sem permissão', B, "      and app.has_perm(p_tenant, 'quotes.approve', p_unit)) then", "      and true) then")
m('orçamento: cancela sem módulo', B, "  if p_unit is null or not (app.module_enabled(p_tenant, 'sales')\n", "  if p_unit is null or not (true\n")
m('orçamento: cancela sem motivo', B, "  perform app.require_reason(p_reason);\n  -- trava compartilhada", "  -- trava compartilhada")
m('orçamento: cancela fora da reabertura de pendências', B, "  if v_state <> 'closing' or not (v_resolution or clock_timestamp() > v_deadline) then", "  if false then")
m('orçamento: cancela no encerramento comum', B, "  if v_state <> 'closing' or not (v_resolution or clock_timestamp() > v_deadline) then", "  if v_state <> 'closing' then")
m('orçamento: cancela com ordem', B, "  if v_status is distinct from 'approved' or exists (select 1 from public.work_orders\n       where tenant_id = p_tenant and quote_id = p_quote) then", "  if v_status is distinct from 'approved' then")
m('orçamento: cancela o não aprovado', B, "  if v_status is distinct from 'approved' or exists (", "  if v_status is null or exists (")
m('orçamento: sem registro do cancelamento', B, "  insert into public.quote_cancellations (tenant_id, unit_id, quote_id, reason, actor_id)\n  values (p_tenant, p_unit, p_quote, p_reason, app.uid()) returning id into v_id;\n", "  v_id := p_quote;\n")
m('orçamento: aprovado cancelável por atualização direta', B, "    if app.consume_grant('quotes', new.id, 'cancel_approved') then v_perm := 'quotes.approve'; end if;", "    v_perm := 'quotes.approve';")
m('orçamento: aprovação forjável', B, "    new.approved_at := old.approved_at; new.approved_by := old.approved_by;", "    null;")
m('orçamento: nasce com aprovação', B, "    new.approved_at := null; new.approved_by := null;\n", "    null;\n")
m('orçamento: aprovação sem autor', B, "    new.approved_at := clock_timestamp(); new.approved_by := app.uid();", "    new.approved_at := clock_timestamp();")
m('orçamento: cancelamentos legíveis por todos', B, "  using ((tenant_id = any ((select app.my_tenants())::uuid[]) and (tenant_id = any ((select app.perm_tenants('quotes.read'))::uuid[])\n    or (tenant_id, unit_id) in (select p.tenant_id, p.unit_id from app.perm_units('quotes.read') p))));\ngrant select on public.quote_cancellations", "  using (true);\ngrant select on public.quote_cancellations")
m('orçamento: cancelamento editável', B, "'post_closure_operations', 'quote_cancellations'] loop", "'post_closure_operations'] loop")
m('orçamento: ordem desvinculável', B, "  if tg_op = 'UPDATE' and old.quote_id is not null and new.quote_id is distinct from old.quote_id then", "  if false then")
m('unidade encerrada: ciclo sem janela própria', B, "  values (p_tenant, p_unit, v.closing_started_at, v.closing_deadline, v.closed_at, v.retain_until,\n    v_resolution,", "  values (p_tenant, p_unit, v.closing_started_at, v.closing_deadline, v.closed_at, v.closed_at,\n    v_resolution,")
m('unidade encerrada: ciclo sem tipo', B, "    v_resolution, p_forced, p_scope, v_owners,", "    false, p_forced, p_scope, v_owners,")
m('orçamento: prazo vencido não permite', B, "not (v_resolution or clock_timestamp() > v_deadline) then", "not v_resolution then")
m('orçamento: cancela com retrato antigo', B, "  if current_setting('transaction_isolation') <> 'read committed' then\n    raise exception 'cancelling", "  if false then\n    raise exception 'cancelling")

m('orçamento: cancelamento com trava exclusiva da unidade', B, "  where tenant_id = p_tenant and id = p_unit for share;\n  if v_state is null then raise exception 'unknown unit'", "  where tenant_id = p_tenant and id = p_unit for update;\n  if v_state is null then raise exception 'unknown unit'")
m('bloqueio: operador amplia', B, "  if p_scope <> 'unit' then perform app.require_platform(array['owner']); end if;\n", "")
m('bloqueio: alcance desconhecido aceito', B, "  if p_scope is null or p_scope not in ('unit', 'legal_entity', 'account') then", "  if p_scope is null then")
m('bloqueio: unidade encerrada não recebe decisão', B, "  if v_state = 'closed' then\n    -- Bloqueio posterior não é um novo encerramento:", "  if v_state = 'closed' then\n    raise exception 'unit cannot be closed' using errcode = '22023';\n  end if;\n  if v_state = 'closed' then\n    -- Bloqueio posterior não é um novo encerramento:")
m('bloqueio: ampliado não gravado', B, "  perform app.close_now(p_tenant, p_unit, p_scope, app.unit_pending_items(p_tenant, p_unit), p_reason);\n  if p_scope <> 'unit' then\n    perform app.block_operations(p_tenant, p_unit, p_scope, p_include_shared_roots, p_reason);\n  end if;", "  perform app.close_now(p_tenant, p_unit, p_scope, app.unit_pending_items(p_tenant, p_unit), p_reason);\n  if p_scope <> 'unit' then\n    null;\n  end if;")


m('bloqueio: ativo ignorado', F, "             where (b.released_at is null\n                    or not ((p_tenant is not null and b.tenant_id = p_tenant)\n                            or (b.owner_ids && coalesce(app.account_owners(p_tenant), '{}'))\n                            or (p_new_owner is not null and p_new_owner = any(b.owner_ids))))\n               and not (p_skip_own and b.tenant_id = p_tenant)) then", "             where false) then")
m('bloqueio: liberação nunca usada', F, "  where ob.used_at is null and ob.released_at is not null\n    and ((p_tenant is not null and ob.tenant_id = p_tenant)", "  where false\n    and ((p_tenant is not null and ob.tenant_id = p_tenant)")
m('bloqueio: terceiro usa liberação', F, "             where (b.released_at is null\n                    or not ((p_tenant is not null and b.tenant_id = p_tenant)\n                            or (b.owner_ids && coalesce(app.account_owners(p_tenant), '{}'))\n                            or (p_new_owner is not null and p_new_owner = any(b.owner_ids))))", "             where b.released_at is null")

m('bloqueio: só raízes do retrato', F, "    union\n    select g.tax_root from public.legal_entities g where g.tenant_id = b.tenant_id\n      and g.tax_root is not null and (b.scope = 'account' or g.id = b.legal_entity_id)\n", "\n")
m('bloqueio: só raízes atuais', F, "    select unnest(b.tax_roots) as root\n    union\n    select g.tax_root from", "    select g.tax_root as root from")

m('bloqueio: própria empresa não coberta', F, "  where (b.tenant_id = p_tenant and (b.scope = 'account' or b.legal_entity_id = p_entity))\n", "  where false\n")

m('bloqueio: conta nova do dono livre', F, "     or (p_new_owner is not null\n", "     or (false\n")
m('bloqueio: dono só do retrato', F, "         and (p_new_owner = any (b.owner_ids) or p_new_owner = any (app.account_owners(b.tenant_id)))", "         and (p_new_owner = any (b.owner_ids))")
m('bloqueio: dono só atual', F, "         and (p_new_owner = any (b.owner_ids) or p_new_owner = any (app.account_owners(b.tenant_id)))", "         and (p_new_owner = any (app.account_owners(b.tenant_id)))")
m('bloqueio: empresa pega outra empresa do dono', F, "         and (b.scope = 'account' or p_root is null or cardinality(app.blocked_roots(b)) = 0))", "         )")
m('bloqueio: empresa libera conta nova sem CNPJ', F, "         and (b.scope = 'account' or p_root is null or cardinality(app.blocked_roots(b)) = 0))", "         and b.scope = 'account')")
m('bloqueio: raiz compartilhada em silêncio', F, "  if cardinality(v_shared) > 0 and p_include_shared is null then", "  if false then")
m('bloqueio: poupa conta com titular coincidente', F, "          and not (app.account_owners(p_tenant) && app.account_owners(le.tenant_id))", "          and true")

m('bloqueio: unidades não marcadas', F, "  if p_scope = 'account' then perform app.mark_account_blocked(p_tenant, true); end if;\n", "")



m('bloqueio: revoga liberação usada', F, "(v.released_at is null) is distinct from p_release or v.used_at is not null then", "(v.released_at is null) is distinct from p_release then")
m('bloqueio: situação não conferida', F, "(v.released_at is null) is distinct from p_release or v.used_at is not null then", "v.used_at is not null then")
m('bloqueio: um libera a conta inteira', F, "    perform app.mark_account_blocked(p_tenant, exists (select 1 from public.operation_blocks\n      where tenant_id = p_tenant and scope = 'account' and released_at is null));", "    perform app.mark_account_blocked(p_tenant, not p_release);")
m('bloqueio: sem auditoria da liberação', F, "    'operation_blocks', p_block::text, null, jsonb_build_object('scope', v.scope), p_reason);\n", "    'operation_blocks', p_block::text, null, jsonb_build_object('scope', v.scope), p_reason) where false;\n")
m('bloqueio: conta nova sem conferência', F, "  perform app.enforce_blocks(null, null, p_tax_root, p_owner, false);\n", "")
m('bloqueio: autônomo abre outra conta', F, "             and app.is_self_employed(u.tenant_id)\n             and (", "             and false\n             and (")
m('bloqueio: autônomo troca de dono', F, "where p_owner = any (d.owner_ids)", "where false")



m('bloqueio: unidade nasce sem conferência', F, "  if tg_op = 'INSERT' then\n    v_enters := true;\n  else", "  if tg_op = 'INSERT' then\n    return new;\n  else")
m('bloqueio: reativação sem conferência', F, "    v_enters := new.state = 'active' and old.state <> 'active';", "    v_enters := false;")


m('bloqueio: CNPJ de unidade bloqueada reaproveitado', F, '             and u.operation_release is not null and (u.tenant_id, u.id) <> (new.tenant_id, new.id)\n', '             and false\n')
m('bloqueio: empresa legal sem conferência na criação', F, "    perform app.enforce_blocks(new.tenant_id, new.id, new.tax_root, null, false);", "    null;")

m('bloqueio: marca de conta gravável', F, "  if not app.consume_grant('units', new.id, 'account_block') then", "  if false then")
m('bloqueio: unidade nasce marcada pelo cliente', F, '    new.account_blocked := false; ', '    ')
m('bloqueio: ordem em encerramento sob bloqueio', B, "and (u.resolution_only or u.account_blocked))", "and u.resolution_only)")
m('bloqueio: unidade ativa opera', B, "  if v_state = 'active' and not v_blocked then return null; end if;", "  if v_state = 'active' then return null; end if;")
m('bloqueio: uso da conta não marcado', B, "      update public.operation_blocks set used_at = clock_timestamp()\n      where tenant_id", "      update public.operation_blocks set used_at = used_at\n      where false and tenant_id")
m('bloqueio: ordem não conta como uso', B, "    if (tg_op = 'INSERT' and tg_table_name = 'work_orders')\n       or not", "    if not")
m('bloqueio: resolver pendência gasta', B, "       or not app.closing_allows(tg_table_name, tg_op, v_old, v_new, false) then\n      update", "       or true then\n      update")
m('bloqueio: histórico reescrevível', F, "  if tg_op = 'DELETE' or (to_jsonb(new) - k) is distinct from (to_jsonb(old) - k)\n     or old.used_at", "  if false\n     or old.used_at")
m('bloqueio: uso reversível', F, "     or old.used_at is not null\n     or (new.used_at", "     or (new.used_at")
m('bloqueio: histórico truncável', F, "create trigger operation_blocks_no_truncate before truncate on public.operation_blocks\n  for each statement execute function app.forbid_change();", "")
m('bloqueio: tabela sem auditoria', F, "create trigger zz_audit after insert or update or delete on public.operation_blocks\n  for each row execute function app.audit_row('keys');", "")
m('bloqueio: lista aberta ao cliente', F, "  perform app.require_platform(array['owner', 'operator']);\n  return query\n  select b.id, b.tenant_id", "  return query\n  select b.id, b.tenant_id")

m('bloqueio: decisão sem registro de trava', B, "  perform app.lock_blocks(true);\n  select state, operation_release into v_state, v_release", "  select state, operation_release into v_state, v_release")
m('bloqueio: liberação sem trava do registro', F, "  perform app.lock_blocks(true);\n  -- unidades antes", "  -- unidades antes")
m('bloqueio: cadastro sem trava', F, "  perform app.lock_blocks(false);\n", "")
m('bloqueio: decisão sem fila', F, "    perform pg_advisory_xact_lock(hashtextextended('bortys.operation_blocks', 0));\n", "")
m('bloqueio: cadastro fora da fila', F, "    perform pg_advisory_xact_lock_shared(hashtextextended('bortys.operation_blocks', 0));\n", "")
m('bloqueio: decisão sem revisão', F, "    update app.block_registry set revision = revision + 1;\n  else", "  else")
m('bloqueio: cadastro sem leitura travada', F, "    perform 1 from app.block_registry for share;\n", "")
m('bloqueio: correção de tipo sem trava', F, "  perform app.lock_blocks(true);\n  perform app.lock_quota(p_tenant);", "  perform app.lock_quota(p_tenant);")
m('bloqueio: correção de CNPJ sem trava', F, "  perform app.lock_blocks(true);\n  select tax_id, legal_entity_id", "  select tax_id, legal_entity_id")
m('bloqueio: correção de raiz sem trava', F, "  perform app.lock_blocks(true);\n  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;\n  if not found or v_before.kind <> 'company'", "  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;\n  if not found or v_before.kind <> 'company'")
m('bloqueio: raiz não coberta', F, "     or (p_root is not null and p_root = any (app.blocked_roots(b))\n", "     or (false\n")
m('bloqueio: poupada vale para todos', F, '         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)\n                         where x.tenant = p_tenant and x.root = p_root))\n', '         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)\n                         where x.root = p_root))\n')
m('bloqueio: poupada nunca vale', F, '         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)\n                         where x.tenant = p_tenant and x.root = p_root))\n', '         )\n')
m('bloqueio: conta poupada em qualquer raiz', F, '         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)\n                         where x.tenant = p_tenant and x.root = p_root))\n', '         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)\n                         where x.tenant = p_tenant))\n')
m('bloqueio: exclusão não gravada', F, '    v_spared, v_excluded,\n', "    '{}', '{}',\n")
m('bloqueio: exclui mesmo ao alcançar', F, "  if p_include_shared is not false then v_shared := '{}'; end if;\n", "")
m('bloqueio: sem auditoria da criação', F, "  perform app.audit(p_tenant, 'block_operations', 'operation_blocks', v_id::text, null,\n    jsonb_build_object('scope', p_scope, 'unit_id', p_unit, 'include_shared_roots', p_include_shared), p_reason);\n", "")
m('bloqueio: auditoria sem a decisão', F, "'scope', p_scope, 'unit_id', p_unit, 'include_shared_roots', p_include_shared)", "'scope', p_scope, 'unit_id', p_unit)")
m('bloqueio: operador libera', F, "  perform app.require_platform(array['owner']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);", "  perform app.require_platform(array['owner', 'operator']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);")
m('bloqueio: libera sem motivo', F, "  perform app.require_platform(array['owner']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);", "  perform app.require_platform(array['owner']);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);")
m('bloqueio: forçado sem donos', B, "    v_owners := app.account_owners(p_tenant) || coalesce(", "    v_owners := coalesce(")
m('bloqueio: donos anteriores esquecidos', B, "    v_owners := app.account_owners(p_tenant) || coalesce(", "    v_owners := app.account_owners(p_tenant); perform coalesce(")
m('bloqueio: donos de ciclo encerrado', B, " and n.operation_release is not null), '{}');", "), '{}');")
m('bloqueio: suspenso não é dono', F, "  where m.tenant_id = p_tenant and m.status in ('active', 'suspended') and r.is_owner", "  where m.tenant_id = p_tenant and m.status = 'active' and r.is_owner")
m('bloqueio: operador troca tipo', F, '    array(select id from public.units where tenant_id = p_tenant),\n    array[v_before.tax_root', "    '{}'::uuid[],\n    array[v_before.tax_root")
m('bloqueio: tipo sem autoridade', F, '    array[v_before.tax_root, left(p_tax_id, 8)],\n    array(select tax_id', '    array[]::text[],\n    array(select tax_id')
m('bloqueio: CNPJ sem autoridade', F, '  perform app.require_correction_authority(p_tenant, v_entity, array[p_unit],\n    array[left(v_before, 8), left(p_tax_id, 8)], array[v_before, p_tax_id]);\n', '')
m('bloqueio: raiz sem autoridade', F, '  perform app.require_correction_authority(p_tenant, p_entity,\n    array(select id from public.units where tenant_id = p_tenant and legal_entity_id = p_entity),\n    array[v_before.tax_root, p_tax_root],\n    array(select value from jsonb_each_text(v_old)) || array(select value from jsonb_each_text(v_map)));\n', '')
m('bloqueio: autoridade ignora a própria conta', F, "  if exists (select 1 from public.operation_blocks where tenant_id = p_tenant and used_at is null)\n     or exists", "  if exists")
m('bloqueio: autoridade ignora raiz alcançada', F, "                cross join lateral app.covering_blocks(p_tenant, p_entity, r, null) b where b.used_at is null)", "                cross join lateral app.covering_blocks(p_tenant, p_entity, r, null) b where false)")
m('bloqueio: autoridade ignora CNPJ de unidade', F, "     or exists (select 1 from public.units where operation_release is not null and tax_id = any (p_tax_ids)) then", "     then")
m('bloqueio: autoridade trava operador para sempre', F, "where tenant_id = p_tenant and used_at is null)\n     or exists", "where tenant_id = p_tenant)\n     or exists")
m('bloqueio: autoridade só olha o valor novo', F, "    array[left(v_before, 8), left(p_tax_id, 8)], array[v_before, p_tax_id]);", "    array[left(p_tax_id, 8)], array[p_tax_id]);")
m('bloqueio: raiz antiga não conferida', F, '    array[v_before.tax_root, p_tax_root],\n', '    array[p_tax_root],\n')
m('bloqueio: correção da Bortys travada', F, "    v_correction and not v_enters);", "    false);")
m('bloqueio: qualquer gravação da Bortys atravessa', F, "    v_correction and not v_enters);", "    app.is_platform(array['owner', 'operator']) and not v_enters);")
m('bloqueio: empresa legal troca raiz sem conferência', F, "    perform app.enforce_blocks(new.tenant_id, new.id, new.tax_root, null, v_correction);", "    null;")
m('bloqueio: empresa legal atalho da equipe', F, "    perform app.enforce_blocks(new.tenant_id, new.id, new.tax_root, null, v_correction);", "    perform app.enforce_blocks(new.tenant_id, new.id, new.tax_root, null, app.is_platform(array['owner', 'operator']));")
m('bloqueio: liberada continua presa pela gêmea', F, "  if not v_released and exists (", "  if exists (")
m('bloqueio: resolução gasta a liberação', B, "  if app.consume_grant(tg_table_name, (v_row ->> 'id')::uuid, lower(tg_op)) then return null; end if;\n  -- liberação", "  -- liberação")

m('bloqueio: pares poupados cruzados', F, '         and not exists (select 1 from unnest(b.excluded_tenants, b.excluded_roots) x(tenant, root)\n                         where x.tenant = p_tenant and x.root = p_root))\n', '         and not coalesce(p_tenant = any (b.excluded_tenants) and p_root = any (b.excluded_roots), false))\n')
m('fila: sem gatilho nas operações', B, "    execute format('create trigger a0_account_gate before insert or update or delete on public.%I\n                    for each row execute function app.gate_account_writes()', t);\n", '')
m('fila: gatilho ignora inserção', B, "    execute format('create trigger a0_account_gate before insert or update or delete on public.%I\n                    for each row execute function app.gate_account_writes()', t);\n", "    execute format('create trigger a0_account_gate before update or delete on public.%I\n                    for each row execute function app.gate_account_writes()', t);\n")
m('fila: gravações entram sozinhas', B, ', false);\n  return case when tg_op', ', true);\n  return case when tg_op')
m('fila: decisão entra compartilhada', F, "    perform pg_advisory_xact_lock(hashtextextended('bortys.account:'", "    perform pg_advisory_xact_lock_shared(hashtextextended('bortys.account:'")
m('fila: forçado fora da fila', B, '  -- primeiro a conta (espera as gravações em curso), depois a fila geral dos bloqueios\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n', '  perform app.lock_blocks(true);\n')
m('fila: forçado entra depois da fila geral', B, '  -- primeiro a conta (espera as gravações em curso), depois a fila geral dos bloqueios\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n', '  perform app.lock_blocks(true);\n  perform app.lock_account_writes(p_tenant, true);\n')
m('fila: liberação fora da fila', F, "  perform app.require_platform(array['owner']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);", "  perform app.require_platform(array['owner']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_blocks(true);")
m('fila: liberação depois da fila geral', F, "  perform app.require_platform(array['owner']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);", "  perform app.require_platform(array['owner']);\n  perform app.require_reason(p_reason);\n  perform app.lock_tenant(p_tenant);\n  perform app.lock_blocks(true);\n  perform app.lock_account_writes(p_tenant, true);")
m('fila: ciclo da unidade fora', F, '  perform app.lock_account_writes(p_tenant, true);\n  select * into v from public.units', '  select * into v from public.units')
m('fila: registro de CNPJ fora', F, '  perform app.lock_account_writes(p_tenant, true);\n  update public.units set tax_id = p_tax_id', '  update public.units set tax_id = p_tax_id')
m('fila: tipo fora', F, '  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n  perform app.lock_quota(p_tenant);\n  select * into v_before from public.legal_entities', '  perform app.lock_blocks(true);\n  perform app.lock_quota(p_tenant);\n  select * into v_before from public.legal_entities')
m('fila: tipo depois da fila geral', F, '  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n  perform app.lock_quota(p_tenant);\n  select * into v_before from public.legal_entities', '  perform app.lock_blocks(true);\n  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_quota(p_tenant);\n  select * into v_before from public.legal_entities')
m('fila: correção de CNPJ fora', F, '  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n  select tax_id, legal_entity_id', '  perform app.lock_blocks(true);\n  select tax_id, legal_entity_id')
m('fila: correção de CNPJ depois da fila geral', F, '  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n  select tax_id, legal_entity_id', '  perform app.lock_blocks(true);\n  perform app.lock_account_writes(p_tenant, true);\n  select tax_id, legal_entity_id')
m('fila: correção de raiz fora', F, '  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;\n  if not found or v_before.kind', '  perform app.lock_blocks(true);\n  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;\n  if not found or v_before.kind')
m('fila: correção de raiz depois da fila geral', F, '  perform app.lock_account_writes(p_tenant, true);\n  perform app.lock_blocks(true);\n  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;\n  if not found or v_before.kind', '  perform app.lock_blocks(true);\n  perform app.lock_account_writes(p_tenant, true);\n  select * into v_before from public.legal_entities where tenant_id = p_tenant and id = p_entity for update;\n  if not found or v_before.kind')
m('liberação: retorno não lembrado', F, '      new.released_tax_id := new.tax_id; new.released_at := clock_timestamp();\n', '      null;\n')
m('liberação: memória nunca vale', F, '    if old.released_tax_id = new.tax_id then v_since := old.released_at; end if;\n', '')
m('liberação: memória vale para outro número', F, '    if old.released_tax_id = new.tax_id then v_since := old.released_at; end if;\n', '    if old.released_tax_id is not null then v_since := old.released_at; end if;\n')
m('liberação: vence bloqueio posterior', F, '                  where d.decided_at > v_since))) then', '                  where false))) then')
m('liberação: memória reescrevível', F, '  new.released_tax_id := old.released_tax_id; new.released_at := old.released_at;\n', '')
m('liberação: unidade nasce com memória', F, 'new.released_tax_id := null; new.released_at := null;\n    -- autônomo', '\n    -- autônomo')
m('bloqueio: ampliado esquece donos anteriores', F, "    coalesce((select d.owner_ids from app.last_unit_block(p_tenant, p_unit) d), '{}')\n      || app.account_owners(p_tenant),", '    app.account_owners(p_tenant),')
m('bloqueio: autoridade ignora unidade bloqueada', F, '     or exists (select 1 from public.units where tenant_id = p_tenant and id = any (p_units)\n                and operation_release is not null)\n', '')
m('bloqueio: CNPJ sem a unidade', F, 'v_entity, array[p_unit],', "v_entity, '{}'::uuid[],")
m('bloqueio: raiz sem as unidades', F, '    array(select id from public.units where tenant_id = p_tenant and legal_entity_id = p_entity),\n    array[v_before.tax_root', "    '{}'::uuid[],\n    array[v_before.tax_root")
m('bloqueio: conta grava CNPJ em unidade bloqueada', F, '    if old.operation_release is not null and new.tax_id is distinct from old.tax_id and not v_correction then\n', '    if false then\n')
m('bloqueio: conta grava CNPJ em unidade liberada', F, '    if old.operation_release is not null and new.tax_id is distinct from old.tax_id and not v_correction then\n', "    if old.operation_release = 'required' and new.tax_id is distinct from old.tax_id and not v_correction then\n")

m('membership expiry ignored in tenant list', F, '  where m.user_id = app.uid() and app.member_active(m.tenant_id)\n$$;', "  where m.user_id = app.uid() and m.status = 'active'\n$$;")

m('módulo revela direito sem identidade', F, "or app.is_db_admin())\n", "or app.uid() is null)\n")

m('encerrada bloqueada: decisão sem registro', B, "    insert into public.closed_unit_blocks (tenant_id, unit_id, owner_ids, decided_by, reason)\n    values (p_tenant, p_unit, app.account_owners(p_tenant) || coalesce(\n              (select d.owner_ids from app.last_unit_block(p_tenant, p_unit) d where v_release is not null), '{}'),\n            app.uid(), p_reason);\n", "")
m('encerrada bloqueada: esquece donos pendentes', B, "d where v_release is not null), '{}'),", "d where false), '{}'),")
m('encerrada bloqueada: revive donos de ciclo encerrado', B, "d where v_release is not null), '{}'),", "d), '{}'),")
m('última decisão: ignora unidade já encerrada', F, "    union all\n    select b.owner_ids, b.decided_at from public.closed_unit_blocks b\n    where b.tenant_id = p_tenant and b.unit_id = p_unit\n", "")
m('última decisão: ignora o forçado', F, "    where c.tenant_id = p_tenant and c.unit_id = p_unit and c.forced\n", "    where false\n")
m('última decisão: vale a mais antiga', F, "  order by d.decided_at desc limit 1", "  order by d.decided_at asc limit 1")
m('decisão em encerrada apagável', F, "create trigger closed_blocks_append_only before update or delete on public.closed_unit_blocks\n  for each row execute function app.forbid_change();\n", "")
m('decisão em encerrada truncável', F, "create trigger closed_blocks_no_truncate before truncate on public.closed_unit_blocks\n  for each statement execute function app.forbid_change();\n", "")
m('decisão em encerrada sem auditoria', F, "create trigger zz_audit after insert on public.closed_unit_blocks\n  for each row execute function app.audit_row('keys');\n", "")
m('decisão em encerrada sem RLS', F, "'operation_blocks', 'closed_unit_blocks', 'quota_events',", "'operation_blocks', 'quota_events',")

m('administração do banco: qualquer papel', F, "(select n.nspowner from pg_catalog.pg_namespace n where n.nspname = 'app'), 'MEMBER')", "(select n.nspowner from pg_catalog.pg_namespace n where n.nspname = 'app'), 'MEMBER') or true")
m('administração do banco: conexão direta isenta', F, "session_user::text)::name,", "current_user::text)::name,")
m('estado: papel novo dispensa identidade', B, "  if app.uid() is null and not app.is_db_admin() then\n", "  if app.uid() is null and current_setting('role', true) in ('authenticated', 'anon') then\n")
m('escrita: papel novo dispensa identidade', B, "    if not app.is_db_admin() then\n", "    if current_setting('role', true) in ('authenticated', 'anon') then\n")
m('chave estrangeira sem índice no modelo base', F, "create index role_assignments_unit_fk_idx on public.role_assignments (tenant_id, unit_id);\n", "")
m('chave estrangeira sem índice nas operações', B, "create index stock_items_catalog_item_fk_idx on public.stock_items (tenant_id, catalog_item_id);\n", "")

S = "tools/secret_scan.py"
C = "tools/schema_check.py"
m('segredos: histórico não conferido', S, "found = tree_findings() + (range_findings(argv[1]) if argv else [])", "found = tree_findings()")
m('segredos: arquivos não conferidos', S, "found = tree_findings() + (range_findings(argv[1]) if argv else [])", "found = range_findings(argv[1]) if argv else []")
m('segredos: achado não reprova', S, "    return 1 if found else 0\n", "    return 0\n")
m('segredos: base desconhecida ignorada', S, '    git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")  # base desconhecida reprova\n    log = ["log", f"{base}..HEAD",', '    log = ["log", "HEAD..HEAD",')
m('segredos: arquivo sigiloso aceito', S, "        if FORBIDDEN_FILE.search(path):\n", "        if False:\n")
m('segredos: arquivo sigiloso apagado esquecido', S, "             if FORBIDDEN_FILE.search(path)]", "             if False]")
m('segredos: valor comercial aceito', S, "    rules = RULES + [PRICE] if path.lower().endswith(\".md\") else RULES\n", "    rules = RULES\n")
m('segredos: linha parecida com cabeçalho pulada', S, '        elif not inside and line.startswith("+++ "):', '        elif line.startswith("+++ "):')
m('contratos: erro não reprova', C, "    return 1 if errors else 0\n", "    return 0\n")
m('contratos: entidade removida sem plano', C, '                errors.append(f"{name}: removida sem plano de migração e rollback em `removals`")\n', "                pass\n")
m('contratos: relação muda sem plano', C, '            errors.append(f"{name}: relação mudou sem nova versão e plano em {source}")\n', "            pass\n")
m('contratos: plano antigo reaproveitado', C, ' and plan != previous)', ')')
m('contratos: base desconhecida ignorada', C, '    _git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")\n    if not _git("ls-tree", "--name-only", base, "--", REGISTRY).strip():\n        return None\n    return json.loads(_git("show", f"{base}:{REGISTRY}"))\n', "    return None\n")
m('segredos: mensagem de commit não conferida', S, "            found += [(f\"mensagem do commit {commit}\", name) for line in lines\n                      for name in line_findings(\"mensagem.md\", line)]\n", "            pass\n")
m('contratos: versão volta atrás', C, '            errors.append(f"{name}: a versão voltou atrás")\n', "            pass\n")

G = "tools/migration_check.py"
m('migrações: erro não reprova', G, "    return 1 if errors else 0\n", "    return 0\n")
m('migrações: pasta não conferida', G, "    errors = folder_errors(root) + (gate_errors(root, argv[1]) if argv else [])\n", "    errors = gate_errors(root, argv[1]) if argv else []\n")
m('migrações: arquivo estranho na pasta', G, "        if not match or not path.is_file() or path.is_symlink():\n", "        if not path.is_file():\n")
m('migrações: versão repetida', G, "        elif match.group(1) in seen:\n", "        elif False:\n")
m('migrações: base desconhecida ignorada', G, '    _git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")  # base desconhecida reprova\n    listed = _git("ls-tree", "-r", "--name-only", "-z", base, "--", FOLDER).decode("utf-8")\n', '    listed = ""\n')
m('migrações: remoção aceita', G, '            errors.append(f"{path}: migração removida ou renomeada")\n', "            pass\n")
m('migrações: alteração aceita', G, '            errors.append(f"{path}: migração já integrada foi alterada; crie um arquivo novo")\n', "            pass\n")
m('migrações: versão anterior aceita', G, '            errors.append(f"{path}: versão anterior à última integrada ({newest})")\n', "            pass\n")
m('migrações: risco não exigido', G, "        if risky and not RISK.search(sql):\n", "        if False:\n")
m('migrações: risco vazio aceito', G, '\\S.{19,}$", re.M)', '", re.M)')
m('migrações: corpo de função confundido', G, "        if not FUNCTION.match(statement) and DANGER.search(statement):\n", "        if DANGER.search(statement):\n")
m('migrações: comentário conta como comando', G, '            current.append(" ")\n', "            current.append(text)\n")
m('migrações: remoção por drop liberada', G, 'r"\\bdrop\\s+(?:table', 'r"\\bnada\\s+(?:table')
m('migrações: truncate liberado', G, 'r"|\\btruncate\\s+', 'r"|\\bnada\\s+')
m('migrações: delete liberado', G, 'r"|\\bdelete\\s+from\\b"', 'r"|\\bnada\\b"')
m('migrações: proteção desligada liberada', G, 'r"|\\bdisable\\s+', 'r"|\\bnada\\s+')
m('migrações: renomeação liberada', G, '\\b(?:drop|rename)\\b", re.S)', '\\bdrop\\b", re.S)')

m('revisão: saldo muda antes de gravar', B, "    raise foreign_key_violation using message = 'stock item does not belong to this unit';\n  end if;\n  return new;", "    raise foreign_key_violation using message = 'stock item does not belong to this unit';\n  end if;\n  update public.stock_items set on_hand = on_hand + new.delta where tenant_id = new.tenant_id and id = new.stock_item_id;\n  return new;")
m('revisão: origem de lançamento única na conta', B, '  unique (tenant_id, unit_id, source_type, source_id),', '  unique (tenant_id, source_type, source_id),')
m('revisão: referência de pagamento única na conta', B, '  unique (tenant_id, unit_id, provider, external_id),', '  unique (tenant_id, provider, external_id),')
m('revisão: origem reservada liberada', B, "  if starts_with(new.source_type, 'post_closure_') and not exists", '  if false and not exists')
m('revisão: recebimento de ordem estorna', B, "(new.reverses_id is not null or new.direction <> 'in' or not exists (\n       select 1 from public.work_orders w", "(new.direction <> 'in' or not exists (\n       select 1 from public.work_orders w")
m('revisão: recebimento de ordem em saída', B, "(new.reverses_id is not null or new.direction <> 'in' or not exists (\n       select 1 from public.work_orders w", '(new.reverses_id is not null or not exists (\n       select 1 from public.work_orders w')
m('revisão: recebimento de ordem de outra unidade', B, '       where w.tenant_id = new.tenant_id and w.unit_id = new.unit_id and w.id::text = new.source_id', '       where w.tenant_id = new.tenant_id and w.id::text = new.source_id')
m('revisão: recebimento de ordem não concluída', B, "         and w.status = 'done' and (w.quote_id is null or exists (", '         and (w.quote_id is null or exists (')
m('revisão: recebimento de orçamento não aprovado', B, "             and q.status = 'approved' and q.total_cents = new.amount_cents", '             and q.total_cents = new.amount_cents')
m('revisão: recebimento com outro valor', B, "             and q.status = 'approved' and q.total_cents = new.amount_cents and q.currency = new.currency", "             and q.status = 'approved' and q.currency = new.currency")
m('revisão: recebimento em outra moeda', B, "             and q.status = 'approved' and q.total_cents = new.amount_cents and q.currency = new.currency", "             and q.status = 'approved' and q.total_cents = new.amount_cents")
m('revisão: contestação sem permissão de estorno', B, "  if new.source_type = 'dispute_won' then\n    perform app.require_write(new.tenant_id, 'finance.reverse', new.unit_id);", "  if new.source_type = 'dispute_won' then")
m('revisão: contestação como estorno', B, "    if new.reverses_id is not null or new.direction <> 'in' or not exists (\n         select 1 from public.ledger_entries l", "    if new.direction <> 'in' or not exists (\n         select 1 from public.ledger_entries l")
m('revisão: contestação em saída', B, "    if new.reverses_id is not null or new.direction <> 'in' or not exists (\n         select 1 from public.ledger_entries l", '    if new.reverses_id is not null or not exists (\n         select 1 from public.ledger_entries l')
m('revisão: contestação de outra unidade', B, '         where l.tenant_id = new.tenant_id and l.unit_id = new.unit_id and l.id::text = new.source_id', '         where l.tenant_id = new.tenant_id and l.id::text = new.source_id')
m('revisão: contestação sem estorno de origem', B, "           and l.reverses_id is not null and l.direction = 'out'", "           and l.direction = 'out'")
m('revisão: contestação de entrada', B, "           and l.reverses_id is not null and l.direction = 'out'", '           and l.reverses_id is not null')
m('revisão: contestação de qualquer estorno', B, "           and l.source_type in ('chargeback', 'post_closure_chargeback')\n", '')
m('revisão: contestação com outro valor', B, '           and l.amount_cents = new.amount_cents and l.currency = new.currency) then', '           and l.currency = new.currency) then')
m('revisão: contestação em outra moeda', B, '           and l.amount_cents = new.amount_cents and l.currency = new.currency) then', '           and l.amount_cents = new.amount_cents) then')
m('revisão: origem não conferida', B, 'create trigger r_source after insert on public.ledger_entries\n  for each row execute function app.guard_ledger_source();\n', '')
m('revisão: pendência quitada por outra unidade', B, "                      and l.unit_id = w.unit_id and l.source_type = 'work_order'", "                      and l.source_type = 'work_order'")
m('revisão: conjunto sem permissão da conta', F, 'from unnest(app.my_tenants()) t where app.has_perm(t, p_code) $$', 'from unnest(app.my_tenants()) t $$')
m('revisão: conjunto sem permissão em unidade', F, 'from unnest(app.my_tenants()) t where app.has_perm_any(t, p_code) $$', 'from unnest(app.my_tenants()) t $$')
m('revisão: conjunto de unidades sem permissão', F, '  where m.user_id = app.uid() and a.unit_id is not null and app.has_perm(m.tenant_id, p_code, a.unit_id)', '  where m.user_id = app.uid() and a.unit_id is not null')
m('revisão: conjunto de empresas sem permissão', F, '  where m.user_id = app.uid() and app.has_perm_entity(m.tenant_id, p_code, u.legal_entity_id)', '  where m.user_id = app.uid()')
m('revisão: conjunto de proprietário aberto', F, 'from unnest(app.my_tenants()) t where app.is_owner(t) $$', 'from unnest(app.my_tenants()) t $$')
m('revisão: conjunto de módulo aberto', F, 'from unnest(app.my_tenants()) t where app.module_enabled(t, p_module) $$', 'from unnest(app.my_tenants()) t $$')
m('revisão: leitura calculada por linha', F, 'create policy units_read on public.units for select to authenticated using (tenant_id = any ((select app.my_tenants())::uuid[]));', 'create policy units_read on public.units for select to authenticated using (app.member_active(tenant_id));')
m('revisão: conjunto recalculado por linha', B, "      else 'tenant_id = any ((select app.perm_tenants(%1$L))::uuid[])' end;", "      else 'tenant_id = any (app.perm_tenants(%1$L))' end;")
m('revisão: cadastro compartilhado recalculado por linha', B, "      when 'shared' then 'tenant_id = any ((select app.perm_any_tenants(%1$L))::uuid[])'", "      when 'shared' then 'tenant_id = any (app.perm_any_tenants(%1$L))'")
m('revisão: empresas recalculadas por linha', B, "        || '(tenant_id = any ((select app.perm_tenants(%1$L))::uuid[]) or (tenant_id, legal_entity_id) in '", "        || '(tenant_id = any (app.perm_tenants(%1$L)) or (tenant_id, legal_entity_id) in '")
m('revisão: papel editado sem alcançar quem o tem', F, '    perform app.require_covers_member(p_tenant, a.membership_id)\n    from public.role_assignments a where', '    perform 1\n    from public.role_assignments a where')
m('revisão: sessão anônima vale como pessoa', F, "  select case when app.claims() ->> 'is_anonymous' = 'true' then null", '  select case when false then null')
m('revisão: catálogo de permissões sem identidade', F, '  using ((select app.uid()) is not null);', '  using (true);')
m('revisão: módulos visíveis sem identidade', F, 'or app.uid() is not null and exists (', 'or exists (')
m('revisão: motivo sem limite', F, '  if length(p_reason) > 2000 then\n', '  if false then\n')
m('revisão: nome de recurso sem limite', B, '  name      text not null check (length(btrim(name)) between 1 and 200),\n', '  name      text not null,\n')
m('revisão: nome de papel sem limite', F, '  name      text not null check (length(btrim(name)) between 1 and 120),\n  is_owner', '  name      text not null,\n  is_owner')
m('revisão: consentimento: version sem limite', B, 'check (length(version) between 1 and 40),', ',')
m('revisão: consentimento: origin sem limite', B, 'check (length(origin) between 1 and 120),', ',')
m('revisão: redução: motivo sem teto', F, '  reason             text not null check (length(reason) <= 2000),', '  reason             text not null,')
m('revisão: redução: resolução sem teto', F, '  resolution         text check (length(resolution) <= 2000),', '  resolution         text,')
m('revisão: fechamento: motivo sem teto', F, '  reason    text check (length(reason) <= 2000),', '  reason    text,')
m('revisão: bloqueio: motivo sem teto', F, '  reason          text not null check (length(reason) <= 2000),', '  reason          text not null,')
m('revisão: bloqueio: motivo de liberação sem teto', F, '  release_reason  text check (length(release_reason) <= 2000),', '  release_reason  text,')
m('revisão: bloqueio de encerrada: motivo sem teto', F, '  reason     text not null check (length(reason) <= 2000),', '  reason     text not null,')
m('revisão: auditoria: motivo sem teto', F, '  reason         text check (length(reason) <= 2000),', '  reason         text,')
m('revisão: pós-encerramento: motivo sem teto', B, '  reason          text not null check (length(btrim(reason)) >= 5 and length(reason) <= 2000),', '  reason          text not null check (length(btrim(reason)) >= 5),')
m('revisão: cancelamento: motivo sem teto', B, '  reason      text not null check (length(btrim(reason)) >= 5 and length(reason) <= 2000),', '  reason      text not null check (length(btrim(reason)) >= 5),')
m('revisão: visão que ignora as políticas', B, "create index stock_items_catalog_item_fk_idx on public.stock_items (tenant_id, catalog_item_id);\n", "create index stock_items_catalog_item_fk_idx on public.stock_items (tenant_id, catalog_item_id);\ncreate view public.todos_clientes as select * from public.customers;\n")
