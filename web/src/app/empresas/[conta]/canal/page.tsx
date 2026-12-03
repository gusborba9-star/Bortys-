import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { channelNotice } from "@/lib/channel";
import { myAccounts } from "@/lib/data/access";
import { channelEntries, channelRequests, requestMatches } from "@/lib/data/channel";
import { memberNames } from "@/lib/data/customers";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { createEntry, decideRequest, revokeEntry } from "./actions";
import { EntryQr } from "./entry-qr";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Canal do cliente · Bortys") };
}

export default async function ChannelHubPage({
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
  const [entries, requests, names] = await Promise.all([channelEntries(account.id), channelRequests(account.id), memberNames(account.id)]);
  if (entries === null || requests === null) notFound();
  const matches = await Promise.all(requests.map((r) => requestMatches(account.id, r.request_id)));
  const { aviso } = await searchParams;
  const message = channelNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  const people = [...names.entries()].filter(([, n]) => n.name && !n.departed);
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar")}</Link>
      </p>
      <h1>{t("Canal do cliente")}</h1>
      <p className="muted">{account.name}</p>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}

      <section className="card" aria-label={t("Pedidos de vínculo")}>
        <h2>{t("Pedidos de vínculo")}</h2>
        {requests.length === 0 ? (
          <p className="muted">{t("Nenhum pedido esperando.")}</p>
        ) : (
          <ul>
            {requests.map((request, index) => (
              <li key={request.request_id}>
                <strong>{request.request_name}</strong> · {request.request_email}
                {request.request_phone ? ` · ${request.request_phone}` : ""} ·{" "}
                <span className="muted">
                  {request.request_entry} · {formatDate(t.locale, request.request_at)}
                </span>
                <form action={decideRequest} className="stack">
                  {hidden}
                  <input type="hidden" name="request" value={request.request_id} />
                  {(matches[index] ?? []).length > 0 ? (
                    <label>
                      {t("Já é um cliente?")}
                      <select name="customer" defaultValue="">
                        <option value="">{t("Não, criar um novo cadastro")}</option>
                        {(matches[index] ?? []).map((match) => (
                          <option key={match.customer_id} value={match.customer_id}>
                            {match.customer_name}
                          </option>
                        ))}
                      </select>
                    </label>
                  ) : null}
                  <p className="actions">
                    <button type="submit" name="decision" value="approve">
                      {t("Aprovar")}
                    </button>
                    <button type="submit" name="decision" value="reject">
                      {t("Recusar")}
                    </button>
                  </p>
                </form>
              </li>
            ))}
          </ul>
        )}
      </section>

      <section className="card" aria-label={t("QR da recepção")}>
        <h2>{t("QR da recepção")}</h2>
        <p className="muted">
          {t("Imprima e deixe à vista. Quem ler pede o vínculo e a equipe aprova; nada é liberado sozinho.")}
        </p>
        {entries.length === 0 ? <p className="muted">{t("Nenhum QR criado.")}</p> : null}
        <ul>
          {entries.map((entry) => (
            <li key={entry.entry_id}>
              <strong>{entry.entry_label}</strong>
              {entry.entry_unit ? ` · ${entry.entry_unit}` : ""}
              {entry.entry_professional ? ` · ${entry.entry_professional}` : ""}{" "}
              <span className="muted">{entry.entry_active ? t("Ativo") : t("Encerrado")}</span>
              {entry.entry_active ? (
                <>
                  <EntryQr code={entry.entry_code} label={entry.entry_label} />
                  <form action={revokeEntry}>
                    {hidden}
                    <input type="hidden" name="entry" value={entry.entry_id} />
                    <button type="submit">{t("Encerrar este QR")}</button>
                  </form>
                </>
              ) : null}
            </li>
          ))}
        </ul>
        <form action={createEntry} className="stack">
          {hidden}
          <label>
            {t("Nome do QR (ex.: Recepção)")}
            <input name="label" maxLength={80} required />
          </label>
          <label>
            {t("Unidade")}
            <select name="unit" defaultValue="">
              <option value="">{t("Qualquer")}</option>
              {account.units.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Profissional responsável")}
            <select name="member" defaultValue="">
              <option value="">{t("Quem aprovar")}</option>
              {people.map(([id, n]) => (
                <option key={id} value={id}>
                  {n.name}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Criar QR")}</button>
        </form>
      </section>
    </main>
  );
}
