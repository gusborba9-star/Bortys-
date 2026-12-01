import type { Message } from "@/lib/i18n/translate";

export type Credentials = { email: string; password: string };

/** Limita o que chega ao servidor de autenticação. A senha segue como foi digitada. */
export function readCredentials(form: FormData): Credentials | null {
  const email = form.get("email");
  const password = form.get("password");
  if (typeof email !== "string" || typeof password !== "string") return null;
  const trimmed = email.trim();
  if (trimmed.length > 254 || !/^[^\s@]+@[^\s@]+$/.test(trimmed)) return null;
  // acima de 72 bytes o algoritmo de senha ignora o excesso
  if (password.length === 0 || Buffer.byteLength(password, "utf8") > 72) return null;
  return { email: trimmed, password };
}

/**
 * Uma mensagem só para e-mail inexistente, senha errada, conta sem confirmação ou bloqueada:
 * a resposta não conta quem tem cadastro.
 */
export const LOGIN_REFUSED: Message = "E-mail ou senha inválidos.";
export const LOGIN_THROTTLED: Message = "Muitas tentativas. Aguarde alguns minutos e tente de novo.";
export const LOGIN_UNAVAILABLE: Message = "Não foi possível entrar agora. Tente de novo em instantes.";

export function loginError(status: number | undefined): Message {
  if (status === 429) return LOGIN_THROTTLED;
  if (status === undefined || status === 0 || status >= 500) return LOGIN_UNAVAILABLE;
  return LOGIN_REFUSED;
}
