import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { accessLog, customer as readCustomer, recordView } from "@/lib/data/customers";
import {
  ASSET_KINDS,
  CHANNELS,
  PURPOSES,
  assetKindLabel,
  channelLabel,
  customerNotice,
  customerStatusLabel,
  purposeLabel,
} from "@/lib/customers";
import { personLabel } from "@/lib/customers";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { addAsset, editCustomer, recordConsent, setCustomerStatus } from "../actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Cliente · Bortys") };
}

export default async function CustomerPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; cliente: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, cliente } = await params;
  const t = await getT();
  const account = isUuid(conta) && isUuid(cliente) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const found = await readCustomer(account.id, cliente);
  // cliente alheio, fora da carteira e inexistente respondem igual
  if (!found) notFound();
  await recordView(account.id, cliente);
  const log = await accessLog(account.id, cliente);
  const { customer, assets, consents } = found;
  const { aviso } = await searchParams;
  const message = customerNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="customer" value={customer.id} />
    </>
  );
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/clientes`}>{t("Voltar aos clientes")}</Link>
      </p>
      <h1>{customer.name}</h1>
      <p className="muted">{t(customerStatusLabel(customer.status))}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      <section className="card" aria-label={t("Dados do cliente")}>
        <h2>{t("Dados do cliente")}</h2>
        <form action={editCustomer} className="stack">
          {hidden}
          <label>
            {t("Nome")}
            <input name="name" required maxLength={200} defaultValue={customer.name} />
          </label>
          <label>
            {t("Telefone")}
            <input name="phone" type="tel" maxLength={40} defaultValue={customer.phone ?? ""} />
          </label>
          <label>
            {t("E-mail")}
            <input name="email" type="email" maxLength={254} defaultValue={customer.email ?? ""} />
          </label>
          <button type="submit">{t("Salvar")}</button>
        </form>
        {customer.status === "closed" ? null : (
          <form action={setCustomerStatus}>
            {hidden}
            <input type="hidden" name="status" value={customer.status === "active" ? "inactive" : "active"} />
            <button type="submit">{customer.status === "active" ? t("Inativar") : t("Reativar")}</button>
          </form>
        )}
      </section>
      <section className="card" aria-label={t("Itens atendidos")}>
        <h2>{t("Itens atendidos")}</h2>
        {assets.length === 0 ? (
          <p className="muted">{t("Nenhum item cadastrado.")}</p>
        ) : (
          <ul>
            {assets.map((asset) => (
              <li key={asset.id}>
                {asset.label} <span className="muted">· {t(assetKindLabel(asset.kind))}</span>
              </li>
            ))}
          </ul>
        )}
        <form action={addAsset} className="stack">
          {hidden}
          <label>
            {t("Tipo")}
            <select name="kind" defaultValue="animal">
              {ASSET_KINDS.map((kind) => (
                <option key={kind} value={kind}>
                  {t(assetKindLabel(kind))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Nome ou descrição")}
            <input name="label" required maxLength={200} autoComplete="off" />
          </label>
          <button type="submit">{t("Adicionar item")}</button>
        </form>
      </section>
      <section className="card" aria-label={t("Consentimento por canal")}>
        <h2>{t("Consentimento por canal")}</h2>
        <p className="muted">{t("Cada canal e cada finalidade valem sozinhos. O histórico não é apagado.")}</p>
        {consents.length === 0 ? (
          <p className="muted">{t("Nenhum registro de consentimento.")}</p>
        ) : (
          <ul>
            {consents.map((consent) => (
              <li key={consent.id}>
                {t(purposeLabel(consent.purpose))} · {t(channelLabel(consent.channel))}:{" "}
                <strong>{consent.granted ? t("autorizou") : t("não autorizou")}</strong>{" "}
                <span className="muted">· {formatDate(t.locale, consent.recorded_at)}</span>
              </li>
            ))}
          </ul>
        )}
        <form action={recordConsent} className="stack">
          {hidden}
          <label>
            {t("Finalidade")}
            <select name="purpose" defaultValue="service_updates">
              {PURPOSES.map((purpose) => (
                <option key={purpose} value={purpose}>
                  {t(purposeLabel(purpose))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Canal")}
            <select name="channel" defaultValue="email">
              {CHANNELS.map((channel) => (
                <option key={channel} value={channel}>
                  {t(channelLabel(channel))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Resposta do cliente")}
            <select name="granted" defaultValue="true">
              <option value="true">{t("Autorizou")}</option>
              <option value="false">{t("Não autorizou")}</option>
            </select>
          </label>
          <button type="submit">{t("Registrar")}</button>
        </form>
      </section>
      {log ? (
        <section className="card" aria-label={t("Quem consultou")}>
          <h2>{t("Quem consultou")}</h2>
          <p className="muted">{t("Cada consulta fica registrada e não pode ser alterada nem apagada.")}</p>
          {log.length === 0 ? (
            <p className="muted">{t("Nenhuma consulta registrada.")}</p>
          ) : (
            <ul>
              {log.map((entry, i) => (
                <li key={`${entry.at}-${i}`}>
                  {personLabel(entry.membership_id ?? entry.user_id, new Map())}{" "}
                  <span className="muted">· {formatDate(t.locale, entry.at)}</span>
                  {entry.custody ? <strong> · {t("pela guarda")}</strong> : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
    </main>
  );
}
