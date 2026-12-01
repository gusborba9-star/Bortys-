"use client";

import { createContext, useContext, useMemo } from "react";
import { translator, type Locale } from "./translate";

const LocaleContext = createContext<Locale>("pt-BR");

export function LocaleProvider({ locale, children }: { locale: Locale; children: React.ReactNode }) {
  return <LocaleContext value={locale}>{children}</LocaleContext>;
}

export function useT() {
  const locale = useContext(LocaleContext);
  return useMemo(() => translator(locale), [locale]);
}
