import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

/** Papel na equipe da Bortys, dito pelo banco. `null` para todo o resto. */
export async function platformRole(): Promise<string | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_platform_role");
  if (error) throw await readFailed("my_platform_role", error, "Não foi possível conferir o seu acesso.");
  return (data as string | null) || null;
}

export type SecondFactor = {
  /** fator já ativado, se houver */
  active: string | null;
  /** cadastros começados e não confirmados */
  unfinished: string[];
  /** esta sessão já passou pelo segundo fator */
  confirmed: boolean;
};

export async function secondFactor(): Promise<SecondFactor> {
  await requireUser();
  const supabase = await createClient();
  const [factors, claims] = await Promise.all([supabase.auth.mfa.listFactors(), supabase.auth.getClaims()]);
  if (factors.error || claims.error) {
    throw await readFailed("second_factor", (factors.error ?? claims.error)!, "Não foi possível conferir o segundo fator.");
  }
  const totp = factors.data.all.filter((factor) => factor.factor_type === "totp");
  return {
    active: totp.find((factor) => factor.status === "verified")?.id ?? null,
    unfinished: totp.filter((factor) => factor.status !== "verified").map((factor) => factor.id),
    confirmed: claims.data?.claims.aal === "aal2",
  };
}
