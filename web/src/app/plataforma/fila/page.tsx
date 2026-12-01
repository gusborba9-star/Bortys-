import type { Metadata } from "next";
import Link from "next/link";
import { requireStaff } from "@/lib/auth/staff";
import { queueEvents, queueStatus } from "@/lib/data/queue";
import { staffNotice } from "@/lib/modules";
import {
  errorLabel,
  formatInstant,
  healthLabel,
  queueState,
  readCursor,
  waitLabel,
  type QueueEvent,
  type QueueStatus,
} from "@/lib/queue";
import { Reason } from "../reason";
import { replayEvent } from "./actions";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Fila de eventos · Bortys") };
}

async function Health({ status }: { status: QueueStatus }) {
  const t = await getT();
  return (
    <section className="card" aria-label={t("Situação da fila")}>
      <h2>{t("Situação")}</h2>
      <p className={status.health === "ok" ? undefined : "error"}>{t(healthLabel(status.health))}</p>
      {status.scheduled ? null : <p className="error">{t("O agendamento do worker não está ativo neste banco.")}</p>}
      <p className="muted">
        {t("Última rodada: {when}.", {
          when: status.last_run_at ? formatInstant(t.locale, status.last_run_at) : t("nenhuma registrada"),
        })}
      </p>
      <ul>
        <li>{t("Aguardando entrega: {count}", { count: status.waiting })}</li>
        <li>{t("Em nova tentativa: {count}", { count: status.retrying })}</li>
        <li>{t("Parados: {count}", { count: status.dead })}</li>
        <li>{t("Retidos atrás de um parado: {count}", { count: status.held })}</li>
        <li>
          {t("Maior espera: {wait}", {
            wait: status.oldest_wait_seconds > 0 ? waitLabel(t, status.oldest_wait_seconds) : t("nenhuma"),
          })}
        </li>
      </ul>
    </section>
  );
}

async function Event({ event, dead, mayReplay }: { event: QueueEvent; dead: boolean; mayReplay: boolean }) {
  const t = await getT();
  return (
    <section className="card" aria-label={t("Evento {id}", { id: event.id })}>
      <h3>{event.event_type}</h3>
      <p>
        <Link href={`/plataforma/empresas/${event.tenant_id}`} prefetch={false}>
          {event.tenant_name}
        </Link>
      </p>
      <p className="muted">
        {t("Criado em {when} · tentativas: {count}", {
          when: formatInstant(t.locale, event.occurred_at),
          count: event.attempts,
        })}
        {dead ? "" : ` · ${t("próxima: {when}", { when: formatInstant(t.locale, event.next_attempt_at) })}`}
      </p>
      <p>{t("Último erro: {error}.", { error: errorLabel(t, event.error) })}</p>
      {event.held > 0 ? <p>{t("Eventos do mesmo registro esperando por este: {count}.", { count: event.held })}</p> : null}
      {dead && mayReplay ? (
        <details>
          <summary className="neutral">{t("Reprocessar")}</summary>
          <p>{t("Reprocesse depois de corrigida a causa: o evento volta à fila com as tentativas zeradas.")}</p>
          <form action={replayEvent} className="stack">
            <input type="hidden" name="event" value={event.id} />
            <Reason />
            <button type="submit">{t("Reprocessar evento")}</button>
          </form>
        </details>
      ) : null}
    </section>
  );
}

export default async function QueuePage({
  searchParams,
}: {
  searchParams: Promise<{
    lista?: string | string[];
    em?: string | string[];
    id?: string | string[];
    aviso?: string | string[];
  }>;
}) {
  const role = await requireStaff();
  const t = await getT();
  const query = await searchParams;
  const state = queueState(query.lista);
  const [status, page] = await Promise.all([queueStatus(), queueEvents(state, readCursor(query.em, query.id))]);
  const dead = state === "dead";
  const message = staffNotice(query.aviso);
  return (
    <main>
      <p>
        <Link href="/plataforma" prefetch={false}>
          {t("Voltar ao painel")}
        </Link>
      </p>
      <h1>{t("Fila de eventos")}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      <Health status={status} />
      <nav aria-label={t("Listas da fila")}>
        <Link href="/plataforma/fila" prefetch={false} aria-current={dead ? "page" : undefined}>
          {t("Parados")}
        </Link>{" "}
        ·{" "}
        <Link href="/plataforma/fila?lista=tentativas" prefetch={false} aria-current={dead ? undefined : "page"}>
          {t("Em nova tentativa")}
        </Link>
      </nav>
      <h2>{dead ? t("Eventos parados") : t("Eventos em nova tentativa")}</h2>
      {role === "support" && dead ? <p className="card">{t("Seu papel consulta a fila, mas não reprocessa.")}</p> : null}
      {page.events.length === 0 ? (
        <p className="card">{t("Nenhum evento nesta lista.")}</p>
      ) : (
        page.events.map((event) => (
          <Event key={event.id} event={event} dead={dead} mayReplay={role !== "support"} />
        ))
      )}
      {page.next ? (
        <p>
          <Link
            href={`/plataforma/fila?${new URLSearchParams({ ...(dead ? {} : { lista: "tentativas" }), em: page.next.at, id: page.next.id })}`}
            prefetch={false}
          >
            {t("Próximos eventos")}
          </Link>
        </p>
      ) : null}
    </main>
  );
}
