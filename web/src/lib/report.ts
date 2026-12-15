import "server-only";

import { headers } from "next/headers";
import { redirect } from "next/navigation";
import { CORRELATION_HEADER, logLine, type LogEvent } from "@/lib/log";

/** Registra uma recusa ou falha com o identificador do pedido. De `error` só saem o código e o status. */
export async function reportFailure(
  operation: string,
  error: { code?: string; status?: number },
  event: LogEvent = "database_error",
): Promise<void> {
  const requestId = (await headers()).get(CORRELATION_HEADER);
  console.error(logLine(event, { operation, code: error.code || error.status, requestId }));
}

/** Para a leitura que não pode seguir: registra e devolve o erro, sem o que o banco disse. */
export async function readFailed(operation: string, error: { code?: string }, message: string): Promise<Error> {
  // Prévia: o que não é simulado vira indisponibilidade explícita, nunca erro genérico nem dado inventado
  if (error.code === "PREVIEW_UNSUPPORTED") redirect("/previa-indisponivel");
  await reportFailure(operation, error);
  return new Error(message);
}
