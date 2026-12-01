export type SupabaseEnv = { url: string; publishableKey: string };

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
