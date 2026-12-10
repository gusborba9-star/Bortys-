import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { fieldDefinitions } from "@/lib/data/custom-fields";
import { customDataNotice } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { assetKindLabel } from "@/lib/customers";
import { getT } from "@/lib/preferences.server";
import { createClient } from "@/lib/supabase/server";
import { CustomFieldInputs, CustomFieldValues } from "@/components/custom-field-inputs";
import { updateAssetWithFields } from "../../actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Editar item · Bortys") };
}

const one = (value: string | string[] | undefined) => Array.isArray(value) ? value[0] : value;

export default async function EditCustomerAssetPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; cliente: string; asset: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, cliente, asset } = await params;
  const t = await getT();
  const account = isUuid(conta) && isUuid(cliente) && isUuid(asset) ? (await myAccounts()).find((item) => item.id === conta) : undefined;
  if (!account) notFound();

  const supabase = await createClient();
  const [{ data: customer }, { data: item }] = await Promise.all([
    supabase.from("customers").select("id,name,legal_entity_id").eq("tenant_id", account.id).eq("id", cliente).maybeSingle(),
    supabase.from("customer_assets").select("id,customer_id,kind,label,attributes,attributes_versions")
      .eq("tenant_id", account.id).eq("customer_id", cliente).eq("id", asset).maybeSingle(),
  ]);
  if (!customer?.legal_entity_id || !item) notFound();
  const definitions = await fieldDefinitions(account.id, "customer_asset", item.kind, null, customer.legal_entity_id);
  if (definitions === null) notFound();
  const notice = customDataNotice(one((await searchParams).aviso));
  const attributes = (item.attributes ?? {}) as Record<string, unknown>;
  const versions = (item.attributes_versions ?? {}) as Record<string, unknown>;

  return (
    <main>
      <h1>{t("Editar item")}</h1>
      <p className="muted">{customer.name} · {t(assetKindLabel(item.kind))} · <Link href={`/empresas/${account.id}/clientes/${cliente}`}>{t("Voltar ao cliente")}</Link></p>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text as never)}</p> : null}
      <section className="card">
        <h2>{t("Valores atuais e histórico")}</h2>
        <CustomFieldValues attributes={attributes} versions={versions} definitions={definitions} t={t} />
      </section>
      <form action={updateAssetWithFields} className="card stack">
        <input type="hidden" name="tenant" value={account.id} />
        <input type="hidden" name="customer" value={cliente} />
        <input type="hidden" name="asset" value={item.id} />
        <label>{t("Nome ou descrição")}
          <input name="label" required maxLength={200} defaultValue={item.label} />
        </label>
        <CustomFieldInputs definitions={definitions} kind={item.kind} values={attributes} t={t} />
        <p className="muted">{t("Campos históricos desativados permanecem preservados e não são alterados por este formulário.")}</p>
        <button type="submit">{t("Salvar campos")}</button>
      </form>
    </main>
  );
}
