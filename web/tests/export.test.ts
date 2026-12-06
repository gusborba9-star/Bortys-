import { describe, expect, it } from "vitest";
import { EXPORT_MAX_PAGES, exportFileName, exportLines, type ExportFetchers, type ExportPage, type ExportPlan } from "../src/lib/export";

const plan = (sections: [string, number][]): { data: ExportPlan } => ({
  data: { generated_at: "2026-12-06T00:00:00Z", tenant: { id: "t" }, sections: sections.map(([section, rows]) => ({ section, rows, omitted: [], upto: null, fingerprint: `fp-${section}` })) },
});
const same: ExportFetchers["check"] = async (section) => ({ data: `fp-${section}` });
const collect = async (f: ExportFetchers) => {
  const out: Record<string, unknown>[] = [];
  for await (const l of exportLines(f)) out.push(JSON.parse(l));
  return out;
};
const pager = (data: Record<string, string[]>, size: number): ExportFetchers["page"] => async (section, after) => {
  const all = data[section] ?? [];
  const start = after === null ? 0 : Number(after);
  const rows = all.slice(start, start + size).map((id) => ({ id }));
  const end = start + size;
  return { data: { section, rows, next: end < all.length ? String(end) : null } satisfies ExportPage };
};

describe("company export stream", () => {
  it("emits manifest, every row, a closing per section and a complete end", async () => {
    const out = await collect({ plan: async () => plan([["a", 3], ["b", 0]]), page: pager({ a: ["1", "2", "3"], b: [] }, 2), check: same });
    expect(out.map((l) => l.type)).toEqual(["manifest", "row", "row", "row", "section_end", "section_end", "end"]);
    expect(out[0]).toMatchObject({ format: "bortys-export/1", tenant: { id: "t" } });
    expect(out[4]).toEqual({ type: "section_end", section: "a", rows: 3, expected: 3, matches: true, consistent: true });
    expect(out[6]).toEqual({ type: "end", complete: true, snapshot_consistent: true, changed_sections: [], mismatches: 0, sections: 2 });
  });
  it("reports a count that changed during the copy instead of hiding it", async () => {
    const out = await collect({ plan: async () => plan([["a", 2]]), page: pager({ a: ["1", "2", "3"] }, 10), check: same });
    expect(out.at(-2)).toMatchObject({ type: "section_end", rows: 3, expected: 2, matches: false });
    expect(out.at(-1)).toMatchObject({ type: "end", complete: true, snapshot_consistent: false, mismatches: 1 });
  });
  it("stops with an error line and complete=false when a page fails, never claiming completeness", async () => {
    let calls = 0;
    const out = await collect({
      plan: async () => plan([["a", 2], ["b", 1]]),
      page: async (section, after, limit, upto) => (++calls === 1 ? pager({ a: ["1"] }, 10)(section, after, limit, upto) : { error: { code: "XX000" } }),
      check: same,
    });
    expect(out.map((l) => l.type)).toEqual(["manifest", "row", "section_end", "error", "end"]);
    expect(out.at(-2)).toEqual({ type: "error", section: "b", code: "XX000" });
    expect(out.at(-1)).toMatchObject({ complete: false });
  });
  it("flags a section whose rows changed during the copy even when the count is the same", async () => {
    const out = await collect({
      plan: async () => plan([["a", 1], ["b", 1]]),
      page: pager({ a: ["1"], b: ["2"] }, 10),
      check: async (section) => ({ data: section === "b" ? "outra-impressao" : `fp-${section}` }),
    });
    expect(out.filter((l) => l.type === "section_end")).toEqual([
      { type: "section_end", section: "a", rows: 1, expected: 1, matches: true, consistent: true },
      { type: "section_end", section: "b", rows: 1, expected: 1, matches: true, consistent: false },
    ]);
    expect(out.at(-1)).toMatchObject({ complete: true, snapshot_consistent: false, changed_sections: ["b"], mismatches: 0 });
  });
  it("stops and never claims consistency when the check itself fails", async () => {
    const out = await collect({
      plan: async () => plan([["a", 1], ["b", 1]]),
      page: pager({ a: ["1"], b: ["2"] }, 10),
      check: async () => ({ error: { code: "53400" } }),
    });
    expect(out.map((l) => l.type)).toEqual(["manifest", "row", "error", "end"]);
    expect(out.at(-1)).toMatchObject({ complete: false, snapshot_consistent: false });
  });
  it("passes the plan cut-off of each section to every page", async () => {
    const seen: (number | null)[] = [];
    const base = plan([["a", 2]]);
    base.data.sections[0]!.upto = 77;
    await collect({ plan: async () => base, page: async (section, after, limit, upto) => { seen.push(upto); return pager({ a: ["1", "2"] }, 1)(section, after, limit, upto); }, check: same });
    expect(seen).toEqual([77, 77]);
  });
  it("breaks a cursor that never advances", async () => {
    const stuck: ExportFetchers["page"] = async (section) => ({ data: { section, rows: [{ id: "x" }], next: "same" } });
    const out = await collect({ plan: async () => plan([["a", 1]]), page: stuck, check: same });
    expect(out.filter((l) => l.type === "row").length).toBe(EXPORT_MAX_PAGES);
    expect(out.at(-2)).toEqual({ type: "error", section: "a", code: "cursor" });
    const empty: ExportFetchers["page"] = async (section) => ({ data: { section, rows: [], next: "same" } });
    expect((await collect({ plan: async () => plan([["a", 1]]), page: empty, check: same })).at(-1)).toMatchObject({ complete: false });
  });
  it("throws the database code when the plan is refused, before any line", async () => {
    const lines = exportLines({ plan: async () => ({ error: { code: "42501" } }), page: pager({}, 1), check: same });
    await expect(lines.next()).rejects.toMatchObject({ code: "42501" });
  });
  it("names the file by company and day, without separators that break a path", () => {
    expect(exportFileName("11111111-1111-4111-8111-111111111111", new Date("2026-12-06T23:59:00Z"))).toBe("bortys-copia-11111111-1111-4111-8111-111111111111-2026-12-06.ndjson");
  });
});
