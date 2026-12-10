/** `idempotencyKey`: o mesmo item da fila usa sempre a mesma chave, para o provedor não entregar duas vezes quando o envio foi aceito mas a resposta ou a baixa se perderam. */
export type EmailMessage = { to: string; bcc?: string[]; subject: string; html: string; text: string; idempotencyKey?: string };
export type SendResult = { ok: true } | { ok: false; error: string; retry: boolean };
export interface EmailProvider {
  send(msg: EmailMessage): Promise<SendResult>;
}

type Fetch = typeof fetch;

/** Resend por fetch. Mensagens de erro são fixas: nada do corpo da resposta (pode ter e-mail) é repetido. */
export function resendProvider(opts: { apiKey: string; from: string; fetchImpl?: Fetch; timeoutMs?: number }): EmailProvider {
  const doFetch = opts.fetchImpl ?? fetch;
  return {
    async send(msg) {
      try {
        const res = await doFetch("https://api.resend.com/emails", {
          method: "POST",
          headers: {
            Authorization: `Bearer ${opts.apiKey}`,
            "Content-Type": "application/json",
            ...(msg.idempotencyKey ? { "Idempotency-Key": msg.idempotencyKey } : {}),
          },
          body: JSON.stringify({ from: opts.from, to: [msg.to], ...(msg.bcc && msg.bcc.length > 0 ? { bcc: msg.bcc } : {}), subject: msg.subject, html: msg.html, text: msg.text }),
          signal: AbortSignal.timeout(opts.timeoutMs ?? 8000),
        });
        if (res.ok) return { ok: true };
        const permanent = res.status >= 400 && res.status < 500 && res.status !== 429 && res.status !== 408;
        return { ok: false, error: `provider http ${res.status}`, retry: !permanent };
      } catch {
        return { ok: false, error: "provider unreachable", retry: true };
      }
    },
  };
}
