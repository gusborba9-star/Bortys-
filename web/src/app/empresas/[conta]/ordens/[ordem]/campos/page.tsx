import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { fieldDefinitions } from "@/lib/data/custom-fields";
import { customDataNotice } from "@/lib/custom-fields";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { orderStatusLabel } from "@/lib/sales";
import { createClient } from "@/lib/supabase/server";
import { CustomFieldInputs, CustomFieldValues } from "@/components/custom-field-inputs";
import { saveWorkOrderCustomFields } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Campos da ordem · Bortys") };
}

const one = (value: string | string[] | undefined) => Array.isArray(value) ? value[0] : value;
const CLOSED = new Set(["done", "cancelled"]);

export default async function WorkOrderCustomFieldsPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; ordem: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta, ordem } = await params;
  const t = await getT();
  const account = isUuid(conta) && isUuid(ordem) ? (await myAccounts()).find((item) => item.id === conta) : undefined;
  if (!account) notFound();

  const supabase = await createClient();
  const { data: head } = await supabase.from("work_orders")
    .select("id,unit_id,customer_id,status,attributes,attributes_versions")
    .eq("tenant_id", account.id).eq("id", ordem).maybeSingle();
  if (!head?.unit_id) notFound();
  const definitions = await fieldDefinitions(account.id, "work_order", "*", head.unit_id, null);
  if (definitions === null) notFound();
  const notice = customDataNotice(one((await searchParams).aviso));
  const attributes = (head.attributes ?? {}) as Record<string, unknown>;
  const versions = (head.attributes_versions ?? {}) as Record<string, unknown>;
  const closed = CLOSED.has(head.status);

  return (
    <main>
      <h1>{t("Campos da ordem")}</h1>
      <p className="muted"><Link href={`/empresas/${account.id}/ordens/${ordem}`}>{t("Voltar à ordem")}</Link> · {t("Status")}: {t(orderStatusLabel(head.status))}</p>
      {notice ? <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text as never)}</p> : null}
      <section className="card">
        <h2>{t("Valores atuais e histórico")}</h2>
        <CustomFieldValues attributes={attributes} versions={versions} definitions={definitions} t={t} />
      </section>
      {closed ? (
        <p className="muted">{t("Ordens encerradas permanecem somente para consulta.")}</p>
      ) : (
        <form action={saveWorkOrderCustomFields} className="card stack">
          <input type="hidden" name="tenant" value={account.id} />
          <input type="hidden" name="order" value={head.id} />
          <CustomFieldInputs definitions={definitions} kind="*" values={attributes} t={t} />
          <button type="submit">{t("Salvar campos")}</button>
        </form>
      )}
    </main>
  );
}
