/** Regras de leitura dos formulários de módulos. Quem decide o que pode é o banco. */
import { formatDateOnly } from "./i18n/format";
import type { Locale, Message, T } from "./i18n/translate";
import { isUuid } from "./invitations";

export const LIFECYCLE = ["designed", "implemented", "tested", "security_reviewed", "homologated", "released"] as const;
export const ROLLOUTS = ["none", "allowlist", "general"] as const;

export type Lifecycle = (typeof LIFECYCLE)[number];
export type Rollout = (typeof ROLLOUTS)[number];
export type ModuleState = "unavailable" | "suspended" | "not_entitled" | "disabled" | "blocked" | "active";

/** A situação de um módulo numa empresa, como o banco a decide. */
export type ModuleRow = {
  module_key: string;
  name: string;
  state: ModuleState;
  enabled: boolean;
  entitled: boolean;
  entitled_until: string | null;
  /** só no painel da Bortys */
  rollout: Rollout | null;
  /** só no painel da Bortys */
  allowlisted: boolean | null;
  waiting_on: string[];
  required_by: string[];
};

/** Um direito avulso visto pela empresa. */
export type FeatureRow = {
  feature_key: string;
  name: string;
  description: string;
  module_key: string;
  available: boolean;
  source: "default" | "company" | "module";
  valid_until: string | null;
};

/** Um direito avulso visto pela Bortys: padrão, exceção da empresa e motivo. */
export type StaffFeatureRow = {
  feature_key: string;
  name: string;
  module_key: string;
  default_on: boolean;
  available: boolean;
  override_granted: boolean | null;
  override_until: string | null;
  override_reason: string | null;
  changed_at: string | null;
};

/** Um direito avulso no catálogo da Bortys. */
export type FeatureCatalogRow = {
  feature_key: string;
  name: string;
  module_key: string;
  default_on: boolean;
  overrides: number;
};

export type CatalogModule = {
  module_key: string;
  name: string;
  lifecycle: Lifecycle;
  rollout: Rollout;
  suspended: boolean;
  depends_on: string[];
  tenants_enabled: number;
};

const label =
  (table: Record<string, Message>) =>
  (key: string): Message =>
    Object.hasOwn(table, key) ? table[key]! : "Situação desconhecida";

/** O que a empresa lê. */
export const companyStateLabel = label({
  active: "Ativo.",
  disabled: "Desligado.",
  blocked: "Parado: um módulo de que este depende não está ativo.",
  suspended: "Suspenso pela Bortys. Os registros continuam guardados.",
  not_entitled: "Fora do direito contratado. Fale com a Bortys.",
  unavailable: "Indisponível no momento. Os registros continuam guardados.",
});

/** O que a equipe da Bortys lê. */
export const staffStateLabel = label({
  active: "Ativo",
  disabled: "Desligado",
  blocked: "Parado por dependência",
  suspended: "Suspenso",
  not_entitled: "Sem direito vigente",
  unavailable: "Não oferecido a esta empresa",
});

export const lifecycleLabel = label({
  designed: "Desenhado",
  implemented: "Implementado",
  tested: "Testado",
  security_reviewed: "Segurança revisada",
  homologated: "Homologado",
  released: "Liberado",
});

export const rolloutLabel = label({
  none: "Ninguém",
  allowlist: "Só empresas piloto",
  general: "Toda empresa com direito",
});

/** As etapas vizinhas: avança-se uma por vez; a tela também volta uma por vez. */
export function neighbours(lifecycle: Lifecycle): { next: Lifecycle | null; previous: Lifecycle | null } {
  const at = LIFECYCLE.indexOf(lifecycle);
  return { next: LIFECYCLE[at + 1] ?? null, previous: at > 0 ? LIFECYCLE[at - 1]! : null };
}

const ZONE = "America/Sao_Paulo";
export const formatDay = (locale: Locale, instant: string) => formatDateOnly(locale, instant);
/** AAAA-MM-DD de um instante, no horário de Brasília. */
export const today = (now = new Date()) => new Intl.DateTimeFormat("en-CA", { timeZone: ZONE }).format(now);

export function entitlementLabel(t: T, row: Pick<ModuleRow, "entitled" | "entitled_until">): string {
  const date = row.entitled_until ? formatDay(t.locale, row.entitled_until) : null;
  if (row.entitled) return date ? t("Direito até {date}", { date }) : t("Direito sem término");
  return date ? t("Direito encerrado em {date}", { date }) : t("Sem direito");
}

// ───────── formulários ─────────

const KEY = /^[a-z][a-z0-9_]{0,62}$/;
/** controle, exceto quebra de linha e tabulação */
const CONTROL = /[^\P{Cc}\n\r\t]/u;

const text = (form: FormData, name: string) => {
  const value = form.get(name);
  return typeof value === "string" ? value : null;
};

const among = <T extends string>(options: readonly T[], value: string | null): T | null =>
  options.find((option) => option === value) ?? null;

const flag = (value: string | null) => (value === "true" ? true : value === "false" ? false : null);

const moduleKey = (form: FormData) => {
  const value = text(form, "module");
  return value !== null && KEY.test(value) ? value : null;
};

/** O motivo que fica na trilha de auditoria: de 5 a 2000 caracteres. */
export function readReason(form: FormData): string | null {
  const raw = text(form, "reason");
  if (raw === null || raw.length > 4000 || CONTROL.test(raw)) return null;
  const reason = raw.replace(/\r\n?/g, "\n").trim();
  const length = [...reason].length;
  return length >= 5 && length <= 2000 ? reason : null;
}

export function readToggle(form: FormData) {
  const tenant = form.get("tenant");
  const key = moduleKey(form);
  const enabled = flag(text(form, "enabled"));
  return isUuid(tenant) && key !== null && enabled !== null ? { tenant, module: key, enabled } : null;
}

const END_OF_DAY = "T23:59:59-03:00";
const FEATURE_KEY = /^[a-z][a-z_]*[.][a-z][a-z_]*$/;
const featureKey = (form: FormData) => {
  const key = text(form, "feature");
  return key !== null && FEATURE_KEY.test(key) ? key : null;
};

/** Exceção de direito por empresa: ligar, desligar ou voltar ao padrão; validade só para ligar ou desligar. */
export function readFeatureGrant(form: FormData, now = new Date()) {
  const tenant = form.get("tenant");
  const feature = featureKey(form);
  const choice = among(["on", "off", "default"] as const, text(form, "choice"));
  if (!isUuid(tenant) || feature === null || choice === null) return null;
  if (choice === "default") return { tenant, feature, granted: null, until: null };
  const granted = choice === "on";
  const day = text(form, "until") ?? "";
  if (day === "") return { tenant, feature, granted, until: null };
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const parsed = new Date(`${day}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== day) return null;
  if (day <= today(now) || day > "2100-12-31") return null;
  return { tenant, feature, granted, until: `${day}${END_OF_DAY}` };
}

/** Padrão do recurso para as empresas sem exceção. */
export function readFeatureDefault(form: FormData) {
  const feature = featureKey(form);
  const on = flag(text(form, "on"));
  return feature !== null && on !== null ? { feature, on } : null;
}

export function readLifecycle(form: FormData) {
  const key = moduleKey(form);
  const from = among(LIFECYCLE, text(form, "from"));
  const to = among(LIFECYCLE, text(form, "to"));
  return key !== null && from !== null && to !== null ? { module: key, from, to } : null;
}

export function readRollout(form: FormData) {
  const key = moduleKey(form);
  const from = among(ROLLOUTS, text(form, "from"));
  const rollout = among(ROLLOUTS, text(form, "rollout"));
  return key !== null && from !== null && rollout !== null ? { module: key, from, rollout } : null;
}

export function readSuspension(form: FormData) {
  const key = moduleKey(form);
  const suspended = flag(text(form, "suspended"));
  return key !== null && suspended !== null ? { module: key, suspended } : null;
}

export function readAllow(form: FormData) {
  const tenant = form.get("tenant");
  const key = moduleKey(form);
  const allowed = flag(text(form, "allowed"));
  return isUuid(tenant) && key !== null && allowed !== null ? { tenant, module: key, allowed } : null;
}

/** Direito de uso: sem término, até o fim de um dia (horário de Brasília) ou encerrado agora. */
export function readEntitlement(form: FormData, now = new Date()) {
  const tenant = form.get("tenant");
  const key = moduleKey(form);
  const term = among(["open", "until", "end"] as const, text(form, "term"));
  if (!isUuid(tenant) || key === null || term === null) return null;
  if (term === "open") return { tenant, module: key, until: null };
  // um minuto de folga para o relógio do banco não ler o encerramento como futuro
  if (term === "end") return { tenant, module: key, until: new Date(now.getTime() - 60_000).toISOString() };
  const day = text(form, "until") ?? "";
  if (!/^\d{4}-\d{2}-\d{2}$/.test(day)) return null;
  const parsed = new Date(`${day}T00:00:00Z`);
  if (Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== day) return null;
  // data passada encerraria sem a pessoa perceber: para isso existe "encerrar agora"
  if (day < today(now) || day > "2100-12-31") return null;
  return { tenant, module: key, until: `${day}T23:59:59-03:00` };
}

// ───────── avisos ─────────

type Notice = { text: Message; failed: boolean };

const notices = (table: Record<string, Notice>) => (code: unknown) =>
  typeof code === "string" && Object.hasOwn(table, code) ? table[code]! : null;

const COMMON: Record<string, Notice> = {
  salvo: { text: "Alteração registrada.", failed: false },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
};

export const companyNotice = notices({
  ...COMMON,
  negado: { text: "Seu acesso não permite mudar os módulos desta conta.", failed: true },
  regra: {
    text: "Não foi possível: confira o direito contratado, os módulos de que este depende e os que dependem dele.",
    failed: true,
  },
});

export const staffNotice = notices({
  ...COMMON,
  negado: { text: "O seu papel na equipe não permite esta ação.", failed: true },
  regra: { text: "A regra não permite: módulo não liberado, sem direito, etapa pulada ou dependência.", failed: true },
  mudou: { text: "Outra mudança aconteceu antes. Confira a situação atual e tente de novo.", failed: true },
  motivo: { text: "Escreva o motivo, com pelo menos 5 caracteres.", failed: true },
});

const NOTICE_BY_ERROR: Record<string, string> = {
  "42501": "negado",
  "23514": "regra",
  "55000": "mudou",
  "22023": "invalido",
  "23503": "invalido",
};

export const moduleNoticeFor = (code: string | undefined) => NOTICE_BY_ERROR[code ?? ""] ?? "falha";
