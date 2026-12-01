import "server-only";

import { notFound, redirect } from "next/navigation";
import { platformRole, secondFactor } from "@/lib/data/security";

export type StaffRole = "owner" | "operator" | "support";

/**
 * Porta do painel da Bortys, separada da porta das empresas: para quem não é da equipe a página não
 * existe; quem é precisa do segundo fator nesta sessão. O banco confere tudo de novo a cada chamada.
 */
export async function requireStaff(): Promise<StaffRole> {
  const role = await platformRole();
  if (role === null) notFound();
  if (!(await secondFactor()).confirmed) redirect("/seguranca?aviso=exigido");
  return role as StaffRole;
}
