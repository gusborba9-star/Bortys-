import Link from "next/link";
import { getT } from "@/lib/preferences.server";

export default async function NotFound() {
  const t = await getT();
  return (
    <main>
      <h1>{t("Página não encontrada")}</h1>
      <Link href="/">{t("Voltar ao início")}</Link>
    </main>
  );
}
