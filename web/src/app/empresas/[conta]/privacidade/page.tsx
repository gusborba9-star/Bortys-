import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { adulthoodNotices, companyPrivacy, dataRequests, incidentNotices, retentionRules } from "@/lib/data/privacy";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import {
  alertLabel,
  DONE_REASONS,
  noticeKindLabel,
  NOTE_MAX,
  privacyNotice,
  REFUSAL_REASONS,
  requestKindLabel,
  resolutionLabel,
  retentionClassLabel,
  retentionFromLabel,
  SECTOR_LABEL,
  SECTORS,
  severityLabel,
  sourceLabel,
} from "@/lib/privacy";
import { acknowledgeNotice, eraseData, resolveRequest, setContact, setSector } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Privacidade da empresa · Bortys") };
}

export default async function CompanyPrivacyPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const [summary, rules, requests, notices, adulthood] = await Promise.all([
    companyPrivacy(account.id),
    retentionRules(account.id),
    dataRequests(account.id, "open"),
    incidentNotices(account.id),
    adulthoodNotices(account.id),
  ]);
  if (summary === null) notFound();
  const message = privacyNotice((await searchParams).aviso);
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  const reasonLabel = (code: string) => t(resolutionLabel(code) ?? "Pedido");
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar")}</Link>
      </p>
      <h1>{t("Privacidade da empresa")}</h1>
      <p className="muted">{account.name}</p>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}

      {summary.can_manage ? (
        <>
          <section className="card" aria-label={t("Tipo da empresa")}>
            <h2>{t("Tipo da empresa")}</h2>
            <p className="muted">{t("O tipo define a base legal do canal: empresa de saúde atende sem pedir consentimento; as demais pedem o consentimento de cada pessoa.")}</p>
            <form action={setSector} className="stack">
              {hidden}
              <select name="sector" defaultValue={summary.care_sector} aria-label={t("Tipo da empresa")}>
                {SECTORS.map((sector) => (
                  <option key={sector} value={sector}>
                    {t(SECTOR_LABEL[sector])}
                  </option>
                ))}
              </select>
              <button type="submit">{t("Salvar tipo")}</button>
            </form>
          </section>
          <section className="card" aria-label={t("Encarregado de dados")}>
            <h2>{t("Encarregado de dados")}</h2>
            <p className="muted">{t("Este e-mail aparece para o paciente quando um pedido passa do prazo.")}</p>
            <form action={setContact} className="stack">
              {hidden}
              <input name="email" type="email" maxLength={254} defaultValue={summary.privacy_contact ?? ""} aria-label={t("E-mail do encarregado")} />
              <button type="submit">{t("Salvar contato")}</button>
            </form>
          </section>
        </>
      ) : null}

      {notices && notices.length > 0 ? (
        <section className="card" aria-label={t("Avisos de incidente")}>
          <h2>{t("Avisos de incidente")}</h2>
          <ul>
            {notices.map((notice) => (
              <li key={notice.notice_id}>
                <strong>{t(noticeKindLabel(notice.kind))}</strong> · {t(severityLabel(notice.severity))} · {formatDate(t.locale, notice.sent_at)}
                <p>{notice.summary}</p>
                {notice.acknowledged_at ? (
                  <p className="muted">{t("Recebimento confirmado em {date}.", { date: formatDate(t.locale, notice.acknowledged_at) })}</p>
                ) : (
                  <form action={acknowledgeNotice}>
                    {hidden}
                    <input type="hidden" name="notice" value={notice.notice_id} />
                    <button type="submit">{t("Confirmar recebimento")}</button>
                  </form>
                )}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      {requests !== null ? (
        <section className="card" aria-label={t("Pedidos dos titulares")}>
          <h2>{t("Pedidos dos titulares")}</h2>
          <p className="muted">
            {t("Prazo de 15 dias corridos. Em aberto: {open} · atrasados: {late}", { open: summary.open_requests, late: summary.overdue_requests })}
          </p>
          {requests.length === 0 ? <p className="muted">{t("Nenhum pedido em aberto.")}</p> : null}
          {requests.map((row) => (
            <article key={row.request_id} className="card">
              <h3>
                {t(requestKindLabel(row.kind))} · {row.customer_name}
              </h3>
              <p>
                {t(sourceLabel(row.source))} · {formatDate(t.locale, row.created_at)} · {t("vence em {date}", { date: formatDate(t.locale, row.due_at) })}
              </p>
              <p className={row.alert === "overdue" || row.alert === "day14" ? "error" : undefined}>{t(alertLabel(row.alert))}</p>
              {row.reiterations > 0 ? <p>{t("Reiterado {count} vez(es) pelo titular.", { count: row.reiterations })}</p> : null}
              {row.note ? <p>{row.note}</p> : null}
              <form action={resolveRequest} className="stack">
                {hidden}
                <input type="hidden" name="request" value={row.request_id} />
                <label>
                  {t("Resultado")}
                  <select name="outcome" defaultValue="done">
                    <option value="done">{t("Atendido")}</option>
                    <option value="refused">{t("Recusado (exige explicação)")}</option>
                  </select>
                </label>
                <label>
                  {t("Motivo")}
                  <select name="reason" defaultValue={row.kind === "correction" ? "corrected" : row.kind === "export" ? "exported" : "answered"}>
                    {[...DONE_REASONS, ...REFUSAL_REASONS].map((code) => (
                      <option key={code} value={code}>
                        {reasonLabel(code)}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("Explicação para o titular")}
                  <textarea name="note" rows={2} maxLength={NOTE_MAX} />
                </label>
                <button type="submit">{t("Responder pedido")}</button>
              </form>
              {row.kind === "export" ? (
                <p>
                  <a href={`/empresas/${account.id}/privacidade/exportar/${row.customer_id}`}>{t("Baixar a cópia dos dados")}</a>
                </p>
              ) : null}
              {row.kind === "deletion" ? (
                <form action={eraseData} className="stack">
                  {hidden}
                  <input type="hidden" name="request" value={row.request_id} />
                  <label>
                    <input type="checkbox" name="confirm" required /> {t("Confirmo a exclusão do contato. O histórico clínico e fiscal fica guardado pelo prazo legal.")}
                  </label>
                  <button type="submit">{t("Excluir os dados desta pessoa")}</button>
                </form>
              ) : null}
            </article>
          ))}
        </section>
      ) : null}

      {adulthood.length > 0 ? (
        <section className="card" aria-label={t("Maioridade chegando")}>
          <h2>{t("Maioridade chegando")}</h2>
          <ul>
            {adulthood.map((row) => (
              <li key={row.customer_id}>
                <Link href={`/empresas/${account.id}/clientes/${row.customer_id}`}>{row.customer_name}</Link> ·{" "}
                {t("faz 18 anos em {date}", { date: formatDate(t.locale, row.turns_on) })}
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="card" aria-label={t("Prazos de guarda")}>
        <h2>{t("Prazos de guarda")}</h2>
        <ul>
          {rules.map((rule) => (
            <li key={rule.retention_class}>
              <strong>{t(retentionClassLabel(rule.retention_class))}</strong>:{" "}
              {rule.retention_years === null ? "" : `${t("{years} anos", { years: rule.retention_years })} `}
              {t(retentionFromLabel(rule.retention_from))}
            </li>
          ))}
        </ul>
      </section>
    </main>
  );
}
