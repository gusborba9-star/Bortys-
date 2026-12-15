#!/usr/bin/env python3
"""Compara o ruleset ATIVO da main (API pública de leitura) com o esperado em .github/rulesets/main.json.

Uso: ruleset_check.py [owner/repo]     Saída: 0 = igual; 1 = divergência (lista as diferenças); 2 = não consegui ler.
Só leitura, sem credencial. Para aplicar o esperado: Settings → Rules → Rulesets → main → Edit (ou
`gh api -X PUT repos/<repo>/rulesets/<id> --input .github/rulesets/main.json`, com permissão de administração).
Também confere que cada contexto exigido é o NOME de um job que existe nos workflows (nunca um nome presumido).
"""
import json
import pathlib
import sys
import urllib.request

import yaml

repo = sys.argv[1] if len(sys.argv) > 1 else "gusborba9-star/Bortys-"
esperado = json.loads(pathlib.Path(".github/rulesets/main.json").read_text(encoding="utf-8"))


def get(url):
    req = urllib.request.Request(url, headers={"Accept": "application/vnd.github+json", "User-Agent": "bortys-ruleset-check"})
    return json.load(urllib.request.urlopen(req, timeout=30))


try:
    lista = get(f"https://api.github.com/repos/{repo}/rulesets")
    atual = get(f"https://api.github.com/repos/{repo}/rulesets/{next(r['id'] for r in lista if r['name'] == esperado['name'])}")
except Exception as e:  # noqa: BLE001
    print("NÃO VERIFICADO: não consegui ler o ruleset:", type(e).__name__)
    sys.exit(2)


def norm(r):
    d = {"enforcement": r["enforcement"], "include": r["conditions"]["ref_name"]["include"], "bypass": r.get("bypass_actors") or []}
    for x in r["rules"]:
        p = x.get("parameters") or {}
        if x["type"] == "required_status_checks":
            d["checks"] = sorted((c["context"], c.get("integration_id")) for c in p["required_status_checks"])
            d["strict"] = p["strict_required_status_checks_policy"]
        elif x["type"] == "pull_request":
            d["pr"] = {k: p[k] for k in ("required_approving_review_count", "dismiss_stale_reviews_on_push", "require_last_push_approval")}
        else:
            d[x["type"]] = True
    return d


a, e = norm(atual), norm(esperado)
dif = [f"{k}: atual={a.get(k)} esperado={e.get(k)}" for k in sorted(set(a) | set(e)) if a.get(k) != e.get(k)]
jobs = set()
for f in pathlib.Path(".github/workflows").glob("*.yml"):
    jobs |= {v.get("name", k) for k, v in (yaml.safe_load(f.read_text(encoding="utf-8")).get("jobs") or {}).items()}
for ctx, _ in e["checks"]:
    if ctx not in jobs:
        dif.append(f"contexto exigido sem job correspondente nos workflows: {ctx}")
for d in dif:
    print("DIVERGENTE", d)
print("ruleset:", "DIVERGENTE do esperado" if dif else "IGUAL ao esperado")
sys.exit(1 if dif else 0)
