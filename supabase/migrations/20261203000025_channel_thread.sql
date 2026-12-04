-- Onda 4, fatia C4: conversa em duas vias com histórico único (Blueprint §27, Roadmap §19 etapa 1).
--
-- Mercado: o portal do paciente recebe a mensagem e a clínica responde por fora (WhatsApp, telefone), então o
-- histórico se parte em dois e ninguém sabe se o paciente viu a resposta. Aqui a equipe responde dentro do canal,
-- o paciente enxerga a conversa inteira em ordem e a equipe vê quando ele leu. A resposta baixa sozinha a tarefa de
-- retorno que a mensagem gerou (uma conversa, uma tarefa: nova mensagem do paciente enquanto a tarefa está aberta
-- cai na mesma tarefa, sem fila duplicada). Texto operacional curto; nada de conteúdo clínico.
--
-- risco: troca a restrição de tipo de evento do canal (channel_events_kind_check) para aceitar `reply`; nenhuma linha existente a viola.

alter table public.channel_events drop constraint channel_events_kind_check;
alter table public.channel_events add constraint channel_events_kind_check
  check (kind in ('linked', 'report', 'consent', 'unlinked', 'revoked', 'reply'));

create table public.channel_replies (
  tenant_id     uuid not null,
  id            uuid not null default gen_random_uuid(),
  link_id       uuid not null,
  customer_id   uuid not null,
  author_member uuid not null,
  body          text not null,
  read_at       timestamptz,
  created_at    timestamptz not null default now(),
  primary key (tenant_id, id),
  foreign key (tenant_id, link_id) references public.customer_links (tenant_id, id),
  foreign key (tenant_id, customer_id) references public.customers (tenant_id, id),
  foreign key (tenant_id, author_member) references public.memberships (tenant_id, id),
  constraint channel_replies_body_len check (length(btrim(body)) between 1 and 1000)
);
create index channel_replies_link_idx on public.channel_replies (tenant_id, link_id, created_at desc);
create index channel_replies_customer_idx on public.channel_replies (tenant_id, customer_id, created_at desc);
create index channel_replies_author_idx on public.channel_replies (tenant_id, author_member);
alter table public.channel_replies enable row level security;
revoke all on public.channel_replies from public, anon, authenticated, bortys_worker;

-- Uma conversa, uma tarefa: mensagem nova do paciente com tarefa de retorno ainda aberta entra nela.
create or replace function public.send_channel_report(p_link uuid, p_kind text, p_body text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_body text := btrim(coalesce(p_body, ''));
  v_id uuid;
  v_task uuid;
  v_assignee uuid;
  v_label text;
begin
  l := app.my_active_link(p_link);
  perform app.lock_tenant(l.tenant_id);
  if p_kind is null or p_kind not in ('question', 'report', 'request') or length(v_body) not between 1 and 1000 then
    raise exception 'invalid report' using errcode = '22023';
  end if;
  if (select count(*) from public.customer_reports r
      where r.tenant_id = l.tenant_id and r.link_id = l.id and r.created_at > now() - interval '24 hours') >= 10 then
    raise exception 'too many reports' using errcode = '53400';
  end if;
  select t.id into v_task from public.customer_reports r
  join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id and t.status = 'open'
  where r.tenant_id = l.tenant_id and r.link_id = l.id
  order by r.created_at desc limit 1;
  if v_task is null then
    v_label := case p_kind when 'question' then 'Pergunta do cliente' when 'report' then 'Relato do cliente' else 'Pedido do cliente' end;
    v_assignee := app.channel_assignee(l.tenant_id, l.id);
    if v_assignee is not null
       and (select count(*) from public.care_tasks t
            where t.tenant_id = l.tenant_id and t.customer_id = l.customer_id and t.status = 'open' and t.plan_id is null) < 100 then
      insert into public.care_tasks (tenant_id, customer_id, title, kind, due_on, assignee_id, created_by)
      values (l.tenant_id, l.customer_id, v_label, 'contact', current_date, v_assignee, app.uid())
      returning id into v_task;
    end if;
  end if;
  insert into public.customer_reports (tenant_id, link_id, customer_id, kind, body, task_id)
  values (l.tenant_id, l.id, l.customer_id, p_kind, v_body, v_task)
  returning id into v_id;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (l.tenant_id, l.id, 'report', p_kind);
  perform app.audit(l.tenant_id, 'channel_report_sent', 'customer_reports', v_id::text, null,
    jsonb_build_object('kind', p_kind, 'task', v_task), 'relato enviado pelo cliente');
  return v_id;
end $$;

-- ───────────── lado da empresa ─────────────
-- Responder dentro do canal. Quem responde precisa trabalhar com acompanhamento e enxergar o cliente; o módulo precisa
-- estar ligado. A resposta baixa as tarefas de retorno abertas das mensagens do paciente (quando `p_close`).
create function public.reply_channel(p_tenant uuid, p_link uuid, p_body text, p_close boolean default true) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  l public.customer_links;
  v_body text := btrim(coalesce(p_body, ''));
  v_member uuid;
  v_id uuid;
  v_closed int := 0;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_channel(p_tenant, 'followups.work');
  select * into l from public.customer_links where tenant_id = p_tenant and id = p_link and status = 'active';
  if not found or not app.can_see_customer(p_tenant, l.customer_id)
     or exists (select 1 from public.customers c where c.tenant_id = p_tenant and c.id = l.customer_id and c.merged_into is not null) then
    raise exception 'unknown link' using errcode = '22023';
  end if;
  if length(v_body) not between 1 and 1000 then
    raise exception 'invalid reply' using errcode = '22023';
  end if;
  v_member := app.my_membership(p_tenant);
  if v_member is null then raise exception 'unknown link' using errcode = '22023'; end if;
  if (select count(*) from public.channel_replies r
      where r.tenant_id = p_tenant and r.link_id = l.id and r.created_at > now() - interval '24 hours') >= 30 then
    raise exception 'too many replies' using errcode = '53400';
  end if;
  insert into public.channel_replies (tenant_id, link_id, customer_id, author_member, body)
  values (p_tenant, l.id, l.customer_id, v_member, v_body)
  returning id into v_id;
  if coalesce(p_close, true) then
    update public.care_tasks t
    set status = 'done', outcome = 'reached', done_at = now(), done_by = app.uid()
    where t.tenant_id = p_tenant and t.status = 'open' and t.plan_id is null
      and t.id in (select r.task_id from public.customer_reports r
                   where r.tenant_id = p_tenant and r.link_id = l.id and r.task_id is not null);
    get diagnostics v_closed = row_count;
  end if;
  insert into public.channel_events (tenant_id, link_id, kind, detail) values (p_tenant, l.id, 'reply', null);
  perform app.audit(p_tenant, 'channel_reply_sent', 'channel_replies', v_id::text, null,
    jsonb_build_object('customer', l.customer_id, 'tasks_closed', v_closed), 'resposta da equipe no canal');
  return v_id;
end $$;

-- A conversa inteira de um cliente, do mais novo ao mais antigo: mensagens dele e respostas da equipe.
create function public.channel_thread(p_tenant uuid, p_customer uuid)
returns table (msg_id uuid, msg_direction text, msg_kind text, msg_body text, msg_at timestamptz, msg_author uuid,
               msg_read_at timestamptz, task_status text, task_due date, task_assignee uuid)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'followups.work');
  if not app.can_see_customer(p_tenant, p_customer) then
    raise exception 'unknown customer' using errcode = '22023';
  end if;
  return query
  select * from (
    select r.id, 'in'::text, r.kind, r.body, r.created_at, null::uuid, null::timestamptz, t.status, t.due_on, t.assignee_id
    from public.customer_reports r
    left join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id
    where r.tenant_id = p_tenant and r.customer_id = p_customer
    union all
    select p.id, 'out'::text, 'reply'::text, p.body, p.created_at, p.author_member, p.read_at, null::text, null::date, null::uuid
    from public.channel_replies p
    where p.tenant_id = p_tenant and p.customer_id = p_customer
  ) x order by 5 desc, 1 limit 100;
end $$;

-- ───────────── lado do cliente ─────────────
create function public.my_channel_thread(p_link uuid)
returns table (msg_id uuid, msg_direction text, msg_kind text, msg_body text, msg_at timestamptz, msg_author text,
               msg_read_at timestamptz, msg_state text)
language plpgsql stable security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  return query
  select * from (
    select r.id, 'in'::text, r.kind, r.body, r.created_at, null::text, null::timestamptz,
           (case when t.status is null or t.status = 'open' then 'received' else 'handled' end)::text
    from public.customer_reports r
    left join public.care_tasks t on t.tenant_id = r.tenant_id and t.id = r.task_id
    where r.tenant_id = l.tenant_id and r.link_id = l.id
    union all
    select p.id, 'out'::text, 'reply'::text, p.body, p.created_at, coalesce(m.display_name, 'Equipe'), p.read_at, null::text
    from public.channel_replies p
    left join public.memberships m on m.tenant_id = p.tenant_id and m.id = p.author_member
    where p.tenant_id = l.tenant_id and p.link_id = l.id
  ) x order by 5 desc, 1 limit 100;
end $$;

-- O paciente abriu a conversa: as respostas passam a constar como lidas.
create function public.mark_channel_read(p_link uuid) returns void
language plpgsql security definer set search_path = '' as
$$
declare l public.customer_links;
begin
  l := app.my_active_link(p_link);
  update public.channel_replies set read_at = now()
  where tenant_id = l.tenant_id and link_id = l.id and read_at is null;
end $$;

-- Respostas ainda não lidas, por empresa (para o aviso na carteira do paciente).
create function public.my_channel_unread() returns table (link_id uuid, unread bigint)
language plpgsql stable security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  return query
  select l.id, count(p.id)
  from public.customer_links l
  join public.channel_replies p on p.tenant_id = l.tenant_id and p.link_id = l.id and p.read_at is null
  where l.user_id = app.uid() and l.status = 'active'
    and exists (select 1 from public.tenants t where t.id = l.tenant_id and t.status = 'active')
    and app.module_effective(l.tenant_id, 'channel')
  group by l.id;
end $$;

revoke all on function public.reply_channel(uuid, uuid, text, boolean), public.channel_thread(uuid, uuid),
  public.my_channel_thread(uuid), public.mark_channel_read(uuid), public.my_channel_unread() from public, anon;
grant execute on function public.reply_channel(uuid, uuid, text, boolean), public.channel_thread(uuid, uuid),
  public.my_channel_thread(uuid), public.mark_channel_read(uuid), public.my_channel_unread() to authenticated;
