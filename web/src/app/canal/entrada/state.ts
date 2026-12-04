import type { Message } from "@/lib/i18n/translate";

export type EntryAnswer =
  | { stage: "ask"; error: Message | "" }
  | { stage: "form"; error: Message | ""; code: string; company: string; label: string; professional: string | null }
  | { stage: "sent"; error: "" };

export const INITIAL_ENTRY_ANSWER: EntryAnswer = { stage: "ask", error: "" };
