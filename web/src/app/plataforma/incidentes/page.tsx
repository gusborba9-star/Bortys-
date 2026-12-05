import type { Metadata } from "next";
import Link from "next/link";
import { requireStaff } from "@/lib/auth/staff";
import { platformIncidents, platformIncidentTenants, platformTenantNames } from "@/lib/data/privacy";
import { formatDate } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import {
  deadlineLabel,
  INCIDENT_KIND_LABEL,
  INCIDENT_KINDS,
  INCIDENT_SEVERITIES,
  NOTICE_KIND_LABEL,
  NOTICE_KINDS,
  privacyNotice,
  SEVERITY_LABEL,
  severityLabel,
} from "@/lib/privacy";
import { addIncidentTenant, closeIncident, openIncident, sendIncidentNotice } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Incidentes de segurança · Bortys") };
}

export default async function IncidentsPage({ searchParams }: { searchParams: Promise<{ aviso?: string | string[] }> }) {
  await requireStaff();
  const t = await getT();
  const [incidents, companies] = await Promise.all([platformIncidents(), platformTenantNames()]);
  const message = privacyNotice((await searchParams).aviso);
  const open = incidents.filter((i) => i.status === "open");
  const closed = incidents.filter((i) => i.status !== "open");
  const tenantRows = new Map(await Promise.all(open.map(async (i) => [i.incident_id, await platformIncidentTenants(i.incident_id)] as const)));
  return (
    <main>
      <p>
        <Link href="/plataforma">{t("Voltar ao painel")}</Link>
      </p>
      <h1>{t("Incidentes de segurança")}</h1>
      <p className="muted">{t("O prazo de 24 horas para avisar cada empresa conta da ciência do incidente. Os avisos por e-mail são genéricos; os detalhes ficam aqui e no painel da empresa.")}</p>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}

      <section className="card" aria-label={t("Registrar incidente")}>
        <h2>{t("Registrar incidente")}</h2>
        <form action={openIncident} className="stack">
          <label>
            {t("Título")}
            <input name="title" required minLength={3} maxLength={140} />
          </label>
          <label>
            {t("O que aconteceu")}
            <textarea name="description" required minLength={10} maxLength={2000} rows={4} />
          </label>
          <label>
            {t("Gravidade")}
            <select name="severity" defaultValue="medium">
              {INCIDENT_SEVERITIES.map((s) => (
                <option key={s} value={s}>
                  {t(SEVERITY_LABEL[s])}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Quando a Bortys tomou ciência (horário de Brasília)")}
            <input name="aware_at" type="datetime-local" required />
          </label>
          <label>
            {t("Quando ocorreu (se souber)")}
            <input name="occurred_at" type="datetime-local" />
          </label>
          <fieldset>
            <legend>{t("Dados envolvidos")}</legend>
            {INCIDENT_KINDS.map((kind) => (
              <label key={kind}>
                <input type="checkbox" name="kinds" value={kind} /> {t(INCIDENT_KIND_LABEL[kind])}
              </label>
            ))}
          </fieldset>
          <button type="submit">{t("Registrar")}</button>
        </form>
      </section>

      <h2>{t("Em aberto")}</h2>
      {open.length === 0 ? <p className="muted">{t("Nenhum incidente em aberto.")}</p> : null}
      {open.map((incident) => {
        const rows = tenantRows.get(incident.incident_id) ?? [];
        const listed = new Set(rows.map((r) => r.tenant_id));
        return (
          <section className="card" key={incident.incident_id} aria-label={incident.title}>
            <h3>{incident.title}</h3>
            <p>
              {t(severityLabel(incident.severity))} · {t("ciência em {date}", { date: formatDate(t.locale, incident.aware_at) })} ·{" "}
              <strong className={incident.deadline === "overdue" ? "error" : undefined}>{t(deadlineLabel(incident.deadline))}</strong>
            </p>
            <p className="muted">
              {t("Empresas avisadas: {done} de {total}", { done: incident.tenants_noticed, total: incident.tenants_total })}
            </p>
            <ul>
              {rows.map((row) => (
                <li key={row.tenant_id}>
                  {row.tenant_name} ·{" "}
                  {row.preliminary_at ? t("aviso preliminar em {date}", { date: formatDate(t.locale, row.preliminary_at) }) : t("sem aviso ainda")}
                  {row.acknowledged ? ` · ${t("recebimento confirmado")}` : ""}
                  <form action={sendIncidentNotice} className="stack">
                    <input type="hidden" name="incident" value={incident.incident_id} />
                    <input type="hidden" name="tenant" value={row.tenant_id} />
                    <select name="kind" defaultValue={row.preliminary_at ? "update" : "preliminary"} aria-label={t("Tipo de aviso")}>
                      {NOTICE_KINDS.map((kind) => (
                        <option key={kind} value={kind}>
                          {t(NOTICE_KIND_LABEL[kind])}
                        </option>
                      ))}
                    </select>
                    <textarea name="summary" required minLength={10} maxLength={1500} rows={2} aria-label={t("Resumo do aviso")} />
                    <button type="submit">{t("Enviar aviso")}</button>
                  </form>
                </li>
              ))}
            </ul>
            <form action={addIncidentTenant} className="stack">
              <input type="hidden" name="incident" value={incident.incident_id} />
              <label>
                {t("Incluir empresa afetada")}
                <select name="tenant" required>
                  {companies
                    .filter((c) => !listed.has(c.id))
                    .map((c) => (
                      <option key={c.id} value={c.id}>
                        {c.name}
                      </option>
                    ))}
                </select>
              </label>
              <button type="submit">{t("Incluir")}</button>
            </form>
            <form action={closeIncident} className="stack">
              <input type="hidden" name="incident" value={incident.incident_id} />
              <label>
                {t("Conclusão do incidente")}
                <textarea name="note" required minLength={3} maxLength={2000} rows={2} />
              </label>
              <button type="submit">{t("Encerrar incidente")}</button>
            </form>
          </section>
        );
      })}

      {closed.length > 0 ? (
        <>
          <h2>{t("Encerrados")}</h2>
          <ul>
            {closed.map((incident) => (
              <li key={incident.incident_id}>
                {incident.title} · {t(severityLabel(incident.severity))} · {formatDate(t.locale, incident.aware_at)}
              </li>
            ))}
          </ul>
        </>
      ) : null}
    </main>
  );
}
