"use client";

import { useActionState } from "react";
import { authenticatorLink } from "@/lib/mfa";
import { startEnrollment } from "./actions";
import { CodeForm } from "./code-form";
import { INITIAL_ENROLL_STATE } from "./state";

export function Enroll() {
  const [state, action, pending] = useActionState(startEnrollment, INITIAL_ENROLL_STATE);
  const link = state.pending ? authenticatorLink(state.pending.uri) : null;
  return (
    <>
      <form action={action} className="stack">
        <p role="alert" className="error">
          {state.error}
        </p>
        <button type="submit" disabled={pending}>
          {state.pending ? "Gerar outra chave" : "Ativar segundo fator"}
        </button>
      </form>
      {state.pending ? (
        <div className="stack">
          <p>
            Adicione esta chave no seu aplicativo autenticador. Ela aparece só agora. Depois digite o código que ele
            mostrar.
          </p>
          {/* eslint-disable-next-line @next/next/no-img-element -- imagem gerada na hora, sem endereço */}
          <img src={state.pending.image} alt="Código QR da chave" width={200} height={200} />
          <label>
            Chave
            <input readOnly value={state.pending.secret} onFocus={(event) => event.currentTarget.select()} />
          </label>
          {link ? (
            <p>
              <a href={link}>Abrir no aplicativo autenticador</a>
            </p>
          ) : null}
          <CodeForm key={state.pending.factor} factor={state.pending.factor} />
        </div>
      ) : null}
    </>
  );
}
