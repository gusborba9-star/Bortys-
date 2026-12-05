import { notFound } from "next/navigation";
import { NextResponse } from "next/server";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

/** Cópia dos dados de uma pessoa (pedido de portabilidade). O banco confere a permissão e registra a retirada. */
export async function GET(_request: Request, { params }: { params: Promise<{ conta: string; cliente: string }> }) {
  await requireUser();
  const { conta, cliente } = await params;
  if (!isUuid(conta) || !isUuid(cliente)) notFound();
  const { data, error } = await (await createClient()).rpc("customer_data_export", { p_tenant: conta, p_customer: cliente });
  if (error) {
    if (error.code === "42501" || error.code === "22023") notFound();
    await reportFailure("customer_data_export", error);
    return new NextResponse("Falha ao gerar a cópia.", { status: 500, headers: { "Cache-Control": "no-store" } });
  }
  return new NextResponse(JSON.stringify(data, null, 2), {
    headers: {
      "Content-Type": "application/json; charset=utf-8",
      "Content-Disposition": `attachment; filename="dados-${cliente}.json"`,
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
