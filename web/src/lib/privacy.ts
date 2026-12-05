/** Regras de leitura dos formulários de privacidade, dependentes e incidentes. Quem decide o que pode é o banco. */
import { isUuid } from "./invitations";
import type { Message } from "./i18n/translate";

export const REQUEST_KINDS = ["access", "correction", "export", "deletion"] as const;
export type RequestKind = (typeof REQUEST_KINDS)[number];
export const REQUEST_KIND_LABEL: Record<RequestKind, Message> = {
  access: "Saber quais dados a empresa tem",
  correction: "Corrigir meus dados",
  export: "Receber uma cópia dos meus dados",
  deletion: "Excluir meus dados",
};
export const requestKindLabel = (kind: string): Message =>
  Object.hasOwn(REQUEST_KIND_LABEL, kind) ? REQUEST_KIND_LABEL[kind as RequestKind] : "Pedido";
export const NOTE_MAX = 500;

export const DONE_REASONS = ["answered", "corrected", "exported"] as const;
export const REFUSAL_REASONS = ["identity_unconfirmed", "no_data", "legal_hold", "other"] as const;
export const RESOLUTION_LABEL: Record<string, Message> = {
  answered: "Respondido",
  corrected: "Corrigido",
  exported: "Cópia entregue",
  erased: "Dados excluídos",
  identity_unconfirmed: "Identidade não confirmada",
  no_data: "Não há dados do titular",
  legal_hold: "Guarda exigida por lei",
  other: "Outro motivo",
};
export const resolutionLabel = (code: string | null): Message | null =>
  code !== null && Object.hasOwn(RESOLUTION_LABEL, code) ? RESOLUTION_LABEL[code]! : null;

export const ALERT_LABEL: Record<string, Message> = {
  ok: "No prazo",
  soon: "Dia 10: atenção ao prazo",
  urgent: "Dia 14: vence amanhã",
  overdue: "Prazo excedido",
};
export const alertLabel = (alert: string): Message => (Object.hasOwn(ALERT_LABEL, alert) ? ALERT_LABEL[alert]! : "No prazo");

export const SOURCE_LABEL: Record<string, Message> = { channel: "Pelo canal", counter: "No balcão" };
export const sourceLabel = (source: string): Message => (Object.hasOwn(SOURCE_LABEL, source) ? SOURCE_LABEL[source]! : "No balcão");

/** O que o paciente vê do pedido: nada de «atrasado», só o estado neutro e o caminho para reiterar. */
export const STATE_LABEL: Record<string, Message> = {
  open: "Em análise pela empresa",
  overdue: "Em análise: o prazo estimado foi excedido",
  done: "Atendido",
  refused: "Respondido sem atendimento",
};
export const stateLabel = (state: string): Message => (Object.hasOwn(STATE_LABEL, state) ? STATE_LABEL[state]! : "Em análise pela empresa");

export const RETENTION_CLASS_LABEL: Record<string, Message> = {
  clinical: "Registro clínico",
  attendance: "Registro de atendimento",
  administrative: "Registro administrativo",
  access_trail: "Trilha de acesso",
  fiscal: "Registro fiscal",
  accessory: "Dados acessórios (contato, preferências)",
  marketing: "Comunicação de marketing",
};
export const retentionClassLabel = (code: string): Message =>
  Object.hasOwn(RETENTION_CLASS_LABEL, code) ? RETENTION_CLASS_LABEL[code]! : "Registro";
export const RETENTION_FROM_LABEL: Record<string, Message> = {
  last_record: "contados do último registro",
  end_of_relationship: "contados do fim da relação",
  event: "contados do próprio evento",
  request: "apagados a pedido do titular",
  revocation: "até a retirada do consentimento",
};
export const retentionFromLabel = (code: string): Message =>
  Object.hasOwn(RETENTION_FROM_LABEL, code) ? RETENTION_FROM_LABEL[code]! : "contados do próprio evento";

export const SECTORS = ["health", "other"] as const;
export const SECTOR_LABEL: Record<(typeof SECTORS)[number], Message> = {
  health: "Saúde (a base é a tutela da saúde, sem consentimento para o cuidado)",
  other: "Outra área (o canal depende de consentimento específico)",
};

export const GUARDIAN_RELATIONS = ["parent", "legal_guardian", "curator"] as const;
export type GuardianRelation = (typeof GUARDIAN_RELATIONS)[number];
export const GUARDIAN_RELATION_LABEL: Record<GuardianRelation, Message> = {
  parent: "Pai ou mãe",
  legal_guardian: "Responsável legal (tutor)",
  curator: "Curador (adulto sob curatela)",
};
export const guardianRelationLabel = (relation: string): Message =>
  Object.hasOwn(GUARDIAN_RELATION_LABEL, relation) ? GUARDIAN_RELATION_LABEL[relation as GuardianRelation] : "Responsável";
export const GUARDIAN_END_LABEL: Record<string, Message> = {
  adult: "Maioridade",
  revoked: "Encerrada pela empresa",
  replaced: "Trocada por nova declaração",
  erased: "Exclusão dos dados",
};
export const guardianEndLabel = (reason: string | null): Message | null =>
  reason !== null && Object.hasOwn(GUARDIAN_END_LABEL, reason) ? GUARDIAN_END_LABEL[reason]! : null;

/** Texto fixo da declaração; a versão vai junto com o registro. */
export const DECLARATION_VERSION = "decl-1";
export const DECLARATION_TEXT: Message =
  "Declaro, sob as penas da lei, que sou pai, mãe ou responsável legal pelo(a) menor/dependente indicado(a) neste cadastro e que possuo plena capacidade legal para autorizar o acompanhamento e o tratamento de seus dados pessoais neste canal.";

export const INCIDENT_SEVERITIES = ["low", "medium", "high", "critical"] as const;
export const SEVERITY_LABEL: Record<(typeof INCIDENT_SEVERITIES)[number], Message> = {
  low: "Baixa",
  medium: "Média",
  high: "Alta",
  critical: "Crítica",
};
export const severityLabel = (severity: string): Message =>
  Object.hasOwn(SEVERITY_LABEL, severity) ? SEVERITY_LABEL[severity as keyof typeof SEVERITY_LABEL] : "Média";
export const INCIDENT_KINDS = ["contact", "clinical", "guardian", "credentials", "financial", "other"] as const;
export const INCIDENT_KIND_LABEL: Record<(typeof INCIDENT_KINDS)[number], Message> = {
  contact: "Contato",
  clinical: "Clínico",
  guardian: "Responsável",
  credentials: "Credenciais",
  financial: "Financeiro",
  other: "Outro",
};
export const NOTICE_KINDS = ["preliminary", "update", "final"] as const;
export const NOTICE_KIND_LABEL: Record<(typeof NOTICE_KINDS)[number], Message> = {
  preliminary: "Aviso preliminar",
  update: "Atualização",
  final: "Aviso final",
};
export const noticeKindLabel = (kind: string): Message =>
  Object.hasOwn(NOTICE_KIND_LABEL, kind) ? NOTICE_KIND_LABEL[kind as keyof typeof NOTICE_KIND_LABEL] : "Aviso";
export const DEADLINE_LABEL: Record<string, Message> = {
  ok: "No prazo",
  soon: "Faltam menos de 6 h",
  overdue: "Prazo de 24 h excedido",
  noticed: "Todas as empresas avisadas",
  closed: "Encerrado",
};
export const deadlineLabel = (state: string): Message => (Object.hasOwn(DEADLINE_LABEL, state) ? DEADLINE_LABEL[state]! : "No prazo");

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  pedido: { text: "Pedido registrado. A empresa tem até 15 dias corridos para responder.", failed: false },
  reiterado: { text: "Pedido reiterado. A empresa foi avisada de novo.", failed: false },
  cedo: { text: "Ainda não dá para reiterar: espere o prazo estimado passar. Se já passou, tente de novo amanhã.", failed: true },
  aberto: { text: "Você já tem um pedido igual em análise.", failed: true },
  base: { text: "Escolha salva.", failed: false },
  declarado: { text: "Declaração registrada. O canal está liberado.", failed: false },
  registrado: { text: "Pedido registrado.", failed: false },
  respondido: { text: "Pedido respondido.", failed: false },
  excluido: { text: "Exclusão feita: o contato foi apagado e o histórico ficou trancado pelo prazo legal.", failed: false },
  pendencia: { text: "Ainda há atendimento, orçamento, ordem de serviço ou reserva em aberto: conclua ou cancele antes de excluir.", failed: true },
  setor: { text: "Tipo da empresa salvo.", failed: false },
  contato: { text: "Contato do encarregado salvo.", failed: false },
  confirmado: { text: "Recebimento do aviso confirmado.", failed: false },
  nascimento: { text: "Data de nascimento salva.", failed: false },
  curatela: { text: "Representação legal atualizada.", failed: false },
  conferido: { text: "Documento do responsável conferido.", failed: false },
  encerrado: { text: "Responsável desvinculado.", failed: false },
  aviso_enviado: { text: "Aviso enviado à empresa.", failed: false },
  incidente: { text: "Incidente registrado. O prazo de 24 horas conta da ciência.", failed: false },
  fechado: { text: "Incidente encerrado.", failed: false },
  empresa: { text: "Empresa registrada no incidente.", failed: false },
  limite: { text: "Muitos pedidos em pouco tempo. Tente de novo em instantes.", failed: true },
  negado: { text: "Você não tem permissão para isso.", failed: true },
  invalido: { text: "Confira os campos e tente de novo.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
};
export function privacyNotice(key: string | string[] | undefined): { text: Message; failed: boolean } | null {
  const value = Array.isArray(key) ? key[0] : key;
  return value !== undefined && Object.hasOwn(NOTICES, value) ? NOTICES[value]! : null;
}
/** Código de erro do banco → aviso. */
export const privacyFailure = (code: string | undefined): string =>
  code === "42501" ? "negado" : code === "22023" || code === "23514" ? "invalido" : code === "53400" ? "limite" : "falha";

const text = (form: FormData, name: string, max: number): string | null => {
  const value = form.get(name);
  if (typeof value !== "string") return null;
  const trimmed = value.trim().replaceAll("\0", "");
  return trimmed.length >= 1 && trimmed.length <= max ? trimmed : null;
};
const optional = (form: FormData, name: string, max: number): string | null | undefined => {
  const value = form.get(name);
  if (value === null || (typeof value === "string" && value.trim() === "")) return null;
  return text(form, name, max) ?? undefined;
};
const uuid = (form: FormData, name: string): string | null => {
  const value = form.get(name);
  return isUuid(value) ? value : null;
};

export function digitsOf(value: string): string {
  return value.replace(/\D/g, "");
}
/** CPF com dígitos verificadores; o banco confere de novo. */
export function isCpf(value: string): boolean {
  const cpf = digitsOf(value);
  if (!/^\d{11}$/.test(cpf) || /^(\d)\1{10}$/.test(cpf)) return false;
  const digit = (len: number) => {
    let sum = 0;
    for (let i = 0; i < len; i += 1) sum += Number(cpf[i]) * (len + 1 - i);
    const rest = (sum * 10) % 11;
    return rest === 10 ? 0 : rest;
  };
  return digit(9) === Number(cpf[9]) && digit(10) === Number(cpf[10]);
}
const DATE = /^(\d{4})-(\d{2})-(\d{2})$/;
export function isDate(value: unknown): value is string {
  if (typeof value !== "string") return false;
  const m = DATE.exec(value);
  if (!m) return false;
  const d = new Date(Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3])));
  return d.getUTCFullYear() === Number(m[1]) && d.getUTCMonth() === Number(m[2]) - 1 && d.getUTCDate() === Number(m[3]) && Number(m[1]) >= 1900;
}
/** O primeiro endereço de quem chamou, como a hospedagem informa; `null` se não for um IP válido. */
export function clientIp(forwarded: string | null): string | null {
  const first = (forwarded ?? "").split(",")[0]?.trim() ?? "";
  const v4 = /^(\d{1,3})\.(\d{1,3})\.(\d{1,3})\.(\d{1,3})$/.exec(first);
  if (v4) return v4.slice(1).every((n) => Number(n) <= 255) ? first : null;
  return /^[0-9a-fA-F:]{2,45}$/.test(first) && first.includes(":") && !first.includes(":::") ? first : null;
}

export function readPatientRequest(form: FormData): { link: string; kind: RequestKind; note: string | null } | null {
  const link = uuid(form, "link");
  const kind = form.get("kind");
  const note = optional(form, "note", NOTE_MAX);
  if (!link || typeof kind !== "string" || !(REQUEST_KINDS as readonly string[]).includes(kind) || note === undefined) return null;
  return { link, kind: kind as RequestKind, note };
}
export function readReiterate(form: FormData): { link: string; request: string } | null {
  const link = uuid(form, "link");
  const request = uuid(form, "request");
  return link && request ? { link, request } : null;
}
export function readBasis(form: FormData): { link: string; granted: boolean } | null {
  const link = uuid(form, "link");
  const granted = form.get("granted");
  return link && (granted === "on" || granted === "off") ? { link, granted: granted === "on" } : null;
}
export function readGuardianDeclaration(
  form: FormData,
): { link: string; name: string; cpf: string; contact: string; relation: GuardianRelation; birth: string | null; caseRef: string | null } | null {
  const link = uuid(form, "link");
  const name = text(form, "name", 120);
  const contact = text(form, "contact", 120);
  const relation = form.get("relation");
  const cpf = text(form, "cpf", 20);
  const birthRaw = optional(form, "birth", 10);
  const caseRef = optional(form, "case_ref", 80);
  if (!link || !name || name.length < 3 || !contact || contact.length < 3 || !cpf || !isCpf(cpf)) return null;
  if (typeof relation !== "string" || !(GUARDIAN_RELATIONS as readonly string[]).includes(relation)) return null;
  if (birthRaw === undefined || caseRef === undefined || (birthRaw !== null && !isDate(birthRaw))) return null;
  if (relation === "curator" && (caseRef === null || caseRef.length < 3)) return null;
  // sem marcar a declaração, nada é enviado
  if (form.get("declare") !== "on") return null;
  return { link, name, cpf: digitsOf(cpf), contact, relation: relation as GuardianRelation, birth: birthRaw, caseRef };
}

export function readRegister(form: FormData): { tenant: string; customer: string; kind: RequestKind; note: string | null } | null {
  const tenant = uuid(form, "tenant");
  const customer = uuid(form, "customer");
  const kind = form.get("kind");
  const note = optional(form, "note", NOTE_MAX);
  if (!tenant || !customer || typeof kind !== "string" || !(REQUEST_KINDS as readonly string[]).includes(kind) || note === undefined) return null;
  return { tenant, customer, kind: kind as RequestKind, note };
}
export function readResolve(form: FormData): { tenant: string; request: string; outcome: "done" | "refused"; reason: string; note: string | null } | null {
  const tenant = uuid(form, "tenant");
  const request = uuid(form, "request");
  const outcome = form.get("outcome");
  const reason = form.get("reason");
  const note = optional(form, "note", NOTE_MAX);
  if (!tenant || !request || typeof reason !== "string" || note === undefined) return null;
  if (outcome === "done" && (DONE_REASONS as readonly string[]).includes(reason)) return { tenant, request, outcome, reason, note };
  if (outcome === "refused" && (REFUSAL_REASONS as readonly string[]).includes(reason)) {
    return note === null ? null : { tenant, request, outcome, reason, note };
  }
  return null;
}
export function readErasure(form: FormData): { tenant: string; request: string } | null {
  const tenant = uuid(form, "tenant");
  const request = uuid(form, "request");
  // exclusão não se faz por engano: a pessoa confirma marcando a caixa
  return tenant && request && form.get("confirm") === "on" ? { tenant, request } : null;
}
export function readSector(form: FormData): { tenant: string; sector: string } | null {
  const tenant = uuid(form, "tenant");
  const sector = form.get("sector");
  return tenant && typeof sector === "string" && (SECTORS as readonly string[]).includes(sector) ? { tenant, sector } : null;
}
export function readContact(form: FormData): { tenant: string; email: string | null } | null {
  const tenant = uuid(form, "tenant");
  const raw = form.get("email");
  if (!tenant || typeof raw !== "string") return null;
  const email = raw.trim().toLowerCase();
  if (email === "") return { tenant, email: null };
  return email.length <= 254 && /^[^@\s]+@[^@\s]+\.[^@\s]+$/.test(email) ? { tenant, email } : null;
}
export function readNoticeAck(form: FormData): { tenant: string; notice: string } | null {
  const tenant = uuid(form, "tenant");
  const notice = uuid(form, "notice");
  return tenant && notice ? { tenant, notice } : null;
}
export function readBirth(form: FormData): { tenant: string; customer: string; birth: string } | null {
  const tenant = uuid(form, "tenant");
  const customer = uuid(form, "customer");
  const birth = form.get("birth");
  return tenant && customer && isDate(birth) ? { tenant, customer, birth } : null;
}
export function readRepresentation(form: FormData): { tenant: string; customer: string; on: boolean } | null {
  const tenant = uuid(form, "tenant");
  const customer = uuid(form, "customer");
  const on = form.get("on");
  return tenant && customer && (on === "on" || on === "off") ? { tenant, customer, on: on === "on" } : null;
}
export function readGuardianConfirm(form: FormData): { tenant: string; customer: string; guardian: string } | null {
  const tenant = uuid(form, "tenant");
  const customer = uuid(form, "customer");
  const guardian = uuid(form, "guardian");
  return tenant && customer && guardian ? { tenant, customer, guardian } : null;
}
export function readGuardianEnd(form: FormData): { tenant: string; customer: string } | null {
  const tenant = uuid(form, "tenant");
  const customer = uuid(form, "customer");
  return tenant && customer ? { tenant, customer } : null;
}

/** Data e hora «de parede» de Brasília (UTC-3, sem horário de verão desde 2019) → instante ISO. */
export function brasiliaToIso(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const m = /^(\d{4})-(\d{2})-(\d{2})T(\d{2}):(\d{2})$/.exec(value);
  if (!m || !isDate(`${m[1]}-${m[2]}-${m[3]}`) || Number(m[4]) > 23 || Number(m[5]) > 59) return null;
  const ms = Date.UTC(Number(m[1]), Number(m[2]) - 1, Number(m[3]), Number(m[4]) + 3, Number(m[5]));
  return Number.isFinite(ms) ? new Date(ms).toISOString() : null;
}
export function readIncidentOpen(
  form: FormData,
): { title: string; description: string; severity: string; awareAt: string; occurredAt: string | null; kinds: string[] } | null {
  const title = text(form, "title", 140);
  const description = text(form, "description", 2000);
  const severity = form.get("severity");
  const awareAt = brasiliaToIso(form.get("aware_at"));
  const occurredRaw = form.get("occurred_at");
  const occurredAt = typeof occurredRaw === "string" && occurredRaw.trim() !== "" ? brasiliaToIso(occurredRaw) : null;
  const kinds = form.getAll("kinds").filter((k): k is string => typeof k === "string" && (INCIDENT_KINDS as readonly string[]).includes(k));
  if (!title || title.length < 3 || !description || description.length < 10 || awareAt === null) return null;
  if (typeof severity !== "string" || !(INCIDENT_SEVERITIES as readonly string[]).includes(severity)) return null;
  if (typeof occurredRaw === "string" && occurredRaw.trim() !== "" && occurredAt === null) return null;
  return { title, description, severity, awareAt, occurredAt, kinds: [...new Set(kinds)] };
}
export function readIncidentTenant(form: FormData): { incident: string; tenant: string } | null {
  const incident = uuid(form, "incident");
  const tenant = uuid(form, "tenant");
  return incident && tenant ? { incident, tenant } : null;
}
export function readIncidentNotice(form: FormData): { incident: string; tenant: string; kind: string; summary: string } | null {
  const incident = uuid(form, "incident");
  const tenant = uuid(form, "tenant");
  const kind = form.get("kind");
  const summary = text(form, "summary", 1500);
  if (!incident || !tenant || !summary || summary.length < 10) return null;
  return typeof kind === "string" && (NOTICE_KINDS as readonly string[]).includes(kind) ? { incident, tenant, kind, summary } : null;
}
export function readIncidentClose(form: FormData): { incident: string; note: string } | null {
  const incident = uuid(form, "incident");
  const note = text(form, "note", 2000);
  return incident && note && note.length >= 3 ? { incident, note } : null;
}
