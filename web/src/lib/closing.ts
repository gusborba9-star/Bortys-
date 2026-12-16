import { safeCheckoutUrl } from "@/lib/payments/contract";
import { isUuid } from "@/lib/invitations";
import type { Message } from "@/lib/i18n/translate";

/**
 * Fechamento: o que a tela precisa saber e nada além disso. Tudo aqui é função pura (testável sem banco).
 * Nenhuma regra de negócio mora aqui: o banco decide; a tela só traduz o que ele devolve.
 */

/** O código do Link de Aceite: 64 caracteres hexadecimais, o mesmo formato que o banco aceita. */
export const TOKEN = /^[0-9a-f]{64}$/;
/** A rota do cliente: `/aceite/<um segmento>`. Mais de um segmento, ou segmento vazio, não é rota (nunca vira porta aberta). */
export const isAcceptancePath = (pathname: string): boolean => /^\/aceite\/[^/]+$/.test(pathname);
export const readToken = (value: unknown): string | null => (typeof value === "string" && TOKEN.test(value) ? value : null);

/** Fases do Fechamento. Não são lineares: a ordem só organiza a leitura. */
export const STAGES = ["proposal", "acceptance", "formalization", "payment", "effectuation", "conclusion"] as const;
export type Stage = (typeof STAGES)[number];
export const STAGE_LABEL: Record<Stage, Message> = {
  proposal: "Proposta",
  acceptance: "Aceite",
  formalization: "Formalização",
  payment: "Pagamento",
  effectuation: "Efetivação",
  conclusion: "Conclusão",
};

export type ClosingStatus = {
  proposal: { state: string; id: string | null; version: number | null; issued_at: string | null; quote_status: string; total_cents: number | string; valid_until: string | null };
  link: { active: boolean; expires_at: string | null; opened_at: string | null; views: number | null };
  acceptance: { done: boolean; at: string | null; channel: string | null; signer: string | null };
  formalization: { done: boolean; at: string | null; source: string | null };
  payment: { total_cents: number | string; paid_cents: number | string; requested: boolean };
  effectuation: { done: boolean; at: string | null; work_order_id: string | null; work_order_status: string | null };
  conclusion: { done: boolean };
  requirements: {
    required: { acceptance: boolean; formalization: boolean; deposit: boolean };
    met: { acceptance: boolean; formalization: boolean; deposit: boolean };
    unmet: string[];
    ready: boolean;
    unmet_for_order: string[];
    ready_for_order: boolean;
  };
};

/** Estado de cada fase para as etiquetas: "done" (feita), "now" (é a vez), "todo" (ainda não), "skip" (a política não exige e não houve). */
export type StageState = "done" | "now" | "todo" | "skip";
export function stageStates(s: ClosingStatus): Record<Stage, StageState> {
  const has = s.proposal.state === "current";
  const req = s.requirements.required;
  const out: Record<Stage, StageState> = {
    proposal: has ? "done" : "now",
    acceptance: s.acceptance.done ? "done" : has ? "now" : "todo",
    formalization: s.formalization.done ? "done" : req.formalization && s.acceptance.done ? "now" : req.formalization ? "todo" : "skip",
    payment: s.requirements.met.deposit ? "done" : req.deposit && s.effectuation.done ? "now" : req.deposit ? "todo" : "skip",
    effectuation: s.effectuation.done ? "done" : s.acceptance.done || (!req.acceptance && has) ? "now" : "todo",
    conclusion: s.conclusion.done ? "done" : s.effectuation.done ? "now" : "todo",
  };
  return out;
}

export const EVENT_LABEL: Record<string, Message> = {
  proposal_issued: "Proposta emitida",
  proposal_superseded: "Proposta substituída por uma nova versão",
  proposal_withdrawn: "Proposta retirada",
  link_created: "Link de Aceite gerado",
  link_revoked: "Link de Aceite revogado",
  link_opened: "Cliente abriu o link pela primeira vez",
  link_shared: "Link compartilhado (declarado pela equipe)",
  link_unavailable: "Cliente tentou abrir um link que já não vale",
  change_requested: "Cliente pediu um ajuste",
  accepted: "Aceite registrado",
  formalized: "Formalização registrada",
  effectuated: "Orçamento efetivado",
  order_created: "Ordem de serviço criada",
};
export const eventLabel = (kind: string): Message => EVENT_LABEL[kind] ?? "Registro";

export const ACTOR_LABEL: Record<string, Message> = { staff: "Equipe", customer: "Cliente", system: "Sistema" };

export type LinkRow = {
  id: string; proposal_id: string; version: number; created_at: string; expires_at: string; revoked_at: string | null;
  revoked_reason: string | null; views: number; opened_at: string | null; blocked_count: number; blocked_at: string | null;
  state: "active" | "expired" | "revoked" | "used" | "closed"; shares: number; last_shared_at: string | null; last_shared_how: string | null;
};
export const LINK_STATE_LABEL: Record<LinkRow["state"], Message> = {
  active: "Ativo", expired: "Vencido", revoked: "Revogado", used: "Usado no aceite", closed: "Encerrado",
};

/** Como a equipe diz que compartilhou. É uma declaração dela: o Bortys não enviou nada. */
export const SHARE_HOW = ["copy", "native_share", "whatsapp_link", "email_link", "sms_link", "qr", "other"] as const;
export type ShareHow = (typeof SHARE_HOW)[number];
export const readShareHow = (v: unknown): ShareHow | null => (SHARE_HOW as readonly string[]).includes(v as string) ? (v as ShareHow) : null;
export const SHARE_LABEL: Record<ShareHow, Message> = {
  copy: "Copiou o link", native_share: "Compartilhou pelo aparelho", whatsapp_link: "Abriu o WhatsApp",
  email_link: "Abriu o e-mail", sms_link: "Abriu as mensagens", qr: "Mostrou o QR", other: "Outro meio",
};

/** Sinais de atenção do quadro, do mais urgente ao menos. */
export const ATTENTION_LABEL: Record<string, Message> = {
  change_requested: "O cliente pediu um ajuste",
  accepted_waiting: "Aceito: falta efetivar",
  stalled: "Aberto há dias, sem aceite",
  expiring: "A validade acaba em breve",
  dead_link_visited: "O cliente tentou abrir um link que já não vale",
};
export const ATTENTION_ORDER = ["change_requested", "accepted_waiting", "dead_link_visited", "stalled", "expiring"] as const;

export const WAITING_LABEL: Record<string, Message> = {
  proposal: "Emitir a proposta", acceptance: "Aguardando o aceite do cliente", effectuation: "Efetivar o orçamento",
  order: "Abrir a ordem de serviço", execution: "Em execução",
};

export type BoardRow = {
  quote_id: string; customer_id: string; status: string; total_cents: number | string; valid_until: string | null; created_at: string;
  proposed: boolean; accepted: boolean; accepted_at: string | null; formalized: boolean; effectuated: boolean; has_order: boolean;
  concluded: boolean; views: number; link_active: boolean; blocked_attempts: number; waiting_on: string;
  change_requested: boolean; opened_at: string | null; attention: string | null;
};
/** Linhas que pedem ação vêm primeiro (mais urgente antes); o resto mantém a ordem do banco (mais recente primeiro). */
export function rankBoard(rows: BoardRow[]): BoardRow[] {
  const rank = (r: BoardRow) => {
    const i = r.attention ? (ATTENTION_ORDER as readonly string[]).indexOf(r.attention) : -1;
    return i < 0 ? ATTENTION_ORDER.length : i;
  };
  return rows.map((r, i) => ({ r, i })).sort((x, y) => rank(x.r) - rank(y.r) || x.i - y.i).map((x) => x.r);
}

/**
 * Texto de convite para o cliente. O Bortys não envia: a equipe copia ou abre o aplicativo dela com este texto pronto.
 * Nada de valor, item ou dado do cliente na mensagem: só o nome da empresa e o link.
 */
export function inviteText(company: string, url: string): string {
  return `${company}: sua proposta está pronta. Veja e aceite por aqui: ${url}`;
}
export function whatsappHref(text: string): string {
  return `https://wa.me/?text=${encodeURIComponent(text)}`;
}
export function mailtoHref(subject: string, text: string): string {
  return `mailto:?subject=${encodeURIComponent(subject)}&body=${encodeURIComponent(text)}`;
}
export function smsHref(text: string): string {
  return `sms:?&body=${encodeURIComponent(text)}`;
}

/** Endereço público do link: o do app configurado (APP_URL) ou, na falta, o do próprio pedido. Sem barra dupla. */
export function acceptanceUrl(origin: string, token: string): string {
  return `${origin.replace(/\/+$/, "")}/aceite/${token}`;
}
/** Só aceita origem simples (sem caminho, usuário nem consulta): https, ou http apenas para a própria máquina (desenvolvimento e teste). */
export function safeOrigin(value: string | null | undefined): string | null {
  if (!value) return null;
  try {
    const u = new URL(value);
    const local = u.protocol === "http:" && (u.hostname === "localhost" || u.hostname === "127.0.0.1" || u.hostname === "[::1]");
    const ok = u.protocol === "https:" || local;
    return ok && !u.username && !u.password && u.pathname === "/" && !u.search && !u.hash ? u.origin : null;
  } catch {
    return null;
  }
}

/** Avisos das telas do Fechamento. Erro do banco vira aviso sem repetir a mensagem dele. */
const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  proposta: { text: "Proposta emitida.", failed: false },
  retirada: { text: "Proposta retirada.", failed: false },
  revogado: { text: "Link revogado.", failed: false },
  compartilhado: { text: "Registrado como compartilhado. Isso é uma anotação sua: o Bortys não enviou nenhuma mensagem.", failed: false },
  aceito: { text: "Aceite registrado.", failed: false },
  formalizado: { text: "Formalização registrada.", failed: false },
  efetivado: { text: "Orçamento efetivado.", failed: false },
  sinal: { text: "Sinal cobrado.", failed: false },
  termos: { text: "Termos salvos.", failed: false },
  regras: { text: "Regras salvas.", failed: false },
  negado: { text: "Seu acesso não permite esta ação.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  estado: { text: "Esse passo não é possível na situação atual do orçamento.", failed: true },
  muitos: { text: "Há links ativos demais para esta proposta. Revogue algum antes de gerar outro.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
};
export const closingNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;
export function closingNoticeFor(code: string | undefined): string {
  if (code === "42501") return "negado";
  if (code === "22023") return "invalido";
  if (code === "55000" || code === "23514") return "estado";
  if (code === "53400") return "muitos";
  return "falha";
}

export type TermsInput = { tenant: string; title: string; body: string };
const clean = (v: unknown, max: number) =>
  typeof v === "string" ? v.replace(/\r\n/g, "\n").replace(/[\u0000-\u0008\u000b\u000c\u000e-\u001f\u007f]/g, "").trim().slice(0, max) : "";
export function readTerms(form: FormData): TermsInput | null {
  const tenant = form.get("tenant");
  const title = clean(form.get("title"), 120);
  const body = clean(form.get("body"), 20000);
  return isUuid(tenant) && title.length >= 2 && body.length >= 10 ? { tenant, title, body } : null;
}

export type PolicyInput = { tenant: string; acceptance: boolean; formalization: boolean; deposit: boolean; auto: boolean; days: number };
export function readPolicy(form: FormData): PolicyInput | null {
  const tenant = form.get("tenant");
  const raw = form.get("days");
  if (!isUuid(tenant) || typeof raw !== "string" || !/^\d{1,2}$/.test(raw.trim())) return null;
  const days = Number(raw);
  if (days < 1 || days > 30) return null;
  const on = (k: string) => form.get(k) === "on";
  return { tenant, acceptance: on("acceptance"), formalization: on("formalization"), deposit: on("deposit"), auto: on("auto"), days };
}

export const ASSISTED_VIA = ["presencial", "telefone", "mensagem", "documento"] as const;
export type AssistedVia = (typeof ASSISTED_VIA)[number];
export const VIA_LABEL: Record<AssistedVia, Message> = {
  presencial: "Pessoalmente", telefone: "Por telefone", mensagem: "Por mensagem", documento: "Documento assinado",
};

export type AssistedInput = { tenant: string; unit: string; quote: string; proposal: string; signer: string; via: AssistedVia; note: string };
export function readAssisted(form: FormData): AssistedInput | null {
  const tenant = form.get("tenant"), unit = form.get("unit"), quote = form.get("quote"), proposal = form.get("proposal");
  const signer = clean(form.get("signer"), 80).replace(/\s+/g, " ");
  const via = form.get("via");
  const note = clean(form.get("note"), 500);
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(quote) || !isUuid(proposal) || signer.length < 2) return null;
  if (!(ASSISTED_VIA as readonly string[]).includes(via as string)) return null;
  return { tenant, unit, quote, proposal, signer, via: via as AssistedVia, note };
}

/** Texto do pedido de ajuste do cliente: de 3 a 500 caracteres, sem caracteres de controle (quebra de linha vale). */
export function readChange(value: unknown): string | null {
  const v = clean(value, 500);
  return v.length >= 3 ? v : null;
}
/** Nome de quem aceita: de 2 a 80 caracteres. */
export function readSignerName(value: unknown): string | null {
  const v = clean(value, 80).replace(/\s+/g, " ");
  return v.length >= 2 ? v : null;
}
/** Chave de idempotência do formulário público: a mesma que o banco aceita. */
export const KEY = /^[A-Za-z0-9_-]{22,64}$/;
export const readKey = (v: unknown): string | null => (typeof v === "string" && KEY.test(v) ? v : null);
export const HASH = /^[0-9a-f]{64}$/;
export const readHash = (v: unknown): string | null => (typeof v === "string" && HASH.test(v) ? v : null);

/** Resposta pública do aceite → aviso na página. Nada além de códigos fixos volta para a URL. */
export const PUBLIC_NOTICES: Record<string, { text: Message; failed: boolean }> = {
  invalido: { text: "Confira o nome e marque a ciência para aceitar.", failed: true },
  mudou: { text: "A proposta mudou enquanto você a lia. Leia de novo antes de aceitar.", failed: true },
  encerrada: { text: "Esta proposta não está mais aberta para aceite.", failed: true },
  vencida: { text: "A validade desta proposta acabou.", failed: true },
  muitos: { text: "Muitas tentativas. Espere um pouco e tente de novo.", failed: true },
  falha: { text: "Não foi possível concluir agora. Tente de novo em instantes.", failed: true },
  ajuste: { text: "Pedido enviado. A empresa verá o seu recado.", failed: false },
  limite: { text: "O limite de pedidos de ajuste desta proposta foi atingido. Fale com a empresa.", failed: true },
  pagar: { text: "Pedido registrado. Assim que o endereço de pagamento estiver pronto, ele aparece aqui.", failed: false },
  sem_provedor: { text: "O pagamento online ainda não está disponível nesta empresa. Combine a forma de pagamento com ela.", failed: true },
  pago: { text: "O sinal já está pago. Obrigado.", failed: false },
  sem_sinal: { text: "Não há sinal a pagar por este link.", failed: true },
};
export const publicNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(PUBLIC_NOTICES, code) ? PUBLIC_NOTICES[code]! : null;
export function publicErrorCode(error: unknown): string {
  return error === "changed" ? "mudou" : error === "closed" ? "encerrada" : error === "expired" ? "vencida" : error === "limit" ? "limite"
    : error === "no_provider" ? "sem_provedor" : error === "paid" ? "pago" : error === "no_deposit" ? "sem_sinal" : "invalido";
}

/** O sinal como o cliente o vê: valor e estado vêm do recebível; o endereço de pagamento, do provedor. Nenhum id interno. */
export type DepositView = {
  ok: true; state: "none" | "open" | "partial" | "paid"; amount_cents?: number | string; total_cents?: number | string; currency?: string;
  due_on?: string; provider?: "ready" | "missing";
  attempt?: { status: string; live: boolean; checkout_url: string | null; expires_at: string | null } | null;
};
export function readDeposit(data: unknown): DepositView | null {
  const d = data as Partial<DepositView> | null;
  if (!d || d.ok !== true || !d.state || !["none", "open", "partial", "paid"].includes(d.state)) return null;
  const url = d.attempt?.checkout_url;
  // só endereço https chega ao link da página: o banco já recusa o resto, e aqui se confere de novo
  if (d.attempt && url && !safeCheckoutUrl(url)) d.attempt = { ...d.attempt, checkout_url: null };
  return d as DepositView;
}

/** Linha da proposta como o cliente a vê (o que o banco congelou). */
export type ProposalContent = {
  company: string; unit: string; customer: string | null; currency: string; total_cents: number | string; valid_until: string | null;
  lines: { description: string; quantity: number | string; unit_price_cents: number | string; subtotal_cents: number | string }[];
  terms: { version: number; title: string; body: string; hash: string } | null;
};
export type PublicView = {
  ok: true; can_accept: boolean; accepted: boolean; accepted_at: string | null; signer: string | null; reference: string | null;
  change_requests: number; expires_at: string; proposal_hash: string; terms_hash: string | null; proposal: ProposalContent;
};
export function readPublicView(data: unknown): PublicView | null {
  const d = data as Partial<PublicView> | null;
  if (!d || d.ok !== true || typeof d.proposal_hash !== "string" || !d.proposal || !Array.isArray(d.proposal.lines)) return null;
  return d as PublicView;
}

/** Resultado do orçamento (receita, cobrado, recebido, custo, margem). Custo e margem só existem com estoque e permissão. */
export type ClosingResult = {
  quote_status: string; order_status: string | null; concluded: boolean;
  revenue_cents: number | string; billed_cents: number | string; paid_cents: number | string; open_cents: number | string;
  cost_cents: number | string | null; margin_cents: number | string | null; margin_pct: number | string | null;
};
export function readResult(data: unknown): ClosingResult | null {
  const d = data as Partial<ClosingResult> | null;
  if (!d || typeof d !== "object" || typeof d.quote_status !== "string" || d.revenue_cents === undefined || d.paid_cents === undefined) return null;
  return d as ClosingResult;
}
/**
 * O que o resultado diz de verdade: com a ordem em andamento o resultado é PARCIAL (o custo ainda pode subir); a margem só
 * aparece quando o custo é conhecido. Nunca se calcula margem aqui: ela vem do banco.
 */
export function resultReading(r: ClosingResult): { partial: boolean; hasMargin: boolean; collectedPct: number | null } {
  const billed = Number(r.billed_cents);
  return {
    partial: !r.concluded,
    hasMargin: r.margin_cents !== null && r.margin_cents !== undefined,
    collectedPct: billed > 0 ? Math.min(100, Math.round((Number(r.paid_cents) / billed) * 100)) : null,
  };
}
