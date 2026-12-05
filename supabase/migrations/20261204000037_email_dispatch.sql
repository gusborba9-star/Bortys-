-- Onda 4.1 / quem chama o envio de e-mail: o agendador do banco, não o da hospedagem (plano gratuito só aceita diário).
-- A cada 5 minutos, se houver aviso pronto na fila, chama a rota do trabalhador com o segredo guardado no cofre.
-- Sem o cofre, sem a extensão de rede, sem URL https ou sem segredo, não faz nada (devolve false): ligar é decisão do dono.
-- risco: o segredo vive só no cofre do banco e a função não é executável pelo app; a rota continua exigindo o segredo
-- e o interruptor EMAIL_SENDING, então uma chamada indevida não envia nada.

create function app.dispatch_email_worker() returns boolean
language plpgsql security definer set search_path = '' as
$$
declare
  v_url text;
  v_secret text;
begin
  if to_regclass('vault.decrypted_secrets') is null
     or to_regprocedure('net.http_post(text,jsonb,jsonb,jsonb,integer)') is null then
    return false;
  end if;
  if not exists (select 1 from public.email_queue q
                 where (q.status = 'pending' and q.next_attempt_at <= now()) or (q.status = 'sending' and q.locked_until < now())) then
    return false;
  end if;
  execute $q$
    select (select decrypted_secret from vault.decrypted_secrets where name = 'email_worker_url' limit 1),
           (select decrypted_secret from vault.decrypted_secrets where name = 'email_worker_secret' limit 1)
  $q$ into v_url, v_secret;
  if v_url is null or v_secret is null or v_url !~ '^https://[^\s]+$' or length(v_secret) < 24 then
    return false;
  end if;
  perform net.http_post(url := v_url,
                        body := '{}'::jsonb,
                        headers := jsonb_build_object('Authorization', 'Bearer ' || v_secret, 'Content-Type', 'application/json'),
                        timeout_milliseconds := 25000);
  return true;
end $$;
revoke all on function app.dispatch_email_worker() from public, anon, authenticated, bortys_worker;

do $$
begin
  if exists (select 1 from pg_extension where extname = 'pg_cron') then
    perform cron.unschedule(jobid) from cron.job where jobname = 'bortys-email-dispatch';
    perform cron.schedule('bortys-email-dispatch', '*/5 * * * *', 'select app.dispatch_email_worker()');
  end if;
end $$;
