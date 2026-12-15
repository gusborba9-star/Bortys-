import type { Metadata, Viewport } from "next";
import { connection } from "next/server";
import { PreviewOperationNotice } from "@/components/preview-operation-notice";
import { previewSimulated } from "@/lib/env";
import { getT } from "@/lib/preferences.server";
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
  const demo = previewSimulated(process.env);
  // só na prévia: em Production este caminho não lê nada a mais
  const t = demo ? await getT() : null;
  return (
    // "automático" não marca nada: a folha de estilo segue o aparelho
    <html lang={locale} data-theme={theme === "system" ? undefined : theme}>
      <body>
        {demo && t ? (
          <>
            <div role="status" data-preview-banner className="preview-banner">
              {t("Demonstração: dados fictícios, nada é salvo e nenhuma operação é real.")}
            </div>
            <LocaleProvider locale={locale}>
              <PreviewOperationNotice />
            </LocaleProvider>
          </>
        ) : null}
        <LocaleProvider locale={locale}>{children}</LocaleProvider>
      </body>
    </html>
  );
}
