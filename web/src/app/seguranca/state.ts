import type { Message } from "@/lib/i18n/translate";

export type EnrollState = {
  error: Message | "";
  pending: { factor: string; secret: string; uri: string; image: string } | null;
};

export const INITIAL_ENROLL_STATE: EnrollState = { error: "", pending: null };
