import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { ShareButton } from "@/components/share-button";
import { BOOKING_KEY, readBookingNotice, readDay, readPosition } from "@/lib/booking";
import { openedStamp, readContactNotice } from "@/lib/contact";
import { publicBooking, publicBookingStatus, publicProfile } from "@/lib/data/profile";
import { formatPhone, mailLink, mapLink, pageSummary, readSlug, structuredData, telLink, whatsappLink } from "@/lib/profile";
import { getT } from "@/lib/preferences.server";
import { sendBooking, sendContact } from "./actions";

type Params = { params: Promise<{ slug: string }>; searchParams: Promise<{
  contato?: string | string[];
  reserva?: string | string[];
  reserva_aviso?: string | string[];
  servico?: string | string[];
  profissional?: string | string[];
  dia?: string | string[];
}> };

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

const CONTACT_MESSAGES = {
  ok: "Recebemos seu pedido. A empresa responde pelo contato informado.",
  invalido: "Confira os dados e aceite o uso do contato para enviar.",
  indisponivel: "Esta empresa não está recebendo pedidos agora. Use os contatos desta página.",
  muitos: "Muitos pedidos em pouco tempo. Tente novamente mais tarde.",
  falha: "Não foi possível enviar agora. Tente novamente em instantes.",
} as const;

const BOOKING_MESSAGES = {
  invalido: "Confira os dados e aceite o uso do contato para reservar.",
  indisponivel: "Este horário não está mais disponível. Escolha outro.",
  ocupado: "A empresa está com muitas reservas em aberto agora. Tente novamente mais tarde.",
  tomado: "Alguém reservou este horário agora há pouco. Escolha outro.",
  muitos: "Muitos pedidos em pouco tempo. Tente novamente mais tarde.",
  falha: "Não foi possível reservar agora. Tente novamente em instantes.",
  analise: "Recebemos seu pedido e a empresa vai analisar antes de reservar o horário.",
} as const;
const BOOKING_STATES = {
  held: "Reserva recebida. O horário está guardado para você até a empresa confirmar.",
  confirmed: "Horário confirmado pela empresa.",
  cancelled: "A empresa não pôde atender este horário.",
  declined: "A empresa não pôde atender este pedido.",
  expired: "A reserva venceu sem confirmação. Escolha outro horário.",
  review: "Seu pedido está em análise pela empresa.",
} as const;

export default async function PublicProfilePage({ params, searchParams }: Params) {
  const slug = readSlug((await params).slug);
  // endereço malformado, inexistente, rascunho, suspenso ou sem o direito: a mesma resposta
  const profile = slug ? await publicProfile(slug) : null;
  if (!profile) notFound();
  const t = await getT();
  const opened = openedStamp();
  const query = await searchParams;
  const notice = readContactNotice(query.contato);
  const bookingNotice = readBookingNotice(query.reserva_aviso);
  const reservaRaw = Array.isArray(query.reserva) ? query.reserva[0] : query.reserva;
  const reservaKey = reservaRaw && BOOKING_KEY.test(reservaRaw) ? reservaRaw : null;
  const reservation = reservaKey ? await publicBookingStatus(profile.slug, reservaKey) : null;
  // só procura reserva quando o formulário de contato está aberto: a reserva depende dele
  const bookable = profile.contact_form ? await publicBooking(profile.slug, null, null, null) : null;
  const bookServices = new Map(
    bookable && bookable.ok && "services" in bookable ? bookable.services.filter((x) => x.mode === "book").map((x) => [x.position, x.mode]) : [],
  );
  const picked = readPosition(query.servico);
  const pickedResource = Array.isArray(query.profissional) ? query.profissional[0] : query.profissional;
  const day = readDay(query.dia);
  const options = picked !== null && bookServices.has(picked)
    ? await publicBooking(profile.slug, picked, pickedResource && /^[0-9a-f-]{36}$/.test(pickedResource) ? pickedResource : null, day)
    : null;
  const detail = options && options.ok && "slots" in options ? options : null;
  const key = crypto.randomUUID();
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

      {bookServices.size > 0 || reservation ? (
        <section className="card" id="reserva" aria-label={t("Reservar horário")}>
          <h2>{t("Reservar horário")}</h2>
          {bookingNotice ? (
            <p role={bookingNotice === "analise" ? "status" : "alert"} className={bookingNotice === "analise" ? "muted" : "error"}>
              {t(BOOKING_MESSAGES[bookingNotice])}
            </p>
          ) : null}
          {reservation ? (
            reservation.ok && reservation.state && Object.hasOwn(BOOKING_STATES, reservation.state) ? (
              <div role="status">
                <p>{t(BOOKING_STATES[reservation.state as keyof typeof BOOKING_STATES])}</p>
                {reservation.starts_at && reservation.state !== "review" ? (
                  <p>
                    <strong>{new Date(reservation.starts_at).toLocaleString(t.locale, { dateStyle: "full", timeStyle: "short" })}</strong>
                  </p>
                ) : null}
                {reservation.state === "held" && reservation.hold_expires_at ? (
                  <p className="muted">
                    {t("Guardado até")} {new Date(reservation.hold_expires_at).toLocaleString(t.locale, { dateStyle: "short", timeStyle: "short" })}
                  </p>
                ) : null}
                <p className="muted">{t("Guarde este endereço para acompanhar a reserva.")}</p>
              </div>
            ) : (
              <p className="muted">{t("Não encontramos esta reserva.")}</p>
            )
          ) : null}
          <ul className="services">
            {profile.services
              .filter((service) => bookServices.has(service.position))
              .map((service) => (
                <li key={service.position}>
                  <a href={`?servico=${service.position}#reserva`} aria-current={picked === service.position ? "true" : undefined}>
                    <strong>{service.name}</strong>
                  </a>
                  <span className="muted">{service.duration_min ? t("{count} min", { count: service.duration_min }) : ""}</span>
                </li>
              ))}
          </ul>
          {detail && picked !== null ? (
            <>
              <form method="get" className="stack">
                <input type="hidden" name="servico" value={picked} />
                {detail.resources.length > 0 ? (
                  <label>
                    {t("Profissional")}
                    <select name="profissional" defaultValue={pickedResource ?? ""}>
                      <option value="">{t("Qualquer profissional")}</option>
                      {detail.resources.map((r) => (
                        <option key={r.id} value={r.id}>
                          {r.label}
                        </option>
                      ))}
                    </select>
                  </label>
                ) : null}
                <label>
                  {t("Dia")}
                  <input type="date" name="dia" defaultValue={day ?? ""} />
                </label>
                <button type="submit" className="button">
                  {t("Ver horários")}
                </button>
              </form>
              {detail.slots.length === 0 ? (
                <p className="muted">{t("Nenhum horário livre neste dia. Tente outro dia.")}</p>
              ) : (
                <form action={sendBooking} className="stack">
                  <input type="hidden" name="slug" value={profile.slug} />
                  <input type="hidden" name="service" value={picked} />
                  <input type="hidden" name="resource" value={pickedResource && /^[0-9a-f-]{36}$/.test(pickedResource) ? pickedResource : ""} />
                  <input type="hidden" name="key" value={key} />
                  <input type="hidden" name="opened" value={opened} />
                  <fieldset>
                    <legend>{t("Escolha o horário")}</legend>
                    {detail.slots.map((slot) => (
                      <label key={slot.starts_at} className="check">
                        <input type="radio" name="starts_at" value={slot.starts_at} required />
                        {new Date(slot.starts_at).toLocaleString(t.locale, { dateStyle: "short", timeStyle: "short", timeZone: detail.timezone })}
                      </label>
                    ))}
                  </fieldset>
                  <label>
                    {t("Seu nome")}
                    <input name="name" required minLength={2} maxLength={80} autoComplete="name" />
                  </label>
                  <label>
                    {t("Telefone ou WhatsApp")}
                    <input name="phone" type="tel" inputMode="tel" maxLength={20} autoComplete="tel" />
                  </label>
                  <label>
                    {t("E-mail")}
                    <input name="email" type="email" maxLength={254} autoComplete="email" />
                  </label>
                  <p className="muted">{t("Informe o telefone ou o e-mail para a empresa responder.")}</p>
                  <label>
                    {t("Mensagem (opcional)")}
                    <textarea name="message" maxLength={600} rows={3} />
                  </label>
                  <div aria-hidden="true" className="trap">
                    <label>
                      {t("Website")}
                      <input name="website" tabIndex={-1} autoComplete="off" />
                    </label>
                  </div>
                  <label className="check">
                    <input type="checkbox" name="consent" required />
                    <span>{t("Concordo que a empresa use meu nome e meu contato apenas para responder a este pedido.")}</span>
                  </label>
                  <button type="submit" className="button primary">
                    {t("Reservar este horário")}
                  </button>
                  <p className="muted">{t("A reserva só vale depois que a empresa confirmar.")}</p>
                </form>
              )}
            </>
          ) : null}
        </section>
      ) : null}

      {profile.contact_form ? (
        <section className="card" id="contato" aria-label={t("Pedir contato")}>
          <h2>{t("Pedir contato")}</h2>
          {notice ? (
            <p role={notice === "ok" ? "status" : "alert"} className={notice === "ok" ? "muted" : "error"}>
              {t(CONTACT_MESSAGES[notice])}
            </p>
          ) : null}
          <form action={sendContact} className="stack">
            <input type="hidden" name="slug" value={profile.slug} />
            <input type="hidden" name="opened" value={opened} />
            <label>
              {t("O que você precisa?")}
              <select name="kind" defaultValue="contact" required>
                <option value="contact">{t("Falar com a empresa")}</option>
                <option value="quote">{t("Pedir um orçamento")}</option>
                <option value="booking">{t("Pedir um horário")}</option>
              </select>
            </label>
            {profile.services.length > 0 ? (
              <label>
                {t("Serviço de interesse")}
                <select name="service" defaultValue="">
                  <option value="">{t("Ainda não sei")}</option>
                  {profile.services.map((service) => (
                    <option key={service.position} value={service.position}>
                      {service.name}
                    </option>
                  ))}
                </select>
              </label>
            ) : null}
            <label>
              {t("Seu nome")}
              <input name="name" required minLength={2} maxLength={80} autoComplete="name" />
            </label>
            <label>
              {t("Telefone ou WhatsApp")}
              <input name="phone" type="tel" inputMode="tel" maxLength={20} autoComplete="tel" />
            </label>
            <label>
              {t("E-mail")}
              <input name="email" type="email" maxLength={254} autoComplete="email" />
            </label>
            <p className="muted">{t("Informe o telefone ou o e-mail para a empresa responder.")}</p>
            <label>
              {t("Mensagem")}
              <textarea name="message" required minLength={2} maxLength={600} rows={4} />
            </label>
            {/* campo-isca: escondido de quem usa a tela e o leitor de tela; robôs costumam preencher */}
            <div aria-hidden="true" className="trap">
              <label>
                {t("Website")}
                <input name="website" tabIndex={-1} autoComplete="off" />
              </label>
            </div>
            <label className="check">
              <input type="checkbox" name="consent" required />
              <span>{t("Concordo que a empresa use meu nome e meu contato apenas para responder a este pedido.")}</span>
            </label>
            <button type="submit" className="button primary">
              {t("Enviar pedido")}
            </button>
          </form>
        </section>
      ) : null}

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
