import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireStaff } from "@/lib/auth/staff";
import { company, staffTenantModules } from "@/lib/data/modules";
import { isUuid } from "@/lib/invitations";
import { accountStatusLabel } from "@/lib/labels";
import { entitlementLabel, rolloutLabel, staffNotice, staffStateLabel, today, type ModuleRow } from "@/lib/modules";
import { Reason } from "../../reason";
import { setEntitlement, setForCompany, setPilot } from "./actions";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Conta · Painel da Bortys") };
}

async function Controls({ tenant, row }: { tenant: string; row: ModuleRow }) {
  const t = await getT();
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="module" value={row.module_key} />
    </>
  );
  return (
    <>
      <details>
        <summary className="neutral">{t("Direito de uso")}</summary>
        <form action={setEntitlement} className="stack">
          {hidden}
          <fieldset>
            <legend>{t("Vigência")}</legend>
            <label className="check">
              <input type="radio" name="term" value="open" required />
              {t("Sem término")}
            </label>
            <label className="check">
              <input type="radio" name="term" value="until" />
              {t("Até o fim do dia informado")}
            </label>
            <label className="check">
              <input type="radio" name="term" value="end" />
              {t("Encerrar agora")}
            </label>
          </fieldset>
          <label>
            {t("Último dia (horário de Brasília)")}
            <input type="date" name="until" min={today()} max="2100-12-31" />
          </label>
          <Reason />
          <button type="submit">{t("Salvar direito")}</button>
        </form>
      </details>
      {row.rollout === "allowlist" || row.allowlisted ? (
        <details>
          <summary className="neutral">{t("Piloto")}</summary>
          <form action={setPilot} className="stack">
            {hidden}
            <input type="hidden" name="allowed" value={String(!row.allowlisted)} />
            <Reason />
            <button type="submit">{row.allowlisted ? t("Retirar do piloto") : t("Incluir no piloto")}</button>
          </form>
        </details>
      ) : null}
      {row.enabled || row.state === "disabled" ? (
        <details>
          <summary className={row.enabled ? undefined : "neutral"}>
            {row.enabled ? t("Desligar pela empresa") : t("Ligar pela empresa")}
          </summary>
          <p>{t("Use apenas a pedido da empresa ou para protegê-la. Ela vê a situação no painel dela.")}</p>
          <form action={setForCompany} className="stack">
            {hidden}
            <input type="hidden" name="enabled" value={String(!row.enabled)} />
            <Reason />
            <button type="submit">{row.enabled ? t("Confirmar desligamento") : t("Confirmar ativação")}</button>
          </form>
        </details>
      ) : null}
    </>
  );
}

export default async function CompanyModulesPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  const role = await requireStaff();
  const t = await getT();
  const { conta } = await params;
  const account = isUuid(conta) ? await company(conta) : null;
  if (!account) notFound();
  const modules = await staffTenantModules(account.id);
  const message = staffNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href="/plataforma" prefetch={false}>
          {t("Voltar ao painel")}
        </Link>
      </p>
      <h1>{account.name}</h1>
      <p className="muted">
        {account.slug} · {t(accountStatusLabel(account.status))}
      </p>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      {role === "support" ? <p className="card">{t("O suporte consulta; não altera.")}</p> : null}
      {modules.map((row) => (
        <section key={row.module_key} className="card" aria-label={t.system(row.name)}>
          <h2>{t.system(row.name)}</h2>
          <p>{t(staffStateLabel(row.state))}</p>
          <p className="muted">
            {t("{entitlement}. Oferta: {rollout}.", {
              entitlement: entitlementLabel(t, row),
              rollout: t(rolloutLabel(row.rollout ?? "none")),
            })}
            {row.allowlisted ? ` ${t("Empresa no piloto.")}` : ""}
          </p>
          {row.waiting_on.length > 0 ? (
            <p className="muted">
              {t("Depende de: {modules}.", { modules: row.waiting_on.map((name) => t.system(name)).join(", ") })}
            </p>
          ) : null}
          {row.required_by.length > 0 ? (
            <p className="muted">
              {t("Dependem dele: {modules}.", { modules: row.required_by.map((name) => t.system(name)).join(", ") })}
            </p>
          ) : null}
          {role === "support" ? null : <Controls tenant={account.id} row={row} />}
        </section>
      ))}
    </main>
  );
}
