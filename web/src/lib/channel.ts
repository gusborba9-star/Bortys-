/** Regras de leitura dos formulários do canal do cliente. Quem decide o que pode é o banco. */
import { isUuid, tokenFrom } from "./invitations";
import type { Message } from "./i18n/translate";

export const REPORT_KINDS = ["question", "report", "request"] as const;
export type ReportKind = (typeof REPORT_KINDS)[number];
export const REPORT_MAX = 1000;
export const LINK_DAYS = [1, 7, 14, 30] as const;
export const COUNTER_MINUTES = [15, 60, 120, 480, 1440] as const;
/** O acompanhamento do atendimento não depende de consentimento; só o que é extra. */
export const CONSENT_PURPOSES = ["marketing", "survey"] as const;

export const KIND_LABEL: Record<ReportKind, Message> = {
  question: "Pergunta",
  report: "Relato",
  request: "Pedido",
};
export const kindLabel = (kind: string): Message =>
  Object.hasOwn(KIND_LABEL, kind) ? KIND_LABEL[kind as ReportKind] : "Relato";

export const REPLY_KINDS = ["answer", "guidance", "confirmation"] as const;
export type ReplyKind = (typeof REPLY_KINDS)[number];
export const REPLY_KIND_LABEL: Record<ReplyKind, Message> = {
  answer: "Resposta da equipe",
  guidance: "Orientação da equipe",
  confirmation: "Confirmação da equipe",
};
export const replyKindLabel = (kind: string): Message =>
  Object.hasOwn(REPLY_KIND_LABEL, kind) ? REPLY_KIND_LABEL[kind as ReplyKind] : "Resposta da equipe";

export const HOLD_REASONS = ["awaiting_patient", "awaiting_exam", "awaiting_team", "other"] as const;
export const HOLD_REASON_LABEL: Record<(typeof HOLD_REASONS)[number], Message> = {
  awaiting_patient: "Aguardando o paciente",
  awaiting_exam: "Aguardando exame ou documento",
  awaiting_team: "Aguardando outra pessoa da equipe",
  other: "Outro motivo",
};
export const holdReasonLabel = (reason: string | null): Message | null =>
  reason !== null && Object.hasOwn(HOLD_REASON_LABEL, reason) ? HOLD_REASON_LABEL[reason as keyof typeof HOLD_REASON_LABEL] : null;
export const HOLD_DAYS = [1, 2, 3, 5, 7] as const;

export const TRANSFER_REASONS = ["absence", "specialty", "workload", "request", "other"] as const;
export const TRANSFER_REASON_LABEL: Record<(typeof TRANSFER_REASONS)[number], Message> = {
  absence: "Ausência de quem atendia",
  specialty: "Outra especialidade",
  workload: "Carga de trabalho",
  request: "Pedido do cliente",
  other: "Outro motivo",
};

/** Situação do prazo da primeira resposta, como a equipe vê. */
export const LEVEL_LABEL: Record<string, Message> = {
  ok: "No prazo",
  due_soon: "Vence em breve",
  overdue: "Atrasada",
  escalated: "Muito atrasada",
  paused: "Prazo pausado",
};
export const levelLabel = (level: string): Message => (Object.hasOwn(LEVEL_LABEL, level) ? LEVEL_LABEL[level]! : "No prazo");

export const POLICY_HOURS = [1, 2, 4, 8, 12, 24, 48, 72, 120, 168] as const;

export const PURPOSE_LABEL: Record<(typeof CONSENT_PURPOSES)[number], Message> = {
  marketing: "Novidades e ofertas",
  survey: "Pesquisa de satisfação opcional",
};
export const purposeLabel = (purpose: string): Message | null =>
  Object.hasOwn(PURPOSE_LABEL, purpose) ? PURPOSE_LABEL[purpose as keyof typeof PURPOSE_LABEL] : null;

export const EVENT_LABEL: Record<string, Message> = {
  linked: "Vínculo criado",
  report: "Mensagem enviada à empresa",
  consent: "Permissão alterada",
  unlinked: "Vínculo encerrado por você",
  revoked: "Vínculo encerrado pela empresa",
};
export const eventLabel = (kind: string): Message => (Object.hasOwn(EVENT_LABEL, kind) ? EVENT_LABEL[kind]! : "Vínculo criado");

export function readLinkRequest(form: FormData): { tenant: string; customer: string; email: string; days: number } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const email = form.get("email");
  const days = Number(form.get("days"));
  if (!isUuid(tenant) || !isUuid(customer)) return null;
  if (typeof email !== "string" || email.trim() === "" || email.length > 254) return null;
  if (!LINK_DAYS.some((allowed) => allowed === days)) return null;
  return { tenant, customer, email: email.trim().toLowerCase(), days };
}

export function readCounterRequest(form: FormData): { tenant: string; customer: string; minutes: number } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const minutes = Number(form.get("minutes"));
  if (!isUuid(tenant) || !isUuid(customer)) return null;
  if (!COUNTER_MINUTES.some((allowed) => allowed === minutes)) return null;
  return { tenant, customer, minutes };
}

export function readLinkRevoke(form: FormData): { tenant: string; customer: string; link: string } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const link = form.get("link");
  return isUuid(tenant) && isUuid(customer) && isUuid(link) ? { tenant, customer, link } : null;
}

export function readReport(form: FormData): { link: string; kind: ReportKind; body: string } | null {
  const link = form.get("link");
  const kind = REPORT_KINDS.find((allowed) => allowed === form.get("kind"));
  const body = form.get("body");
  if (!isUuid(link) || !kind || typeof body !== "string") return null;
  const text = body.trim();
  return text === "" || text.length > REPORT_MAX ? null : { link, kind, body: text };
}

export function readReply(form: FormData): { tenant: string; customer: string; link: string; body: string; close: boolean; kind: ReplyKind } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const link = form.get("link");
  const body = form.get("body");
  const keep = form.get("keep");
  const rawKind = form.get("kind");
  const kind = rawKind === null ? "answer" : REPLY_KINDS.find((allowed) => allowed === rawKind);
  if (!isUuid(tenant) || !isUuid(customer) || !isUuid(link) || typeof body !== "string" || !kind) return null;
  if (keep !== null && keep !== "yes") return null;
  const text = body.trim();
  return text === "" || text.length > REPORT_MAX ? null : { tenant, customer, link, body: text, close: keep === null, kind };
}

export function readConsentToggle(form: FormData): { link: string; purpose: string; granted: boolean } | null {
  const link = form.get("link");
  const purpose = CONSENT_PURPOSES.find((allowed) => allowed === form.get("purpose"));
  const granted = form.get("granted");
  if (!isUuid(link) || !purpose || (granted !== "yes" && granted !== "no")) return null;
  return { link, purpose, granted: granted === "yes" };
}

export const readLinkId = (form: FormData): string | null => {
  const link = form.get("link");
  return isUuid(link) ? link : null;
};

export const readLinkToken = (form: FormData): string | null => tokenFrom(form.get("token"));

const ENTRY_CODE = /[0-9a-f]{32}/;
/** Código do QR fixo: 32 letras e números; aceita o link inteiro colado. */
export const entryCodeFrom = (value: unknown): string | null =>
  typeof value === "string" && value.length <= 2048 ? (ENTRY_CODE.exec(value.trim().toLowerCase())?.[0] ?? null) : null;

const text = (value: FormDataEntryValue | null, max: number): string | null => {
  if (typeof value !== "string") return null;
  const trimmed = value.trim();
  return trimmed.length >= 1 && trimmed.length <= max ? trimmed : null;
};
const optionalUuid = (value: FormDataEntryValue | null): string | null | undefined =>
  value === null || value === "" ? null : isUuid(value) ? value : undefined;

export function readEntryCreate(form: FormData): { tenant: string; label: string; unit: string | null; member: string | null } | null {
  const tenant = form.get("tenant");
  const label = text(form.get("label"), 80);
  const unit = optionalUuid(form.get("unit"));
  const member = optionalUuid(form.get("member"));
  if (!isUuid(tenant) || !label || unit === undefined || member === undefined) return null;
  return { tenant, label, unit, member };
}

export function readEntryRevoke(form: FormData): { tenant: string; entry: string } | null {
  const tenant = form.get("tenant");
  const entry = form.get("entry");
  return isUuid(tenant) && isUuid(entry) ? { tenant, entry } : null;
}

export function readRequestDecision(form: FormData): { tenant: string; request: string; customer: string | null; approve: boolean } | null {
  const tenant = form.get("tenant");
  const request = form.get("request");
  const decision = form.get("decision");
  const customer = optionalUuid(form.get("customer"));
  if (!isUuid(tenant) || !isUuid(request) || customer === undefined) return null;
  if (decision !== "approve" && decision !== "reject") return null;
  return { tenant, request, customer: decision === "approve" ? customer : null, approve: decision === "approve" };
}

export function readEntryRequest(form: FormData): { code: string; name: string; phone: string | null } | null {
  const code = entryCodeFrom(form.get("code"));
  const name = text(form.get("name"), 120);
  const rawPhone = form.get("phone");
  const phone = typeof rawPhone === "string" && rawPhone.trim() !== "" ? rawPhone.trim() : null;
  if (!code || !name || (phone !== null && phone.length > 40)) return null;
  return { code, name, phone };
}

export const readRequestId = (form: FormData): string | null => {
  const request = form.get("request");
  return isUuid(request) ? request : null;
};

export function readPolicy(form: FormData): { tenant: string; hours: number; hoursText: string | null; urgency: string | null } | null {
  const tenant = form.get("tenant");
  const hours = Number(form.get("hours"));
  const hoursText = form.get("hours_text");
  const urgency = form.get("urgency");
  if (!isUuid(tenant) || !POLICY_HOURS.some((allowed) => allowed === hours)) return null;
  const clean = (value: FormDataEntryValue | null, max: number): string | null | undefined => {
    if (value === null) return null;
    if (typeof value !== "string") return undefined;
    const trimmed = value.trim();
    return trimmed === "" ? null : trimmed.length <= max ? trimmed : undefined;
  };
  const a = clean(hoursText, 200);
  const b = clean(urgency, 300);
  return a === undefined || b === undefined ? null : { tenant, hours, hoursText: a, urgency: b };
}

export function readMute(form: FormData): { tenant: string; link: string; muted: boolean } | null {
  const tenant = form.get("tenant");
  const link = form.get("link");
  const muted = form.get("muted");
  return isUuid(tenant) && isUuid(link) && (muted === "yes" || muted === "no") ? { tenant, link, muted: muted === "yes" } : null;
}

export function readHold(form: FormData): { tenant: string; link: string; reason: string | null; days: number } | null {
  const tenant = form.get("tenant");
  const link = form.get("link");
  const rawDays = form.get("days");
  const days = typeof rawDays === "string" && /^\d$/.test(rawDays) ? Number(rawDays) : NaN;
  if (!isUuid(tenant) || !isUuid(link)) return null;
  if (days === 0) return { tenant, link, reason: null, days: 0 };
  const reason = HOLD_REASONS.find((allowed) => allowed === form.get("reason"));
  return reason && HOLD_DAYS.some((allowed) => allowed === days) ? { tenant, link, reason, days } : null;
}

export function readTransfer(form: FormData): { tenant: string; link: string; to: string; reason: string } | null {
  const tenant = form.get("tenant");
  const link = form.get("link");
  const to = form.get("to");
  const reason = TRANSFER_REASONS.find((allowed) => allowed === form.get("reason"));
  return isUuid(tenant) && isUuid(link) && isUuid(to) && reason ? { tenant, link, to, reason } : null;
}

export function readGuidanceConfirm(form: FormData): { link: string; reply: string } | null {
  const link = form.get("link");
  const reply = form.get("reply");
  return isUuid(link) && isUuid(reply) ? { link, reply } : null;
}

export const CHANNEL_NOTICE = {
  politica: { text: "Prazo e avisos do canal salvos.", failed: false },
  pausado: { text: "Prazo pausado. Ele volta a contar quando a pausa vencer ou você retomar.", failed: false },
  retomado: { text: "Prazo retomado.", failed: false },
  transferido: { text: "Conversa passada para outra pessoa.", failed: false },
  silenciado: { text: "Conversa silenciada só para você. Se atrasar, o aviso volta.", failed: false },
  reativado: { text: "Aviso reativado.", failed: false },
  criado: { text: "QR criado.", failed: false },
  encerrado: { text: "QR encerrado: quem ler já não consegue pedir vínculo.", failed: false },
  aprovado: { text: "Vínculo criado. A pessoa já fala com a empresa pelo canal.", failed: false },
  recusado: { text: "Pedido recusado.", failed: false },
  invalido: { text: "Confira os dados e tente de novo.", failed: true },
  negado: { text: "Você não tem permissão para isso.", failed: true },
  limite: { text: "Limite atingido. Encerre algum antes de criar outro.", failed: true },
  escolha: { text: "Esta conta tem mais de uma empresa legal: escolha um cadastro existente ou use um QR de unidade.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
} as const satisfies Record<string, { text: Message; failed: boolean }>;
export const channelNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(CHANNEL_NOTICE, code) ? CHANNEL_NOTICE[code as keyof typeof CHANNEL_NOTICE] : null;
