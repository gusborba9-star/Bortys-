import { safeCheckoutUrl } from "@/lib/payments/contract";
import type { Message } from "@/lib/i18n/translate";
import { TOKEN, readKey, safeOrigin } from "@/lib/closing";

/**
 * Central de Links e Documentos: o que a tela precisa saber, em funções puras (testáveis sem banco).
 * O banco decide o poder de cada link; aqui só se lê, se mostra e se monta o endereço.
 */

/** A rota do cliente: `/link/<um segmento>`. Mais de um segmento, ou vazio, não é rota. */
export const isLinkPath = (pathname: string): boolean => /^\/link\/[^/]+$/.test(pathname);
export const readLinkToken = (value: unknown): string | null => (typeof value === "string" && TOKEN.test(value) ? value : null);
export { readKey };

export function linkUrl(origin: string, token: string): string {
  return `${origin.replace(/\/+$/, "")}/link/${token}`;
}
export { safeOrigin };

export const LINK_KINDS = ["charge_payment", "order_tracking"] as const;
export type LinkKind = (typeof LINK_KINDS)[number];
export const readLinkKind = (v: unknown): LinkKind | null => ((LINK_KINDS as readonly string[]).includes(v as string) ? (v as LinkKind) : null);

/** Nome de cada tipo, com o poder dele dito em palavras. O Link de Aceite vem da tabela dele e entra na lista como "acceptance". */
export const KIND_LABEL: Record<string, Message> = {
  charge_payment: "Cobrança",
  order_tracking: "Acompanhamento da ordem",
  order_response: "Resposta a um pedido da empresa",
  booking_change: "Remarcar ou cancelar o horário",
  acceptance: "Aceite da proposta",
};
export const POWER_LABEL: Record<string, Message> = {
  pay: "Pode pedir o pagamento",
  view: "Só leitura",
  respond: "Responde só a um pedido",
  manage: "Remarca ou cancela só este horário",
  accept: "Pode aceitar a proposta",
};
export const STATE_LABEL: Record<string, Message> = {
  active: "Ativo", expired: "Vencido", revoked: "Revogado", used: "Já usado", closed: "Encerrado",
};

export type OverviewRow = {
  id: string; kind: string; power: string; subject: string; amount_cents: number | string | null; state: string;
  created_at: string; expires_at: string; views: number; blocked_count: number; shares: number;
};
export type DocLink = {
  id: string; kind: LinkKind; power: string; subject: string; amount_cents: number | string | null; state: "active" | "expired" | "revoked";
  created_at: string; expires_at: string; views: number; opened_at: string | null; blocked_count: number; shares: number;
  last_shared_how: string | null; last_shared_at: string | null; revoked_reason: string | null; messages: number; payment_requests: number;
};

/** Texto de convite sem dado do cliente: só o nome da empresa e o link. O Bortys não envia; a equipe copia ou abre o aplicativo dela. */
export type InviteKind = LinkKind | "order_response" | "booking_change";
export function linkInviteText(kind: InviteKind, company: string, url: string): string {
  if (kind === "charge_payment") return `${company}: o link para pagar a sua cobrança está pronto: ${url}`;
  if (kind === "order_response") return `${company}: precisamos da sua resposta sobre o seu serviço: ${url}`;
  if (kind === "booking_change") return `${company}: veja, remarque ou cancele o seu horário por aqui: ${url}`;
  return `${company}: acompanhe o andamento do seu serviço por aqui: ${url}`;
}

/** O código de 64 hexadecimais dentro do endereço do link (a ação confere no banco; aqui só se extrai). */
export function tokenOfUrl(url: string): string | null {
  const found = /\/link\/([0-9a-f]{64})$/.exec(url.trim());
  return found ? found[1]! : null;
}

/** Aviso na tela do cliente: só códigos fixos vão para o endereço. */
export const LINK_NOTICES: Record<string, { text: Message; failed: boolean }> = {
  pagar: { text: "Pedido registrado. Assim que o endereço de pagamento estiver pronto, ele aparece aqui.", failed: false },
  recado: { text: "Recado enviado. A empresa verá a sua mensagem.", failed: false },
  sem_provedor: { text: "O pagamento online ainda não está disponível nesta empresa. Combine a forma de pagamento com ela.", failed: true },
  pago: { text: "Esta cobrança já está paga. Obrigado.", failed: false },
  limite: { text: "O limite de recados deste link foi atingido. Fale com a empresa.", failed: true },
  respondido: { text: "Resposta registrada. A empresa foi avisada.", failed: false },
  ja_respondido: { text: "Este pedido já foi respondido. Obrigado.", failed: true },
  remarcado: { text: "Horário remarcado. Guarde o novo horário.", failed: false },
  cancelado: { text: "Horário cancelado.", failed: false },
  horario: { text: "Esse horário acabou de ficar indisponível. Escolha outro.", failed: true },
  tarde: { text: "Já passou do prazo para mudar este horário. Fale com a empresa.", failed: true },
  limite_remarcacao: { text: "O limite de remarcações deste horário foi atingido. Fale com a empresa.", failed: true },
  sem_cancelar: { text: "Esta empresa não permite cancelar por aqui. Fale com ela.", failed: true },
  mesmo: { text: "Esse já é o seu horário.", failed: true },
  sem_suporte: { text: "Este horário não pode ser mudado por aqui. Fale com a empresa.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  muitos: { text: "Muitas tentativas. Espere um pouco e tente de novo.", failed: true },
  falha: { text: "Não foi possível concluir agora. Tente de novo em instantes.", failed: true },
};
export const linkNotice = (code: unknown) => (typeof code === "string" && Object.hasOwn(LINK_NOTICES, code) ? LINK_NOTICES[code]! : null);
export const linkErrorCode = (error: unknown): string =>
  error === "no_provider" ? "sem_provedor" : error === "paid" ? "pago" : error === "limit" ? "limite" : "invalido";
/** Erros do pedido de resposta e da remarcação, em códigos fixos para o endereço. */
export const answerErrorCode = (error: unknown): string => (error === "already_answered" ? "ja_respondido" : "invalido");
export const bookingErrorCode = (error: unknown): string =>
  error === "slot_unavailable" ? "horario" : error === "too_late" ? "tarde" : error === "limit" ? "limite_remarcacao"
  : error === "not_allowed" ? "sem_cancelar" : error === "same_time" ? "mesmo" : error === "not_supported" ? "sem_suporte" : "invalido";

export const TIMELINE_LABEL: Record<string, Message> = {
  status: "Andamento", note: "Aviso da empresa", completion: "Serviço concluído", request: "Pedido da empresa", answer: "Resposta registrada",
  document: "Documento compartilhado", schedule_rescheduled: "Horário remarcado", schedule_cancelled: "Horário cancelado",
};
export const REQUEST_STATE_LABEL: Record<string, Message> = {
  open: "Aguardando resposta", answered: "Respondido", approved: "Aprovado", declined: "Recusado", cancelled: "Cancelado", expired: "Vencido",
};
export type TimelineItem = { at: string; kind: string; text: string | null; detail: string | null };
export type CustomerRequest = { title: string; kind: "information" | "approval"; state: string; amount_cents: number | string | null; expires_at: string };
export type SharedDocument = { name: string; kind: string; shared_at: string; download: boolean };

export type ChargeView = {
  ok: true; kind: "charge_payment"; company: string; expires_at: string; title: string; state: string; currency: string; due_on: string;
  total_cents: number | string; paid_cents: number | string; balance_cents: number | string; pay_cents: number | string; partial: boolean;
  provider: "ready" | "missing";
  attempt: { status: string; live: boolean; checkout_url: string | null; expires_at: string | null } | null;
};
export type OrderView = {
  ok: true; kind: "order_tracking"; company: string; expires_at: string; status: string; created_at: string;
  hired: { by: string; at: string } | null; lines: { description: string; quantity: number | string }[];
  schedule: { starts_at: string; ends_at: string | null } | null;
  finance: { total_cents: number | string; paid_cents: number | string; open_cents: number | string } | null; messages: number;
  timeline?: TimelineItem[]; requests?: CustomerRequest[]; documents?: SharedDocument[];
};
export type ResponseView = {
  ok: true; kind: "order_response"; company: string; expires_at: string;
  request: { kind: "information" | "approval"; title: string; body: string; amount_cents: number | string | null; state: string; answered_at: string | null; answer: string | null };
};
export type BookingView = {
  ok: true; kind: "booking_change"; company: string; expires_at: string;
  booking: { starts_at: string; ends_at: string; state: string; service: string | null; resource: string | null };
  policy: { notice_min: number; reschedules_left: number; can_reschedule: boolean; can_cancel: boolean };
};
export type PublicLink = ChargeView | OrderView | ResponseView | BookingView;

/** Lê a resposta pública. Qualquer coisa fora do formato esperado é "indisponível"; o endereço de pagamento só passa se for https. */
export function readPublicLink(data: unknown): PublicLink | null {
  const d = data as Partial<PublicLink> | null;
  if (!d || d.ok !== true) return null;
  if (d.kind === "order_tracking") return Array.isArray((d as OrderView).lines) ? (d as OrderView) : null;
  if (d.kind === "order_response") {
    const r = (d as ResponseView).request;
    return r && (r.kind === "information" || r.kind === "approval") && typeof r.title === "string" ? (d as ResponseView) : null;
  }
  if (d.kind === "booking_change") {
    const b = d as BookingView;
    return b.booking && b.policy && typeof b.booking.starts_at === "string" ? b : null;
  }
  if (d.kind !== "charge_payment") return null;
  const c = d as ChargeView;
  if (typeof c.company !== "string" || (c.provider !== "ready" && c.provider !== "missing")) return null;
  if (c.attempt?.checkout_url && !safeCheckoutUrl(c.attempt.checkout_url)) c.attempt = { ...c.attempt, checkout_url: null };
  return c;
}

export const ORDER_STATUS_LABEL: Record<string, Message> = {
  open: "Recebida", in_progress: "Em andamento", waiting: "Aguardando", done: "Concluída", cancelled: "Cancelada",
};

/** O dia pedido na tela de remarcação (AAAA-MM-DD, uma data que existe). */
export function readLinkDay(v: unknown): string | null {
  if (typeof v !== "string" || !/^\d{4}-\d{2}-\d{2}$/.test(v)) return null;
  const d = new Date(`${v}T00:00:00Z`);
  return Number.isNaN(d.getTime()) || d.toISOString().slice(0, 10) !== v ? null : v;
}
