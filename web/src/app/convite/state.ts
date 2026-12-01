import type { Message } from "@/lib/i18n/translate";

export type AnswerState =
  | { stage: "ask"; error: Message | "" }
  | {
      stage: "preview";
      error: Message | "";
      token: string;
      company: string;
      expires: string;
      grants: { role: string; unit: string | null }[];
    }
  | { stage: "accepted"; error: "" };

export const INITIAL_ANSWER_STATE: AnswerState = { stage: "ask", error: "" };
