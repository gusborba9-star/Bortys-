import { notFound } from "next/navigation";
import { NextResponse } from "next/server";
import { requireUser } from "@/lib/auth/session";
import { cashCsv } from "@/lib/cash-csv";
import { cashReport } from "@/lib/data/finance-views";
import { isUuid } from "@/lib/invitations";
import { readDay } from "@/lib/operations";

export const dynamic = "force-dynamic";

/** Caixa do período em CSV (separador ponto e vírgula, valores em reais). O banco confere a permissão. */
export async function GET(request: Request, { params }: { params: Promise<{ conta: string }> }) {
  await requireUser();
  const { conta } = await params;
  const q = new URL(request.url).searchParams;
  const unit = q.get("unidade");
  if (!isUuid(conta) || !unit || !isUuid(unit)) notFound();
  const from = q.get("de") ? readDay(q.get("de")) : null;
  const to = q.get("ate") ? readDay(q.get("ate")) : null;
  if ((q.get("de") && !from) || (q.get("ate") && !to)) return new NextResponse("Período inválido.", { status: 400 });
  const report = await cashReport(conta, unit, from, to);
  if (report === null) notFound();
  if (report === "invalid") return new NextResponse("Período inválido.", { status: 400 });
  return new NextResponse("﻿" + cashCsv(report), {
    headers: {
      "Content-Type": "text/csv; charset=utf-8",
      "Content-Disposition": `attachment; filename="caixa-${report.period.from}-${report.period.to}.csv"`,
      "Cache-Control": "no-store",
      "X-Content-Type-Options": "nosniff",
    },
  });
}
