"use server";

import { randomUUID } from "node:crypto";
import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import {
  customerNoticeFor,
  readAsset,
  readConsent,
  readCustomer,
  readEdit,
  readHandover,
  readMerge,
  readUnmerge,
  readMyName,
  readOneHandover,
  readResponsible,
  readTransfer,
  readStatus,
} from "@/lib/customers";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import { readCheckinSend, readClosureAction, readClosureAnnounce, readLinkRevoke, readReply } from "@/lib/channel";
import { readRevoke, readShare } from "@/lib/shares";
import { readTeamTerm } from "@/lib/team-term";

const list = (tenant: string) => `/empresas/${tenant}/clientes`;
const page = (tenant: string, id: string) => `${list(tenant)}/${id}`;

/** Depois de gravar, a lista e a ficha se leem de novo: o redirecionamento para o mesmo endereço não basta. */
const done = (tenant: string, id: string | null, notice: string): never => {
  revalidatePath(list(tenant));
  if (id) revalidatePath(page(tenant, id));
  redirect(`${id ? page(tenant, id) : list(tenant)}?aviso=${notice}`);
};

/** Dado que não passa na leitura volta para a tela com o aviso, sem chegar ao banco. */
function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  if (!isUuid(tenant)) redirect("/");
  redirect(`${isUuid(customer) ? page(tenant, customer) : list(tenant)}?aviso=invalido`);
}

/** Sem `select` depois do insert: nas empresas por profissional o cliente só aparece depois do gatilho. */
export async function createCustomer(form: FormData): Promise<void> {
  await requireUser();
  const input = readCustomer(form);
  if (!input) invalid(form);
  const id = randomUUID();
  const supabase = await createClient();
  const { error } = await supabase.from("customers").insert({
    tenant_id: input.tenant,
    id,
    legal_entity_id: input.entity,
    name: input.name,
    phone: input.phone,
    email: input.email,
  });
  if (error) await reportFailure("customers_insert", error);
  if (error) done(input.tenant, null, customerNoticeFor(error.code));
  done(input.tenant, id, "salvo");
}

export async function editCustomer(form: FormData): Promise<void> {
  await requireUser();
  const input = readEdit(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("customers")
    .update({ name: input.name, phone: input.phone, email: input.email })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("customers_update", error);
  const code = error ? customerNoticeFor(error.code) : data?.length ? "salvo" : "negado";
  done(input.tenant, input.id, code);
}

export async function setCustomerStatus(form: FormData): Promise<void> {
  await requireUser();
  const input = readStatus(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { data, error } = await supabase
    .from("customers")
    .update({ status: input.status })
    .eq("tenant_id", input.tenant)
    .eq("id", input.id)
    .select("id");
  if (error) await reportFailure("customers_status", error);
  const code = error ? customerNoticeFor(error.code) : data?.length ? "salvo" : "negado";
  done(input.tenant, input.id, code);
}

async function entityOf(tenant: string, customer: string): Promise<string | null> {
  const supabase = await createClient();
  const { data } = await supabase
    .from("customers")
    .select("legal_entity_id")
    .eq("tenant_id", tenant)
    .eq("id", customer)
    .maybeSingle();
  return (data as { legal_entity_id: string } | null)?.legal_entity_id ?? null;
}

export async function addAsset(form: FormData): Promise<void> {
  await requireUser();
  const input = readAsset(form);
  if (!input) invalid(form);
  const entity = await entityOf(input.tenant, input.customer);
  if (!entity) done(input.tenant, input.customer, "negado");
  const supabase = await createClient();
  const { error } = await supabase.from("customer_assets").insert({
    tenant_id: input.tenant,
    legal_entity_id: entity,
    customer_id: input.customer,
    kind: input.kind,
    label: input.label,
  });
  if (error) await reportFailure("customer_assets_insert", error);
  done(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "salvo");
}

export async function recordConsent(form: FormData): Promise<void> {
  await requireUser();
  const input = readConsent(form);
  if (!input) invalid(form);
  const entity = await entityOf(input.tenant, input.customer);
  if (!entity) done(input.tenant, input.customer, "negado");
  const supabase = await createClient();
  const { error } = await supabase.from("consent_records").insert({
    tenant_id: input.tenant,
    legal_entity_id: entity,
    customer_id: input.customer,
    purpose: input.purpose,
    channel: input.channel,
    version: "1",
    granted: input.granted,
    origin: "registrado_pela_equipe",
  });
  if (error) await reportFailure("consent_records_insert", error);
  done(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "salvo");
}

const custodyPage = (tenant: string, notice: string): never => {
  revalidatePath(list(tenant));
  revalidatePath(`${list(tenant)}/guarda`);
  redirect(`${list(tenant)}/guarda?aviso=${notice}`);
};

export async function handOverPortfolio(form: FormData): Promise<void> {
  await requireUser();
  const input = readHandover(form);
  if (!input) {
    const tenant = form.get("tenant");
    if (!isUuid(tenant)) redirect("/");
    custodyPage(tenant, "invalido");
    return;
  }
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("reassign_departed_portfolio", {
    p_tenant: input.tenant,
    p_from: input.from,
    p_to: input.to,
    p_reason: input.reason,
  });
  if (error) await reportFailure("reassign_departed_portfolio", error);
  custodyPage(input.tenant, error ? customerNoticeFor(error.code) : Number(data) > 0 ? "entregue" : "nada");
}

export async function handOverOne(form: FormData): Promise<void> {
  await requireUser();
  const input = readOneHandover(form);
  if (!input) {
    const tenant = form.get("tenant");
    if (!isUuid(tenant)) redirect("/");
    custodyPage(tenant, "invalido");
    return;
  }
  const supabase = await createClient();
  const { error } = await supabase.rpc("assign_orphan_customer", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_membership: input.to,
    p_reason: input.reason,
  });
  if (error) await reportFailure("assign_orphan_customer", error);
  custodyPage(input.tenant, error ? customerNoticeFor(error.code) : "entregue");
}

export async function addResponsible(form: FormData): Promise<void> {
  await requireUser();
  const input = readResponsible(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("add_customer_professional", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_membership: input.membership,
  });
  if (error) await reportFailure("add_customer_professional", error);
  done(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "salvo");
}

export async function removeResponsible(form: FormData): Promise<void> {
  await requireUser();
  const input = readResponsible(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("remove_customer_professional", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_membership: input.membership,
  });
  if (error) await reportFailure("remove_customer_professional", error);
  // quem se retira da própria ficha deixa de enxergá-la: volta para a lista
  if (!error) revalidatePath(list(input.tenant));
  // o banco recusa deixar o cliente sem responsável: a tela explica em vez de falar em "dado inválido"
  done(input.tenant, input.customer, error ? (error.code === "23514" ? "ultimo" : customerNoticeFor(error.code)) : "salvo");
}

export async function transferCustomer(form: FormData): Promise<void> {
  await requireUser();
  const input = readTransfer(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("transfer_customer", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_from: input.from,
    p_to: input.to,
    p_reason: input.reason,
    p_note: input.note,
  });
  if (error) await reportFailure("transfer_customer", error);
  // quem passou o cliente deixa de enxergar a ficha (se não tiver a guarda): volta para a lista
  if (!error) revalidatePath(list(input.tenant));
  done(input.tenant, error ? input.customer : null, error ? customerNoticeFor(error.code) : "transferido");
}

export async function setMyName(form: FormData): Promise<void> {
  await requireUser();
  const input = readMyName(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_my_display_name", { p_tenant: input.tenant, p_name: input.name });
  if (error) await reportFailure("set_my_display_name", error);
  done(input.tenant, null, error ? customerNoticeFor(error.code) : "nome");
}

export async function setTeamTerm(form: FormData): Promise<void> {
  await requireUser();
  const input = readTeamTerm(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_team_term", { p_tenant: input.tenant, p_term: input.term });
  if (error) await reportFailure("set_team_term", error);
  custodyPage(input.tenant, error ? customerNoticeFor(error.code) : "salvo");
}

export async function shareCustomer(form: FormData): Promise<void> {
  await requireUser();
  const input = readShare(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("create_customer_share", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_email: input.email,
    p_sections: input.sections,
    p_days: input.days,
  });
  if (error) await reportFailure("create_customer_share", error);
  done(input.tenant, input.customer, error ? (error.code === "53400" ? "limite" : customerNoticeFor(error.code)) : "compartilhado");
}

export async function revokeShare(form: FormData): Promise<void> {
  await requireUser();
  const input = readRevoke(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("revoke_customer_share", { p_tenant: input.tenant, p_share: input.share });
  if (error) await reportFailure("revoke_customer_share", error);
  done(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "revogado");
}

export async function revokeChannelLink(form: FormData): Promise<void> {
  await requireUser();
  const input = readLinkRevoke(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("revoke_customer_link", { p_tenant: input.tenant, p_link: input.link });
  if (error) await reportFailure("revoke_customer_link", error);
  done(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "revogado");
}

export async function replyChannel(form: FormData): Promise<void> {
  await requireUser();
  const input = readReply(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("reply_channel", { p_tenant: input.tenant, p_link: input.link, p_body: input.body, p_close: input.close, p_kind: input.kind });
  if (error) await reportFailure("reply_channel", error);
  done(input.tenant, input.customer, error ? (error.code === "53400" ? "limite" : customerNoticeFor(error.code)) : "respondido");
}

export async function sendCheckin(form: FormData): Promise<void> {
  await requireUser();
  const input = readCheckinSend(form);
  const customer = form.get("customer");
  if (!input || !isUuid(customer)) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("send_channel_checkin", {
    p_tenant: input.tenant,
    p_link: input.link,
    p_purpose: input.purpose,
    p_note: input.note,
    p_task: input.task,
  });
  if (error) await reportFailure("send_channel_checkin", error);
  done(input.tenant, customer, error ? (error.code === "22023" ? "jaaberto" : error.code === "53400" ? "limite" : customerNoticeFor(error.code)) : "checkin");
}

export async function announceClosure(form: FormData): Promise<void> {
  await requireUser();
  const input = readClosureAnnounce(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("announce_care_closure", {
    p_tenant: input.tenant,
    p_link: input.link,
    p_reason: input.reason,
    p_days: input.days,
    p_continuity: input.continuity,
  });
  if (error) await reportFailure("announce_care_closure", error);
  done(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "anunciado");
}

export async function cancelClosure(form: FormData): Promise<void> {
  await requireUser();
  const input = readClosureAction(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("cancel_care_closure", { p_tenant: input.tenant, p_closure: input.closure });
  if (error) await reportFailure("cancel_care_closure", error);
  done(input.tenant, input.customer, error ? customerNoticeFor(error.code) : "encerramento_cancelado");
}

export async function completeClosure(form: FormData): Promise<void> {
  await requireUser();
  const input = readClosureAction(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("complete_care_closure", { p_tenant: input.tenant, p_closure: input.closure });
  if (error) await reportFailure("complete_care_closure", error);
  done(input.tenant, input.customer, error ? (error.message.includes("notice period") ? "aviso" : customerNoticeFor(error.code)) : "concluido");
}

export async function mergeCustomers(form: FormData): Promise<void> {
  await requireUser();
  const input = readMerge(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("merge_customers", {
    p_tenant: input.tenant,
    p_survivor: input.survivor,
    p_duplicate: input.duplicate,
    p_reason: null,
  });
  if (error) await reportFailure("merge_customers", error);
  revalidatePath(`${list(input.tenant)}/duplicados`);
  if (error) redirect(`${list(input.tenant)}/duplicados?aviso=${customerNoticeFor(error.code)}`);
  done(input.tenant, input.survivor, "unido");
}

export async function unmergeCustomer(form: FormData): Promise<void> {
  await requireUser();
  const input = readUnmerge(form);
  if (!input) redirect("/");
  const supabase = await createClient();
  const { error } = await supabase.rpc("unmerge_customer", { p_tenant: input.tenant, p_duplicate: input.duplicate });
  if (error) await reportFailure("unmerge_customer", error);
  if (input.back) revalidatePath(page(input.tenant, input.back));
  done(input.tenant, input.duplicate, error ? customerNoticeFor(error.code) : "desunido");
}
