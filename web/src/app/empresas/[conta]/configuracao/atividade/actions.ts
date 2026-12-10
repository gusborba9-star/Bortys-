"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const path = (tenant: string) => `/empresas/${tenant}/configuracao/atividade`;

export async function applyActivityPreset(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const preset = form.get("preset");
  if (!isUuid(tenant) || typeof preset !== "string" || !/^[a-z][a-z0-9_]{1,39}$/.test(preset)) {
    redirect("/");
  }

  const { error } = await (await createClient()).rpc("apply_activity_preset", {
    p_tenant: tenant,
    p_preset_key: preset,
  });
  if (error?.code === "42501") redirect(`${path(tenant)}?aviso=negado`);
  if (error && ["22023", "23514", "23502"].includes(error.code)) redirect(`${path(tenant)}?aviso=invalido`);
  if (error) {
    await reportFailure("apply_activity_preset", error);
    redirect(`${path(tenant)}?aviso=falhou`);
  }

  revalidatePath(path(tenant));
  revalidatePath(`/empresas/${tenant}`);
  revalidatePath(`/empresas/${tenant}/catalogo`);
  revalidatePath(`/empresas/${tenant}/catalogo/campos`);
  redirect(`${path(tenant)}?aviso=aplicado`);
}
