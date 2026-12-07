import Link from "next/link";
import { companyFeatures } from "@/lib/data/modules";
import { memberNames } from "@/lib/data/customers";
import { customerAttachments, customerFieldVisits } from "@/lib/data/field";
import { personLabel } from "@/lib/customers";
import {
  ADDRESS_MAX,
  GUIDANCE_MAX,
  NOTE_MAX,
  OUTCOMES,
  OUTCOME_LABEL,
  REASON_MAX,
  REASON_MIN,
  attachmentKindLabel,
  attachmentStatusLabel,
  outcomeLabel,
  visitAnswerLabel,
  visitStatusLabel,
} from "@/lib/field";
import { formatDate } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { cancelVisit, checkinVisit, finishVisit, removeAttachment, resolveVisitFollowup, scheduleVisit } from "./field-actions";

const kb = (bytes: number) => (bytes < 1024 * 1024 ? `${Math.max(1, Math.round(bytes / 1024))} KB` : `${(bytes / (1024 * 1024)).toFixed(1)} MB`);

/** Anexos tipados e visitas em campo da ficha. O banco confere cada permissão, o recurso da empresa e a visibilidade da ficha. */
export async function FieldSections({ tenant, customer }: { tenant: string; customer: string }) {
  const t = await getT();
  const [attachments, visits, features, names] = await Promise.all([
    customerAttachments(tenant, customer),
    customerFieldVisits(tenant, customer),
    companyFeatures(tenant),
    memberNames(tenant),
  ]);
  const fieldOn = features?.some((feature) => feature.feature_key === "scheduling.field_visits" && feature.available) ?? false;
  const showVisits = visits !== null && (visits.length > 0 || fieldOn);
  const who = (id: string) => personLabel(id, names, new Map(), t("saiu"));
  const team = [...names].filter(([, person]) => !person.departed);
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="customer" value={customer} />
    </>
  );
  const visitHidden = (visit: string) => (
    <>
      {hidden}
      <input type="hidden" name="visit" value={visit} />
    </>
  );
  const due = (date: string) => formatDate(t.locale, `${date}T12:00:00-03:00`);
  return (
    <>
      {attachments !== null && attachments.length > 0 ? (
        <section className="card" aria-label={t("Anexos")}>
          <h2>{t("Anexos")}</h2>
          <p className="muted">
            {t("Cada arquivo só abre depois da verificação de segurança e cada abertura fica registrada.")}
          </p>
          <ul>
            {attachments.map((row) => (
              <li key={row.id}>
                <strong>{row.status === "removed" ? t("Anexo removido") : row.file_name}</strong>{" "}
                <span className="muted">
                  · {t(attachmentKindLabel(row.kind))} · {kb(row.size_bytes)} · {t(attachmentStatusLabel(row.status))} · {formatDate(t.locale, row.created_at)}
                </span>
                {row.status !== "removed" ? (
                  <form action={removeAttachment} className="stack">
                    {hidden}
                    <input type="hidden" name="attachment" value={row.id} />
                    <label>
                      {t("Motivo da remoção")}
                      <input name="reason" required minLength={REASON_MIN} maxLength={REASON_MAX} />
                    </label>
                    <button type="submit">{t("Remover anexo")}</button>
                  </form>
                ) : (
                  <span className="muted"> · {row.removed_reason}</span>
                )}
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      {showVisits ? (
        <section className="card" aria-label={t("Visitas em campo")}>
          <h2>{t("Visitas em campo")}</h2>
          <p className="muted">
            {t("A localização só é guardada com a declaração de consentimento e arredondada a cerca de 100 metros. Visita encerrada não muda mais.")}{" "}
            <Link href={`/empresas/${tenant}/campo`}>{t("Ver as pendências de retorno")}</Link>
          </p>
          {visits.length === 0 ? <p className="muted">{t("Nenhuma visita registrada para este cliente.")}</p> : null}
          <ul>
            {visits.map((visit) => {
              const outcome = outcomeLabel(visit.outcome);
              const answer = visitAnswerLabel(visit.customer_answer);
              return (
                <li key={visit.id}>
                  <strong>{formatDate(t.locale, visit.scheduled_for)}</strong>{" "}
                  <span className="muted">
                    · {t(visitStatusLabel(visit.status))} · {who(visit.professional_id)}
                    {answer ? ` · ${t(answer)}` : ""}
                    {outcome ? ` · ${t(outcome)}` : ""}
                    {visit.with_location ? ` · ${t("com localização")}` : ""}
                  </span>
                  {visit.address_note ? <p>{visit.address_note}</p> : null}
                  {visit.outcome_note ? <p>{visit.outcome_note}</p> : null}
                  {visit.guidance ? (
                    <p>
                      {t("Orientação")}: {visit.guidance}{" "}
                      <span className="muted">· {visit.guidance_confirmed_at ? t("o cliente confirmou") : t("o cliente ainda não confirmou")}</span>
                    </p>
                  ) : null}
                  {visit.followup_due ? (
                    <p className="muted">
                      {visit.followup_done_at ? t("Retorno feito") : `${t("Retorno até")} ${due(visit.followup_due)}`}
                    </p>
                  ) : null}
                  {visit.status === "scheduled" ? (
                    <>
                      <form action={checkinVisit} className="stack">
                        {visitHidden(visit.id)}
                        <button type="submit">{t("Registrar chegada")}</button>
                      </form>
                      <form action={cancelVisit} className="stack">
                        {visitHidden(visit.id)}
                        <label>
                          {t("Motivo do cancelamento")}
                          <input name="reason" required minLength={REASON_MIN} maxLength={REASON_MAX} />
                        </label>
                        <button type="submit">{t("Cancelar visita")}</button>
                      </form>
                    </>
                  ) : null}
                  {visit.status === "scheduled" || visit.status === "in_progress" ? (
                    <form action={finishVisit} className="stack">
                      {visitHidden(visit.id)}
                      <label>
                        {t("Desfecho")}
                        <select name="outcome" defaultValue={visit.status === "in_progress" ? "done" : "absent"}>
                          {OUTCOMES.map((value) => (
                            <option key={value} value={value}>
                              {t(OUTCOME_LABEL[value])}
                            </option>
                          ))}
                        </select>
                      </label>
                      <label>
                        {t("Observação (opcional)")}
                        <textarea name="note" rows={2} maxLength={NOTE_MAX} />
                      </label>
                      <label>
                        {t("Orientação para o cliente (só no atendimento realizado)")}
                        <textarea name="guidance" rows={2} maxLength={GUIDANCE_MAX} />
                      </label>
                      <button type="submit">{t("Encerrar visita")}</button>
                    </form>
                  ) : null}
                  {visit.followup_due && !visit.followup_done_at ? (
                    <form action={resolveVisitFollowup} className="stack">
                      {visitHidden(visit.id)}
                      <label>
                        {t("Como o retorno foi resolvido (opcional)")}
                        <input name="note" maxLength={NOTE_MAX} />
                      </label>
                      <button type="submit">{t("Marcar retorno como feito")}</button>
                    </form>
                  ) : null}
                </li>
              );
            })}
          </ul>
          {fieldOn ? (
            <form action={scheduleVisit} className="stack">
              {hidden}
              <h3>{t("Agendar visita")}</h3>
              <label>
                {t("Profissional")}
                <select name="professional" required defaultValue="">
                  <option value="" disabled>
                    {t("Escolha quem vai")}
                  </option>
                  {team.map(([id]) => (
                    <option key={id} value={id}>
                      {who(id)}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("Data e hora (horário de Brasília)")}
                <input name="when" type="datetime-local" required />
              </label>
              <label>
                {t("Endereço ou referência (opcional)")}
                <input name="note" maxLength={ADDRESS_MAX} />
              </label>
              <button type="submit">{t("Agendar visita")}</button>
            </form>
          ) : null}
        </section>
      ) : null}
    </>
  );
}
