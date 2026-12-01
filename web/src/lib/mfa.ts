import type { Message } from "./i18n/translate";

/** Regras do segundo fator (código do aplicativo autenticador). Quem confere é o servidor de autenticação. */

export function readCode(value: unknown): string | null {
  if (typeof value !== "string" || value.length > 16) return null;
  const digits = value.replace(/\s/g, "");
  return /^[0-9]{6}$/.test(digits) ? digits : null;
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  confirmado: { text: "Código aceito.", failed: false },
  exigido: { text: "O painel da Bortys pede o segundo fator nesta sessão.", failed: true },
  codigo: { text: "Código recusado. Confira o relógio do aparelho e use o código atual.", failed: true },
  espera: { text: "Muitas tentativas. Aguarde alguns minutos e tente de novo.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo em instantes.", failed: true },
};

export const mfaNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export function mfaNoticeFor(status: number | undefined): string {
  if (status === 429) return "espera";
  if (status === undefined || status === 0 || status >= 500) return "falha";
  return "codigo";
}

/** Só o endereço que um aplicativo autenticador entende vira link. */
export const authenticatorLink = (uri: string) => (uri.startsWith("otpauth://totp/") ? uri : null);
