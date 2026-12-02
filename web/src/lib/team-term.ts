import { isUuid } from "@/lib/invitations";
import type { Message } from "@/lib/i18n/translate";

/** Como a empresa chama a sua equipe: só rótulo, não muda permissão nem regra. */
export const TEAM_TERMS = ["professional", "seller", "caregiver", "technician", "attendant"] as const;
export type TeamTerm = (typeof TEAM_TERMS)[number];

export const TEAM_WORDS: Record<
  TeamTerm,
  { portfolio: Message; without: Message; nobody: Message; responsibles: Message; label: Message }
> = {
  professional: { portfolio: "Carteira por profissional", without: "Clientes sem profissional", nobody: "Nenhum cliente sem profissional.", responsibles: "Profissionais responsáveis", label: "Profissional" },
  seller: { portfolio: "Carteira por vendedor", without: "Clientes sem vendedor", nobody: "Nenhum cliente sem vendedor.", responsibles: "Vendedores responsáveis", label: "Vendedor" },
  caregiver: { portfolio: "Carteira por cuidador", without: "Clientes sem cuidador", nobody: "Nenhum cliente sem cuidador.", responsibles: "Cuidadores responsáveis", label: "Cuidador" },
  technician: { portfolio: "Carteira por técnico", without: "Clientes sem técnico", nobody: "Nenhum cliente sem técnico.", responsibles: "Técnicos responsáveis", label: "Técnico" },
  attendant: { portfolio: "Carteira por atendente", without: "Clientes sem atendente", nobody: "Nenhum cliente sem atendente.", responsibles: "Atendentes responsáveis", label: "Atendente" },
};

export const asTeamTerm = (value: unknown): TeamTerm =>
  TEAM_TERMS.find((term) => term === value) ?? "professional";

export function readTeamTerm(form: FormData): { tenant: string; term: TeamTerm } | null {
  const tenant = form.get("tenant");
  const term = TEAM_TERMS.find((allowed) => allowed === form.get("term"));
  return isUuid(tenant) && term ? { tenant, term } : null;
}
