import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customerNames, pickableCustomers } from "@/lib/data/operations";
import { serviceRequests } from "@/lib/data/sales";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { REQUEST_STEPS, requestStatusLabel, salesNotice } from "@/lib/sales";
import { convertRequest, createRequest, moveRequest } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Solicitações · Bortys") };
}

export default async function RequestsPage({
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
  const [rows, people] = await Promise.all([serviceRequests(account.id), pickableCustomers(account.id)]);
  const names = await customerNames(account.id, rows.map((r) => r.customer_id));
  const unitName = (id: string) => account.units.find((u) => u.id === id)?.name ?? "";
  const message = salesNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  return (
    <main>
      <h1>{t("Solicitações")}</h1>
      <p className="muted">{account.name}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {rows.length === 0 ? (
        <p className="card">{t("Nenhuma solicitação ainda.")}</p>
      ) : (
        <ul className="card">
          {rows.map((r) => (
            <li key={r.id}>
              <strong>{names.get(r.customer_id) ?? t("Cliente")}</strong> · {unitName(r.unit_id)} ·{" "}
              {t(requestStatusLabel(r.status))}
              <br />
              <span className="muted">{r.summary}</span>
              {(REQUEST_STEPS[r.status] ?? []).map((step) => (
                <form key={step.to} action={step.to === "converted" ? convertRequest : moveRequest} style={{ display: "inline" }}>
                  <input type="hidden" name="tenant" value={account.id} />
                  <input type="hidden" name="id" value={r.id} />
                  <input type="hidden" name="to" value={step.to} />
                  <input type="hidden" name="unit" value={r.unit_id} />
                  <input type="hidden" name="customer" value={r.customer_id} />
                  <button type="submit">{t(step.label)}</button>
                </form>
              ))}
            </li>
          ))}
        </ul>
      )}
      <section className="card" aria-label={t("Nova solicitação")}>
        <h2>{t("Nova solicitação")}</h2>
        {account.units.length === 0 || people.length === 0 ? (
          <p className="muted">{t("É preciso ter uma unidade e um cliente ativo.")}</p>
        ) : (
          <form action={createRequest} className="stack">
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
            <label>
              {t("O que o cliente pediu")}
              <textarea name="summary" required maxLength={2000} />
            </label>
            <button type="submit">{t("Registrar solicitação")}</button>
          </form>
        )}
      </section>
    </main>
  );
}
