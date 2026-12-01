"use server";

import { randomUUID } from "node:crypto";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { looksLikeOwner, readRole, roleNoticeFor, sameName } from "@/lib/roles";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export async function saveRole(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) redirect("/");
  const page = `/empresas/${tenant}/acessos/papeis`;
  const request = readRole(form);
  if (!request) redirect(`${page}?aviso=invalido`);
  const supabase = await createClient();
  const existing = await supabase.from("roles").select("id,key,name").eq("tenant_id", tenant).limit(500);
  if (existing.error) {
    await reportFailure("roles", existing.error);
    redirect(`${page}?aviso=falha`);
  }
  const roles = existing.data as { id: string; key: string; name: string }[];
  const edited = roles.find((role) => role.id === request.role);
  if (request.role !== null && !edited) redirect(`${page}?aviso=invalido`);
  const taken = roles.some((role) => role.id !== request.role && sameName(role.name, request.name));
  if (taken || looksLikeOwner(request.name)) {
    redirect(`${page}?aviso=nome`);
  }
  // a função do banco atualiza o papel que tiver esta chave: a de um papel novo é sorteada aqui, nunca lida
  // do formulário, para "criar" jamais sobrescrever outro
  const { error } = await supabase.rpc("save_role", {
    p_tenant: tenant,
    p_key: edited?.key ?? `r_${randomUUID().replaceAll("-", "")}`,
    p_name: request.name,
    p_permissions: request.permissions,
  });
  if (error) await reportFailure("save_role", error);
  redirect(`${page}?aviso=${error ? roleNoticeFor(error.code) : "salvo"}`);
}
