"use client";

import QRCode from "qrcode";
import { useMemo } from "react";

/** Desenha o QR Code como SVG a partir da matriz de módulos, sem HTML solto. Quem lê aponta a câmera para a tela. */
export function QrCode({ value, label }: { value: string; label: string }) {
  const grid = useMemo(() => {
    const qr = QRCode.create(value, { errorCorrectionLevel: "M" });
    const size = qr.modules.size;
    const cells: string[] = [];
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        if (qr.modules.get(x, y)) cells.push(`M${x + 2} ${y + 2}h1v1h-1z`);
      }
    }
    return { size: size + 4, path: cells.join("") };
  }, [value]);
  return (
    <svg role="img" aria-label={label} viewBox={`0 0 ${grid.size} ${grid.size}`} width={224} height={224} shapeRendering="crispEdges">
      <rect width={grid.size} height={grid.size} fill="#fff" />
      <path d={grid.path} fill="#000" />
    </svg>
  );
}
