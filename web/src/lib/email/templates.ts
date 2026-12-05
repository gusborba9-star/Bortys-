/** Avisos por e-mail. Só o fato, a etapa e a empresa: nunca dado do titular. */
export type EmailKind = string;
export type Rendered = { subject: string; html: string; text: string };

export function escapeHtml(s: string): string {
  return s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
}

const STAGES: Record<string, { subject: string; line: string }> = {
  soon: {
    subject: "Há um pedido de titular de dados se aproximando do prazo",
    line: "Há um pedido de titular de dados aberto há 10 dias ou mais, ainda sem resposta.",
  },
  urgent: {
    subject: "Urgente: pedido de titular de dados perto de vencer",
    line: "Há um pedido de titular de dados aberto há 14 dias ou mais e o prazo está muito próximo.",
  },
  overdue: {
    subject: "Prazo vencido: pedido de titular de dados sem resposta",
    line: "Há um pedido de titular de dados com o prazo vencido e ainda sem resposta.",
  },
};

/** null = combinação desconhecida: quem chama trata como falha permanente, nunca envia texto vazio. */
export function renderEmail(
  item: { kind: string; stage: string; tenantName: string },
  opts: { appUrl?: string } = {},
): Rendered | null {
  if (item.kind !== "privacy_due") return null;
  if (!Object.hasOwn(STAGES, item.stage)) return null;
  const st = STAGES[item.stage]!;
  const company = item.tenantName.replace(/[\r\n\t]+/g, " ").trim().slice(0, 120) || "sua empresa";
  const link = opts.appUrl ? `${opts.appUrl}/login` : null;
  const text = [`Empresa: ${company}`, "", st.line, "Entre no painel para ver e responder dentro do prazo.", ...(link ? ["", link] : [])].join("\n");
  const html =
    `<p><strong>Empresa:</strong> ${escapeHtml(company)}</p><p>${escapeHtml(st.line)}</p>` +
    `<p>Entre no painel para ver e responder dentro do prazo.</p>` +
    (link ? `<p><a href="${escapeHtml(link)}">Abrir o painel</a></p>` : "");
  return { subject: st.subject, html, text };
}
