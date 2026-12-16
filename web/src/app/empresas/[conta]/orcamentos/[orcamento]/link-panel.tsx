"use client";

import { useActionState, useRef, useState } from "react";
import { inviteText, mailtoHref, smsHref, whatsappHref, type ShareHow } from "@/lib/closing";
import { useT } from "@/lib/i18n/client";
import { createLink, markShared, type NewLink } from "../closing-actions";

/**
 * Gerar e compartilhar o Link de Aceite. Três coisas diferentes, ditas assim na tela:
 *  1. link gerado (existe, ainda ninguém recebeu);
 *  2. link compartilhado (a equipe diz que copiou ou abriu o aplicativo dela: é uma anotação, não uma prova de entrega);
 *  3. mensagem enviada pelo Bortys (hoje não existe: nenhum canal de envio está ligado, e nada é simulado).
 * O código só aparece aqui, uma vez; depois de sair da tela não há como recuperá-lo (gera-se outro e revoga-se este).
 */
export function LinkPanel(props: { tenant: string; unit: string; quote: string; proposal: string; company: string; days: number }) {
  const t = useT();
  const [state, action, pending] = useActionState<NewLink, FormData>(createLink, null);
  const [shared, setShared] = useState<ShareHow[]>([]);
  const [copyFailed, setCopyFailed] = useState(false);
  const field = useRef<HTMLInputElement>(null);
  const made = state?.ok ? state : null;

  async function note(how: ShareHow) {
    if (!made) return;
    const saved = await markShared(made.linkId, props.tenant, props.unit, how);
    if (saved) setShared((list) => (list.includes(how) ? list : [...list, how]));
  }
  async function copy() {
    if (!made) return;
    try {
      await navigator.clipboard.writeText(made.url);
      setCopyFailed(false);
      await note("copy");
    } catch {
      // sem permissão de área de transferência: seleciona o texto para a pessoa copiar; nada é anotado
      field.current?.select();
      setCopyFailed(true);
    }
  }
  async function share() {
    if (!made || typeof navigator.share !== "function") return;
    try {
      await navigator.share({ text: inviteText(made.company, made.url) });
      await note("native_share");
    } catch {
      // cancelado pela pessoa: nada foi compartilhado, nada é anotado
    }
  }

  const text = made ? inviteText(made.company, made.url) : "";
  return (
    <div className="stack">
      <form action={action} className="stack">
        <input type="hidden" name="tenant" value={props.tenant} />
        <input type="hidden" name="unit" value={props.unit} />
        <input type="hidden" name="quote" value={props.quote} />
        <input type="hidden" name="proposal" value={props.proposal} />
        <input type="hidden" name="company" value={props.company} />
        <label>
          {t("Validade do link em dias")}
          <input name="days" inputMode="numeric" defaultValue={String(props.days)} pattern="\d{1,2}" />
        </label>
        <button type="submit" disabled={pending}>{t("Gerar Link de Aceite")}</button>
      </form>
      {state && !state.ok ? (
        <p role="alert" className="error">{t(state.notice === "muitos" ? "Há links ativos demais para esta proposta. Revogue algum antes de gerar outro." : state.notice === "negado" ? "Seu acesso não permite esta ação." : state.notice === "estado" ? "Esse passo não é possível na situação atual do orçamento." : "Não foi possível gerar o link. Confira os dados e tente de novo.")}</p>
      ) : null}
      {made ? (
        <div className="card" role="status" aria-label={t("Link gerado")}>
          <p><strong>{t("Link gerado.")}</strong> {t("Ele aparece só agora: copie ou compartilhe antes de sair desta página.")}</p>
          <input ref={field} readOnly value={made.url} aria-label={t("Endereço do Link de Aceite")} onFocus={(e) => e.currentTarget.select()} />
          <p className="inline">
            <button type="button" onClick={copy}>{t("Copiar link")}</button>
            {typeof navigator !== "undefined" && typeof navigator.share === "function" ? (
              <button type="button" onClick={share}>{t("Compartilhar pelo aparelho")}</button>
            ) : null}
            <a href={whatsappHref(text)} target="_blank" rel="noopener noreferrer" onClick={() => note("whatsapp_link")}>{t("Abrir no WhatsApp")}</a>
            <a href={mailtoHref(t("Sua proposta"), text)} onClick={() => note("email_link")}>{t("Abrir no e-mail")}</a>
            <a href={smsHref(text)} onClick={() => note("sms_link")}>{t("Abrir nas mensagens")}</a>
          </p>
          {copyFailed ? <p className="error" role="alert">{t("Não consegui copiar sozinho. O endereço está selecionado: copie à mão.")}</p> : null}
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
