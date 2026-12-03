"use client";

import Link from "next/link";
import { useActionState, useEffect, useRef } from "react";
import { useT } from "@/lib/i18n/client";
import { tokenFrom } from "@/lib/invitations";
import { acceptChannelLink } from "./actions";
import { INITIAL_LINK_ANSWER } from "./state";

const KEY = "bortys-canal";

/** O código chega depois do `#`, que o navegador não envia a servidor nenhum; fica só nesta aba. */
function keptToken(): string {
  const fromLink = tokenFrom(window.location.hash);
  if (window.location.hash) window.history.replaceState(null, "", window.location.pathname);
  try {
    if (fromLink) window.sessionStorage.setItem(KEY, fromLink);
    return fromLink ?? tokenFrom(window.sessionStorage.getItem(KEY)) ?? "";
  } catch {
    return fromLink ?? "";
  }
}

export function AcceptLink() {
  const t = useT();
  const [state, action, pending] = useActionState(acceptChannelLink, INITIAL_LINK_ANSWER);
  const field = useRef<HTMLInputElement>(null);
  const token = useRef("");

  useEffect(() => {
    token.current = keptToken() || token.current;
    if (field.current && !field.current.value) field.current.value = token.current;
  });

  useEffect(() => {
    if (state.stage !== "accepted") return;
    try {
      window.sessionStorage.removeItem(KEY);
    } catch {
      // sem armazenamento, não há o que apagar
    }
    token.current = "";
  }, [state.stage]);

  if (state.stage === "accepted") {
    return (
      <div className="card stack" role="status">
        <p>{t("Vínculo criado. Você já pode falar com a empresa por aqui.")}</p>
        <p>
          <Link href={`/canal/${state.link}`}>{t("Abrir meu canal")}</Link>
        </p>
      </div>
    );
  }
  return (
    <form action={action} className="card stack">
      <label>
        {t("Código ou link do convite")}
        <input ref={field} name="token" autoComplete="off" autoCapitalize="none" maxLength={2048} required />
      </label>
      <p role="alert" className="error">
        {state.error ? t(state.error) : ""}
      </p>
      <button type="submit" disabled={pending}>
        {pending ? t("Vinculando…") : t("Criar vínculo")}
      </button>
    </form>
  );
}
