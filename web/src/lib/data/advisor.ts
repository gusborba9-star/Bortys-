import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type AdvisorRow = {
  tenant: string;
  company: string;
  /** quando o acesso desta pessoa vence; nulo = sem prazo */
  until: string | null;
  currency: string | null;
  inCents: number;
  outCents: number;
  entries: number;
  lastAt: string | null;
};

type Raw = {
  tenant_id: string;
  company: string;
  access_until: string | null;
  currency: string | null;
  in_cents: number | string;
  out_cents: number | string;
  entries: number | string;
  last_entry_at: string | null;
}[];

export const ADVISOR_DAYS = [7, 30, 90, 365] as const;

/** Empresas em que a pessoa lê o financeiro e o movimento de cada uma. Quem decide o que entra é o banco. */
export async function advisorCompanies(days: number): Promise<AdvisorRow[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("advisor_companies", { p_days: days });
  if (error) throw await readFailed("advisor_companies", error, "Não foi possível ler as empresas.");
  return (data as Raw).map((row) => ({
    tenant: row.tenant_id,
    company: row.company,
    until: row.access_until,
    currency: row.currency,
    inCents: Number(row.in_cents),
    outCents: Number(row.out_cents),
    entries: Number(row.entries),
    lastAt: row.last_entry_at,
  }));
}
