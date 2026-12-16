import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import { formatDateTime } from "@/lib/i18n/format";
import { linkNotice, ORDER_STATUS_LABEL, readLinkToken, readPublicLink } from "@/lib/links";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { reportFailure } from "@/lib/report";
import { createAnonymousClient } from "@/lib/supabase/anon";
import { requestLinkPayment, sendLinkMessage } from "./actions";

/** Página sem login, para quem recebeu o link: nunca indexa, nunca manda a origem para outro site. */
export async function generateMetadata(): Promise<Metadata> {
  return { title: "Bortys", robots: { index: false, follow: false }, referrer: "no-referrer" };
}

type Params = { params: Promise<{ codigo: string }>; searchParams: Promise<{ aviso?: string | string[] }> };

/** Uma resposta só para tudo o que não vale (código malformado, inexistente, vencido, revogado, recurso desligado, empresa suspensa). */
async function unavailable() {
  const t = await getT();
  return (
    <main>
      <h1>{t("Link indisponível")}</h1>
      <p>{t("Este link não está mais disponível. Peça um novo link à empresa que o enviou.")}</p>
    </main>
  );
}

export default async function LinkPage({ params, searchParams }: Params) {
  const token = readLinkToken((await params).codigo);
  if (!token) return unavailable();
  const { data, error } = await (await createAnonymousClient()).rpc("link_view", { p_token: token });
  if (error) {
    if (error.code !== "53400") await reportFailure("link_view", error);
    const t = await getT();
    return (
      <main>
        <h1>{t("Não foi possível abrir agora")}</h1>
        <p>{t("Tente de novo em instantes.")}</p>
      </main>
    );
  }
  const view = readPublicLink(data);
  if (!view) return unavailable();
  const t = await getT();
  const { aviso } = await searchParams;
  const notice = linkNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const when = (iso: string) => formatDateTime(t.locale, iso, "short");
  const day = (iso: string) => formatDateTime(t.locale, `${iso}T12:00:00Z`, "short");
  const banner = notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text)}</p> : null;

  if (view.kind === "charge_payment") {
    const paid = view.state === "paid";
    return (
      <main className="stack">
        <header>
          <p className="muted">{view.company}</p>
          <h1>{t("Sua cobrança")}</h1>
          <p>{view.title}</p>
        </header>
        {banner}
        <section className="card" aria-label={t("Valores")}>
          <p>{t("Total")}: {formatMoney(view.total_cents)}</p>
          <p>{t("Já pago")}: {formatMoney(view.paid_cents)}</p>
          <p><strong>{t("Saldo")}: {formatMoney(view.balance_cents)}</strong></p>
          {view.due_on ? <p className="muted">{t("Vencimento")}: {day(view.due_on)}</p> : null}
        </section>
        <section className="card" aria-label={t("Pagamento")}>
          <h2>{t("Pagamento")}</h2>
          {paid ? (
            <p role="status">{t("Esta cobrança já está paga. Obrigado.")}</p>
          ) : (
            <>
              <p>
                {t("Valor a pagar agora")}: <strong>{formatMoney(view.pay_cents)}</strong>
                {view.partial ? <span className="muted"> ({t("pagamento parcial; o restante continua em aberto")})</span> : null}
              </p>
              {view.attempt?.live && view.attempt.checkout_url ? (
                <p>
                  <a href={view.attempt.checkout_url} rel="noopener noreferrer nofollow" target="_blank">{t("Ir para o pagamento")}</a>
                </p>
              ) : view.attempt?.live ? (
                <p className="muted" role="status">{t("Preparando o seu pagamento. Atualize esta página em instantes.")}</p>
              ) : view.provider === "ready" ? (
                <form action={requestLinkPayment} className="stack">
                  <input type="hidden" name="token" value={token} />
                  <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
                  <button type="submit">{t("Pagar")}</button>
                </form>
              ) : (
                <p className="muted">{t("O pagamento online ainda não está disponível nesta empresa. Combine a forma de pagamento com ela.")}</p>
              )}
              <p className="muted">{t("O pagamento só é confirmado quando o provedor avisa a empresa. Voltar para esta página não confirma nada.")}</p>
            </>
          )}
        </section>
        <p className="muted">{t("O link vale até {date}.", { date: when(view.expires_at) })}</p>
      </main>
    );
  }

  return (
    <main className="stack">
      <header>
        <p className="muted">{view.company}</p>
        <h1>{t("Acompanhamento do serviço")}</h1>
        <p><strong>{t(ORDER_STATUS_LABEL[view.status] ?? "Em andamento")}</strong></p>
      </header>
      {banner}
      {view.hired ? (
        <section className="card" aria-label={t("Contratação")}>
          <h2>{t("Contratação")}</h2>
          <p>{t("Aceita por {name} em {date}.", { name: view.hired.by, date: when(view.hired.at) })}</p>
        </section>
      ) : null}
      {view.lines.length > 0 ? (
        <section className="card" aria-label={t("Serviços contratados")}>
          <h2>{t("Serviços contratados")}</h2>
          <ul className="stack">
            {view.lines.map((l, i) => (
              <li key={i}>{l.description} <span className="muted">× {Number(l.quantity)}</span></li>
            ))}
          </ul>
        </section>
      ) : null}
      {view.schedule ? (
        <section className="card" aria-label={t("Agendamento")}>
          <h2>{t("Agendamento")}</h2>
          <p>{when(view.schedule.starts_at)}{view.schedule.ends_at ? ` – ${when(view.schedule.ends_at)}` : ""}</p>
        </section>
      ) : null}
      {view.finance ? (
        <section className="card" aria-label={t("Pagamento")}>
          <h2>{t("Pagamento")}</h2>
          <p>{t("Total")}: {formatMoney(view.finance.total_cents)} · {t("Já pago")}: {formatMoney(view.finance.paid_cents)} · {t("Em aberto")}: {formatMoney(view.finance.open_cents)}</p>
        </section>
      ) : null}
      {view.status !== "cancelled" ? (
        <section className="card" aria-label={t("Enviar um recado")}>
          <h2>{t("Enviar um recado")}</h2>
          <p className="muted">{t("Quer avisar ou perguntar algo à empresa? Escreva aqui; ela vê o seu recado. Isso não altera o serviço.")}</p>
          <form action={sendLinkMessage} className="stack">
            <input type="hidden" name="token" value={token} />
            <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
            <label>
              {t("Seu recado")}
              <textarea name="message" rows={3} minLength={3} maxLength={500} required />
            </label>
            <button type="submit">{t("Enviar recado")}</button>
          </form>
        </section>
      ) : null}
      <p className="muted">{t("O link vale até {date}.", { date: when(view.expires_at) })}</p>
    </main>
  );
}
