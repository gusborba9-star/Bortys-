"use server";

import { withRetry } from "@/lib/retry";
import { requireUser } from "@/lib/auth/session";
import { readCancel, readOpen, readPay, readReschedule, readReverse, receivableNoticeFor } from "@/lib/receivables";
import { reportFailure } from "@/lib/report";
import { backToUnit, invalidUnit } from "@/lib/stock-actions";
import { createClient } from "@/lib/supabase/server";

const SECTION = "financeiro/recebiveis";
const EXPECTED = ["42501", "22023", "23514", "23505"];

async function done(tenant: string, unit: string, name: string, error: { code: string; message: string } | null): Promise<never> {
  if (error && !EXPECTED.includes(error.code)) await reportFailure(name, error);
  return backToUnit(tenant, SECTION, unit, error ? receivableNoticeFor(error.code, error.message) : "salvo");
}

/**
 * Uma conta é um plano de 1 a 60 parcelas, cada uma com o seu vencimento; o banco divide o total e confere o orçamento.
 * Uma parcela só segue pela função do A1 (`open_receivable`), que continua valendo para quem já a usa.
 */
export async function openReceivable(form: FormData): Promise<void> {
  await requireUser();
  const input = readOpen(form);
  if (!input) invalidUnit(form, SECTION);
  const supabase = await createClient();
  const common = {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_source_type: input!.sourceType,
    p_source: input!.source,
    p_kind: input!.kind,
    p_title: input!.title,
    p_total: input!.cents,
    p_customer: input!.customer,
  };
  if (input!.dues.length === 1) {
    const { error } = await supabase.rpc("open_receivable", { ...common, p_due: input!.dues[0]! });
    return done(input!.tenant, input!.unit, "open_receivable", error);
  }
  const { error } = await supabase.rpc("open_receivable_plan", { ...common, p_dues: input!.dues });
  return done(input!.tenant, input!.unit, "open_receivable_plan", error);
}

/** A chave do formulário vale por baixa: um duplo envio devolve a mesma baixa em vez de somar duas. */
export async function receivePayment(form: FormData): Promise<void> {
  await requireUser();
  const input = readPay(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("receive_receivable", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_receivable: input!.receivable,
    p_amount: input!.cents,
    p_method: input!.method,
    p_received_on: input!.on,
    p_key: input!.key,
    p_note: input!.note,
  });
  return done(input!.tenant, input!.unit, "receive_receivable", error);
}

export async function reversePayment(form: FormData): Promise<void> {
  await requireUser();
  const input = readReverse(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await withRetry(async () => (await createClient()).rpc("reverse_receivable_payment", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_payment: input!.payment,
    p_key: input!.key,
  }));
  return done(input!.tenant, input!.unit, "reverse_receivable_payment", error);
}

export async function cancelReceivable(form: FormData): Promise<void> {
  await requireUser();
  const input = readCancel(form);
  if (!input) invalidUnit(form, SECTION);
  const supabase = await createClient();
  if (input!.plan) {
    const { error } = await supabase.rpc("cancel_receivable_plan", {
      p_tenant: input!.tenant,
      p_unit: input!.unit,
      p_plan: input!.plan,
      p_reason: input!.reason,
    });
    return done(input!.tenant, input!.unit, "cancel_receivable_plan", error);
  }
  const { error } = await supabase.rpc("cancel_receivable", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_receivable: input!.receivable,
    p_reason: input!.reason,
  });
  return done(input!.tenant, input!.unit, "cancel_receivable", error);
}

export async function rescheduleReceivable(form: FormData): Promise<void> {
  await requireUser();
  const input = readReschedule(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("reschedule_receivable", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_receivable: input!.receivable,
    p_due: input!.due,
    p_reason: input!.reason,
  });
  return done(input!.tenant, input!.unit, "reschedule_receivable", error);
}
