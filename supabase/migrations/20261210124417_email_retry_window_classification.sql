-- Correção de segurança da janela de idempotência de e-mail.
-- HTTP 408 e 5xx são resultados ambíguos: o provedor pode ter aceitado o envio antes da resposta falhar.
-- Somente HTTP 429 é uma recusa explícita e pode continuar repetindo após a janela de 20 h.
-- risco: altera a classificação de tentativas ambíguas; rollback deve restaurar a função anterior, mas isso reabre o risco de duplicidade após a janela.
create or replace function public.worker_claim_emails(p_limit int, p_lease_seconds int default 120)
returns table (id uuid, tenant_id uuid, tenant_name text, kind text, stage text, to_scope text, to_email text, lease_token uuid, starts_at timestamptz, recipients text[])
language plpgsql security definer set search_path = '' as
$$
begin
  -- Registros anteriores à coluna não têm timestamp confiável do primeiro claim.
  -- Só a recusa explícita HTTP 429 pode continuar repetindo; todo outro resultado é fail-closed.
  update public.email_queue set status = 'failed', last_error = 'unconfirmed legacy attempt', lease_token = null, locked_until = null
  where first_claimed_at is null and attempts > 0
    and ((status = 'sending' and locked_until < now())
      or (status = 'pending' and lower(btrim(coalesce(last_error, ''))) <> 'provider http 429'));
  update public.email_queue set status = 'failed', last_error = coalesce(last_error, 'lease expired'), lease_token = null, locked_until = null
  where status = 'sending' and locked_until < now() and attempts >= 6;
  -- Resultado desconhecido depois da janela da chave externa: não reenvia sozinho.
  -- Apenas HTTP 429 é uma recusa explícita segura para retry; 408, 5xx e falhas internas não são.
  update public.email_queue set status = 'failed', last_error = 'unconfirmed after key window', lease_token = null, locked_until = null
  where first_claimed_at < now() - interval '20 hours'
    and ((status = 'sending' and locked_until < now())
      or (status = 'pending' and attempts > 0
          and lower(btrim(coalesce(last_error, ''))) <> 'provider http 429'));
  update public.email_queue q set status = 'failed', last_error = 'no longer valid', lease_token = null, locked_until = null
  where q.kind = 'booking_reminder' and q.status in ('pending', 'sending')
    and (q.status = 'pending' or q.locked_until < now())
    and not app.reminder_valid(q.tenant_id, q.booking_id);
  return query
  update public.email_queue q
  set status = 'sending', attempts = q.attempts + 1, lease_token = gen_random_uuid(),
      first_claimed_at = coalesce(q.first_claimed_at, now()),
      locked_until = now() + make_interval(secs => least(greatest(p_lease_seconds, 1), 3600))
  where q.id in (
    select c.id from public.email_queue c
    where ((c.status = 'pending' and c.next_attempt_at <= now()) or (c.status = 'sending' and c.locked_until < now()))
    order by c.created_at, c.id
    limit least(greatest(p_limit, 0), 100)
    for update skip locked)
  returning q.id, q.tenant_id, (select t.name from public.tenants t where t.id = q.tenant_id), q.kind, q.stage,
            q.to_scope, q.to_email, q.lease_token,
            (select b.starts_at from public.bookings b where b.tenant_id = q.tenant_id and b.id = q.booking_id),
            case when q.to_scope = 'owners' then app.owner_emails(q.tenant_id) else array[q.to_email] end;
end $$;
