"use server";

import { requireUser } from "@/lib/auth/session";
import { paymentAttempts } from "@/lib/data/payments";
import {
  paymentsNoticeFor,
  readAccount,
  readAccountId,
  readAttempt,
  readAttemptId,
  readFiscalCancel,
  readFiscalRequest,
  readIssueResolution,
  readSimFiscal,
  readSimPayment,
  readSimSettlement,
} from "@/lib/payments-ui";
import { deliverSimulatedEvent, deliverSimulatedSettlement, processNow, simulatorAvailable } from "@/lib/payments/simulate";
import { reportFailure } from "@/lib/report";
import { backToUnit, invalidUnit } from "@/lib/stock-actions";
import { createClient } from "@/lib/supabase/server";

const SECTION = "financeiro/cobranca";
const EXPECTED = ["42501", "22023", "23514", "23505"];

async function done(tenant: string, unit: string, name: string, error: { code: string; message: string } | null): Promise<never> {
  if (error && !EXPECTED.includes(error.code)) await reportFailure(name, error);
  return backToUnit(tenant, SECTION, unit, error ? paymentsNoticeFor(error.code, error.message) : "salvo");
}

/** Só o simulador de teste: cadastra uma conta de mentira. Conta de provedor real não nasce por esta tela. */
export async function registerSimulatorAccount(form: FormData): Promise<void> {
  await requireUser();
  const input = readAccount(form);
  if (!input) invalidUnit(form, SECTION);
  const provider = input!.channel === "payments" ? "simulador" : "fiscal_sim";
  const { error } = await (await createClient()).rpc("register_provider_account", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_provider: provider,
    p_channel: input!.channel,
    p_mode: "simulator",
    p_secret_ref: "cofre/simulador", // gitleaks:allow referência ao cofre, não é segredo
    p_fingerprint: "0".repeat(16),
  });
  return done(input!.tenant, input!.unit, "register_provider_account", error);
}

export async function disableAccount(form: FormData): Promise<void> {
  await requireUser();
  const input = readAccountId(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("disable_provider_account", { p_tenant: input!.tenant, p_unit: input!.unit, p_account: input!.account });
  return done(input!.tenant, input!.unit, "disable_provider_account", error);
}

/** A chave do formulário vale por cobrança: um duplo envio devolve a mesma tentativa em vez de criar duas. */
export async function createAttempt(form: FormData): Promise<void> {
  await requireUser();
  const input = readAttempt(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("create_payment_attempt", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_receivable: input!.receivable,
    p_account: input!.account,
    p_method: input!.method,
    p_key: input!.key,
    p_amount: null,
    p_expires_at: null,
  });
  return done(input!.tenant, input!.unit, "create_payment_attempt", error);
}

export async function cancelAttempt(form: FormData): Promise<void> {
  await requireUser();
  const input = readAttemptId(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("cancel_payment_attempt", { p_tenant: input!.tenant, p_unit: input!.unit, p_attempt: input!.attempt });
  return done(input!.tenant, input!.unit, "cancel_payment_attempt", error);
}

export async function requestFiscal(form: FormData): Promise<void> {
  await requireUser();
  const input = readFiscalRequest(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("request_fiscal_document", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_receivable: input!.receivable,
    p_account: input!.account,
    p_kind: input!.kind,
    p_key: input!.key,
  });
  return done(input!.tenant, input!.unit, "request_fiscal_document", error);
}

export async function cancelFiscal(form: FormData): Promise<void> {
  await requireUser();
  const input = readFiscalCancel(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("request_fiscal_cancellation", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_document: input!.document,
    p_reason: input!.reason,
  });
  return done(input!.tenant, input!.unit, "request_fiscal_cancellation", error);
}

export async function resolveIssue(form: FormData): Promise<void> {
  await requireUser();
  const input = readIssueResolution(form);
  if (!input) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("resolve_reconciliation_issue", {
    p_tenant: input!.tenant,
    p_unit: input!.unit,
    p_issue: input!.issue,
    p_resolution: input!.resolution,
  });
  return done(input!.tenant, input!.unit, "resolve_reconciliation_issue", error);
}

/** Antes de qualquer efeito, o banco confere quem escreve no financeiro e que a conta é de simulador e está ativa. */
async function simulatorGate(tenant: string, unit: string, account: string): Promise<boolean> {
  if (!simulatorAvailable()) return false;
  const { error } = await (await createClient()).rpc("payments_simulator_gate", { p_tenant: tenant, p_unit: unit, p_account: account });
  if (error && !EXPECTED.includes(error.code)) await reportFailure("payments_simulator_gate", error);
  return !error;
}

export async function runSimulatorQueue(form: FormData): Promise<void> {
  await requireUser();
  const input = readAccountId(form);
  if (!input) invalidUnit(form, SECTION);
  if (!(await simulatorGate(input!.tenant, input!.unit, input!.account))) return backToUnit(input!.tenant, SECTION, input!.unit, "sem-simulador");
  await processNow();
  return backToUnit(input!.tenant, SECTION, input!.unit, "simulado");
}

export async function simulatePayment(form: FormData): Promise<void> {
  await requireUser();
  const input = readSimPayment(form);
  if (!input) invalidUnit(form, SECTION);
  const { tenant, unit, account, attempt, event, cents } = input!;
  if (!(await simulatorGate(tenant, unit, account))) return backToUnit(tenant, SECTION, unit, "sem-simulador");
  const row = (await paymentAttempts(tenant, unit))?.find((a) => a.id === attempt);
  if (!row) return backToUnit(tenant, SECTION, unit, "invalido");
  const external = `sim_${row.id}`;
  const amount = Number(row.amount_cents);
  const refundable = amount - Number(row.refunded_cents);
  const open = row.disputes.find((d) => d.status === "open");
  let type: string;
  let data: Record<string, string | number>;
  switch (event) {
    case "confirm": type = "payment.confirmed"; data = { attempt: external, amount_cents: amount, fee_cents: 0 }; break;
    case "confirm_fee": type = "payment.confirmed"; data = { attempt: external, amount_cents: amount, fee_cents: Math.floor(amount / 50) }; break;
    case "fail": type = "payment.failed"; data = { attempt: external }; break;
    case "expire": type = "payment.expired"; data = { attempt: external }; break;
    case "refund_partial": type = "refund.created"; data = { attempt: external, refund: `ref-${crypto.randomUUID()}`, amount_cents: cents ?? Math.max(1, Math.floor(refundable / 2)) }; break;
    case "refund_total": type = "refund.created"; data = { attempt: external, refund: `ref-${crypto.randomUUID()}`, amount_cents: refundable }; break;
    case "dispute_open": type = "dispute.opened"; data = { attempt: external, dispute: `dsp-${crypto.randomUUID()}`, amount_cents: amount }; break;
    case "dispute_won": case "dispute_lost":
      if (!open) return backToUnit(tenant, SECTION, unit, "invalido");
      type = event === "dispute_won" ? "dispute.won" : "dispute.lost";
      data = { attempt: external, dispute: open.external, amount_cents: Number(open.amount_cents) };
      break;
  }
  const ok = await deliverSimulatedEvent(account, { type, data });
  return backToUnit(tenant, SECTION, unit, ok ? "simulado" : "falha");
}

export async function simulateSettlement(form: FormData): Promise<void> {
  await requireUser();
  const input = readSimSettlement(form);
  if (!input) invalidUnit(form, SECTION);
  const { tenant, unit, account, attempt, event } = input!;
  if (!(await simulatorGate(tenant, unit, account))) return backToUnit(tenant, SECTION, unit, "sem-simulador");
  const row = (await paymentAttempts(tenant, unit))?.find((a) => a.id === attempt);
  if (!row || row.status !== "confirmed") return backToUnit(tenant, SECTION, unit, "invalido");
  const fee = Number(row.fee_cents) + (event === "fee_differs" ? 1 : 0);
  const ok = await deliverSimulatedSettlement(account, { attempt: `sim_${row.id}`, amount_cents: Number(row.amount_cents), fee_cents: fee });
  return backToUnit(tenant, SECTION, unit, ok ? "simulado" : "falha");
}

export async function simulateFiscal(form: FormData): Promise<void> {
  await requireUser();
  const input = readSimFiscal(form);
  if (!input) invalidUnit(form, SECTION);
  const { tenant, unit, account, document, event } = input!;
  if (!(await simulatorGate(tenant, unit, account))) return backToUnit(tenant, SECTION, unit, "sem-simulador");
  const external = `simdoc_${document}`;
  const digits = () => Array.from({ length: 44 }, () => Math.floor(Math.random() * 10)).join("");
  const spec: { type: string; data: Record<string, string | number> } =
    event === "authorize"
      ? { type: "fiscal.authorized", data: { document: external, number: String(Date.now()).slice(-8), series: "1", access_key: digits() } }
      : event === "reject"
        ? { type: "fiscal.rejected", data: { document: external, code: "SIM-001", message: "Rejeição simulada pelo provedor de teste" } }
        : { type: "fiscal.cancelled", data: { document: external } };
  const ok = await deliverSimulatedEvent(account, spec);
  return backToUnit(tenant, SECTION, unit, ok ? "simulado" : "falha");
}
