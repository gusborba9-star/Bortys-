import type { Message } from "@/lib/i18n/translate";

export type LoginState = { error: Message | ""; email: string };

export const INITIAL_LOGIN_STATE: LoginState = { error: "", email: "" };
