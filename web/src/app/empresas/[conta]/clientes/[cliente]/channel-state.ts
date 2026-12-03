import type { Message } from "@/lib/i18n/translate";

export type ChannelLinkState = {
  error: Message | "";
  created: { email: string; token: string; expires: string } | null;
};

export const INITIAL_CHANNEL_LINK_STATE: ChannelLinkState = { error: "", created: null };
