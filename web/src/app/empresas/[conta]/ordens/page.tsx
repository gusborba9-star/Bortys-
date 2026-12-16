import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customerNames, pickableCustomers } from "@/lib/data/operations";
import { orders } from "@/lib/data/sales";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { ORDER_STEPS, orderStatusLabel, salesNotice } from "@/lib/sales";
import { LinkMaker } from "../links/link-maker";
import { createOrder, moveOrder } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Ordens de serviço · Bortys") };
}

export default async function OrdersPage({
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
  const [rows, people] = await Promise.all([orders(account.id), pickableCustomers(account.id)]);
  const names = await customerNames(account.id, rows.map((r) => r.customer_id));
  const unitName = (id: string) => account.units.find((u) => u.id === id)?.name ?? "";
  const message = salesNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  return (
    <main>
      <h1>{t("Ordens de serviço")}</h1>
      <p className="muted">{account.name}</p>
      <p><Link href={`/empresas/${account.id}/links`}>{t("Links e documentos")}</Link></p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {rows.length === 0 ? (
        <p className="card">{t("Nenhuma ordem de serviço ainda.")}</p>
      ) : (
        <ul className="card">
          {rows.map((r) => (
            <li key={r.id}>
              <strong>{names.get(r.customer_id) ?? t("Cliente")}</strong> · {unitName(r.unit_id)} ·{" "}
              {t(orderStatusLabel(r.status))}
              {r.quote_id ? (
                <>
                  {" "}
                  · <Link href={`/empresas/${account.id}/orcamentos/${r.quote_id}`} prefetch={false}>{t("Ver orçamento")}</Link>
                </>
              ) : null}
              {" "}
              · <Link href={`/empresas/${account.id}/ordens/${r.id}`} prefetch={false}>{t("Materiais e margem")}</Link>
              · <Link href={`/empresas/${account.id}/ordens/${r.id}/canal`} prefetch={false}>{t("Canal com o cliente")}</Link>
              {(ORDER_STEPS[r.status] ?? []).map((step) => (
                <form key={step.to} action={moveOrder} className="inline">
                  <input type="hidden" name="tenant" value={account.id} />
                  <input type="hidden" name="id" value={r.id} />
                  <input type="hidden" name="to" value={step.to} />
                  <button type="submit">{t(step.label)}</button>
                </form>
              ))}
              {r.status !== "cancelled" ? (
                <details>
                  <summary>{t("Link de acompanhamento para o cliente")}</summary>
                  <LinkMaker tenant={account.id} unit={r.unit_id} subject={r.id} kind="order_tracking" company={account.name} days={30} customer={r.customer_id} />
                </details>
              ) : null}
            </li>
          ))}
        </ul>
      )}
      <section className="card" aria-label={t("Nova ordem de serviço")}>
        <h2>{t("Nova ordem de serviço")}</h2>
        {account.units.length === 0 || people.length === 0 ? (
          <p className="muted">{t("É preciso ter uma unidade e um cliente ativo.")}</p>
        ) : (
          <form action={createOrder} className="stack">
            <input type="hidden" name="tenant" value={account.id} />
            <label>
              {t("Unidade")}
              <select name="unit" required>
                {account.units.map((u) => (
                  <option key={u.id} value={u.id}>{u.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Cliente")}
              <select name="customer" required>
                {people.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </label>
            <button type="submit">{t("Abrir ordem de serviço")}</button>
          </form>
        )}
      </section>
    </main>
  );
}
