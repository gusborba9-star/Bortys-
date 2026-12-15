export type SupabaseEnv = { url: string; publishableKey: string };

/**
 * PRÉVIA SEM BANCO. Em deploy de Preview da Vercel (VERCEL_ENV=preview) ou com BORTYS_BACKEND=off, o app NÃO se conecta a
 * nenhum banco, mesmo que alguém cadastre SUPABASE_URL, a chave ou o endereço do trabalhador nessas variáveis. É a segunda
 * barreira: a primeira é não cadastrar essas variáveis no Preview. Não existe volta automática para as de Production.
 */
export function backendDisabled(source: Record<string, string | undefined>): boolean {
  return source.VERCEL_ENV?.trim() === "preview" || source.BORTYS_BACKEND?.trim() === "off";
}

/**
 * Prévia com API simulada: só no Preview da Vercel e sem o desligamento total. Dados sintéticos, nenhuma rede.
 * `BORTYS_BACKEND=off` vence: aí nem a simulação roda e a página explicativa é a única resposta.
 */
export function previewSimulated(source: Record<string, string | undefined>): boolean {
  return source.VERCEL_ENV?.trim() === "preview" && source.BORTYS_BACKEND?.trim() !== "off";
}

export class BackendDisabledError extends Error {
  constructor() {
    super("Este ambiente é uma prévia sem banco de dados.");
    this.name = "BackendDisabledError";
  }
}

const LOCAL_HOSTS = new Set(["localhost", "127.0.0.1", "[::1]"]);

function jwtRole(key: string): string | undefined {
  const payload = key.split(".")[1];
  if (!payload) return undefined;
  try {
    return (JSON.parse(Buffer.from(payload, "base64url").toString("utf8")) as { role?: string }).role;
  } catch {
    return undefined;
  }
}

/** Falha fechado: sem configuração válida não há app. A mensagem nunca repete o valor. */
export function readSupabaseEnv(source: Record<string, string | undefined>): SupabaseEnv {
  // antes de ler qualquer valor: na prévia nada daqui passa, ainda que as variáveis existam
  if (backendDisabled(source)) throw new BackendDisabledError();
  const rawUrl = source.SUPABASE_URL?.trim();
  const publishableKey = source.SUPABASE_PUBLISHABLE_KEY?.trim();
  if (!rawUrl || !publishableKey) {
    throw new Error("Defina SUPABASE_URL e SUPABASE_PUBLISHABLE_KEY.");
  }
  let url: URL;
  try {
    url = new URL(rawUrl);
  } catch {
    throw new Error("SUPABASE_URL não é um endereço válido.");
  }
  if (url.protocol !== "https:" && !(url.protocol === "http:" && LOCAL_HOSTS.has(url.hostname))) {
    throw new Error("SUPABASE_URL precisa usar https (http só no próprio computador).");
  }
  // lista do que é aceito: chave publicável nova ou a antiga "anon". Secreta nunca.
  if (!publishableKey.startsWith("sb_publishable_") && jwtRole(publishableKey) !== "anon") {
    throw new Error("SUPABASE_PUBLISHABLE_KEY precisa ser a chave publicável (ou anon).");
  }
  return { url: url.origin, publishableKey };
}

export type EmailEnv = {
  /** Só "on" liga o envio; qualquer outra coisa (ou ausência) deixa desligado. */
  enabled: boolean;
  cronSecret?: string;
  resendApiKey?: string;
  from?: string;
  workerDatabaseUrl?: string;
  /** Endereço público do app, para o link genérico ao painel. */
  appUrl?: string;
};

/** Tudo opcional: ausência = envio desligado. Nunca lança nem repete valores. */
export function readEmailEnv(source: Record<string, string | undefined>): EmailEnv {
  const off = backendDisabled(source);
  const pick = (k: string) => (off ? undefined : source[k]?.trim() || undefined);
  let appUrl = pick("APP_URL");
  try {
    const u = appUrl ? new URL(appUrl) : undefined;
    appUrl = u && (u.protocol === "https:" || (u.protocol === "http:" && LOCAL_HOSTS.has(u.hostname))) ? u.origin : undefined;
  } catch {
    appUrl = undefined;
  }
  return {
    enabled: !off && source.EMAIL_SENDING?.trim() === "on",
    cronSecret: pick("CRON_SECRET"),
    resendApiKey: pick("RESEND_API_KEY"),
    from: pick("EMAIL_FROM"),
    workerDatabaseUrl: pick("BORTYS_WORKER_DATABASE_URL"),
    appUrl,
  };
}

export type PaymentsEnv = { enabled: boolean; cronSecret?: string; workerDatabaseUrl?: string };

/** Só "on" liga o processamento; ausência = desligado. Nunca lança nem repete valores. */
export function readPaymentsEnv(source: Record<string, string | undefined>): PaymentsEnv {
  const off = backendDisabled(source);
  const pick = (k: string) => (off ? undefined : source[k]?.trim() || undefined);
  return { enabled: !off && source.PAYMENTS_PROCESSING?.trim() === "on", cronSecret: pick("CRON_SECRET"), workerDatabaseUrl: pick("BORTYS_WORKER_DATABASE_URL") };
}
