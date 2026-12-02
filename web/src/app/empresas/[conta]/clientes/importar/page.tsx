import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { entities, importHistory } from "@/lib/data/customers";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { Importer } from "./importer";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Importar clientes · Bortys") };
}

export default async function ImportPage({ params }: { params: Promise<{ conta: string }> }) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const history = await importHistory(account.id);
  // quem não pode importar recebe a mesma resposta de uma página que não existe
  if (!history) notFound();
  const legal = await entities(account.id);
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/clientes`}>{t("Voltar aos clientes")}</Link>
      </p>
      <h1>{t("Importar clientes")}</h1>
      <p className="muted">{account.name}</p>
      {legal.length === 0 ? (
        <p className="card">{t("Nenhuma empresa cadastrada para receber clientes.")}</p>
      ) : (
        <Importer tenant={account.id} entities={legal} />
      )}
      <section className="card" aria-label={t("Importações anteriores")}>
        <h2>{t("Importações anteriores")}</h2>
        {history.length === 0 ? (
          <p className="muted">{t("Nenhuma importação ainda.")}</p>
        ) : (
          <ul>
            {history.map((item) => (
              <li key={item.id}>
                {item.source_name} <span className="muted">· {formatDate(t.locale, item.at)}</span>{" "}
                {item.undone_at
                  ? t("desfeita")
                  : t("{created} cadastrados, {skipped} de fora", { created: item.created, skipped: item.rows_skipped })}
              </li>
            ))}
          </ul>
        )}
      </section>
    </main>
  );
}
