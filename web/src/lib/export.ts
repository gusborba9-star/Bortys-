/** Cópia completa da empresa: o que a rota monta a partir das páginas do banco. Sem dependência de servidor, para teste direto. */

export const EXPORT_PAGE_SIZE = 500;
/** Teto de páginas por seção: protege contra cursor que não avança. 2000 × 500 = 1 milhão de linhas por seção. */
export const EXPORT_MAX_PAGES = 2000;

export type ExportPlan = {
  generated_at: string;
  tenant: Record<string, unknown> | null;
  sections: { section: string; rows: number; omitted: string[]; upto: number | null; fingerprint: string }[];
};
export type ExportPage = { section: string; rows: Record<string, unknown>[]; next: string | null };
export type ExportResult<T> = { data: T } | { error: { code?: string } };

export type ExportFetchers = {
  plan: () => Promise<ExportResult<ExportPlan>>;
  page: (section: string, after: string | null, limit: number, upto: number | null) => Promise<ExportResult<ExportPage>>;
  /** Impressão digital da seção, tirada de novo depois de lida. */
  check: (section: string, upto: number | null) => Promise<ExportResult<string>>;
};

export const exportLine = (value: unknown): string => `${JSON.stringify(value)}\n`;

export function exportFileName(tenant: string, now: Date): string {
  return `bortys-copia-${tenant}-${now.toISOString().slice(0, 10)}.ndjson`;
}

/**
 * Gera as linhas da cópia (uma por linha, JSON): manifesto, cada registro, o fecho de cada seção com a contagem esperada e o fecho geral.
 * Qualquer falha no meio termina a cópia com uma linha de erro e `complete: false`: o arquivo nunca finge estar completo.
 */
export async function* exportLines(f: ExportFetchers): AsyncGenerator<string> {
  const plan = await f.plan();
  if ("error" in plan) throw Object.assign(new Error("plan"), { code: plan.error.code });
  yield exportLine({ type: "manifest", format: "bortys-export/1", ...plan.data });
  let complete = true;
  let mismatches = 0;
  const changed: string[] = [];
  for (const s of plan.data.sections) {
    let after: string | null = null;
    let n = 0;
    let pages = 0;
    let failed: string | null = null;
    do {
      const r = await f.page(s.section, after, EXPORT_PAGE_SIZE, s.upto);
      if ("error" in r) {
        failed = r.error.code ?? "unknown";
        break;
      }
      pages += 1;
      for (const row of r.data.rows) {
        yield exportLine({ type: "row", section: s.section, row });
        n += 1;
      }
      after = r.data.next;
      if (after !== null && (pages >= EXPORT_MAX_PAGES || r.data.rows.length === 0)) failed = "cursor";
    } while (after !== null && failed === null);
    if (failed !== null) {
      complete = false;
      yield exportLine({ type: "error", section: s.section, code: failed });
      break;
    }
    // A contagem sozinha não prova nada (uma linha trocada por outra mantém o total): a impressão digital das linhas,
    // tirada no plano e de novo logo depois de lida a seção, muda com qualquer inserção, edição ou exclusão no intervalo.
    const again = await f.check(s.section, s.upto);
    if ("error" in again) {
      complete = false;
      yield exportLine({ type: "error", section: s.section, code: again.error.code ?? "unknown" });
      break;
    }
    const matches = n === s.rows;
    const consistent = again.data === s.fingerprint;
    if (!matches) mismatches += 1;
    if (!consistent) changed.push(s.section);
    yield exportLine({ type: "section_end", section: s.section, rows: n, expected: s.rows, matches, consistent });
  }
  // complete: o arquivo traz todas as seções e linhas do plano. snapshot_consistent: nada mudou durante a cópia, então o
  // arquivo é o estado da empresa no momento do plano. Se for falso, refaça a cópia.
  yield exportLine({
    type: "end",
    complete,
    snapshot_consistent: complete && changed.length === 0 && mismatches === 0,
    changed_sections: changed,
    mismatches,
    sections: plan.data.sections.length,
  });
}
