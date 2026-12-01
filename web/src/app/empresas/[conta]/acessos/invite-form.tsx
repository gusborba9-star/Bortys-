"use client";

import { useActionState, useState, useSyncExternalStore } from "react";
import { formatDate, VALIDITY_DAYS } from "@/lib/invitations";
import { createInvitation } from "./actions";
import { INITIAL_INVITE_STATE } from "./state";

type Option = { id: string; name: string };

const never = () => () => {};

function Created({ email, token, expires }: { email: string; token: string; expires: string }) {
  // sem JavaScript sai o caminho; com ele, o endereço completo deste site
  const origin = useSyncExternalStore(never, () => window.location.origin, () => "");
  const [copied, setCopied] = useState("");
  const link = `${origin}/convite#${token}`;
  return (
    <div className="stack" role="status">
      <p>
        Convite criado para <strong>{email}</strong>, válido até {formatDate(expires)}. Copie o link agora e envie à
        pessoa: ele não aparece de novo.
      </p>
      <label>
        Link do convite
        <input readOnly value={link} onFocus={(event) => event.currentTarget.select()} />
      </label>
      <button
        type="button"
        onClick={() =>
          navigator.clipboard.writeText(link).then(
            () => setCopied("Link copiado."),
            () => setCopied("Não deu para copiar: selecione o link e copie."),
          )
        }
      >
        Copiar link
      </button>
      <p className="muted">{copied}</p>
    </div>
  );
}

export function InviteForm({ tenant, roles, units }: { tenant: string; roles: Option[]; units: Option[] }) {
  const [state, action, pending] = useActionState(createInvitation, INITIAL_INVITE_STATE);
  return (
    <>
      <form action={action} className="stack">
        <input type="hidden" name="tenant" value={tenant} />
        <label>
          E-mail da pessoa
          <input name="email" type="email" autoComplete="off" autoCapitalize="none" maxLength={254} required />
        </label>
        <label>
          Papel
          <select name="role" required defaultValue="">
            <option value="" disabled>
              Escolha o papel
            </option>
            {roles.map((role) => (
              <option key={role.id} value={role.id}>
                {role.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Onde vale
          <select name="unit" defaultValue="">
            <option value="">Todas as unidades</option>
            {units.map((unit) => (
              <option key={unit.id} value={unit.id}>
                {unit.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          Validade do link
          <select name="days" defaultValue="7">
            {VALIDITY_DAYS.map((days) => (
              <option key={days} value={days}>
                {days === 1 ? "1 dia" : `${days} dias`}
              </option>
            ))}
          </select>
        </label>
        <p role="alert" className="error">
          {state.error}
        </p>
        <button type="submit" disabled={pending}>
          {pending ? "Criando…" : "Criar convite"}
        </button>
      </form>
      {state.created ? <Created key={state.created.token} {...state.created} /> : null}
    </>
  );
}
