import type { Metadata } from "next";
import Link from "next/link";
import { requireStaff } from "@/lib/auth/staff";
import { catalogue, featureCatalogue } from "@/lib/data/modules";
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
import { setFeatureDefault, setLifecycle, setRollout, setSuspension } from "./actions";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Catálogo de módulos · Bortys") };
}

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

async function Controls({ module }: { module: CatalogModule }) {
  const t = await getT();
  const { next, previous } = neighbours(module.lifecycle);
  return (
    <>
      <details>
        <summary>{module.suspended ? t("Retomar") : t("Suspender")}</summary>
        <p>
          {module.suspended
            ? t("O módulo volta a valer para quem o tem ligado e com direito.")
            : t("Para na hora as inclusões e alterações do módulo, e do que depende dele, em todas as empresas.")}
        </p>
        <form action={setSuspension} className="stack">
          <input type="hidden" name="module" value={module.module_key} />
          <input type="hidden" name="suspended" value={String(!module.suspended)} />
          <Reason />
          <button type="submit">{module.suspended ? t("Retomar módulo") : t("Suspender agora")}</button>
        </form>
      </details>
      {module.lifecycle === "released" ? (
        <details>
          <summary className="neutral">{t("Mudar a oferta")}</summary>
          <p>{t("Reduzir a oferta para as inclusões de quem deixa de ser atendido. Os registros ficam guardados.")}</p>
          <form action={setRollout} className="stack">
            <input type="hidden" name="module" value={module.module_key} />
            <input type="hidden" name="from" value={module.rollout} />
            <label>
              {t("Oferecer a")}
              <select name="rollout" defaultValue={module.rollout}>
                {ROLLOUTS.map((rollout) => (
                  <option key={rollout} value={rollout}>
                    {t(rolloutLabel(rollout))}
                  </option>
                ))}
              </select>
            </label>
            <Reason />
            <button type="submit">{t("Salvar oferta")}</button>
          </form>
        </details>
      ) : null}
      {next ? (
        <details>
          <summary className="neutral">{t("Avançar etapa")}</summary>
          <p>{t("Registre a evidência desta etapa no motivo: testes, revisão ou homologação.")}</p>
          <Move module={module} to={next} label={t("Avançar para {stage}", { stage: t(lifecycleLabel(next)) })} />
        </details>
      ) : null}
      {previous ? (
        <details>
          <summary>{t("Voltar etapa")}</summary>
          {module.lifecycle === "released" ? (
            <p>{t("O módulo deixa de ser oferecido a todas as empresas.")}</p>
          ) : null}
          <Move module={module} to={previous} label={t("Voltar para {stage}", { stage: t(lifecycleLabel(previous)) })} />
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
  const t = await getT();
  const modules = await catalogue();
  const features = await featureCatalogue();
  const message = staffNotice((await searchParams).aviso);
  return (
    <main>
      <p>
        <Link href="/plataforma" prefetch={false}>
          {t("Voltar ao painel")}
        </Link>
      </p>
      <h1>{t("Catálogo de módulos")}</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {t(message.text)}
        </p>
      ) : null}
      {role === "owner" ? null : <p className="card">{t("Só o proprietário da plataforma muda o catálogo.")}</p>}
      {modules.map((module) => (
        <section key={module.module_key} className="card" aria-label={t.system(module.name)}>
          <h2>{t.system(module.name)}</h2>
          <p>
            {t("Etapa: {stage}. Oferta: {rollout}.", {
              stage: t(lifecycleLabel(module.lifecycle)),
              rollout: t(rolloutLabel(module.rollout)),
            })}
          </p>
          {module.suspended ? <p className="error">{t("Suspenso")}</p> : null}
          <p className="muted">
            {t("Empresas com o módulo ligado: {count}.", { count: module.tenants_enabled })}
            {module.depends_on.length > 0
              ? ` ${t("Depende de: {modules}.", { modules: module.depends_on.map((name) => t.system(name)).join(", ") })}`
              : ""}
          </p>
          {role === "owner" ? <Controls module={module} /> : null}
        </section>
      ))}
      {features.length > 0 ? <h2>{t("Recursos avulsos")}</h2> : null}
      {features.map((f) => (
        <section key={f.feature_key} className="card" aria-label={t.system(f.name)}>
          <h3>{t.system(f.name)}</h3>
          <p>{f.default_on ? t("Padrão: ligado") : t("Padrão: desligado")}</p>
          <p className="muted">{t("Empresas com exceção: {count}.", { count: f.overrides })}</p>
          {role === "owner" ? (
            <details>
              <summary>{t("Mudar o padrão")}</summary>
              <form action={setFeatureDefault} className="stack">
                <input type="hidden" name="feature" value={f.feature_key} />
                <input type="hidden" name="on" value={String(!f.default_on)} />
                <Reason />
                <button type="submit">{f.default_on ? t("Desligar por padrão") : t("Ligar por padrão")}</button>
              </form>
            </details>
          ) : null}
        </section>
      ))}
    </main>
  );
}
