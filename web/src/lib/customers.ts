/** Regras de leitura dos formulários de clientes. Quem decide o que pode é o banco. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";

export const CUSTOMER_STATUS = ["active", "inactive"] as const;
export const ASSET_KINDS = ["animal", "equipment", "vehicle", "other"] as const;
export const CHANNELS = ["email", "whatsapp", "sms", "phone", "push", "portal", "in_person"] as const;
export const PURPOSES = ["service_updates", "marketing"] as const;

const pick = (table: Record<string, Message>, key: string, fallback: Message): Message =>
  Object.hasOwn(table, key) ? table[key]! : fallback;

export const assetKindLabel = (kind: string): Message =>
  pick({
    animal: "Animal",
    equipment: "Equipamento",
    vehicle: "Veículo",
    other: "Outro item",
  }, kind, "Outro item");

export const channelLabel = (channel: string): Message =>
  pick({
    email: "E-mail",
    whatsapp: "WhatsApp",
    sms: "SMS",
    phone: "Telefone",
    push: "Notificação no app",
    portal: "Portal do cliente",
    in_person: "Pessoalmente",
  }, channel, "Outro canal");

export const purposeLabel = (purpose: string): Message =>
  pick({
    service_updates: "Avisos sobre o atendimento",
    marketing: "Ofertas e novidades",
  }, purpose, "Outra finalidade");

export const customerStatusLabel = (status: string): Message =>
  pick({ active: "Ativo", inactive: "Inativo", closed: "Encerrado" }, status, "Situação desconhecida");

const text = (value: unknown, max: number): string | null =>
  typeof value === "string" && value.trim().length <= max ? value.trim() : null;

/** Tira o que quebraria o filtro de busca da API de dados. */
export const searchTerm = (value: unknown): string =>
  typeof value === "string" ? value.replace(/[^\p{L}\p{N}@.+\- ]/gu, " ").trim().slice(0, 60) : "";

export type CustomerInput = { tenant: string; entity: string; name: string; phone: string | null; email: string | null };

export function readCustomer(form: FormData): CustomerInput | null {
  const tenant = form.get("tenant");
  const entity = form.get("entity");
  const name = text(form.get("name"), 200);
  const phone = text(form.get("phone"), 40);
  const email = text(form.get("email"), 254);
  if (!isUuid(tenant) || !isUuid(entity) || !name || phone === null || email === null) return null;
  if (email !== "" && !/^[^\s@]+@[^\s@]+$/.test(email)) return null;
  return { tenant, entity, name, phone: phone || null, email: email || null };
}

export type CustomerEdit = { tenant: string; id: string; name: string; phone: string | null; email: string | null };

export function readEdit(form: FormData): CustomerEdit | null {
  const id = form.get("customer");
  const base = readCustomer(withEntity(form));
  if (!base || !isUuid(id)) return null;
  return { tenant: base.tenant, id, name: base.name, phone: base.phone, email: base.email };
}

/** A edição não troca a empresa legal; o campo só existe para reaproveitar a leitura. */
function withEntity(form: FormData): FormData {
  const copy = new FormData();
  for (const [key, value] of form.entries()) copy.set(key, value);
  copy.set("entity", "00000000-0000-4000-8000-000000000000");
  return copy;
}

export function readStatus(form: FormData): { tenant: string; id: string; status: "active" | "inactive" } | null {
  const tenant = form.get("tenant");
  const id = form.get("customer");
  const status = CUSTOMER_STATUS.find((allowed) => allowed === form.get("status"));
  return isUuid(tenant) && isUuid(id) && status ? { tenant, id, status } : null;
}

export type AssetInput = { tenant: string; customer: string; kind: (typeof ASSET_KINDS)[number]; label: string };

export function readAsset(form: FormData): AssetInput | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const kind = ASSET_KINDS.find((allowed) => allowed === form.get("kind"));
  const label = text(form.get("label"), 200);
  return isUuid(tenant) && isUuid(customer) && kind && label ? { tenant, customer, kind, label } : null;
}

export type ConsentInput = {
  tenant: string;
  customer: string;
  purpose: (typeof PURPOSES)[number];
  channel: (typeof CHANNELS)[number];
  granted: boolean;
};

export function readConsent(form: FormData): ConsentInput | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const purpose = PURPOSES.find((allowed) => allowed === form.get("purpose"));
  const channel = CHANNELS.find((allowed) => allowed === form.get("channel"));
  const granted = form.get("granted");
  if (!isUuid(tenant) || !isUuid(customer) || !purpose || !channel) return null;
  if (granted !== "true" && granted !== "false") return null;
  return { tenant, customer, purpose, channel, granted: granted === "true" };
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  parado: { text: "O módulo de clientes está desligado: só consulta.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  entregue: { text: "Clientes entregues.", failed: false },
  nome: { text: "Nome atualizado.", failed: false },
  recurso: { text: "Este recurso não está incluído para a sua empresa. O que já foi registrado continua disponível.", failed: true },
  ultimo: { text: "O cliente precisa ter ao menos um responsável.", failed: true },
  transferido: { text: "Cliente transferido. A ficha passa a aparecer só para quem recebeu.", failed: false },
  nada: { text: "Não havia clientes para entregar a essa pessoa.", failed: true },
  compartilhado: { text: "Compartilhamento criado.", failed: false },
  revogado: { text: "Compartilhamento revogado.", failed: false },
  limite: { text: "Esta ficha já tem 20 compartilhamentos ativos. Revogue algum antes.", failed: true },
  unido: { text: "Cadastros unidos. O histórico dos dois aparece na ficha.", failed: false },
  desunido: { text: "União desfeita.", failed: false },
  iniciado: { text: "Plano de acompanhamento iniciado.", failed: false },
  registrado: { text: "Tarefa registrada.", failed: false },
  cancelado: { text: "Plano cancelado.", failed: false },
  respondido: { text: "Resposta enviada ao cliente.", failed: false },
  checkin: { text: "Check-in enviado. A pessoa responde pelo canal.", failed: false },
  anunciado: { text: "Encerramento anunciado. A pessoa já vê o aviso e o caminho para continuar o cuidado.", failed: false },
  encerramento_cancelado: { text: "Encerramento cancelado.", failed: false },
  concluido: { text: "Vínculo encerrado. A conversa fica no histórico da empresa.", failed: false },
  aviso: { text: "O aviso ainda não terminou: aguarde a data para concluir.", failed: true },
  jaaberto: { text: "Já existe um check-in aberto desse tipo para esta pessoa.", failed: true },
  visita_agendada: { text: "Visita agendada.", failed: false },
  chegada: { text: "Chegada registrada.", failed: false },
  visita_encerrada: { text: "Visita encerrada.", failed: false },
  visita_cancelada: { text: "Visita cancelada.", failed: false },
  pendencia_resolvida: { text: "Pendência da visita resolvida.", failed: false },
  anexo_removido: { text: "Anexo removido. O arquivo sai do armazenamento em seguida.", failed: false },
  limite_ficha: { text: "Esta ficha atingiu o limite de registros abertos. Conclua ou remova algum antes de incluir outro.", failed: true },
  limite_plano: { text: "Limite atingido: conclua ou cancele planos e tarefas abertos antes.", failed: true },
};

export const customerNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export const customerNoticeFor = (code: string | undefined) =>
  code === "42501" ? "negado" : code === "0A000" ? "recurso" : code === "53400" ? "limite_ficha" : code === "23514" || code === "22023" || code === "23502" ? "invalido" : "falha";

export type Handover = { tenant: string; from: string; to: string; reason: string };

/** Entrega em lote: de quem saiu para quem fica, sempre com motivo. */
export function readHandover(form: FormData): Handover | null {
  const tenant = form.get("tenant");
  const from = form.get("from");
  const to = form.get("to");
  const reason = text(form.get("reason"), 500);
  if (!isUuid(tenant) || !isUuid(from) || !isUuid(to) || from === to || !reason) return null;
  return { tenant, from, to, reason };
}

export type OneHandover = { tenant: string; customer: string; to: string; reason: string };

export function readOneHandover(form: FormData): OneHandover | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const to = form.get("to");
  const reason = text(form.get("reason"), 500);
  return isUuid(tenant) && isUuid(customer) && isUuid(to) && reason ? { tenant, customer, to, reason } : null;
}

export type Named = { name: string | null; departed: boolean };

/**
 * Nome para mostrar de uma pessoa da equipe: o nome de exibição, senão o e-mail, senão um trecho do código.
 * Quem saiu continua com o nome, marcado, para o histórico seguir legível.
 */
export function personLabel(id: string, names: Map<string, Named>, emails: Map<string, string>, left: string): string {
  const known = names.get(id);
  const base = known?.name ?? emails.get(id) ?? `#${id.slice(0, 8)}`;
  return known?.departed ? `${base} (${left})` : base;
}

export type Responsible = { tenant: string; customer: string; membership: string };

/** Incluir ou retirar um responsável: três ids e nada mais. */
export function readResponsible(form: FormData): Responsible | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const membership = form.get("membership");
  return isUuid(tenant) && isUuid(customer) && isUuid(membership) ? { tenant, customer, membership } : null;
}

export const TRANSFER_REASONS = ["absence", "specialty", "workload", "request", "leaving", "other"] as const;
export type TransferReason = (typeof TRANSFER_REASONS)[number];
export const TRANSFER_REASON_LABELS: Record<TransferReason, Message> = {
  absence: "Ausência (férias, licença)",
  specialty: "Outra especialidade",
  workload: "Equilíbrio de agenda",
  request: "A pedido do cliente",
  leaving: "Saída da pessoa",
  other: "Outro motivo",
};
export type TransferInput = { tenant: string; customer: string; from: string; to: string; reason: TransferReason; note: string | null };

/** Transferir o cliente de um responsável para outro: quatro ids, um motivo da lista e uma observação curta. */
export function readTransfer(form: FormData): TransferInput | null {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  const from = form.get("from");
  const to = form.get("to");
  const reason = TRANSFER_REASONS.find((allowed) => allowed === form.get("reason"));
  const raw = form.get("note");
  const note = typeof raw === "string" ? raw.trim() : "";
  if (!isUuid(tenant) || !isUuid(customer) || !isUuid(from) || !isUuid(to) || !reason || note.length > 300) return null;
  if (from === to) return null;
  return { tenant, customer, from, to, reason, note: note === "" ? null : note };
}

export type MergeInput = { tenant: string; survivor: string; duplicate: string };

/** Unir dois cadastros: três ids; o banco confere permissão, carteira e empresa legal. */
export function readMerge(form: FormData): MergeInput | null {
  const tenant = form.get("tenant");
  const survivor = form.get("survivor");
  const duplicate = form.get("duplicate");
  return isUuid(tenant) && isUuid(survivor) && isUuid(duplicate) && survivor !== duplicate ? { tenant, survivor, duplicate } : null;
}

export function readUnmerge(form: FormData): { tenant: string; duplicate: string; back: string | null } | null {
  const tenant = form.get("tenant");
  const duplicate = form.get("duplicate");
  const back = form.get("back");
  if (!isUuid(tenant) || !isUuid(duplicate)) return null;
  if (back !== null && back !== "" && !isUuid(back)) return null;
  return { tenant, duplicate, back: isUuid(back) ? back : null };
}

export function readMyName(form: FormData): { tenant: string; name: string } | null {
  const tenant = form.get("tenant");
  const name = text(form.get("name"), 120);
  return isUuid(tenant) && name ? { tenant, name } : null;
}
