import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { channelNotice, closureReasonLabel, SENTINEL_OUTCOME_LABEL, SENTINEL_OUTCOMES, sentinelRuleLabel, sentinelRuleWhy } from "@/lib/channel";
import { myAccounts } from "@/lib/data/access";
import { channelSentinel, dueClosures, sentinelPolicy } from "@/lib/data/channel";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { askCheckin, resolveSignal } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Sentinela de continuidade · Bortys") };
}

export default async function SentinelPage({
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
  const [rows, policy, due] = await Promise.all([channelSentinel(account.id), sentinelPolicy(account.id), dueClosures(account.id)]);
  if (rows === null || policy === null || due === null) notFound();
  const { aviso } = await searchParams;
  const message = channelNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/canal`}>{t("Voltar ao canal")}</Link>
      </p>
      <h1>{t("Sentinela de continuidade")}</h1>
      <p className="muted">
        {account.name} · {t("avisa depois de {days} dias sem retorno e de {wait} dias sem resposta", { days: policy.return_days, wait: policy.checkin_wait_days })}
      </p>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}
      <p className="muted">
        {t("São sinais de continuidade do acompanhamento, não avaliação clínica. Decidir só adia o aviso por um prazo fixo; se nada mudar, ele volta.")}
      </p>
      {due.length === 0 ? null : (
        <section className="card" aria-label={t("Encerramentos com aviso vencido")}>
          <h2>{t("Encerramentos com aviso vencido")}</h2>
          <p className="muted">{t("O aviso terminou e o vínculo continua aberto: conclua ou cancele na ficha.")}</p>
          <ul>
            {due.map((row) => {
              const reason = closureReasonLabel(row.cl_reason);
              return (
                <li key={row.cl_id}>
                  <Link href={`/empresas/${account.id}/clientes/${row.cl_customer}`}>
                    <strong>{row.cl_customer_name}</strong>
                  </Link>{" "}
                  <span className="muted">
                    · {reason ? t(reason) : row.cl_reason} · {t("aviso terminou em {date}", { date: formatDate(t.locale, row.cl_notice_until) })}
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {rows.length === 0 ? (
        <p className="muted">{t("Nenhum sinal agora: o acompanhamento está em dia.")}</p>
      ) : (
        <ul>
          {rows.map((row) => {
            const label = sentinelRuleLabel(row.s_rule);
            const why = sentinelRuleWhy(row.s_rule);
            return (
              <li key={`${row.s_customer}-${row.s_rule}`} className="card">
                <p>
                  <Link href={`/empresas/${account.id}/clientes/${row.s_customer}`}>
                    <strong>{row.s_customer_name}</strong>
                  </Link>{" "}
                  · <strong>{label ? t(label) : row.s_rule}</strong>
                </p>
                <p className="muted">
                  {t("parado há {days} dia(s), desde {date}", { days: row.s_days, date: formatDate(t.locale, row.s_since) })}
                  {why ? ` · ${t(why)}` : ""}
                </p>
                <form action={resolveSignal} className="stack">
                  {hidden}
                  <input type="hidden" name="customer" value={row.s_customer} />
                  <input type="hidden" name="rule" value={row.s_rule} />
                  <label>
                    {t("O que você decidiu")}
                    <select name="outcome" defaultValue="task">
                      {SENTINEL_OUTCOMES.map((outcome) => (
                        <option key={outcome} value={outcome}>
                          {t(SENTINEL_OUTCOME_LABEL[outcome])}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button type="submit">{t("Registrar decisão")}</button>
                </form>
                {row.s_link ? (
                  <form action={askCheckin} className="stack">
                    {hidden}
                    <input type="hidden" name="link" value={row.s_link} />
                    <input type="hidden" name="purpose" value="checkin" />
                    <label>
                      {t("Pergunta curta (opcional)")}
                      <input name="note" maxLength={200} />
                    </label>
                    <button type="submit">{t("Enviar check-in")}</button>
                  </form>
                ) : null}
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
