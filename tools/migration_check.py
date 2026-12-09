#!/usr/bin/env python3
"""Trava das migrações do banco. O que entra na branch principal é aplicado pelo Supabase.

    migration_check.py             confere a pasta `supabase/migrations`
    migration_check.py gate BASE   confere também a mudança em relação a BASE

Regras:
- só arquivos `AAAAMMDDHHMMSS_nome.sql`, com versões que não se repetem;
- migração que já existe em BASE não muda nem sai: já foi, ou será, aplicada;
- exceção única, só de nome: `supabase/realigned.json` ({"antigo.sql": "novo.sql"}) autoriza trocar a versão do arquivo
  para a que o banco hospedado registrou, desde que o conteúdo seja idêntico byte a byte ao de BASE (nada é reaplicado);
- migração nova vem com versão maior que todas as de BASE (senão o Supabase a recusa ou pula);
- migração que apaga, renomeia ou desliga proteção precisa dizer, num comentário
  `-- risco: ...`, o que se perde e como desfazer.
"""
import json
import pathlib
import re
import subprocess
import sys

FOLDER = "supabase/migrations"
REALIGNED = "supabase/realigned.json"
NAME = re.compile(r"(\d{14})_[a-z0-9_]+\.sql")
RISK = re.compile(r"^--[ \t]*risco:[ \t]*\S.{19,}$", re.M)
# comentário, texto entre aspas ou corpo entre cifrões: o que dentro deles houver não separa comandos
TOKEN = re.compile(r"--[^\n]*|/\*.*?\*/|'(?:[^']|'')*'|\"(?:[^\"]|\"\")*\"|(\$(?:[A-Za-z_]\w*)?\$).*?\1|;", re.S)
FUNCTION = re.compile(r"create\s+(?:or\s+replace\s+)?(?:function|procedure)\b")
DANGER = re.compile(
    r"\bdrop\s+(?:table|schema|column|type|view|materialized|database|constraint|policy|trigger|function"
    r"|procedure|index|role|sequence|extension|domain|owned)\b"
    r"|\btruncate\s+(?!(?:on|or)\b)[\w\"%]"
    r"|\bdelete\s+from\b"
    r"|\bdisable\s+(?:row\s+level\s+security|trigger|rule)\b"
    r"|\bno\s+force\s+row\s+level\s+security\b"
    r"|^alter\b.*\b(?:drop|rename)\b", re.S)


def statements(sql):
    """Comandos de topo, sem comentários, em minúsculas."""
    parts, current, last = [], [], 0
    for match in TOKEN.finditer(sql):
        current.append(sql[last:match.start()])
        last = match.end()
        text = match.group(0)
        if text == ";":
            parts.append("".join(current))
            current = []
        elif text.startswith(("--", "/*")):
            current.append(" ")
        else:
            current.append(text)
    parts.append("".join(current) + sql[last:])
    return [p.strip().lower() for p in parts if p.strip()]


def dangers(sql):
    """Comandos que apagam, renomeiam ou desligam proteção. Corpo de função não roda na migração."""
    found = []
    for statement in statements(sql):
        if not FUNCTION.match(statement) and DANGER.search(statement):
            found.append(" ".join(statement.split())[:80])
    return found


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True).stdout


def folder_errors(root):
    errors, seen = [], {}
    folder = root / FOLDER
    for path in sorted(folder.iterdir()) if folder.is_dir() else []:
        match = NAME.fullmatch(path.name)
        if not match or not path.is_file() or path.is_symlink():
            errors.append(f"{path.name}: não é uma migração `AAAAMMDDHHMMSS_nome.sql`")
        elif match.group(1) in seen:
            errors.append(f"{path.name}: versão repetida de {seen[match.group(1)]}")
        else:
            seen[match.group(1)] = path.name
    return errors


def realigned(root):
    file = root / REALIGNED
    if not file.is_file():
        return {}
    data = json.loads(file.read_text(encoding="utf-8"))
    ok = isinstance(data, dict) and all(NAME.fullmatch(k) and NAME.fullmatch(v) for k, v in data.items())
    return data if ok else {}


def gate_errors(root, base):
    _git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")  # base desconhecida reprova
    listed = _git("ls-tree", "-r", "--name-only", "-z", base, "--", FOLDER).decode("utf-8")
    old = [p for p in listed.split("\0") if p]
    errors = []
    mapping = realigned(root)
    moved = set()
    for path in old:
        file = root / path
        target = mapping.get(pathlib.PurePosixPath(path).name)
        if not file.is_file() and target:
            new = root / FOLDER / target
            if new.is_file() and new.read_bytes() == _git("show", f"{base}:{path}") and f"{FOLDER}/{target}" not in old:
                moved.add(f"{FOLDER}/{target}")
            else:
                errors.append(f"{path}: só pode mudar de nome para {target} com o conteúdo idêntico")
        elif not file.is_file():
            errors.append(f"{path}: migração removida ou renomeada")
        elif file.read_bytes() != _git("show", f"{base}:{path}"):
            errors.append(f"{path}: migração já integrada foi alterada; crie um arquivo novo")
    versions = [m.group(1) for p in old if (m := NAME.fullmatch(pathlib.PurePosixPath(p).name))]
    newest = max(versions, default="")
    folder = root / FOLDER
    for file in sorted(folder.glob("*.sql")) if folder.is_dir() else []:
        path = f"{FOLDER}/{file.name}"
        if path in old or path in moved:
            continue
        if file.name[:14] <= newest:
            errors.append(f"{path}: versão anterior à última integrada ({newest})")
        sql = file.read_text(encoding="utf-8")
        risky = dangers(sql)
        if risky and not RISK.search(sql):
            errors.append(f"{path}: muda ou apaga algo sem o comentário `-- risco:` ({risky[0]})")
    return errors


def main(argv):
    if argv and not (len(argv) == 2 and argv[0] == "gate"):
        print(__doc__)
        return 2
    root = pathlib.Path.cwd()
    errors = folder_errors(root) + (gate_errors(root, argv[1]) if argv else [])
    for error in errors:
        print(f"ERRO: {error}")
    print(f"migrações: {len(errors)} problema(s)")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
