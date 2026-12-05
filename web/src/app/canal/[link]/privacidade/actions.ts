"use server";

import { revalidatePath } from "next/cache";
import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { clientIp, DECLARATION_VERSION, privacyFailure, readBasis, readGuardianDeclaration, readPatientRequest, readReiterate } from "@/lib/privacy";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const page = (link: string) => `/canal/${link}/privacidade`;

function back(link: string, notice: string): never {
  revalidatePath(page(link));
  redirect(`${page(link)}?aviso=${notice}`);
}
function invalid(form: FormData): never {
  const link = form.get("link");
  return redirect(isUuid(link) ? `${page(link)}?aviso=invalido` : "/canal");
}

export async function setBasis(form: FormData): Promise<void> {
  await requireUser();
  const input = readBasis(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_my_channel_basis", { p_link: input.link, p_granted: input.granted });
  if (error) await reportFailure("set_my_channel_basis", error);
  back(input.link, error ? privacyFailure(error.code) : "base");
}

export async function requestRight(form: FormData): Promise<void> {
  await requireUser();
  const input = readPatientRequest(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("request_my_data_right", { p_link: input.link, p_kind: input.kind, p_note: input.note });
  const already = error?.code === "22023" && /already open/.test(error.message ?? "");
  if (error && !already) await reportFailure("request_my_data_right", error);
  back(input.link, already ? "aberto" : error ? privacyFailure(error.code) : "pedido");
}

export async function reiterateRequest(form: FormData): Promise<void> {
  await requireUser();
  const input = readReiterate(form);
  if (!input) invalid(form);
  const supabase = await createClient();
  const { error } = await supabase.rpc("reiterate_my_data_request", { p_request: input.request });
  if (error && error.code !== "22023") await reportFailure("reiterate_my_data_request", error);
  back(input.link, error ? (error.code === "22023" ? "cedo" : privacyFailure(error.code)) : "reiterado");
}

/** O IP vem da hospedagem; sem um IP válido a declaração não é registrada. */
export async function declareGuardian(form: FormData): Promise<void> {
  await requireUser();
  const input = readGuardianDeclaration(form);
  if (!input) invalid(form);
  const ip = clientIp((await headers()).get("x-forwarded-for"));
  if (ip === null) back(input.link, "falha");
  const supabase = await createClient();
  const { error } = await supabase.rpc("declare_guardian", {
    p_link: input.link,
    p_name: input.name,
    p_cpf: input.cpf,
    p_contact: input.contact,
    p_relation: input.relation,
    p_ip: ip,
    p_birth: input.birth,
    p_case_ref: input.caseRef,
    p_version: DECLARATION_VERSION,
  });
  if (error && error.code !== "22023") await reportFailure("declare_guardian", error);
  back(input.link, error ? privacyFailure(error.code) : "declarado");
}
