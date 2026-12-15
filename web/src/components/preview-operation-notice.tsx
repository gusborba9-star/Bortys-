"use client";

import { useEffect, useState } from "react";
import { useT } from "@/lib/i18n/client";

const COOKIE = "bortys-demo-op";

/**
 * Prévia: depois de enviar um formulário, avisa que a operação foi só simulada. O layout raiz não é refeito
 * numa navegação de tela, por isso o aviso vem de um cookie curto (sem dado nenhum), lido aqui no navegador.
 */
export function PreviewOperationNotice() {
  const t = useT();
  const [shown, setShown] = useState(false);
  useEffect(() => {
    const read = () => setShown(document.cookie.split("; ").some((c) => c === `${COOKIE}=1`));
    read();
    const timer = setInterval(read, 300);
    return () => clearInterval(timer);
  }, []);
  if (!shown) return null;
  return (
    <div role="status" data-preview-operation className="preview-banner">
      {t("A última operação foi apenas simulada: nenhum registro foi salvo, ainda que a tela indique sucesso.")}
    </div>
  );
}
