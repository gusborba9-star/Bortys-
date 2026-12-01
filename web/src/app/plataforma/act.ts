import "server-only";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { requireStaff } from "@/lib/auth/staff";
import { moduleNoticeFor, readReason } from "@/lib/modules";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

type Client = Awaited<ReturnType<typeof createClient>>;

/**
 * Toda ação do painel da Bortys passa por aqui: equipe com segundo fator, envio pelo próprio endereço
 * (o limite da hospedagem olha o caminho), pedido legível, motivo escrito e aviso de vocabulário fechado.
 */
export async function staffAct<T>(
  form: FormData,
  read: (form: FormData) => T | null,
  page: (request: T) => string,
  call: (supabase: Client, request: T, reason: string) => PromiseLike<{ error: { code?: string } | null }>,
  noticeFor: (code: string | undefined) => string = moduleNoticeFor,
): Promise<never> {
  await requireStaff();
  if ((await headers()).has("x-action-forwarded")) redirect("/plataforma?aviso=falha");
  const request = read(form);
  if (request === null) redirect("/plataforma?aviso=invalido");
  const back = `${page(request)}?aviso=`;
  const reason = readReason(form);
  if (reason === null) redirect(`${back}motivo`);
  const { error } = await call(await createClient(), request, reason);
  if (error) await reportFailure("platform_action", error);
  redirect(`${back}${error ? noticeFor(error.code) : "salvo"}`);
}
