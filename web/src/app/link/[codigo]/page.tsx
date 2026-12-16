import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import { formatDateTime } from "@/lib/i18n/format";
import { linkNotice, ORDER_STATUS_LABEL, readLinkDay, readLinkToken, readPublicLink, REQUEST_STATE_LABEL, TIMELINE_LABEL } from "@/lib/links";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { reportFailure } from "@/lib/report";
import { createAnonymousClient } from "@/lib/supabase/anon";
import { answerRequest, cancelBooking, changeBooking, requestLinkPayment, sendLinkMessage } from "./actions";

/** Página sem login, para quem recebeu o link: nunca indexa, nunca manda a origem para outro site. */
export async function generateMetadata(): Promise<Metadata> {
  return { title: "Bortys", robots: { index: false, follow: false }, referrer: "no-referrer" };
}

type Params = { params: Promise<{ codigo: string }>; searchParams: Promise<{ aviso?: string | string[]; dia?: string | string[] }> };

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
  const { aviso, dia } = await searchParams;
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

  if (view.kind === "order_response") {
    const r = view.request;
    const open = r.state === "open";
    return (
      <main className="stack">
        <header>
          <p className="muted">{view.company}</p>
          <h1>{r.kind === "approval" ? t("Pedido de aprovação") : t("Pedido de informação")}</h1>
          <p><strong>{r.title}</strong></p>
        </header>
        {banner}
        <section className="card" aria-label={t("Pedido")}>
          <p>{r.body}</p>
          {r.amount_cents !== null ? <p><strong>{t("Valor")}: {formatMoney(r.amount_cents)}</strong></p> : null}
          <p className="muted">{t(REQUEST_STATE_LABEL[r.state] ?? "Aguardando resposta")}{r.answered_at ? ` · ${when(r.answered_at)}` : ""}</p>
          {r.answer ? <p>{t("Sua resposta")}: {r.answer}</p> : null}
        </section>
        {open ? (
          <section className="card" aria-label={t("Responder")}>
            <h2>{t("Responder")}</h2>
            <form action={answerRequest} className="stack">
              <input type="hidden" name="token" value={token} />
              <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
              <label>
                {r.kind === "approval" ? t("Comentário (opcional)") : t("Sua resposta")}
                <textarea name="text" rows={3} minLength={3} maxLength={500} required={r.kind === "information"} />
              </label>
              {r.kind === "approval" ? (
                <p className="inline">
                  <button type="submit" name="decision" value="approve">{t("Aprovar")}</button>
                  <button type="submit" name="decision" value="decline">{t("Recusar")}</button>
                </p>
              ) : (
                <>
                  <input type="hidden" name="decision" value="reply" />
                  <button type="submit">{t("Enviar resposta")}</button>
                </>
              )}
            </form>
            <p className="muted">{t("Esta resposta vale uma vez e fica registrada. Ela não paga nem altera mais nada.")}</p>
          </section>
        ) : null}
        <p className="muted">{t("O link vale até {date}.", { date: when(view.expires_at) })}</p>
      </main>
    );
  }

  if (view.kind === "booking_change") {
    const { booking: b, policy: p } = view;
    const day = readLinkDay(Array.isArray(dia) ? dia[0] : dia);
    let slotList: string[] = [];
    if (p.can_reschedule && day) {
      const got = await (await createAnonymousClient()).rpc("link_booking_slots", { p_token: token, p_from: day, p_days: 1 });
      const out = got.data as { ok?: boolean; slots?: unknown } | null;
      if (out?.ok === true && Array.isArray(out.slots)) slotList = (out.slots as unknown[]).filter((x): x is string => typeof x === "string");
    }
    const hhmm = (iso: string) => formatDateTime(t.locale, iso, "short");
    return (
      <main className="stack">
        <header>
          <p className="muted">{view.company}</p>
          <h1>{t("Seu horário")}</h1>
        </header>
        {banner}
        <section className="card" aria-label={t("Horário marcado")}>
          <p><strong>{when(b.starts_at)}</strong></p>
          {b.service ? <p>{b.service}</p> : null}
          {b.resource ? <p className="muted">{b.resource}</p> : null}
          <p className="muted">{b.state === "cancelled" ? t("Cancelado") : b.state === "confirmed" ? t("Confirmado") : t("Situação: {state}", { state: b.state })}</p>
        </section>
        {p.can_reschedule ? (
          <section className="card" aria-label={t("Remarcar")}>
            <h2>{t("Remarcar")}</h2>
            <form method="get" className="inline">
              <label>
                {t("Dia")}
                <input type="date" name="dia" defaultValue={day ?? ""} required />
              </label>
              <button type="submit">{t("Ver horários")}</button>
            </form>
            {day && slotList.length === 0 ? <p className="muted">{t("Nenhum horário livre neste dia.")}</p> : null}
            {slotList.length > 0 ? (
              <form action={changeBooking} className="stack">
                <input type="hidden" name="token" value={token} />
                <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
                <label>
                  {t("Novo horário")}
                  <select name="slot" required>
                    {slotList.map((x) => <option key={x} value={x}>{hhmm(x)}</option>)}
                  </select>
                </label>
                <button type="submit">{t("Remarcar para este horário")}</button>
              </form>
            ) : null}
            <p className="muted">{t("Remarcações restantes: {n}.", { n: String(p.reschedules_left) })}</p>
          </section>
        ) : null}
        {p.can_cancel ? (
          <section className="card" aria-label={t("Cancelar")}>
            <h2>{t("Cancelar o horário")}</h2>
            <form action={cancelBooking} className="stack">
              <input type="hidden" name="token" value={token} />
              <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
              <label>
                {t("Motivo (opcional)")}
                <input name="reason" maxLength={300} />
              </label>
              <button type="submit">{t("Cancelar o horário")}</button>
            </form>
          </section>
        ) : null}
        {!p.can_reschedule && !p.can_cancel && b.state === "confirmed" ? <p className="muted">{t("Este horário não pode mais ser mudado por aqui. Fale com a empresa.")}</p> : null}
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
      {view.requests && view.requests.length > 0 ? (
        <section className="card" aria-label={t("Pedidos da empresa")}>
          <h2>{t("Pedidos da empresa")}</h2>
          <ul className="stack">
            {view.requests.map((r, i) => (
              <li key={i}>{r.title} · <span className="muted">{t(REQUEST_STATE_LABEL[r.state] ?? "Aguardando resposta")}</span></li>
            ))}
          </ul>
          <p className="muted">{t("Para responder, use o link do pedido que a empresa enviou.")}</p>
        </section>
      ) : null}
      {view.documents && view.documents.length > 0 ? (
        <section className="card" aria-label={t("Documentos")}>
          <h2>{t("Documentos")}</h2>
          <ul className="stack">
            {view.documents.map((d, i) => (<li key={i}>{d.name} <span className="muted">· {when(d.shared_at)}</span></li>))}
          </ul>
          <p className="muted">{t("A empresa compartilhou estes documentos. Peça a ela o arquivo; o download direto por aqui ainda não está disponível.")}</p>
        </section>
      ) : null}
      {view.timeline && view.timeline.length > 0 ? (
        <section className="card" aria-label={t("Histórico")}>
          <h2>{t("Histórico")}</h2>
          <ul className="stack">
            {view.timeline.map((e, i) => (
              <li key={i}><span className="muted">{when(e.at)}</span> · <strong>{t(TIMELINE_LABEL[e.kind] ?? "Andamento")}</strong>{e.text ? `: ${e.text}` : ""}</li>
            ))}
          </ul>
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
