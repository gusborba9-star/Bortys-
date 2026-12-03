/** Regras de leitura dos formulários de acesso. Quem decide o que pode é o banco. */
import { formatDateTime } from "./i18n/format";
import type { Locale, Message } from "./i18n/translate";

const UUID = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const TOKEN = /(?<![0-9a-f])[0-9a-f]{64}(?![0-9a-f])/;

export const VALIDITY_DAYS = [1, 7, 30] as const;

export const isUuid = (value: unknown): value is string => typeof value === "string" && UUID.test(value);

/** O código do convite, colado sozinho ou dentro do link inteiro. */
export function tokenFrom(value: unknown): string | null {
  if (typeof value !== "string" || value.length > 2048) return null;
  return TOKEN.exec(value.trim().toLowerCase())?.[0] ?? null;
}

export type InviteRequest = { tenant: string; email: string; role: string; unit: string | null; days: number };

export function readInvite(form: FormData): InviteRequest | null {
  const tenant = form.get("tenant");
  const email = form.get("email");
  const role = form.get("role");
  const unit = form.get("unit") || null;
  const days = Number(form.get("days"));
  if (!isUuid(tenant) || !isUuid(role) || (unit !== null && !isUuid(unit))) return null;
  if (typeof email !== "string" || email.trim() === "" || email.length > 254) return null;
  if (!VALIDITY_DAYS.some((allowed) => allowed === days)) return null;
  return { tenant, email: email.trim().toLowerCase(), role, unit, days };
}

const INVITE_ERRORS: Record<string, Message> = {
  "23505": "Já existe um convite pendente para este e-mail. Cancele-o antes de criar outro.",
  "42501": "Seu acesso não permite este convite.",
  "22023": "Confira o e-mail, o papel e a unidade.",
  "53400": "Não há vaga para mais uma pessoa nesta conta.",
};

export const INVITE_INVALID = INVITE_ERRORS["22023"]!;
export const inviteError = (code: string | undefined): Message =>
  INVITE_ERRORS[code ?? ""] ?? "Não foi possível criar o convite. Tente de novo.";

export const CHANGEABLE = ["active", "suspended", "revoked"] as const;

/** Avisos depois de mudar um acesso. Só estes códigos viram texto: nada do endereço é exibido. */
const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  feito: { text: "Acesso atualizado.", failed: false },
  negado: { text: "Seu acesso não permite mudar o desta pessoa.", failed: true },
  dono: { text: "A conta precisa continuar com um proprietário ativo.", failed: true },
  mudou: { text: "A situação deste acesso já tinha mudado. Confira a lista.", failed: true },
  repetido: { text: "A pessoa já tem este papel nesse lugar.", failed: true },
  falha: { text: "Não foi possível mudar o acesso. Tente de novo.", failed: true },
};

export const notice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

const NOTICE_BY_ERROR: Record<string, string> = {
  "42501": "negado",
  "23514": "dono",
  "22023": "mudou",
  "23505": "repetido",
};

export const noticeFor = (code: string | undefined) => NOTICE_BY_ERROR[code ?? ""] ?? "falha";

export const INVITE_REFUSED: Message =
  "Este convite não vale para esta conta. Ele pode ter vencido, sido usado ou cancelado, ou ter sido enviado a outro e-mail.";

export const answerError = (code: string | undefined): Message => {
  if (code === "42501") return INVITE_REFUSED;
  if (code === "23505") return "Você já tem um vínculo com esta empresa. Fale com quem administra os acessos.";
  return "Não foi possível concluir. Tente de novo.";
};

export const formatDate = (locale: Locale, iso: string) => formatDateTime(locale, iso, "short");

/** Prazos de acesso que a empresa pode dar a contador e consultor (dias contados a partir do aceite). */
export const ACCESS_DAYS = [30, 90, 180, 365] as const;

export type AccountantRequest = { tenant: string; email: string; days: number; accessDays: number | null };

/** `acesso` vazio = sem prazo. Qualquer outro valor fora da lista é recusado. */
export function readAccountantInvite(form: FormData): AccountantRequest | null {
  const tenant = form.get("tenant");
  const email = form.get("email");
  const days = Number(form.get("days"));
  const raw = form.get("acesso");
  const accessDays = raw === "" || raw === null ? null : Number(raw);
  if (!isUuid(tenant)) return null;
  if (typeof email !== "string" || email.trim() === "" || email.length > 254) return null;
  if (!VALIDITY_DAYS.some((allowed) => allowed === days)) return null;
  if (accessDays !== null && !ACCESS_DAYS.some((allowed) => allowed === accessDays)) return null;
  return { tenant, email: email.trim().toLowerCase(), days, accessDays };
}

/** Prazo de um vínculo que já existe: vazio tira o prazo. */
export function readDeadline(form: FormData): { tenant: string; member: string; days: number | null } | null {
  const tenant = form.get("tenant");
  const member = form.get("member");
  const raw = form.get("acesso");
  const days = raw === "" || raw === null ? null : Number(raw);
  if (!isUuid(tenant) || !isUuid(member)) return null;
  if (days !== null && !ACCESS_DAYS.some((allowed) => allowed === days)) return null;
  return { tenant, member, days };
}
