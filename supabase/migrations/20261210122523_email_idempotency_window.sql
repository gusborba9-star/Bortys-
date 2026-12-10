-- Etapa 3 (1.2): o Bortys não pode depender só da chave de idempotência da Resend, que vale por janela limitada (24 h).
-- Regra interna: quando o resultado de um envio anterior é desconhecido (concessão perdida ou erro de rede/interno) e a
-- primeira tentativa já tem 20 h ou mais, o item NÃO é reenviado automaticamente: vai para 'failed' com
-- 'unconfirmed after key window', para conferência da equipe. Antes disso, a chave externa protege o reenvio.
-- Falha definitiva do provedor (resposta HTTP de recusa) continua repetindo normalmente: nada foi aceito.
-- Só adiciona uma coluna anulável e substitui a função de reserva (mesma assinatura, mesmas permissões).
-- Rollback exige restaurar a versão anterior de `worker_claim_emails` e reverter junto o consumidor da aplicação (a forma de retorno mudou).
-- Só então remover `first_claimed_at`; nunca reverter a função do banco isoladamente enquanto o worker novo estiver ativo.
alter table public.email_queue add column first_claimed_at timestamptz;

create or replace function public.worker_claim_emails(p_limit int, p_lease_seconds int default 120)
returns table (id uuid, tenant_id uuid, tenant_name text, kind text, stage text, to_scope text, to_email text, lease_token uuid, starts_at timestamptz, recipients text[])
language plpgsql security definer set search_path = '' as
$$
begin
  -- Registros anteriores à coluna não têm timestamp confiável do primeiro claim.
  -- Resultado desconhecido é encerrado; só uma recusa HTTP explícita do provedor pode ser repetida.
  update public.email_queue set status = 'failed', last_error = 'unconfirmed legacy attempt', lease_token = null, locked_until = null
  where first_claimed_at is null and attempts > 0
    and ((status = 'sending' and locked_until < now())
      or (status = 'pending' and lower(coalesce(last_error, '')) not like 'provider http %'));
  update public.email_queue set status = 'failed', last_error = coalesce(last_error, 'lease expired'), lease_token = null, locked_until = null
  where status = 'sending' and locked_until < now() and attempts >= 6;
  -- resultado desconhecido depois da janela da chave externa: não reenvia sozinho
  update public.email_queue set status = 'failed', last_error = 'unconfirmed after key window', lease_token = null, locked_until = null
  where first_claimed_at < now() - interval '20 hours'
    and ((status = 'sending' and locked_until < now())
         or (status = 'pending' and attempts > 0 and last_error in ('provider unreachable', 'internal error')));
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
