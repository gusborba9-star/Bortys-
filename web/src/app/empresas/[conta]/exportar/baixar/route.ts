import { notFound } from "next/navigation";
import { NextResponse } from "next/server";
import { requireUser } from "@/lib/auth/session";
import { exportFileName, exportLine, exportLines, type ExportPage, type ExportPlan } from "@/lib/export";
import { isUuid } from "@/lib/invitations";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

export const maxDuration = 60;
export const dynamic = "force-dynamic";

const HEADERS = {
  "Content-Type": "application/x-ndjson; charset=utf-8",
  "Cache-Control": "no-store",
  "X-Content-Type-Options": "nosniff",
};

/** Cópia completa da empresa (fim do contrato). Só a proprietária: o banco confere, registra e limita o uso. */
export async function GET(_request: Request, { params }: { params: Promise<{ conta: string }> }) {
  await requireUser();
  const { conta } = await params;
  if (!isUuid(conta)) notFound();
  const supabase = await createClient();
  const fetchers = {
    plan: async () => {
      const { data, error } = await supabase.rpc("company_export_plan", { p_tenant: conta });
      return error ? { error } : { data: data as ExportPlan };
    },
    page: async (section: string, after: string | null, limit: number, upto: number | null) => {
      const { data, error } = await supabase.rpc("company_export_page", { p_tenant: conta, p_section: section, p_after: after, p_limit: limit, p_upto: upto });
      return error ? { error } : { data: data as ExportPage };
    },
    check: async (section: string, upto: number | null) => {
      const { data, error } = await supabase.rpc("company_export_check", { p_tenant: conta, p_section: section, p_upto: upto });
      return error ? { error } : { data: data as string };
    },
  };
  const lines = exportLines(fetchers);
  // o primeiro trecho (manifesto) sai antes de responder: recusa de acesso ainda vira 404 e excesso de uso vira 429
  let first: IteratorResult<string>;
  try {
    first = await lines.next();
  } catch (e) {
    const code = (e as { code?: string }).code;
    if (code === "42501" || code === "22023") notFound();
    await reportFailure("company_export_plan", { code });
    const status = code === "53400" ? 429 : 500;
    return new NextResponse(status === 429 ? "Muitas tentativas. Aguarde um minuto." : "Falha ao gerar a cópia.", { status, headers: { "Cache-Control": "no-store" } });
  }
  const encoder = new TextEncoder();
  const body = new ReadableStream<Uint8Array>({
    async start(controller) {
      try {
        if (!first.done) controller.enqueue(encoder.encode(first.value));
        for await (const line of lines) controller.enqueue(encoder.encode(line));
      } catch (e) {
        await reportFailure("company_export_stream", { code: (e as { code?: string }).code });
        controller.enqueue(encoder.encode(exportLine({ type: "error", code: "stream" })));
        controller.enqueue(encoder.encode(exportLine({ type: "end", complete: false, snapshot_consistent: false, changed_sections: [], mismatches: 0, sections: 0 })));
      } finally {
        controller.close();
      }
    },
  });
  return new Response(body, {
    headers: { ...HEADERS, "Content-Disposition": `attachment; filename="${exportFileName(conta, new Date())}"` },
  });
}
