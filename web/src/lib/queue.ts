/** Regras de leitura da tela da fila de eventos. Quem decide o que pode é o banco. */
import { formatDateTime } from "./i18n/format";
import type { Locale, Message, T } from "./i18n/translate";
import { isUuid } from "./invitations";

export type QueueHealth = "ok" | "late" | "dead" | "stopped";
export type QueueState = "dead" | "retrying";

export type QueueStatus = {
  health: QueueHealth;
  waiting: number;
  retrying: number;
  held: number;
  dead: number;
  oldest_wait_seconds: number;
  last_run_at: string | null;
  last_run_age_seconds: number | null;
  scheduled: boolean;
};

export type QueueEvent = {
  id: string;
  tenant_id: string;
  tenant_name: string;
  event_type: string;
  aggregate_id: string;
  attempts: number;
  occurred_at: string;
  next_attempt_at: string;
  error: string | null;
  held: number;
};

export type Cursor = { at: string; id: string };

const HEALTH: Record<QueueHealth, Message> = {
  ok: "Em dia.",
  late: "Atrasada: há evento esperando há mais de 5 minutos.",
  dead: "Há eventos parados, que só voltam com reprocessamento.",
  stopped: "Parada: o worker não registra uma rodada há mais de 5 minutos.",
};

export const healthLabel = (health: string): Message =>
  Object.hasOwn(HEALTH, health) ? HEALTH[health as QueueHealth] : "Situação desconhecida.";

export function errorLabel(t: T, error: string | null): string {
  if (error === null) return t("sem registro");
  if (error === "hidden") return t("texto não exibido, para não mostrar dado de cliente");
  if (error === "lease expired") return t("o worker não concluiu dentro do prazo");
  return t("código {code}", { code: error });
}

export function waitLabel(t: T, seconds: number): string {
  if (seconds < 60) return t("menos de 1 minuto");
  if (seconds < 3600) return t("{count} min", { count: Math.floor(seconds / 60) });
  if (seconds < 86_400) return t("{count} h", { count: Math.floor(seconds / 3600) });
  const days = Math.floor(seconds / 86_400);
  return days === 1 ? t("1 dia") : t("{count} dias", { count: days });
}

export const formatInstant = (locale: Locale, instant: string) => formatDateTime(locale, instant, "medium");

export const queueState = (value: unknown): QueueState => (value === "tentativas" ? "retrying" : "dead");

const INSTANT = /^(\d{4}-\d{2}-\d{2})T([01]\d|2[0-3]):[0-5]\d:[0-5]\d(\.\d{1,6})?(Z|[+-](0\d|1[0-4]):[0-5]\d)$/;

/** De onde a página seguinte continua. O que não for um instante e um evento legíveis volta ao começo. */
export function readCursor(at: unknown, id: unknown): Cursor | null {
  if (typeof at !== "string" || !isUuid(id)) return null;
  const day = INSTANT.exec(at)?.[1];
  if (day === undefined) return null;
  const parsed = new Date(`${day}T00:00:00Z`);
  // 30 de fevereiro não é dia: o banco recusaria e a página quebraria
  if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== day || day < "2000-01-01") return null;
  return { at, id };
}

export function readReplay(form: FormData): { event: string } | null {
  const event = form.get("event");
  return isUuid(event) ? { event } : null;
}

const NOTICE_BY_ERROR: Record<string, string> = {
  "42501": "negado",
  // o evento deixou de estar parado: alguém reprocessou antes
  "22023": "mudou",
};

export const replayNoticeFor = (code: string | undefined) =>
  Object.hasOwn(NOTICE_BY_ERROR, code ?? "") ? NOTICE_BY_ERROR[code!]! : "falha";
