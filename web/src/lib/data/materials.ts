import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

type Num = number | string;

export type OrderCosting = {
  order_status: string;
  stock_access: boolean;
  can_write_materials: boolean;
  /** Vêm nulos para quem não tem permissão financeira. */
  materials_cost_cents: Num | null;
  lines_without_cost: number | null;
  lines: {
    id: string;
    stock_item_id: string;
    item: string;
    qty: Num;
    unit_cost_cents: Num | null;
    origin: "recipe" | "manual";
    status: "consumed" | "returned";
    created_at: string;
    returned_at: string | null;
  }[];
  expected_from_recipe: { stock_item_id: string | null; item: string; qty: Num }[];
  finance: {
    revenue_cents: Num;
    margin_cents: Num | null;
    margin_pct: Num | null;
    basis: "quote" | "receivables";
    billed_cents: Num;
    paid_cents: Num;
  } | null;
};

export type ServiceRecipe = { service_id: string; service: string; materials: { material_id: string; material: string; qty: Num }[] };

export async function orderCosting(tenant: string, unit: string, order: string): Promise<OrderCosting | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("work_order_costing", { p_tenant: tenant, p_unit: unit, p_order: order });
  if (error?.code === "42501" || error?.code === "22023") return null;
  if (error) throw await readFailed("work_order_costing", error, "Não foi possível ler os materiais da ordem.");
  return data as OrderCosting;
}

export async function serviceRecipes(tenant: string): Promise<ServiceRecipe[]> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("service_recipes_list", { p_tenant: tenant });
  if (error) throw await readFailed("service_recipes_list", error, "Não foi possível ler as receitas.");
  return data as ServiceRecipe[];
}

export async function orderHead(tenant: string, order: string): Promise<{ id: string; unit_id: string; customer_id: string; quote_id: string | null; status: string } | null> {
  await requireUser();
  const { data, error } = await (await createClient())
    .from("work_orders")
    .select("id,unit_id,customer_id,quote_id,status")
    .eq("tenant_id", tenant)
    .eq("id", order)
    .maybeSingle();
  if (error) throw await readFailed("work_orders", error, "Não foi possível ler a ordem de serviço.");
  return data;
}
