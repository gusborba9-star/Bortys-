-- Desfaz o sinal pelo link. Só é seguro sem tentativas criadas pelo link ainda gravadas com `checkout_url`.
drop function if exists public.acceptance_request_payment(text, text);
drop function if exists public.acceptance_deposit(text);
drop function if exists app.closing_link_context(text);
drop function if exists public.worker_payments_checkout(uuid, uuid, text);
alter table public.payment_attempts drop column if exists checkout_url;
alter table public.closing_events drop constraint closing_events_kind_check;
alter table public.closing_events add constraint closing_events_kind_check check (kind in (
  'proposal_issued', 'proposal_superseded', 'proposal_withdrawn', 'link_created', 'link_revoked', 'link_opened', 'link_shared',
  'link_unavailable', 'change_requested', 'accepted', 'formalized', 'effectuated', 'order_created'));
