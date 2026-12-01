import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { team, type Person } from "@/lib/data/team";
import { formatDate, isUuid, notice } from "@/lib/invitations";
import { memberStatusLabel } from "@/lib/labels";
import { changeAccess, giveRole, takeRole } from "./actions";
import { InviteForm } from "./invite-form";

export const metadata: Metadata = { title: "Acessos · Bortys" };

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
function Remove({ tenant, member, label }: { tenant: string; member: string; label: string }) {
  return (
    <details>
      <summary>{label}</summary>
      <Change tenant={tenant} member={member} status="revoked" label={`Confirmar: ${label.toLowerCase()}`} />
    </details>
  );
}

function Controls({ tenant, person }: { tenant: string; person: Person }) {
  if (person.self) return <p className="muted">É você. Outra pessoa com poder para isso muda o seu acesso.</p>;
  if (person.status === "invited") return <Remove tenant={tenant} member={person.id} label="Cancelar convite" />;
  return (
    <div className="actions">
      {person.status === "active" ? (
        <Change tenant={tenant} member={person.id} status="suspended" label="Suspender" />
      ) : (
        <Change tenant={tenant} member={person.id} status="active" label="Reativar" />
      )}
      <Remove tenant={tenant} member={person.id} label="Revogar acesso" />
    </div>
  );
}

type Option = { id: string; name: string };

/** Papéis de quem já tem acesso. Convite pendente muda cancelando e convidando de novo. */
function Roles({ tenant, person, roles, units }: { tenant: string; person: Person; roles: Option[]; units: Option[] }) {
  return (
    <details>
      <summary className="neutral">Mudar papéis</summary>
      <div className="stack">
        {person.grants.map((grant) => (
          <form key={grant.id} action={takeRole}>
            <input type="hidden" name="tenant" value={tenant} />
            <input type="hidden" name="assignment" value={grant.id} />
            <button type="submit">
              Retirar {grant.role} · {grant.unit ?? "todas as unidades"}
            </button>
          </form>
        ))}
        <form action={giveRole} className="stack">
          <input type="hidden" name="tenant" value={tenant} />
          <input type="hidden" name="member" value={person.id} />
          <label>
            Papel a dar
            <select name="role" required defaultValue="">
              <option value="" disabled>
                Escolha o papel
              </option>
              {roles.map((role) => (
                <option key={role.id} value={role.id}>
                  {role.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            Vale em
            <select name="unit" defaultValue="">
              <option value="">Todas as unidades</option>
              {units.map((unit) => (
                <option key={unit.id} value={unit.id}>
                  {unit.name}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">Dar papel</button>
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
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  // conta alheia e conta que não existe respondem igual
  if (!account) notFound();
  const access = await team(account.id, account.units);
  const message = notice((await searchParams).aviso);
  const openUnits = account.units.filter((unit) => unit.state !== "closed");
  return (
    <main>
      <p>
        <Link href="/">Voltar às contas</Link>
      </p>
      <h1>Acessos · {account.name}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {message.text}
        </p>
      ) : null}
      {access === null ? (
        <p className="card">Você não administra os acessos desta conta.</p>
      ) : (
        <>
          <p>
            <Link href={`/empresas/${account.id}/acessos/papeis`} prefetch={false}>
              Papéis e o que cada um libera
            </Link>
          </p>
          <section className="card" aria-label="Convidar pessoa">
            <h2>Convidar pessoa</h2>
            <InviteForm tenant={account.id} roles={access.roles} units={openUnits} />
          </section>
          <h2>Pessoas</h2>
          {access.truncated ? <p className="error">A lista é longa e aparece incompleta.</p> : null}
          {access.people.map((person) => {
            const name = person.email ?? `Pessoa sem e-mail registrado (${person.id.slice(0, 8)})`;
            return (
              <section key={person.id} className="card" aria-label={name}>
                <h3>{name}</h3>
                <p className="muted">
                  {memberStatusLabel(person.status)}
                  {person.status === "invited" && person.expires ? ` · vale até ${formatDate(person.expires)}` : ""}
                </p>
                <ul>
                  {person.grants.map((grant, index) => (
                    <li key={index}>
                      {grant.role} <span className="muted">· {grant.unit ?? "todas as unidades"}</span>
                    </li>
                  ))}
                </ul>
                {person.self || person.status === "invited" ? null : (
                  <Roles tenant={account.id} person={person} roles={access.roles} units={openUnits} />
                )}
                <Controls tenant={account.id} person={person} />
              </section>
            );
          })}
        </>
      )}
    </main>
  );
}
