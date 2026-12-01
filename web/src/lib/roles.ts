/** Regras de leitura dos formulários de papéis. Quem decide o que pode é o banco. */
import { LOCALES, translator, type Message, type T } from "./i18n/translate";
import { isUuid } from "./invitations";

const PERMISSION = /^[a-z]+(\.[a-z_]+)+$/;
/** invisíveis, de controle e de direção de texto: fariam dois nomes diferentes parecerem iguais */
const HIDDEN = /[\p{C}\p{Zl}\p{Zp}͏ᅟᅠ឴឵᠋-᠏⠀ㅤﾠ︀-️]/u;

export type RoleRequest = { tenant: string; role: string | null; name: string; permissions: string[] };

export function readRole(form: FormData): RoleRequest | null {
  const tenant = form.get("tenant");
  const role = form.get("role") || null;
  const raw = form.get("name");
  const permissions = form.getAll("permission");
  if (!isUuid(tenant) || (role !== null && !isUuid(role)) || typeof raw !== "string" || raw.length > 400) return null;
  if (HIDDEN.test(raw)) return null;
  const name = raw.normalize("NFC").replace(/\s+/g, " ").trim();
  if (name === "" || name.length > 120) return null;
  if (permissions.length > 100) return null;
  if (!permissions.every((code): code is string => typeof code === "string" && PERMISSION.test(code))) return null;
  return { tenant, role, name, permissions: [...new Set(permissions)].sort() };
}

/** Nomes que a pessoa lê como iguais: sem diferença de caixa, acento ou largura. */
export const sameName = (a: string, b: string) => fold(a) === fold(b);

const fold = (name: string) =>
  name.normalize("NFKD").replace(/\p{M}/gu, "").replace(/\s+/g, " ").trim().toLocaleLowerCase("pt-BR");

/** O papel que nasce com toda conta. Os demais nomes são de quem os criou e não se traduzem. */
export const OWNER_ROLE = "Proprietário";

export const roleName = (t: T, name: string) => (name === OWNER_ROLE ? t(OWNER_ROLE) : name);

/** Nome que, em algum idioma, passaria pelo do dono da conta. */
export const looksLikeOwner = (name: string) => LOCALES.some((locale) => sameName(name, translator(locale)(OWNER_ROLE)));

export type AssignmentRequest = { tenant: string; member: string; role: string; unit: string | null };

export function readAssignment(form: FormData): AssignmentRequest | null {
  const tenant = form.get("tenant");
  const member = form.get("member");
  const role = form.get("role");
  const unit = form.get("unit") || null;
  if (!isUuid(tenant) || !isUuid(member) || !isUuid(role) || (unit !== null && !isUuid(unit))) return null;
  return { tenant, member, role, unit };
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Papel salvo.", failed: false },
  negado: {
    text: "Seu acesso não permite: você só concede o que tem e só altera o papel de quem não passa do seu alcance.",
    failed: true,
  },
  nome: { text: "Já existe um papel com este nome.", failed: true },
  invalido: { text: "Confira o nome e as permissões.", failed: true },
  falha: { text: "Não foi possível salvar o papel. Tente de novo.", failed: true },
};

export const roleNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

const NOTICE_BY_ERROR: Record<string, string> = {
  "42501": "negado",
  "23503": "invalido",
  "23514": "invalido",
  "22023": "invalido",
};

export const roleNoticeFor = (code: string | undefined) => NOTICE_BY_ERROR[code ?? ""] ?? "falha";
