"use server";

import { headers } from "next/headers";
import { notFound, redirect } from "next/navigation";
import { platformRole, secondFactor } from "@/lib/data/security";
import { isUuid } from "@/lib/invitations";
import { mfaNoticeFor, readCode } from "@/lib/mfa";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { EnrollState } from "./state";

const FAILED: EnrollState = { error: "Não foi possível começar. Tente de novo em instantes.", pending: null };

export async function startEnrollment(): Promise<EnrollState> {
  if ((await platformRole()) === null) notFound();
  const factor = await secondFactor();
  // trocar o fator de quem já tem um não se faz por aqui
  if (factor.active) redirect("/seguranca");
  const supabase = await createClient();
  // um cadastro largado no meio não pode ficar valendo ao lado do novo
  for (const factorId of factor.unfinished) {
    const { error } = await supabase.auth.mfa.unenroll({ factorId });
    if (error) {
      await reportFailure("remove_factor", error, "auth_error");
      return FAILED;
    }
  }
  const { data, error } = await supabase.auth.mfa.enroll({
    factorType: "totp",
    issuer: "Bortys",
    friendlyName: `bortys-${Date.now().toString(36)}`,
  });
  if (error) {
    await reportFailure("enroll_factor", error, "auth_error");
    return FAILED;
  }
  return {
    error: "",
    pending: { factor: data.id, secret: data.totp.secret, uri: data.totp.uri, image: data.totp.qr_code },
  };
}

export async function confirmCode(form: FormData): Promise<void> {
  if ((await platformRole()) === null) notFound();
  // o limite de tentativas da hospedagem olha o caminho: envio repassado de outro endereço não vale
  if ((await headers()).has("x-action-forwarded")) redirect("/seguranca?aviso=codigo");
  const factorId = form.get("factor");
  const code = readCode(form.get("code"));
  if (!isUuid(factorId)) redirect("/seguranca?aviso=falha");
  const back = `/seguranca?fator=${factorId}&aviso=`;
  if (!code) redirect(`${back}codigo`);
  const supabase = await createClient();
  const { error } = await supabase.auth.mfa.challengeAndVerify({ factorId, code });
  if (error) {
    await reportFailure("verify_code", error, "auth_error");
    redirect(`${back}${mfaNoticeFor(error.status)}`);
  }
  redirect("/seguranca?aviso=confirmado");
}
