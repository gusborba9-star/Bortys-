import { customerDependence, guardiansOf } from "@/lib/data/privacy";
import { formatDate } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { guardianEndLabel, guardianRelationLabel, NOTE_MAX, privacyNotice, REQUEST_KINDS, requestKindLabel } from "@/lib/privacy";
import { confirmGuardian, endGuardianship, markRepresentation, registerCounterRequest, saveBirth } from "./privacy-actions";

/** Dependentes (menor ou adulto sob curatela) e pedido de titular feito no balcão. O banco confere cada permissão. */
export async function Dependents({ tenant, customer, aviso }: { tenant: string; customer: string; aviso: string | undefined }) {
  const t = await getT();
  const [dependence, guardians] = await Promise.all([customerDependence(tenant, customer), guardiansOf(tenant, customer)]);
  if (dependence === null) return null;
  const message = privacyNotice(aviso);
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="customer" value={customer} />
    </>
  );
  return (
    <section className="card" aria-label={t("Menor, curatela e pedidos de dados")}>
      <h2>{t("Menor, curatela e pedidos de dados")}</h2>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}
      <form action={saveBirth} className="stack">
        {hidden}
        <label>
          {t("Data de nascimento")}
          <input name="birth" type="date" required defaultValue={dependence.birth_date ?? ""} />
        </label>
        <button type="submit">{t("Guardar data de nascimento")}</button>
      </form>
      <form action={markRepresentation} className="stack">
        {hidden}
        <input type="hidden" name="on" value={dependence.legal_representation ? "off" : "on"} />
        <p>
          {dependence.legal_representation
            ? t("Adulto sob curatela / representação legal: o acesso do responsável não termina aos 18 anos.")
            : t("Maior de idade sem curatela: a própria pessoa é a titular dos dados.")}
        </p>
        <button type="submit">{dependence.legal_representation ? t("Remover curatela") : t("Marcar como adulto sob curatela")}</button>
      </form>
      {guardians && guardians.length > 0 ? (
        <>
          <h3>{t("Responsáveis")}</h3>
          <ul>
            {guardians.map((g) => (
              <li key={g.guardian_id}>
                <strong>{g.name}</strong> · {t(guardianRelationLabel(g.relation))}
                {g.cpf_masked ? ` · ${t("CPF {cpf}", { cpf: g.cpf_masked })}` : ""}
                {g.contact ? ` · ${g.contact}` : ""} · {t("declarou em {date}", { date: formatDate(t.locale, g.declared_at) })}
                {g.case_ref ? ` · ${t("processo {ref}", { ref: g.case_ref })}` : ""}
                {g.status !== "active" ? ` · ${t(guardianEndLabel(g.ended_reason) ?? "Encerrado")}` : ""}
                {g.status === "active" && !g.checked_at ? (
                  <form action={confirmGuardian}>
                    {hidden}
                    <input type="hidden" name="guardian" value={g.guardian_id} />
                    <button type="submit">{t("Documento conferido na recepção")}</button>
                  </form>
                ) : g.checked_at ? (
                  <span className="muted"> · {t("documento conferido em {date}", { date: formatDate(t.locale, g.checked_at) })}</span>
                ) : null}
              </li>
            ))}
          </ul>
          {guardians.some((g) => g.status === "active") ? (
            <form action={endGuardianship}>
              {hidden}
              <button type="submit">{t("Encerrar a representação")}</button>
            </form>
          ) : null}
        </>
      ) : null}
      <h3>{t("Pedido feito no balcão")}</h3>
      <form action={registerCounterRequest} className="stack">
        {hidden}
        <select name="kind" defaultValue="access" aria-label={t("O que a pessoa pede")}>
          {REQUEST_KINDS.map((kind) => (
            <option key={kind} value={kind}>
              {t(requestKindLabel(kind))}
            </option>
          ))}
        </select>
        <textarea name="note" rows={2} maxLength={NOTE_MAX} aria-label={t("Observação (opcional)")} />
        <button type="submit">{t("Anotar pedido")}</button>
      </form>
    </section>
  );
}
