"use server";

import { requireUser } from "@/lib/auth/session";
import { readMove, readStockItem, stockNoticeFor } from "@/lib/stock-finance";
import { backToUnit, invalidUnit } from "@/lib/stock-actions";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export async function createStockItem(form: FormData): Promise<void> {
  await requireUser();
  const input = readStockItem(form);
  if (!input) invalidUnit(form, "estoque");
  const supabase = await createClient();
  const { data: item } = await supabase
    .from("catalog_items")
    .select("kind,active")
    .eq("tenant_id", input.tenant)
    .eq("id", input.item)
    .maybeSingle();
  const found = item as { kind: string; active: boolean } | null;
  // estoque é de produto; serviço não tem saldo
  if (!found || found.kind !== "product" || !found.active) backToUnit(input.tenant, "estoque", input.unit, "invalido");
  const { error } = await supabase
    .from("stock_items")
    .insert({ tenant_id: input.tenant, unit_id: input.unit, catalog_item_id: input.item });
  if (error) await reportFailure("stock_items_insert", error);
  backToUnit(input.tenant, "estoque", input.unit, error ? stockNoticeFor(error.code, error.message) : "salvo");
}

/** A chave do formulário é a origem do movimento: enviar duas vezes o mesmo formulário não duplica. */
export async function addMove(form: FormData): Promise<void> {
  await requireUser();
  const input = readMove(form);
  if (!input) invalidUnit(form, "estoque");
  const supabase = await createClient();
  // aviso claro antes de tentar; o banco continua recusando saldo negativo
  if (input.delta < 0) {
    const { data } = await supabase
      .from("stock_items")
      .select("on_hand")
      .eq("tenant_id", input.tenant)
      .eq("unit_id", input.unit)
      .eq("id", input.stock)
      .maybeSingle();
    const have = data ? Number((data as { on_hand: number | string }).on_hand) : null;
    if (have !== null && have + input.delta < 0) backToUnit(input.tenant, "estoque", input.unit, "saldo");
  }
  const { error } = await supabase.from("stock_movements").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    stock_item_id: input.stock,
    delta: input.delta,
    reason: input.reason,
    source_type: "manual",
    source_id: input.key,
  });
  if (error) await reportFailure("stock_movements_insert", error);
  backToUnit(input.tenant, "estoque", input.unit, error ? stockNoticeFor(error.code, error.message) : "salvo");
}
