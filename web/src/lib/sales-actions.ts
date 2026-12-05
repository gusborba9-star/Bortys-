import "server-only";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { isUuid } from "@/lib/invitations";

/** Volta para a tela com o aviso; lê de novo a lista e, quando há, o registro. */
export function backTo(tenant: string, section: string, notice: string, record?: string): never {
  const base = `/empresas/${tenant}/${section}`;
  revalidatePath(base);
  if (record) revalidatePath(`${base}/${record}`);
  redirect(`${record ? `${base}/${record}` : base}?aviso=${notice}`);
}

/** Dado que não passa na leitura volta com aviso, sem chegar ao banco. */
export function invalidTo(form: FormData, section: string, recordField?: string): never {
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) redirect("/");
  const record = recordField ? form.get(recordField) : null;
  return backTo(tenant, section, "invalido", isUuid(record) ? record : undefined);
}
