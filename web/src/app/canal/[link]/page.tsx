import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { CONSENT_PURPOSES, eventLabel, kindLabel, purposeLabel, REPORT_KINDS, REPORT_MAX } from "@/lib/channel";
import { myChannel, myChannelCompanies } from "@/lib/data/channel";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { leaveChannel, sendReport, setConsent } from "../actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Meu canal · Bortys") };
}

const NOTICE = {
  enviado: "Mensagem enviada. A empresa já recebeu.",
  salvo: "Permissão salva.",
  invalido: "Confira o texto: ele precisa ter de 1 a 1000 caracteres.",
  limite: "Você enviou muitas mensagens hoje. Tente de novo amanhã.",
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
  const [data, companies] = await Promise.all([myChannel(link), myChannelCompanies()]);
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
      {notice ? <p role="status">{t(notice)}</p> : null}
      <section className="card" aria-label={t("Falar com a empresa")}>
        <h2>{t("Falar com a empresa")}</h2>
        <p className="muted">
          {t("Não use este espaço para urgência nem para enviar exames ou documentos. Em caso de urgência, procure atendimento imediato.")}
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
      <section className="card" aria-label={t("Minhas mensagens")}>
        <h2>{t("Minhas mensagens")}</h2>
        {data.reports.length === 0 ? (
          <p className="muted">{t("Você ainda não enviou nada.")}</p>
        ) : (
          <ul>
            {data.reports.map((row) => (
              <li key={row.report_id}>
                <strong>{t(kindLabel(row.report_kind))}</strong>{" "}
                <span className="muted">
                  · {formatDate(t.locale, row.report_at)} · {row.report_state === "handled" ? t("atendida pela empresa") : t("recebida")}
                </span>
                <p>{row.report_body}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t("O que a empresa pode fazer")}>
        <h2>{t("O que a empresa pode fazer")}</h2>
        <p className="muted">{t("Você muda quando quiser. Cada mudança fica registrada com data.")}</p>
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
