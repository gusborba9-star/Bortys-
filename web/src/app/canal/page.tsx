import type { Metadata } from "next";
import Link from "next/link";
import { currentUser } from "@/lib/auth/session";
import { myChannelCompanies, myRequests, myUnread } from "@/lib/data/channel";
import { formatDate } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { AcceptLink, KeepToken } from "./accept";
import { cancelRequest } from "./entrada/actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Meu canal · Bortys") };
}

export default async function ChannelPage({ searchParams }: { searchParams: Promise<{ aviso?: string | string[] }> }) {
  const user = await currentUser();
  const t = await getT();
  if (!user) {
    return (
      <main>
        <KeepToken />
        <h1>{t("Meu canal com a empresa")}</h1>
        <div className="card stack">
          <p>{t("Para criar o vínculo, entre com o e-mail que recebeu o convite.")}</p>
          <p>
            <Link href="/login?next=%2Fcanal" prefetch={false}>
              {t("Entrar")}
            </Link>
          </p>
        </div>
      </main>
    );
  }
  const [companies, requests, unread] = await Promise.all([myChannelCompanies(), myRequests(), myUnread()]);
  const { aviso } = await searchParams;
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Meu canal com a empresa")}</h1>
      <p className="muted">
        {t("Aqui você fala com a empresa, escolhe o que ela pode fazer com seus dados e encerra o vínculo quando quiser.")}
      </p>
      {aviso === "encerrado" ? <p role="status">{t("Vínculo encerrado.")}</p> : null}
      {companies.map((company) => (
        <section key={company.link_id} className="card" aria-label={company.company}>
          <h2>{company.company}</h2>
          <p className="muted">
            {company.customer_name}
            {company.professional ? ` · ${company.professional}` : ""} · {t("desde {date}", { date: formatDate(t.locale, company.since) })}
          </p>
          <p>
            <Link href={`/canal/${company.link_id}`} prefetch={false}>
              {t("Abrir meu canal")}
            </Link>
            {unread.get(company.link_id) ? <strong> · {t("{count} resposta(s) nova(s)", { count: unread.get(company.link_id) ?? 0 })}</strong> : null}
          </p>
        </section>
      ))}
      {requests.length > 0 ? (
        <section className="card" aria-label={t("Pedidos em análise")}>
          <h2>{t("Pedidos em análise")}</h2>
          <ul>
            {requests.map((request) => (
              <li key={request.request_id}>
                {request.company} · <span className="muted">{formatDate(t.locale, request.request_at)}</span>
                <form action={cancelRequest}>
                  <input type="hidden" name="request" value={request.request_id} />
                  <button type="submit">{t("Cancelar pedido")}</button>
                </form>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <h2>{t("Tenho um convite")}</h2>
      <AcceptLink />
    </main>
  );
}
