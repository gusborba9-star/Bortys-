"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import {
  acceptanceUrl, closingNoticeFor, readAssisted, readPolicy, readShareHow, readTerms, safeOrigin,
} from "@/lib/closing";
import { readEmailEnv } from "@/lib/env";
import { parseMoney } from "@/lib/operations";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { backTo } from "@/lib/sales-actions";
import { createClient } from "@/lib/supabase/server";

/** Lê o par empresa/unidade/orçamento (e o que mais a ação precisa) do formulário; qualquer coisa fora do formato volta sem ir ao banco. */
function readQuoteRef(form: FormData) {
  const tenant = form.get("tenant"), unit = form.get("unit"), quote = form.get("quote");
  return isUuid(tenant) && isUuid(unit) && isUuid(quote) ? { tenant, unit, quote } : null;
}
const bad = (form: FormData): never => {
  const tenant = form.get("tenant"), quote = form.get("quote");
  if (!isUuid(tenant)) return redirect("/");
  return backTo(tenant, "orcamentos", "invalido", isUuid(quote) ? quote : undefined);
};
const badSettings = (form: FormData): never => {
  const tenant = form.get("tenant");
  return isUuid(tenant) ? backTo(tenant, "orcamentos/fechamentos", "invalido") : redirect("/");
};
const done = (ref: { tenant: string; quote: string }, error: { code?: string } | null, ok: string): never =>
  backTo(ref.tenant, "orcamentos", error ? closingNoticeFor(error.code) : ok, ref.quote);

/** Emite a proposta (congela linhas, valores e termos). Reemitir cria nova versão e encerra a anterior. */
export async function issueProposal(form: FormData): Promise<void> {
  await requireUser();
  const ref = readQuoteRef(form);
  if (!ref) return bad(form);
  const terms = form.get("terms");
  if (typeof terms === "string" && terms !== "" && !isUuid(terms)) return bad(form);
  const { error } = await (await createClient()).rpc("issue_proposal", {
    p_tenant: ref.tenant, p_unit: ref.unit, p_quote: ref.quote, p_terms: terms === "" || terms === null ? null : terms,
  });
  if (error) await reportFailure("issue_proposal", error);
  return done(ref, error, "proposta");
}

export async function withdrawProposal(form: FormData): Promise<void> {
  await requireUser();
  const ref = readQuoteRef(form);
  const proposal = form.get("proposal");
  const reason = typeof form.get("reason") === "string" ? (form.get("reason") as string).trim().slice(0, 300) : "";
  if (!ref || !isUuid(proposal) || reason.length < 3) return bad(form);
  const { error } = await (await createClient()).rpc("withdraw_proposal", {
    p_tenant: ref.tenant, p_unit: ref.unit, p_proposal: proposal, p_reason: reason,
  });
  if (error) await reportFailure("withdraw_proposal", error);
  return done(ref, error, "retirada");
}

export type NewLink = { ok: true; url: string; linkId: string; expiresAt: string; company: string } | { ok: false; notice: string } | null;

/**
 * Gera um Link de Aceite. O código aparece uma única vez, aqui, na resposta; o banco só guarda o resumo dele. O endereço público
 * sai do APP_URL configurado ou, na falta, do próprio pedido; nada é enviado a ninguém.
 */
export async function createLink(_prev: NewLink, form: FormData): Promise<NewLink> {
  await requireUser();
  const ref = readQuoteRef(form);
  const proposal = form.get("proposal");
  const company = typeof form.get("company") === "string" ? (form.get("company") as string).slice(0, 120) : "";
  const daysRaw = form.get("days");
  const days = typeof daysRaw === "string" && /^\d{1,2}$/.test(daysRaw) ? Number(daysRaw) : null;
  if (!ref || !isUuid(proposal) || (daysRaw && daysRaw !== "" && (days === null || days < 1 || days > 30))) return { ok: false, notice: "invalido" };
  const { data, error } = await (await createClient()).rpc("create_acceptance_link", {
    p_tenant: ref.tenant, p_unit: ref.unit, p_proposal: proposal, p_days: daysRaw ? days : null,
  });
  if (error) {
    await reportFailure("create_acceptance_link", error);
    return { ok: false, notice: closingNoticeFor(error.code) };
  }
  const made = data as { link_id?: string; token?: string; expires_at?: string } | null;
  if (!made?.token || !made.link_id || !made.expires_at) return { ok: false, notice: "falha" };
  const incoming = await headers();
  const configured = safeOrigin(readEmailEnv(process.env).appUrl);
  const host = incoming.get("x-forwarded-host") ?? incoming.get("host");
  // hospedado é sempre https; só a própria máquina (desenvolvimento e teste) fala http
  const proto = incoming.get("x-forwarded-proto") !== "https" && /^(localhost|127\.0\.0\.1)(:\d+)?$/.test(host ?? "") ? "http" : "https";
  const origin = configured ?? safeOrigin(host ? `${proto}://${host}` : null);
  if (!origin) return { ok: false, notice: "falha" };
  return { ok: true, url: acceptanceUrl(origin, made.token), linkId: made.link_id, expiresAt: made.expires_at, company };
}

/** A equipe declara como compartilhou o link. Não envia nada; só deixa o registro no histórico. */
export async function markShared(link: string, tenant: string, unit: string, how: string): Promise<boolean> {
  await requireUser();
  const h = readShareHow(how);
  if (!isUuid(link) || !isUuid(tenant) || !isUuid(unit) || !h) return false;
  const { error } = await (await createClient()).rpc("mark_link_shared", { p_tenant: tenant, p_unit: unit, p_link: link, p_how: h });
  if (error) await reportFailure("mark_link_shared", error);
  return !error;
}

export async function revokeLink(form: FormData): Promise<void> {
  await requireUser();
  const ref = readQuoteRef(form);
  const link = form.get("link");
  const reason = typeof form.get("reason") === "string" ? (form.get("reason") as string).trim().slice(0, 300) : "";
  if (!ref || !isUuid(link) || reason.length < 3) return bad(form);
  const { error } = await (await createClient()).rpc("revoke_acceptance_link", {
    p_tenant: ref.tenant, p_unit: ref.unit, p_link: link, p_reason: reason,
  });
  if (error) await reportFailure("revoke_acceptance_link", error);
  return done(ref, error, "revogado");
}

export async function assistedAcceptance(form: FormData): Promise<void> {
  await requireUser();
  const input = readAssisted(form);
  if (!input) return bad(form);
  const { error } = await (await createClient()).rpc("record_assisted_acceptance", {
    p_tenant: input.tenant, p_unit: input.unit, p_proposal: input.proposal, p_signer: input.signer, p_via: input.via,
    p_note: input.note || null, p_terms_acknowledged: form.get("ack") === "on",
  });
  if (error) await reportFailure("record_assisted_acceptance", error);
  return done(input, error, "aceito");
}

export async function formalize(form: FormData): Promise<void> {
  await requireUser();
  const ref = readQuoteRef(form);
  const proposal = form.get("proposal");
  if (!ref || !isUuid(proposal)) return bad(form);
  const note = typeof form.get("note") === "string" ? (form.get("note") as string).trim().slice(0, 500) : "";
  const { error } = await (await createClient()).rpc("record_formalization", {
    p_tenant: ref.tenant, p_unit: ref.unit, p_proposal: proposal, p_note: note || null,
  });
  if (error) await reportFailure("record_formalization", error);
  return done(ref, error, "formalizado");
}

export async function effectuate(form: FormData): Promise<void> {
  await requireUser();
  const ref = readQuoteRef(form);
  if (!ref) return bad(form);
  const reason = typeof form.get("reason") === "string" ? (form.get("reason") as string).trim().slice(0, 300) : "";
  const { error } = await (await createClient()).rpc("effectuate_closing", {
    p_tenant: ref.tenant, p_unit: ref.unit, p_quote: ref.quote, p_create_order: form.get("order") === "on",
    p_override_reason: reason || null,
  });
  if (error) await reportFailure("effectuate_closing", error);
  return done(ref, error, "efetivado");
}

export async function saveTerms(form: FormData): Promise<void> {
  await requireUser();
  const input = readTerms(form);
  if (!input) return badSettings(form);
  const { error } = await (await createClient()).rpc("save_closing_terms", { p_tenant: input.tenant, p_title: input.title, p_body: input.body });
  if (error) await reportFailure("save_closing_terms", error);
  backTo(input.tenant, "orcamentos/fechamentos", error ? closingNoticeFor(error.code) : "termos");
}

export async function retireTerms(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant"), terms = form.get("terms");
  if (!isUuid(tenant) || !isUuid(terms)) return badSettings(form);
  const { error } = await (await createClient()).rpc("retire_closing_terms", { p_tenant: tenant, p_terms: terms });
  if (error) await reportFailure("retire_closing_terms", error);
  backTo(tenant, "orcamentos/fechamentos", error ? closingNoticeFor(error.code) : "termos");
}

export async function savePolicy(form: FormData): Promise<void> {
  await requireUser();
  const input = readPolicy(form);
  if (!input) return badSettings(form);
  const { error } = await (await createClient()).rpc("set_closing_policy", {
    p_tenant: input.tenant, p_require_acceptance: input.acceptance, p_require_formalization: input.formalization,
    p_require_deposit: input.deposit, p_auto_effectuate: input.auto, p_link_days: input.days,
  });
  if (error) await reportFailure("set_closing_policy", error);
  backTo(input.tenant, "orcamentos/fechamentos", error ? closingNoticeFor(error.code) : "regras");
}

/**
 * Abre o sinal do orçamento já efetivado: é o recebível do financeiro (`open_receivable`, tipo sinal), não um registro novo.
 * O cliente o vê no Link de Aceite e, havendo conta de provedor, pode pagá-lo por lá.
 */
export async function openDeposit(form: FormData): Promise<void> {
  await requireUser();
  const ref = readQuoteRef(form);
  if (!ref) return bad(form);
  const cents = parseMoney(form.get("amount"));
  const due = form.get("due");
  if (cents === null || cents < 1 || typeof due !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(due)) return bad(form);
  const { error } = await (await createClient()).rpc("open_receivable", {
    p_tenant: ref.tenant, p_unit: ref.unit, p_source_type: "quote", p_source: ref.quote, p_kind: "deposit",
    p_title: "Sinal", p_total: cents, p_due: due, p_customer: null,
  });
  if (error) await reportFailure("open_receivable", error);
  return done(ref, error, "sinal");
}
