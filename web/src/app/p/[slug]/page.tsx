import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { publicProfile } from "@/lib/data/profile";
import { formatPhone, mailLink, mapLink, telLink, whatsappLink } from "@/lib/profile";
import { readSlug } from "@/lib/profile";
import { getT } from "@/lib/preferences.server";

type Params = { params: Promise<{ slug: string }> };

/** Página sem login: só o que a empresa escolheu publicar. Não indexa por padrão; a empresa liga a opção. */
export async function generateMetadata({ params }: Params): Promise<Metadata> {
  const slug = readSlug((await params).slug);
  const profile = slug ? await publicProfile(slug) : null;
  if (!profile) return { title: "Bortys", robots: { index: false, follow: false } };
  return {
    title: profile.display_name,
    description: profile.tagline ?? undefined,
    robots: profile.searchable ? { index: true, follow: true } : { index: false, follow: false },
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
  return (
    <main>
      <h1>{profile.display_name}</h1>
      {profile.tagline ? <p className="muted">{profile.tagline}</p> : null}
      {profile.about ? <p>{profile.about}</p> : null}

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

      {profile.address_line || place || profile.hours ? (
        <section className="card" aria-label={t("Onde e quando")}>
          <h2>{t("Onde e quando")}</h2>
          {profile.address_line || place ? (
            <p>
              <a href={mapLink([profile.address_line, profile.city, profile.state])} rel="noopener noreferrer">
                {[profile.address_line, place].filter(Boolean).join(" · ")}
              </a>
            </p>
          ) : null}
          {profile.hours ? <p>{t("Horários")}: {profile.hours}</p> : null}
        </section>
      ) : null}

      {profile.services.length > 0 ? (
        <section className="card" aria-label={t("Serviços")}>
          <h2>{t("Serviços")}</h2>
          <ul>
            {profile.services.map((service) => (
              <li key={service.name}>
                <strong>{service.name}</strong>
                {service.duration_min ? <span className="muted"> · {t("{count} min", { count: service.duration_min })}</span> : null}
                {service.price_cents !== null ? <span> · {money(service.price_cents)}</span> : null}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {profile.policy ? (
        <section className="card" aria-label={t("Política de cancelamento")}>
          <h2>{t("Política de cancelamento")}</h2>
          <p>{profile.policy}</p>
        </section>
      ) : null}
    </main>
  );
}
