import "server-only";

import { cache } from "react";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import { createAnonymousClient } from "@/lib/supabase/anon";

export type PublicService = { name: string; duration_min: number | null; price_cents: number | null };
export type PublicProfile = {
  slug: string;
  display_name: string;
  tagline: string | null;
  about: string | null;
  phone: string | null;
  whatsapp: string | null;
  email: string | null;
  city: string | null;
  state: string | null;
  address_line: string | null;
  hours: string | null;
  policy: string | null;
  searchable: boolean;
  accent: string;
  services: PublicService[];
};

/** A página no ar, ou `null` para qualquer coisa que não esteja (não existe, rascunho, suspensa, sem o direito). Uma consulta por pedido: os metadados e a página dividem o resultado. */
export const publicProfile = cache(async (slug: string): Promise<PublicProfile | null> => {
  const { data, error } = await (await createAnonymousClient()).rpc("public_profile", { p_slug: slug });
  if (error) throw await readFailed("public_profile", error, "Não foi possível ler a página pública.");
  return (data as PublicProfile | null) ?? null;
});

export type ProfileDraft = Omit<PublicProfile, "services"> & {
  show_prices: boolean;
  published: boolean;
  published_at: string | null;
  updated_at: string;
  services: string[];
};

/** O cadastro para edição. `undefined`: sem permissão; `null`: ainda não existe. */
export async function myPublicProfile(tenant: string): Promise<ProfileDraft | null | undefined> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("my_public_profile", { p_tenant: tenant });
  if (error && error.code === "42501") return undefined;
  if (error) throw await readFailed("my_public_profile", error, "Não foi possível ler o perfil público.");
  return (data as ProfileDraft | null) ?? null;
}

export type CatalogService = { id: string; name: string; price_cents: number; active: boolean };

export async function catalogServices(tenant: string): Promise<CatalogService[]> {
  await requireUser();
  const { data, error } = await (await createClient())
    .from("catalog_items")
    .select("id,name,price_cents,active")
    .eq("tenant_id", tenant)
    .eq("kind", "service")
    .order("name")
    .limit(200);
  if (error) throw await readFailed("catalog_items", error, "Não foi possível ler os serviços.");
  return data as CatalogService[];
}
