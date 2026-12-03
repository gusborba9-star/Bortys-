"use client";

import { useActionState, useState, useSyncExternalStore } from "react";
import { LINK_DAYS } from "@/lib/channel";
import { useT } from "@/lib/i18n/client";
import type { Message } from "@/lib/i18n/translate";
import { formatDate } from "@/lib/invitations";
import { createChannelLink } from "./channel-actions";
import { INITIAL_CHANNEL_LINK_STATE } from "./channel-state";

const never = () => () => {};

export function ChannelForm({ tenant, customer }: { tenant: string; customer: string }) {
  const t = useT();
  const [state, action, pending] = useActionState(createChannelLink, INITIAL_CHANNEL_LINK_STATE);
  const origin = useSyncExternalStore(never, () => window.location.origin, () => "");
  const [copied, setCopied] = useState<Message | "">("");
  const link = state.created ? `${origin}/canal#${state.created.token}` : "";
  return (
    <>
      <form action={action} className="stack">
        <input type="hidden" name="tenant" value={tenant} />
        <input type="hidden" name="customer" value={customer} />
        <label>
          {t("E-mail do cliente")}
          <input name="email" type="email" autoComplete="off" autoCapitalize="none" maxLength={254} required />
        </label>
        <label>
          {t("Vale por")}
          <select name="days" defaultValue="7">
            {LINK_DAYS.map((days) => (
              <option key={days} value={days}>
                {days === 1 ? t("1 dia") : t("{count} dias", { count: days })}
              </option>
            ))}
          </select>
        </label>
        <p role="alert" className="error">
          {state.error ? t(state.error) : ""}
        </p>
        <button type="submit" disabled={pending}>
          {pending ? t("Criando…") : t("Criar convite do canal")}
        </button>
      </form>
      {state.created ? (
        <div className="stack" role="status">
          <p>
            {t("Convite criado para {email}, válido até {date}. Copie o link agora e envie ao cliente: ele não aparece de novo.", {
              email: state.created.email,
              date: formatDate(t.locale, state.created.expires),
            })}
          </p>
          <label>
            {t("Link do convite")}
            <input readOnly value={link} onFocus={(event) => event.currentTarget.select()} />
          </label>
          <button
            type="button"
            onClick={() =>
              navigator.clipboard.writeText(link).then(
                () => setCopied("Link copiado."),
                () => setCopied("Não deu para copiar: selecione o link e copie."),
              )
            }
          >
            {t("Copiar link")}
          </button>
          <p className="muted">{copied ? t(copied) : ""}</p>
        </div>
      ) : null}
    </>
  );
}
