"use client";

import { useActionState, useRef, useState } from "react";
import { useT } from "@/lib/i18n/client";
import { linkInviteText } from "@/lib/links";
import { QueueInvite } from "../../links/queue-invite";
import { createBookingLink, type NewBookingLink } from "./actions";

export function BookingLinkMaker(props: { tenant: string; unit: string; booking: string; customer: string; company: string }) {
  const t = useT();
  const [state, action, pending] = useActionState<NewBookingLink, FormData>(createBookingLink, null);
  const [copyFailed, setCopyFailed] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  const made = state?.ok ? state : null;
  async function copy() {
    if (!made) return;
    try {
      await navigator.clipboard.writeText(made.url);
      setCopyFailed(false);
    } catch {
      field.current?.select();
      setCopyFailed(true);
    }
  }
  return (
    <div className="stack">
      <form action={action} className="inline">
        <input type="hidden" name="tenant" value={props.tenant} />
        <input type="hidden" name="unit" value={props.unit} />
        <input type="hidden" name="booking" value={props.booking} />
        <input type="hidden" name="days" value="14" />
        <button type="submit" disabled={pending}>{t("Gerar link de remarcação")}</button>
      </form>
      {state && !state.ok ? (
        <p role="alert" className="error">
          {t(state.notice === "negado" ? "Seu acesso não permite esta ação." : state.notice === "estado" ? "Esse passo não é possível na situação atual." : state.notice === "muitos" ? "Limite atingido. Tente mais tarde ou revogue algo antes." : state.notice === "desligado" ? "Este recurso não está ligado nesta empresa." : state.notice === "invalido" ? "Esta reserva não pode ter link: precisa estar confirmada, no futuro e com cliente." : "Não foi possível concluir. Tente de novo.")}
        </p>
      ) : null}
      {made ? (
        <div className="card" role="status" aria-label={t("Link gerado")}>
          <p><strong>{t("Link gerado.")}</strong> {t("Ele aparece só agora: copie antes de sair desta página.")}</p>
          <input ref={field} readOnly value={made.url} aria-label={t("Endereço do link")} onFocus={(e) => e.currentTarget.select()} />
          <p className="inline"><button type="button" onClick={copy}>{t("Copiar link")}</button></p>
          {copyFailed ? <p className="error" role="alert">{t("Não consegui copiar sozinho. O endereço está selecionado: copie à mão.")}</p> : null}
          <details>
            <summary>{t("Colocar a mensagem na fila")}</summary>
            <QueueInvite tenant={props.tenant} unit={props.unit} customer={props.customer} link={made.linkId} kind="booking_change" text={linkInviteText("booking_change", props.company, made.url)} company={props.company} />
          </details>
          <p className="muted">{t("O link nunca vale depois do início do horário. O Bortys não envia este link por conta própria.")}</p>
        </div>
      ) : null}
    </div>
  );
}
