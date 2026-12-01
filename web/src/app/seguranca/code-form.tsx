"use client";

import { useT } from "@/lib/i18n/client";
import { confirmCode } from "./actions";

export function CodeForm({ factor }: { factor: string }) {
  const t = useT();
  return (
    <form action={confirmCode} className="stack">
      <input type="hidden" name="factor" value={factor} />
      <label>
        {t("Código de 6 dígitos")}
        <input name="code" inputMode="numeric" autoComplete="one-time-code" maxLength={16} required />
      </label>
      <button type="submit">{t("Confirmar código")}</button>
    </form>
  );
}
