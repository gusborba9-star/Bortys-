import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { activityPresetNotice, activityPresets } from "@/lib/data/activity-presets";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { applyActivityPreset } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Modelo de atividade · Bortys") };
}

export default async function ActivityPresetPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((item) => item.id === conta) : undefined;
  if (!account) notFound();

  const [presets, search] = await Promise.all([activityPresets(account.id), searchParams]);
  if (!presets) notFound();
  const notice = activityPresetNotice(search.aviso);
  const base = `/empresas/${account.id}`;

  return (
    <main>
      <h1>{t("Modelo de atividade")}</h1>
      <p className="muted">{account.name}</p>
      <p>
        {t("Escolha o modelo mais próximo da operação. A Bortys continua sendo uma única plataforma: o modelo acrescenta campos e serviços ao mesmo núcleo, sem criar uma versão separada do produto.")}
      </p>
      {notice ? (
        <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>
          {t(notice.text)}
        </p>
      ) : null}
      <section className="card">
        <strong>{t("Aplicação segura")}</strong>
        <p>{t("O modelo não substitui campos, preços, serviços ou escolhas existentes. Novas versões são aditivas; valores personalizados permanecem sob controle da empresa.")}</p>
        <p className="muted">{t("Os preços dos serviços começam em zero. Revise-os antes de disponibilizar o catálogo.")}</p>
        <p className="muted">{t("Receitas de materiais e níveis mínimos de estoque não são presumidos: dependem do consumo, das unidades e das regras reais da empresa.")}</p>
      </section>
      <div className="tiles">
        {presets.map((preset) => {
          const current = preset.applied_version >= preset.version;
          return (
            <section key={preset.preset_key} className="tile" aria-label={preset.title}>
              <h2>{t.system(preset.title)}</h2>
              <p className="muted">{t.system(preset.description)}</p>
              <p>
                {t("Versão {version}", { version: preset.version })} · {t("{count} campos", { count: preset.fields_count })} · {t("{count} serviços", { count: preset.services_count })}
              </p>
              {preset.applied_version > 0 ? (
                <p className="muted">
                  {current
                    ? t("Versão {version} aplicada", { version: preset.applied_version })
                    : t("Versão {version} aplicada; atualização {next} disponível", { version: preset.applied_version, next: preset.version })}
                </p>
              ) : (
                <p className="muted">{t("Ainda não aplicado")}</p>
              )}
              {preset.can_apply ? (
                <form action={applyActivityPreset}>
                  <input type="hidden" name="tenant" value={account.id} />
                  <input type="hidden" name="preset" value={preset.preset_key} />
                  <button type="submit" disabled={current}>
                    {current
                      ? t("Modelo atualizado")
                      : preset.applied_version > 0
                        ? t("Aplicar atualização")
                        : t("Aplicar modelo")}
                  </button>
                </form>
              ) : (
                <p className="muted">{t("É necessária permissão para editar o catálogo para aplicar este modelo.")}</p>
              )}
            </section>
          );
        })}
      </div>
      <p>
        <Link href={`${base}/catalogo/campos`}>{t("Gerir campos personalizados")}</Link> ·{" "}
        <Link href={`${base}/catalogo`}>{t("Abrir catálogo")}</Link> ·{" "}
        <Link href={`${base}/catalogo/receitas`}>{t("Configurar receitas de serviço")}</Link>
      </p>
    </main>
  );
}
