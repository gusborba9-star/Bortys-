"use server";

import { revalidatePath } from "next/cache";
import { requireUser } from "@/lib/auth/session";
import { readCounterRequest, readLinkRequest } from "@/lib/channel";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { ChannelLinkState, CounterLinkState } from "./channel-state";

export async function createChannelLink(_previous: ChannelLinkState, form: FormData): Promise<ChannelLinkState> {
  await requireUser();
  const request = readLinkRequest(form);
  if (!request) return { error: "Confira o e-mail e o prazo.", created: null };
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("create_customer_link", {
    p_tenant: request.tenant,
    p_customer: request.customer,
    p_email: request.email,
    p_days: request.days,
  });
  const row = (data as { link_token: string; link_expires_at: string }[] | null)?.[0];
  if (error || !row) {
    await reportFailure("create_customer_link", error ?? {});
    return {
      error: error?.code === "53400" ? "Já há vínculos demais para este cliente. Revogue algum." : error?.code === "42501" ? "Você não pode convidar clientes para o canal." : "Não foi possível criar o convite.",
      created: null,
    };
  }
  revalidatePath(`/empresas/${request.tenant}/clientes/${request.customer}`);
  // o código só existe nesta resposta: o banco guarda o resumo dele
  return { error: "", created: { email: request.email, token: row.link_token, expires: row.link_expires_at } };
}

/** Convite de balcão: o profissional gera o QR com o paciente à frente; vale uma vez e por pouco tempo. */
export async function createCounterLink(_previous: CounterLinkState, form: FormData): Promise<CounterLinkState> {
  await requireUser();
  const request = readCounterRequest(form);
  if (!request) return { error: "Confira o prazo.", created: null };
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("create_counter_link", {
    p_tenant: request.tenant,
    p_customer: request.customer,
    p_minutes: request.minutes,
  });
  const row = (data as { link_token: string; link_expires_at: string }[] | null)?.[0];
  if (error || !row) {
    await reportFailure("create_counter_link", error ?? {});
    return {
      error: error?.code === "53400" ? "Já há vínculos demais para este cliente. Revogue algum." : error?.code === "42501" ? "Você não pode convidar clientes para o canal." : "Não foi possível criar o convite.",
      created: null,
    };
  }
  revalidatePath(`/empresas/${request.tenant}/clientes/${request.customer}`);
  return { error: "", created: { token: row.link_token, expires: row.link_expires_at } };
}
