"use server";

import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { moduleNoticeFor, readToggle } from "@/lib/modules";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export async function toggleModule(form: FormData): Promise<void> {
  await requireUser();
  const request = readToggle(form);
  if (!request) redirect("/");
  const page = `/empresas/${request.tenant}/modulos`;
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_tenant_module", {
    p_tenant: request.tenant,
    p_module: request.module,
    p_enabled: request.enabled,
  });
  if (error) await reportFailure("set_tenant_module", error);
  // para quem administra, um módulo que deixou de ser oferecido é um pedido que não vale mais
  redirect(`${page}?aviso=${error ? moduleNoticeFor(error.code) : "salvo"}`);
}
