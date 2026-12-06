import { describe, expect, it } from "vitest";
import { EXPORT_MAX_PAGES, exportFileName, exportLines, type ExportFetchers, type ExportPage } from "../src/lib/export";

const plan = (sections: [string, number][]) => ({
  data: { generated_at: "2026-12-06T00:00:00Z", tenant: { id: "t" }, sections: sections.map(([section, rows]) => ({ section, rows, omitted: [] })) },
});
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
    const out = await collect({ plan: async () => plan([["a", 3], ["b", 0]]), page: pager({ a: ["1", "2", "3"], b: [] }, 2) });
    expect(out.map((l) => l.type)).toEqual(["manifest", "row", "row", "row", "section_end", "section_end", "end"]);
    expect(out[0]).toMatchObject({ format: "bortys-export/1", tenant: { id: "t" } });
    expect(out[4]).toEqual({ type: "section_end", section: "a", rows: 3, expected: 3, matches: true });
    expect(out[6]).toEqual({ type: "end", complete: true, mismatches: 0, sections: 2 });
  });
  it("reports a count that changed during the copy instead of hiding it", async () => {
    const out = await collect({ plan: async () => plan([["a", 2]]), page: pager({ a: ["1", "2", "3"] }, 10) });
    expect(out.at(-2)).toMatchObject({ type: "section_end", rows: 3, expected: 2, matches: false });
    expect(out.at(-1)).toMatchObject({ type: "end", complete: true, mismatches: 1 });
  });
  it("stops with an error line and complete=false when a page fails, never claiming completeness", async () => {
    let calls = 0;
    const out = await collect({
      plan: async () => plan([["a", 2], ["b", 1]]),
      page: async (section, after, limit) => (++calls === 1 ? pager({ a: ["1"] }, 10)(section, after, limit) : { error: { code: "XX000" } }),
    });
    expect(out.map((l) => l.type)).toEqual(["manifest", "row", "section_end", "error", "end"]);
    expect(out.at(-2)).toEqual({ type: "error", section: "b", code: "XX000" });
    expect(out.at(-1)).toMatchObject({ complete: false });
  });
  it("breaks a cursor that never advances", async () => {
    const stuck: ExportFetchers["page"] = async (section) => ({ data: { section, rows: [{ id: "x" }], next: "same" } });
    const out = await collect({ plan: async () => plan([["a", 1]]), page: stuck });
    expect(out.filter((l) => l.type === "row").length).toBe(EXPORT_MAX_PAGES);
    expect(out.at(-2)).toEqual({ type: "error", section: "a", code: "cursor" });
    const empty: ExportFetchers["page"] = async (section) => ({ data: { section, rows: [], next: "same" } });
    expect((await collect({ plan: async () => plan([["a", 1]]), page: empty })).at(-1)).toMatchObject({ complete: false });
  });
  it("throws the database code when the plan is refused, before any line", async () => {
    const lines = exportLines({ plan: async () => ({ error: { code: "42501" } }), page: pager({}, 1) });
    await expect(lines.next()).rejects.toMatchObject({ code: "42501" });
  });
  it("names the file by company and day, without separators that break a path", () => {
    expect(exportFileName("11111111-1111-4111-8111-111111111111", new Date("2026-12-06T23:59:00Z"))).toBe("bortys-copia-11111111-1111-4111-8111-111111111111-2026-12-06.ndjson");
  });
});
