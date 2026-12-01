/** Idioma e tema escolhidos por cada pessoa. O banco guarda; o cookie leva a escolha a cada página. */
import type { CookieOptions } from "@supabase/ssr";
import { LOCALES, type Locale, type Message } from "./i18n/translate";

export const THEMES = ["system", "light", "dark"] as const;
export type Theme = (typeof THEMES)[number];
export type Preferences = { locale: Locale; theme: Theme };

export const DEFAULT_PREFERENCES: Preferences = { locale: "pt-BR", theme: "system" };

/** Cada idioma se apresenta no próprio idioma, para ser achado por quem não lê o outro. */
export const LOCALE_NAMES: Record<Locale, string> = { "pt-BR": "Português (Brasil)", en: "English" };

export const THEME_LABELS: Record<Theme, Message> = {
  system: "Automático (segue o aparelho)",
  light: "Claro",
  dark: "Escuro",
};

/** O que não for um idioma e um tema conhecidos não passa. */
export function readPreferences(locale: unknown, theme: unknown): Preferences | null {
  const known = LOCALES.find((item) => item === locale);
  const chosen = THEMES.find((item) => item === theme);
  return known && chosen ? { locale: known, theme: chosen } : null;
}

/** O cookie é escrito pelo servidor, mas chega do navegador: qualquer outra forma vira o padrão. */
export function parsePreferences(value: string | undefined): Preferences {
  const [locale, theme, ...rest] = (value ?? "").split("~");
  return (rest.length === 0 ? readPreferences(locale, theme) : null) ?? DEFAULT_PREFERENCES;
}

export const serializePreferences = ({ locale, theme }: Preferences) => `${locale}~${theme}`;

export function preferenceCookie(production: boolean): CookieOptions & { name: string } {
  return {
    name: production ? "__Host-bortys-pref" : "bortys-pref",
    path: "/",
    httpOnly: true,
    secure: production,
    sameSite: "lax",
    maxAge: 60 * 60 * 24 * 365,
  };
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Preferências salvas.", failed: false },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível concluir. Tente de novo.", failed: true },
};

export const preferenceNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;
