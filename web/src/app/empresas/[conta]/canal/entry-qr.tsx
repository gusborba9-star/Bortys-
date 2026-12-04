"use client";

import { useSyncExternalStore } from "react";
import { PrintButton } from "@/components/print-button";
import { QrCode } from "@/components/qr-code";
import { useT } from "@/lib/i18n/client";

const never = () => () => {};

/** O QR fixo aponta para a página de entrada com o código depois do `#`. */
export function EntryQr({ code, label }: { code: string; label: string }) {
  const t = useT();
  const origin = useSyncExternalStore(never, () => window.location.origin, () => "");
  if (!origin) return null;
  return (
    <div className="stack">
      <QrCode value={`${origin}/canal/entrada#${code}`} label={t("QR Code de {label}", { label })} />
      <PrintButton />
    </div>
  );
}
