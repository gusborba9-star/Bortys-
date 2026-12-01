-- Onda 2, etapa 7c: idioma e tema de cada pessoa (Blueprint §43.5 e §43.6).
--
-- A escolha é da pessoa, não da empresa: vale em todas as contas dela. Nenhum papel de cliente
-- alcança a tabela; as duas funções respondem só pela própria identidade, que vem da sessão.
-- Os valores aceitos são os mesmos do app (`web/src/lib/preferences.ts`).

create table public.user_preferences (
  user_id    uuid primary key,
  locale     text not null check (locale in ('pt-BR', 'en')),
  theme      text not null check (theme in ('system', 'light', 'dark')),
  updated_at timestamptz not null default now()
);

alter table public.user_preferences enable row level security;
revoke all on public.user_preferences from public, anon, authenticated, service_role;

-- Nenhuma linha para quem nunca escolheu: o app usa o padrão.
create function public.my_preferences() returns table (locale text, theme text)
language sql stable security definer set search_path = '' as
$$ select p.locale, p.theme from public.user_preferences p where p.user_id = app.uid() $$;

create function public.set_my_preferences(p_locale text, p_theme text) returns void
language plpgsql security definer set search_path = '' as
$$
declare v_user uuid := app.uid();
begin
  if v_user is null then raise exception 'sign in first' using errcode = '42501'; end if;
  if p_locale is null or p_theme is null then
    raise exception 'choose a language and a theme' using errcode = '22023';
  end if;
  insert into public.user_preferences as p (user_id, locale, theme) values (v_user, p_locale, p_theme)
  on conflict (user_id) do update set locale = excluded.locale, theme = excluded.theme, updated_at = now()
    where (p.locale, p.theme) is distinct from (excluded.locale, excluded.theme);
end $$;

revoke all on function public.my_preferences(), public.set_my_preferences(text, text) from public, anon;
grant execute on function public.my_preferences(), public.set_my_preferences(text, text) to authenticated;

-- O dono da conta aparece traduzido na tela. Nenhum outro papel pode se passar por ele em idioma
-- algum, nem criado por quem fala direto com a API. Espaços e caracteres invisíveis não contam.
-- risco: restrição nova em public.roles; falha se já houver papel com esse nome (não há conta no banco);
-- desfazer com `alter table public.roles drop constraint roles_owner_name_reserved`.
alter table public.roles add constraint roles_owner_name_reserved check (
  is_owner or translate(lower(regexp_replace(normalize(name, NFKC),
    '[\s\u00ad\u200b-\u200f\u2028-\u202f\u2060-\u2064\ufeff]', '', 'g')), 'Áá', 'aa')
    not in ('owner', 'proprietario'));
