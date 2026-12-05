"""Reprova sabotagem que aponta para código já substituído.

Uma função recriada (`create or replace function`) em migração posterior torna morto o trecho
antigo: a sabotagem nele nunca é detectada e a proteção nova fica sem prova. Esta conferência
roda no CI e à mão (`python3 tools/audit/dead_check.py`). Para cada sabotagem:
  1. o arquivo existe e o trecho aparece exatamente uma vez;
  2. se o trecho está dentro de uma função, nenhuma migração posterior recria essa função.
Saída 0 = tudo vivo; 1 = lista o que reapontar (nome, arquivo e a migração que substituiu).
"""
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
DEF = re.compile(r"create\s+(?:or\s+replace\s+)?function\s+([\w\".]+)\s*\(", re.I)
QUOTE = re.compile(r"\$[A-Za-z_]*\$")


def args_count(text, start):
    """Número de parâmetros da assinatura que abre em `start` (o parêntese já consumido)."""
    depth, count, seen = 1, 0, False
    for ch in text[start:]:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
            if depth == 0:
                break
        elif ch == "," and depth == 1:
            count += 1
        elif not ch.isspace():
            seen = True
    return count + 1 if seen else 0


def definitions(text):
    """(chave, início, fim) de cada função criada no texto."""
    found = []
    for d in DEF.finditer(text):
        name = d.group(1).replace('"', "").lower()
        if "." not in name:
            name = "public." + name
        key = (name, args_count(text, d.end()))
        q = QUOTE.search(text, d.end())
        end = len(text)
        if q:
            close = text.find(q.group(0), q.end())
            end = close if close >= 0 else len(text)
        found.append((key, d.start(), end))
    return found


def main():
    ns = {}
    exec(compile((HERE / "mutations.py").read_text(), "mutations.py", "exec"), ns)
    muts = ns["M"]
    migrations = sorted((ROOT / "supabase" / "migrations").glob("*.sql"))
    texts = {p.relative_to(ROOT).as_posix(): p.read_text() for p in migrations}
    defs = {p: definitions(t) for p, t in texts.items()}
    order = list(texts)
    problems = []
    for name, (path, old, _new) in muts.items():
        if path not in texts:
            if not (ROOT / path).exists():
                problems.append(f"{name}: arquivo {path} não existe")
            continue
        text = texts[path]
        if text.count(old) != 1:
            problems.append(f"{name}: o trecho aparece {text.count(old)} vez(es) em {path} (precisa de 1)")
            continue
        pos = text.index(old)
        inside = [k for k, a, b in defs[path] if a <= pos < b]
        for key in inside:
            for later in order[order.index(path) + 1:]:
                if any(k == key for k, _a, _b in defs[later]):
                    problems.append(f"{name}: {key[0]} foi recriada em {later}; reaponte para a versão nova")
                    break
    for p in problems:
        print("MORTA:", p)
    print(f"sabotagens vivas: {len(muts) - len(problems)} de {len(muts)}")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
