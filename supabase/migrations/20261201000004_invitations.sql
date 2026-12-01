-- Bortys: convite de pessoa por e-mail, com link de uso único (Blueprint §21 e §22; ADR-0003 e ADR-0008).
--
-- Até aqui o convite exigia o identificador da conta. Quem administra conhece o e-mail, e descobrir se um
-- e-mail tem conta revelaria cadastro de terceiro. O convite passa a nascer como vínculo pendente sem
-- pessoa: ocupa vaga e carrega o papel, mas não dá acesso a ninguém até ser aceito por quem tem o link e
-- entrou com aquele e-mail. O banco guarda só o resumo do token.

-- risco: `user_id` deixa de ser obrigatório só em vínculo pendente ou revogado; a restrição seguinte mantém
-- a garantia para ativo e suspenso. Volta: apagar os convites não aceitos e exigir `user_id` de novo.
alter table public.memberships alter column user_id drop not null;
alter table public.memberships add constraint memberships_user_required
  check (user_id is not null or status in ('invited', 'revoked'));

-- Revogar acesso também mata os links emitidos antes: guarda quando foi a última revogação.
alter table public.memberships add column revoked_at timestamptz;

create function app.stamp_revocation() returns trigger
language plpgsql set search_path = '' as
$$
begin
  if new.status = 'revoked' then new.revoked_at := clock_timestamp(); end if;
  return new;
end $$;
create trigger stamp_revocation before update of status on public.memberships
  for each row when (old.status is distinct from new.status) execute function app.stamp_revocation();

create table app.invitations (
  tenant_id              uuid not null,
  membership_id          uuid not null,   -- o vínculo pendente criado pelo convite
  email                  text not null check (email = lower(email) and length(email) <= 254),
  role_id                uuid not null,   -- o papel que o autor do convite precisa continuar podendo dar
  token_hash             bytea not null unique,
  expires_at             timestamptz not null,
  created_by             uuid not null,
  created_at             timestamptz not null default clock_timestamp(),
  accepted_at            timestamptz,
  accepted_membership_id uuid,            -- difere do pendente quando a pessoa já tinha vínculo
  primary key (tenant_id, membership_id),
  foreign key (tenant_id, membership_id) references public.memberships (tenant_id, id),
  foreign key (tenant_id, role_id) references public.roles (tenant_id, id),
  foreign key (tenant_id, accepted_membership_id) references public.memberships (tenant_id, id)
);
create index invitations_email_idx on app.invitations (tenant_id, email);
create index invitations_role_fk_idx on app.invitations (tenant_id, role_id);
create index invitations_accepted_fk_idx on app.invitations (tenant_id, accepted_membership_id);
-- sem política nem concessão: só as funções abaixo leem e gravam
alter table app.invitations enable row level security;
revoke all on app.invitations from public, anon, authenticated, bortys_worker;

create function app.invitation_hash(p_token text) returns bytea
language sql immutable set search_path = '' as
$$ select sha256(convert_to(coalesce(p_token, ''), 'UTF8')) $$;

-- E-mail da sessão validada. `user_metadata` não serve: a própria pessoa o edita.
create function app.email() returns text
language sql stable set search_path = '' as
$$ select nullif(lower(app.claims() ->> 'email'), '') $$;

-- O mesmo alcance de `require_perm` e `require_covers_role`, para quem não é o autor desta requisição.
create function app.user_may_grant(p_tenant uuid, p_user uuid, p_role uuid) returns boolean
language sql stable security definer set search_path = '' as
$$
  with held as (
    select r.is_owner, rp.permission_code
    from public.memberships m
    join public.tenants t on t.id = m.tenant_id
    join public.role_assignments a on a.tenant_id = m.tenant_id and a.membership_id = m.id and a.unit_id is null
    join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
    left join public.role_permissions rp on rp.tenant_id = r.tenant_id and rp.role_id = r.id
    where m.tenant_id = p_tenant and m.user_id = p_user and m.status = 'active' and t.status = 'active'
      and m.valid_from <= now() and (m.valid_until is null or m.valid_until > now()))
  select exists (select 1 from held where is_owner)
    or (exists (select 1 from held where permission_code = 'access.manage')
        and not exists (select 1 from public.roles r
                        where r.tenant_id = p_tenant and r.id = p_role and r.is_owner)
        and not exists (select 1 from public.role_permissions need
                        where need.tenant_id = p_tenant and need.role_id = p_role
                          and not exists (select 1 from held h where h.permission_code = need.permission_code)))
$$;

-- O convite que vale agora para quem está logado. Inexistente, usado, vencido, cancelado, de outro e-mail,
-- anterior a uma revogação da pessoa ou cujo autor perdeu o poder de dar o papel: para quem pergunta, é
-- tudo a mesma coisa.
create function app.usable_invitation(p_token text) returns setof app.invitations
language sql stable security definer set search_path = '' as
$$
  select i.* from app.invitations i
  join public.memberships m on m.tenant_id = i.tenant_id and m.id = i.membership_id
  where i.token_hash = app.invitation_hash(p_token)
    and i.email = app.email()
    and i.expires_at > clock_timestamp()
    -- aceito, cancelado ou reaproveitado por um convite por identificador deixa de valer
    and m.status = 'invited' and m.user_id is null
    -- quem teve o acesso revogado depois de o link ser emitido não volta por ele
    and not exists (select 1 from public.memberships p
                    where p.tenant_id = i.tenant_id and p.user_id = app.uid() and p.revoked_at >= i.created_at)
    -- inclui a empresa ativa
    and app.user_may_grant(i.tenant_id, i.created_by, i.role_id)
$$;

create function public.create_invitation(p_tenant uuid, p_email text, p_role uuid, p_unit uuid default null,
  p_days int default 7)
returns table (invitation_id uuid, invitation_token text, invitation_expires_at timestamptz)
language plpgsql security definer set search_path = '' as
$$
declare
  v_email text := lower(btrim(coalesce(p_email, '')));
  v_member uuid;
  v_token text;
  v_expires timestamptz;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  if not exists (select 1 from public.roles r where r.tenant_id = p_tenant and r.id = p_role) then
    raise exception 'unknown role' using errcode = '22023';
  end if;
  perform app.require_covers_role(p_tenant, p_role);
  if p_unit is not null then
    if exists (select 1 from public.roles r where r.tenant_id = p_tenant and r.id = p_role and r.is_owner) then
      raise exception 'owner role is tenant-wide' using errcode = '22023';
    end if;
    if not exists (select 1 from public.units u
                   where u.tenant_id = p_tenant and u.id = p_unit and u.state <> 'closed') then
      raise exception 'unknown unit' using errcode = '22023';
    end if;
  end if;
  if length(v_email) > 254
     or v_email !~ '^[^@[:space:][:cntrl:]<>(),;:"]+@[^@[:space:][:cntrl:]<>(),;:"]+\.[^@[:space:][:cntrl:]<>(),;:"]+$' then
    raise exception 'invalid email' using errcode = '22023';
  end if;
  if p_days is null or p_days < 1 or p_days > 30 then
    raise exception 'validity must be between 1 and 30 days' using errcode = '22023';
  end if;
  if exists (select 1 from app.invitations i
             join public.memberships m on m.tenant_id = i.tenant_id and m.id = i.membership_id
             where i.tenant_id = p_tenant and i.email = v_email and i.accepted_at is null
               and m.status = 'invited') then
    raise exception 'invitation already pending: revoke it first' using errcode = '23505';
  end if;
  insert into public.memberships (tenant_id, user_id, status) values (p_tenant, null, 'invited')
    returning id into v_member;
  insert into public.role_assignments (tenant_id, membership_id, role_id, unit_id)
  values (p_tenant, v_member, p_role, p_unit);
  -- dois identificadores aleatórios do próprio banco: 244 bits
  v_token := replace(gen_random_uuid()::text || gen_random_uuid()::text, '-', '');
  v_expires := clock_timestamp() + make_interval(days => p_days);
  insert into app.invitations (tenant_id, membership_id, email, role_id, token_hash, expires_at, created_by)
  values (p_tenant, v_member, v_email, p_role, app.invitation_hash(v_token), v_expires, app.uid());
  return query select v_member, v_token, v_expires;
end $$;

-- O que a pessoa vê antes de aceitar.
create function public.invitation_preview(p_token text)
returns table (company text, role_name text, unit_name text, expires timestamptz)
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_uid();
  return query
  select t.name, r.name, u.name, i.expires_at
  from app.usable_invitation(p_token) i
  join public.tenants t on t.id = i.tenant_id
  join public.role_assignments a on a.tenant_id = i.tenant_id and a.membership_id = i.membership_id
  join public.roles r on r.tenant_id = a.tenant_id and r.id = a.role_id
  left join public.units u on u.tenant_id = a.tenant_id and u.id = a.unit_id
  order by r.name, u.name;
end $$;

create function public.accept_invitation_link(p_token text) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare
  v_uid uuid := app.require_uid();
  v app.invitations;
  v_old public.memberships;
  v_target uuid;
begin
  select * into v from app.usable_invitation(p_token);
  if found then
    perform 1 from public.tenants where id = v.tenant_id for no key update;
    -- de novo, já com a trava: pode ter sido cancelado ou aceito no meio
    select * into v from app.usable_invitation(p_token);
  end if;
  if v.tenant_id is null then
    raise exception 'invalid invitation' using errcode = '42501';
  end if;
  select * into v_old from public.memberships where tenant_id = v.tenant_id and user_id = v_uid;
  if not found then
    v_target := v.membership_id;
    update public.memberships set user_id = v_uid, status = 'active', valid_from = now(), valid_until = null
    where tenant_id = v.tenant_id and id = v_target;
  else
    -- convite não levanta suspensão nem muda quem já tem acesso
    if v_old.status not in ('invited', 'revoked') then
      raise exception 'already a member' using errcode = '23505';
    end if;
    v_target := v_old.id;
    -- a pessoa já teve vínculo: ele volta, e o pendente do convite se encerra (uma vaga, não duas)
    update public.memberships set status = 'revoked' where tenant_id = v.tenant_id and id = v.membership_id;
    if v_old.status = 'revoked' then
      delete from public.role_assignments where tenant_id = v.tenant_id and membership_id = v_target;
    end if;
    insert into public.role_assignments (tenant_id, membership_id, role_id, unit_id)
    select a.tenant_id, v_target, a.role_id, a.unit_id from public.role_assignments a
    where a.tenant_id = v.tenant_id and a.membership_id = v.membership_id
    on conflict do nothing;
    delete from public.role_assignments where tenant_id = v.tenant_id and membership_id = v.membership_id;
    update public.memberships set status = 'active', valid_from = now(), valid_until = null
    where tenant_id = v.tenant_id and id = v_target;
  end if;
  update app.invitations set accepted_at = clock_timestamp(), accepted_membership_id = v_target
  where tenant_id = v.tenant_id and membership_id = v.membership_id;
  return v.tenant_id;
end $$;

-- E-mails dos convites, para quem administra acessos. `expires` só existe enquanto não foi aceito.
create function public.invitation_directory(p_tenant uuid)
returns table (member_id uuid, member_email text, expires timestamptz)
language plpgsql security definer set search_path = '' as
$$
begin
  perform app.require_perm(p_tenant, 'access.manage');
  return query
  select distinct on (coalesce(i.accepted_membership_id, i.membership_id))
    coalesce(i.accepted_membership_id, i.membership_id), i.email,
    case when i.accepted_at is null then i.expires_at end
  from app.invitations i
  where i.tenant_id = p_tenant
  order by coalesce(i.accepted_membership_id, i.membership_id), i.created_at desc;
end $$;

-- Convite por identificador continua valendo; sem pessoa, ele criaria um vínculo que ninguém pode aceitar.
create or replace function public.invite_member(p_tenant uuid, p_user uuid) returns uuid
language plpgsql security definer set search_path = '' as
$$
declare v public.memberships;
begin
  perform app.lock_tenant(p_tenant);
  perform app.require_perm(p_tenant, 'access.manage');
  if p_user is null then raise exception 'user required' using errcode = '22023'; end if;
  select * into v from public.memberships where tenant_id = p_tenant and user_id = p_user;
  if not found then
    insert into public.memberships (tenant_id, user_id, status) values (p_tenant, p_user, 'invited')
      returning * into v;
  elsif v.status = 'revoked' then
    update public.memberships set status = 'invited', valid_from = now(), valid_until = null
    where tenant_id = p_tenant and id = v.id;
  elsif v.status <> 'invited' then
    raise exception 'user is already a member' using errcode = '23505';
  end if;
  return v.id;
end $$;

revoke all on function public.create_invitation(uuid, text, uuid, uuid, int), public.invitation_preview(text),
  public.accept_invitation_link(text), public.invitation_directory(uuid) from public, anon;
grant execute on function public.create_invitation(uuid, text, uuid, uuid, int), public.invitation_preview(text),
  public.accept_invitation_link(text), public.invitation_directory(uuid) to authenticated;
