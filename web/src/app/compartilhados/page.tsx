import type { Metadata } from "next";
import Link from "next/link";
import { requireUser } from "@/lib/auth/session";
import { sharedWithMe } from "@/lib/data/shares";
import { formatDate } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { sectionLabel } from "@/lib/shares";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Compartilhados comigo · Bortys") };
}

export default async function SharedPage() {
  await requireUser();
  const t = await getT();
  const shares = await sharedWithMe();
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Compartilhados comigo")}</h1>
      <p className="muted">{t("Fichas que uma empresa liberou só para leitura, até o prazo.")}</p>
      {shares.length === 0 ? (
        <p className="card">{t("Nada compartilhado com você agora.")}</p>
      ) : (
        shares.map((share) => (
          <section key={share.share_id} className="card" aria-label={`${share.company} · ${share.customer}`}>
            <h2>{share.customer}</h2>
            <p className="muted">
              {share.company} · {t("vale até {date}", { date: formatDate(t.locale, share.expires_at) })}
              {" · "}
              {share.sections.map((section) => { const label = sectionLabel(section); return label ? t(label) : section; }).join(", ") || t("só o nome")}
            </p>
            <p>
              <Link href={`/compartilhados/${share.share_id}`} prefetch={false}>
                {t("Abrir ficha")}
              </Link>
            </p>
          </section>
        ))
      )}
    </main>
  );
}
