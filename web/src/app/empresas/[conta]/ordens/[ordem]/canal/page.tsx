import type { Metadata } from "next";
import Link from "next/link";
import { randomUUID } from "node:crypto";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { orderChannel, outboxOf } from "@/lib/data/channel-links";
import { customerAttachments } from "@/lib/data/field";
import { orderHead } from "@/lib/data/materials";
import { customerNames } from "@/lib/data/operations";
import { CHANNEL_LABEL, CHANNELS, channelNotice, OUTBOX_STATUS_LABEL, UPDATE_KIND_LABEL, UPDATE_KINDS } from "@/lib/channel-links";
import { formatDateTime } from "@/lib/i18n/format";
import { isUuid } from "@/lib/invitations";
import { REQUEST_STATE_LABEL } from "@/lib/links";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { cancelMessage, cancelRequest, publishUpdate, queueMessage, requeueMessage, shareItem, unshareItem } from "./actions";
import { RequestMaker } from "./request-maker";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Canal com o cliente · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

export default async function OrderChannelPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; ordem: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, ordem } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account || !isUuid(ordem)) notFound();
  const head = await orderHead(account.id, ordem);
  if (!head) notFound();
  const [channel, outbox, attachments, people] = await Promise.all([
    orderChannel(account.id, head.unit_id, head.id),
    outboxOf(account.id, head.unit_id, head.customer_id),
    customerAttachments(account.id, head.customer_id).catch(() => null),
    customerNames(account.id, [head.customer_id]),
  ]);
  const notice = channelNotice(one((await searchParams).aviso));
  const when = (iso: string) => formatDateTime(t.locale, iso, "short");
  const open = head.status !== "cancelled";
  const sharedIds = new Set((channel?.items ?? []).filter((i) => !i.unshared_at).map((i) => i.attachment));
  const shareable = (attachments ?? []).filter((a) => a.status === "clean" && !sharedIds.has(a.id));
  const customerName = people.get(head.customer_id) ?? "";
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="unit" value={head.unit_id} />
      <input type="hidden" name="order" value={head.id} />
    </>
  );
  return (
    <main className="stack">
      <header>
        <p><Link href={`/empresas/${account.id}/ordens`}>{t("Ordens de serviço")}</Link></p>
        <h1>{t("Canal com o cliente")}</h1>
        {customerName ? <p className="muted">{customerName}</p> : null}
      </header>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text)}</p> : null}
      {channel === null ? (
        <p className="card">{t("Este recurso não está ligado nesta empresa ou seu acesso não permite ler o canal desta ordem.")}</p>
      ) : (
        <>
          <section className="card" aria-label={t("Andamento")}>
            <h2>{t("Andamento")}</h2>
            {open ? (
              <form action={publishUpdate} className="stack">
                {hidden}
                <label>
                  {t("Tipo")}
                  <select name="kind" defaultValue="note">
                    {UPDATE_KINDS.map((k) => <option key={k} value={k}>{t(UPDATE_KIND_LABEL[k]!)}</option>)}
                  </select>
                </label>
                <label>
                  {t("O que o cliente vai ler")}
                  <textarea name="body" rows={3} minLength={3} maxLength={1000} required />
                </label>
                <button type="submit">{t("Publicar para o cliente")}</button>
              </form>
            ) : null}
            <ul className="stack">
              {channel.updates.map((u) => (
                <li key={u.id}><span className="muted">{when(u.at)}</span> · <strong>{t(UPDATE_KIND_LABEL[u.kind] ?? "Aviso")}</strong>: {u.body}</li>
              ))}
              {channel.updates.length === 0 ? <li className="muted">{t("Nada publicado ainda.")}</li> : null}
            </ul>
          </section>

          <section className="card" aria-label={t("Pedidos ao cliente")}>
            <h2>{t("Pedidos ao cliente")}</h2>
            {open ? <RequestMaker tenant={account.id} unit={head.unit_id} order={head.id} company={account.name} customer={head.customer_id} /> : null}
            <ul className="stack">
              {channel.requests.map((r) => (
                <li key={r.id} className="stack">
                  <span><strong>{r.title}</strong> · {t(REQUEST_STATE_LABEL[r.state] ?? "Aguardando resposta")}{r.amount_cents !== null ? ` · ${formatMoney(r.amount_cents)}` : ""}</span>
                  {r.answer ? <span>{t("Resposta")}: {r.answer}</span> : null}
                  {r.answered_at ? <span className="muted">{when(r.answered_at)}</span> : null}
                  {r.state === "open" ? (
                    <form action={cancelRequest} className="inline">
                      {hidden}
                      <input type="hidden" name="request" value={r.id} />
                      <input name="reason" aria-label={t("Motivo")} placeholder={t("Motivo")} minLength={3} maxLength={300} required />
                      <button type="submit">{t("Cancelar pedido")}</button>
                    </form>
                  ) : null}
                </li>
              ))}
              {channel.requests.length === 0 ? <li className="muted">{t("Nenhum pedido ainda.")}</li> : null}
            </ul>
          </section>

          <section className="card" aria-label={t("Documentos do cliente")}>
            <h2>{t("Documentos que o cliente vê")}</h2>
            <p className="muted">{t("Só o nome do documento aparece para o cliente; o arquivo não é baixado por este link.")}</p>
            <ul className="stack">
              {channel.items.filter((i) => !i.unshared_at).map((i) => (
                <li key={i.id}>
                  {i.name} <span className="muted">· {when(i.shared_at)}</span>
                  <form action={unshareItem} className="inline">
                    {hidden}
                    <input type="hidden" name="item" value={i.id} />
                    <input name="reason" aria-label={t("Motivo")} placeholder={t("Motivo")} minLength={3} maxLength={300} required />
                    <button type="submit">{t("Retirar")}</button>
                  </form>
                </li>
              ))}
            </ul>
            {open && shareable.length > 0 ? (
              <form action={shareItem} className="stack">
                {hidden}
                <label>
                  {t("Documento do cliente")}
                  <select name="attachment" required>
                    {shareable.map((a) => <option key={a.id} value={a.id}>{a.file_name}</option>)}
                  </select>
                </label>
                <button type="submit">{t("Compartilhar com o cliente")}</button>
              </form>
            ) : null}
          </section>

          {channel.messages.length > 0 ? (
            <section className="card" aria-label={t("Recados do cliente")}>
              <h2>{t("Recados do cliente")}</h2>
              <ul className="stack">
                {channel.messages.map((m, i) => <li key={i}><span className="muted">{when(m.at)}</span> · {m.text}</li>)}
              </ul>
            </section>
          ) : null}
        </>
      )}

      <section className="card" aria-label={t("Mensagens")}>
        <h2>{t("Fila de mensagens")}</h2>
        <p className="muted">{t("Colocar na fila não é enviar: nenhum provedor de envio está ligado, então nada sai daqui. O estado de cada mensagem aparece abaixo.")}</p>
        {outbox === null ? (
          <p>{t("Este recurso não está ligado nesta empresa ou seu acesso não permite ler a fila.")}</p>
        ) : (
          <>
            {open ? (
              <form action={queueMessage} className="stack">
                {hidden}
                <input type="hidden" name="customer" value={head.customer_id} />
                <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
                <input type="hidden" name="template" value="order_update" />
                <label>
                  {t("Canal")}
                  <select name="channel" defaultValue="whatsapp">
                    {CHANNELS.map((c) => <option key={c} value={c}>{t(CHANNEL_LABEL[c])}</option>)}
                  </select>
                </label>
                <label>
                  {t("Assunto (só e-mail)")}
                  <input name="subject" maxLength={120} />
                </label>
                <label>
                  {t("Mensagem")}
                  <textarea name="body" rows={3} minLength={3} maxLength={1000} required />
                </label>
                <button type="submit">{t("Colocar na fila")}</button>
              </form>
            ) : null}
            <ul className="stack">
              {outbox.map((m) => (
                <li key={m.id} className="stack">
                  <span>
                    <strong>{t(CHANNEL_LABEL[m.channel as (typeof CHANNELS)[number]] ?? "WhatsApp")}</strong> · {t(OUTBOX_STATUS_LABEL[m.status] ?? "Na fila")}
                    {m.attempts > 0 ? ` · ${t("tentativas: {n}", { n: String(m.attempts) })}` : ""}
                    <span className="muted"> · {when(m.created_at)}</span>
                  </span>
                  {m.last_error ? <span className="muted">{t("Último erro")}: {m.last_error}</span> : null}
                  {m.status === "queued" ? (
                    <form action={cancelMessage} className="inline">
                      {hidden}
                      <input type="hidden" name="message" value={m.id} />
                      <input name="reason" aria-label={t("Motivo")} placeholder={t("Motivo")} minLength={3} maxLength={300} required />
                      <button type="submit">{t("Cancelar mensagem")}</button>
                    </form>
                  ) : null}
                  {m.status === "dead" ? (
                    <form action={requeueMessage} className="inline">
                      {hidden}
                      <input type="hidden" name="message" value={m.id} />
                      <input name="body" aria-label={t("Novo texto")} placeholder={t("Novo texto")} minLength={3} maxLength={1000} required />
                      <button type="submit">{t("Reenfileirar")}</button>
                    </form>
                  ) : null}
                </li>
              ))}
              {outbox.length === 0 ? <li className="muted">{t("Nenhuma mensagem ainda.")}</li> : null}
            </ul>
          </>
        )}
      </section>
    </main>
  );
}
