/** Regras de leitura dos formulários de acompanhamento. Quem decide o que pode é o banco. */
import { isUuid } from "./invitations";
import type { Message } from "./i18n/translate";

export const KINDS = ["contact", "checkin", "return"] as const;
export type Kind = (typeof KINDS)[number];
export const KIND_LABEL: Record<Kind, Message> = { contact: "Contato", checkin: "Verificação", return: "Retorno" };
export const kindLabel = (kind: string): Message | null => (Object.hasOwn(KIND_LABEL, kind) ? KIND_LABEL[kind as Kind] : null);

export const OUTCOMES = ["reached", "no_answer", "returned", "declined", "rescheduled", "other"] as const;
export type Outcome = (typeof OUTCOMES)[number];
export const OUTCOME_LABEL: Record<Outcome, Message> = {
  reached: "Falei com a pessoa",
  no_answer: "Sem resposta",
  returned: "A pessoa voltou",
  declined: "A pessoa recusou",
  rescheduled: "Remarcado",
  other: "Outro desfecho",
};
export const outcomeLabel = (outcome: string | null): Message | null =>
  outcome !== null && Object.hasOwn(OUTCOME_LABEL, outcome) ? OUTCOME_LABEL[outcome as Outcome] : null;

export const MAX_STEPS = 6;

const trimmed = (value: FormDataEntryValue | null, max: number): string | null => {
  if (typeof value !== "string") return null;
  const text = value.trim();
  return text.length >= 1 && text.length <= max ? text : null;
};

const day = (value: FormDataEntryValue | null): string | null =>
  typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value)) ? value : null;

export type Step = { title: string; kind: Kind; offset_days: number };
export type TemplateInput = { tenant: string; template: string | null; name: string; steps: Step[] };

export function readTemplate(form: FormData): TemplateInput | null {
  const tenant = form.get("tenant");
  const template = form.get("template");
  const name = trimmed(form.get("name"), 80);
  if (!isUuid(tenant) || name === null) return null;
  if (template !== null && template !== "" && !isUuid(template)) return null;
  const steps: Step[] = [];
  for (let index = 1; index <= MAX_STEPS; index += 1) {
    const raw = form.get(`title${index}`);
    if (typeof raw !== "string" || raw.trim() === "") continue; // linha em branco: ignorada
    const title = trimmed(raw, 120);
    const kind = KINDS.find((allowed) => allowed === form.get(`kind${index}`));
    const offsetText = form.get(`days${index}`);
    const offset = typeof offsetText === "string" && /^\d{1,3}$/.test(offsetText) ? Number(offsetText) : -1;
    if (title === null || !kind || offset < 0 || offset > 730) return null;
    steps.push({ title, kind, offset_days: offset });
  }
  if (steps.length === 0) return null;
  return { tenant, template: isUuid(template) ? template : null, name, steps };
}

export function readTemplateActive(form: FormData): { tenant: string; template: string; active: boolean } | null {
  const tenant = form.get("tenant");
  const template = form.get("template");
  const active = form.get("active");
  if (!isUuid(tenant) || !isUuid(template) || (active !== "true" && active !== "false")) return null;
  return { tenant, template, active: active === "true" };
}

export function readStart(form: FormData): { tenant: string; customer: string; template: string; start: string | null } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const template = form.get("template");
  const raw = form.get("start");
  const start = raw === null || raw === "" ? null : day(raw);
  if (!isUuid(tenant) || !isUuid(customer) || !isUuid(template)) return null;
  if (raw !== null && raw !== "" && start === null) return null;
  return { tenant, customer, template, start };
}

export function readAddTask(form: FormData): { tenant: string; customer: string; title: string; kind: Kind; due: string } | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const title = trimmed(form.get("title"), 120);
  const kind = KINDS.find((allowed) => allowed === form.get("kind"));
  const due = day(form.get("due"));
  if (!isUuid(tenant) || !isUuid(customer) || title === null || !kind || due === null) return null;
  return { tenant, customer, title, kind, due };
}

export type FinishInput = {
  tenant: string;
  customer: string | null;
  task: string;
  status: "done" | "skipped";
  outcome: Outcome | null;
  note: string | null;
};

export function readFinish(form: FormData): FinishInput | null {
  const tenant = form.get("tenant");
  const task = form.get("task");
  const customer = form.get("customer");
  const status = form.get("status");
  if (!isUuid(tenant) || !isUuid(task)) return null;
  if (customer !== null && customer !== "" && !isUuid(customer)) return null;
  if (status !== "done" && status !== "skipped") return null;
  const note = form.get("note");
  if (note !== null && (typeof note !== "string" || note.length > 500)) return null;
  const outcome = OUTCOMES.find((allowed) => allowed === form.get("outcome")) ?? null;
  if (status === "done" && outcome === null) return null;
  return {
    tenant,
    customer: isUuid(customer) ? customer : null,
    task,
    status,
    outcome: status === "done" ? outcome : null,
    note: typeof note === "string" && note.trim() !== "" ? note.trim() : null,
  };
}

export function readCancel(form: FormData): { tenant: string; customer: string | null; plan: string } | null {
  const tenant = form.get("tenant");
  const plan = form.get("plan");
  const customer = form.get("customer");
  if (!isUuid(tenant) || !isUuid(plan)) return null;
  if (customer !== null && customer !== "" && !isUuid(customer)) return null;
  return { tenant, plan, customer: isUuid(customer) ? customer : null };
}

export function readReassign(form: FormData): { tenant: string; task: string; to: string } | null {
  const tenant = form.get("tenant");
  const task = form.get("task");
  const to = form.get("to");
  return isUuid(tenant) && isUuid(task) && isUuid(to) ? { tenant, task, to } : null;
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  iniciado: { text: "Plano de acompanhamento iniciado.", failed: false },
  registrado: { text: "Tarefa registrada.", failed: false },
  cancelado: { text: "Plano cancelado.", failed: false },
  passada: { text: "Tarefa passada para a outra pessoa.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  parado: { text: "O módulo de clientes está desligado: só consulta.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  repetido: { text: "Já existe um modelo com este nome.", failed: true },
  limite_plano: { text: "Limite atingido: conclua ou cancele planos e tarefas abertos antes.", failed: true },
};

export const followupNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export const followupNoticeFor = (code: string | undefined) =>
  code === "42501" ? "negado" : code === "23505" ? "repetido" : code === "53400" ? "limite_plano" : code === "22023" || code === "23514" ? "invalido" : "falha";
