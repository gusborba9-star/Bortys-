export type InviteState = {
  error: string;
  created: { email: string; token: string; expires: string } | null;
};

export const INITIAL_INVITE_STATE: InviteState = { error: "", created: null };
