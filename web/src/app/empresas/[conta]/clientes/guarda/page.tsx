import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { custody, memberNames, teamTerm } from "@/lib/data/customers";
import { customerNotice, personLabel } from "@/lib/customers";
import { TEAM_TERMS, TEAM_WORDS } from "@/lib/team-term";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { handOverOne, handOverPortfolio, setTeamTerm } from "../actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Guarda dos clientes · Bortys") };
}

export default async function CustodyPage({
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
  const [found, names, term] = await Promise.all([custody(account.id), memberNames(account.id), teamTerm(account.id)]);
  // quem não tem a guarda recebe a mesma resposta de uma página que não existe
  if (!found) notFound();
  const { orphans, loads, emails, active } = found;
  const words = TEAM_WORDS[term];
  const { aviso } = await searchParams;
  const message = customerNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const label = (id: string) => personLabel(id, names, emails, t("saiu"));
  const departed = [...new Set(orphans.flatMap((o) => o.former_membership_ids))];
  const targets = [...new Set([...loads.map((l) => l.membership_id), ...active])].filter((id) => !departed.includes(id));
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  const picker = (name: string, ids: string[]) => (
    <select name={name} required defaultValue="">
      <option value="" disabled>
        {t("Escolha")}
      </option>
      {ids.map((id) => (
        <option key={id} value={id}>
          {label(id)}
        </option>
      ))}
    </select>
  );
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/clientes`}>{t("Voltar aos clientes")}</Link>
      </p>
      <h1>{t("Guarda dos clientes")}</h1>
      <p className="muted">{account.name}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      <section className="card" aria-label={t(words.portfolio)}>
        <h2>{t(words.portfolio)}</h2>
        {loads.length === 0 ? (
          <p className="muted">{t("Nenhum cliente com responsável.")}</p>
        ) : (
          <ul>
            {loads.map((load) => (
              <li key={load.membership_id}>
                {label(load.membership_id)} <span className="muted">· {load.customers}</span>
              </li>
            ))}
          </ul>
        )}
      </section>
      <section className="card" aria-label={t(words.without)}>
        <h2>{t(words.without)}</h2>
        {orphans.length === 0 ? (
          <p className="muted">{t(words.nobody)}</p>
        ) : (
          <>
            <form action={handOverPortfolio} className="stack">
              {hidden}
              <p className="muted">{t("Entrega de uma vez os clientes sem responsável de quem saiu.")}</p>
              <label>
                {t("De quem saiu")}
                {picker("from", departed)}
              </label>
              <label>
                {t("Para")}
                {picker("to", targets)}
              </label>
              <label>
                {t("Motivo")}
                <input name="reason" required maxLength={500} autoComplete="off" />
              </label>
              <button type="submit">{t("Entregar a carteira")}</button>
            </form>
            <ul>
              {orphans.map((orphan) => (
                <li key={orphan.customer_id}>
                  <Link href={`/empresas/${account.id}/clientes/${orphan.customer_id}`}>{orphan.name}</Link>
                  <form action={handOverOne} className="stack">
                    {hidden}
                    <input type="hidden" name="customer" value={orphan.customer_id} />
                    <label>
                      {t("Para")}
                      {picker("to", targets)}
                    </label>
                    <label>
                      {t("Motivo")}
                      <input name="reason" required maxLength={500} autoComplete="off" />
                    </label>
                    <button type="submit">{t("Entregar")}</button>
                  </form>
                </li>
              ))}
            </ul>
          </>
        )}
      </section>
      <section className="card" aria-label={t("Como sua equipe é chamada")}>
        <h2>{t("Como sua equipe é chamada")}</h2>
        <p className="muted">{t("Só muda o nome nas telas; permissões e regras continuam as mesmas.")}</p>
        <form action={setTeamTerm} className="stack">
          {hidden}
          <label>
            {t("Chamar a equipe de")}
            <select name="term" defaultValue={term}>
              {TEAM_TERMS.map((option) => (
                <option key={option} value={option}>
                  {t(TEAM_WORDS[option].label)}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Salvar nome")}</button>
        </form>
      </section>
    </main>
  );
}
