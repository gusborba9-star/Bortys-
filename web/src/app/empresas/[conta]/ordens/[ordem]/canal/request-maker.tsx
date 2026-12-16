"use client";

import { useActionState, useRef, useState } from "react";
import { useT } from "@/lib/i18n/client";
import { linkInviteText } from "@/lib/links";
import { QueueInvite } from "../../../links/queue-invite";
import { createRequest, type NewRequestLink } from "./actions";

/**
 * Cria um pedido ao cliente (informação ou aprovação). O link de resposta aparece uma única vez, aqui. Gerar o link não é enviar:
 * a equipe copia ou compartilha, ou coloca uma mensagem na fila abaixo.
 */
export function RequestMaker(props: { tenant: string; unit: string; order: string; company: string; customer: string }) {
  const t = useT();
  const [state, action, pending] = useActionState<NewRequestLink, FormData>(createRequest, null);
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
      <form action={action} className="stack">
        <input type="hidden" name="tenant" value={props.tenant} />
        <input type="hidden" name="unit" value={props.unit} />
        <input type="hidden" name="order" value={props.order} />
        <label>
          {t("Tipo")}
          <select name="kind" defaultValue="information">
            <option value="information">{t("Pedir uma informação")}</option>
            <option value="approval">{t("Pedir uma aprovação")}</option>
          </select>
        </label>
        <label>
          {t("Título")}
          <input name="title" minLength={3} maxLength={120} required />
        </label>
        <label>
          {t("O que você precisa do cliente")}
          <textarea name="body" rows={3} minLength={3} maxLength={1500} required />
        </label>
        <label>
          {t("Valor da aprovação (só para aprovação, opcional)")}
          <input name="amount" inputMode="decimal" />
        </label>
        <label>
          {t("Validade do link em dias")}
          <input name="days" inputMode="numeric" defaultValue="7" pattern="\d{1,2}" />
        </label>
        <button type="submit" disabled={pending}>{t("Criar pedido")}</button>
      </form>
      {state && !state.ok ? (
        <p role="alert" className="error">
          {t(state.notice === "negado" ? "Seu acesso não permite esta ação." : state.notice === "estado" ? "Esse passo não é possível na situação atual." : state.notice === "muitos" ? "Limite atingido. Tente mais tarde ou revogue algo antes." : state.notice === "desligado" ? "Este recurso não está ligado nesta empresa." : state.notice === "invalido" ? "Confira os dados informados." : "Não foi possível concluir. Tente de novo.")}
        </p>
      ) : null}
      {made ? (
        <div className="card" role="status" aria-label={t("Link gerado")}>
          <p><strong>{t("Pedido criado.")}</strong> {t("O link de resposta aparece só agora: copie ou use na fila de mensagens antes de sair desta página.")}</p>
          <input ref={field} readOnly value={made.url} aria-label={t("Endereço do link")} onFocus={(e) => e.currentTarget.select()} />
          <p className="inline"><button type="button" onClick={copy}>{t("Copiar link")}</button></p>
          {copyFailed ? <p className="error" role="alert">{t("Não consegui copiar sozinho. O endereço está selecionado: copie à mão.")}</p> : null}
          <details>
            <summary>{t("Colocar a mensagem na fila")}</summary>
            <QueueInvite tenant={props.tenant} unit={props.unit} customer={props.customer} link={made.linkId} kind="order_response" text={linkInviteText("order_response", props.company, made.url)} company={props.company} />
          </details>
          <p className="muted">{t("Ainda não enviado. O Bortys não envia este link por conta própria: nenhum canal de envio está ligado.")}</p>
        </div>
      ) : null}
    </div>
  );
}
