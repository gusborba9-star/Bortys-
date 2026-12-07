/** Regras do perfil público: leitura dos formulários e montagem dos links. Quem decide o que vale é o banco. */
import { isUuid } from "./invitations";

/** Espelha `app.public_slug_ok`: rotas do produto e nomes que confundem com ele não são de empresa. */
export const RESERVED_SLUGS = [
  "admin", "api", "app", "login", "canal", "convite", "empresas", "plataforma", "suporte", "minhas-empresas",
  "preferencias", "seguranca", "compartilhados", "bortys", "www", "ajuda", "termos", "privacidade", "status", "blog",
  "static", "assets", "public", "null", "undefined",
] as const;

/** Cores de destaque aceitas (espelha o banco): a página nunca recebe CSS livre. */
export const ACCENTS = ["azul", "verde", "grafite", "vinho", "laranja"] as const;
export type Accent = (typeof ACCENTS)[number];
export const readAccent = (value: unknown): Accent | null =>
  value === null || value === undefined || value === "" ? "azul" : (ACCENTS as readonly unknown[]).includes(value) ? (value as Accent) : null;

const SLUG = /^[a-z0-9](-?[a-z0-9])*$/;

/** Endereço válido (3 a 40 letras minúsculas, números e hífen) ou `null`. Letras maiúsculas e espaços nas pontas são ajustados. */
export function readSlug(value: unknown): string | null {
  if (typeof value !== "string") return null;
  const slug = value.trim().toLowerCase();
  if (slug.length < 3 || slug.length > 40 || !SLUG.test(slug)) return null;
  return (RESERVED_SLUGS as readonly string[]).includes(slug) ? null : slug;
}

/** Só dígitos, de 10 a 15 (com DDD e, se houver, país). Vazio é "sem telefone"; fora da faixa é inválido. */
export function readPhone(value: unknown): { ok: true; value: string | null } | { ok: false } {
  if (value === null || value === undefined) return { ok: true, value: null };
  if (typeof value !== "string") return { ok: false };
  const digits = value.replace(/\D/g, "");
  if (digits === "") return { ok: true, value: null };
  return digits.length >= 10 && digits.length <= 15 ? { ok: true, value: digits } : { ok: false };
}

const EMAIL = /^[^@\s]+@[^@\s]+\.[^@\s]+$/;
const text = (form: FormData, key: string, max: number): string | null | undefined => {
  const raw = form.get(key);
  if (raw === null) return null;
  if (typeof raw !== "string") return undefined;
  const value = raw.trim();
  if (value === "") return null;
  return value.length <= max ? value : undefined;
};

export type ProfileInput = {
  tenant: string;
  slug: string;
  name: string;
  tagline: string | null;
  about: string | null;
  phone: string | null;
  whatsapp: string | null;
  email: string | null;
  city: string | null;
  state: string | null;
  address: string | null;
  hours: string | null;
  policy: string | null;
  showPrices: boolean;
  searchable: boolean;
  accent: Accent;
};

export function readProfile(form: FormData): ProfileInput | null {
  const tenant = form.get("tenant");
  const slug = readSlug(form.get("slug"));
  const name = text(form, "name", 80);
  const tagline = text(form, "tagline", 120);
  const about = text(form, "about", 1000);
  const phone = readPhone(form.get("phone"));
  const whatsapp = readPhone(form.get("whatsapp"));
  const email = text(form, "email", 254);
  const city = text(form, "city", 80);
  const state = text(form, "state", 2);
  const address = text(form, "address", 160);
  const hours = text(form, "hours", 400);
  const policy = text(form, "policy", 500);
  if (!isUuid(tenant) || !slug || !name || name.length < 2) return null;
  const accent = readAccent(form.get("accent"));
  if (!phone.ok || !whatsapp.ok || !accent) return null;
  if ([tagline, about, email, city, state, address, hours, policy].some((v) => v === undefined)) return null;
  if (email && !EMAIL.test(email)) return null;
  if (state && !/^[A-Za-z]{2}$/.test(state)) return null;
  return {
    tenant, slug, name,
    tagline: tagline ?? null, about: about ?? null, phone: phone.value, whatsapp: whatsapp.value,
    email: email ? email.toLowerCase() : null, city: city ?? null, state: state ? state.toUpperCase() : null,
    address: address ?? null, hours: hours ?? null, policy: policy ?? null,
    showPrices: form.get("show_prices") === "on", searchable: form.get("searchable") === "on", accent,
  };
}

/** Os serviços escolhidos, sem repetição e no máximo 30; `null` se algum valor não for um identificador. */
export function readServices(form: FormData): { tenant: string; items: string[] } | null {
  const tenant = form.get("tenant");
  const items = form.getAll("service");
  if (!isUuid(tenant) || items.length > 30 || !items.every(isUuid)) return null;
  return { tenant, items: [...new Set(items)] };
}

export function readPublish(form: FormData): { tenant: string; published: boolean } | null {
  const tenant = form.get("tenant");
  const to = form.get("to");
  return isUuid(tenant) && (to === "on" || to === "off") ? { tenant, published: to === "on" } : null;
}

/**
 * Caminhos sob `/p/` que o proxy deixa abrir sem login (só leitura). Qualquer segmento único passa: quem decide se o
 * endereço existe é a página, que responde 404 (sem mandar ninguém para o login). Mais de um segmento não é rota.
 */
export function isProfilePath(pathname: string): boolean {
  return /^\/p\/[^/]+$/.test(pathname);
}

/** Dados estruturados (schema.org) só para página que a empresa deixou indexável. `<` vira escape: nunca fecha o script. */
export function structuredData(profile: {
  display_name: string; tagline: string | null; about: string | null; phone: string | null; email: string | null;
  city: string | null; state: string | null; address_line: string | null;
}): string {
  const data = {
    "@context": "https://schema.org",
    "@type": "LocalBusiness",
    name: profile.display_name,
    description: profile.tagline ?? profile.about ?? undefined,
    telephone: profile.phone ? `+${profile.phone}` : undefined,
    email: profile.email ?? undefined,
    address:
      profile.address_line || profile.city || profile.state
        ? { "@type": "PostalAddress", streetAddress: profile.address_line ?? undefined, addressLocality: profile.city ?? undefined, addressRegion: profile.state ?? undefined, addressCountry: "BR" }
        : undefined,
  };
  return JSON.stringify(data).replace(/</g, "\\u003c");
}

/** Resumo curto para metadados e compartilhamento. */
export function pageSummary(profile: { tagline: string | null; about: string | null }): string | undefined {
  const text = (profile.tagline ?? profile.about ?? "").replace(/\s+/g, " ").trim();
  if (!text) return undefined;
  return text.length > 160 ? `${text.slice(0, 157).trimEnd()}...` : text;
}

export const telLink = (digits: string) => `tel:+${digits}`;
export const whatsappLink = (digits: string) => `https://wa.me/${digits}`;
export const mailLink = (email: string) => `mailto:${email}`;
export const mapLink = (parts: (string | null)[]) =>
  `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(parts.filter(Boolean).join(", "))}`;

/** (11) 98888-7777 para números do Brasil sem país; os demais aparecem com "+" e os dígitos. */
export function formatPhone(digits: string): string {
  if (digits.length === 11) return `(${digits.slice(0, 2)}) ${digits.slice(2, 7)}-${digits.slice(7)}`;
  if (digits.length === 10) return `(${digits.slice(0, 2)}) ${digits.slice(2, 6)}-${digits.slice(6)}`;
  return `+${digits}`;
}
