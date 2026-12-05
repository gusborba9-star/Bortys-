"use server";

import { randomUUID } from "node:crypto";
import { requireUser } from "@/lib/auth/session";
import { REQUEST_STEPS, readQuote, readRequest, readStep, salesNoticeFor } from "@/lib/sales";
import { backTo, invalidTo } from "@/lib/sales-actions";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export async function createRequest(form: FormData): Promise<void> {
  await requireUser();
  const input = readRequest(form);
  if (!input) invalidTo(form, "solicitacoes");
  const supabase = await createClient();
  const { error } = await supabase.from("service_requests").insert({
    tenant_id: input.tenant,
    unit_id: input.unit,
    id: randomUUID(),
    customer_id: input.customer,
    summary: input.summary,
  });
  if (error) await reportFailure("requests_insert", error);
  backTo(input.tenant, "solicitacoes", error ? salesNoticeFor(error.code, error.message) : "salvo");
}

/** Triar e cancelar mudam só a situação. */
export async function moveRequest(form: FormData): Promise<void> {
  await requireUser();
  const input = readStep(form, REQUEST_STEPS);
  if (!input || input.to === "converted") invalidTo(form, "solicitacoes");
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("service_requests")
    .update({ status: input.to })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("requests_status", error);
  backTo(input.tenant, "solicitacoes", error ? salesNoticeFor(error.code, error.message) : data?.length ? "salvo" : "negado");
}

/** Gerar orçamento: cria o rascunho ligado à solicitação e só então marca a solicitação como convertida. */
export async function convertRequest(form: FormData): Promise<void> {
  await requireUser();
  const base = readQuote(form);
  const id = form.get("id");
  if (!base || typeof id !== "string") invalidTo(form, "solicitacoes");
  const supabase = await createClient();
  const quoteId = randomUUID();
  const { error } = await supabase
    .from("quotes")
    .insert({ tenant_id: base.tenant, unit_id: base.unit, id: quoteId, customer_id: base.customer, request_id: id });
  if (error) {
    await reportFailure("requests_quote", error);
    backTo(base.tenant, "solicitacoes", salesNoticeFor(error.code, error.message));
  }
  const { error: moved } = await supabase
    .from("service_requests")
    .update({ status: "converted" })
    .eq("tenant_id", base.tenant)
    .eq("id", id);
  if (moved) await reportFailure("requests_convert", moved);
  backTo(base.tenant, "orcamentos", moved ? salesNoticeFor(moved.code, moved.message) : "salvo", quoteId);
}
