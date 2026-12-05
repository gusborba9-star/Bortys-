import "server-only";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { isUuid } from "@/lib/invitations";

/** Volta para a tela da unidade com o aviso, lendo tudo de novo. */
export function backToUnit(tenant: string, section: string, unit: string, notice: string): never {
  revalidatePath(`/empresas/${tenant}/${section}`);
  redirect(`/empresas/${tenant}/${section}?unidade=${unit}&aviso=${notice}`);
}

export function invalidUnit(form: FormData, section: string): never {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  if (!isUuid(tenant)) redirect("/");
  return backToUnit(tenant, section, isUuid(unit) ? unit : "", "invalido");
}
