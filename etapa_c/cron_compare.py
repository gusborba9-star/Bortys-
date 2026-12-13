#!/usr/bin/env python3
"""Compara, JOB A JOB, os agendamentos do pg_cron da origem com os do destino. Nunca executa nada e nunca imprime o comando.
Uso: cron_compare.py origem.csv destino.csv   (colunas: jobname,schedule,command,active,username,database)
Resultado por job: EQUIVALENTE | AUSENTE (na origem, não no destino) | DIVERGENTE (campos que diferem) | ADICIONAL (só no destino).
Saída 0 só se tudo for EQUIVALENTE e nada for ADICIONAL; 1 caso contrário; 2 para arquivo inválido."""
import csv, hashlib, sys

CAMPOS = ["schedule", "command", "active", "username", "database"]


def ler(path):
    jobs = {}
    with open(path, newline="", encoding="utf-8") as f:
        rd = csv.DictReader(f)
        faltam = {"jobname", *CAMPOS} - set(rd.fieldnames or [])
        if faltam:
            sys.exit(f"cron_compare: colunas ausentes em {path}: {sorted(faltam)}")
        for row in rd:
            nome = row["jobname"]
            if nome in jobs:
                sys.exit(f"cron_compare: nome de job repetido em {path}: {nome!r}")
            jobs[nome] = {c: (row[c] or "").strip() if c != "active" else str(row[c]).strip().lower()[:1] in ("t", "1", "y") for c in CAMPOS}
    return jobs


def main(argv):
    if len(argv) != 3:
        sys.exit(2)
    try:
        origem, destino = ler(argv[1]), ler(argv[2])
    except (OSError, csv.Error) as e:
        print(f"cron_compare: {e}", file=sys.stderr)
        return 2
    cont = {"EQUIVALENTE": 0, "AUSENTE": 0, "DIVERGENTE": 0, "ADICIONAL": 0}
    for nome in sorted(set(origem) | set(destino)):
        o, d = origem.get(nome), destino.get(nome)
        if o and not d:
            status, detalhe = "AUSENTE", "recriar no destino"
        elif d and not o:
            status, detalhe = "ADICIONAL", "existe só no destino"
        else:
            dif = [c for c in CAMPOS if o[c] != d[c]]
            if dif:
                status = "DIVERGENTE"
                detalhe = "; ".join(f"{c}" + (f" (sha256 origem {hashlib.sha256(str(o[c]).encode()).hexdigest()[:10]}, destino {hashlib.sha256(str(d[c]).encode()).hexdigest()[:10]})" if c == "command" else f" (origem={o[c]!r}, destino={d[c]!r})") for c in dif)
            else:
                status, detalhe = "EQUIVALENTE", ""
        cont[status] += 1
        print(f"cron  {status:<11} {nome}  {detalhe}".rstrip())
    print("cron  RESUMO " + ", ".join(f"{k}={v}" for k, v in cont.items()))
    return 0 if cont["AUSENTE"] == cont["DIVERGENTE"] == cont["ADICIONAL"] == 0 else 1


sys.exit(main(sys.argv))
