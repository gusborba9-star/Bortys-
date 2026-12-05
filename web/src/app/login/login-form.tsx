"use client";

import { useActionState, useState } from "react";
import { signIn } from "./actions";
import { INITIAL_LOGIN_STATE } from "./state";
import { useT } from "@/lib/i18n/client";

export function LoginForm({ next }: { next: string }) {
  const t = useT();
  const [shown, setShown] = useState(false);
  const [state, action, pending] = useActionState(signIn, INITIAL_LOGIN_STATE);
  return (
    <form action={action} className="stack">
      <input type="hidden" name="next" value={next} />
      <label>
        {t("E-mail")}
        <input
          name="email"
          type="email"
          autoComplete="username"
          autoCapitalize="none"
          defaultValue={state.email}
          maxLength={254}
          required
        />
      </label>
      <label>
        {t("Senha")}
        <input name="password" type={shown ? "text" : "password"} autoComplete="current-password" maxLength={72} required />
      </label>
      <button type="button" className="ghost" aria-pressed={shown} aria-label={t("Exibir o que digitei")} onClick={() => setShown(!shown)}>
        {shown ? t("Ocultar") : t("Ver")}
      </button>
      <p role="alert" className="error">
        {state.error ? t(state.error) : ""}
      </p>
      <button type="submit" disabled={pending}>
        {pending ? t("Entrando…") : t("Entrar")}
      </button>
    </form>
  );
}
