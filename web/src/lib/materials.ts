/** Leitura dos formulários de materiais da ordem e da receita do serviço. O banco decide o que pode. */
import type { Message } from "./i18n/translate";
import { isUuid } from "./invitations";
import { parseQty } from "./purchasing";

const KEY = /^[A-Za-z0-9_-]{22,64}$/;
const text = (v: FormDataEntryValue | null, max: number): string => (typeof v === "string" ? v.trim().slice(0, max) : "");

export type MaterialsInput = {
  tenant: string;
  unit: string;
  order: string;
  key: string;
  useRecipe: boolean;
  items: { stock_item: string; qty: string }[];
};

/** Linhas manuais vêm como `qty_<estoque>`; o pedido precisa ter ao menos uma linha ou a receita. */
export function readMaterials(form: FormData): MaterialsInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const order = form.get("order");
  const key = form.get("key");
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(order) || typeof key !== "string" || !KEY.test(key)) return null;
  const useRecipe = form.get("recipe") === "1";
  const items: { stock_item: string; qty: string }[] = [];
  for (const [name, value] of form.entries()) {
    if (!name.startsWith("qty_")) continue;
    const raw = typeof value === "string" ? value.trim() : "";
    if (!raw) continue;
    const qty = parseQty(raw);
    const id = name.slice(4);
    if (!isUuid(id) || qty === null) return null;
    items.push({ stock_item: id, qty });
  }
  if (!useRecipe && items.length === 0) return null;
  return { tenant, unit, order, key, useRecipe, items };
}

export type ReturnInput = { tenant: string; unit: string; order: string; line: string; reason: string };
export function readReturn(form: FormData): ReturnInput | null {
  const tenant = form.get("tenant");
  const unit = form.get("unit");
  const order = form.get("order");
  const line = form.get("line");
  const reason = text(form.get("reason"), 200);
  if (!isUuid(tenant) || !isUuid(unit) || !isUuid(order) || !isUuid(line) || reason.length < 3) return null;
  return { tenant, unit, order, line, reason };
}

export type RecipeInput = { tenant: string; service: string; items: { material: string; qty: string }[] };
/** Cada linha da receita é um par `material_<n>` e `qty_<n>`; linhas em branco são ignoradas. */
export function readRecipe(form: FormData): RecipeInput | null {
  const tenant = form.get("tenant");
  const service = form.get("service");
  if (!isUuid(tenant) || !isUuid(service)) return null;
  const items: { material: string; qty: string }[] = [];
  const seen = new Set<string>();
  for (let n = 0; n < 30; n += 1) {
    const material = form.get(`material_${n}`);
    const raw = text(form.get(`qty_${n}`), 14);
    if ((material === null || material === "") && raw === "") continue;
    const qty = parseQty(raw);
    if (!isUuid(material) || qty === null || seen.has(material)) return null;
    seen.add(material);
    items.push({ material, qty });
  }
  return { tenant, service, items };
}

const NOTICES: Record<string, { text: Message; failed: boolean }> = {
  salvo: { text: "Salvo.", failed: false },
  negado: { text: "Seu acesso não permite esta alteração.", failed: true },
  invalido: { text: "Confira os dados informados.", failed: true },
  falha: { text: "Não foi possível salvar. Tente de novo.", failed: true },
  saldo: { text: "Não há saldo suficiente em estoque para este material.", failed: true },
  estado: { text: "Material só entra depois que o serviço começa e nunca em ordem cancelada.", failed: true },
  receitajafoi: { text: "A receita já foi aplicada nesta ordem.", failed: true },
  semreceita: { text: "A ordem precisa de orçamento com serviço que tenha receita e estoque na unidade.", failed: true },
  devolvido: { text: "Este material já foi devolvido.", failed: true },
};
export const materialsNotice = (code: unknown) =>
  typeof code === "string" && Object.hasOwn(NOTICES, code) ? NOTICES[code]! : null;

export function materialsNoticeFor(code: string | undefined, message = ""): string {
  if (code === "42501") return "negado";
  if (code === "23514") {
    if (/insufficient stock/.test(message)) return "saldo";
    if (/recipe already applied/.test(message)) return "receitajafoi";
    if (/already returned/.test(message)) return "devolvido";
    if (/only after the work started/.test(message)) return "estado";
    return "invalido";
  }
  if (code === "22023") return /recipe needs|no service with a recipe|recipe material/.test(message) ? "semreceita" : "invalido";
  if (code === "23502" || code === "23503") return "invalido";
  return "falha";
}
