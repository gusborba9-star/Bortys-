"use client";

import { useActionState, useRef, useState } from "react";
import { mailtoHref, smsHref, whatsappHref, type ShareHow } from "@/lib/closing";
import { useT } from "@/lib/i18n/client";
import { linkInviteText, type LinkKind } from "@/lib/links";
import { createDocumentLink, markDocumentShared, type NewDocLink } from "./actions";
import { QueueInvite } from "./queue-invite";

/**
 * Gerar e compartilhar um link da Central (cobrança ou acompanhamento da ordem). Três coisas diferentes, ditas assim na tela:
 * link gerado (existe), link compartilhado (anotação da equipe, não prova de entrega) e mensagem enviada pelo Bortys (não existe:
 * nenhum canal de envio está ligado, e nada é simulado). O código só aparece aqui, uma vez.
 */
export function LinkMaker(props: { tenant: string; unit: string; subject: string; kind: LinkKind; company: string; days: number; partial?: boolean; customer?: string | null }) {
  const t = useT();
  const [state, action, pending] = useActionState<NewDocLink, FormData>(createDocumentLink, null);
  const [shared, setShared] = useState<ShareHow[]>([]);
  const [copyFailed, setCopyFailed] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  const made = state?.ok ? state : null;

  async function note(how: ShareHow) {
    if (!made) return;
    const saved = await markDocumentShared(made.linkId, props.tenant, props.unit, how);
    if (saved) setShared((list) => (list.includes(how) ? list : [...list, how]));
  }
  async function copy() {
    if (!made) return;
    try {
      await navigator.clipboard.writeText(made.url);
      setCopyFailed(false);
      await note("copy");
    } catch {
      field.current?.select();
      setCopyFailed(true);
    }
  }
  async function share() {
    if (!made || typeof navigator.share !== "function") return;
    try {
      await navigator.share({ text: linkInviteText(props.kind, made.company, made.url) });
      await note("native_share");
    } catch {
      // cancelado pela pessoa: nada foi compartilhado, nada é anotado
    }
  }

  const text = made ? linkInviteText(props.kind, made.company, made.url) : "";
  const label = props.kind === "charge_payment" ? t("Gerar link de cobrança") : t("Gerar link de acompanhamento");
  return (
    <div className="stack">
      <form action={action} className="stack">
        <input type="hidden" name="tenant" value={props.tenant} />
        <input type="hidden" name="unit" value={props.unit} />
        <input type="hidden" name="subject" value={props.subject} />
        <input type="hidden" name="kind" value={props.kind} />
        <input type="hidden" name="company" value={props.company} />
        <label>
          {t("Validade do link em dias")}
          <input name="days" inputMode="numeric" defaultValue={String(props.days)} pattern="\d{1,2}" />
        </label>
        {props.partial ? (
          <label>
            {t("Valor parcial (deixe vazio para cobrar o saldo)")}
            <input name="amount" inputMode="decimal" />
          </label>
        ) : null}
        <button type="submit" disabled={pending}>{label}</button>
      </form>
      {state && !state.ok ? (
        <p role="alert" className="error">
          {t(state.notice === "negado" ? "Seu acesso não permite esta ação." : state.notice === "estado" ? "Esse passo não é possível na situação atual." : state.notice === "muitos" ? "Há links ativos demais para este item. Revogue algum antes de gerar outro." : state.notice === "invalido" ? "Confira os dados informados." : "Não foi possível concluir. Tente de novo.")}
        </p>
      ) : null}
      {made ? (
        <div className="card" role="status" aria-label={t("Link gerado")}>
          <p><strong>{t("Link gerado.")}</strong> {t("Ele aparece só agora: copie ou compartilhe antes de sair desta página.")}</p>
          <input ref={field} readOnly value={made.url} aria-label={t("Endereço do link")} onFocus={(e) => e.currentTarget.select()} />
          <p className="inline">
            <button type="button" onClick={copy}>{t("Copiar link")}</button>
            {typeof navigator !== "undefined" && typeof navigator.share === "function" ? (
              <button type="button" onClick={share}>{t("Compartilhar pelo aparelho")}</button>
            ) : null}
            <a href={whatsappHref(text)} target="_blank" rel="noopener noreferrer" onClick={() => note("whatsapp_link")}>{t("Abrir no WhatsApp")}</a>
            <a href={mailtoHref(props.company, text)} onClick={() => note("email_link")}>{t("Abrir no e-mail")}</a>
            <a href={smsHref(text)} onClick={() => note("sms_link")}>{t("Abrir nas mensagens")}</a>
          </p>
          {copyFailed ? <p className="error" role="alert">{t("Não consegui copiar sozinho. O endereço está selecionado: copie à mão.")}</p> : null}
          {props.customer ? (
            <details>
              <summary>{t("Colocar a mensagem na fila")}</summary>
              <QueueInvite tenant={props.tenant} unit={props.unit} customer={props.customer} link={made.linkId} kind={props.kind} text={text} company={props.company} />
            </details>
          ) : null}
          <p className="muted">
            {shared.length > 0
              ? t("Anotado como compartilhado. É uma anotação sua: o Bortys não enviou nenhuma mensagem.")
              : t("Ainda não compartilhado. O Bortys não envia este link por conta própria: nenhum canal de envio está ligado.")}
          </p>
        </div>
      ) : null}
    </div>
  );
}
