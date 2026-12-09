#!/usr/bin/env python3
"""Auditoria por sabotagem: retira uma proteção por vez e exige que algum teste reprove.

    python3 tools/audit/audit.py --all                  todas as proteções
    python3 tools/audit/audit.py --affected origin/main só as atingidas pelo que mudou desde a base
    python3 tools/audit/audit.py --only "nome" ...      proteções escolhidas
    ... --shard 2/4                                     uma parte da seleção, para rodar em paralelo

Cada proteção roda primeiro o teste que já a detectou (`detectors.json`); se ele não reprovar, o
arquivo dele e por fim a suíte inteira. Sai com erro se alguma proteção passar sem ser notada, se a
sabotagem quebrar o SQL (não prova nada) ou se o trecho dela não existir mais no código.
"""
import argparse
import ast
import concurrent.futures as futures
import json
import os
import pathlib
import re
import shutil
import subprocess
import sys
import tempfile
import time

HERE = pathlib.Path(__file__).resolve().parent
ROOT = HERE.parents[1]
COPIED = ("db", "supabase", "tests", "tools", "contracts")
# Testes de contrato leem o código das telas (rotas e RPCs literais). Sem isto, o isolamento reprovava esses testes em
# qualquer sabotagem e a “detecção” era falsa. Só `web/src`: node_modules e builds não entram.
COPIED_WEB = (("web", "src"),)
DETECTORS = HERE / "detectors.json"
# Sabotagens que nenhum teste pega hoje (dívida registrada, com motivo). Sobrevivente fora da lista reprova; sobrevivente da
# lista que passa a ser detectado também reprova, para a lista só diminuir. Nasceu quando o isolamento ganhou `web/src`:
# antes, o sobrevivente era "detectado" por um teste de rota que sempre reprovava no isolamento, e a falha ficava escondida.
SURVIVORS = HERE / "known_survivors.json"
# mudança aqui altera o resultado de qualquer proteção: confere todas
GLOBAL_FILES = ("tests/conftest.py", "tests/remote.py", "tests/pytest.ini", "tools/test_db.sh",
                "tools/schema_check.py", "tools/secret_scan.py", "tools/migration_check.py", "tools/audit/audit.py", "tools/requirements-test.txt",
                ".github/workflows/auditoria.yml")


def load_mutations(source):
    namespace = {}
    exec(compile(source, "mutations.py", "exec"), namespace)
    return namespace["M"]


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], check=True, capture_output=True,
                          text=True).stdout


# ───────────────────────── seleção do que foi atingido ─────────────────────────

def changed_lines(base, path):
    """Linhas (na versão atual) tocadas desde a base; remoção conta na posição em que estava."""
    lines = set()
    for hunk in re.finditer(r"^@@ -\S+ \+(\d+)(?:,(\d+))? @@", git("diff", "-U0", base, "--", path), re.M):
        first, count = int(hunk.group(1)), int(hunk.group(2) or 1)
        lines.update(range(first, first + count) if count else (first, first + 1))
    return lines


def statements(text):
    """Intervalos de linhas de cada comando de topo do SQL; o corpo entre $$ não divide."""
    spans, start, inside = [], 1, False
    for number, line in enumerate(text.split("\n"), 1):
        code = line if inside else line.split("--")[0]
        if code.count("$$") % 2:
            inside = not inside
        if not inside and code.rstrip().endswith(";"):
            spans.append((start, number))
            start = number + 1
    spans.append((start, text.count("\n") + 1))
    return spans


def test_spans(text):
    return {node.name: range(min([node.lineno] + [d.lineno for d in node.decorator_list]), node.end_lineno + 1)
            for node in ast.parse(text).body if isinstance(node, ast.FunctionDef)}


def imports_closure(file):
    """O arquivo de teste e todos os que importam dele, direta ou indiretamente."""
    sources = {p.stem: p.read_text(encoding="utf-8") for p in (ROOT / "tests").glob("test_*.py")}
    found = {file.removesuffix(".py")}
    while True:
        more = {n for n, text in sources.items()
                if any(re.search(rf"^(from {m}\b|import {m}\b)", text, re.M) for m in found)}
        if more <= found:
            return {f"{n}.py" for n in found}
        found |= more


def affected(mutations, detectors, base, notes):
    base = git("merge-base", base, "HEAD").strip()
    changed = set(git("diff", "--name-only", base).split())
    if changed & set(GLOBAL_FILES):
        return set(mutations), "mudou a base dos testes ou a própria auditoria"
    selected, before = set(), {}
    if "tools/audit/mutations.py" in changed:
        try:
            before = load_mutations(git("show", f"{base}:tools/audit/mutations.py"))
        except subprocess.CalledProcessError:
            pass  # ainda não existia na base
        selected |= {name for name, value in mutations.items() if before.get(name) != value}
    cache = {}
    for name, (path, old, _new) in mutations.items():
        if path in changed:
            if path not in cache:
                text = (ROOT / path).read_text(encoding="utf-8")
                cache[path] = text, statements(text), changed_lines(base, path)
            text, spans, touched = cache[path]
            if text.count(old) != 1:
                selected.add(name)  # trecho obsoleto: a execução reprova e diz qual
                continue
            at = text.index(old)
            first = text.count("\n", 0, at) + 1
            last = first + old.rstrip("\n").count("\n")
            if any(a <= last and first <= b and any(a <= n <= b for n in touched) for a, b in spans):
                selected.add(name)
    # o teste que detecta mudou, saiu ou depende de um trecho comum que mudou
    for path in sorted(p for p in changed if re.fullmatch(r"tests/test_\w+\.py", p)):
        file = path.split("/")[1]
        mine = {n: d.split("::")[1] for n, d in detectors.items() if d.split("::")[0] == file}
        if not (ROOT / path).exists():
            selected |= set(mine)
            continue
        spans = test_spans((ROOT / path).read_text(encoding="utf-8"))
        touched = changed_lines(base, path)
        shared = touched - {line for n in spans if n.startswith("test_") for line in spans[n]}
        for name, function in mine.items():
            if function not in spans or touched & set(spans[function]):
                selected.add(name)
        if shared:  # auxiliares e constantes valem para o arquivo e para quem importa dele
            reach = imports_closure(file)
            selected |= {n for n, d in detectors.items() if d.split("::")[0] in reach}
    if any(p.startswith("contracts/") for p in changed):
        for name, detector in detectors.items():
            file, function = detector.split("::")
            text = (ROOT / "tests" / file).read_text(encoding="utf-8") if (ROOT / "tests" / file).exists() else ""
            span = test_spans(text).get(function)
            body = "\n".join(text.split("\n")[span.start - 1:span.stop - 1]) if span else "contracts"
            if re.search(r"contracts|MACHINES|SCHEMA|\bREG\b", body):
                selected.add(name)
    # sem sabotagem própria não há prova: lista o que mudou no SQL e nenhuma cobre, e o que saiu
    for path in sorted(p for p in changed if p.startswith("db/") and p.endswith(".sql") and (ROOT / p).exists()):
        text = (ROOT / path).read_text(encoding="utf-8")
        touched, source = changed_lines(base, path), text.split("\n")
        starts = [text.count("\n", 0, text.index(old)) + 1
                  for f, old, _new in mutations.values() if f == path and old in text]
        for a, b in statements(text):
            code = [source[n - 1] for n in touched
                    if a <= n <= b and n <= len(source) and source[n - 1].split("--")[0].strip()]
            if code and not any(a <= n <= b for n in starts):
                first = next(l.strip() for l in source[a - 1:b] if l.split("--")[0].strip())
                notes.append(f"SQL alterado sem sabotagem própria: {path}:{a} `{first[:80]}`")
    notes.extend(f"sabotagem retirada: {name}" for name in sorted(set(before) - set(mutations)))
    return selected & set(mutations), "trechos de SQL, testes ou sabotagens alterados"


# ───────────────────────────────── execução ─────────────────────────────────

# erro de quem escreveu a sabotagem, não proteção retirada
BROKEN_SQL = re.compile(r"errors\.(SyntaxError|UndefinedColumn|UndefinedTable|UndefinedFunction|"
                        r"UndefinedObject|AmbiguousColumn|AmbiguousFunction|UndefinedParameter|DatatypeMismatch)")


def run_tests(copy, targets):
    env = {**os.environ, "COLUMNS": "2000", "BORTYS_SHARD": "",
           "BORTYS_TARGETS": " ".join(str(copy / "tests" / t) for t in targets)}
    done = subprocess.run(
        ["timeout", "900", str(copy / "tools/test_db.sh"), "-x", "-c", str(copy / "tests/pytest.ini")],
        capture_output=True, text=True, env=env)
    lines = done.stdout.splitlines()
    failed = [l for l in lines if l.startswith("FAILED ")]
    errors = [l for l in lines if l.startswith("ERROR ")]
    return done.returncode, failed, errors, done.stdout[-1500:] + done.stderr[-500:]


def populate(copy):
    """Copia para o isolamento tudo o que os testes leem; um lugar só, para a conferência usar o mesmo."""
    for folder in COPIED:
        shutil.copytree(ROOT / folder, copy / folder, ignore=shutil.ignore_patterns("__pycache__"))
    for parts in COPIED_WEB:
        shutil.copytree(ROOT.joinpath(*parts), copy.joinpath(*parts), ignore=shutil.ignore_patterns("__pycache__"))


def sandbox_sanity():
    """Sem sabotagem alguma, os testes de contrato têm de passar no isolamento, como passam no repositório.
    Se não passarem, o isolamento não reproduz o ambiente e qualquer “detecção” seria falsa."""
    copy = pathlib.Path(tempfile.mkdtemp(prefix="bortys-audit-"))
    try:
        copy.chmod(0o755)
        populate(copy)
        code, failed, errors, tail = run_tests(copy, ["test_schema_registry.py"])
        if code:
            sys.exit("o isolamento da auditoria não reproduz o ambiente (testes de contrato reprovam sem sabotagem):\n"
                     + "\n".join(failed + errors or [tail]))
    finally:
        shutil.rmtree(copy, ignore_errors=True)


def check(name, mutation, detector, first=(), known=False):
    path, old, new = mutation
    started = time.time()
    copy = pathlib.Path(tempfile.mkdtemp(prefix="bortys-audit-"))
    try:
        copy.chmod(0o755)
        populate(copy)
        target = copy / path
        text = target.read_text(encoding="utf-8")
        if text.count(old) != 1:
            return name, "OBSOLETA", f"o trecho aparece {text.count(old)} vezes em {path}", None, 0
        target.write_text(text.replace(old, new), encoding="utf-8")
        stages = []
        if not detector and first:  # sabotagem nova: o teste dela deve estar entre os alterados
            stages.append(list(first))
        if detector:
            file, function = detector.split("::")
            if (copy / "tests" / file).exists():
                if function in test_spans((copy / "tests" / file).read_text(encoding="utf-8")):
                    stages.append([f"{file}::{function}"])
                stages.append([file])
        if not known:  # dívida registrada não repete a suíte inteira (7 a 14 min cada); o detector e o arquivo bastam para saber se melhorou
            stages.append([""])  # suíte inteira
        for targets in stages:
            code, failed, errors, tail = run_tests(copy, targets)
            if code and failed:
                if BROKEN_SQL.search(failed[0]):
                    return name, "INVÁLIDA", failed[0], None, time.time() - started
                found = re.search(r"(test_\w+\.py)::(\w+)", failed[0])
                return name, "DETECTADA", failed[0], found and "::".join(found.groups()), time.time() - started
        if code:
            kind = "INVÁLIDA" if errors else "FALHA DE EXECUÇÃO"
            return name, kind, (errors[0] if errors else tail), None, time.time() - started
        return name, "NÃO DETECTADA", ("detector e arquivo passaram" if known else "todos os testes passaram"), None, time.time() - started
    finally:
        shutil.rmtree(copy, ignore_errors=True)


def baseline(tests):
    """Um teste que já reprova sem sabotagem “detectaria” qualquer coisa."""
    if not tests:
        return
    code, failed, errors, tail = run_tests(ROOT, sorted(tests))
    if code:
        sys.exit("os testes reprovam sem sabotagem alguma:\n" + "\n".join(failed + errors or [tail]))


def main():
    parser = argparse.ArgumentParser()
    choice = parser.add_mutually_exclusive_group(required=True)
    choice.add_argument("--all", action="store_true")
    choice.add_argument("--affected", metavar="BASE")
    choice.add_argument("--only", nargs="+")
    parser.add_argument("--first", nargs="+", metavar="TESTE.py",
                        help="com --only: testes que rodam antes da suíte inteira (sabotagem nova); acelera a primeira detecção")
    parser.add_argument("--shard", default="1/1")
    parser.add_argument("--workers", type=int, default=os.cpu_count() or 2)
    parser.add_argument("--update-detectors", action="store_true",
                        help="grava em detectors.json o teste que detectou cada proteção")
    args = parser.parse_args()

    mutations = load_mutations((HERE / "mutations.py").read_text(encoding="utf-8"))
    detectors = json.loads(DETECTORS.read_text(encoding="utf-8")) if DETECTORS.exists() else {}
    notes = []
    if args.all:
        selected, why = set(mutations), "todas"
    elif args.only:
        unknown = set(args.only) - set(mutations)
        if unknown:
            sys.exit(f"proteção desconhecida: {sorted(unknown)}")
        selected, why = set(args.only), "escolhidas"
    else:
        selected, why = affected(mutations, detectors, args.affected, notes)
    part, parts = map(int, args.shard.split("/"))
    if not 1 <= part <= parts:
        sys.exit("--shard inválido")
    names = sorted(selected)[part - 1::parts]
    print(f"{len(selected)} de {len(mutations)} proteções ({why}); esta parte: {len(names)}", flush=True)

    for note in notes if part == 1 else []:
        print(note)

    def known(names):
        found = {detectors[n] for n in names if n in detectors}
        return {d for d in found if (ROOT / "tests" / d.split("::")[0]).exists()
                and d.split("::")[1] in test_spans((ROOT / "tests" / d.split("::")[0]).read_text(encoding="utf-8"))}

    first = []
    if args.affected:
        base = git("merge-base", args.affected, "HEAD").strip()
        first = sorted(p.split("/")[1] for p in git("diff", "--name-only", base).split()
                       if re.fullmatch(r"tests/test_\w+\.py", p) and (ROOT / p).exists())
    if args.first:
        first = sorted({pathlib.Path(f).name for f in args.first if (ROOT / "tests" / pathlib.Path(f).name).exists()})
    survivors = json.loads(SURVIVORS.read_text(encoding="utf-8")) if SURVIVORS.exists() else {}
    started, results = time.time(), []
    checked = known(names)
    sandbox_sanity()
    baseline(checked)
    with futures.ThreadPoolExecutor(args.workers) as pool:
        jobs = [pool.submit(check, n, mutations[n], detectors.get(n), first, n in survivors) for n in names]
        for job in futures.as_completed(jobs):
            name, outcome, detail, found, seconds = job.result()
            results.append((name, outcome, detail, found))
            print(f"[{len(results)}/{len(names)}] {outcome} ({seconds:.0f}s) {name}", flush=True)
            print(f"    {detail[:300] if outcome == 'DETECTADA' else detail}", flush=True)

    # detecção por um teste fora do previsto: confirma que ele passa no código original
    baseline({f for _n, o, _d, f in results if o == "DETECTADA" and f} - checked)
    if args.update_detectors:
        detectors.update({n: f for n, o, _d, f in results if o == "DETECTADA" and f})
        kept = {n: d for n, d in sorted(detectors.items()) if n in mutations}
        DETECTORS.write_text(json.dumps(kept, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    debt = [n for n, o, _d, _f in results if o == "NÃO DETECTADA" and n in survivors]
    cured = [n for n, o, _d, _f in results if o == "DETECTADA" and n in survivors]
    bad = [(n, o) for n, o, _d, _f in results if o != "DETECTADA" and n not in debt] + \
          [(n, "REMOVA DA LISTA DE SOBREVIVENTES (já é detectada)") for n in cured]
    summary = [f"**Auditoria {args.shard}:** {sum(o == 'DETECTADA' for _n, o, _d, _f in results)} de {len(results)} detectadas, "
               f"{len(debt)} sobreviventes registrados, em {time.time() - started:.0f}s ({why})."] + [f"- {o}: {n}" for n, o in bad]
    summary += [f"- sobrevivente registrado: {n} ({survivors[n]})" for n in debt]
    moved = [(n, f) for n, o, _d, f in results if o == "DETECTADA" and f and detectors.get(n) != f]
    if moved and not args.update_detectors:
        summary += [f"- detectada por outro teste (atualize detectors.json): {n} → {f}" for n, f in moved]
    summary += [f"- aviso: {note}" for note in notes] if part == 1 else []
    print("\n".join(summary))
    if os.environ.get("GITHUB_STEP_SUMMARY"):
        with open(os.environ["GITHUB_STEP_SUMMARY"], "a", encoding="utf-8") as out:
            out.write("\n".join(summary) + "\n")
    sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
