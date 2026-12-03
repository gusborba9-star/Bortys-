import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { customers, entities, importHistory, mergeCandidates, myName } from "@/lib/data/customers";
import { customerNotice, customerStatusLabel, searchTerm } from "@/lib/customers";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { createCustomer, setMyName } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Clientes · Bortys") };
}

export default async function CustomersPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ q?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const { q, aviso } = await searchParams;
  const term = searchTerm(Array.isArray(q) ? q[0] : q);
  const [{ rows, more }, legal, name, imports, pairs] = await Promise.all([
    customers(account.id, term),
    entities(account.id),
    myName(account.id),
    importHistory(account.id),
    mergeCandidates(account.id),
  ]);
  const message = customerNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Clientes")}</h1>
      <p className="muted">{account.name}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {pairs && pairs.length > 0 ? (
        <p className="card">
          <Link href={`/empresas/${account.id}/clientes/duplicados`}>{t("Possíveis duplicados: {count}", { count: pairs.length })}</Link>
        </p>
      ) : null}
      <form method="get" className="stack" role="search">
        <label>
          {t("Buscar por nome, e-mail ou telefone")}
          <input type="search" name="q" defaultValue={term} maxLength={60} />
        </label>
        <button type="submit">{t("Buscar")}</button>
      </form>
      {rows.length === 0 ? (
        <p className="card">{term ? t("Nenhum cliente encontrado.") : t("Nenhum cliente ainda.")}</p>
      ) : (
        <ul className="card">
          {rows.map((row) => (
            <li key={row.id}>
              <Link href={`/empresas/${account.id}/clientes/${row.id}`} prefetch={false}>
                {row.name}
              </Link>{" "}
              <span className="muted">
                {[row.phone, row.email].filter(Boolean).join(" · ")}
                {row.status !== "active" ? ` · ${t(customerStatusLabel(row.status))}` : ""}
              </span>
            </li>
          ))}
        </ul>
      )}
      {more ? <p className="muted">{t("Mostrando os primeiros 100. Refine a busca.")}</p> : null}
      {imports ? (
        <p>
          <Link href={`/empresas/${account.id}/clientes/importar`}>{t("Importar planilha")}</Link>
        </p>
      ) : null}
      <section className="card" aria-label={t("Novo cliente")}>
        <h2>{t("Novo cliente")}</h2>
        {legal.length === 0 ? (
          <p className="muted">{t("Nenhuma empresa cadastrada para receber clientes.")}</p>
        ) : (
          <form action={createCustomer} className="stack">
            <input type="hidden" name="tenant" value={account.id} />
            <label>
              {t("Nome")}
              <input name="name" required maxLength={200} autoComplete="off" />
            </label>
            <label>
              {t("Telefone")}
              <input name="phone" type="tel" maxLength={40} autoComplete="off" />
            </label>
            <label>
              {t("E-mail")}
              <input name="email" type="email" maxLength={254} autoComplete="off" />
            </label>
            <label>
              {t("Empresa")}
              <select name="entity" required defaultValue={legal.length === 1 ? legal[0]!.id : ""}>
                {legal.length > 1 ? <option value="" disabled /> : null}
                {legal.map((entity) => (
                  <option key={entity.id} value={entity.id}>
                    {entity.name}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit">{t("Cadastrar")}</button>
          </form>
        )}
      </section>
      <section className="card" aria-label={t("Seu nome na equipe")}>
        <h2>{t("Seu nome na equipe")}</h2>
        <p className="muted">{t("É o nome que aparece nas carteiras e nos registros, mesmo depois que você sair.")}</p>
        <form action={setMyName} className="stack">
          <input type="hidden" name="tenant" value={account.id} />
          <label>
            {t("Nome")}
            <input name="name" required maxLength={120} defaultValue={name} autoComplete="name" />
          </label>
          <button type="submit">{t("Salvar")}</button>
        </form>
      </section>
    </main>
  );
}
