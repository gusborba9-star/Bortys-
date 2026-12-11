import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { fieldDefinitions } from "@/lib/data/custom-fields";
import { customDataNotice } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { createClient } from "@/lib/supabase/server";
import { CustomFieldInputs, CustomFieldValues } from "@/components/custom-field-inputs";
import { saveCatalogItemCustomFields } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Campos do item · Bortys") };
}

const one = (value: string | string[] | undefined) => Array.isArray(value) ? value[0] : value;

export default async function CatalogItemCustomFieldsPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; item: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, item } = await params;
  const t = await getT();
  const account = isUuid(conta) && isUuid(item) ? (await myAccounts()).find((entry) => entry.id === conta) : undefined;
  if (!account) notFound();

  const supabase = await createClient();
  const { data: head } = await supabase.from("catalog_items")
    .select("id,name,kind,attributes,attributes_versions").eq("tenant_id", account.id).eq("id", item).maybeSingle();
  if (!head) notFound();
  const definitions = await fieldDefinitions(account.id, "catalog_item", head.kind);
  if (definitions === null) notFound();
  const notice = customDataNotice(one((await searchParams).aviso));
  const attributes = (head.attributes ?? {}) as Record<string, unknown>;
  const versions = (head.attributes_versions ?? {}) as Record<string, unknown>;

  return (
    <main>
      <h1>{t("Campos do item")}</h1>
      <p className="muted"><Link href={`/empresas/${account.id}/catalogo`}>{t("Voltar ao catálogo")}</Link> · {head.name}</p>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text)}</p> : null}
      <section className="card">
        <h2>{t("Valores atuais e histórico")}</h2>
        <CustomFieldValues attributes={attributes} versions={versions} definitions={definitions} t={t} />
      </section>
      <form action={saveCatalogItemCustomFields} className="card stack">
        <input type="hidden" name="tenant" value={account.id} />
        <input type="hidden" name="item" value={head.id} />
        <CustomFieldInputs definitions={definitions} kind={head.kind} values={attributes} t={t} />
        <button type="submit">{t("Salvar campos")}</button>
      </form>
    </main>
  );
}
