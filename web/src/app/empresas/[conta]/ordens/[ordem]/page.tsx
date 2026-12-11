import type { Metadata } from "next";
import Link from "next/link";
import { randomUUID } from "node:crypto";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { catalogItems, customerNames } from "@/lib/data/operations";
import { orderCosting, orderHead } from "@/lib/data/materials";
import { stockItems } from "@/lib/data/stock-finance";
import { isUuid } from "@/lib/invitations";
import { materialsNotice } from "@/lib/materials";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { orderStatusLabel } from "@/lib/sales";
import { recordMaterials, returnMaterial } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Materiais da ordem · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const qty = (v: number | string) => String(Number(v));
const OPEN_FOR_MATERIALS = ["in_progress", "waiting", "done"];

export default async function OrderMaterialsPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; ordem: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, ordem } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account || !isUuid(ordem)) notFound();
  const head = await orderHead(account.id, ordem);
  if (!head) notFound();
  const [costing, stock, items, people] = await Promise.all([
    orderCosting(account.id, head.unit_id, head.id),
    stockItems(account.id, head.unit_id).catch(() => []),
    catalogItems(account.id).catch(() => []),
    customerNames(account.id, [head.customer_id]),
  ]);
  const message = materialsNotice(one((await searchParams).aviso));
  const names = new Map(items.map((i) => [i.id, i.name]));
  const canAdd = OPEN_FOR_MATERIALS.includes(head.status) && costing?.stock_access === true && costing?.can_write_materials === true;
  const when = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
  const unit = account.units.find((u) => u.id === head.unit_id);
  return (
    <main>
      <h1>{t("Materiais da ordem")}</h1>
      <p className="muted">
        {people.get(head.customer_id) ?? t("Cliente")} · {unit?.name ?? ""} · {t(orderStatusLabel(head.status))} ·{" "}
        <Link href={`/empresas/${account.id}/ordens`}>{t("Voltar às ordens")}</Link> · <Link href={`/empresas/${account.id}/ordens/${head.id}/campos`}>{t("Campos da ordem")}</Link>
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {costing === null ? (
        <p className="card">{t("Seu acesso não permite ver os materiais desta ordem.")}</p>
      ) : (
        <>
          {costing.finance ? (
            <section className="card" aria-label={t("Custo e margem parcial")}>
              <h2>{t("Custo e margem parcial")}</h2>
              <dl>
                <dt>{t("Receita")}</dt>
                <dd>{formatMoney(costing.finance.revenue_cents)}</dd>
                <dt>{t("Custo conhecido de materiais")}</dt>
                <dd>{formatMoney(costing.materials_cost_cents ?? 0)}</dd>
                <dt>{t("Margem parcial")}</dt>
                <dd>
                  {costing.finance.margin_cents === null
                    ? t("Não calculável: há material sem custo conhecido.")
                    : `${formatMoney(costing.finance.margin_cents)}${costing.finance.margin_pct === null ? "" : ` (${qty(costing.finance.margin_pct)}%)`}`}
                </dd>
              </dl>
              <p className="muted">
                {t("Indicador parcial: considera a receita do orçamento ou recebíveis menos os custos conhecidos dos materiais. Mão de obra, comissões, tributos e demais despesas não estão incluídos.")}
              </p>
              {(costing.lines_without_cost ?? 0) > 0 ? (
                <p role="status" className="muted">
                  {t("A margem parcial não pode ser calculada enquanto houver material sem custo médio conhecido.")}
                </p>
              ) : null}
            </section>
          ) : null}
          {costing.stock_access ? (
          <section className="card" aria-label={t("Materiais lançados")}>
            <h2>{t("Materiais lançados")}</h2>
            {costing.lines.length === 0 ? (
              <p className="muted">{t("Nenhum material lançado ainda.")}</p>
            ) : (
              <ul>
                {costing.lines.map((l) => (
                  <li key={l.id}>
                    <strong>{l.item}</strong> × {qty(l.qty)} · {when.format(new Date(l.created_at))}
                    {l.unit_cost_cents === null ? "" : ` · ${formatMoney(l.unit_cost_cents)} / ${t("unidade")}`} ·{" "}
                    {l.origin === "recipe" ? t("pela receita") : t("lançado à mão")}
                    {l.status === "returned" ? (
                      <> · {t("devolvido")}</>
                    ) : costing.can_write_materials ? (
                      <form action={returnMaterial} className="inline">
                        <input type="hidden" name="tenant" value={account.id} />
                        <input type="hidden" name="unit" value={head.unit_id} />
                        <input type="hidden" name="order" value={head.id} />
                        <input type="hidden" name="line" value={l.id} />
                        <input name="reason" required minLength={3} maxLength={200} aria-label={t("Motivo da devolução")} placeholder={t("Motivo da devolução")} />
                        <button type="submit">{t("Devolver ao estoque")}</button>
                      </form>
                    ) : null}
                  </li>
                ))}
              </ul>
            )}
          </section>
          ) : (
            <p className="card">{t("Seu acesso não permite consultar os materiais e quantidades desta ordem.")}</p>
          )}
          {canAdd ? (
            <section className="card" aria-label={t("Lançar materiais")}>
              <h2>{t("Lançar materiais")}</h2>
              {head.quote_id && costing.expected_from_recipe.length > 0 && !costing.lines.some((l) => l.origin === "recipe") ? (
                <form action={recordMaterials} className="stack">
                  <input type="hidden" name="tenant" value={account.id} />
                  <input type="hidden" name="unit" value={head.unit_id} />
                  <input type="hidden" name="order" value={head.id} />
                  <input type="hidden" name="key" value={randomUUID()} />
                  <input type="hidden" name="recipe" value="1" />
                  <p>{t("Pela receita dos serviços do orçamento:")}</p>
                  <ul>
                    {costing.expected_from_recipe.map((e) => (
                      <li key={e.item}>
                        {e.item} × {qty(e.qty)}
                        {e.stock_item_id ? "" : ` · ${t("sem estoque nesta unidade")}`}
                      </li>
                    ))}
                  </ul>
                  <button type="submit">{t("Baixar materiais da receita")}</button>
                </form>
              ) : null}
              {stock.length === 0 ? (
                <p className="muted">{t("Nenhum produto com estoque nesta unidade ainda.")}</p>
              ) : (
                <form action={recordMaterials} className="stack">
                  <input type="hidden" name="tenant" value={account.id} />
                  <input type="hidden" name="unit" value={head.unit_id} />
                  <input type="hidden" name="order" value={head.id} />
                  <input type="hidden" name="key" value={randomUUID()} />
                  <p>{t("Ou informe a quantidade usada de cada item:")}</p>
                  {stock.map((s) => (
                    <label key={s.id}>
                      {names.get(s.catalog_item_id) ?? t("Item")} ({t("saldo")} {qty(s.on_hand)})
                      <input name={`qty_${s.id}`} inputMode="decimal" pattern="[0-9]+([.,][0-9]{1,3})?" autoComplete="off" />
                    </label>
                  ))}
                  <button type="submit">{t("Baixar materiais informados")}</button>
                </form>
              )}
            </section>
          ) : (
            <p className="muted">{t("Material só entra depois que o serviço começa e nunca em ordem cancelada.")}</p>
          )}
        </>
      )}
    </main>
  );
}
