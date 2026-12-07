import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { CHECKIN_ANSWERS, checkinAnswerLabel, checkinPurposeLabel, closureReasonLabel, CONSENT_PURPOSES, eventLabel, kindLabel, purposeLabel, replyKindLabel, REPORT_KINDS, REPORT_MAX } from "@/lib/channel";
import { myChannel, myChannelCompanies } from "@/lib/data/channel";
import { myFieldVisits } from "@/lib/data/field";
import { VISIT_ANSWERS, VISIT_ANSWER_LABEL, outcomeLabel, visitAnswerLabel, visitStatusLabel } from "@/lib/field";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { answerCheckin, answerVisit, confirmGuidance, confirmVisitGuidance, leaveChannel, sendReport, setConsent } from "../actions";
import { MarkRead } from "./mark-read";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Meu canal · Bortys") };
}

const NOTICE = {
  enviado: "Mensagem enviada. A empresa já recebeu.",
  confirmado: "Obrigado. A empresa viu que você entendeu.",
  respondido: "Obrigado. A empresa recebeu sua resposta.",
  visita_respondida: "Obrigado. A equipe viu a sua resposta sobre a visita.",
  salvo: "Permissão salva.",
  invalido: "Confira o texto: ele precisa ter de 1 a 1000 caracteres.",
  limite: "Você enviou muitas mensagens hoje. Tente de novo amanhã.",
  privacidade: "Antes de usar o canal, conclua a página de privacidade: consentimento ou declaração do responsável.",
  falha: "Não foi possível concluir. Tente de novo.",
} as const;

export default async function ChannelHome({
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
  const [data, companies, visits] = await Promise.all([myChannel(link), myChannelCompanies(), myFieldVisits(link)]);
  const company = companies.find((row) => row.link_id === link);
  // vínculo alheio, encerrado e inexistente respondem igual
  if (!data || !company) notFound();
  const raw = (await searchParams).aviso;
  const key = Array.isArray(raw) ? raw[0] : raw;
  const notice = key && Object.hasOwn(NOTICE, key) ? NOTICE[key as keyof typeof NOTICE] : null;
  return (
    <main>
      <p>
        <Link href="/canal">{t("Voltar ao meu canal")}</Link>
      </p>
      <h1>{company.company}</h1>
      <p className="muted">{company.customer_name}</p>
      {company.professional ? <p className="muted">{t("Atendimento com {name}.", { name: company.professional })}</p> : null}
      {notice ? <p role="status">{t(notice)}</p> : null}
      <p>
        <Link href={`/canal/${link}/privacidade`}>{t("Privacidade e meus dados")}</Link>
      </p>
      <p role="note" className="card">
        <strong>{t("Este canal não serve para urgência ou emergência.")}</strong>{" "}
        {t("Em caso grave, procure agora um pronto-socorro ou ligue 192 (SAMU).")}
      </p>
      {data.sla?.sla_urgency ? (
        <p role="note" className="card">
          {data.sla.sla_urgency}
        </p>
      ) : null}
      <section className="card" aria-label={t("Prazo de resposta")}>
        <h2>{t("Prazo de resposta")}</h2>
        {data.sla ? (
          <>
            <p>
              {data.sla.sla_state === "none"
                ? t("A empresa responde a primeira mensagem em até {hours} h.", { hours: String(data.sla.sla_hours) })
                : data.sla.sla_state === "paused"
                  ? t("A empresa está acompanhando a sua mensagem e informará quando houver novidade.")
                  : data.sla.sla_state === "late"
                    ? t("A resposta está passando do prazo de {hours} h. A empresa já vê a sua mensagem na fila.", { hours: String(data.sla.sla_hours) })
                    : t("A empresa responde até {date}.", { date: formatDate(t.locale, data.sla.sla_deadline ?? "") })}
            </p>
            {data.sla.sla_hours_text ? <p className="muted">{data.sla.sla_hours_text}</p> : null}
          </>
        ) : null}
      </section>
      <section className="card" aria-label={t("Falar com a empresa")}>
        <h2>{t("Falar com a empresa")}</h2>
        <p className="muted">
          {t("Seus dados e mensagens neste canal são usados só para o seu atendimento, agendamentos e acompanhamento. Não envie exames nem documentos por aqui.")}
        </p>
        <form action={sendReport} className="stack">
          <input type="hidden" name="link" value={link} />
          <label>
            {t("Tipo")}
            <select name="kind" defaultValue="report">
              {REPORT_KINDS.map((kind) => (
                <option key={kind} value={kind}>
                  {t(kindLabel(kind))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Mensagem")}
            <textarea name="body" rows={4} maxLength={REPORT_MAX} required />
          </label>
          <button type="submit">{t("Enviar à empresa")}</button>
        </form>
      </section>
      {data.closure === null ? null : (
        <section className="card" role="status" aria-label={t("Aviso de encerramento")}>
          <h2>{t("Aviso de encerramento")}</h2>
          <p>
            {(() => {
              const reason = closureReasonLabel(data.closure.cl_reason);
              return reason ? t(reason) : "";
            })()}{" "}
            · {t("o vínculo com a empresa termina em {date}", { date: formatDate(t.locale, data.closure.cl_notice_until) })}
          </p>
          {data.closure.cl_continuity ? (
            <p>
              <strong>{t("Como continuar o cuidado")}:</strong> {data.closure.cl_continuity}
            </p>
          ) : null}
          <p className="muted">{t("Até lá você continua falando com a empresa por aqui.")}</p>
        </section>
      )}
      {visits.length === 0 ? null : (
        <section className="card" aria-label={t("Visitas")}>
          <h2>{t("Visitas")}</h2>
          <ul>
            {visits.map((visit) => {
              const outcome = outcomeLabel(visit.outcome);
              const answer = visitAnswerLabel(visit.customer_answer);
              return (
                <li key={visit.id}>
                  <strong>{formatDate(t.locale, visit.scheduled_for)}</strong>{" "}
                  <span className="muted">
                    · {t(visitStatusLabel(visit.status))}
                    {outcome ? ` · ${t(outcome)}` : ""}
                    {answer ? ` · ${t(answer)}` : ""}
                  </span>
                  {visit.status === "scheduled" ? (
                    <form action={answerVisit} className="stack">
                      <input type="hidden" name="link" value={link} />
                      <input type="hidden" name="visit" value={visit.id} />
                      <label>
                        {t("Você estará no local?")}
                        <select name="answer" defaultValue={visit.customer_answer ?? VISIT_ANSWERS[0]}>
                          {VISIT_ANSWERS.map((value) => (
                            <option key={value} value={value}>
                              {t(VISIT_ANSWER_LABEL[value])}
                            </option>
                          ))}
                        </select>
                      </label>
                      <button type="submit">{t("Responder")}</button>
                    </form>
                  ) : null}
                  {visit.guidance ? (
                    <>
                      <p>
                        {t("Orientação da equipe")}: {visit.guidance}
                      </p>
                      {visit.guidance_confirmed_at ? (
                        <p className="muted">{t("Você confirmou que entendeu.")}</p>
                      ) : (
                        <form action={confirmVisitGuidance} className="stack">
                          <input type="hidden" name="link" value={link} />
                          <input type="hidden" name="visit" value={visit.id} />
                          <button type="submit">{t("Entendi a orientação")}</button>
                        </form>
                      )}
                    </>
                  ) : null}
                </li>
              );
            })}
          </ul>
        </section>
      )}
      {data.checkins.length === 0 ? null : (
        <section className="card" aria-label={t("Perguntas da empresa")}>
          <h2>{t("Perguntas da empresa")}</h2>
          <ul>
            {data.checkins.map((row) => {
              const purpose = checkinPurposeLabel(row.ck_purpose);
              const answers = row.ck_purpose === "presence" ? CHECKIN_ANSWERS.presence : CHECKIN_ANSWERS.checkin;
              return (
                <li key={row.ck_id}>
                  <strong>{purpose ? t(purpose) : row.ck_purpose}</strong>{" "}
                  <span className="muted">· {formatDate(t.locale, row.ck_asked_at)}</span>
                  {row.ck_note ? <p>{row.ck_note}</p> : null}
                  <form action={answerCheckin} className="stack">
                    <input type="hidden" name="link" value={link} />
                    <input type="hidden" name="checkin" value={row.ck_id} />
                    <input type="hidden" name="purpose" value={row.ck_purpose} />
                    <label>
                      {t("Sua resposta")}
                      <select name="answer" defaultValue={answers[0]}>
                        {answers.map((answer) => (
                          <option key={answer} value={answer}>
                            {t(checkinAnswerLabel(answer) ?? "Está tudo certo")}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {t("Quer acrescentar algo? (opcional)")}
                      <textarea name="note" rows={2} maxLength={500} />
                    </label>
                    <p className="muted">{t("Se for urgente, use o aviso de urgência da empresa ou procure atendimento: esta pergunta não é um canal de emergência.")}</p>
                    <button type="submit">{t("Responder")}</button>
                  </form>
                </li>
              );
            })}
          </ul>
        </section>
      )}
      <section className="card" aria-label={t("Conversa com a empresa")}>
        <h2>{t("Conversa com a empresa")}</h2>
        <MarkRead link={link} unread={data.thread.some((row) => row.msg_direction === "out" && row.msg_read_at === null)} />
        {data.thread.length === 0 ? (
          <p className="muted">{t("Você ainda não enviou nada.")}</p>
        ) : (
          <ul>
            {data.thread.map((row) => (
              <li key={row.msg_id}>
                {row.msg_direction === "out" ? (
                  <>
                    <strong>{row.msg_author ?? t("Equipe")}</strong>{" "}
                    <span className="muted">
                      · {t(replyKindLabel(row.msg_kind))} · {formatDate(t.locale, row.msg_at)}
                    </span>
                  </>
                ) : (
                  <>
                    <strong>{t("Você")} · {t(kindLabel(row.msg_kind))}</strong>{" "}
                    <span className="muted">
                      · {formatDate(t.locale, row.msg_at)} · {row.msg_state === "handled" ? t("atendida pela empresa") : t("recebida")}
                    </span>
                  </>
                )}
                <p>{row.msg_body}</p>
                {row.msg_direction === "out" && row.msg_kind === "guidance" ? (
                  row.msg_confirmed_at ? (
                    <span className="muted">{t("Você confirmou em {date}", { date: formatDate(t.locale, row.msg_confirmed_at) })}</span>
                  ) : (
                    <form action={confirmGuidance}>
                      <input type="hidden" name="link" value={link} />
                      <input type="hidden" name="reply" value={row.msg_id} />
                      <button type="submit">{t("Entendi a orientação")}</button>
                    </form>
                  )
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t("O que a empresa pode fazer")}>
        <h2>{t("O que a empresa pode fazer")}</h2>
        <p className="muted">
          {t("O acompanhamento do seu atendimento (lembretes, retorno, check-in) não depende de permissão. Isto é só o que é extra: você muda quando quiser e cada mudança fica registrada.")}
        </p>
        <ul>
          {CONSENT_PURPOSES.map((purpose) => {
            const row = data.consents.find((item) => item.consent_purpose === purpose);
            const on = row?.consent_granted === true;
            const label = purposeLabel(purpose);
            return (
              <li key={purpose}>
                {label ? t(label) : purpose} <span className="muted">· {on ? t("permitido") : t("não permitido")}</span>
                <form action={setConsent}>
                  <input type="hidden" name="link" value={link} />
                  <input type="hidden" name="purpose" value={purpose} />
                  <input type="hidden" name="granted" value={on ? "no" : "yes"} />
                  <button type="submit">{on ? t("Retirar permissão") : t("Permitir")}</button>
                </form>
              </li>
            );
          })}
        </ul>
      </section>
      <section className="card" aria-label={t("Quem consultou minha ficha")}>
        <h2>{t("Quem consultou minha ficha")}</h2>
        {data.accesses.length === 0 ? (
          <p className="muted">{t("Ninguém da empresa abriu sua ficha ainda.")}</p>
        ) : (
          <ul>
            {data.accesses.map((row, index) => (
              <li key={index}>
                {row.access_by} <span className="muted">· {formatDate(t.locale, row.access_at)}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t("Compartilhamentos ativos")}>
        <h2>{t("Compartilhamentos ativos")}</h2>
        {data.shares.length === 0 ? (
          <p className="muted">{t("A empresa não está compartilhando seu histórico com ninguém agora.")}</p>
        ) : (
          <ul>
            {data.shares.map((row, index) => (
              <li key={index}>
                {row.share_email}{" "}
                <span className="muted">· {t("até {date}", { date: formatDate(t.locale, row.share_expires) })}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t("Histórico do vínculo")}>
        <h2>{t("Histórico do vínculo")}</h2>
        <ul>
          {data.events.map((event, index) => (
            <li key={index}>
              {t(eventLabel(event.event_kind))} <span className="muted">· {formatDate(t.locale, event.event_at)}</span>
            </li>
          ))}
        </ul>
      </section>
      <section className="card" aria-label={t("Encerrar vínculo")}>
        <form action={leaveChannel}>
          <input type="hidden" name="link" value={link} />
          <button type="submit">{t("Encerrar meu vínculo com esta empresa")}</button>
        </form>
      </section>
    </main>
  );
}
