-- Desfaz a Central de Links. Perde os links e o histórico da Central (a tabela do Link de Aceite não é tocada).
drop function if exists public.link_message(text, text, text);
drop function if exists public.link_pay(text, text);
drop function if exists public.link_view(text);
drop function if exists public.links_overview(uuid, uuid, int);
drop function if exists public.revoke_document_link(uuid, uuid, uuid, text);
drop function if exists public.mark_document_link_shared(uuid, uuid, uuid, text);
drop function if exists public.document_link_timeline(uuid, uuid, uuid);
drop function if exists public.document_links_list(uuid, uuid, text, uuid);
drop function if exists public.create_document_link(uuid, uuid, text, uuid, int, bigint);
drop table if exists public.document_link_events;
drop table if exists public.document_links;
drop function if exists app.link_payment_attempt(public.receivables, text, text, bigint, timestamptz);
drop function if exists app.document_link_blocked(uuid, uuid, text);
drop function if exists app.document_link_context(text);
drop function if exists app.document_gate(uuid, uuid, text, boolean);
drop function if exists app.document_event(uuid, uuid, text, text, jsonb);
delete from public.tenant_features where feature_key in ('finance.charge_link', 'service.order_tracking');
delete from public.features where key in ('finance.charge_link', 'service.order_tracking');
alter table public.closing_events drop constraint closing_events_kind_check;
alter table public.closing_events add constraint closing_events_kind_check check (kind in (
  'proposal_issued', 'proposal_superseded', 'proposal_withdrawn', 'link_created', 'link_revoked', 'link_opened', 'link_shared',
  'link_unavailable', 'change_requested', 'accepted', 'formalized', 'effectuated', 'order_created', 'payment_requested'));
