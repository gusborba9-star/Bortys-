"use client";

import { useT } from "@/lib/i18n/client";

export function PrintButton() {
  const t = useT();
  return (
    <button type="button" onClick={() => window.print()}>
      {t("Imprimir")}
    </button>
  );
}
