"use server";

import { randomUUID } from "node:crypto";
import { requireUser } from "@/lib/auth/session";
import { QUOTE_STEPS, readLine, readPointer, readQuote, readSend, readStep, salesNoticeFor } from "@/lib/sales";
import { backTo, invalidTo } from "@/lib/sales-actions";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export async function createQuote(form: FormData): Promise<void> {
  await requireUser();
  const input = readQuote(form);
  if (!input) invalidTo(form, "orcamentos");
  const supabase = await createClient();
  const id = randomUUID();
  const { error } = await supabase
    .from("quotes")
    .insert({ tenant_id: input.tenant, unit_id: input.unit, id, customer_id: input.customer });
  if (error) await reportFailure("quotes_insert", error);
  if (error) backTo(input.tenant, "orcamentos", salesNoticeFor(error.code, error.message));
  backTo(input.tenant, "orcamentos", "salvo", id);
}

/** Linha do catálogo: descrição e preço vêm do catálogo no servidor, nunca do formulário. */
export async function addLine(form: FormData): Promise<void> {
  await requireUser();
  const input = readLine(form);
  if (!input) invalidTo(form, "orcamentos", "quote");
  const supabase = await createClient();
  let { description, price } = input;
  if (input.item) {
    const { data } = await supabase
      .from("catalog_items")
      .select("name,price_cents,active")
      .eq("tenant_id", input.tenant)
      .eq("id", input.item)
      .maybeSingle();
    const item = data as { name: string; price_cents: number | string; active: boolean } | null;
    if (!item || !item.active) backTo(input.tenant, "orcamentos", "semitem", input.quote);
    description = item!.name;
    price = Number(item!.price_cents);
  }
  const { error } = await supabase.from("quote_lines").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    id: randomUUID(),
    quote_id: input.quote,
    catalog_item_id: input.item,
    description,
    quantity: input.quantity,
    unit_price_cents: price,
  });
  if (error) await reportFailure("quote_lines_insert", error);
  backTo(input.tenant, "orcamentos", error ? salesNoticeFor(error.code, error.message) : "salvo", input.quote);
}

export async function removeLine(form: FormData): Promise<void> {
  await requireUser();
  const input = readPointer(form, "line");
  const quote = form.get("quote");
  if (!input || typeof quote !== "string") invalidTo(form, "orcamentos", "quote");
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("quote_lines")
    .delete()
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("quote_lines_delete", error);
  backTo(input.tenant, "orcamentos", error ? salesNoticeFor(error.code, error.message) : data?.length ? "salvo" : "negado", quote as string);
}

export async function sendQuote(form: FormData): Promise<void> {
  await requireUser();
  const input = readSend(form);
  if (!input) invalidTo(form, "orcamentos", "id");
  const supabase = await createClient();
  // aviso claro antes de tentar; o banco continua recusando orçamento sem linha
  const { data: existing } = await supabase
    .from("quote_lines")
    .select("id")
    .eq("tenant_id", input.tenant)
    .eq("quote_id", input.id)
    .limit(1);
  if (existing?.length === 0) backTo(input.tenant, "orcamentos", "semlinhas", input.id);
  const until = new Date(Date.now() + input.days * 86400000).toISOString();
  const { data, error } = await supabase
    .from("quotes")
    .update({ status: "sent", valid_until: until })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("quotes_send", error);
  backTo(input.tenant, "orcamentos", error ? salesNoticeFor(error.code, error.message) : data?.length ? "salvo" : "negado", input.id);
}

export async function moveQuote(form: FormData): Promise<void> {
  await requireUser();
  const input = readStep(form, QUOTE_STEPS);
  if (!input) invalidTo(form, "orcamentos", "id");
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("quotes")
    .update({ status: input.to })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("quotes_status", error);
  backTo(input.tenant, "orcamentos", error ? salesNoticeFor(error.code, error.message) : data?.length ? "salvo" : "negado", input.id);
}
