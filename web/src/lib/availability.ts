/** Configuração da disponibilidade da agenda: leitura dos formulários. O banco confere tudo de novo. */
import { isUuid } from "./invitations";
import { dayBounds } from "./operations";

export type HourRow = { weekday: number; opens: string; closes: string };
const CLOCK = /^([01]\d|2[0-3]):[0-5]\d$/;
export const WEEKDAYS = ["Domingo", "Segunda", "Terça", "Quarta", "Quinta", "Sexta", "Sábado"] as const;

/** Uma janela por dia da semana: `h{d}_open` e `h{d}_close`; vazio = fechado. `null` se algum horário for inválido. */
export function readHours(form: FormData): HourRow[] | null {
  const rows: HourRow[] = [];
  for (let weekday = 0; weekday < 7; weekday += 1) {
    const opens = form.get(`h${weekday}_open`);
    const closes = form.get(`h${weekday}_close`);
    if (typeof opens !== "string" || typeof closes !== "string") return null;
    if (opens === "" && closes === "") continue;
    if (!CLOCK.test(opens) || !CLOCK.test(closes) || opens >= closes) return null;
    rows.push({ weekday, opens, closes });
  }
  return rows;
}

export type PolicyInput = { unit: string; mode: "request" | "book"; hold: number; notice: number; advance: number; step: number };
const whole = (value: FormDataEntryValue | null, min: number, max: number): number | null => {
  if (typeof value !== "string" || !/^\d{1,5}$/.test(value)) return null;
  const n = Number(value);
  return n >= min && n <= max ? n : null;
};

export function readPolicy(form: FormData): PolicyInput | null {
  const unit = form.get("unit");
  const mode = form.get("mode");
  const hold = whole(form.get("hold"), 5, 1440);
  const notice = whole(form.get("notice"), 0, 20160);
  const advance = whole(form.get("advance"), 1, 365);
  const step = whole(form.get("step"), 5, 240);
  if (!isUuid(unit) || (mode !== "request" && mode !== "book") || hold === null || notice === null || advance === null || step === null) return null;
  return { unit, mode, hold, notice, advance, step };
}

export const readServiceMode = (form: FormData): { item: string; mode: "off" | "request" | "book" | null } | null => {
  const item = form.get("item");
  const mode = form.get("mode");
  if (!isUuid(item) || typeof mode !== "string") return null;
  if (mode === "") return { item, mode: null };
  return mode === "off" || mode === "request" || mode === "book" ? { item, mode } : null;
};

export type ResourceInput = { unit: string; resource: string; label: string; items: string[] };
export function readResourceBooking(form: FormData): ResourceInput | null {
  const unit = form.get("unit");
  const resource = form.get("resource");
  const label = form.get("label");
  const items = form.getAll("items");
  if (!isUuid(unit) || !isUuid(resource) || typeof label !== "string" || label.trim().length > 60) return null;
  if (label.trim() !== "" && label.trim().length < 2) return null;
  if (!items.every((i): i is string => isUuid(i)) || new Set(items).size !== items.length) return null;
  return { unit, resource, label: label.trim(), items };
}

/** Ausência por dias inteiros no fuso da empresa: do início de «de» ao início do dia seguinte a «até». */
export function readAbsence(form: FormData, tz: string): { unit: string; resource: string | null; from: string; to: string; reason: string } | null {
  const unit = form.get("unit");
  const resource = form.get("resource") ?? "";
  const from = form.get("from");
  const until = form.get("until");
  const reason = typeof form.get("reason") === "string" ? (form.get("reason") as string).trim() : "";
  if (!isUuid(unit) || typeof resource !== "string" || (resource !== "" && !isUuid(resource)) || typeof from !== "string" || typeof until !== "string") return null;
  if (reason.length > 120 || until < from) return null;
  const start = dayBounds(from, tz);
  const end = dayBounds(until, tz);
  if (!start || !end) return null;
  return { unit, resource: resource || null, from: start.from, to: end.to, reason };
}
