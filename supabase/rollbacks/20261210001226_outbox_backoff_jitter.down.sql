-- Reversão da migration 20261210001226 (jitter do backoff do outbox). NÃO está em supabase/migrations: nunca roda sozinha.
-- Só deve ser usada com autorização e se houver defeito concreto. Restaura a função de 20261201000001_foundation.sql.
create or replace function public.worker_fail_event(p_event uuid, p_lease uuid, p_error text) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  update public.outbox_events
  set status = case when attempts >= 8 then 'dead' else 'pending' end,
      next_attempt_at = now() + make_interval(secs => least(power(2, attempts)::int, 3600)),
      lease_token = null, locked_until = null, last_error = left(p_error, 500)
  where id = p_event and status = 'processing' and lease_token = p_lease;
  return found;
end $$;
