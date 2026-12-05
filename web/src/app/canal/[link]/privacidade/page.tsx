import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myPrivacy, myPrivacyRequests } from "@/lib/data/privacy";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import {
  DECLARATION_TEXT,
  GUARDIAN_RELATIONS,
  guardianRelationLabel,
  NOTE_MAX,
  privacyNotice,
  REQUEST_KINDS,
  requestKindLabel,
  resolutionLabel,
  retentionClassLabel,
  retentionFromLabel,
  stateLabel,
} from "@/lib/privacy";
import { declareGuardian, reiterateRequest, requestRight, setBasis } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Privacidade e meus dados · Bortys") };
}

export default async function PrivacyPage({
  params,
  searchParams,
}: {
  params: Promise<{ link: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { link } = await params;
  if (!isUuid(link)) notFound();
  const t = await getT();
  const [data, requests] = await Promise.all([myPrivacy(link), myPrivacyRequests()]);
  if (!data) notFound();
  const message = privacyNotice((await searchParams).aviso);
  const { basis, retention, guardianship } = data;
  const hidden = <input type="hidden" name="link" value={link} />;
  return (
    <main>
      <p>
        <Link href={`/canal/${link}`}>{t("Voltar ao meu canal")}</Link>
      </p>
      <h1>{t("Privacidade e meus dados")}</h1>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}

      {guardianship.dependent ? (
        <section className="card" aria-label={t("Responsável legal")}>
          <h2>{t("Responsável legal")}</h2>
          {guardianship.guardian_active ? (
            <p>
              {t("Declaração registrada como {relation} em {date}.", {
                relation: t(guardianRelationLabel(guardianship.relation ?? "")),
                date: formatDate(t.locale, guardianship.declared_at ?? ""),
              })}
            </p>
          ) : (
            <>
              <p role="note">{t("Este cadastro é de um menor ou de uma pessoa sob curatela. Para usar o canal, o responsável legal precisa declarar quem é.")}</p>
              <form action={declareGuardian} className="stack">
                {hidden}
                <label>
                  {t("Nome completo do responsável")}
                  <input name="name" required minLength={3} maxLength={120} autoComplete="name" />
                </label>
                <label>
                  {t("CPF do responsável")}
                  <input name="cpf" required inputMode="numeric" maxLength={14} />
                </label>
                <label>
                  {t("Telefone ou e-mail do responsável")}
                  <input name="contact" required minLength={3} maxLength={120} />
                </label>
                <label>
                  {t("Relação com o cadastro")}
                  <select name="relation" defaultValue="parent">
                    {GUARDIAN_RELATIONS.map((relation) => (
                      <option key={relation} value={relation}>
                        {t(guardianRelationLabel(relation))}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  {t("Data de nascimento do menor (se a empresa ainda não tiver)")}
                  <input name="birth" type="date" />
                </label>
                <label>
                  {t("Número do processo ou termo de curatela (só para curador)")}
                  <input name="case_ref" maxLength={80} />
                </label>
                <label>
                  <input type="checkbox" name="declare" required /> {t(DECLARATION_TEXT)}
                </label>
                <button type="submit">{t("Declarar e liberar o canal")}</button>
              </form>
            </>
          )}
          {guardianship.notice && guardianship.turns_adult_on ? (
            <p role="note" className="card">
              {t("Aos 18 anos ({date}) o acesso do responsável termina, o histórico continua e o canal volta quando a própria pessoa ativar a conta e der os seus consentimentos.", {
                date: formatDate(t.locale, guardianship.turns_adult_on),
              })}
            </p>
          ) : null}
        </section>
      ) : null}

      <section className="card" aria-label={t("Base legal do canal")}>
        <h2>{t("Base legal do canal")}</h2>
        {basis.basis === "health_care" ? (
          <p>{t("A empresa trata seus dados para a tutela da saúde, por isso o acompanhamento não depende de consentimento.")}</p>
        ) : (
          <>
            <p>
              {basis.consent_given
                ? t("Você autorizou o uso do canal para o seu atendimento.")
                : t("Para usar o canal, a empresa precisa do seu consentimento específico para o atendimento por aqui.")}
            </p>
            <form action={setBasis}>
              {hidden}
              <input type="hidden" name="granted" value={basis.consent_given ? "off" : "on"} />
              <button type="submit">{basis.consent_given ? t("Retirar consentimento") : t("Autorizar o uso do canal")}</button>
            </form>
          </>
        )}
      </section>

      <section className="card" aria-label={t("Por quanto tempo seus dados ficam guardados")}>
        <h2>{t("Por quanto tempo seus dados ficam guardados")}</h2>
        <ul>
          {retention.map((rule) => (
            <li key={rule.retention_class}>
              <strong>{t(retentionClassLabel(rule.retention_class))}</strong>:{" "}
              {rule.retention_years === null ? "" : `${t("{years} anos", { years: rule.retention_years })} `}
              {t(retentionFromLabel(rule.retention_from))}
            </li>
          ))}
        </ul>
        <p className="muted">{t("Dados que a lei manda guardar continuam guardados mesmo depois de um pedido de exclusão.")}</p>
      </section>

      <section className="card" aria-label={t("Pedir algo sobre meus dados")}>
        <h2>{t("Pedir algo sobre meus dados")}</h2>
        <p className="muted">{t("A empresa tem até 15 dias corridos para responder.")}</p>
        <form action={requestRight} className="stack">
          {hidden}
          <label>
            {t("O que você quer?")}
            <select name="kind" defaultValue="access">
              {REQUEST_KINDS.map((kind) => (
                <option key={kind} value={kind}>
                  {t(requestKindLabel(kind))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Observação (opcional)")}
            <textarea name="note" rows={3} maxLength={NOTE_MAX} />
          </label>
          <button type="submit">{t("Enviar pedido")}</button>
        </form>
      </section>

      <section className="card" aria-label={t("Meus pedidos")}>
        <h2>{t("Meus pedidos")}</h2>
        {requests.length === 0 ? (
          <p className="muted">{t("Você ainda não fez nenhum pedido.")}</p>
        ) : (
          <ul>
            {requests.map((row) => {
              const outcome = resolutionLabel(row.resolution);
              return (
                <li key={row.request_id}>
                  <strong>{t(requestKindLabel(row.kind))}</strong> · {row.company} · {formatDate(t.locale, row.created_at)}
                  <br />
                  {t(stateLabel(row.state))}
                  {outcome ? ` · ${t(outcome)}` : ""}
                  {row.resolution_note ? <p>{row.resolution_note}</p> : null}
                  {row.state === "overdue" ? (
                    <>
                      <p className="muted">
                        {row.contact
                          ? t("Se preferir, fale direto com o encarregado de dados da empresa: {contact}.", { contact: row.contact })
                          : t("Se preferir, fale direto com a empresa.")}
                      </p>
                      {row.can_reiterate ? (
                        <form action={reiterateRequest}>
                          {hidden}
                          <input type="hidden" name="request" value={row.request_id} />
                          <button type="submit">{t("Reiterar o pedido")}</button>
                        </form>
                      ) : null}
                    </>
                  ) : null}
                  {row.retain_until ? (
                    <p className="muted">{t("O histórico fica guardado até {date}, como manda a lei.", { date: formatDate(t.locale, row.retain_until) })}</p>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </section>
    </main>
  );
}
