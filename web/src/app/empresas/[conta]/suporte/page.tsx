import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { mySupportAccess } from "@/lib/data/support";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { HOUR_CHOICES, REASON_MAX, REASON_MIN, supportNotice, supportStatusLabel } from "@/lib/support";
import { denySupport, grantSupport, revokeSupport } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Suporte da Bortys · Bortys") };
}

export default async function SupportPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const locale = t.locale;
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const rows = await mySupportAccess(account.id);
  if (rows === null) notFound();
  const message = supportNotice((await searchParams).aviso);
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  const active = rows.find((r) => r.active);
  const pending = rows.find((r) => r.status === "requested");
  const hoursField = (
    <select name="hours" defaultValue="4" aria-label={t("Por quanto tempo")}>
      {HOUR_CHOICES.map((h) => (
        <option key={h} value={h}>
          {h === 1 ? t("1 hora") : h === 72 ? t("3 dias") : h === 24 ? t("1 dia") : t("{n} horas", { n: String(h) })}
        </option>
      ))}
    </select>
  );
  return (
    <main>
      <h1>{t("Suporte da Bortys")}</h1>
      <p className="muted">
        {t("A equipe da Bortys não vê nada da sua empresa sem a sua liberação. Você escolhe o prazo, pode revogar quando quiser e vê cada consulta. O suporte só enxerga o diagnóstico (módulos ligados, quantidades e falhas de envio), nunca dados de clientes.")}
      </p>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}

      {active ? (
        <section className="card" aria-label={t("Acesso liberado")}>
          <h2>{t("Acesso liberado")}</h2>
          <p>
            {t("Vale até")} {formatDate(locale, active.expires_at ?? "")} · {active.uses} {t("consultas")}
          </p>
          <form action={revokeSupport}>
            {hidden}
            <input type="hidden" name="access" value={active.id} />
            <button type="submit">{t("Revogar agora")}</button>
          </form>
        </section>
      ) : null}

      {pending ? (
        <section className="card" aria-label={t("Pedido do suporte")}>
          <h2>{t("Pedido do suporte")}</h2>
          <p>{pending.reason}</p>
          {active ? (
            <p className="muted">{t("Já existe um acesso liberado.")}</p>
          ) : (
            <form action={grantSupport} className="stack">
              {hidden}
              <input type="hidden" name="request" value={pending.id} />
              {hoursField}
              <button type="submit">{t("Liberar o diagnóstico")}</button>
            </form>
          )}
          <form action={denySupport}>
            {hidden}
            <input type="hidden" name="request" value={pending.id} />
            <button type="submit">{t("Recusar")}</button>
          </form>
        </section>
      ) : null}

      {!active ? (
        <section className="card" aria-label={t("Liberar por conta própria")}>
          <h2>{t("Liberar por conta própria")}</h2>
          <form action={grantSupport} className="stack">
            {hidden}
            <label>
              {t("Motivo")}
              <textarea name="reason" required minLength={REASON_MIN} maxLength={REASON_MAX} rows={2} />
            </label>
            {hoursField}
            <button type="submit">{t("Liberar o diagnóstico")}</button>
          </form>
        </section>
      ) : null}

      <section aria-label={t("Histórico")}>
        <h2>{t("Histórico")}</h2>
        {rows.length === 0 ? (
          <p className="muted">{t("Nenhum pedido ou liberação até agora.")}</p>
        ) : (
          <ul className="list">
            {rows.map((r) => (
              <li key={r.id}>
                <strong>{t(supportStatusLabel(r.status, r.active))}</strong> · {r.reason}
                <br />
                <span className="muted">
                  {formatDate(locale, r.decided_at ?? r.requested_at ?? "")}
                  {r.uses > 0 ? <> · {r.uses} {t("consultas")}</> : null}
                </span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <p>
        <Link href={`/empresas/${account.id}`}>{t("Voltar")}</Link>
      </p>
    </main>
  );
}
