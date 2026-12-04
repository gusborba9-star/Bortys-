-- Limite de envios por pessoa, dentro do banco (independe da hospedagem).
--
-- risco: só cria objetos novos (schema app: uma tabela e uma função de gatilho) e gatilhos AFTER INSERT (um gatilho antes de inserir rodaria também para a linha descartada por on conflict) nas tabelas de
-- escrita do canal; nenhuma coluna ou função existente é alterada. Escritas sem pessoa autenticada (administração,
-- rotinas do servidor, testes) não são limitadas.
--
-- Já existiam tetos por recurso (cinco vínculos ativos, cinco check-ins por dia, planos e tarefas abertas…), mas nenhum
-- teto por tempo: uma conta autenticada podia criar e cancelar sem parar. Este limite conta, por pessoa e por tabela,
-- as linhas criadas em janelas fixas de um minuto e recusa o excesso com o mesmo código dos demais tetos (53400).
-- A chave é a identidade autenticada (app.uid), não um IP: não depende de cabeçalho que o cliente possa forjar.

create table app.rate_hits (
  actor uuid not null,
  bucket text not null,
  window_start timestamptz not null,
  hits integer not null,
  constraint rate_hits_pkey primary key (actor, bucket, window_start),
  constraint rate_hits_bucket_len check (char_length(bucket) between 1 and 80),
  constraint rate_hits_hits_pos check (hits > 0)
);
alter table app.rate_hits enable row level security;
revoke all on app.rate_hits from public, anon, authenticated;

-- Gatilho genérico: argumento 1 = limite por minuto. O balde é o nome da tabela.
create function app.guard_rate() returns trigger
language plpgsql security definer set search_path = '' as $$
declare
  v_actor uuid := app.uid();
  v_limit integer := coalesce(nullif(tg_argv[0], '')::integer, 60);
  v_window timestamptz := date_trunc('minute', now());
  v_hits integer;
begin
  if v_actor is null then
    return new;
  end if;
  insert into app.rate_hits as r (actor, bucket, window_start, hits)
  values (v_actor, tg_table_name, v_window, 1)
  on conflict (actor, bucket, window_start) do update set hits = r.hits + 1
  returning r.hits into v_hits;
  if v_hits > v_limit then
    raise exception 'too many requests' using errcode = '53400';
  end if;
  -- limpeza barata e limitada: janelas desta pessoa com mais de uma hora
  delete from app.rate_hits d
  where d.actor = v_actor and d.bucket = tg_table_name and d.window_start < now() - interval '1 hour';
  return new;
end $$;
revoke all on function app.guard_rate() from public, anon, authenticated;

create trigger zz_rate_guard after insert on public.customer_reports for each row execute function app.guard_rate('30');
create trigger zz_rate_guard after insert on public.channel_replies for each row execute function app.guard_rate('60');
create trigger zz_rate_guard after insert on public.customer_shares for each row execute function app.guard_rate('30');
create trigger zz_rate_guard after insert on public.customer_links for each row execute function app.guard_rate('60');
create trigger zz_rate_guard after insert on public.channel_checkins for each row execute function app.guard_rate('30');
create trigger zz_rate_guard after insert on public.channel_requests for each row execute function app.guard_rate('20');
create trigger zz_rate_guard after insert on public.care_closures for each row execute function app.guard_rate('20');
