"use server";

import { randomUUID } from "node:crypto";
import { requireUser } from "@/lib/auth/session";
import { ORDER_STEPS, readOrder, readStep, salesNoticeFor } from "@/lib/sales";
import { backTo, invalidTo } from "@/lib/sales-actions";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export async function createOrder(form: FormData): Promise<void> {
  await requireUser();
  const input = readOrder(form);
  if (!input) invalidTo(form, "ordens");
  const supabase = await createClient();
  const { error } = await supabase.from("work_orders").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    id: randomUUID(),
    customer_id: input.customer,
    quote_id: input.quote,
  });
  if (error) await reportFailure("orders_insert", error);
  backTo(input.tenant, "ordens", error ? salesNoticeFor(error.code, error.message) : "salvo");
}

export async function moveOrder(form: FormData): Promise<void> {
  await requireUser();
  const input = readStep(form, ORDER_STEPS);
  if (!input) invalidTo(form, "ordens");
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("work_orders")
    .update({ status: input.to })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("orders_status", error);
  backTo(input.tenant, "ordens", error ? salesNoticeFor(error.code, error.message) : data?.length ? "salvo" : "negado");
}
