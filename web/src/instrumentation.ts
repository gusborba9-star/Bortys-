import type { Instrumentation } from "next";
import { CORRELATION_HEADER, logLine } from "@/lib/log";

/** Erro não tratado no servidor. O caminho registrado é o da rota, sem o que veio no endereço. */
export const onRequestError: Instrumentation.onRequestError = (error, request, context) => {
  console.error(
    logLine("request_error", {
      route: context.routePath,
      method: request.method,
      kind: context.routeType,
      digest: (error as { digest?: unknown } | null)?.digest,
      requestId: request.headers[CORRELATION_HEADER],
    }),
  );
};
