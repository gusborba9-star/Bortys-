"use client";

import { useActionState } from "react";
import { authenticatorLink } from "@/lib/mfa";
import { startEnrollment } from "./actions";
import { CodeForm } from "./code-form";
import { INITIAL_ENROLL_STATE } from "./state";
import { useT } from "@/lib/i18n/client";

export function Enroll() {
  const t = useT();
  const [state, action, pending] = useActionState(startEnrollment, INITIAL_ENROLL_STATE);
  const link = state.pending ? authenticatorLink(state.pending.uri) : null;
  return (
    <>
      <form action={action} className="stack">
        <p role="alert" className="error">
          {state.error ? t(state.error) : ""}
        </p>
        <button type="submit" disabled={pending}>
          {state.pending ? t("Gerar outra chave") : t("Ativar segundo fator")}
        </button>
      </form>
      {state.pending ? (
        <div className="stack">
          <p>
            {t(
              "Adicione esta chave no seu aplicativo autenticador. Ela aparece só agora. Depois digite o código que ele mostrar.",
            )}
          </p>
          {/* eslint-disable-next-line @next/next/no-img-element -- imagem gerada na hora, sem endereço */}
          <img src={state.pending.image} alt={t("Código QR da chave")} className="qr" width={200} height={200} />
          <label>
            {t("Chave")}
            <input readOnly value={state.pending.secret} onFocus={(event) => event.currentTarget.select()} />
          </label>
          {link ? (
            <p>
              <a href={link}>{t("Abrir no aplicativo autenticador")}</a>
            </p>
          ) : null}
          <CodeForm key={state.pending.factor} factor={state.pending.factor} />
        </div>
      ) : null}
    </>
  );
}
