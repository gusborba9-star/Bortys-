export type AnswerState =
  | { stage: "ask"; error: string }
  | {
      stage: "preview";
      error: string;
      token: string;
      company: string;
      expires: string;
      grants: { role: string; unit: string | null }[];
    }
  | { stage: "accepted"; error: "" };

export const INITIAL_ANSWER_STATE: AnswerState = { stage: "ask", error: "" };
