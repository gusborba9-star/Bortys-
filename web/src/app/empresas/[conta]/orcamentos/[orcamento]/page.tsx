import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { catalogItems, customerNames } from "@/lib/data/operations";
import { closingOf, closingResult, closingSettings } from "@/lib/data/closing";
import { quote } from "@/lib/data/sales";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { closingNotice } from "@/lib/closing";
import { QUOTE_STEPS, quoteStatusLabel, salesNotice } from "@/lib/sales";
import { createOrder } from "../../ordens/actions";
import { addLine, moveQuote, removeLine, sendQuote } from "../actions";
import { ClosingSection } from "./closing-section";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Orçamento · Bortys") };
}

export default async function QuotePage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; orcamento: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, orcamento } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account || !isUuid(orcamento)) notFound();
  const found = await quote(account.id, orcamento);
  if (!found) notFound();
  const { quote: q, lines, order } = found;
  const { aviso } = await searchParams;
  const code = Array.isArray(aviso) ? aviso[0] : aviso;
  const message = salesNotice(code) ?? closingNotice(code);
  const [names, items, closing, settings, result] = await Promise.all([
    customerNames(account.id, [q.customer_id]),
    catalogItems(account.id),
    q.status === "draft" ? null : closingOf(account.id, q.unit_id, q.id),
    q.status === "draft" ? null : closingSettings(account.id),
    q.status === "approved" ? closingResult(account.id, q.unit_id, q.id) : null,
  ]);
  const when = new Intl.DateTimeFormat("pt-BR", { dateStyle: "short", timeStyle: "short" });
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="id" value={q.id} />
    </>
  );
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/orcamentos`}>{t("Voltar aos orçamentos")}</Link>
      </p>
      <h1>{t("Orçamento")}</h1>
      <p className="muted">
        {names.get(q.customer_id) ?? t("Cliente")} · {t(quoteStatusLabel(q.status))}
        {q.valid_until ? ` · ${t("válido até")} ${when.format(new Date(q.valid_until))}` : ""}
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      <section className="card" aria-label={t("Linhas")}>
        <h2>{t("Linhas")}</h2>
        {lines.length === 0 ? (
          <p className="muted">{t("Nenhuma linha ainda.")}</p>
        ) : (
          <ul>
            {lines.map((l) => (
              <li key={l.id}>
                {l.description} · {Number(l.quantity)} × {formatMoney(l.unit_price_cents)} ={" "}
                {formatMoney(Math.round(Number(l.quantity) * Number(l.unit_price_cents)))}
                {q.status === "draft" ? (
                  <form action={removeLine} className="inline">
                    <input type="hidden" name="tenant" value={account.id} />
                    <input type="hidden" name="quote" value={q.id} />
                    <input type="hidden" name="line" value={l.id} />
                    <button type="submit">{t("Remover linha")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        )}
        <p>
          <strong>{t("Total")}: {formatMoney(q.total_cents)}</strong>
        </p>
      </section>
      {q.status === "draft" ? (
        <>
          <section className="card" aria-label={t("Nova linha")}>
            <h2>{t("Nova linha")}</h2>
            <form action={addLine} className="stack">
              <input type="hidden" name="tenant" value={account.id} />
              <input type="hidden" name="unit" value={q.unit_id} />
              <input type="hidden" name="quote" value={q.id} />
              <label>
                {t("Item do catálogo")}
                <select name="item" defaultValue="">
                  <option value="">{t("Linha avulsa (descreva abaixo)")}</option>
                  {items.filter((i) => i.active).map((i) => (
                    <option key={i.id} value={i.id}>{`${i.name} (${formatMoney(i.price_cents)})`}</option>
                  ))}
                </select>
              </label>
              <label>
                {t("Descrição da linha avulsa")}
                <input name="description" maxLength={500} />
              </label>
              <label>
                {t("Valor da linha avulsa (R$)")}
                <input name="price" inputMode="decimal" placeholder="0,00" />
              </label>
              <label>
                {t("Quantidade")}
                <input name="quantity" inputMode="decimal" defaultValue="1" required />
              </label>
              <button type="submit">{t("Incluir linha")}</button>
            </form>
          </section>
          <section className="card" aria-label={t("Enviar ao cliente")}>
            <h2>{t("Enviar ao cliente")}</h2>
            <form action={sendQuote} className="stack">
              {hidden}
              <label>
                {t("Validade em dias")}
                <input name="days" inputMode="numeric" defaultValue="7" required />
              </label>
              <button type="submit">{t("Marcar como enviado")}</button>
            </form>
          </section>
        </>
      ) : null}
      <section className="card" aria-label={t("Andamento")}>
        <h2>{t("Andamento")}</h2>
        {(QUOTE_STEPS[q.status] ?? []).map((step) => (
          <form key={step.to} action={moveQuote} className="inline">
            {hidden}
            <input type="hidden" name="to" value={step.to} />
            <button type="submit">{t(step.label)}</button>
          </form>
        ))}
        {q.status === "approved" ? (
          order ? (
            <p>
              <Link href={`/empresas/${account.id}/ordens`}>{t("Ver a ordem de serviço")}</Link>
            </p>
          ) : (
            <form action={createOrder}>
              <input type="hidden" name="tenant" value={account.id} />
              <input type="hidden" name="unit" value={q.unit_id} />
              <input type="hidden" name="customer" value={q.customer_id} />
              <input type="hidden" name="quote" value={q.id} />
              <button type="submit">{t("Gerar ordem de serviço")}</button>
            </form>
          )
        ) : null}
      </section>
      {closing ? (
        <ClosingSection
          t={t}
          tenant={account.id}
          unit={q.unit_id}
          quote={q.id}
          company={account.name}
          quoteStatus={q.status}
          status={closing.status}
          links={closing.links}
          timeline={closing.timeline}
          terms={settings?.terms ?? []}
          linkDays={settings?.policy.link_days ?? 7}
          canApprove={settings?.can_edit ?? false}
          canCharge={settings?.can_edit ?? false}
          result={result}
        />
      ) : null}
      <p>
        <Link href={`/empresas/${account.id}/orcamentos/fechamentos`}>{t("Ver o quadro de fechamentos")}</Link>
      </p>
    </main>
  );
}
