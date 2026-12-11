import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { catalogItems } from "@/lib/data/operations";
import { isUuid } from "@/lib/invitations";
import { formatMoney, itemKindLabel, operationsNotice } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { createItem, setItemActive } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Catálogo · Bortys") };
}

export default async function CatalogPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const { aviso } = await searchParams;
  const items = await catalogItems(account.id);
  const message = operationsNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  return (
    <main>
      <h1>{t("Catálogo")}</h1>
      <p>
        <Link href={`/empresas/${account.id}/catalogo/receitas`}>{t("Receitas de serviço")}</Link> · <Link href={`/empresas/${account.id}/catalogo/campos`}>{t("Campos personalizados")}</Link> · <Link href={`/empresas/${account.id}/configuracao/atividade`}>{t("Modelo de atividade")}</Link> · <Link href={`/empresas/${account.id}/automacoes`}>{t("Automações")}</Link>
      </p>
      <p className="muted">{account.name}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {items.length === 0 ? (
        <p className="card">{t("Nenhum item no catálogo ainda.")}</p>
      ) : (
        <ul className="card">
          {items.map((item) => (
            <li key={item.id}>
              <strong>{item.name}</strong> · {t(itemKindLabel(item.kind))} · {formatMoney(item.price_cents)}
              {item.duration_min ? <> · {t("{count} min", { count: item.duration_min })}</> : null}
              {item.buffer_before || item.buffer_after ? (
                <> · {t("folga {before}/{after} min", { before: item.buffer_before, after: item.buffer_after })}</>
              ) : null}
              {item.active ? null : <> · {t("Inativo")}</>}
              {" · "}<Link href={`/empresas/${account.id}/catalogo/${item.id}/campos`}>{t("Campos do item")}</Link>
              <form action={setItemActive}>
                <input type="hidden" name="tenant" value={account.id} />
                <input type="hidden" name="id" value={item.id} />
                <input type="hidden" name="active" value={item.active ? "false" : "true"} />
                <button type="submit">{item.active ? t("Desativar") : t("Reativar")}</button>
              </form>
            </li>
          ))}
        </ul>
      )}
      <section className="card" aria-label={t("Novo item")}>
        <h2>{t("Novo item")}</h2>
        <form action={createItem} className="stack">
          <input type="hidden" name="tenant" value={account.id} />
          <label>
            {t("Nome do item")}
            <input name="name" required maxLength={200} />
          </label>
          <label>
            {t("Tipo")}
            <select name="kind" defaultValue="service">
              <option value="service">{t("Serviço")}</option>
              <option value="product">{t("Produto")}</option>
            </select>
          </label>
          <label>
            {t("Preço (R$)")}
            <input name="price" required inputMode="decimal" placeholder="0,00" />
          </label>
          <label>
            {t("Duração em minutos (serviço)")}
            <input name="duration" inputMode="numeric" />
          </label>
          <label>
            {t("Folga antes (min)")}
            <input name="before" inputMode="numeric" defaultValue="0" />
          </label>
          <label>
            {t("Folga depois (min)")}
            <input name="after" inputMode="numeric" defaultValue="0" />
          </label>
          <button type="submit">{t("Adicionar ao catálogo")}</button>
        </form>
      </section>
    </main>
  );
}
