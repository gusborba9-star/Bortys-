import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export type LinkRow = {
  link_id: string;
  link_email: string | null;
  link_status: string;
  link_expires_at: string;
  link_accepted_at: string | null;
  link_ended_at: string | null;
  link_mode: string;
  link_account: string | null;
};

/** Vínculos desta ficha. `null` para quem não gere o canal. */
export async function customerLinks(tenant: string, customer: string): Promise<LinkRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_links", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("customer_links", error, "Não foi possível ler o canal do cliente.");
  return data as LinkRow[];
}

export type ThreadMessage = {
  msg_id: string;
  msg_direction: "in" | "out";
  msg_kind: string;
  msg_body: string;
  msg_at: string;
  msg_author: string | null;
  msg_read_at: string | null;
  task_status: string | null;
  task_due: string | null;
  task_assignee: string | null;
  msg_confirmed_at: string | null;
};

/** A conversa inteira desta ficha, da mais antiga à mais nova. `null` para quem não trabalha com acompanhamento. */
export async function channelThread(tenant: string, customer: string): Promise<ThreadMessage[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_thread", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_thread", error, "Não foi possível ler o canal do cliente.");
  return (data as ThreadMessage[]).toReversed();
}

export type Company = { link_id: string; company: string; customer_name: string; since: string; professional: string | null };

export async function myChannelCompanies(): Promise<Company[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_channel_companies");
  if (error) throw await readFailed("my_channel_companies", error, "Não foi possível ler o canal do cliente.");
  return data as Company[];
}

export type MyMessage = {
  msg_id: string;
  msg_direction: "in" | "out";
  msg_kind: string;
  msg_body: string;
  msg_at: string;
  msg_author: string | null;
  msg_read_at: string | null;
  msg_state: string | null;
  msg_confirmed_at: string | null;
};
export type MySla = {
  sla_waiting: boolean;
  sla_since: string | null;
  sla_deadline: string | null;
  sla_state: "none" | "within" | "late" | "paused";
  sla_hours: number;
  sla_hours_text: string | null;
  sla_urgency: string | null;
};
export type MyConsent = { consent_purpose: string; consent_granted: boolean; consent_at: string | null };
export type MyEvent = { event_kind: string; event_detail: string | null; event_at: string };
export type MyAccess = { access_at: string; access_by: string };
export type MyShare = { share_email: string; share_sections: string[]; share_at: string; share_expires: string };

export type LinkPreview = { company: string; customer_label: string; link_mode: string; professional: string | null };

/** O que o convite diz, para a pessoa conferir antes de aceitar. Qualquer falha responde `null`. */
export async function previewLink(token: string): Promise<LinkPreview | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("preview_customer_link", { p_token: token });
  if (error) {
    if (error.code !== "22023") await readFailed("preview_customer_link", error, "Não foi possível ler o convite.");
    return null;
  }
  return (data as LinkPreview[])[0] ?? null;
}

/** Tudo da área do cliente num vínculo. Vínculo que não é dele ou foi encerrado responde `null`. */
export async function myChannel(link: string): Promise<{ thread: MyMessage[]; consents: MyConsent[]; events: MyEvent[]; accesses: MyAccess[]; shares: MyShare[]; sla: MySla | null; checkins: MyCheckin[]; closure: MyClosure | null } | null> {
  await requireUser();
  const supabase = await createClient();
  const [thread, consents, events, accesses, shares, sla, checkins, closure] = await Promise.all([
    supabase.rpc("my_channel_thread", { p_link: link }),
    supabase.rpc("my_channel_consents", { p_link: link }),
    supabase.rpc("my_channel_events", { p_link: link }),
    supabase.rpc("my_channel_accesses", { p_link: link }),
    supabase.rpc("my_channel_shares", { p_link: link }),
    supabase.rpc("my_channel_sla", { p_link: link }),
    supabase.rpc("my_channel_checkins", { p_link: link }),
    supabase.rpc("my_channel_closure", { p_link: link }),
  ]);
  for (const [name, answer] of [["my_channel_thread", thread], ["my_channel_consents", consents], ["my_channel_events", events], ["my_channel_accesses", accesses], ["my_channel_shares", shares], ["my_channel_sla", sla], ["my_channel_checkins", checkins], ["my_channel_closure", closure]] as const) {
    if (answer.error?.code === "22023") return null;
    if (answer.error) throw await readFailed(name, answer.error, "Não foi possível ler o canal do cliente.");
  }
  return { thread: (thread.data as MyMessage[]).toReversed(), consents: consents.data as MyConsent[], events: events.data as MyEvent[], accesses: accesses.data as MyAccess[], shares: shares.data as MyShare[], sla: (sla.data as MySla[])[0] ?? null, checkins: checkins.data as MyCheckin[], closure: (closure.data as MyClosure[])[0] ?? null };
}

export type SentinelRow = { s_customer: string; s_customer_name: string; s_rule: string; s_since: string; s_days: number; s_link: string | null };

/** Sinais de continuidade da carteira que a pessoa enxerga. `null` para quem não trabalha com acompanhamento. */
export async function channelSentinel(tenant: string): Promise<SentinelRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_sentinel", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_sentinel", error, "Não foi possível ler a sentinela.");
  return data as SentinelRow[];
}

export type SentinelPolicy = { return_days: number; checkin_wait_days: number };

export async function sentinelPolicy(tenant: string): Promise<SentinelPolicy | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("sentinel_policy", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("sentinel_policy", error, "Não foi possível ler a sentinela.");
  return (data as SentinelPolicy[])[0] ?? null;
}

export type CheckinRow = {
  ck_id: string;
  ck_link: string;
  ck_purpose: string;
  ck_note: string | null;
  ck_asked_at: string;
  ck_answer: string | null;
  ck_answer_note: string | null;
  ck_answered_at: string | null;
  ck_expired: boolean;
};

/** Check-ins desta ficha. `null` para quem não trabalha com acompanhamento. */
export async function customerCheckins(tenant: string, customer: string): Promise<CheckinRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_checkins", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_checkins", error, "Não foi possível ler os check-ins.");
  return data as CheckinRow[];
}

export type ClosureRow = {
  cl_id: string;
  cl_link: string;
  cl_reason: string;
  cl_continuity: string | null;
  cl_announced_at: string;
  cl_notice_until: string;
  cl_status: string;
  cl_ended_at: string | null;
  cl_due: boolean;
  cl_can_close: boolean;
};

/** Encerramentos desta ficha. `null` para quem não trabalha com acompanhamento. */
export async function customerClosures(tenant: string, customer: string): Promise<ClosureRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("customer_closures", { p_tenant: tenant, p_customer: customer });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("customer_closures", error, "Não foi possível ler os encerramentos.");
  return data as ClosureRow[];
}

export type DueClosure = { cl_id: string; cl_customer: string; cl_customer_name: string; cl_reason: string; cl_notice_until: string; cl_link: string };

export async function dueClosures(tenant: string): Promise<DueClosure[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("due_care_closures", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("due_care_closures", error, "Não foi possível ler os encerramentos.");
  return data as DueClosure[];
}

export type Indicator = { ind_key: string; ind_value: number | string };

/** Indicadores da carteira que a pessoa enxerga. `null` para quem não trabalha com acompanhamento. */
export async function channelIndicators(tenant: string, days: number): Promise<Map<string, number> | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_indicators", { p_tenant: tenant, p_days: days });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_indicators", error, "Não foi possível ler os indicadores.");
  return new Map((data as Indicator[]).map((row) => [row.ind_key, Number(row.ind_value)]));
}

export type Capacity = { cap_member: string; cap_open: number; cap_overdue: number; cap_waiting: number };

/** Carga por pessoa. `null` para quem não gere o canal. */
export async function channelCapacity(tenant: string): Promise<Capacity[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_capacity", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_capacity", error, "Não foi possível ler a carga da equipe.");
  return data as Capacity[];
}

export type MyClosure = { cl_reason: string; cl_continuity: string | null; cl_announced_at: string; cl_notice_until: string };

export type MyCheckin = { ck_id: string; ck_purpose: string; ck_note: string | null; ck_asked_at: string };

export type Policy = { first_response_hours: number; hours_text: string | null; urgency_notice: string | null };

/** Prazo e avisos do canal. `null` para quem não trabalha com o canal. */
export async function channelPolicy(tenant: string): Promise<Policy | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_policy", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_policy", error, "Não foi possível ler o canal.");
  return (data as Policy[])[0] ?? null;
}

export type QueueRow = {
  q_link: string;
  q_customer: string;
  q_customer_name: string;
  q_since: string;
  q_deadline: string;
  q_level: string;
  q_assignee: string | null;
  q_waiting: number;
  q_notify: boolean;
  q_muted: boolean;
  q_hold_until: string | null;
  q_hold_reason: string | null;
};

/** Conversas esperando resposta, pelo prazo. `null` para quem não trabalha com acompanhamento. */
export async function channelQueue(tenant: string): Promise<QueueRow[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_queue", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_queue", error, "Não foi possível ler a fila do canal.");
  return data as QueueRow[];
}

export type Entry = {
  entry_id: string;
  entry_label: string;
  entry_code: string;
  entry_active: boolean;
  entry_unit: string | null;
  entry_professional: string | null;
  entry_at: string;
  entry_pending: number;
};
export type EntryRequest = { request_id: string; request_name: string; request_phone: string | null; request_email: string; request_entry: string; request_at: string };
export type RequestMatch = { customer_id: string; customer_name: string; match_by: string };
export type MyRequest = { request_id: string; company: string; request_status: string; request_at: string };

/** QR fixos da empresa. `null` para quem não gere o canal. */
export async function channelEntries(tenant: string): Promise<Entry[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_entries", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_entries", error, "Não foi possível ler o canal.");
  return (data as (Omit<Entry, "entry_pending"> & { entry_pending: number | string })[]).map((row) => ({ ...row, entry_pending: Number(row.entry_pending) }));
}

export async function channelRequests(tenant: string): Promise<EntryRequest[] | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_requests", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("channel_requests", error, "Não foi possível ler o canal.");
  return data as EntryRequest[];
}

export async function requestMatches(tenant: string, request: string): Promise<RequestMatch[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("channel_request_matches", { p_tenant: tenant, p_request: request });
  if (error?.code === "22023") return [];
  if (error) throw await readFailed("channel_request_matches", error, "Não foi possível ler o canal.");
  return data as RequestMatch[];
}

export type EntryPreview = { company: string; entry_label: string; professional: string | null };

/** O que o QR diz, para a pessoa conferir antes de pedir. Qualquer falha responde `null`. */
export async function previewEntry(code: string): Promise<EntryPreview | null> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("preview_channel_entry", { p_code: code });
  if (error) {
    if (error.code !== "22023") await readFailed("preview_channel_entry", error, "Não foi possível ler o QR.");
    return null;
  }
  return (data as EntryPreview[])[0] ?? null;
}

export async function myRequests(): Promise<MyRequest[]> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_channel_requests");
  if (error) throw await readFailed("my_channel_requests", error, "Não foi possível ler o canal.");
  return data as MyRequest[];
}

/** Respostas da empresa que o cliente ainda não leu, por vínculo. */
export async function myUnread(): Promise<Map<string, number>> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("my_channel_unread");
  if (error) throw await readFailed("my_channel_unread", error, "Não foi possível ler o canal do cliente.");
  return new Map((data as { link_id: string; unread: number | string }[]).map((row) => [row.link_id, Number(row.unread)]));
}
