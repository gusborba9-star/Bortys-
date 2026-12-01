import type { Message } from "@/lib/i18n/translate";

export type InviteState = {
  error: Message | "";
  created: { email: string; token: string; expires: string } | null;
};

export const INITIAL_INVITE_STATE: InviteState = { error: "", created: null };
