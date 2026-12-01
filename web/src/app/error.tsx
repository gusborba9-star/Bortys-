"use client";

import { useT } from "@/lib/i18n/client";

export default function ErrorPage({ error, reset }: { error: Error & { digest?: string }; reset: () => void }) {
  const t = useT();
  return (
    <main>
      <h1>{t("Algo deu errado")}</h1>
      <p>{t("Não foi possível carregar esta página. Nada foi alterado.")}</p>
      {error.digest ? <p className="muted">{t("Código para o suporte: {code}", { code: error.digest })}</p> : null}
      <button type="button" onClick={reset}>
        {t("Tentar de novo")}
      </button>
    </main>
  );
}
