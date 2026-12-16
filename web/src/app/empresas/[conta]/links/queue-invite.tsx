"use client";

import { useActionState, useState } from "react";
import { CHANNEL_LABEL, CHANNELS, channelNotice, type InviteLinkKind } from "@/lib/channel-links";
import { useT } from "@/lib/i18n/client";
import { queueInviteMessage, type QueueState } from "./queue-actions";

/**
 * Depois de gerar um link: colocar na fila a mensagem que o leva ao cliente. Colocar na fila NÃO é enviar (nenhum provedor está
 * ligado) e NÃO é compartilhar; o estado real de cada mensagem está na fila da ordem.
 */
export function QueueInvite(props: { tenant: string; unit: string; customer: string; link: string; kind: InviteLinkKind; text: string; company: string }) {
  const t = useT();
  const [state, action, pending] = useActionState<QueueState, FormData>(queueInviteMessage, null);
  const [channel, setChannel] = useState<string>("whatsapp");
  const [key] = useState(() => crypto.randomUUID().replaceAll("-", ""));
  const notice = state ? channelNotice(state.notice) : null;
  return (
    <form action={action} className="stack">
      <input type="hidden" name="tenant" value={props.tenant} />
      <input type="hidden" name="unit" value={props.unit} />
      <input type="hidden" name="customer" value={props.customer} />
      <input type="hidden" name="link" value={props.link} />
      <input type="hidden" name="kind" value={props.kind} />
      <input type="hidden" name="key" value={key} />
      <label>
        {t("Canal")}
        <select name="channel" value={channel} onChange={(e) => setChannel(e.target.value)}>
          {CHANNELS.map((c) => <option key={c} value={c}>{t(CHANNEL_LABEL[c])}</option>)}
        </select>
      </label>
      {channel === "email" ? (
        <label>
          {t("Assunto (só e-mail)")}
          <input name="subject" defaultValue={props.company} minLength={3} maxLength={120} required />
        </label>
      ) : null}
      <label>
        {t("Mensagem")}
        <textarea name="body" rows={3} defaultValue={props.text} minLength={3} maxLength={1000} required />
      </label>
      <button type="submit" disabled={pending}>{t("Colocar na fila")}</button>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text)}</p> : null}
    </form>
  );
}
