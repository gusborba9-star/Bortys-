import type { Metadata } from "next";
import Link from "next/link";
import { randomUUID } from "node:crypto";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { compareQuotes, purchaseNeeds, purchasingOverview } from "@/lib/data/purchasing";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { needStatusLabel, orderStatusLabel, purchasingNotice } from "@/lib/purchasing";
import {
  addQuote,
  approveOrder,
  awardRequest,
  cancelRequest,
  closeOrder,
  createRequest,
  directOrder,
  receiveOrder,
  saveStockRule,
  saveSupplier,
  saveSupplierPrice,
  savePurchaseSettings,
  sendOrder,
} from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Compras · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const num = (v: number | string) => Number(v);
const qty = (v: number | string) => String(Number(v));

export default async function PurchasingPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units[0];
  const message = purchasingNotice(one(query.aviso));
  const heading = <h1>{t("Compras")}</h1>;
  if (!unit) {
    return (
      <main>
        {heading}
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const overview = await purchasingOverview(account.id, unit.id);
  if (!overview) {
    return (
      <main>
        {heading}
        <p className="card">{t("Você não tem acesso ao estoque desta unidade.")}</p>
      </main>
    );
  }
  const [needs, comparisons] = await Promise.all([
    purchaseNeeds(account.id, unit.id),
    Promise.all(overview.requests.map(async (r) => [r.id, await compareQuotes(account.id, unit.id, r.id)] as const)),
  ]);
  const compare = new Map(comparisons);
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="unit" value={unit.id} />
    </>
  );
  const active = overview.suppliers.filter((s) => s.active);
  const toBuy = needs.filter((n) => n.status === "needs");
  const excess = needs.filter((n) => n.status === "excess");
  const day = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short" });
  const today = overview.today;
  const base = `/empresas/${account.id}`;
  return (
    <main>
      {heading}
      <p className="muted">
        {account.name} · {unit.name} · <Link href={`${base}/estoque?unidade=${unit.id}`}>{t("Voltar ao estoque")}</Link> ·{" "}
        <Link href={`${base}/financeiro/pagar?unidade=${unit.id}`}>{t("Contas a pagar")}</Link>
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {account.units.length > 1 ? (
        <form method="get" className="stack">
          <label>
            {t("Unidade")}
            <select name="unidade" defaultValue={unit.id}>
              {account.units.map((u) => (
                <option key={u.id} value={u.id}>{u.name}</option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Ver")}</button>
        </form>
      ) : null}

      <section className="card" aria-label={t("O que comprar")}>
        <h2>{t("O que comprar")}</h2>
        <p className="muted">{t("Calculado do consumo dos últimos 60 dias, do que já está pedido e do prazo do melhor fornecedor.")}</p>
        {toBuy.length === 0 ? (
          <p className="muted">{t("Nada a comprar agora.")}</p>
        ) : (
          <form action={createRequest} className="stack">
            {hidden}
            <input type="hidden" name="key" value={randomUUID()} />
            <ul>
              {toBuy.map((n) => (
                <li key={n.stock_item_id}>
                  <label>
                    <input type="checkbox" name="pick" value={n.stock_item_id} defaultChecked /> <strong>{n.name}</strong>
                  </label>{" "}
                  · {t("saldo")} {qty(n.on_hand)} · {t("em pedido")} {qty(n.on_order)}
                  {n.days_cover !== null ? <> · {t("cobertura")} {qty(n.days_cover)} {t("dias")}</> : null}
                  {n.best_supplier ? <> · {n.best_supplier} {formatMoney(n.best_cost_cents ?? 0)}</> : <> · {t("sem fornecedor cadastrado")}</>}
                  <label>
                    {t("Quantidade")}
                    <input name={`qty_${n.stock_item_id}`} inputMode="decimal" defaultValue={qty(n.suggested_qty)} required />
                  </label>
                </li>
              ))}
            </ul>
            <button type="submit">{t("Pedir cotação dos marcados")}</button>
          </form>
        )}
        {excess.length > 0 ? (
          <>
            <h3>{t("Estoque parado")}</h3>
            <ul>
              {excess.map((n) => (
                <li key={n.stock_item_id}>
                  <strong>{n.name}</strong> · {t("saldo")} {qty(n.on_hand)} · {t("cobertura")} {n.days_cover !== null ? qty(n.days_cover) : "—"} {t("dias")}
                  {n.excess_cents !== null ? <> · {t("capital parado")} {formatMoney(n.excess_cents)}</> : null}
                </li>
              ))}
            </ul>
          </>
        ) : null}
      </section>

      <section className="card" aria-label={t("Cotações abertas")}>
        <h2>{t("Cotações abertas")}</h2>
        {overview.requests.length === 0 ? <p className="muted">{t("Nenhum pedido de cotação aberto.")}</p> : null}
        {overview.requests.map((r) => {
          const cmp = compare.get(r.id)!;
          return (
            <article key={r.id} aria-label={`${t("Cotação")} ${day.format(new Date(r.created_at))}`}>
              <h3>
                {t("Cotação")} · {day.format(new Date(r.created_at))} · {r.quotes} {t("cotações")}
              </h3>
              <ul>
                {r.items.map((i) => (
                  <li key={i.id}>{i.name} × {qty(i.qty)}</li>
                ))}
              </ul>
              {active.length > 0 ? (
                <form action={addQuote} className="stack">
                  {hidden}
                  <input type="hidden" name="request" value={r.id} />
                  <label>
                    {t("Fornecedor")}
                    <select name="supplier" required>
                      {active.map((s) => (
                        <option key={s.id} value={s.id}>{s.name}</option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {t("Prazo de entrega (dias)")}
                    <input name="lead" inputMode="numeric" defaultValue="0" />
                  </label>
                  {r.items.map((i) => (
                    <label key={i.id}>
                      {t("Preço unitário")} · {i.name}
                      <input name={`cost_${i.id}`} inputMode="decimal" />
                    </label>
                  ))}
                  <button type="submit">{t("Registrar cotação")}</button>
                </form>
              ) : (
                <p className="muted">{t("Cadastre um fornecedor para registrar cotações.")}</p>
              )}
              {cmp.items.some((i) => i.offers.length > 0) ? (
                <form action={awardRequest} className="stack" aria-label={t("Comparar e adjudicar")}>
                  {hidden}
                  <input type="hidden" name="request" value={r.id} />
                  {cmp.items.map((i) => (
                    <fieldset key={i.request_item_id}>
                      <legend>{i.name} × {qty(i.qty)}</legend>
                      {i.offers.map((o) => (
                        <label key={o.quote_id}>
                          <input type="radio" name={`choice_${i.request_item_id}`} value={o.quote_id} defaultChecked={o.best} />{" "}
                          {o.supplier_name} · {formatMoney(o.unit_cost_cents)} · {o.lead_time_days} {t("dias")}
                          {o.best ? <> · <strong>{t("menor preço")}</strong></> : null}
                        </label>
                      ))}
                    </fieldset>
                  ))}
                  {cmp.best_combination_cents !== null ? (
                    <p>
                      {t("Melhor combinação")}: <strong>{formatMoney(cmp.best_combination_cents)}</strong>
                      {cmp.savings_vs_worst_cents !== null && num(cmp.savings_vs_worst_cents) > 0 ? (
                        <> · {t("economia sobre a cotação mais cara")} {formatMoney(cmp.savings_vs_worst_cents)}</>
                      ) : null}
                    </p>
                  ) : null}
                  <button type="submit" disabled={!cmp.all_covered}>{t("Gerar pedidos")}</button>
                  {!cmp.all_covered ? <small>{t("Todo item precisa de ao menos uma cotação.")}</small> : null}
                </form>
              ) : null}
              <form action={cancelRequest}>
                {hidden}
                <input type="hidden" name="request" value={r.id} />
                <button type="submit">{t("Cancelar cotação")}</button>
              </form>
            </article>
          );
        })}
      </section>

      <section className="card" aria-label={t("Pedidos de compra")}>
        <h2>{t("Pedidos de compra")}</h2>
        <p className="muted">
          {t("Economia sobre o custo médio")}: <strong>{formatMoney(overview.savings_cents)}</strong>
          {" · "}
          {overview.threshold_cents === null ? t("Sem alçada de aprovação") : `${t("Alçada de aprovação")}: ${formatMoney(overview.threshold_cents)}`}
        </p>
        {overview.orders.length === 0 ? <p className="muted">{t("Nenhum pedido ainda.")}</p> : null}
        {overview.orders.map((o) => {
          const open = o.items.filter((i) => num(i.qty) > num(i.received_qty));
          const receivable = ["approved", "sent", "partial"].includes(o.status);
          return (
            <article key={o.id} aria-label={`${o.supplier_name} ${formatMoney(o.total_cents)}`}>
              <h3>
                {o.supplier_name} · {formatMoney(o.total_cents)} · {t(orderStatusLabel(o.status))}
              </h3>
              <ul>
                {o.items.map((i) => (
                  <li key={i.id}>
                    {i.name} · {qty(i.received_qty)}/{qty(i.qty)} · {formatMoney(i.unit_cost_cents)}
                  </li>
                ))}
              </ul>
              {o.status === "pending_approval" ? (
                o.created_by_me ? (
                  <p className="muted">{t("Acima da alçada: outra pessoa precisa aprovar.")}</p>
                ) : (
                  <form action={approveOrder}>
                    {hidden}
                    <input type="hidden" name="order" value={o.id} />
                    <button type="submit">{t("Aprovar pedido")}</button>
                  </form>
                )
              ) : null}
              {o.status === "approved" ? (
                <form action={sendOrder}>
                  {hidden}
                  <input type="hidden" name="order" value={o.id} />
                  <button type="submit">{t("Marcar como enviado")}</button>
                </form>
              ) : null}
              {receivable && open.length > 0 ? (
                <form action={receiveOrder} className="stack" aria-label={t("Receber mercadoria")}>
                  {hidden}
                  <input type="hidden" name="order" value={o.id} />
                  <input type="hidden" name="key" value={randomUUID()} />
                  {open.map((i) => (
                    <label key={i.id}>
                      {t("Chegou")} · {i.name} ({t("faltam")} {qty(num(i.qty) - num(i.received_qty))})
                      <input name={`qty_${i.id}`} inputMode="decimal" defaultValue={qty(num(i.qty) - num(i.received_qty))} />
                    </label>
                  ))}
                  <label>
                    {t("Data do recebimento")}
                    <input type="date" name="on" defaultValue={today} required />
                  </label>
                  <label>
                    {t("Número da nota")}
                    <input name="invoice" maxLength={60} />
                  </label>
                  <label>
                    {t("Valor da nota (R$)")}
                    <input name="invoice_total" inputMode="decimal" />
                  </label>
                  <button type="submit">{t("Receber no estoque")}</button>
                </form>
              ) : null}
              {["pending_approval", "approved", "sent", "partial"].includes(o.status) ? (
                <form action={closeOrder} className="stack">
                  {hidden}
                  <input type="hidden" name="order" value={o.id} />
                  <label>
                    {t("Motivo")}
                    <input name="reason" minLength={3} maxLength={200} required />
                  </label>
                  <button type="submit">{o.status === "partial" ? t("Encerrar o que falta") : t("Cancelar pedido")}</button>
                </form>
              ) : null}
            </article>
          );
        })}
        {active.length > 0 && overview.items.length > 0 ? (
          <form action={directOrder} className="stack" aria-label={t("Pedido direto")}>
            <h3>{t("Pedido direto")}</h3>
            {hidden}
            <input type="hidden" name="key" value={randomUUID()} />
            <label>
              {t("Fornecedor")}
              <select name="supplier" required>
                {active.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Produto")}
              <select name="item" required>
                {overview.items.map((i) => (
                  <option key={i.id} value={i.id}>{i.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Quantidade")}
              <input name="qty" inputMode="decimal" required />
            </label>
            <label>
              {t("Preço unitário")}
              <input name="cost" inputMode="decimal" required />
            </label>
            <button type="submit">{t("Criar pedido")}</button>
          </form>
        ) : null}
        <form action={savePurchaseSettings} className="stack" aria-label={t("Alçada de aprovação")}>
          <h3>{t("Alçada de aprovação")}</h3>
          {hidden}
          <label>
            {t("Pedidos acima de (R$) exigem outra pessoa para aprovar")}
            <input name="threshold" inputMode="decimal" defaultValue={overview.threshold_cents === null ? "" : (num(overview.threshold_cents) / 100).toFixed(2).replace(".", ",")} />
          </label>
          <button type="submit">{t("Salvar alçada")}</button>
        </form>
      </section>

      <section className="card" aria-label={t("Fornecedores")}>
        <h2>{t("Fornecedores")}</h2>
        {overview.suppliers.length === 0 ? <p className="muted">{t("Nenhum fornecedor cadastrado.")}</p> : null}
        <ul>
          {overview.suppliers.map((s) => (
            <li key={s.id}>
              <strong>{s.name}</strong> {s.active ? "" : `(${t("inativo")})`} · {t("prazo")} {s.lead_time_days} {t("dias")} · {t("pagamento em")} {s.payment_terms_days} {t("dias")}
              {s.prices.length > 0 ? (
                <ul>
                  {s.prices.map((p) => (
                    <li key={p.stock_item_id}>
                      {overview.items.find((i) => i.id === p.stock_item_id)?.name ?? t("Item")} · {formatMoney(p.unit_cost_cents)} · {t("mínimo")} {qty(p.min_order_qty)}
                    </li>
                  ))}
                </ul>
              ) : null}
            </li>
          ))}
        </ul>
        <form action={saveSupplier} className="stack" aria-label={t("Novo fornecedor")}>
          <h3>{t("Novo fornecedor")}</h3>
          {hidden}
          <label>
            {t("Nome")}
            <input name="name" minLength={2} maxLength={120} required />
          </label>
          <label>
            {t("Documento (CNPJ/CPF)")}
            <input name="document" maxLength={20} />
          </label>
          <label>
            {t("Contato")}
            <input name="contact" maxLength={200} />
          </label>
          <label>
            {t("Prazo de entrega (dias)")}
            <input name="lead" inputMode="numeric" defaultValue="7" />
          </label>
          <label>
            {t("Prazo de pagamento (dias)")}
            <input name="terms" inputMode="numeric" defaultValue="30" />
          </label>
          <button type="submit">{t("Salvar fornecedor")}</button>
        </form>
        {overview.suppliers.length > 0 && overview.items.length > 0 ? (
          <form action={saveSupplierPrice} className="stack" aria-label={t("Preço do fornecedor")}>
            <h3>{t("Preço do fornecedor")}</h3>
            {hidden}
            <label>
              {t("Fornecedor")}
              <select name="supplier" required>
                {overview.suppliers.map((s) => (
                  <option key={s.id} value={s.id}>{s.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Produto")}
              <select name="item" required>
                {overview.items.map((i) => (
                  <option key={i.id} value={i.id}>{i.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Preço unitário (R$)")}
              <input name="cost" inputMode="decimal" />
            </label>
            <label>
              {t("Pedido mínimo")}
              <input name="min_qty" inputMode="decimal" defaultValue="1" />
            </label>
            <button type="submit">{t("Salvar preço")}</button>
            <small>{t("Deixe o preço vazio para remover o vínculo.")}</small>
          </form>
        ) : null}
      </section>

      {overview.items.length > 0 ? (
        <section className="card" aria-label={t("Regras de estoque")}>
          <h2>{t("Regras de estoque")}</h2>
          <ul>
            {overview.items.map((i) => (
              <li key={i.id}>
                <strong>{i.name}</strong> · {t("saldo")} {qty(i.on_hand)} · {t("custo médio")} {formatMoney(i.avg_cost_cents)}
                <form action={saveStockRule} className="stack">
                  {hidden}
                  <input type="hidden" name="item" value={i.id} />
                  <label>
                    {t("Estoque mínimo")}
                    <input name="min" inputMode="decimal" defaultValue={qty(i.min_qty)} />
                  </label>
                  <label>
                    {t("Estoque máximo")}
                    <input name="max" inputMode="decimal" defaultValue={i.max_qty === null ? "" : qty(i.max_qty)} />
                  </label>
                  <button type="submit">{t("Salvar regra")}</button>
                </form>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <p className="muted">{t("Situação")}: {needs.map((n) => `${n.name} ${t(needStatusLabel(n.status))}`).join(" · ")}</p>
    </main>
  );
}
