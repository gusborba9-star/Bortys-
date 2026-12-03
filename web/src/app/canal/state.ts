import type { Message } from "@/lib/i18n/translate";

export type LinkAnswer =
  | { stage: "ask"; error: Message | "" }
  | { stage: "confirm"; error: ""; token: string; company: string; label: string; professional: string | null }
  | { stage: "accepted"; error: ""; link: string };

export const INITIAL_LINK_ANSWER: LinkAnswer = { stage: "ask", error: "" };
