/**
 * Textos do app em mais de um idioma (Blueprint §43.5). A frase em português é a chave: o código se
 * lê sozinho, e o compilador recusa um texto sem tradução. Dado digitado por empresa nunca passa
 * por aqui.
 */
import { EN } from "./en";

export const LOCALES = ["pt-BR", "en"] as const;
export type Locale = (typeof LOCALES)[number];
export type Message = keyof typeof EN;

export type T = {
  (message: Message, params?: Record<string, string | number>): string;
  readonly locale: Locale;
  /** só para texto que nasce no banco por migração: descrição de permissão e nome de módulo */
  system(text: string): string;
};

const english = (text: string) => (Object.hasOwn(EN, text) ? EN[text as Message] : text);

/** Uma passada só: um valor que contenha `{chave}` não é preenchido de novo. */
const fill = (text: string, params: Record<string, string | number>) =>
  text.replace(/\{(\w+)\}/g, (whole, key: string) => (Object.hasOwn(params, key) ? String(params[key]) : whole));

export function translator(locale: Locale): T {
  const system = (text: string) => (locale === "en" ? english(text) : text);
  const t = (message: Message, params?: Record<string, string | number>) =>
    params ? fill(system(message), params) : system(message);
  return Object.assign(t, { locale, system });
}
