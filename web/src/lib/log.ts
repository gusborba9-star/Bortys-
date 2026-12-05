/**
 * Registro do servidor: uma linha em JSON por ocorrência, só com campos de forma conhecida.
 * Mensagem de erro, endereço com parâmetros, e-mail e motivo nunca entram: o que não cabe na forma some.
 */

/** Liga o pedido no app ao que o banco grava por causa dele. Quem o escreve é o proxy. */
export const CORRELATION_HEADER = "x-correlation-id";

const SHAPES = {
  operation: /^[a-z_]{1,64}$/,
  code: /^[A-Za-z0-9_]{1,40}$/,
  route: /^\/[A-Za-z0-9_\/[\]().-]{0,200}$/,
  method: /^[A-Z]{1,10}$/,
  kind: /^[a-z]{1,16}$/,
  digest: /^[A-Za-z0-9_@-]{1,64}$/,
  requestId: /^[A-Za-z0-9-]{8,64}$/,
} as const;

export type LogEvent = "request_error" | "database_error" | "auth_error" | "worker_error";
export type LogFields = Partial<Record<keyof typeof SHAPES, unknown>>;

export function logLine(event: LogEvent, fields: LogFields, now = new Date()): string {
  const line: Record<string, string> = { time: now.toISOString(), level: "error", event };
  for (const [name, shape] of Object.entries(SHAPES)) {
    const raw = fields[name as keyof typeof SHAPES];
    const value = typeof raw === "number" ? String(raw) : raw;
    if (typeof value === "string" && shape.test(value)) line[name] = value;
  }
  return JSON.stringify(line);
}
