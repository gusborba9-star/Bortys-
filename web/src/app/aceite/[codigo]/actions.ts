"use server";

import { redirect } from "next/navigation";
import { publicErrorCode, readChange, readHash, readKey, readSignerName, readToken } from "@/lib/closing";
import { reportFailure } from "@/lib/report";
import { createAnonymousClient } from "@/lib/supabase/anon";

const back = (token: string, notice?: string): never => redirect(notice ? `/aceite/${token}?aviso=${notice}` : `/aceite/${token}`);

/**
 * O aceite do cliente, sem login. Só o formato é conferido aqui; quem decide se vale (link ativo, proposta atual, validade,
 * versão que o cliente viu, uma única vez) é o banco. O app declara ao banco o endereço e o navegador de quem aceitou
 * (ver `client-evidence.ts`): é indício de correlação, não prova de identidade.
 */
export async function acceptProposal(form: FormData): Promise<void> {
  const token = readToken(form.get("token"));
  if (!token) return redirect("/");
  const name = readSignerName(form.get("name"));
  const proposalHash = readHash(form.get("proposal_hash"));
  const termsRaw = form.get("terms_hash");
  const termsHash = termsRaw === "" || termsRaw === null ? null : readHash(termsRaw);
  const key = readKey(form.get("key"));
  if (!name || !proposalHash || (termsRaw && !termsHash) || !key || form.get("consent") !== "on") return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient({ evidence: true })).rpc("acceptance_accept", {
    p_token: token, p_name: name, p_proposal_hash: proposalHash, p_terms_hash: termsHash, p_consent: true, p_key: key,
  });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("acceptance_accept", error);
    return back(token, "falha");
  }
  const result = data as { ok?: boolean; error?: string } | null;
  if (result?.ok === true) return back(token);
  // link inexistente, vencido ou revogado: a mesma página "indisponível" de sempre, sem dizer qual
  if (result?.error === "unavailable") return back(token);
  return back(token, publicErrorCode(result?.error));
}

/** Pedido de ajuste do cliente: um recado curto para a empresa, sem alterar a proposta. */
export async function requestChange(form: FormData): Promise<void> {
  const token = readToken(form.get("token"));
  if (!token) return redirect("/");
  const message = readChange(form.get("message"));
  const key = readKey(form.get("key"));
  if (!message || !key) return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient()).rpc("acceptance_request_change", { p_token: token, p_message: message, p_key: key });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("acceptance_request_change", error);
    return back(token, "falha");
  }
  const result = data as { ok?: boolean; error?: string } | null;
  if (result?.ok === true) return back(token, "ajuste");
  if (result?.error === "unavailable") return back(token);
  return back(token, publicErrorCode(result?.error));
}

/**
 * O cliente pede para pagar o sinal. O valor não vem daqui: o banco usa o saldo do recebível do orçamento deste link. Voltar do
 * provedor não prova nada; o recebível só muda por evento assinado do provedor.
 */
export async function requestDepositPayment(form: FormData): Promise<void> {
  const token = readToken(form.get("token"));
  if (!token) return redirect("/");
  const key = readKey(form.get("key"));
  if (!key) return back(token, "invalido");
  const { data, error } = await (await createAnonymousClient()).rpc("acceptance_request_payment", { p_token: token, p_key: key });
  if (error) {
    if (error.code === "53400") return back(token, "muitos");
    await reportFailure("acceptance_request_payment", error);
    return back(token, "falha");
  }
  const result = data as { ok?: boolean; error?: string } | null;
  if (result?.ok === true) return back(token, "pagar");
  if (result?.error === "unavailable") return back(token);
  return back(token, publicErrorCode(result?.error));
}
