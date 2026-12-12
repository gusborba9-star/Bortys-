"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { withRetry } from "@/lib/retry";
import { requireUser } from "@/lib/auth/session";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import { isUuid } from "@/lib/invitations";
import { readApply, readCancel, readConsume, readCreate, readPolicy, readRefund, readSell, readUndo, readUndoRefund, walletNoticeFor } from "@/lib/wallet";

const SECTION = "financeiro/carteira";
const EXPECTED = ["42501", "22023", "23514", "23505"];

function back(tenant: string, unit: string, customer: string, notice: string): never {
  revalidatePath(`/empresas/${tenant}/${SECTION}`);
  redirect(`/empresas/${tenant}/${SECTION}?unidade=${unit}&cliente=${customer}&aviso=${notice}`);
}
async function done(
  base: { tenant: string; unit: string; customer: string },
  name: string,
  error: { code: string; message: string } | null,
): Promise<never> {
  if (error && !EXPECTED.includes(error.code)) await reportFailure(name, error);
  return back(base.tenant, base.unit, base.customer, error ? walletNoticeFor(error.code, error.message) : "salvo");
}
function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) redirect("/");
  const unit = form.get("unit");
  const customer = form.get("customer");
  return back(tenant, isUuid(unit) ? unit : "", isUuid(customer) ? customer : "", "invalido");
}

/** Cortesia, crédito de estorno, vale ou pacote lançado pela equipe, sempre com motivo; a chave do formulário evita lançar duas vezes. */
export async function createInstrument(form: FormData): Promise<void> {
  await requireUser();
  const i = readCreate(form);
  if (!i) return invalid(form);
  const { error } = await (await createClient()).rpc("create_wallet_instrument", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_customer: i.customer,
    p_kind: i.kind,
    p_title: i.title,
    p_amount: i.amount,
    p_origin: "courtesy",
    p_key: i.key,
    p_receivable: null,
    p_valid_until: i.validUntil,
    p_restricted_to: i.restrictedTo,
    p_catalog_item: i.catalogItem,
    p_source_type: null,
    p_source: null,
    p_reason: i.reason,
  });
  return done(i, "create_wallet_instrument", error);
}

export async function applyToReceivable(form: FormData): Promise<void> {
  await requireUser();
  const i = readApply(form);
  if (!i) return invalid(form);
  const { error } = await withRetry(async () => (await createClient()).rpc("apply_wallet_to_receivable", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_instrument: i.instrument,
    p_receivable: i.receivable,
    p_amount: i.amount,
    p_key: i.key,
  }));
  return done(i, "apply_wallet_to_receivable", error);
}

export async function consumeUnits(form: FormData): Promise<void> {
  await requireUser();
  const i = readConsume(form);
  if (!i) return invalid(form);
  const { error } = await (await createClient()).rpc("wallet_consume", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_instrument: i.instrument,
    p_amount: i.units,
    p_hold: null,
    p_key: i.key,
  });
  return done(i, "wallet_consume", error);
}

/** Desfaz uma baixa feita pela carteira ou um uso de pacote; nada é apagado, o estorno entra no livro com o motivo. */
export async function undoMovement(form: FormData): Promise<void> {
  await requireUser();
  const i = readUndo(form);
  if (!i) return invalid(form);
  const supabase = await createClient();
  if (i.payment) {
    const { error } = await withRetry(() => supabase.rpc("reverse_wallet_application", {
      p_tenant: i.tenant,
      p_unit: i.unit,
      p_payment: i.payment,
      p_reason: i.reason,
      p_key: i.key,
    }));
    return done(i, "reverse_wallet_application", error);
  }
  const { error } = await supabase.rpc("wallet_reverse", { p_tenant: i.tenant, p_unit: i.unit, p_entry: i.entry, p_reason: i.reason, p_key: i.key });
  return done(i, "wallet_reverse", error);
}

export async function cancelInstrument(form: FormData): Promise<void> {
  await requireUser();
  const i = readCancel(form);
  if (!i) return invalid(form);
  const { error } = await (await createClient()).rpc("cancel_wallet_instrument", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_instrument: i.instrument,
    p_reason: i.reason,
  });
  return done(i, "cancel_wallet_instrument", error);
}

/** Venda de crédito ou pacote pela cobrança: abre a cobrança e o instrumento juntos; o pagamento da cobrança libera o saldo. */
export async function sellInstrument(form: FormData): Promise<void> {
  await requireUser();
  const i = readSell(form);
  if (!i) return invalid(form);
  const { error } = await (await createClient()).rpc("sell_wallet_instrument", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_customer: i.customer,
    p_kind: i.kind,
    p_title: i.title,
    p_amount: i.amount,
    p_total: i.total,
    p_due: i.due,
    p_catalog_item: i.catalogItem,
    p_valid_until: i.validUntil,
    p_unit_only: i.unitOnly,
    p_key: i.key,
  });
  return done(i, "sell_wallet_instrument", error);
}

/** Devolução em dinheiro: só por quem pode estornar, com motivo, ligada à baixa da compra e com saída própria no caixa. */
export async function refundInstrument(form: FormData): Promise<void> {
  await requireUser();
  const i = readRefund(form);
  if (!i) return invalid(form);
  const { error } = await withRetry(async () => (await createClient()).rpc("refund_wallet_instrument", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_instrument: i.instrument,
    p_amount: i.amount,
    p_cents: i.cents,
    p_payment: i.payment,
    p_reason: i.reason,
    p_key: i.key,
  }));
  return done(i, "refund_wallet_instrument", error);
}

export async function undoRefund(form: FormData): Promise<void> {
  await requireUser();
  const i = readUndoRefund(form);
  if (!i) return invalid(form);
  const { error } = await withRetry(async () => (await createClient()).rpc("reverse_wallet_refund", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_entry: i.entry,
    p_reason: i.reason,
    p_key: i.key,
  }));
  return done(i, "reverse_wallet_refund", error);
}

export async function savePolicy(form: FormData): Promise<void> {
  await requireUser();
  const i = readPolicy(form);
  if (!i) return invalid(form);
  const { error } = await (await createClient()).rpc("set_wallet_policy", {
    p_tenant: i.tenant,
    p_unit: i.unit,
    p_catalog_item: i.catalogItem,
    p_notice_hours: i.notice,
    p_late: i.late,
    p_no_show: i.noShow,
    p_share_units: i.share,
  });
  return done({ tenant: i.tenant, unit: i.unit, customer: "" }, "set_wallet_policy", error);
}

/** Tira do livro os saldos vencidos da unidade (a rotina diária faz o mesmo; o saldo vencido nunca é usado de qualquer forma). */
export async function expireNow(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  if (!isUuid(tenant) || !isUuid(unit)) return invalid(form);
  const { error } = await (await createClient()).rpc("expire_wallet_instruments", { p_tenant: tenant, p_unit: unit });
  return done({ tenant, unit, customer: "" }, "expire_wallet_instruments", error);
}
