import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { previewSimulated } from "@/lib/env";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Indisponível na demonstração · Bortys") };
}

/** Destino de tudo que a prévia não simula: aviso claro, sem dado inventado. Fora da prévia a página não existe. */
export default async function PreviewUnavailable() {
  if (!previewSimulated(process.env)) notFound();
  const t = await getT();
  return (
    <main>
      <h1>{t("Indisponível na demonstração")}</h1>
      <p>{t("Esta função não é simulada na demonstração. Nenhum dado foi lido, criado ou alterado.")}</p>
      <p>
        <Link href="/" prefetch={false}>{t("Voltar ao início")}</Link>
      </p>
    </main>
  );
}
