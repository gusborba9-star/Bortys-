export type EnrollState = {
  error: string;
  pending: { factor: string; secret: string; uri: string; image: string } | null;
};

export const INITIAL_ENROLL_STATE: EnrollState = { error: "", pending: null };
