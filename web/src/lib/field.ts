/** Regras de leitura dos formulários de anexos e de atendimento em campo. Quem decide o que pode é o banco. */
import { isUuid } from "./invitations";
import type { Message } from "./i18n/translate";

export const VISIT_STATUS_LABEL: Record<string, Message> = {
  scheduled: "Agendada",
  in_progress: "Em andamento",
  finished: "Encerrada",
  canceled: "Cancelada",
};
export const visitStatusLabel = (status: string): Message =>
  Object.hasOwn(VISIT_STATUS_LABEL, status) ? VISIT_STATUS_LABEL[status]! : "Agendada";

export const OUTCOMES = ["done", "absent", "refused", "address_not_found", "rescheduled"] as const;
export type Outcome = (typeof OUTCOMES)[number];
export const OUTCOME_LABEL: Record<Outcome, Message> = {
  done: "Atendimento realizado",
  absent: "Cliente ausente",
  refused: "Cliente recusou",
  address_not_found: "Endereço não encontrado",
  rescheduled: "Remarcado",
};
export const outcomeLabel = (outcome: string | null): Message | null =>
  outcome !== null && Object.hasOwn(OUTCOME_LABEL, outcome) ? OUTCOME_LABEL[outcome as Outcome] : null;

export const VISIT_ANSWERS = ["present", "absent"] as const;
export type VisitAnswer = (typeof VISIT_ANSWERS)[number];
export const VISIT_ANSWER_LABEL: Record<VisitAnswer, Message> = {
  present: "Estarei no local",
  absent: "Não estarei no local",
};
export const visitAnswerLabel = (answer: string | null): Message | null =>
  answer !== null && Object.hasOwn(VISIT_ANSWER_LABEL, answer) ? VISIT_ANSWER_LABEL[answer as VisitAnswer] : null;

export const ATTACHMENT_KIND_LABEL: Record<string, Message> = {
  document: "Documento",
  photo: "Foto",
  clinical_report: "Laudo",
  visit_evidence: "Comprovante de visita",
  invoice: "Nota ou recibo",
};
export const attachmentKindLabel = (kind: string): Message =>
  Object.hasOwn(ATTACHMENT_KIND_LABEL, kind) ? ATTACHMENT_KIND_LABEL[kind]! : "Documento";

export const ATTACHMENT_STATUS_LABEL: Record<string, Message> = {
  pending: "Aguardando verificação",
  clean: "Verificado",
  blocked: "Bloqueado pela verificação",
  removed: "Removido",
};
export const attachmentStatusLabel = (status: string): Message =>
  Object.hasOwn(ATTACHMENT_STATUS_LABEL, status) ? ATTACHMENT_STATUS_LABEL[status]! : "Aguardando verificação";

export const NOTE_MAX = 500;
export const GUIDANCE_MAX = 1000;
export const ADDRESS_MAX = 300;
export const REASON_MIN = 3;
export const REASON_MAX = 300;

const text = (value: FormDataEntryValue | null, max: number): string | null | undefined => {
  if (value === null || typeof value !== "string") return null;
  const trimmed = value.trim();
  if (trimmed.length === 0) return null;
  return trimmed.length > max ? undefined : trimmed;
};

export type VisitRef = { tenant: string; customer: string; visit: string };
export function readVisitRef(form: FormData): VisitRef | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const visit = form.get("visit");
  return isUuid(tenant) && isUuid(customer) && isUuid(visit) ? { tenant, customer, visit } : null;
}

/** O campo de data e hora do navegador vale no horário de Brasília (sem horário de verão). */
export function readWhen(value: FormDataEntryValue | null): string | null {
  if (typeof value !== "string" || !/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}$/.test(value)) return null;
  const date = new Date(`${value}:00-03:00`);
  return Number.isNaN(date.getTime()) ? null : date.toISOString();
}

export type ScheduleInput = { tenant: string; customer: string; professional: string; when: string; note: string | null };
export function readSchedule(form: FormData): ScheduleInput | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const professional = form.get("professional");
  const when = readWhen(form.get("when"));
  const note = text(form.get("note"), ADDRESS_MAX);
  if (!isUuid(tenant) || !isUuid(customer) || !isUuid(professional) || !when || note === undefined) return null;
  return { tenant, customer, professional, when, note };
}

export type FinishInput = VisitRef & { outcome: Outcome; note: string | null; guidance: string | null };
export function readFinish(form: FormData): FinishInput | null {
  const ref = readVisitRef(form);
  const outcome = OUTCOMES.find((allowed) => allowed === form.get("outcome"));
  const note = text(form.get("note"), NOTE_MAX);
  const guidance = text(form.get("guidance"), GUIDANCE_MAX);
  if (!ref || !outcome || note === undefined || guidance === undefined) return null;
  if (guidance !== null && outcome !== "done") return null;
  return { ...ref, outcome, note, guidance };
}

export type ReasonInput = VisitRef & { reason: string };
export function readCancel(form: FormData): ReasonInput | null {
  const ref = readVisitRef(form);
  const reason = text(form.get("reason"), REASON_MAX);
  return ref && reason && reason.length >= REASON_MIN ? { ...ref, reason } : null;
}

export type ResolveInput = VisitRef & { note: string | null };
export function readResolve(form: FormData): ResolveInput | null {
  const ref = readVisitRef(form);
  const note = text(form.get("note"), NOTE_MAX);
  return ref && note !== undefined ? { ...ref, note } : null;
}

export type AttachmentRemoveInput = { tenant: string; customer: string; attachment: string; reason: string };
export function readAttachmentRemove(form: FormData): AttachmentRemoveInput | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const attachment = form.get("attachment");
  const reason = text(form.get("reason"), REASON_MAX);
  if (!isUuid(tenant) || !isUuid(customer) || !isUuid(attachment) || !reason || reason.length < REASON_MIN) return null;
  return { tenant, customer, attachment, reason };
}

export type VisitAnswerInput = { link: string; visit: string; answer: VisitAnswer };
export function readVisitAnswer(form: FormData): VisitAnswerInput | null {
  const link = form.get("link");
  const visit = form.get("visit");
  const answer = VISIT_ANSWERS.find((allowed) => allowed === form.get("answer"));
  return isUuid(link) && isUuid(visit) && answer ? { link, visit, answer } : null;
}

export function readVisitConfirm(form: FormData): { link: string; visit: string } | null {
  const link = form.get("link");
  const visit = form.get("visit");
  return isUuid(link) && isUuid(visit) ? { link, visit } : null;
}
