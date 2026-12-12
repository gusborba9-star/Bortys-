/** Regras de leitura dos formulários de catálogo e agenda. Quem decide o que pode é o banco. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";

export const ITEM_KINDS = ["service", "product"] as const;
export const BOOKING_STATUS = ["held", "confirmed", "in_progress", "completed", "cancelled", "expired", "no_show"] as const;
/** Estados que ocupam o horário (o mesmo conjunto da restrição de conflito do banco). */
export const BUSY_STATUS = ["held", "confirmed", "in_progress"] as const;

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

export const itemKindLabel = (kind: string): Message =>
  pick({ service: "Serviço", product: "Produto" }, kind, "Outro tipo");

export const bookingStatusLabel = (status: string): Message =>
  pick(
    {
      held: "Reservado (aguarda confirmação)",
      confirmed: "Confirmado",
      in_progress: "Em atendimento",
      completed: "Concluído",
      cancelled: "Cancelado",
      expired: "Reserva vencida",
      no_show: "Cliente não veio",
    },
    status,
    "Situação desconhecida",
  );

/** Para cada situação, o que a pessoa pode fazer a seguir (o banco confere de novo). */
export const NEXT_STATUS: Record<string, { to: string; label: Message }[]> = {
  held: [
    { to: "confirmed", label: "Confirmar" },
    { to: "cancelled", label: "Cancelar" },
  ],
  confirmed: [
    { to: "in_progress", label: "Iniciar atendimento" },
    { to: "no_show", label: "Cliente não veio" },
    { to: "cancelled", label: "Cancelar" },
  ],
  in_progress: [{ to: "completed", label: "Concluir" }],
};

const text = (value: unknown, max: number): string | null =>
  typeof value === "string" && value.trim().length <= max ? value.trim() : null;

const intIn = (value: unknown, min: number, max: number): number | null => {
  if (typeof value !== "string" || !/^\d{1,9}$/.test(value.trim())) return null;
  const n = Number(value);
  return n >= min && n <= max ? n : null;
};

/** "12,50" ou "12.50" → centavos, sem aceitar mais de duas casas nem sinal. */
export function parseMoney(value: unknown): number | null {
  if (typeof value !== "string") return null;
  const m = /^(\d{1,10})(?:[.,](\d{1,2}))?$/.exec(value.trim());
  if (!m) return null;
  return Number(m[1]) * 100 + Number((m[2] ?? "").padEnd(2, "0") || "0");
}

export const formatMoney = (cents: number | string, locale = "pt-BR"): string =>
  new Intl.NumberFormat(locale, { style: "currency", currency: "BRL" }).format(Number(cents) / 100);

export type ItemInput = {
  tenant: string;
  name: string;
  kind: (typeof ITEM_KINDS)[number];
  price: number;
  duration: number | null;
  before: number;
  after: number;
};

export function readItem(form: FormData): ItemInput | null {
  const tenant = form.get("tenant");
  const name = text(form.get("name"), 200);
  const kind = ITEM_KINDS.find((k) => k === form.get("kind"));
  const price = parseMoney(form.get("price"));
  const durationRaw = text(form.get("duration"), 6);
  const duration = durationRaw ? intIn(durationRaw, 1, 10080) : null;
  const before = intIn(String(form.get("before") || "0"), 0, 1440);
  const after = intIn(String(form.get("after") || "0"), 0, 1440);
  if (!isUuid(tenant) || !name || !kind || price === null || before === null || after === null) return null;
  if (durationRaw && duration === null) return null;
  // serviço ocupa agenda: precisa de duração; produto não tem duração nem folga
  if (kind === "service" && duration === null) return null;
  if (kind === "product" && (duration !== null || before || after)) return null;
  return { tenant, name, kind, price, duration, before, after };
}

export type ItemToggle = { tenant: string; id: string; active: boolean };

export function readItemToggle(form: FormData): ItemToggle | null {
  const tenant = form.get("tenant");
  const id = form.get("id");
  const active = form.get("active");
  if (!isUuid(tenant) || !isUuid(id) || (active !== "true" && active !== "false")) return null;
  return { tenant, id, active: active === "true" };
}

export type ResourceInput = { tenant: string; unit: string; name: string };

export function readResource(form: FormData): ResourceInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const name = text(form.get("name"), 200);
  return isUuid(tenant) && isUuid(unit) && name ? { tenant, unit, name } : null;
}

/** "AAAA-MM-DDTHH:mm" do campo de data e hora, sem fuso. */
const LOCAL = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/;

/** Dia do calendário "AAAA-MM-DD" válido, ou null. */
export function readDay(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!m) return null;
  const d = new Date(Date.UTC(+m[1]!, +m[2]! - 1, +m[3]!));
  return d.getUTCFullYear() === +m[1]! && d.getUTCMonth() === +m[2]! - 1 && d.getUTCDate() === +m[3]! ? value : null;
}

/** Quanto o fuso está à frente do UTC naquele instante, em minutos. */
function offsetMinutes(utcMs: number, tz: string): number {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: tz, hourCycle: "h23", year: "numeric", month: "2-digit", day: "2-digit",
    hour: "2-digit", minute: "2-digit", second: "2-digit",
  }).formatToParts(new Date(utcMs));
  const g = (type: string) => Number(parts.find((p) => p.type === type)!.value);
  return (Date.UTC(g("year"), g("month") - 1, g("day"), g("hour"), g("minute"), g("second")) - utcMs) / 60000;
}

/** Horário de parede no fuso da empresa → instante (ISO UTC). Horário inexistente ou repetido vira null. */
export function localToIso(local: unknown, tz: string): string | null {
  if (typeof local !== "string") return null;
  const m = LOCAL.exec(local);
  if (!m) return null;
  const [y, mo, d, h, mi] = m.slice(1).map(Number) as [number, number, number, number, number];
  const wall = Date.UTC(y, mo - 1, d, h, mi);
  const check = new Date(wall);
  if (check.getUTCMonth() !== mo - 1 || check.getUTCDate() !== d || h > 23 || mi > 59) return null;
  try {
    const guess = wall - offsetMinutes(wall, tz) * 60000;
    const fixed = wall - offsetMinutes(guess, tz) * 60000;
    if (fixed !== guess) return null;
    // confere de volta: a hora de parede do instante tem de ser a pedida
    return offsetMinutes(fixed, tz) * 60000 + fixed === wall ? new Date(fixed).toISOString() : null;
  } catch {
    return null;
  }
}

/** Início e fim (UTC) do dia de parede no fuso da empresa. */
export function dayBounds(day: string, tz: string): { from: string; to: string } | null {
  const from = localToIso(`${day}T00:00`, tz);
  const next = new Date(Date.parse(`${day}T00:00:00Z`) + 86400000).toISOString().slice(0, 10);
  const to = localToIso(`${next}T00:00`, tz);
  return from && to ? { from, to } : null;
}

export type BookingInput = {
  tenant: string;
  unit: string;
  resource: string;
  customer: string;
  item: string;
  start: string;
  hold: boolean;
};

export function readBooking(form: FormData, tz: string): BookingInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const resource = form.get("resource");
  const customer = form.get("customer");
  const item = form.get("item");
  const start = localToIso(form.get("start"), tz);
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(resource) || !isUuid(customer) || !isUuid(item) || !start) return null;
  return { tenant, unit, resource, customer, item, start, hold: form.get("hold") === "on" };
}

export type StatusInput = { tenant: string; id: string; to: string };

export function readBookingStatus(form: FormData): StatusInput | null {
  const tenant = form.get("tenant");
  const id = form.get("id");
  const to = BOOKING_STATUS.find((s) => s === form.get("to"));
  return isUuid(tenant) && isUuid(id) && to ? { tenant, id, to } : null;
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  ocupado: { text: "Esse horário já está ocupado neste recurso. Escolha outro.", failed: true },
  vencida: { text: "A reserva venceu. Faça uma nova.", failed: true },
  passou: { text: "Esse passo não é permitido para a situação atual.", failed: true },
  semservico: { text: "Esse serviço não está disponível para agendar.", failed: true },
  servicoincompativel: { text: "O serviço deste agendamento não é o do pacote. Registre o serviço do pacote no agendamento para reservar.", failed: true },
};

export const operationsNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

/** 23P01 = conflito de horário; 42501 = sem permissão; 23514/22023/23502/23503 = dado ou passo inválido. */
export const operationsNoticeFor = (code: string | undefined, message = ""): string =>
  code === "42501" ? "negado"
  : code === "23P01" ? "ocupado"
  : code === "23514" && /expired/.test(message) ? "vencida"
  : code === "23514" && /service does not match|has no service/.test(message) ? "servicoincompativel"
  : code === "23514" || code === "22023" || code === "23502" || code === "23503" ? "invalido"
  : "falha";
