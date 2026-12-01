import "server-only";

import { requireUser } from "@/lib/auth/session";
import type { Cursor, QueueEvent, QueueState, QueueStatus } from "@/lib/queue";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const UNREADABLE = "Não foi possível ler a fila de eventos.";
const PAGE = 50;

/** O banco só responde à equipe da Bortys com segundo fator. */
export async function queueStatus(): Promise<QueueStatus> {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_queue");
  const status = (data as QueueStatus[] | null)?.[0];
  if (error || !status) throw await readFailed("platform_queue", error ?? {}, UNREADABLE);
  return status;
}

/** Uma página de eventos que pedem atenção, do mais antigo ao mais novo, sem o conteúdo deles. */
export async function queueEvents(state: QueueState, after: Cursor | null) {
  await requireUser();
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("platform_queue_events", {
    p_state: state,
    p_after_at: after?.at ?? null,
    p_after_id: after?.id ?? null,
    p_limit: PAGE + 1,
  });
  if (error) throw await readFailed("platform_queue_events", error, UNREADABLE);
  const rows = data as QueueEvent[];
  const shown = rows.slice(0, PAGE);
  const last = shown.at(-1);
  return { events: shown, next: rows.length > PAGE && last ? { at: last.occurred_at, id: last.id } : null };
}
