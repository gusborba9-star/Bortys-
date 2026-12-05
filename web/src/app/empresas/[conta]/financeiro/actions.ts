"use server";

import { requireUser } from "@/lib/auth/session";
import { readEntry, readReceipt, readReversal, stockNoticeFor } from "@/lib/stock-finance";
import { backToUnit, invalidUnit } from "@/lib/stock-actions";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

/** Lançamento manual: a chave do formulário é a origem, então um duplo envio não duplica. */
export async function addEntry(form: FormData): Promise<void> {
  await requireUser();
  const input = readEntry(form);
  if (!input) invalidUnit(form, "financeiro");
  const supabase = await createClient();
  const { error } = await supabase.from("ledger_entries").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    direction: input.direction,
    amount_cents: input.cents,
    source_type: "manual",
    source_id: input.key,
  });
  if (error) await reportFailure("ledger_insert", error);
  backToUnit(input.tenant, "financeiro", input.unit, error ? stockNoticeFor(error.code, error.message) : "salvo");
}

/** Estorno: o espelho do lançamento original, ligado a ele; o banco confere valor e sentido. */
export async function reverseEntry(form: FormData): Promise<void> {
  await requireUser();
  const input = readReversal(form);
  if (!input) invalidUnit(form, "financeiro");
  const supabase = await createClient();
  const { data: original } = await supabase
    .from("ledger_entries")
    .select("direction,amount_cents,reverses_id")
    .eq("tenant_id", input.tenant)
    .eq("unit_id", input.unit)
    .eq("id", input.entry)
    .maybeSingle();
  const o = original as { direction: string; amount_cents: number | string; reverses_id: string | null } | null;
  if (!o || o.reverses_id) backToUnit(input.tenant, "financeiro", input.unit, "invalido");
  const { error } = await supabase.from("ledger_entries").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    direction: o!.direction === "in" ? "out" : "in",
    amount_cents: Number(o!.amount_cents),
    source_type: "reversal",
    source_id: input.entry,
    reverses_id: input.entry,
  });
  if (error) await reportFailure("ledger_reverse", error);
  backToUnit(input.tenant, "financeiro", input.unit, error ? stockNoticeFor(error.code, error.message) : "salvo");
}

/** Recebimento de ordem concluída: o valor é o do orçamento aprovado, lido no servidor. */
export async function receiveOrder(form: FormData): Promise<void> {
  await requireUser();
  const input = readReceipt(form);
  if (!input) invalidUnit(form, "financeiro");
  const supabase = await createClient();
  const { data: order } = await supabase
    .from("work_orders")
    .select("status,quote_id")
    .eq("tenant_id", input.tenant)
    .eq("unit_id", input.unit)
    .eq("id", input.order)
    .maybeSingle();
  const o = order as { status: string; quote_id: string | null } | null;
  if (!o || o.status !== "done") backToUnit(input.tenant, "financeiro", input.unit, "naoconcluida");
  if (!o!.quote_id) backToUnit(input.tenant, "financeiro", input.unit, "semvalor");
  const { data: quote } = await supabase
    .from("quotes")
    .select("total_cents,status")
    .eq("tenant_id", input.tenant)
    .eq("id", o!.quote_id!)
    .maybeSingle();
  const q = quote as { total_cents: number | string; status: string } | null;
  if (!q || q.status !== "approved" || Number(q.total_cents) < 1) backToUnit(input.tenant, "financeiro", input.unit, "semvalor");
  const { error } = await supabase.from("ledger_entries").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    direction: "in",
    amount_cents: Number(q!.total_cents),
    source_type: "work_order",
    source_id: input.order,
  });
  if (error) await reportFailure("ledger_receipt", error);
  backToUnit(input.tenant, "financeiro", input.unit, error ? stockNoticeFor(error.code, error.message) : "salvo");
}
