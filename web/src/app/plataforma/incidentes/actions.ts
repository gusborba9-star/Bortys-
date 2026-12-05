"use server";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { requireStaff } from "@/lib/auth/staff";
import { privacyFailure, readIncidentClose, readIncidentNotice, readIncidentOpen, readIncidentTenant } from "@/lib/privacy";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const PAGE = "/plataforma/incidentes";
type Client = Awaited<ReturnType<typeof createClient>>;

/** Mesma porta das demais ações do painel: equipe com segundo fator, envio pelo próprio endereço. */
async function act<T>(
  form: FormData,
  read: (form: FormData) => T | null,
  call: (supabase: Client, input: T) => PromiseLike<{ error: { code?: string } | null }>,
  done: string,
): Promise<never> {
  await requireStaff();
  if ((await headers()).has("x-action-forwarded")) redirect(`${PAGE}?aviso=falha`);
  const input = read(form);
  if (input === null) redirect(`${PAGE}?aviso=invalido`);
  const { error } = await call(await createClient(), input);
  if (error && error.code !== "42501" && error.code !== "22023") await reportFailure("platform_incident", error);
  redirect(`${PAGE}?aviso=${error ? privacyFailure(error.code) : done}`);
}

export async function openIncident(form: FormData): Promise<void> {
  await act(
    form,
    readIncidentOpen,
    (s, i) =>
      s.rpc("platform_open_incident", {
        p_title: i.title,
        p_description: i.description,
        p_severity: i.severity,
        p_aware_at: i.awareAt,
        p_occurred_at: i.occurredAt,
        p_kinds: i.kinds,
      }),
    "incidente",
  );
}

export async function addIncidentTenant(form: FormData): Promise<void> {
  await act(form, readIncidentTenant, (s, i) => s.rpc("platform_incident_add_tenant", { p_incident: i.incident, p_tenant: i.tenant }), "empresa");
}

export async function sendIncidentNotice(form: FormData): Promise<void> {
  await act(
    form,
    readIncidentNotice,
    (s, i) => s.rpc("platform_send_incident_notice", { p_incident: i.incident, p_tenant: i.tenant, p_kind: i.kind, p_summary: i.summary }),
    "aviso_enviado",
  );
}

export async function closeIncident(form: FormData): Promise<void> {
  await act(form, readIncidentClose, (s, i) => s.rpc("platform_close_incident", { p_incident: i.incident, p_note: i.note }), "fechado");
}
