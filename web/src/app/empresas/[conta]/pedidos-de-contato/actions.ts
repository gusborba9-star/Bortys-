"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { readDecision } from "@/lib/booking";
import { conversionNotice, readConversion } from "@/lib/contact";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const ACTIONS = ["accept", "dismiss", "release"] as const;
const page = (tenant: string) => `/empresas/${tenant}/pedidos-de-contato`;

export async function handleContact(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const id = form.get("id");
  const action = form.get("action");
  if (!isUuid(tenant)) return redirect("/");
  if (!isUuid(id) || typeof action !== "string" || !(ACTIONS as readonly string[]).includes(action)) return redirect(`${page(tenant)}?aviso=invalido`);
  const { error } = await (await createClient()).rpc("handle_public_contact", { p_tenant: tenant, p_id: id, p_action: action });
  const expected = error && ["42501", "22023"].includes(error.code);
  if (error && !expected) await reportFailure("handle_public_contact", error);
  revalidatePath(page(tenant));
  redirect(`${page(tenant)}?aviso=${error ? (error.code === "42501" ? "sem_permissao" : "invalido") : action}`);
}

/** Converte o pedido em cliente + solicitação (+ orçamento em rascunho). Repetir devolve o mesmo resultado. */
export async function convertContact(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) return redirect("/");
  const input = readConversion(form);
  if (!input) return redirect(`${page(tenant)}?aviso=invalido`);
  const { error } = await (await createClient()).rpc("convert_public_contact", {
    p_tenant: input.tenant, p_id: input.id, p_unit: input.unit, p_customer: input.customer, p_new: input.isNew, p_quote: input.quote,
  });
  const notice = conversionNotice(error?.code, error?.message);
  if (error && notice === "invalido" && error.code !== "22023") await reportFailure("convert_public_contact", error);
  revalidatePath(page(tenant));
  redirect(`${page(tenant)}?aba=${notice === "convertido" ? "aceitos" : "novos"}&aviso=${notice}`);
}

/** Confirma ou recusa a reserva do perfil público. Confirmar converte o pedido, vincula o cliente e revalida o horário. */
export async function decideBooking(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  if (!isUuid(tenant)) return redirect("/");
  const input = readDecision(form);
  if (!input) return redirect(`${page(tenant)}?aviso=invalido`);
  const { error } = await (await createClient()).rpc("decide_public_booking", {
    p_tenant: input.tenant, p_id: input.id, p_decision: input.decision, p_customer: input.customer, p_new: input.isNew,
  });
  let notice: string = input.decision === "confirm" ? "reserva_confirmada" : "reserva_recusada";
  if (error) {
    if (error.code === "42501") notice = "sem_permissao";
    else if (error.code === "22023" && /matching customers exist/.test(error.message)) notice = "escolha";
    else if (error.code === "23514") notice = /expired/.test(error.message) ? "reserva_vencida" : "reserva_indisponivel";
    else if (error.code === "22023") notice = "reserva_encerrada";
    else {
      notice = "invalido";
      await reportFailure("decide_public_booking", error);
    }
  }
  revalidatePath(page(tenant));
  revalidatePath(`/empresas/${tenant}/agenda`);
  redirect(`${page(tenant)}?aviso=${notice}`);
}
