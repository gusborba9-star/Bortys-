#!/usr/bin/env python3
"""Recusa segredos, arquivos sigilosos e valores comerciais no repositório.

Uso, na raiz do repositório:
  secret_scan.py                 arquivos rastreados, como estão agora
  secret_scan.py --range BASE    também cada linha e cada mensagem dos commits de BASE até HEAD

O segundo modo pega o que foi enviado num commit e apagado em outro: continua no histórico.
A saída diz onde e qual regra, nunca o conteúdo. Falso positivo se corrige mudando o texto ou,
com revisão, a regra; não há comentário que silencie uma linha.
"""
import pathlib
import re
import subprocess
import sys

RULES = [(name, re.compile(pattern)) for name, pattern in [
    ("chave privada", r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY(?: BLOCK)?-----"),
    ("token do GitHub", r"gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,}"),
    ("chave do Supabase", r"sb_secret_[A-Za-z0-9_-]{20,}|sbp_[a-f0-9]{40}"),
    ("token JWT", r"eyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    ("chave da AWS", r"(?:AKIA|ASIA)[0-9A-Z]{16}"),
    ("chave de pagamento", r"(?:sk|rk)_(?:live|test)_[A-Za-z0-9]{16,}|whsec_[A-Za-z0-9]{24,}"),
    ("chave de provedor de IA", r"\bsk-(?:ant-|proj-|svcacct-)?[A-Za-z0-9_-]{32,}"),
    ("chave do Google", r"AIza[0-9A-Za-z_-]{35}"),
    ("token do Slack", r"xox[abprs]-[A-Za-z0-9-]{10,}"),
    ("senha em endereço de banco", r"postgres(?:ql)?://[^\s:@/'\"]+:[^\s@/'\"<>{}$\[\]*]{4,}@"),
    ("verificador de senha do banco", r"SCRAM-SHA-256\$\d+:[A-Za-z0-9+/=]{16,}\$"),
]]
# a fonte comercial é um arquivo privado, mantido fora do repositório (CLAUDE.md)
PRICE = ("valor comercial em documento", re.compile(r"R\$\s*\d"))
FORBIDDEN_FILE = re.compile(
    r"(?:^|/)(?:\.env(?!\.(?:example|sample)$)(?:\.[^/]*)?|[^/]*\.(?:env|pem|p12|pfx)|id_(?:rsa|ed25519)"
    r"|bortys-valores-comerciais-privado\.md)$", re.I)


def git(*args):
    done = subprocess.run(["git", "-c", "core.quotepath=off", *args], capture_output=True, check=True)
    return done.stdout.decode("utf-8", errors="replace")


def line_findings(path, line):
    rules = RULES + [PRICE] if path.lower().endswith(".md") else RULES
    return [name for name, pattern in rules if pattern.search(line)]


def tree_findings():
    found = []
    for path in filter(None, git("ls-files", "-z").split("\0")):
        if FORBIDDEN_FILE.search(path):
            found.append((path, "arquivo sigiloso"))
        file = pathlib.Path(path)
        if file.is_symlink() or not file.is_file():
            continue
        text = file.read_bytes().decode("utf-8", errors="replace")
        for number, line in enumerate(text.split("\n"), 1):
            found += [(f"{path}:{number}", name) for name in line_findings(path, line)]
    return found


def range_findings(base):
    git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")  # base desconhecida reprova
    log = ["log", f"{base}..HEAD", "--no-renames", "--diff-merges=first-parent"]
    found = [(path, "arquivo sigiloso no histórico")
             for path in filter(None, git(*log, "--diff-filter=AMT", "--name-only", "--format=").split("\n"))
             if FORBIDDEN_FILE.search(path)]
    # sem diff na leitura das mensagens: em commit de merge ele viria junto
    for message in filter(None, git(*log, "--no-patch", "--format=%h%n%B%x00").split("\0")):
        commit, *lines = message.strip("\n").split("\n")
        if commit:  # mensagem também fica no histórico; valor comercial vale em qualquer uma
            found += [(f"mensagem do commit {commit}", name) for line in lines
                      for name in line_findings("mensagem.md", line)]
    path, commit, inside = "", "", False
    for line in git(*log, "-p", "-U0", "--text", "--no-color", "--no-ext-diff", "--no-textconv",
                    "--src-prefix=a/", "--dst-prefix=b/", "--format=commit %h").split("\n"):
        if line.startswith("commit "):
            commit, inside = line.split()[1], False
        elif line.startswith("diff --git "):
            inside = False
        elif not inside and line.startswith("+++ "):
            path = line[4:].strip('"\t ').removeprefix("b/")
        elif line.startswith("@@"):
            inside = True
        elif inside and line.startswith("+"):
            found += [(f"{commit} {path}", name) for name in line_findings(path, line[1:])]
    return found


def main(argv):
    if argv and not (len(argv) == 2 and argv[0] == "--range"):
        print(__doc__)
        return 2
    found = tree_findings() + (range_findings(argv[1]) if argv else [])
    for where, rule in sorted(set(found)):
        print(f"{rule}: {where}")
    print(f"{len(set(found))} achado(s)")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
