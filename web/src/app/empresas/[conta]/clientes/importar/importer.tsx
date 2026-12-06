"use client";

import { useMemo, useRef, useState } from "react";
import { useT } from "@/lib/i18n/client";
import {
  CHUNK,
  FIELDS,
  MATCH_CHUNK,
  MAX_BYTES,
  MAX_ROWS,
  MAX_SYSTEM,
  exportSkipped,
  parseTable,
  readRows,
  repeatedInFile,
  suggest,
  type Field,
  type Parsed,
  type Table,
  type Verdict,
} from "@/lib/import";
import type { Message } from "@/lib/i18n/translate";
import { checkRows, finishImport, importChunk, startImport, undoImport } from "./actions";

type Entity = { id: string; name: string };
type Checked = Map<number, Verdict>;

const FIELD_LABEL: Record<Field, Message> = { name: "Nome", phone: "Telefone", email: "E-mail", code: "Código no sistema anterior", skip: "Ignorar" };
const PROBLEM: Record<NonNullable<Parsed["problem"]>, Message> = {
  sem_nome: "Sem nome",
  nome_grande: "Nome grande demais",
  email_invalido: "E-mail inválido",
  telefone_grande: "Telefone grande demais",
  telefone_cientifico: "Telefone virou notação científica no Excel: formate a coluna como texto",
  codigo_grande: "Código grande demais",
};
const VERDICT: Record<Verdict, Message> = {
  novo: "Novo",
  repetido_na_planilha: "Repetido na planilha",
  ja_existe: "Já existe",
  pelo_codigo: "Já existe, reconhecido pelo código",
  so_telefone: "Mesmo telefone de outro cliente",
  recusado: "Com problema",
};

function download(name: string, text: string) {
  const url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}

export function Importer({ tenant, entities }: { tenant: string; entities: Entity[] }) {
  const t = useT();
  const [text, setText] = useState("");
  const [source, setSource] = useState("");
  const [system, setSystem] = useState("");
  const [table, setTable] = useState<Table | null>(null);
  const [mapping, setMapping] = useState<Field[]>([]);
  const [entity, setEntity] = useState(entities.length === 1 ? entities[0]!.id : "");
  const [checked, setChecked] = useState<Checked | null>(null);
  const [busy, setBusy] = useState<Message | null>(null);
  const [error, setError] = useState<Message | null>(null);
  const [fill, setFill] = useState(false);
  const [done, setDone] = useState<{ id: string; created: number; skipped: number; filled?: number; undone?: { removed: number; kept: number } } | null>(null);
  const pending = useRef<string | null>(null);

  const load = (content: string, name: string) => {
    setError(null);
    setChecked(null);
    setDone(null);
    const parsed = parseTable(content);
    if (parsed.rows.length === 0) {
      setTable(null);
      setError("Não encontrei linhas de clientes nesta planilha.");
      return;
    }
    if (parsed.rows.length > MAX_ROWS) {
      setTable(null);
      setError("A planilha passa de 20.000 linhas. Divida em mais de um arquivo.");
      return;
    }
    setSource(name);
    setTable(parsed);
    setMapping(suggest(parsed));
  };

  const rows = useMemo(() => (table ? readRows(table, mapping) : []), [table, mapping]);
  const repeated = useMemo(() => repeatedInFile(rows), [rows]);
  const hasName = mapping.includes("name");
  const hasCode = mapping.includes("code");
  const needsSystem = hasCode && system.trim() === "";

  const verdicts: Checked = useMemo(() => {
    const out: Checked = new Map();
    for (const row of rows) {
      const found = checked?.get(row.line);
      out.set(row.line, row.problem ? "recusado" : repeated.has(row.line) ? "repetido_na_planilha" : (found ?? "novo"));
    }
    return out;
  }, [rows, repeated, checked]);

  const count = (verdict: Verdict) => [...verdicts.values()].filter((v) => v === verdict).length;
  const sendable = rows.filter((r) => ["novo", "so_telefone"].includes(verdicts.get(r.line) ?? ""));
  // com «completar», quem já existe e traz telefone ou e-mail também vai: o banco só preenche campo vazio
  const completable = fill ? rows.filter((r) => ["ja_existe", "pelo_codigo"].includes(verdicts.get(r.line) ?? "") && (r.phone || r.email)) : [];
  const toSend = [...sendable, ...completable].sort((a, b) => a.line - b.line);

  async function check() {
    setError(null);
    setBusy("Conferindo todas as linhas…");
    const found: Checked = new Map();
    const candidates = rows.filter((r) => !r.problem && !repeated.has(r.line));
    for (let i = 0; i < candidates.length; i += MATCH_CHUNK) {
      const part = candidates.slice(i, i + MATCH_CHUNK);
      const answer = await checkRows(tenant, part.map(({ name, phone, email, code }) => ({ name, phone, email, code })), hasCode ? system.trim() : null);
      if (!answer.ok) {
        setBusy(null);
        setError(answer.reason === "negado" ? "Seu acesso não permite importar clientes." : "Não foi possível conferir. Tente de novo.");
        return;
      }
      for (const m of answer.matches) {
        const line = part[m.ord - 1]?.line;
        if (line) found.set(line, m.by === "phone" ? "so_telefone" : m.by === "code" ? "pelo_codigo" : "ja_existe");
      }
    }
    setChecked(found);
    setBusy(null);
  }

  async function run() {
    if (!entity || toSend.length === 0 || !table) return;
    setError(null);
    const started = await startImport(tenant, source || "Planilha", rows.length, system.trim() || null);
    if (!started.ok) {
      setError(started.reason === "negado" ? "Seu acesso não permite importar clientes." : "Não foi possível começar a importação.");
      return;
    }
    pending.current = started.id;
    let created = 0;
    let filled = 0;
    for (let i = 0; i < toSend.length; i += CHUNK) {
      setBusy("Importando… {done} de {total}");
      const part = toSend.slice(i, i + CHUNK).map(({ name, phone, email, code }) => ({ name, phone, email, code }));
      const answer = await importChunk(tenant, started.id, entity, part, fill);
      if (!answer.ok) {
        setBusy(null);
        setError("A importação parou no meio. O que já entrou pode ser desfeito abaixo.");
        setDone({ id: started.id, created, skipped: rows.length - created, filled });
        return;
      }
      created += answer.created;
      filled += answer.filled;
    }
    const skipped = rows.length - created;
    await finishImport(tenant, started.id, skipped);
    setBusy(null);
    setDone({ id: started.id, created, skipped, filled });
  }

  async function undo() {
    if (!done) return;
    setBusy("Desfazendo…");
    const answer = await undoImport(tenant, done.id);
    setBusy(null);
    if (!answer.ok) {
      setError("Não foi possível desfazer.");
      return;
    }
    setDone({ ...done, undone: { removed: answer.removed, kept: answer.kept } });
  }

  function saveSkipped() {
    const list = rows
      .filter((r) => (verdicts.get(r.line) ?? "novo") !== "novo" && verdicts.get(r.line) !== "so_telefone")
      .map((r) => ({
        line: r.line,
        name: r.name,
        phone: r.phone,
        email: r.email,
        reason: t(r.problem ? PROBLEM[r.problem] : VERDICT[verdicts.get(r.line) ?? "novo"]),
      }));
    download("linhas-que-ficaram-de-fora.csv", exportSkipped(list));
  }

  const progress = busy?.startsWith("Importando") ? undefined : undefined;
  void progress;

  return (
    <div className="stack">
      <section className="card" aria-label={t("Enviar a planilha")}>
        <h2>{t("1. Envie a planilha como ela é")}</h2>
        <p className="muted">
          {t("Serve CSV de qualquer sistema, com ou sem título nas colunas. Do Excel, salve como CSV ou copie as células e cole abaixo. Não precisa de modelo.")}
        </p>
        <label>
          {t("Arquivo da planilha")}
          <input
            type="file"
            accept=".csv,.tsv,.txt,text/csv,text/plain"
            onChange={async (event) => {
              const file = event.currentTarget.files?.[0];
              if (!file) return;
              if (file.size > MAX_BYTES) {
                setTable(null);
                setError("O arquivo passa de 5 MB. Divida em mais de um arquivo.");
                return;
              }
              load(await file.text(), file.name);
            }}
          />
        </label>
        <label>
          {t("Ou cole aqui")}
          <textarea
            rows={4}
            value={text}
            onChange={(event) => setText(event.currentTarget.value)}
            onBlur={() => text.trim() && load(text, "Texto colado")}
          />
        </label>
      </section>

      {error ? (
        <p role="alert" className="error">
          {t(error)}
        </p>
      ) : null}

      {table ? (
        <section className="card" aria-label={t("Conferir")}>
          <h2>{t("2. Confira as colunas")}</h2>
          <p className="muted">{t("{count} linhas lidas.", { count: rows.length })}</p>
          <ul>
            {mapping.map((field, c) => (
              <li key={c}>
                <label>
                  {table.header?.[c] || t("Coluna {n}", { n: c + 1 })}{" "}
                  <span className="muted">{table.rows.slice(0, 2).map((r) => r[c]).filter(Boolean).join(" · ")}</span>
                  <select
                    value={field}
                    onChange={(event) => {
                      const next = [...mapping];
                      next[c] = event.currentTarget.value as Field;
                      setMapping(next);
                      setChecked(null);
                    }}
                  >
                    {FIELDS.map((f) => (
                      <option key={f} value={f}>
                        {t(FIELD_LABEL[f])}
                      </option>
                    ))}
                  </select>
                </label>
              </li>
            ))}
          </ul>
          <label>
            {t("Sistema de onde vêm os clientes (opcional; obrigatório se a planilha tem código)")}
            <input
              type="text"
              maxLength={MAX_SYSTEM}
              value={system}
              onChange={(event) => {
                setSystem(event.currentTarget.value);
                setChecked(null);
              }}
            />
          </label>
          {needsSystem ? (
            <p role="alert" className="error">
              {t("Informe o sistema de origem para guardar o código dos clientes.")}
            </p>
          ) : null}
          {!hasName ? (
            <p role="alert" className="error">
              {t("Escolha qual coluna é o nome do cliente.")}
            </p>
          ) : (
            <>
              {entities.length > 1 ? (
                <label>
                  {t("Empresa")}
                  <select value={entity} onChange={(event) => setEntity(event.currentTarget.value)}>
                    <option value="" disabled />
                    {entities.map((e) => (
                      <option key={e.id} value={e.id}>
                        {e.name}
                      </option>
                    ))}
                  </select>
                </label>
              ) : null}
              <button type="button" disabled={busy !== null || needsSystem} onClick={check}>
                {t("Conferir todas as linhas")}
              </button>
            </>
          )}
        </section>
      ) : null}

      {table && hasName ? (
        <section className="card" aria-label={t("Resultado da conferência")}>
          <h2>{t("3. Veja o que vai acontecer")}</h2>
          <ul>
            <li>
              {t("Novos")}: <strong>{count("novo")}</strong>
            </li>
            <li>
              {t("Mesmo telefone de outro cliente (entram do mesmo jeito)")}: <strong>{count("so_telefone")}</strong>
            </li>
            <li>
              {t("Já existem (ficam de fora)")}: <strong>{checked ? count("ja_existe") : "—"}</strong>
            </li>
            {hasCode ? (
              <li>
                {t("Reconhecidos pelo código do sistema anterior (ficam de fora)")}: <strong>{checked ? count("pelo_codigo") : "—"}</strong>
              </li>
            ) : null}
            <li>
              {t("Repetidos na planilha (ficam de fora)")}: <strong>{count("repetido_na_planilha")}</strong>
            </li>
            <li>
              {t("Com problema (ficam de fora)")}: <strong>{count("recusado")}</strong>
            </li>
          </ul>
          {rows.filter((r) => r.problem).slice(0, 10).map((r) => (
            <p key={r.line} className="muted">
              {t("Linha {n}", { n: r.line })}: {t(PROBLEM[r.problem!])}
            </p>
          ))}
          {rows.length - sendable.length > 0 ? (
            <button type="button" onClick={saveSkipped}>
              {t("Baixar as linhas que ficam de fora, com o motivo")}
            </button>
          ) : null}
          <label>
            <input type="checkbox" checked={fill} onChange={(e) => setFill(e.target.checked)} />{" "}
            {t("Completar telefone e e-mail vazios de quem já existe (nunca troca o que já está preenchido)")}
          </label>
          {!checked ? <p className="muted">{t("Confira as linhas antes de importar: assim nenhum cadastro repetido entra.")}</p> : null}
          <button type="button" disabled={busy !== null || !checked || !entity || toSend.length === 0 || done !== null} onClick={run}>
            {t("Importar {count} clientes", { count: toSend.length })}
          </button>
        </section>
      ) : null}

      {busy ? (
        <p role="status" aria-live="polite">
          {t(busy, { done: "…", total: toSend.length })}
        </p>
      ) : null}

      {done ? (
        <section className="card" aria-label={t("Importação concluída")} role="status">
          {done.undone ? (
            <p>
              {t("Importação desfeita: {removed} removidos. {kept} ficaram porque já tinham atendimento registrado.", done.undone)}
            </p>
          ) : (
            <>
              <h2>{t("Importação concluída")}</h2>
              <p>{t("{created} clientes cadastrados; {skipped} linhas ficaram de fora.", { created: done.created, skipped: done.skipped })}</p>
              {done.filled ? <p>{t("{filled} cadastros existentes foram completados.", { filled: done.filled })}</p> : null}
              <button type="button" disabled={busy !== null} onClick={undo}>
                {t("Desfazer esta importação")}
              </button>
            </>
          )}
        </section>
      ) : null}
    </div>
  );
}
