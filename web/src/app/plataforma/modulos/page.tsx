import type { Metadata } from "next";
import Link from "next/link";
import { requireStaff } from "@/lib/auth/staff";
import { catalogue } from "@/lib/data/modules";
import {
  lifecycleLabel,
  neighbours,
  rolloutLabel,
  ROLLOUTS,
  staffNotice,
  type CatalogModule,
  type Lifecycle,
} from "@/lib/modules";
import { Reason } from "../reason";
import { setLifecycle, setRollout, setSuspension } from "./actions";

export const metadata: Metadata = { title: "Catálogo de módulos · Bortys" };

function Move({ module, to, label }: { module: CatalogModule; to: Lifecycle; label: string }) {
  return (
    <form action={setLifecycle} className="stack">
      <input type="hidden" name="module" value={module.module_key} />
      <input type="hidden" name="from" value={module.lifecycle} />
      <input type="hidden" name="to" value={to} />
      <Reason />
      <button type="submit">{label}</button>
    </form>
  );
}

function Controls({ module }: { module: CatalogModule }) {
  const { next, previous } = neighbours(module.lifecycle);
  return (
    <>
      <details>
        <summary>{module.suspended ? "Retomar" : "Suspender"}</summary>
        <p>
          {module.suspended
            ? "O módulo volta a valer para quem o tem ligado e com direito."
            : "Para na hora as inclusões e alterações do módulo, e do que depende dele, em todas as empresas."}
        </p>
        <form action={setSuspension} className="stack">
          <input type="hidden" name="module" value={module.module_key} />
          <input type="hidden" name="suspended" value={String(!module.suspended)} />
          <Reason />
          <button type="submit">{module.suspended ? "Retomar módulo" : "Suspender agora"}</button>
        </form>
      </details>
      {module.lifecycle === "released" ? (
        <details>
          <summary className="neutral">Mudar a oferta</summary>
          <p>Reduzir a oferta para as inclusões de quem deixa de ser atendido. Os registros ficam guardados.</p>
          <form action={setRollout} className="stack">
            <input type="hidden" name="module" value={module.module_key} />
            <input type="hidden" name="from" value={module.rollout} />
            <label>
              Oferecer a
              <select name="rollout" defaultValue={module.rollout}>
                {ROLLOUTS.map((rollout) => (
                  <option key={rollout} value={rollout}>
                    {rolloutLabel(rollout)}
                  </option>
                ))}
              </select>
            </label>
            <Reason />
            <button type="submit">Salvar oferta</button>
          </form>
        </details>
      ) : null}
      {next ? (
        <details>
          <summary className="neutral">Avançar etapa</summary>
          <p>Registre a evidência desta etapa no motivo: testes, revisão ou homologação.</p>
          <Move module={module} to={next} label={`Avançar para ${lifecycleLabel(next)}`} />
        </details>
      ) : null}
      {previous ? (
        <details>
          <summary>Voltar etapa</summary>
          {module.lifecycle === "released" ? (
            <p>O módulo deixa de ser oferecido a todas as empresas.</p>
          ) : null}
          <Move module={module} to={previous} label={`Voltar para ${lifecycleLabel(previous)}`} />
        </details>
      ) : null}
    </>
  );
}

export default async function CataloguePage({
  searchParams,
}: {
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  const role = await requireStaff();
  const modules = await catalogue();
  const message = staffNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href="/plataforma" prefetch={false}>
          Voltar ao painel
        </Link>
      </p>
      <h1>Catálogo de módulos</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {message.text}
        </p>
      ) : null}
      {role === "owner" ? null : <p className="card">Só o proprietário da plataforma muda o catálogo.</p>}
      {modules.map((module) => (
        <section key={module.module_key} className="card" aria-label={module.name}>
          <h2>{module.name}</h2>
          <p>
            Etapa: {lifecycleLabel(module.lifecycle)}. Oferta: {rolloutLabel(module.rollout)}.
          </p>
          {module.suspended ? <p className="error">Suspenso</p> : null}
          <p className="muted">
            Empresas com o módulo ligado: {module.tenants_enabled}.
            {module.depends_on.length > 0 ? ` Depende de: ${module.depends_on.join(", ")}.` : ""}
          </p>
          {role === "owner" ? <Controls module={module} /> : null}
        </section>
      ))}
    </main>
  );
}
