import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { fieldDefinitions } from "@/lib/data/custom-fields";
import { ASSET_KINDS, assetKindLabel } from "@/lib/customers";
import { customDataNotice } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { createClient } from "@/lib/supabase/server";
import { CustomFieldInputs } from "@/components/custom-field-inputs";
import { createAssetWithFields } from "../actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Adicionar item · Bortys") };
}

const one = (value: string | string[] | undefined) => Array.isArray(value) ? value[0] : value;

export default async function NewCustomerAssetPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; cliente: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, cliente } = await params;
  const t = await getT();
  const account = isUuid(conta) && isUuid(cliente) ? (await myAccounts()).find((item) => item.id === conta) : undefined;
  if (!account) notFound();

  const supabase = await createClient();
  const { data: customer, error } = await supabase.from("customers")
    .select("id,name,legal_entity_id").eq("tenant_id", account.id).eq("id", cliente).maybeSingle();
  if (error || !customer?.legal_entity_id) notFound();

  const definitions = await Promise.all(ASSET_KINDS.map(async (kind) => [
    kind,
    await fieldDefinitions(account.id, "customer_asset", kind, null, customer.legal_entity_id),
  ] as const));
  if (definitions.some(([, rows]) => rows === null)) return notFound();
  const byKind = Object.fromEntries(definitions) as Record<(typeof ASSET_KINDS)[number], NonNullable<(typeof definitions)[number][1]>>;
  const notice = customDataNotice(one((await searchParams).aviso));

  return (
    <main>
      <h1>{t("Adicionar item")}</h1>
      <p className="muted">{customer.name} · <Link href={`/empresas/${account.id}/clientes/${cliente}`}>{t("Voltar ao cliente")}</Link></p>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text as never)}</p> : null}
      <p className="muted">{t("Escolha o tipo do item. Cada tipo pode ter campos próprios.")}</p>
      {ASSET_KINDS.map((kind, index) => (
        <details className="card" key={kind} open={index === 0}>
          <summary>{t(assetKindLabel(kind))}</summary>
          <form action={createAssetWithFields} className="stack">
            <input type="hidden" name="tenant" value={account.id} />
            <input type="hidden" name="customer" value={cliente} />
            <input type="hidden" name="kind" value={kind} />
            <label>{t("Nome ou descrição")}
              <input name="label" required maxLength={200} autoComplete="off" />
            </label>
            <CustomFieldInputs definitions={byKind[kind]} kind={kind} t={t} />
            <button type="submit">{t("Adicionar item")}</button>
          </form>
        </details>
      ))}
    </main>
  );
}
