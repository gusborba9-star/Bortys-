import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import {
  channelNotice,
  HOLD_DAYS,
  HOLD_REASON_LABEL,
  HOLD_REASONS,
  holdReasonLabel,
  levelLabel,
  TRANSFER_REASON_LABEL,
  TRANSFER_REASONS,
} from "@/lib/channel";
import { myAccounts } from "@/lib/data/access";
import { channelPolicy, channelQueue } from "@/lib/data/channel";
import { memberNames } from "@/lib/data/customers";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { holdConversation, muteConversation, transferConversation } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Fila de conversas · Bortys") };
}

export default async function ChannelQueuePage({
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
  const [rows, names, policy] = await Promise.all([channelQueue(account.id), memberNames(account.id), channelPolicy(account.id)]);
  if (rows === null || policy === null) notFound();
  const { aviso } = await searchParams;
  const message = channelNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  const people = [...names.entries()].filter(([, n]) => n.name && !n.departed);
  const who = (id: string | null) => (id ? (names.get(id)?.name ?? t("Equipe")) : t("sem responsável"));
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/canal`}>{t("Voltar ao canal")}</Link>
      </p>
      <h1>{t("Fila de conversas")}</h1>
      <p className="muted">
        {account.name} · {t("prazo da primeira resposta: {hours} h", { hours: policy.first_response_hours })}
      </p>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}
      <p className="muted">
        {t("Silenciar só cala o aviso para você; conversa atrasada continua avisando. O prazo é operacional e não substitui a avaliação de quem atende.")}
      </p>
      {rows.length === 0 ? (
        <p className="muted">{t("Nenhuma conversa esperando resposta.")}</p>
      ) : (
        <ul>
          {rows.map((row) => {
            const hold = holdReasonLabel(row.q_hold_reason);
            return (
              <li key={row.q_link} className="card">
                <p>
                  <Link href={`/empresas/${account.id}/clientes/${row.q_customer}`}>
                    <strong>{row.q_customer_name}</strong>
                  </Link>{" "}
                  · <strong data-level={row.q_level}>{t(levelLabel(row.q_level))}</strong>
                </p>
                <p className="muted">
                  {t("{count} mensagem(ns) sem resposta desde {date}", { count: row.q_waiting, date: formatDate(t.locale, row.q_since) })} ·{" "}
                  {t("prazo até {date}", { date: formatDate(t.locale, row.q_deadline) })} · {who(row.q_assignee)}
                  {hold && row.q_hold_until ? ` · ${t(hold)} · ${t("até {date}", { date: formatDate(t.locale, row.q_hold_until) })}` : ""}
                  {row.q_muted ? ` · ${t("silenciada para você")}` : ""}
                </p>
                <form action={muteConversation}>
                  {hidden}
                  <input type="hidden" name="link" value={row.q_link} />
                  <input type="hidden" name="muted" value={row.q_muted ? "no" : "yes"} />
                  <button type="submit">{row.q_muted ? t("Reativar o aviso") : t("Silenciar para mim")}</button>
                </form>
                {row.q_level === "paused" ? (
                  <form action={holdConversation}>
                    {hidden}
                    <input type="hidden" name="link" value={row.q_link} />
                    <input type="hidden" name="days" value="0" />
                    <button type="submit">{t("Retomar o prazo")}</button>
                  </form>
                ) : (
                  <form action={holdConversation} className="stack">
                    {hidden}
                    <input type="hidden" name="link" value={row.q_link} />
                    <label>
                      {t("Pausar o prazo: motivo")}
                      <select name="reason" defaultValue="awaiting_patient">
                        {HOLD_REASONS.map((reason) => (
                          <option key={reason} value={reason}>
                            {t(HOLD_REASON_LABEL[reason])}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {t("por quantos dias")}
                      <select name="days" defaultValue="2">
                        {HOLD_DAYS.map((days) => (
                          <option key={days} value={days}>
                            {days}
                          </option>
                        ))}
                      </select>
                    </label>
                    <button type="submit">{t("Pausar")}</button>
                  </form>
                )}
                <form action={transferConversation} className="stack">
                  {hidden}
                  <input type="hidden" name="link" value={row.q_link} />
                  <label>
                    {t("Passar a conversa para")}
                    <select name="to" required defaultValue="">
                      <option value="" disabled>
                        {t("Escolha")}
                      </option>
                      {people
                        .filter(([id]) => id !== row.q_assignee)
                        .map(([id, n]) => (
                          <option key={id} value={id}>
                            {n.name}
                          </option>
                        ))}
                    </select>
                  </label>
                  <label>
                    {t("Motivo")}
                    <select name="reason" defaultValue="workload">
                      {TRANSFER_REASONS.map((reason) => (
                        <option key={reason} value={reason}>
                          {t(TRANSFER_REASON_LABEL[reason])}
                        </option>
                      ))}
                    </select>
                  </label>
                  <button type="submit">{t("Passar")}</button>
                </form>
              </li>
            );
          })}
        </ul>
      )}
    </main>
  );
}
