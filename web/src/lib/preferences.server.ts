import "server-only";

import { cookies } from "next/headers";
import { cache } from "react";
import { translator } from "./i18n/translate";
import { parsePreferences, preferenceCookie, serializePreferences, type Preferences } from "./preferences";

const options = () => preferenceCookie(process.env.NODE_ENV === "production");

/** A escolha deste navegador, sem ir ao banco a cada página. */
export const currentPreferences = cache(async () => parsePreferences((await cookies()).get(options().name)?.value));

export const getT = cache(async () => translator((await currentPreferences()).locale));

/** Só em ação do servidor. `null` volta ao padrão: a escolha de uma pessoa não passa para a seguinte. */
export async function rememberPreferences(preferences: Preferences | null) {
  const { name, ...attributes } = options();
  const store = await cookies();
  store.set(name, preferences ? serializePreferences(preferences) : "", {
    ...attributes,
    maxAge: preferences ? attributes.maxAge : 0,
  });
}
