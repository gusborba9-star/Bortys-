import type { Metadata } from "next";
import Link from "next/link";
import { requireUser } from "@/lib/auth/session";
import { savedPreferences } from "@/lib/data/preferences";
import { LOCALES } from "@/lib/i18n/translate";
import { LOCALE_NAMES, preferenceNotice, THEME_LABELS, THEMES } from "@/lib/preferences";
import { currentPreferences, getT } from "@/lib/preferences.server";
import { createClient } from "@/lib/supabase/server";
import { savePreferences } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Idioma e tema · Bortys") };
}

export default async function PreferencesPage({
  searchParams,
}: {
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const t = await getT();
  // o formulário mostra o que está guardado na conta; salvar aplica neste aparelho
  const chosen = (await savedPreferences(await createClient())) ?? (await currentPreferences());
  const message = preferenceNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Idioma e tema")}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      <form key={`${chosen.locale}~${chosen.theme}`} action={savePreferences} className="card stack">
        <label>
          {t("Idioma")}
          <select name="locale" defaultValue={chosen.locale}>
            {LOCALES.map((locale) => (
              <option key={locale} value={locale} lang={locale}>
                {LOCALE_NAMES[locale]}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("Tema")}
          <select name="theme" defaultValue={chosen.theme}>
            {THEMES.map((theme) => (
              <option key={theme} value={theme}>
                {t(THEME_LABELS[theme])}
              </option>
            ))}
          </select>
        </label>
        <p className="muted">{t("A escolha vale para a sua conta. Em outro aparelho, a partir do próximo login.")}</p>
        <button type="submit">{t("Salvar preferências")}</button>
      </form>
    </main>
  );
}
