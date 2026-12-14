#!/usr/bin/env python3
"""Conferência de papéis (roles) do restore. Somente leitura de arquivos; nunca altera papéis nem conecta a banco.

  papeis_confere.py pre   <verificacao_origem.txt> <papeis_destino.txt> <modo> [aceitos]
      Antes de qualquer alteração: para cada papel da origem que JÁ EXISTE no destino, compara atributo por atributo e
      participação. Divergência => imprime papel, atributo, origem e destino e sai com 2 (restauração interrompida).
      Papéis geridos pela plataforma NUNCA são alterados automaticamente: ajustar um papel do Supabase pode quebrar o
      serviço; a decisão (e a justificativa) é de quem opera. `aceitos` = lista separada por vírgula (PAPEL_DIVERGENCIA_ACEITA).
  papeis_confere.py norm  <arquivo_de_verificacao> <verificacao_origem.txt> <modo> [aceitos]
      Escreve em stdout o arquivo de verificação normalizado para a comparação final: papéis aceitos explicitamente e, no
      modo banco_vazio, papéis que são SUPERUSUÁRIO na origem (o papeis.sql não cria superusuário no PostgreSQL puro) têm só
      os atributos mascarados (a participação continua comparada); a linha agregada de papéis, no modo banco_vazio, é omitida
      (cada papel tem a sua linha 'papel:'). No modo plataforma_existente nada é mascarado, exceto os aceitos.
Entrada de papéis do destino: uma linha por papel, 'nome|rolsuper:rolinherit:rolcreaterole:rolcreatedb:rolcanlogin:rolreplication:rolbypassrls:rolconnlimit:membros'.
"""
import sys

ATTR = ["rolsuper", "rolinherit", "rolcreaterole", "rolcreatedb", "rolcanlogin", "rolreplication", "rolbypassrls", "rolconnlimit", "membros"]
MASCARA = "<atributos-nao-comparados>"


def ler_origem(path):
    d = {}
    for ln in open(path, encoding="utf-8"):
        ln = ln.rstrip("\n")
        if ln.startswith("papel:"):
            k, _, h = ln.split("|", 2)
            d[k[len("papel:"):]] = h
    return d


def partes(h):
    p = h.split(":", 8)
    return p + [""] * (9 - len(p))


def pre(origem, destino, modo, aceitos):
    o = ler_origem(origem)
    if not o:
        print("ERRO: a verificação da origem não tem linhas 'papel:' (cópia anterior à cobertura ampliada de papéis?)")
        return 2
    dest = {}
    for ln in open(destino, encoding="utf-8"):
        ln = ln.rstrip("\n")
        if "|" in ln:
            n, h = ln.split("|", 1)
            dest[n] = h
    bad = 0
    for nome in sorted(o):
        if nome not in dest:
            continue  # será criado pelo papeis.sql; conferido depois pela verificação
        a, b = partes(o[nome]), partes(dest[nome])
        # banco_vazio = PostgreSQL puro: o papeis.sql nunca cria superusuário, então papéis que são superusuário na origem
        # (ex.: supabase_admin) só têm a participação conferida; no modo plataforma_existente tudo é conferido.
        idx = [8] if (modo == "banco_vazio" and a[0] == "t") else range(9)
        difs = [(ATTR[i], a[i], b[i]) for i in idx if a[i] != b[i]]
        if not difs:
            continue
        for at, x, y in difs:
            tag = "AVISO (aceito explicitamente)" if nome in aceitos else "DIVERGÊNCIA DE PAPEL"
            print(f"{tag}: papel={nome} atributo={at} origem={x or '-'} destino={y or '-'}")
        if nome not in aceitos:
            bad += 1
    if bad:
        print(f"RECUSADO: {bad} papel(is) já existente(s) no destino diverge(m) da origem. Nenhum papel foi alterado e nada foi restaurado. "
              "Papéis da plataforma não são ajustados automaticamente (pode quebrar o serviço): corrija o destino ou, com justificativa, "
              "aceite explicitamente com PAPEL_DIVERGENCIA_ACEITA=<papel>[,<papel>].")
        return 2
    return 0


def norm(arq, origem, modo, aceitos):
    o = ler_origem(origem)
    mascarar = set(aceitos)
    if modo == "banco_vazio":
        mascarar |= {n for n, h in o.items() if partes(h)[0] == "t"}
    if modo == "banco_vazio":
        for n in sorted(mascarar - set(aceitos)):
            print(f"AVISO: papel {n} é superusuário na origem; o papeis.sql não cria superusuário no PostgreSQL puro: atributos não comparados (participação comparada)", file=sys.stderr)
    for n in sorted(set(aceitos)):
        print(f"AVISO: papel {n} aceito explicitamente: atributos não comparados (participação comparada)", file=sys.stderr)
    for ln in open(arq, encoding="utf-8"):
        ln = ln.rstrip("\n")
        if (modo == "banco_vazio" or aceitos) and ln.startswith("papeis.atributos+membros|"):
            continue
        if ln.startswith("papel:"):
            k, c, h = ln.split("|", 2)
            if k[len("papel:"):] in mascarar:
                p = partes(h)
                ln = f"{k}|{c}|{MASCARA}:{p[8]}"
        print(ln)
    return 0


if __name__ == "__main__":
    if len(sys.argv) < 5 or sys.argv[1] not in ("pre", "norm"):
        print(__doc__); sys.exit(64)
    ac = {x for x in (sys.argv[5] if len(sys.argv) > 5 else "").split(",") if x}
    f = pre if sys.argv[1] == "pre" else norm
    sys.exit(f(sys.argv[2], sys.argv[3], sys.argv[4], ac))
