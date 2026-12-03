"use client";

import Link from "next/link";
import { useActionState, useEffect, useRef } from "react";
import { useT } from "@/lib/i18n/client";
import { tokenFrom } from "@/lib/invitations";
import { stepChannelLink } from "./actions";
import { INITIAL_LINK_ANSWER } from "./state";

const KEY = "bortys-canal";

/** Quem ainda não entrou: guarda o código desta aba para depois do login. */
export function KeepToken() {
  useEffect(() => {
    keptToken();
  }, []);
  return null;
}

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
  const [state, action, pending] = useActionState(stepChannelLink, INITIAL_LINK_ANSWER);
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
  if (state.stage === "confirm") {
    return (
      <form action={action} className="card stack">
        <input type="hidden" name="step" value="accept" />
        <input type="hidden" name="token" value={state.token} />
        <p>
          {t("Você é {name}? Se for, vincule seu acesso a {company}.", { name: state.label, company: state.company })}
        </p>
        {state.professional ? <p className="muted">{t("Atendimento com {name}.", { name: state.professional })}</p> : null}
        <p className="muted">{t("Se não for você, feche esta página: nada foi vinculado.")}</p>
        <button type="submit" disabled={pending}>
          {pending ? t("Vinculando…") : t("Sim, sou eu: vincular")}
        </button>
      </form>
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
        {pending ? t("Conferindo…") : t("Criar vínculo")}
      </button>
    </form>
  );
}
