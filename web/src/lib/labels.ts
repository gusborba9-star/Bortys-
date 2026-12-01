import type { Message } from "./i18n/translate";

const ACCOUNT_STATUS: Record<string, Message> = {
  provisioning: "Em preparação",
  active: "Conta ativa",
  suspended: "Conta suspensa",
  closed: "Conta encerrada",
};

const UNIT_STATE: Record<string, Message> = {
  active: "ativa",
  closing: "em encerramento",
  closed: "encerrada",
};

const MEMBER_STATUS: Record<string, Message> = {
  invited: "Convite pendente",
  active: "Ativo",
  suspended: "Suspenso",
  revoked: "Revogado",
};

export const memberStatusLabel = (status: string): Message => MEMBER_STATUS[status] ?? "Situação desconhecida";
export const accountStatusLabel = (status: string): Message => ACCOUNT_STATUS[status] ?? "Situação desconhecida";
export const unitStateLabel = (state: string): Message => UNIT_STATE[state] ?? "situação desconhecida";
