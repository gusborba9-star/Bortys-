"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { readProfile, readPublish, readServices } from "@/lib/profile";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const page = (tenant: string) => `/empresas/${tenant}/perfil-publico`;

function back(tenant: string, notice: string): never {
  revalidatePath(page(tenant));
  redirect(`${page(tenant)}?aviso=${notice}`);
}
function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  return redirect(isUuid(tenant) ? `${page(tenant)}?aviso=invalido` : "/");
}
/** Recusa esperada do banco não é falha do sistema; o endereço repetido é conflito de nome. */
const expected = (code: string | undefined) => ["42501", "22023", "23514", "23505", "0A000"].includes(code ?? "");
const noticeFor = (code: string | undefined) =>
  code === "23505" ? "endereco_em_uso" : code === "0A000" ? "sem_recurso" : code === "42501" ? "sem_permissao" : "invalido";

export async function saveProfile(form: FormData): Promise<void> {
  await requireUser();
  const input = readProfile(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("save_public_profile", {
    p_tenant: input.tenant, p_slug: input.slug, p_display_name: input.name, p_tagline: input.tagline, p_about: input.about,
    p_phone: input.phone, p_whatsapp: input.whatsapp, p_email: input.email, p_city: input.city, p_state: input.state,
    p_address: input.address, p_hours: input.hours, p_policy: input.policy, p_show_prices: input.showPrices,
    p_searchable: input.searchable, p_accent: input.accent,
  });
  if (error && !expected(error.code)) await reportFailure("save_public_profile", error);
  back(input.tenant, error ? noticeFor(error.code) : "salvo");
}

export async function saveServices(form: FormData): Promise<void> {
  await requireUser();
  const input = readServices(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("set_public_services", { p_tenant: input.tenant, p_items: input.items });
  if (error && !expected(error.code)) await reportFailure("set_public_services", error);
  back(input.tenant, error ? noticeFor(error.code) : "servicos");
}

export async function setPublished(form: FormData): Promise<void> {
  await requireUser();
  const input = readPublish(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("publish_public_profile", { p_tenant: input.tenant, p_published: input.published });
  if (error && !expected(error.code)) await reportFailure("publish_public_profile", error);
  back(input.tenant, error ? noticeFor(error.code) : input.published ? "no_ar" : "fora_do_ar");
}
