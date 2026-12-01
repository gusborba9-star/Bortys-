/**
 * Datas no jeito de cada idioma, sempre no horário de Brasília: é onde os pilotos operam. Em inglês o
 * mês vai por extenso, para ninguém trocar dia por mês.
 */
import type { Locale } from "./translate";

const ZONE = "America/Sao_Paulo";

export const formatDateOnly = (locale: Locale, instant: string) =>
  new Intl.DateTimeFormat(locale === "en" ? "en-US" : "pt-BR", {
    timeZone: ZONE,
    ...(locale === "en" ? { dateStyle: "medium" } : {}),
  }).format(new Date(instant));

export const formatDateTime = (locale: Locale, instant: string, time: "short" | "medium") =>
  new Intl.DateTimeFormat(locale === "en" ? "en-US" : "pt-BR", {
    timeZone: ZONE,
    dateStyle: locale === "en" ? "medium" : "short",
    timeStyle: time,
  }).format(new Date(instant));
