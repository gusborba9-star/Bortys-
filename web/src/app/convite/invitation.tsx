"use client";

import Link from "next/link";
import { useActionState, useEffect, useRef } from "react";
import { formatDate, tokenFrom } from "@/lib/invitations";
import { answerInvitation, switchAccount } from "./actions";
import { INITIAL_ANSWER_STATE } from "./state";
import { useT } from "@/lib/i18n/client";
import { roleName } from "@/lib/roles";

const KEY = "bortys-convite";

/**
 * O código chega depois do `#`, que o navegador não envia a servidor nenhum. Sai da barra de endereço
 * e fica só nesta aba, para sobreviver à ida ao login.
 */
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

function forget() {
  try {
    window.sessionStorage.removeItem(KEY);
  } catch {
    // sem armazenamento, não há o que apagar
  }
}

export function Invitation({ email }: { email: string | null }) {
  const t = useT();
  const [state, action, pending] = useActionState(answerInvitation, INITIAL_ANSWER_STATE);
  const field = useRef<HTMLInputElement>(null);
  const token = useRef("");

  useEffect(() => {
    token.current = keptToken() || token.current;
    if (field.current && !field.current.value) field.current.value = token.current;
  });

  useEffect(() => {
    if (state.stage !== "accepted") return;
    forget();
    token.current = "";
  }, [state.stage]);

  if (email === null) {
    return (
      <div className="card stack">
        <p>{t("Para ver e aceitar o convite, entre com o e-mail que o recebeu.")}</p>
        <p>
          <Link href="/login?next=%2Fconvite" prefetch={false}>
            {t("Entrar")}
          </Link>
        </p>
        <p className="muted">{t("Ainda não tem senha? Fale com quem convidou você.")}</p>
      </div>
    );
  }

  if (state.stage === "accepted") {
    return (
      <div className="card stack" role="status">
        <p>{t("Convite aceito. A empresa já aparece nas suas contas.")}</p>
        <p>
          <Link href="/">{t("Ir para minhas contas")}</Link>
        </p>
      </div>
    );
  }

  return (
    <div className="card stack">
      <p className="muted">{t("Você entrou como {email}.", { email })}</p>
      {state.stage === "preview" ? (
        <form action={action} className="stack">
          <input type="hidden" name="token" value={state.token} />
          <input type="hidden" name="intent" value="accept" />
          <h2>{state.company}</h2>
          <ul>
            {state.grants.map((grant, index) => (
              <li key={index}>
                {roleName(t, grant.role)} <span className="muted">· {grant.unit ?? t("todas as unidades")}</span>
              </li>
            ))}
          </ul>
          <p className="muted">{t("Vale até {date}.", { date: formatDate(t.locale, state.expires) })}</p>
          <button type="submit" disabled={pending}>
            {pending ? t("Aceitando…") : t("Aceitar convite")}
          </button>
        </form>
      ) : (
        <form action={action} className="stack">
          <label>
            {t("Código ou link do convite")}
            <input ref={field} name="token" autoComplete="off" autoCapitalize="none" maxLength={2048} required />
          </label>
          <p role="alert" className="error">
            {state.error ? t(state.error) : ""}
          </p>
          <button type="submit" disabled={pending}>
            {pending ? t("Procurando…") : t("Ver convite")}
          </button>
        </form>
      )}
      <form action={switchAccount}>
        <button type="submit">{t("Sair e entrar com outro e-mail")}</button>
      </form>
    </div>
  );
}
