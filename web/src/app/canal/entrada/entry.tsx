"use client";

import Link from "next/link";
import { useActionState, useEffect, useRef } from "react";
import { entryCodeFrom } from "@/lib/channel";
import { useT } from "@/lib/i18n/client";
import { stepEntry } from "./actions";
import { INITIAL_ENTRY_ANSWER } from "./state";

const KEY = "bortys-canal-entrada";

/** O código do QR chega depois do `#` (nunca vai a servidor); fica só nesta aba. */
function keptCode(): string {
  const fromLink = entryCodeFrom(window.location.hash);
  if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);
  try {
    if (fromLink) window.sessionStorage.setItem(KEY, fromLink);
    return fromLink ?? entryCodeFrom(window.sessionStorage.getItem(KEY)) ?? "";
  } catch {
    return fromLink ?? "";
  }
}

export function KeepEntryCode() {
  useEffect(() => {
    keptCode();
  }, []);
  return null;
}

export function EntryRequest() {
  const t = useT();
  const [state, action, pending] = useActionState(stepEntry, INITIAL_ENTRY_ANSWER);
  const field = useRef<HTMLInputElement>(null);

  useEffect(() => {
    const code = keptCode();
    if (field.current && !field.current.value) field.current.value = code;
  });

  useEffect(() => {
    if (state.stage !== "sent") return;
    try {
      window.sessionStorage.removeItem(KEY);
    } catch {
      // sem armazenamento, não há o que apagar
    }
  }, [state.stage]);

  if (state.stage === "sent") {
    return (
      <div className="card stack" role="status">
        <p>{t("Pedido enviado. A equipe vai conferir e liberar o seu canal.")}</p>
        <p>
          <Link href="/canal">{t("Meu canal com a empresa")}</Link>
        </p>
      </div>
    );
  }
  if (state.stage === "form") {
    return (
      <form action={action} className="card stack">
        <input type="hidden" name="step" value="send" />
        <input type="hidden" name="code" value={state.code} />
        <p>{t("Pedir vínculo com {company}.", { company: state.company })}</p>
        {state.professional ? <p className="muted">{t("Atendimento com {name}.", { name: state.professional })}</p> : null}
        <label>
          {t("Seu nome")}
          <input name="name" autoComplete="name" maxLength={120} required />
        </label>
        <label>
          {t("Telefone (opcional)")}
          <input name="phone" type="tel" autoComplete="tel" maxLength={40} />
        </label>
        <p className="muted">{t("A equipe confere seus dados antes de liberar. Você pode cancelar o pedido quando quiser.")}</p>
        <p role="alert" className="error">
          {state.error ? t(state.error) : ""}
        </p>
        <button type="submit" disabled={pending}>
          {pending ? t("Enviando…") : t("Enviar pedido")}
        </button>
      </form>
    );
  }
  return (
    <form action={action} className="card stack">
      <label>
        {t("Código do QR")}
        <input ref={field} name="code" autoComplete="off" autoCapitalize="none" maxLength={2048} required />
      </label>
      <p role="alert" className="error">
        {state.error ? t(state.error) : ""}
      </p>
      <button type="submit" disabled={pending}>
        {pending ? t("Conferindo…") : t("Continuar")}
      </button>
    </form>
  );
}
