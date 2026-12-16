-- Reversão da migration 20261215190000 (Fechamento). NÃO está em supabase/migrations: nunca roda sozinha.
-- Só com autorização e defeito concreto. Apaga propostas, links, aceites, formalizações e a linha do tempo: exporte antes se houver dado real.
-- Depois, restaure a definição anterior de app.enforce_state (20261209100000_payments_a2.sql) e remova o recurso sales.acceptance_link.
drop function if exists public.save_closing_terms(uuid, text, text), public.retire_closing_terms(uuid, uuid),
  public.set_closing_policy(uuid, boolean, boolean, boolean, boolean, int),
  public.issue_proposal(uuid, uuid, uuid, uuid), public.withdraw_proposal(uuid, uuid, uuid, text),
  public.create_acceptance_link(uuid, uuid, uuid, int), public.revoke_acceptance_link(uuid, uuid, uuid, text),
  public.record_assisted_acceptance(uuid, uuid, uuid, text, text, text, boolean), public.record_formalization(uuid, uuid, uuid, text),
  public.effectuate_closing(uuid, uuid, uuid, boolean, text), public.closing_status(uuid, uuid, uuid),
  public.closing_timeline(uuid, uuid, uuid), public.closing_board(uuid, uuid, int), public.closing_result(uuid, uuid, uuid),
  public.acceptance_view(text), public.acceptance_accept(text, text, text, text, boolean, text);
drop function if exists app.closing_try_auto(uuid, uuid, uuid, uuid), app.closing_gate(uuid, uuid, text),
  app.closing_requirements(uuid, uuid), app.closing_event(uuid, uuid, uuid, uuid, text, text, jsonb), app.closing_evidence(uuid),
  app.closing_policy(uuid), app.closing_text_hash(text), app.closing_hash(jsonb);
drop table if exists public.closing_events, public.formalizations, public.acceptances, public.acceptance_links,
  public.quote_proposals, public.closing_policies, public.closing_terms;
drop function if exists app.guard_closing_row();
delete from public.features where key = 'sales.acceptance_link';
-- app.closing_system_write fica por último: app.enforce_state ainda a referencia até ser restaurada
