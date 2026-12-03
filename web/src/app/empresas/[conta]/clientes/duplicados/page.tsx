import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { mergeCandidates } from "@/lib/data/customers";
import { customerNotice } from "@/lib/customers";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { mergeCustomers } from "../actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Possíveis duplicados · Bortys") };
}

export default async function DuplicatesPage({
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
  const pairs = await mergeCandidates(account.id);
  if (pairs === null) notFound();
  const { aviso } = await searchParams;
  const message = customerNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/clientes`}>{t("Voltar aos clientes")}</Link>
      </p>
      <h1>{t("Possíveis duplicados")}</h1>
      <p className="muted">
        {t("Mesmo e-mail, ou mesmo telefone com o mesmo nome. Unir não apaga nada: o cadastro repetido fica guardado e a ficha de quem permanece mostra o histórico dos dois. Dá para desfazer.")}
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {pairs.length === 0 ? (
        <p className="card">{t("Nenhum possível duplicado.")}</p>
      ) : (
        <ul className="card">
          {pairs.map((pair) => (
            <li key={`${pair.a_id}-${pair.b_id}`}>
              <Link href={`/empresas/${account.id}/clientes/${pair.a_id}`}>{pair.a_name}</Link> ·{" "}
              <Link href={`/empresas/${account.id}/clientes/${pair.b_id}`}>{pair.b_name}</Link>{" "}
              <span className="muted">· {pair.reason === "email" ? t("mesmo e-mail") : t("mesmo telefone e nome")}</span>
              {[
                { keep: pair.a_id, drop: pair.b_id, name: pair.a_name },
                { keep: pair.b_id, drop: pair.a_id, name: pair.b_name },
              ].map((way) => (
                <form action={mergeCustomers} key={way.keep}>
                  <input type="hidden" name="tenant" value={account.id} />
                  <input type="hidden" name="survivor" value={way.keep} />
                  <input type="hidden" name="duplicate" value={way.drop} />
                  <button type="submit">{t("Manter «{name}» e unir o outro", { name: way.name })}</button>
                </form>
              ))}
            </li>
          ))}
        </ul>
      )}
    </main>
  );
}
