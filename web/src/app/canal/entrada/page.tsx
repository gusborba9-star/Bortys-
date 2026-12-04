import type { Metadata } from "next";
import Link from "next/link";
import { currentUser } from "@/lib/auth/session";
import { getT } from "@/lib/preferences.server";
import { EntryRequest, KeepEntryCode } from "./entry";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Entrar no canal · Bortys") };
}

export default async function EntryPage() {
  const user = await currentUser();
  const t = await getT();
  if (!user) {
    return (
      <main>
        <KeepEntryCode />
        <h1>{t("Falar com a empresa")}</h1>
        <div className="card stack">
          <p>{t("Para pedir o vínculo, entre ou crie seu acesso.")}</p>
          <p>
            <Link href="/login?next=%2Fcanal%2Fentrada" prefetch={false}>
              {t("Entrar")}
            </Link>
          </p>
        </div>
      </main>
    );
  }
  return (
    <main>
      <p>
        <Link href="/canal">{t("Meu canal com a empresa")}</Link>
      </p>
      <h1>{t("Falar com a empresa")}</h1>
      <EntryRequest />
    </main>
  );
}
