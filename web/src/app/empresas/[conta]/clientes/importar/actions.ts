"use server";

import { revalidatePath } from "next/cache";
import { requireUser } from "@/lib/auth/session";
import { CHUNK, MATCH_CHUNK } from "@/lib/import";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

type Row = { name: string; phone: string; email: string; code?: string };
export type Step<T = object> = ({ ok: true } & T) | { ok: false; reason: "negado" | "invalido" | "falha" };

const bad = (code?: string): { ok: false; reason: "negado" | "invalido" | "falha" } => ({
  ok: false,
  reason: code === "42501" ? "negado" : code === "22023" || code === "23514" || code === "23502" ? "invalido" : "falha",
});

/** Os dados chegam do navegador: aqui só se confere o formato; quem decide é o banco. */
function rowsOf(value: unknown, max: number): Row[] | null {
  if (!Array.isArray(value) || value.length === 0 || value.length > max) return null;
  const rows: Row[] = [];
  for (const item of value) {
    if (!item || typeof item !== "object") return null;
    const { name, phone, email, code } = item as Record<string, unknown>;
    if (typeof name !== "string" || typeof phone !== "string" || typeof email !== "string") return null;
    if (code !== undefined && (typeof code !== "string" || code.length > 120)) return null;
    if (name.length > 200 || phone.length > 40 || email.length > 254) return null;
    rows.push(code ? { name, phone, email, code } : { name, phone, email });
  }
  return rows;
}

/** Sistema de origem: texto curto opcional. */
const systemOk = (value: unknown): value is string | null | undefined =>
  value === null || value === undefined || (typeof value === "string" && value.length <= 80);

/** Quais linhas já existem entre os clientes que a pessoa enxerga. */
export async function checkRows(tenant: string, value: unknown, system: unknown = null): Promise<Step<{ matches: { ord: number; name: string; by: string }[] }>> {
  await requireUser();
  const rows = rowsOf(value, MATCH_CHUNK);
  if (!isUuid(tenant) || !rows || !systemOk(system)) return { ok: false, reason: "invalido" };
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_match", { p_tenant: tenant, p_rows: rows, p_source: system ?? null });
  if (error) {
    await reportFailure("customer_match", error);
    return bad(error.code);
  }
  return {
    ok: true,
    matches: (data as { ord: number; customer_name: string; matched_by: string }[]).map((m) => ({
      ord: m.ord,
      name: m.customer_name,
      by: m.matched_by,
    })),
  };
}

export async function startImport(tenant: string, source: unknown, total: unknown, system: unknown = null): Promise<Step<{ id: string }>> {
  await requireUser();
  if (!isUuid(tenant) || typeof source !== "string" || !source.trim() || typeof total !== "number" || !Number.isInteger(total) || !systemOk(system)) {
    return { ok: false, reason: "invalido" };
  }
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("start_customer_import", {
    p_tenant: tenant,
    p_source: source.slice(0, 200),
    p_total: total,
    p_source_system: system?.trim() ? system.trim() : null,
  });
  if (error) {
    await reportFailure("start_customer_import", error);
    return bad(error.code);
  }
  return { ok: true, id: data as string };
}

export async function importChunk(
  tenant: string,
  importId: string,
  entity: string,
  value: unknown,
  fill: unknown = false,
): Promise<Step<{ created: number; skipped: number; filled: number }>> {
  await requireUser();
  const rows = rowsOf(value, CHUNK);
  if (!isUuid(tenant) || !isUuid(importId) || !isUuid(entity) || !rows || typeof fill !== "boolean") return { ok: false, reason: "invalido" };
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("import_customers", {
    p_tenant: tenant,
    p_import: importId,
    p_entity: entity,
    p_rows: rows,
    p_fill: fill,
  });
  if (error) {
    await reportFailure("import_customers", error);
    return bad(error.code);
  }
  const [result] = data as { created: number; skipped: number; filled: number }[];
  return { ok: true, created: Number(result?.created ?? 0), skipped: Number(result?.skipped ?? 0), filled: Number(result?.filled ?? 0) };
}

export async function finishImport(tenant: string, importId: string, skipped: unknown): Promise<Step> {
  await requireUser();
  if (!isUuid(tenant) || !isUuid(importId) || typeof skipped !== "number" || !Number.isInteger(skipped) || skipped < 0) {
    return { ok: false, reason: "invalido" };
  }
  const supabase = await createClient();
  const { error } = await supabase.rpc("finish_customer_import", { p_tenant: tenant, p_import: importId, p_skipped: skipped });
  if (error) {
    await reportFailure("finish_customer_import", error);
    return bad(error.code);
  }
  revalidatePath(`/empresas/${tenant}/clientes`);
  revalidatePath(`/empresas/${tenant}/clientes/importar`);
  return { ok: true };
}

export async function undoImport(tenant: string, importId: string): Promise<Step<{ removed: number; kept: number }>> {
  await requireUser();
  if (!isUuid(tenant) || !isUuid(importId)) return { ok: false, reason: "invalido" };
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("undo_customer_import", { p_tenant: tenant, p_import: importId });
  if (error) {
    await reportFailure("undo_customer_import", error);
    return bad(error.code);
  }
  revalidatePath(`/empresas/${tenant}/clientes`);
  revalidatePath(`/empresas/${tenant}/clientes/importar`);
  const [result] = data as { removed: number; kept: number }[];
  return { ok: true, removed: Number(result?.removed ?? 0), kept: Number(result?.kept ?? 0) };
}
