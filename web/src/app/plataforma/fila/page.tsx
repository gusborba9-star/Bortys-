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

export const metadata: Metadata = { title: "Fila de eventos · Bortys" };

function Health({ status }: { status: QueueStatus }) {
  return (
    <section className="card" aria-label="Situação da fila">
      <h2>Situação</h2>
      <p className={status.health === "ok" ? undefined : "error"}>{healthLabel(status.health)}</p>
      {status.scheduled ? null : <p className="error">O agendamento do worker não está ativo neste banco.</p>}
      <p className="muted">
        Última rodada: {status.last_run_at ? formatInstant(status.last_run_at) : "nenhuma registrada"}.
      </p>
      <ul>
        <li>Aguardando entrega: {status.waiting}</li>
        <li>Em nova tentativa: {status.retrying}</li>
        <li>Parados: {status.dead}</li>
        <li>Retidos atrás de um parado: {status.held}</li>
        <li>Maior espera: {status.oldest_wait_seconds > 0 ? waitLabel(status.oldest_wait_seconds) : "nenhuma"}</li>
      </ul>
    </section>
  );
}

function Event({ event, dead, mayReplay }: { event: QueueEvent; dead: boolean; mayReplay: boolean }) {
  return (
    <section className="card" aria-label={`Evento ${event.id}`}>
      <h3>{event.event_type}</h3>
      <p>
        <Link href={`/plataforma/empresas/${event.tenant_id}`} prefetch={false}>
          {event.tenant_name}
        </Link>
      </p>
      <p className="muted">
        Criado em {formatInstant(event.occurred_at)} · tentativas: {event.attempts}
        {dead ? "" : ` · próxima: ${formatInstant(event.next_attempt_at)}`}
      </p>
      <p>Último erro: {errorLabel(event.error)}.</p>
      {event.held > 0 ? <p>Eventos do mesmo registro esperando por este: {event.held}.</p> : null}
      {dead && mayReplay ? (
        <details>
          <summary className="neutral">Reprocessar</summary>
          <p>Reprocesse depois de corrigida a causa: o evento volta à fila com as tentativas zeradas.</p>
          <form action={replayEvent} className="stack">
            <input type="hidden" name="event" value={event.id} />
            <Reason />
            <button type="submit">Reprocessar evento</button>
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
  const query = await searchParams;
  const state = queueState(query.lista);
  const [status, page] = await Promise.all([queueStatus(), queueEvents(state, readCursor(query.em, query.id))]);
  const dead = state === "dead";
  const message = staffNotice(query.aviso);
  return (
    <main>
      <p>
        <Link href="/plataforma" prefetch={false}>
          Voltar ao painel
        </Link>
      </p>
      <h1>Fila de eventos</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {message.text}
        </p>
      ) : null}
      <Health status={status} />
      <nav aria-label="Listas da fila">
        <Link href="/plataforma/fila" prefetch={false} aria-current={dead ? "page" : undefined}>
          Parados
        </Link>{" "}
        ·{" "}
        <Link href="/plataforma/fila?lista=tentativas" prefetch={false} aria-current={dead ? undefined : "page"}>
          Em nova tentativa
        </Link>
      </nav>
      <h2>{dead ? "Eventos parados" : "Eventos em nova tentativa"}</h2>
      {role === "support" && dead ? <p className="card">Seu papel consulta a fila, mas não reprocessa.</p> : null}
      {page.events.length === 0 ? (
        <p className="card">Nenhum evento nesta lista.</p>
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
            Próximos eventos
          </Link>
        </p>
      ) : null}
    </main>
  );
}
