import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { bookingPolicy } from "@/lib/data/channel-links";
import { bookingsOfDay, customerNames, tenantZone } from "@/lib/data/operations";
import { channelNotice } from "@/lib/channel-links";
import { formatDateTime } from "@/lib/i18n/format";
import { isUuid } from "@/lib/invitations";
import { readDay } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { BookingLinkMaker } from "./booking-link-maker";
import { savePolicy } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Remarcação por link · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const todayIn = (tz: string) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date());

export default async function BookingLinksPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; dia?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units[0];
  if (!unit) {
    return (
      <main>
        <h1>{t("Remarcação por link")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const tz = await tenantZone(account.id);
  const day = readDay(one(query.dia)) ?? todayIn(tz);
  const [policy, bookings] = await Promise.all([bookingPolicy(account.id, unit.id), bookingsOfDay(account.id, unit.id, day, tz)]);
  const notice = channelNotice(one(query.aviso));
  const nowMs = new Date().getTime();
  const future = bookings.filter((b) => b.status === "confirmed" && b.customer_id && Date.parse(b.starts_at) > nowMs);
  const names = await customerNames(account.id, future.flatMap((b) => (b.customer_id ? [b.customer_id] : [])));
  const when = (iso: string) => formatDateTime(t.locale, iso, "short");
  return (
    <main className="stack">
      <header>
        <p><Link href={`/empresas/${account.id}/agenda?unidade=${unit.id}`}>{t("Agenda")}</Link></p>
        <h1>{t("Remarcação por link")}</h1>
        <p className="muted">{unit.name}</p>
      </header>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text)}</p> : null}
      {policy === null ? (
        <p className="card">{t("Este recurso não está ligado nesta empresa ou seu acesso não permite ler as regras.")}</p>
      ) : (
        <>
          <section className="card" aria-label={t("Regras")}>
            <h2>{t("Regras de remarcação e cancelamento")}</h2>
            <form action={savePolicy} className="stack">
              <input type="hidden" name="tenant" value={account.id} />
              <input type="hidden" name="unit" value={unit.id} />
              <input type="hidden" name="dia" value={day} />
              <label>
                {t("Antecedência mínima, em minutos")}
                <input name="notice_min" inputMode="numeric" defaultValue={String(policy.notice_min)} pattern="\d{1,5}" required />
              </label>
              <label>
                {t("Máximo de remarcações por horário")}
                <input name="max_reschedules" inputMode="numeric" defaultValue={String(policy.max_reschedules)} pattern="\d{1,2}" required />
              </label>
              <label className="inline">
                <input type="checkbox" name="allow_cancel" defaultChecked={policy.allow_cancel} />
                {t("O cliente pode cancelar pelo link")}
              </label>
              <button type="submit">{t("Salvar regras")}</button>
            </form>
          </section>
          <section className="card" aria-label={t("Reservas")}>
            <h2>{t("Reservas confirmadas do dia")}</h2>
            <form method="get" className="inline">
              <input type="hidden" name="unidade" value={unit.id} />
              <label>
                {t("Dia")}
                <input type="date" name="dia" defaultValue={day} required />
              </label>
              <button type="submit">{t("Ver")}</button>
            </form>
            <ul className="stack">
              {future.map((b) => (
                <li key={b.id} className="stack">
                  <span><strong>{when(b.starts_at)}</strong> · {names.get(b.customer_id as string) ?? ""}</span>
                  <BookingLinkMaker tenant={account.id} unit={unit.id} booking={b.id} customer={b.customer_id as string} company={account.name} />
                </li>
              ))}
              {future.length === 0 ? <li className="muted">{t("Nenhuma reserva confirmada e futura neste dia.")}</li> : null}
            </ul>
          </section>
        </>
      )}
    </main>
  );
}
