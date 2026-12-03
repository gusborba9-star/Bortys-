import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { team, type Person } from "@/lib/data/team";
import { ACCESS_DAYS, formatDate, isUuid, notice } from "@/lib/invitations";
import { memberStatusLabel } from "@/lib/labels";
import { changeAccess, changeDeadline, giveRole, takeRole } from "./actions";
import { AccountantForm, InviteForm } from "./invite-form";
import { roleName } from "@/lib/roles";
import { getT } from "@/lib/preferences.server";
import type { T } from "@/lib/i18n/translate";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Acessos · Bortys") };
}

function Change({ tenant, member, status, label }: { tenant: string; member: string; status: string; label: string }) {
  return (
    <form action={changeAccess}>
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="member" value={member} />
      <input type="hidden" name="status" value={status} />
      <button type="submit">{label}</button>
    </form>
  );
}

/** Revogar não tem volta sem novo convite: pede um segundo toque, com ou sem JavaScript. */
async function Remove({ tenant, member, label }: { tenant: string; member: string; label: string }) {
  const t = await getT();
  return (
    <details>
      <summary>{label}</summary>
      <Change
        tenant={tenant}
        member={member}
        status="revoked"
        label={t("Confirmar: {action}", { action: label.toLowerCase() })}
      />
    </details>
  );
}

async function Controls({ tenant, person }: { tenant: string; person: Person }) {
  const t = await getT();
  if (person.self) return <p className="muted">{t("É você. Outra pessoa com poder para isso muda o seu acesso.")}</p>;
  if (person.status === "invited") return <Remove tenant={tenant} member={person.id} label={t("Cancelar convite")} />;
  return (
    <div className="actions">
      {person.status === "active" ? (
        <Change tenant={tenant} member={person.id} status="suspended" label={t("Suspender")} />
      ) : (
        <Change tenant={tenant} member={person.id} status="active" label={t("Reativar")} />
      )}
      <Remove tenant={tenant} member={person.id} label={t("Revogar acesso")} />
    </div>
  );
}

type Option = { id: string; name: string };

/** Prazo de acesso de quem já entrou: dar, trocar ou tirar. */
async function Deadline({ tenant, person }: { tenant: string; person: Person }) {
  const t = await getT();
  return (
    <details>
      <summary className="neutral">{t("Prazo de acesso")}</summary>
      <form action={changeDeadline} className="stack">
        <input type="hidden" name="tenant" value={tenant} />
        <input type="hidden" name="member" value={person.id} />
        <label>
          {t("Acesso vale por")}
          <select name="acesso" defaultValue="">
            <option value="">{t("Sem prazo")}</option>
            {ACCESS_DAYS.map((days) => (
              <option key={days} value={days}>
                {t("{count} dias", { count: days })}
              </option>
            ))}
          </select>
        </label>
        <button type="submit">{t("Salvar prazo")}</button>
      </form>
    </details>
  );
}

/** `null` vale em todas as unidades; nome vazio é uma unidade que esta pessoa não enxerga. */
const unitName = (t: T, unit: string | null) => (unit === null ? t("todas as unidades") : unit || t("uma unidade"));

/** Papéis de quem já tem acesso. Convite pendente muda cancelando e convidando de novo. */
async function Roles({ tenant, person, roles, units }: { tenant: string; person: Person; roles: Option[]; units: Option[] }) {
  const t = await getT();
  return (
    <details>
      <summary className="neutral">{t("Mudar papéis")}</summary>
      <div className="stack">
        {person.grants.map((grant) => (
          <form key={grant.id} action={takeRole}>
            <input type="hidden" name="tenant" value={tenant} />
            <input type="hidden" name="assignment" value={grant.id} />
            <button type="submit">
              {t("Retirar {role} · {unit}", {
                role: roleName(t, grant.role ?? t("papel desconhecido")),
                unit: unitName(t, grant.unit),
              })}
            </button>
          </form>
        ))}
        <form action={giveRole} className="stack">
          <input type="hidden" name="tenant" value={tenant} />
          <input type="hidden" name="member" value={person.id} />
          <label>
            {t("Papel a dar")}
            <select name="role" required defaultValue="">
              <option value="" disabled>
                {t("Escolha o papel")}
              </option>
              {roles.map((role) => (
                <option key={role.id} value={role.id}>
                  {roleName(t, role.name)}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Vale em")}
            <select name="unit" defaultValue="">
              <option value="">{t("Todas as unidades")}</option>
              {units.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Dar papel")}</button>
        </form>
      </div>
    </details>
  );
}

export default async function AccessPage({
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
  // conta alheia e conta que não existe respondem igual
  if (!account) notFound();
  const access = await team(account.id, account.units);
  const message = notice((await searchParams).aviso);
  const openUnits = account.units.filter((unit) => unit.state !== "closed");
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar às contas")}</Link>
      </p>
      <h1>{t("Acessos · {name}", { name: account.name })}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      {access === null ? (
        <p className="card">{t("Você não administra os acessos desta conta.")}</p>
      ) : (
        <>
          <p>
            <Link href={`/empresas/${account.id}/acessos/papeis`} prefetch={false}>
              {t("Papéis e o que cada um libera")}
            </Link>
          </p>
          <section className="card" aria-label={t("Convidar pessoa")}>
            <h2>{t("Convidar pessoa")}</h2>
            <InviteForm tenant={account.id} roles={access.roles} units={openUnits} />
          </section>
          <section className="card" aria-label={t("Convidar contador ou consultor")}>
            <h2>{t("Convidar contador ou consultor")}</h2>
            <AccountantForm tenant={account.id} />
          </section>
          <h2>{t("Pessoas")}</h2>
          {access.truncated ? <p className="error">{t("A lista é longa e aparece incompleta.")}</p> : null}
          {access.people.map((person) => {
            const name = person.email ?? t("Pessoa sem e-mail registrado ({id})", { id: person.id.slice(0, 8) });
            return (
              <section key={person.id} className="card" aria-label={name}>
                <h3>{name}</h3>
                <p className="muted">
                  {t(memberStatusLabel(person.status))}
                  {person.status === "invited" && person.expires
                    ? ` · ${t("vale até {date}", { date: formatDate(t.locale, person.expires) })}`
                    : ""}
                  {person.status === "active" && person.until
                    ? ` · ${t("acesso até {date}", { date: formatDate(t.locale, person.until) })}`
                    : ""}
                </p>
                <ul>
                  {person.grants.map((grant, index) => (
                    <li key={index}>
                      {roleName(t, grant.role ?? t("papel desconhecido"))} <span className="muted">· {unitName(t, grant.unit)}</span>
                    </li>
                  ))}
                </ul>
                {person.owner && !person.self && !access.viewerOwns ? (
                  <p className="muted">{t("Só um proprietário altera o acesso de outro proprietário.")}</p>
                ) : (
                  <>
                    {person.self || person.status === "invited" ? null : (
                      <Roles tenant={account.id} person={person} roles={access.roles} units={openUnits} />
                    )}
                    {person.self || person.status !== "active" || person.owner ? null : (
                      <Deadline tenant={account.id} person={person} />
                    )}
                    <Controls tenant={account.id} person={person} />
                  </>
                )}
              </section>
            );
          })}
        </>
      )}
    </main>
  );
}
