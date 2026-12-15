#!/usr/bin/env python3
"""Extrai do código da aplicação (web/src de uma pasta) o que ela exige do banco: funções chamadas por `.rpc("nome", {args})`
com os nomes dos argumentos passados, e tabelas lidas por `.from("tabela")` com as colunas do `.select("...")` quando literais.
Saída: JSON. Usado por docs/CONTROLE_DE_IMPLANTACAO.md §8.18 e por tools/rollback_compat_sql.py (consulta somente leitura no banco)."""
import json, pathlib, re, sys

root = pathlib.Path(sys.argv[1]) / "web" / "src"
rpcs, tables = {}, {}

def match_brace(s, i):
    d = 0
    for j in range(i, len(s)):
        if s[j] == "{": d += 1
        elif s[j] == "}":
            d -= 1
            if d == 0: return j
    return len(s)

for f in sorted(root.rglob("*.ts*")):
    s = f.read_text(encoding="utf-8")
    for m in re.finditer(r'\.rpc\(\s*"([a-z_0-9]+)"\s*(?:,\s*(\{)?)?', s):
        name, brace = m.group(1), m.group(2)
        keys = set()
        if brace:
            end = match_brace(s, m.end() - 1)
            body = s[m.end() - 1:end + 1]
            depth, cur = 0, []
            # só as chaves do primeiro nível do objeto
            top = []
            d = 0
            for ch in body:
                if ch in "{[(": d += 1
                if ch in "}])": d -= 1
                top.append(ch if d <= 1 else " ")
            keys = set(re.findall(r'(?:^|[{,\s])([a-z_][a-z_0-9]*)\s*(?::|,|\})', "".join(top)))
            keys = {k for k in keys if k.startswith("p_")}
        e = rpcs.setdefault(name, {"args": set(), "dynamic": False, "files": set()})
        e["args"] |= keys
        e["files"].add(str(f.relative_to(root)))
        if not brace and ',' in s[m.end() - 1:m.end() + 2]:
            e["dynamic"] = True
    for m in re.finditer(r'\.from\(\s*"([a-z_0-9]+)"\s*\)\s*\.select\(\s*"([^"]*)"', s):
        cols = {c.strip().split(":")[-1].split("(")[0].strip() for c in re.split(r",", m.group(2)) if c.strip() and "(" not in c}
        tables.setdefault(m.group(1), set()).update(c for c in cols if re.fullmatch(r"[a-z_0-9]+", c))
    for m in re.finditer(r'\.from\(\s*"([a-z_0-9]+)"\s*\)', s):
        tables.setdefault(m.group(1), set())
json.dump({"rpcs": {k: {"args": sorted(v["args"]), "dynamic": v["dynamic"], "files": sorted(v["files"])[:2]} for k, v in sorted(rpcs.items())},
           "tables": {k: sorted(v) for k, v in sorted(tables.items())}}, sys.stdout, ensure_ascii=False, indent=1)
