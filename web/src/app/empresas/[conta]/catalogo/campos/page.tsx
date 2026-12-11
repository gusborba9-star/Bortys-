import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { extensibleEntities, fieldDefinitions } from "@/lib/data/custom-fields";
import { fieldDefinitionNotice, type ExtensibleEntity, type FieldDefinition } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { deactivateFieldDefinition, saveFieldDefinition } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Campos personalizados · Bortys") };
}

const one = (value: string | string[] | undefined) => Array.isArray(value) ? value[0] : value;
const FIELD_TYPES = ["text", "number", "date", "choice"] as const;

function DefinitionList({
  tenant,
  entity,
  definitions,
  t,
}: {
  tenant: string;
  entity: string;
  definitions: FieldDefinition[];
  t: Awaited<ReturnType<typeof getT>>;
}) {
  if (!definitions?.length) return <p className="muted">{t("Nenhum campo definido ainda.")}</p>;
  return (
    <ul className="card">
      {definitions.map((field) => (
        <li key={field.id}>
          <strong>{field.label}</strong> <code>{field.field_key}</code>
          {" · "}{field.kind === "*" ? t("Todos os tipos") : field.kind}
          {" · "}{t(field.field_type === "text" ? "Texto" : field.field_type === "number" ? "Número" : field.field_type === "date" ? "Data" : "Lista de opções")}
          {" · "}{t("Versão {version}", { version: field.version })}
          {" · "}{field.required ? t("Obrigatório") : t("Opcional")}
          {" · "}{field.active ? t("Ativo") : t("Histórico preservado")}
          {field.active ? (
            <form action={deactivateFieldDefinition}>
              <input type="hidden" name="tenant" value={tenant} />
              <input type="hidden" name="entity" value={entity} />
              <input type="hidden" name="kind" value={field.kind} />
              <input type="hidden" name="field_key" value={field.field_key} />
              <button type="submit">{t("Desativar campo")}</button>
            </form>
          ) : null}
        </li>
      ))}
    </ul>
  );
}

export default async function CustomFieldsPage({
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
  const entities = await extensibleEntities(account.id);
  if (entities === null) notFound();
  const loaded = await Promise.all(entities.map(async (entity) => [entity, await fieldDefinitions(account.id, entity.entity, "__all__")] as const));
  if (loaded.some(([, definitions]) => definitions === null)) notFound();
  const notice = fieldDefinitionNotice(one((await searchParams).aviso));

  return (
    <main>
      <h1>{t("Campos personalizados")}</h1>
      <p className="muted">{t("Defina campos adicionais por tipo de item ou ordem. As definições são versionadas; valores antigos são preservados.")}</p>
      <p><Link href={`/empresas/${account.id}/catalogo`}>{t("Voltar ao catálogo")}</Link></p>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text)}</p> : null}

      {loaded.map(([entity, definitions]) => (
        <EntitySection key={entity.entity} tenant={account.id} entity={entity} definitions={definitions ?? []} t={t} />
      ))}
    </main>
  );
}

function EntitySection({
  tenant,
  entity,
  definitions,
  t,
}: {
  tenant: string;
  entity: ExtensibleEntity;
  definitions: FieldDefinition[];
  t: Awaited<ReturnType<typeof getT>>;
}) {
  return (
    <section className="card" aria-label={entity.label}>
      <h2>{entity.label}</h2>
      <form action={saveFieldDefinition} className="stack">
        <input type="hidden" name="tenant" value={tenant} />
        <input type="hidden" name="entity" value={entity.entity} />
        {entity.kind_column ? (
          <label>{t("Tipo do registro")}
            {entity.kind_values ? (
              <select name="kind" defaultValue="*">
                <option value="*">{t("Todos os tipos")}</option>
                {entity.kind_values.map((kind) => <option key={kind} value={kind}>{kind}</option>)}
              </select>
            ) : (
              <input name="kind" defaultValue="*" required maxLength={40} />
            )}
          </label>
        ) : <input type="hidden" name="kind" value="*" />}
        <label>{t("Chave técnica")}
          <input name="field_key" required minLength={2} maxLength={40} pattern="[a-z][a-z0-9_]{1,39}" placeholder={t("ex.: numero_serie")} />
        </label>
        <label>{t("Rótulo")}
          <input name="label" required maxLength={80} />
        </label>
        <label>{t("Tipo de campo")}
          <select name="field_type" defaultValue="text">
            {FIELD_TYPES.map((type) => <option key={type} value={type}>{t(type === "text" ? "Texto" : type === "number" ? "Número" : type === "date" ? "Data" : "Lista de opções")}</option>)}
          </select>
        </label>
        <label>{t("Opções da lista")}
          <textarea name="options" rows={3} placeholder={t("Separe as opções por vírgulas ou linhas.")} />
        </label>
        <label><input type="checkbox" name="required" /> {t("Obrigatório")}</label>
        <button type="submit">{t("Adicionar ou atualizar definição")}</button>
      </form>
      <h3>{t("Definições")}</h3>
      <DefinitionList tenant={tenant} entity={entity.entity} definitions={definitions} t={t} />
    </section>
  );
}
