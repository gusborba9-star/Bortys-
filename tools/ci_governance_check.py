#!/usr/bin/env python3
"""Confere a governança dos workflows do GitHub Actions (a CI precisa ser fail-closed).

Regras (cada violação é uma linha e reprova com saída 1; sem conteúdo de segredo):
  G1 cada workflow tem exatamente um job agregador `resultado-*`; os nomes são únicos no repositório
     (dois checks com o mesmo nome deixam a proteção da main ambígua);
  G2 o agregador depende de TODOS os outros jobs do workflow e roda com `if: always()`;
  G3 toda action externa é fixada por SHA completo de 40 hex;
  G4 `permissions` declarado no topo, só `contents: read` (menor privilégio);
  G5 nenhum `paths`/`paths-ignore` nos gatilhos de pull_request (um check exigido não pode deixar de rodar);
  G6 nenhuma versão `latest` de ferramenta.

Uso: ci_governance_check.py [diretório dos workflows]   (padrão: .github/workflows)
     ci_governance_check.py --autoteste   (cada regra precisa reprovar uma entrada adulterada de propósito)
Saída: 0 = ok; 1 = violações.
"""
import pathlib
import re
import sys

import yaml

def verificar(d):
    erros, nomes = [], {}
    _verificar(d, erros, nomes)
    return erros, nomes


def _verificar(d, erros, nomes):
    for f in sorted(d.glob("*.yml")):
        w = yaml.safe_load(f.read_text(encoding="utf-8"))
        jobs = w.get("jobs") or {}
        agg = {k: v for k, v in jobs.items() if k.startswith("resultado")}
        if len(agg) != 1:
            erros.append(f"G1 {f.name}: esperado 1 job agregador 'resultado-*', achei {len(agg)}")
        for k, v in agg.items():
            nome = v.get("name", k)
            if nome != k or not nome.startswith("resultado-"):
                erros.append(f"G1 {f.name}: agregador '{k}' deve ter name igual ao id e prefixo 'resultado-' (name='{nome}')")
            if nome in nomes:
                erros.append(f"G1 {f.name}: nome de check '{nome}' repetido em {nomes[nome]}")
            nomes[nome] = f.name
            outros = set(jobs) - {k}
            need = v.get("needs") or []
            need = {need} if isinstance(need, str) else set(need)
            if need != outros:
                erros.append(f"G2 {f.name}: agregador precisa depender de todos os jobs; falta {sorted(outros - need)} sobra {sorted(need - outros)}")
            if str(v.get("if", "")).replace(" ", "") != "always()":
                erros.append(f"G2 {f.name}: agregador sem 'if: always()' (job pulado contaria como sucesso)")
        txt = f.read_text(encoding="utf-8")
        for jn, jv in jobs.items():
            for ref in [jv.get("uses")] + [s.get("uses") for s in (jv.get("steps") or []) if isinstance(s, dict)]:
                if not ref or str(ref).startswith("./"):
                    continue
                if not re.fullmatch(r"[\w./-]+@[0-9a-f]{40}", str(ref)):
                    erros.append(f"G3 {f.name}: action sem SHA completo no job {jn}: {ref}")
        perm = w.get("permissions")
        if perm != {"contents": "read"}:
            erros.append(f"G4 {f.name}: permissions do topo deve ser exatamente contents: read (achei {perm})")
        on = w.get(True, w.get("on")) or {}
        pr = on.get("pull_request") if isinstance(on, dict) else None
        if isinstance(pr, dict) and ("paths" in pr or "paths-ignore" in pr):
            erros.append(f"G5 {f.name}: pull_request com filtro de caminhos")
        if re.search(r"@latest|version:\s*latest|SB_VERSAO:\s*['\"]?latest", txt):
            erros.append(f"G6 {f.name}: versão 'latest'")


BOM = """name: x
on: {pull_request: {branches: [main]}}
permissions: {contents: read}
jobs:
  a: {runs-on: u, steps: [{uses: "actions/checkout@3d3c42e5aac5ba805825da76410c181273ba90b1"}]}
  resultado-x: {name: resultado-x, needs: [a], if: always(), runs-on: u, steps: []}
"""
CASOS = {
    "G1 sem agregador": BOM.replace("resultado-x", "fim"),
    "G2 agregador incompleto": BOM.replace("needs: [a]", "needs: []"),
    "G2 sem always": BOM.replace("if: always(), ", ""),
    "G3 action por tag": BOM.replace("@3d3c42e5aac5ba805825da76410c181273ba90b1", "@v4"),
    "G4 permissão ampla": BOM.replace("{contents: read}", "{contents: write}"),
    "G5 filtro de caminhos": BOM.replace("branches: [main]", "branches: [main], paths: ['web/**']"),
    "G6 versão latest": BOM.replace("steps: []}", "steps: [{run: 'npm i x@latest'}]}"),
}


def autoteste():
    import tempfile
    ok = True
    for nome, conteudo in {"correto": BOM, **CASOS}.items():
        with tempfile.TemporaryDirectory() as tmp:
            pathlib.Path(tmp, "w.yml").write_text(conteudo, encoding="utf-8")
            erros, _ = verificar(pathlib.Path(tmp))
        esperado = nome == "correto"
        certo = (not erros) if esperado else any(e.startswith(nome.split()[0]) for e in erros)
        print(("OK    " if certo else "FALHA ") + nome)
        ok &= certo
    # nomes repetidos entre workflows
    with tempfile.TemporaryDirectory() as tmp:
        pathlib.Path(tmp, "a.yml").write_text(BOM, encoding="utf-8")
        pathlib.Path(tmp, "b.yml").write_text(BOM, encoding="utf-8")
        erros, _ = verificar(pathlib.Path(tmp))
        certo = any("repetido" in e for e in erros)
        print(("OK    " if certo else "FALHA ") + "G1 nome repetido entre workflows")
        ok &= certo
    return ok


if "--autoteste" in sys.argv:
    sys.exit(0 if autoteste() else 1)
d = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else ".github/workflows")
erros, nomes = verificar(d)
for e in erros:
    print("REPROVADO", e)
print(f"governança dos workflows: {'REPROVADA' if erros else 'OK'} ({len(nomes)} agregadores: {', '.join(sorted(nomes))})")
sys.exit(1 if erros else 0)
