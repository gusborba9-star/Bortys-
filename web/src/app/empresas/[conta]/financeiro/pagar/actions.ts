"use server";

import { requireUser } from "@/lib/auth/session";
import { purchasingNoticeFor, readBill, readManualPayable, readPay, readReason, readReversePay } from "@/lib/purchasing";
import { reportFailure } from "@/lib/report";
import { backToUnit, invalidUnit } from "@/lib/stock-actions";
import { createClient } from "@/lib/supabase/server";

const SECTION = "financeiro/pagar";
const EXPECTED = ["42501", "22023", "23514", "23505"];

async function done(tenant: string, unit: string, name: string, error: { code: string; message: string } | null): Promise<never> {
  if (error && !EXPECTED.includes(error.code)) await reportFailure(name, error);
  return backToUnit(tenant, SECTION, unit, error ? purchasingNoticeFor(error.code, error.message) : "salvo");
}

export async function billReceipt(form: FormData): Promise<void> {
  await requireUser();
  const i = readBill(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("bill_purchase_receipt", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_receipt: i!.receipt, p_installments: i!.installments, p_first_due: i!.first,
  });
  return done(i!.tenant, i!.unit, "bill_purchase_receipt", error);
}

export async function openManualPayable(form: FormData): Promise<void> {
  await requireUser();
  const i = readManualPayable(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("open_payable", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_supplier: i!.supplier, p_title: i!.title, p_total: i!.cents, p_due: i!.due,
  });
  return done(i!.tenant, i!.unit, "open_payable", error);
}

/** A chave do formulário vale por pagamento: um duplo envio devolve o mesmo pagamento em vez de somar dois. */
export async function payPayable(form: FormData): Promise<void> {
  await requireUser();
  const i = readPay(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("pay_payable", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_payable: i!.payable, p_amount: i!.cents, p_method: i!.method, p_paid_on: i!.on, p_key: i!.key, p_note: i!.note,
  });
  return done(i!.tenant, i!.unit, "pay_payable", error);
}

export async function reversePayablePayment(form: FormData): Promise<void> {
  await requireUser();
  const i = readReversePay(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("reverse_payable_payment", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_payment: i!.payment, p_key: i!.key, p_note: null,
  });
  return done(i!.tenant, i!.unit, "reverse_payable_payment", error);
}

export async function cancelPayable(form: FormData): Promise<void> {
  await requireUser();
  const i = readReason(form, "payable");
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("cancel_payable", { p_tenant: i!.tenant, p_unit: i!.unit, p_payable: i!.id, p_reason: i!.reason });
  return done(i!.tenant, i!.unit, "cancel_payable", error);
}
