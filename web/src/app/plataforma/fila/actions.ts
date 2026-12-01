"use server";

import { readReplay, replayNoticeFor } from "@/lib/queue";
import { staffAct } from "../act";

export async function replayEvent(form: FormData): Promise<void> {
  await staffAct(
    form,
    readReplay,
    () => "/plataforma/fila",
    (supabase, request, reason) =>
      supabase.rpc("platform_replay_event", { p_event: request.event, p_reason: reason }),
    replayNoticeFor,
  );
}
