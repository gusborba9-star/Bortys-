import type { Message } from "@/lib/i18n/translate";

/**
 * Canal do cliente (equipe): leitura de formulários e rótulos em funções puras. O banco decide permissão, recurso ligado,
 * limites e estado; aqui só se valida o formato e se escolhe o aviso.
 */
const clean = (v: unknown, max: number): string =>
  typeof v === "string" ? v.replace(/\r\n/g, "\n").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "").trim().slice(0, max) : "";

export const UPDATE_KINDS = ["status", "note", "completion"] as const;
export type UpdateKind = (typeof UPDATE_KINDS)[number];
export const readUpdateKind = (v: unknown): UpdateKind | null => ((UPDATE_KINDS as readonly string[]).includes(v as string) ? (v as UpdateKind) : null);

export const readText = (v: unknown, min: number, max: number): string | null => {
  const s = clean(v, max);
  return s.length >= min ? s : null;
};

export const readReason = (v: unknown): string | null => readText(v, 3, 300);

export const REQUEST_KINDS = ["information", "approval"] as const;
export const readRequestKind = (v: unknown): "information" | "approval" | null => ((REQUEST_KINDS as readonly string[]).includes(v as string) ? (v as "information" | "approval") : null);

/** Dias de validade do link: inteiro de 1 a `max`. */
export function readDays(v: unknown, fallback: number, max: number): number | null {
  if (v === null || v === undefined || v === "") return fallback;
  if (typeof v !== "string" || !/^\d{1,2}$/.test(v)) return null;
  const n = Number(v);
  return n >= 1 && n <= max ? n : null;
}

export const CHANNELS = ["email", "whatsapp", "sms"] as const;
export type MessageChannel = (typeof CHANNELS)[number];
export const readChannel = (v: unknown): MessageChannel | null => ((CHANNELS as readonly string[]).includes(v as string) ? (v as MessageChannel) : null);
export const CHANNEL_LABEL: Record<MessageChannel, Message> = { email: "E-mail", whatsapp: "WhatsApp", sms: "SMS" };

export const TEMPLATES = ["link_charge", "link_tracking", "link_approval", "link_booking", "order_update", "booking_changed", "receipt"] as const;
export const readTemplate = (v: unknown): (typeof TEMPLATES)[number] | null => ((TEMPLATES as readonly string[]).includes(v as string) ? (v as (typeof TEMPLATES)[number]) : null);

export const OUTBOX_STATUS_LABEL: Record<string, Message> = {
  queued: "Na fila", sending: "Enviando", sent: "Enviada ao provedor", delivered: "Entregue", bounced: "Devolvida", dead: "Falhou de vez",
  cancelled: "Cancelada", blocked: "Bloqueada (o cliente não quer receber)",
};

export const UPDATE_KIND_LABEL: Record<string, Message> = { status: "Andamento", note: "Aviso", completion: "Conclusão" };

export const CHANNEL_NOTICES: Record<string, { text: Message; failed: boolean }> = {
  publicado: { text: "Atualização publicada para o cliente.", failed: false },
  pedido_cancelado: { text: "Pedido cancelado e o link dele foi revogado.", failed: false },
  documento: { text: "Documento compartilhado com o cliente.", failed: false },
  documento_retirado: { text: "Documento retirado do cliente.", failed: false },
  fila: { text: "Mensagem colocada na fila. Nenhum provedor de envio está ligado: ela só sai quando houver um.", failed: false },
  fila_duplicada: { text: "Esta mensagem já estava na fila.", failed: false },
  fila_bloqueada: { text: "O cliente pediu para não receber mensagens. Nada foi colocado na fila.", failed: true },
  sem_endereco: { text: "O cliente não tem um endereço para este canal.", failed: true },
  fila_cancelada: { text: "Mensagem cancelada.", failed: false },
  fila_reenviada: { text: "Mensagem colocada de novo na fila.", failed: false },
  limite_fila: { text: "Limite de reenvios ou de mensagens do dia atingido.", failed: true },
  link_encerrado: { text: "O link desta mensagem não vale mais. Gere outro.", failed: true },
  politica: { text: "Regras de remarcação salvas.", failed: false },
  negado: { text: "Seu acesso não permite esta ação.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  estado: { text: "Esse passo não é possível na situação atual.", failed: true },
  muitos: { text: "Limite atingido. Tente mais tarde ou revogue algo antes.", failed: true },
  desligado: { text: "Este recurso não está ligado nesta empresa.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
};
export const channelNotice = (code: unknown) => (typeof code === "string" && Object.hasOwn(CHANNEL_NOTICES, code) ? CHANNEL_NOTICES[code]! : null);
export function channelNoticeFor(code: string | undefined): string {
  if (code === "42501") return "negado";
  if (code === "22023") return "invalido";
  if (code === "55000" || code === "23514") return "estado";
  if (code === "53400") return "muitos";
  if (code === "0A000") return "desligado";
  return "falha";
}

export type ChannelUpdate = { id: string; kind: string; body: string; status_to: string | null; at: string };
export type ChannelRequest = {
  id: string; kind: "information" | "approval"; title: string; body: string; amount_cents: number | string | null; state: string; expires_at: string;
  answer: string | null; answered_at: string | null; link_id: string; created_at: string;
};
export type ChannelItem = { id: string; attachment: string; name: string; kind: string; shared_at: string; unshared_at: string | null };
export type OrderChannel = { updates: ChannelUpdate[]; requests: ChannelRequest[]; items: ChannelItem[]; messages: { at: string; text: string | null }[] };
export type OutboxRow = {
  id: string; channel: string; template: string; status: string; attempts: number; link_id: string | null; customer_id: string;
  created_at: string; sent_at: string | null; delivered_at: string | null; last_error: string | null; next_attempt_at: string | null;
};
export type BookingPolicy = { notice_min: number; max_reschedules: number; allow_cancel: boolean };

/** Limites da política, os mesmos do banco. */
export function readPolicy(form: FormData): BookingPolicy | null {
  const n = (v: unknown, max: number) => (typeof v === "string" && /^\d{1,5}$/.test(v) && Number(v) <= max ? Number(v) : null);
  const notice = n(form.get("notice_min"), 20160), max = n(form.get("max_reschedules"), 20);
  if (notice === null || max === null) return null;
  return { notice_min: notice, max_reschedules: max, allow_cancel: form.get("allow_cancel") === "on" };
}

/** O modelo de mensagem que leva cada tipo de link; o banco confere que o código no texto é o do link ativo daquele cliente. */
export const INVITE_TEMPLATE = {
  charge_payment: "link_charge", order_tracking: "link_tracking", order_response: "link_approval", booking_change: "link_booking",
} as const;
export type InviteLinkKind = keyof typeof INVITE_TEMPLATE;
export const readInviteKind = (v: unknown): InviteLinkKind | null => (typeof v === "string" && Object.hasOwn(INVITE_TEMPLATE, v) ? (v as InviteLinkKind) : null);

/** O código de 64 hexadecimais dentro do texto da mensagem; sem ele (ou com mais de um diferente) a mensagem não vale. */
export function tokenInText(text: string): string | null {
  const found = [...new Set(text.match(/[0-9a-f]{64}/g) ?? [])];
  return found.length === 1 ? found[0]! : null;
}
