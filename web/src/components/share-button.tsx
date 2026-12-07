"use client";

import { useState } from "react";
import { useT } from "@/lib/i18n/client";

/** Compartilha o endereço da página: menu do aparelho quando existe; senão copia o link. Nada é enviado a servidor. */
export function ShareButton({ title }: { title: string }) {
  const t = useT();
  const [copied, setCopied] = useState(false);
  async function share() {
    const url = window.location.href;
    try {
      if (typeof navigator.share === "function") {
        await navigator.share({ title, url });
        return;
      }
      await navigator.clipboard.writeText(url);
      setCopied(true);
    } catch {
      // cancelou o menu ou o aparelho recusou a cópia: nada a fazer
    }
  }
  return (
    <>
      <button type="button" className="ghost" onClick={share}>
        {t("Compartilhar")}
      </button>
      <span role="status" className="muted">
        {copied ? t("Link copiado.") : ""}
      </span>
    </>
  );
}
