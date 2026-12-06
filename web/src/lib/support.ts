/** Regras de leitura da tela «Suporte da Bortys». Quem decide o que pode é o banco. */
import { isUuid } from "./invitations";
import type { Message } from "./i18n/translate";

export const MAX_HOURS = 72;
export const HOUR_CHOICES = [1, 4, 24, 72] as const;
export const REASON_MIN = 10;
export const REASON_MAX = 500;

export const STATUS_LABEL: Record<string, Message> = {
  requested: "Pedido aguardando sua resposta",
  granted: "Liberado",
  denied: "Recusado",
  revoked: "Revogado",
};
export const supportStatusLabel = (status: string, active: boolean): Message =>
  status === "granted" && !active ? "Prazo encerrado" : Object.hasOwn(STATUS_LABEL, status) ? STATUS_LABEL[status]! : "Registro";

const uuid = (form: FormData, name: string): string | null => {
  const value = form.get(name);
  return isUuid(value) ? value : null;
};

export function readGrant(form: FormData): { tenant: string; hours: number; reason: string | null; request: string | null } | null {
  const tenant = uuid(form, "tenant");
  const hours = Number(form.get("hours"));
  if (!tenant || !Number.isInteger(hours) || hours < 1 || hours > MAX_HOURS) return null;
  const request = uuid(form, "request");
  if (form.get("request") && !request) return null;
  const raw = form.get("reason");
  const reason = typeof raw === "string" ? raw.trim().replaceAll("\0", "") : "";
  // sem pedido do suporte, a proprietária diz o motivo da liberação
  if (!request && (reason.length < REASON_MIN || reason.length > REASON_MAX)) return null;
  return { tenant, hours, reason: request ? null : reason, request };
}
export function readDecision(form: FormData, field: "request" | "access"): { tenant: string; id: string } | null {
  const tenant = uuid(form, "tenant");
  const id = uuid(form, field);
  return tenant && id ? { tenant, id } : null;
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  liberado: { text: "Acesso liberado ao suporte pelo prazo escolhido.", failed: false },
  recusado: { text: "Pedido recusado.", failed: false },
  revogado: { text: "Acesso revogado: o suporte não vê mais nada.", failed: false },
  ja_liberado: { text: "Já existe um acesso liberado. Revogue antes de liberar de novo.", failed: true },
  desatualizado: { text: "Esse pedido ou acesso não está mais disponível.", failed: true },
  negado: { text: "Só a proprietária pode decidir sobre o acesso do suporte.", failed: true },
  invalido: { text: "Confira o prazo e o motivo e tente de novo.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
};
export function supportNotice(key: string | string[] | undefined): { text: Message; failed: boolean } | null {
  const value = Array.isArray(key) ? key[0] : key;
  return value !== undefined && Object.hasOwn(NOTICES, value) ? NOTICES[value]! : null;
}
/** Código de erro do banco → aviso. «Já liberado» e «não existe» chegam os dois como 22023: a mensagem separa. */
export const supportFailure = (code: string | undefined, message?: string): string =>
  code === "42501" ? "negado" : code === "22023" ? (message?.includes("already") ? "ja_liberado" : message?.includes("unknown") ? "desatualizado" : "invalido") : code === "23514" ? "invalido" : "falha";
