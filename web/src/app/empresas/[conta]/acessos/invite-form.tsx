"use client";

import { useActionState, useState, useSyncExternalStore } from "react";
import { ACCESS_DAYS, formatDate, VALIDITY_DAYS } from "@/lib/invitations";
import { createInvitation, inviteAccountant } from "./actions";
import { INITIAL_INVITE_STATE } from "./state";
import { useT } from "@/lib/i18n/client";
import type { Message } from "@/lib/i18n/translate";
import { roleName } from "@/lib/roles";

type Option = { id: string; name: string };

const never = () => () => {};

function Created({ email, token, expires }: { email: string; token: string; expires: string }) {
  // sem JavaScript sai o caminho; com ele, o endereço completo deste site
  const origin = useSyncExternalStore(never, () => window.location.origin, () => "");
  const t = useT();
  const [copied, setCopied] = useState<Message | "">("");
  const link = `${origin}/convite#${token}`;
  return (
    <div className="stack" role="status">
      <p>
        {t("Convite criado para {email}, válido até {date}. Copie o link agora e envie à pessoa: ele não aparece de novo.", {
          email,
          date: formatDate(t.locale, expires),
        })}
      </p>
      <label>
        {t("Link do convite")}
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
        {t("Copiar link")}
      </button>
      <p className="muted">{copied ? t(copied) : ""}</p>
    </div>
  );
}

export function InviteForm({ tenant, roles, units }: { tenant: string; roles: Option[]; units: Option[] }) {
  const t = useT();
  const [state, action, pending] = useActionState(createInvitation, INITIAL_INVITE_STATE);
  return (
    <>
      <form action={action} className="stack">
        <input type="hidden" name="tenant" value={tenant} />
        <label>
          {t("E-mail da pessoa")}
          <input name="email" type="email" autoComplete="off" autoCapitalize="none" maxLength={254} required />
        </label>
        <label>
          {t("Papel")}
          <select name="role" required defaultValue="">
            <option value="" disabled>
              {t("Escolha o papel")}
            </option>
            {roles.map((role) => (
              <option key={role.id} value={role.id}>
                {roleName(t, role.name)}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("Onde vale")}
          <select name="unit" defaultValue="">
            <option value="">{t("Todas as unidades")}</option>
            {units.map((unit) => (
              <option key={unit.id} value={unit.id}>
                {unit.name}
              </option>
            ))}
          </select>
        </label>
        <label>
          {t("Validade do link")}
          <select name="days" defaultValue="7">
            {VALIDITY_DAYS.map((days) => (
              <option key={days} value={days}>
                {days === 1 ? t("1 dia") : t("{count} dias", { count: days })}
              </option>
            ))}
          </select>
        </label>
        <p role="alert" className="error">
          {state.error ? t(state.error) : ""}
        </p>
        <button type="submit" disabled={pending}>
          {pending ? t("Criando…") : t("Criar convite")}
        </button>
      </form>
      {state.created ? <Created key={state.created.token} {...state.created} /> : null}
    </>
  );
}

/** Convite de contador ou consultor: papel só de leitura do financeiro e, se a empresa quiser, acesso com prazo. */
export function AccountantForm({ tenant }: { tenant: string }) {
  const t = useT();
  const [state, action, pending] = useActionState(inviteAccountant, INITIAL_INVITE_STATE);
  return (
    <>
      <form action={action} className="stack">
        <input type="hidden" name="tenant" value={tenant} />
        <input type="hidden" name="days" value="7" />
        <label>
          {t("E-mail do contador ou consultor")}
          <input name="email" type="email" autoComplete="off" autoCapitalize="none" maxLength={254} required />
        </label>
        <label>
          {t("Prazo do acesso")}
          <select name="acesso" defaultValue="">
            <option value="">{t("Sem prazo")}</option>
            {ACCESS_DAYS.map((days) => (
              <option key={days} value={days}>
                {t("{count} dias", { count: days })}
              </option>
            ))}
          </select>
        </label>
        <p className="muted">
          {t("O contador só lê o financeiro, o catálogo e o estoque. Não vê clientes nem conversas. O prazo conta a partir do aceite.")}
        </p>
        <p role="alert" className="error">
          {state.error ? t(state.error) : ""}
        </p>
        <button type="submit" disabled={pending}>
          {pending ? t("Criando…") : t("Convidar contador")}
        </button>
      </form>
      {state.created ? <Created key={state.created.token} {...state.created} /> : null}
    </>
  );
}
