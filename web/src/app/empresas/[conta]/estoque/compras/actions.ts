"use server";

import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import {
  purchasingNoticeFor,
  readDirectOrder,
  readId,
  readPrice,
  readQuote,
  readReason,
  readReceive,
  readRequest,
  readRule,
  readSettings,
  readSupplier,
} from "@/lib/purchasing";
import { reportFailure } from "@/lib/report";
import { backToUnit, invalidUnit } from "@/lib/stock-actions";
import { createClient } from "@/lib/supabase/server";

const SECTION = "estoque/compras";
const EXPECTED = ["42501", "22023", "23514", "23505"];

async function done(tenant: string, unit: string, name: string, error: { code: string; message: string } | null): Promise<never> {
  if (error && !EXPECTED.includes(error.code)) await reportFailure(name, error);
  return backToUnit(tenant, SECTION, unit, error ? purchasingNoticeFor(error.code, error.message) : "salvo");
}

export async function saveSupplier(form: FormData): Promise<void> {
  await requireUser();
  const i = readSupplier(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("upsert_supplier", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_id: i!.id, p_name: i!.name, p_document: i!.document, p_contact: i!.contact,
    p_terms: i!.terms, p_lead: i!.lead, p_active: i!.active,
  });
  return done(i!.tenant, i!.unit, "upsert_supplier", error);
}

export async function saveSupplierPrice(form: FormData): Promise<void> {
  await requireUser();
  const i = readPrice(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("set_supplier_price", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_supplier: i!.supplier, p_item: i!.item, p_cost: i!.cents, p_min_qty: Number(i!.minQty), p_lead: i!.lead,
  });
  return done(i!.tenant, i!.unit, "set_supplier_price", error);
}

export async function saveStockRule(form: FormData): Promise<void> {
  await requireUser();
  const i = readRule(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("set_stock_rule", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_item: i!.item, p_min: Number(i!.min), p_max: i!.max === null ? null : Number(i!.max),
  });
  return done(i!.tenant, i!.unit, "set_stock_rule", error);
}

export async function savePurchaseSettings(form: FormData): Promise<void> {
  await requireUser();
  const i = readSettings(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("set_purchase_settings", { p_tenant: i!.tenant, p_unit: i!.unit, p_threshold: i!.cents });
  return done(i!.tenant, i!.unit, "set_purchase_settings", error);
}

/** A chave do formulário vale por pedido de cotação: um duplo envio devolve o mesmo pedido. */
export async function createRequest(form: FormData): Promise<void> {
  await requireUser();
  const i = readRequest(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("create_purchase_request", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_items: i!.items, p_note: i!.note, p_key: i!.key,
  });
  return done(i!.tenant, i!.unit, "create_purchase_request", error);
}

export async function addQuote(form: FormData): Promise<void> {
  await requireUser();
  const i = readQuote(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("add_purchase_quote", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_request: i!.request, p_supplier: i!.supplier, p_lead: i!.lead,
    p_valid_until: null, p_note: null, p_items: i!.items,
  });
  return done(i!.tenant, i!.unit, "add_purchase_quote", error);
}

/** Sem escolha marcada, leva o menor preço por item; com `choice_<item>` leva a cotação marcada. */
export async function awardRequest(form: FormData): Promise<void> {
  await requireUser();
  const i = readId(form, "request");
  if (!i) invalidUnit(form, SECTION);
  const choices: { request_item: string; quote: string }[] = [];
  for (const [name, value] of form.entries()) {
    if (!name.startsWith("choice_")) continue;
    const item = name.slice(7);
    if (!isUuid(item) || !isUuid(value)) return invalidUnit(form, SECTION);
    choices.push({ request_item: item, quote: value as string });
  }
  const { error } = await (await createClient()).rpc("award_purchase_request", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_request: i!.id, p_choices: choices.length ? choices : null, p_expected: null,
  });
  return done(i!.tenant, i!.unit, "award_purchase_request", error);
}

export async function cancelRequest(form: FormData): Promise<void> {
  await requireUser();
  const i = readId(form, "request");
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("cancel_purchase_request", { p_tenant: i!.tenant, p_unit: i!.unit, p_request: i!.id });
  return done(i!.tenant, i!.unit, "cancel_purchase_request", error);
}

export async function directOrder(form: FormData): Promise<void> {
  await requireUser();
  const i = readDirectOrder(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("create_purchase_order", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_supplier: i!.supplier,
    p_items: [{ stock_item: i!.item, qty: i!.qty, unit_cost_cents: String(i!.cents) }], p_expected: null, p_key: i!.key,
  });
  return done(i!.tenant, i!.unit, "create_purchase_order", error);
}

export async function approveOrder(form: FormData): Promise<void> {
  await requireUser();
  const i = readId(form, "order");
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("approve_purchase_order", { p_tenant: i!.tenant, p_unit: i!.unit, p_order: i!.id });
  return done(i!.tenant, i!.unit, "approve_purchase_order", error);
}

export async function sendOrder(form: FormData): Promise<void> {
  await requireUser();
  const i = readId(form, "order");
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("send_purchase_order", { p_tenant: i!.tenant, p_unit: i!.unit, p_order: i!.id });
  return done(i!.tenant, i!.unit, "send_purchase_order", error);
}

export async function closeOrder(form: FormData): Promise<void> {
  await requireUser();
  const i = readReason(form, "order");
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("close_purchase_order", { p_tenant: i!.tenant, p_unit: i!.unit, p_order: i!.id, p_reason: i!.reason });
  return done(i!.tenant, i!.unit, "close_purchase_order", error);
}

/** A chave do formulário vale por recebimento: um duplo envio não entra duas vezes no estoque. */
export async function receiveOrder(form: FormData): Promise<void> {
  await requireUser();
  const i = readReceive(form);
  if (!i) invalidUnit(form, SECTION);
  const { error } = await (await createClient()).rpc("receive_purchase_order", {
    p_tenant: i!.tenant, p_unit: i!.unit, p_order: i!.order, p_items: i!.items, p_received_on: i!.on,
    p_invoice: i!.invoice, p_invoice_total: i!.invoiceCents, p_key: i!.key, p_note: null,
  });
  return done(i!.tenant, i!.unit, "receive_purchase_order", error);
}
