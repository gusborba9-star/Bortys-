"use client";

import { useActionState } from "react";
import { signIn } from "./actions";
import { INITIAL_LOGIN_STATE } from "./state";

export function LoginForm({ next }: { next: string }) {
  const [state, action, pending] = useActionState(signIn, INITIAL_LOGIN_STATE);
  return (
    <form action={action} className="stack">
      <input type="hidden" name="next" value={next} />
      <label>
        E-mail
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
        Senha
        <input name="password" type="password" autoComplete="current-password" maxLength={72} required />
      </label>
      <p role="alert" className="error">
        {state.error}
      </p>
      <button type="submit" disabled={pending}>
        {pending ? "Entrando…" : "Entrar"}
      </button>
    </form>
  );
}
