"use server";

import { requireUser } from "@/lib/auth/session";
import { readCancel, readOpen, readPay, readReverse, receivableNoticeFor } from "@/lib/receivables";
import { reportFailure } from "@/lib/report";
import { backToUnit, invalidUnit } from "@/lib/stock-actions";
import { createClient } from "@/lib/supabase/server";

const SECTION = "financeiro/recebiveis";
const EXPECTED = ["42501", "22023", "23514", "23505"];

async function done(tenant: string, unit: string, name: string, error: { code: string; message: string } | null): Promise<never> {
  if (error && !EXPECTED.includes(error.code)) await reportFailure(name, error);
  return backToUnit(tenant, SECTION, unit, error ? receivableNoticeFor(error.code, error.message) : "salvo");
}

export async function openReceivable(form: FormData): Promise<void> {
  await requireUser();
  const input = readOpen(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("open_receivable", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_source_type: input!.sourceType,
    p_source: input!.source,
    p_kind: input!.kind,
    p_title: input!.title,
    p_total: input!.cents,
    p_due: input!.due,
  });
  return done(input!.tenant, input!.unit, "open_receivable", error);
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
  const { error } = await (await createClient()).rpc("reverse_receivable_payment", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_payment: input!.payment,
    p_key: input!.key,
  });
  return done(input!.tenant, input!.unit, "reverse_receivable_payment", error);
}

export async function cancelReceivable(form: FormData): Promise<void> {
  await requireUser();
  const input = readCancel(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("cancel_receivable", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_receivable: input!.receivable,
  });
  return done(input!.tenant, input!.unit, "cancel_receivable", error);
}
