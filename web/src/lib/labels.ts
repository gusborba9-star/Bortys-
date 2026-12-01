const ACCOUNT_STATUS: Record<string, string> = {
  provisioning: "Em preparação",
  active: "Conta ativa",
  suspended: "Conta suspensa",
  closed: "Conta encerrada",
};

const UNIT_STATE: Record<string, string> = {
  active: "ativa",
  closing: "em encerramento",
  closed: "encerrada",
};

const MEMBER_STATUS: Record<string, string> = {
  invited: "Convite pendente",
  active: "Ativo",
  suspended: "Suspenso",
  revoked: "Revogado",
};

export const memberStatusLabel = (status: string) => MEMBER_STATUS[status] ?? "Situação desconhecida";
export const accountStatusLabel = (status: string) => ACCOUNT_STATUS[status] ?? "Situação desconhecida";
export const unitStateLabel = (state: string) => UNIT_STATE[state] ?? "situação desconhecida";
