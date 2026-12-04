import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { INDICATOR_LABEL, INDICATOR_ORDER, INDICATOR_WINDOWS, readWindow } from "@/lib/channel";
import { myAccounts } from "@/lib/data/access";
import { channelCapacity, channelIndicators } from "@/lib/data/channel";
import { memberNames } from "@/lib/data/customers";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Indicadores do canal · Bortys") };
}

export default async function IndicatorsPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ dias?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const days = readWindow((await searchParams).dias);
  const [indicators, capacity, names] = await Promise.all([channelIndicators(account.id, days), channelCapacity(account.id), memberNames(account.id)]);
  if (indicators === null) notFound();
  const who = (id: string) => names.get(id)?.name ?? t("Equipe");
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/canal`}>{t("Voltar ao canal")}</Link>
      </p>
      <h1>{t("Indicadores do canal")}</h1>
      <p className="muted">
        {account.name} · {t("dos clientes que você enxerga, nos últimos {days} dias", { days })}
      </p>
      <p>
        {INDICATOR_WINDOWS.map((window) => (
          <span key={window}>
            {window === days ? (
              <strong>{t("{days} dias", { days: window })}</strong>
            ) : (
              <Link href={`/empresas/${account.id}/canal/indicadores?dias=${window}`}>{t("{days} dias", { days: window })}</Link>
            )}{" "}
          </span>
        ))}
      </p>
      <p className="muted">
        {t("O prazo usado é o vigente da empresa. Os números mostram o que ficou sem resposta ou sem retorno, não avaliam o trabalho de uma pessoa.")}
      </p>
      <table>
        <tbody>
          {INDICATOR_ORDER.map((key) => (
            <tr key={key}>
              <th scope="row">{t(INDICATOR_LABEL[key]!)}</th>
              <td>{indicators.get(key) ?? 0}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {capacity === null ? null : (
        <section className="card" aria-label={t("Carga da equipe")}>
          <h2>{t("Carga da equipe")}</h2>
          <p className="muted">{t("Tarefas abertas por pessoa, para distribuir o trabalho. Não é ranking.")}</p>
          {capacity.length === 0 ? (
            <p className="muted">{t("Nenhuma tarefa aberta.")}</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th scope="col">{t("Pessoa")}</th>
                  <th scope="col">{t("Abertas")}</th>
                  <th scope="col">{t("Atrasadas")}</th>
                  <th scope="col">{t("Vindas do canal")}</th>
                </tr>
              </thead>
              <tbody>
                {capacity.map((row) => (
                  <tr key={row.cap_member}>
                    <th scope="row">{who(row.cap_member)}</th>
                    <td>{row.cap_open}</td>
                    <td>{row.cap_overdue}</td>
                    <td>{row.cap_waiting}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      )}
    </main>
  );
}
