import type { Message } from "@/lib/i18n/translate";

export type LinkAnswer = { stage: "ask"; error: Message | "" } | { stage: "accepted"; error: ""; link: string };

export const INITIAL_LINK_ANSWER: LinkAnswer = { stage: "ask", error: "" };
