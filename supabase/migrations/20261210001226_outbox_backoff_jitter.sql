-- Aplicada no Supabase hospedado em 2026-12-10 (versão 20261210001226), após validação local.
-- Etapa 2B: espera entre tentativas do outbox passa a ter variação aleatória (jitter) de 0 a 25%.
-- Sem ela, vários eventos que falham juntos (fornecedor fora do ar) voltam todos no mesmo segundo.
-- A espera continua entre 2^tentativas segundos e 1,25 vezes isso, no máximo 3600 s; a oitava falha segue matando o evento.
-- Só substitui a função; não toca em dados, nem em permissões (create or replace mantém as concessões).
-- Para desfazer: recriar a função com `next_attempt_at = now() + make_interval(secs => least(power(2, attempts)::int, 3600))`.
create or replace function public.worker_fail_event(p_event uuid, p_lease uuid, p_error text) returns boolean
language plpgsql security definer set search_path = '' as
$$
begin
  update public.outbox_events
  set status = case when attempts >= 8 then 'dead' else 'pending' end,
      next_attempt_at = now() + make_interval(
        secs => least(power(2, attempts) * (1 + random() * 0.25), 3600)),
      lease_token = null, locked_until = null, last_error = left(p_error, 500)
  where id = p_event and status = 'processing' and lease_token = p_lease;
  return found;
end $$;
