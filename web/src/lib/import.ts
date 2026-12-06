/**
 * Leitura de planilha de clientes (CSV, ponto e vírgula ou texto colado do Excel).
 * Roda no navegador: o arquivo só sai da máquina quando a pessoa confirma. Nada aqui decide acesso; o banco confere de novo.
 */
export const MAX_BYTES = 5 * 1024 * 1024;
export const MAX_ROWS = 20_000;
export const CHUNK = 500;
export const MATCH_CHUNK = 1000;

export type Table = { header: string[] | null; rows: string[][] };
export type Field = "name" | "phone" | "email" | "code" | "skip";
export const FIELDS: Field[] = ["name", "phone", "email", "code", "skip"];
export const MAX_CODE = 120;
export const MAX_SYSTEM = 80;

/** Separa linhas e células; respeita aspas, vírgulas e quebras de linha dentro de aspas, BOM e CRLF. */
export function parseTable(input: string): Table {
  let text = input.replace(/^﻿/, "");
  if (text.trim() === "") return { header: null, rows: [] };
  const first = text.split(/\r\n|\n|\r/, 1)[0] ?? "";
  const count = (ch: string) => first.split(ch).length - 1;
  const delimiter = [";", "\t", ","].reduce((best, ch) => (count(ch) > count(best) ? ch : best), ",");
  const rows: string[][] = [];
  let row: string[] = [];
  let cell = "";
  let quoted = false;
  text += "\n";
  for (let i = 0; i < text.length; i++) {
    const ch = text[i]!;
    if (quoted) {
      if (ch === '"' && text[i + 1] === '"') {
        cell += '"';
        i++;
      } else if (ch === '"') quoted = false;
      else cell += ch;
    } else if (ch === '"' && cell === "") quoted = true;
    else if (ch === delimiter) {
      row.push(cell);
      cell = "";
    } else if (ch === "\n" || ch === "\r") {
      if (ch === "\r" && text[i + 1] === "\n") i++;
      row.push(cell);
      cell = "";
      if (row.some((value) => value.trim() !== "")) rows.push(row);
      row = [];
    } else cell += ch;
  }
  const dataLike = (c: string) => /@/.test(c) || c.replace(/\D/g, "").length >= 8;
  const looksLikeHeader = (cells: string[]) => cells.some((c) => guess(c) !== "skip") && !cells.some(dataLike);
  const head = rows[0];
  return head && looksLikeHeader(head) ? { header: head.map((c) => c.trim()), rows: rows.slice(1) } : { header: null, rows };
}

const plain = (value: string) =>
  value.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().replace(/[^a-z0-9]+/g, " ").trim();

const WORDS: Record<Exclude<Field, "skip">, string[]> = {
  name: ["nome", "name", "cliente", "razao social", "nome completo", "nome do cliente", "full name", "contato", "responsavel"],
  phone: ["telefone", "celular", "fone", "whatsapp", "tel", "phone", "mobile", "contato telefone", "telefone celular", "cel"],
  email: ["email", "e mail", "e-mail", "mail", "correio eletronico"],
  code: ["codigo", "cod", "id", "id cliente", "id do cliente", "codigo cliente", "codigo do cliente", "cod cliente", "matricula", "codigo anterior", "codigo antigo"],
};

/** Qual campo uma coluna parece ser, pelo título. */
export function guess(title: string): Field {
  const key = plain(title);
  if (!key) return "skip";
  for (const field of ["email", "phone", "code", "name"] as const) {
    if (WORDS[field].some((word) => key === plain(word))) return field;
  }
  for (const field of ["email", "phone", "code", "name"] as const) {
    if (WORDS[field].some((word) => key.includes(plain(word)) && plain(word).length >= 4)) return field;
  }
  return "skip";
}

/** Sugestão de mapeamento: pelo título; sem título, pelo conteúdo das primeiras linhas. */
export function suggest(table: Table): Field[] {
  const width = Math.max(table.header?.length ?? 0, ...table.rows.slice(0, 50).map((r) => r.length), 0);
  const chosen: Field[] = [];
  const taken = new Set<Field>();
  for (let c = 0; c < width; c++) {
    let field: Field = table.header ? guess(table.header[c] ?? "") : byContent(table.rows.slice(0, 50).map((r) => r[c] ?? ""));
    if (field !== "skip" && taken.has(field)) field = "skip"; // duas colunas iguais: vale a primeira
    if (field !== "skip") taken.add(field);
    chosen.push(field);
  }
  if (!taken.has("name") && width > 0) {
    // sem título de nome: a primeira coluna que não é e-mail nem telefone
    const idx = chosen.findIndex((f) => f === "skip");
    if (idx >= 0) chosen[idx] = "name";
  }
  return chosen;
}

function byContent(values: string[]): Field {
  const filled = values.filter((v) => v.trim() !== "");
  if (filled.length === 0) return "skip";
  const share = (test: (v: string) => boolean) => filled.filter(test).length / filled.length;
  if (share((v) => /^[^\s@]+@[^\s@]+$/.test(v.trim())) > 0.6) return "email";
  if (share((v) => v.replace(/\D/g, "").length >= 8 && /^[\d\s()+\-.]+$/.test(v.trim())) > 0.6) return "phone";
  if (share((v) => /\p{L}/u.test(v)) > 0.6) return "name";
  return "skip";
}

export type Parsed = {
  /** posição da linha na planilha (1 = primeira linha de dados) */
  line: number;
  name: string;
  phone: string;
  email: string;
  /** código do cliente no sistema de origem; vazio se a planilha não traz */
  code: string;
  /** o que impede de importar; vazio quando a linha está boa */
  problem: Problem | null;
  /** o que merece atenção mas não impede */
  warning: Warning | null;
};
export type Problem = "sem_nome" | "nome_grande" | "email_invalido" | "telefone_grande" | "telefone_cientifico" | "codigo_grande";
export type Warning = "telefone_curto";

const SCIENTIFIC = /^\d+([.,]\d+)?e\+?\d+$/i;

/** Aplica o mapeamento e confere cada linha com as mesmas regras do cadastro. */
export function readRows(table: Table, mapping: Field[]): Parsed[] {
  const at = (field: Field) => mapping.indexOf(field);
  const [n, p, e, k] = [at("name"), at("phone"), at("email"), at("code")];
  return table.rows.map((cells, index) => {
    const name = (n >= 0 ? (cells[n] ?? "") : "").replace(/\s+/g, " ").trim();
    const phone = (p >= 0 ? (cells[p] ?? "") : "").trim();
    const email = (e >= 0 ? (cells[e] ?? "") : "").trim();
    const code = (k >= 0 ? (cells[k] ?? "") : "").trim();
    let problem: Problem | null = null;
    let warning: Warning | null = null;
    if (!name) problem = "sem_nome";
    else if (name.length > 200) problem = "nome_grande";
    else if (email && (email.length > 254 || !/^[^\s@]+@[^\s@]+$/.test(email))) problem = "email_invalido";
    else if (phone && SCIENTIFIC.test(phone)) problem = "telefone_cientifico"; // o Excel estragou o número
    else if (phone.length > 40) problem = "telefone_grande";
    else if (code.length > MAX_CODE) problem = "codigo_grande";
    else if (phone && phone.replace(/\D/g, "").length < 8) warning = "telefone_curto";
    return { line: index + 1, name, phone, email, code, problem, warning };
  });
}

const key = (value: string) => value.trim().toLowerCase();
const digits = (value: string) => {
  const d = value.replace(/\D/g, "");
  return d.length >= 8 ? d.slice(-11) : "";
};

/** Linhas repetidas dentro da própria planilha: vale a primeira, as outras ficam de fora (nunca juntadas). */
export function repeatedInFile(rows: Parsed[]): Set<number> {
  const seen = new Set<string>();
  const repeated = new Set<number>();
  for (const row of rows) {
    if (row.problem) continue;
    const keys = [
      row.code ? `c:${key(row.code)}` : "",
      row.email ? `e:${key(row.email)}` : "",
      digits(row.phone) ? `p:${digits(row.phone)}|${key(row.name).replace(/\s+/g, " ")}` : "",
      !row.email && !digits(row.phone) ? `n:${key(row.name).replace(/\s+/g, " ")}` : "",
    ].filter(Boolean);
    if (keys.some((k) => seen.has(k))) repeated.add(row.line);
    else keys.forEach((k) => seen.add(k));
  }
  return repeated;
}

export type Verdict = "novo" | "repetido_na_planilha" | "ja_existe" | "pelo_codigo" | "so_telefone" | "recusado";

/** Texto do arquivo para baixar as linhas que ficaram de fora, já com o motivo (o Excel abre sem trocar acentos). */
export function exportSkipped(rows: { line: number; name: string; phone: string; email: string; reason: string }[]): string {
  const safe = (v: string) => {
    const guard = /^[=+\-@\t\r]/.test(v) ? `'${v}` : v; // planilha não executa o que veio de fora
    return /[",;\n\r]/.test(guard) ? `"${guard.replace(/"/g, '""')}"` : guard;
  };
  const lines = [["linha", "nome", "telefone", "email", "motivo"], ...rows.map((r) => [String(r.line), r.name, r.phone, r.email, r.reason])];
  return `﻿${lines.map((l) => l.map(safe).join(";")).join("\r\n")}\r\n`;
}
