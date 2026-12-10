import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { serviceRecipes } from "@/lib/data/materials";
import { catalogItems } from "@/lib/data/operations";
import { isUuid } from "@/lib/invitations";
import { materialsNotice } from "@/lib/materials";
import { getT } from "@/lib/preferences.server";
import { saveRecipe } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Receitas de serviço · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const qty = (v: number | string) => String(Number(v));
const EXTRA_ROWS = 2;

export default async function RecipesPage({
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
  if (!account) notFound();
  const [items, recipes] = await Promise.all([catalogItems(account.id), serviceRecipes(account.id).catch(() => [])]);
  const message = materialsNotice(one((await searchParams).aviso));
  const services = items.filter((i) => i.kind === "service" && i.active);
  const products = items.filter((i) => i.kind === "product" && i.active);
  const byService = new Map(recipes.map((r) => [r.service_id, r.materials]));
  return (
    <main>
      <h1>{t("Receitas de serviço")}</h1>
      <p className="muted">
        {account.name} · <Link href={`/empresas/${account.id}/catalogo`}>{t("Catálogo")}</Link>
      </p>
      <p>{t("A receita diz quanto de cada material um serviço consome. Ela vale para qualquer segmento e só preenche a baixa de estoque da ordem; o que sai é sempre confirmado por quem executa.")}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {services.length === 0 ? (
        <p className="card">{t("Cadastre um serviço no catálogo para montar a receita.")}</p>
      ) : products.length === 0 ? (
        <p className="card">{t("Cadastre produtos no catálogo para usar como material.")}</p>
      ) : (
        services.map((s) => {
          const current = byService.get(s.id) ?? [];
          const rows = [...current.map((m) => ({ id: m.material_id, qty: qty(m.qty) })), ...Array.from({ length: EXTRA_ROWS }, () => ({ id: "", qty: "" }))];
          return (
            <form key={s.id} action={saveRecipe} className="card stack" aria-label={s.name}>
              <h2>{s.name}</h2>
              <input type="hidden" name="tenant" value={account.id} />
              <input type="hidden" name="service" value={s.id} />
              {rows.map((r, n) => (
                <div key={`${r.id}-${n}`}>
                  <select name={`material_${n}`} defaultValue={r.id} aria-label={t("Material")}>
                    <option value="">{t("— sem material —")}</option>
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>{p.name}</option>
                    ))}
                  </select>{" "}
                  <input name={`qty_${n}`} defaultValue={r.qty} inputMode="decimal" pattern="[0-9]+([.,][0-9]{1,3})?" autoComplete="off" aria-label={t("Quantidade por unidade do serviço")} placeholder={t("Quantidade por unidade do serviço")} />
                </div>
              ))}
              <button type="submit">{t("Salvar receita")}</button>
            </form>
          );
        })
      )}
    </main>
  );
}
