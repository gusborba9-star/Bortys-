-- Onda 2, etapa 5b: o app precisa saber se quem entrou é da equipe da Bortys, para pedir o segundo
-- fator. A função só conta o papel da própria pessoa; as operações da plataforma continuam exigindo o
-- segundo fator em cada chamada (`app.require_platform`).

create function public.my_platform_role() returns text
language sql stable security definer set search_path = '' as
$$ select s.role from public.platform_staff s where s.user_id = app.uid() and s.active $$;

revoke all on function public.my_platform_role() from public, anon;
grant execute on function public.my_platform_role() to authenticated;
