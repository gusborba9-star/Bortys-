import type { Metadata } from "next";
import Link from "next/link";
import { randomUUID } from "node:crypto";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { catalogItems } from "@/lib/data/operations";
import { stockItems, stockMoves } from "@/lib/data/stock-finance";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { MOVE_KINDS, moveKindLabel, reasonLabel, stockNotice } from "@/lib/stock-finance";
import { addMove, createStockItem } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Estoque · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

export default async function StockPage({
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
  const message = stockNotice(one(query.aviso));
  if (!unit) {
    return (
      <main>
        <h1>{t("Estoque")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const [items, rows, moves] = await Promise.all([
    catalogItems(account.id),
    stockItems(account.id, unit.id),
    stockMoves(account.id, unit.id),
  ]);
  const name = new Map(items.map((i) => [i.id, i.name]));
  const byStock = new Map(rows.map((r) => [r.id, name.get(r.catalog_item_id) ?? t("Item")]));
  const tracked = new Set(rows.map((r) => r.catalog_item_id));
  const free = items.filter((i) => i.kind === "product" && i.active && !tracked.has(i.id));
  const when = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
  return (
    <main>
      <h1>{t("Estoque")}</h1>
      <p className="muted">
        {account.name} · {unit.name} · <Link href={`/empresas/${account.id}/estoque/compras?unidade=${unit.id}`}>{t("Compras")}</Link>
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
      {rows.length === 0 ? (
        <p className="card">{t("Nenhum produto com estoque nesta unidade ainda.")}</p>
      ) : (
        <ul className="card">
          {rows.map((r) => (
            <li key={r.id}>
              <strong>{byStock.get(r.id)}</strong> · {t("saldo")} {Number(r.on_hand)}
            </li>
          ))}
        </ul>
      )}
      {free.length > 0 ? (
        <section className="card" aria-label={t("Controlar estoque de um produto")}>
          <h2>{t("Controlar estoque de um produto")}</h2>
          <form action={createStockItem} className="stack">
            <input type="hidden" name="tenant" value={account.id} />
            <input type="hidden" name="unit" value={unit.id} />
            <label>
              {t("Produto")}
              <select name="item" required>
                {free.map((i) => (
                  <option key={i.id} value={i.id}>{i.name}</option>
                ))}
              </select>
            </label>
            <button type="submit">{t("Começar a controlar")}</button>
          </form>
        </section>
      ) : null}
      {rows.length > 0 ? (
        <section className="card" aria-label={t("Registrar movimento")}>
          <h2>{t("Registrar movimento")}</h2>
          <form action={addMove} className="stack">
            <input type="hidden" name="tenant" value={account.id} />
            <input type="hidden" name="unit" value={unit.id} />
            <input type="hidden" name="key" value={randomUUID()} />
            <label>
              {t("Produto")}
              <select name="stock" required>
                {rows.map((r) => (
                  <option key={r.id} value={r.id}>{byStock.get(r.id)}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Tipo de movimento")}
              <select name="kind" defaultValue="receipt">
                {MOVE_KINDS.map((k) => (
                  <option key={k} value={k}>{t(moveKindLabel(k))}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Quantidade")}
              <input name="quantity" inputMode="decimal" required />
            </label>
            <button type="submit">{t("Registrar")}</button>
          </form>
        </section>
      ) : null}
      <section className="card" aria-label={t("Últimos movimentos")}>
        <h2>{t("Últimos movimentos")}</h2>
        {moves.length === 0 ? (
          <p className="muted">{t("Nenhum movimento ainda.")}</p>
        ) : (
          <ul>
            {moves.map((m) => (
              <li key={m.id}>
                {when.format(new Date(m.created_at))} · {byStock.get(m.stock_item_id) ?? t("Item")} ·{" "}
                {Number(m.delta) > 0 ? "+" : ""}{Number(m.delta)} · {t(reasonLabel(m.reason))}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
