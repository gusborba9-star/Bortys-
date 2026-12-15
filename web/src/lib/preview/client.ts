// API simulada da prévia: um cliente com a mesma forma do Supabase, sem rede, sem chave e sem banco.
// Leitura vem de dados sintéticos; escrita responde sucesso e NÃO guarda nada (nada persiste entre pedidos).
// Este arquivo não importa nenhuma biblioteca de banco nem de rede, e um teste confere isso.
import { PREVIEW_USER, RPC, TABLES } from "./fixtures";

type Row = Record<string, unknown>;
type Answer = { data: unknown; error: { code: string; message: string } | null };

export const UNSUPPORTED = "PREVIEW_UNSUPPORTED";
const unsupported = (what: string): Answer => (console.error(`[previa] não simulado: ${what}`), { data: null, error: { code: UNSUPPORTED, message: `A prévia não simula ${what}.` } });

class Query implements PromiseLike<Answer> {
  private filters: ((row: Row) => boolean)[] = [];
  private max = Infinity;
  private sorts: { column: string; ascending: boolean }[] = [];
  private skip = 0;
  private unknownFilter: string | null = null;
  private write = false;
  constructor(private readonly table: string) {}

  select() { return this; }
  eq(column: string, value: unknown) { this.filters.push((r) => r[column] === value); return this; }
  neq(column: string, value: unknown) { this.filters.push((r) => r[column] !== value); return this; }
  is(column: string, value: unknown) { this.filters.push((r) => (r[column] ?? null) === value); return this; }
  in(column: string, values: unknown[]) { this.filters.push((r) => values.includes(r[column])); return this; }
  ilike(column: string, pattern: string) {
    const needle = pattern.replaceAll("%", "").toLowerCase();
    this.filters.push((r) => String(r[column] ?? "").toLowerCase().includes(needle));
    return this;
  }
  private compare(column: string, test: (a: number) => boolean) {
    this.filters.push((r) => {
      const v = r[column];
      if (v === null || v === undefined) return false;
      return typeof v === "number" ? test(v) : test(String(v).localeCompare(String(this.last)));
    });
  }
  private last: unknown = null;
  gte(column: string, value: unknown) {
    this.last = value;
    if (typeof value === "number") this.filters.push((r) => Number(r[column]) >= value);
    else this.compare(column, (c) => c >= 0);
    return this;
  }
  gt(column: string, value: unknown) {
    this.last = value;
    if (typeof value === "number") this.filters.push((r) => Number(r[column]) > value);
    else this.compare(column, (c) => c > 0);
    return this;
  }
  lte(column: string, value: unknown) {
    this.last = value;
    if (typeof value === "number") this.filters.push((r) => Number(r[column]) <= value);
    else this.compare(column, (c) => c <= 0);
    return this;
  }
  lt(column: string, value: unknown) {
    this.last = value;
    if (typeof value === "number") this.filters.push((r) => Number(r[column]) < value);
    else this.compare(column, (c) => c < 0);
    return this;
  }
  range(from: number, to: number) { this.skip = from; this.max = to - from + 1; return this; }
  order(column: string, options?: { ascending?: boolean }) { this.sorts.push({ column, ascending: options?.ascending !== false }); return this; }
  limit(count: number) { this.max = count; return this; }
  insert() { this.write = true; return this; }
  update() { this.write = true; return this; }
  upsert() { this.write = true; return this; }
  delete() { this.write = true; return this; }

  private rows(): Row[] | null {
    const source = TABLES[this.table];
    if (!source) return null;
    let rows = source.filter((r) => this.filters.every((f) => f(r)));
    if (this.sorts.length) {
      rows = [...rows].sort((a, b) => {
        for (const { column, ascending } of this.sorts) {
          const d = String(a[column] ?? "").localeCompare(String(b[column] ?? ""));
          if (d) return d * (ascending ? 1 : -1);
        }
        return 0;
      });
    }
    return rows.slice(this.skip, this.skip + this.max).map((r) => ({ ...r }));
  }
  private run(single: "none" | "maybe" | "one"): Answer {
    // escrita simulada: sucesso sem guardar; o dado de fixture nunca é alterado
    if (this.unknownFilter) return unsupported(`o filtro ${this.unknownFilter}`);
    if (this.write) return { data: null, error: null };
    const rows = this.rows();
    if (rows === null) return unsupported(`a tabela ${this.table}`);
    if (single === "none") return { data: rows, error: null };
    if (single === "one" && rows.length !== 1) return { data: null, error: { code: "PGRST116", message: "linha não encontrada" } };
    return { data: rows[0] ?? null, error: null };
  }
  maybeSingle() { return Promise.resolve(this.run("maybe")); }
  single() { return Promise.resolve(this.run("one")); }
  then<A = Answer, B = never>(ok?: ((v: Answer) => A | PromiseLike<A>) | null, bad?: ((e: unknown) => B | PromiseLike<B>) | null) {
    return Promise.resolve(this.run("none")).then(ok, bad);
  }
}

export function createPreviewClient() {
  const user = { id: PREVIEW_USER.id, email: PREVIEW_USER.email, is_anonymous: false };
  return {
    from: (table: string) => guard(new Query(table)),
    rpc: (name: string, args: Record<string, unknown> = {}): Promise<Answer> => {
      const handler = RPC[name];
      return Promise.resolve(handler ? { data: handler(args), error: null } : unsupported(`a função ${name}`));
    },
    auth: {
      getUser: async () => ({ data: { user }, error: null }),
      getClaims: async () => ({ data: { claims: { sub: user.id, is_anonymous: false } }, error: null }),
      signInWithPassword: async () => ({ data: { user }, error: null }),
      signOut: async () => ({ error: null }),
      mfa: {
        listFactors: async () => ({ data: { all: [], totp: [] }, error: null }),
        enroll: async () => ({ data: null, error: { code: UNSUPPORTED, message: "A prévia não simula o segundo fator." } }),
        challengeAndVerify: async () => ({ data: null, error: { code: UNSUPPORTED, message: "A prévia não simula o segundo fator." } }),
        unenroll: async () => ({ data: null, error: { code: UNSUPPORTED, message: "A prévia não simula o segundo fator." } }),
      },
    },
  };
}

/** Método de consulta que a prévia não conhece: a consulta inteira passa a responder "não simulado" (nunca ignora o filtro). */
function guard(query: Query): Query {
  return new Proxy(query, {
    get(target, prop, receiver) {
      if (prop in target || typeof prop === "symbol") return Reflect.get(target, prop, receiver);
      return () => {
        (target as unknown as { unknownFilter: string | null }).unknownFilter = String(prop);
        return receiver;
      };
    },
  });
}
