import type { Metadata, Viewport } from "next";
import { connection } from "next/server";
import { LocaleProvider } from "@/lib/i18n/client";
import { currentPreferences } from "@/lib/preferences.server";
import "./globals.css";

export const metadata: Metadata = {
  title: "Bortys",
  // sem aplicação pública ainda: nada para buscadores
  robots: { index: false, follow: false },
};

export const viewport: Viewport = { width: "device-width", initialScale: 1 };

export default async function RootLayout({ children }: { children: React.ReactNode }) {
  // o nonce da CSP é por requisição: nenhuma página é montada na compilação
  await connection();
  const { locale, theme } = await currentPreferences();
  return (
    // "automático" não marca nada: a folha de estilo segue o aparelho
    <html lang={locale} data-theme={theme === "system" ? undefined : theme}>
      <body>
        <LocaleProvider locale={locale}>{children}</LocaleProvider>
      </body>
    </html>
  );
}
