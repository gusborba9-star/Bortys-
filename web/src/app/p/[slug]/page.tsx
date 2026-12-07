import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ShareButton } from "@/components/share-button";
import { publicProfile } from "@/lib/data/profile";
import { formatPhone, mailLink, mapLink, pageSummary, readSlug, structuredData, telLink, whatsappLink } from "@/lib/profile";
import { getT } from "@/lib/preferences.server";

type Params = { params: Promise<{ slug: string }> };

/** Página sem login: só o que a empresa escolheu publicar. Não indexa por padrão; a empresa liga a opção. */
export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const slug = readSlug((await params).slug);
  // a consulta é a mesma da página (cache por pedido): uma ida ao banco só
  const profile = slug ? await publicProfile(slug) : null;
  if (!profile) return { title: "Bortys", robots: { index: false, follow: false } };
  const description = pageSummary(profile);
  return {
    title: profile.display_name,
    description,
    robots: profile.searchable ? { index: true, follow: true } : { index: false, follow: false },
    openGraph: { type: "website", title: profile.display_name, description, locale: "pt_BR" },
    twitter: { card: "summary", title: profile.display_name, description },
  };
}

export default async function PublicProfilePage({ params }: Params) {
  const slug = readSlug((await params).slug);
  // endereço malformado, inexistente, rascunho, suspenso ou sem o direito: a mesma resposta
  const profile = slug ? await publicProfile(slug) : null;
  if (!profile) notFound();
  const t = await getT();
  const money = (cents: number) => new Intl.NumberFormat(t.locale, { style: "currency", currency: "BRL" }).format(cents / 100);
  const place = [profile.city, profile.state].filter(Boolean).join(" / ");
  const where = [profile.address_line, place].filter(Boolean).join(" · ");
  const first = profile.whatsapp ?? profile.phone;
  return (
    <main className="vitrine" data-accent={profile.accent}>
      <header className="hero">
        <h1>{profile.display_name}</h1>
        {profile.tagline ? <p className="lead">{profile.tagline}</p> : null}
        {place ? <p className="muted">{place}</p> : null}
        <div className="actions" role="group" aria-label={t("Falar com a empresa")}>
          {profile.whatsapp ? (
            <a className="button primary" href={whatsappLink(profile.whatsapp)} rel="noopener noreferrer">
              {t("Chamar no WhatsApp")}
            </a>
          ) : null}
          {profile.phone ? (
            <a className={profile.whatsapp ? "button" : "button primary"} href={telLink(profile.phone)}>
              {t("Ligar")}
            </a>
          ) : null}
          {profile.email ? (
            <a className={first ? "button" : "button primary"} href={mailLink(profile.email)}>
              {t("Enviar e-mail")}
            </a>
          ) : null}
          <ShareButton title={profile.display_name} />
        </div>
      </header>

      {profile.about ? (
        <section className="card" aria-label={t("Sobre")}>
          <h2>{t("Sobre")}</h2>
          <p>{profile.about}</p>
        </section>
      ) : null}

      <section className="card" aria-label={t("Contato")}>
        <h2>{t("Contato")}</h2>
        <ul>
          {profile.whatsapp ? (
            <li>
              <a href={whatsappLink(profile.whatsapp)} rel="noopener noreferrer">
                {t("WhatsApp")}: {formatPhone(profile.whatsapp)}
              </a>
            </li>
          ) : null}
          {profile.phone ? (
            <li>
              <a href={telLink(profile.phone)}>
                {t("Telefone")}: {formatPhone(profile.phone)}
              </a>
            </li>
          ) : null}
          {profile.email ? (
            <li>
              <a href={mailLink(profile.email)}>{profile.email}</a>
            </li>
          ) : null}
        </ul>
      </section>

      {profile.services.length > 0 ? (
        <section className="card" aria-label={t("Serviços")}>
          <h2>{t("Serviços")}</h2>
          <ul className="services">
            {profile.services.map((service) => (
              <li key={service.name}>
                <strong>{service.name}</strong>
                <span className="muted">
                  {service.duration_min ? t("{count} min", { count: service.duration_min }) : ""}
                </span>
                {service.price_cents !== null ? <span className="price">{money(service.price_cents)}</span> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {where || profile.hours ? (
        <section className="card" aria-label={t("Onde e quando")}>
          <h2>{t("Onde e quando")}</h2>
          {where ? (
            <p>
              <a href={mapLink([profile.address_line, profile.city, profile.state])} rel="noopener noreferrer">
                {where}
              </a>
              <span className="muted"> · {t("Como chegar")}</span>
            </p>
          ) : null}
          {profile.hours ? <p>{t("Horários")}: {profile.hours}</p> : null}
        </section>
      ) : null}

      {profile.policy ? (
        <section className="card" aria-label={t("Política de cancelamento")}>
          <h2>{t("Política de cancelamento")}</h2>
          <p>{profile.policy}</p>
        </section>
      ) : null}

      {profile.searchable ? (
        // JSON montado no servidor, com "<" escapado (structuredData): não há como fechar o script
        // eslint-disable-next-line react/no-danger
        <script type="application/ld+json" dangerouslySetInnerHTML={{ __html: structuredData(profile) }} />
      ) : null}
    </main>
  );
}
