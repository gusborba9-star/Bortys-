#!/usr/bin/env python3
"""Compara o ruleset ATIVO da main (API pública de leitura) com o esperado em .github/rulesets/main.json.

Uso: ruleset_check.py [owner/repo] | ruleset_check.py --autoteste     Saída: 0 = igual; 1 = divergência (lista as diferenças); 2 = não consegui ler.
Só leitura, sem credencial. Para aplicar o esperado: Settings → Rules → Rulesets → main → Edit (ou
`gh api -X PUT repos/<repo>/rulesets/<id> --input .github/rulesets/main.json`, com permissão de administração).
Além da igualdade com o JSON, aplica INVARIANTES próprias (não dependem do JSON): enforcement ativo, nenhum bypass, deleção e force-push
bloqueados, PR obrigatório, TODOS os agregadores `resultado*` dos workflows exigidos, fonte GitHub Actions e branch atualizada (strict).
--autoteste prova, offline, que cada violação é detectada.
Também confere que cada contexto exigido é o NOME de um job que existe nos workflows (nunca um nome presumido).
"""
import copy
import json
import pathlib
import sys
import urllib.request

import yaml

AGREGADOR = ("resultado",)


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


def jobs_dos_workflows():
    jobs = set()
    for f in pathlib.Path(".github/workflows").glob("*.yml"):
        jobs |= {v.get("name", k) for k, v in (yaml.safe_load(f.read_text(encoding="utf-8")).get("jobs") or {}).items()}
    return jobs


def avaliar(atual, esperado, jobs):
    """Lista de divergências/violações (vazia = ok)."""
    a, e = norm(atual), norm(esperado)
    dif = [f"{k}: atual={a.get(k)} esperado={e.get(k)}" for k in sorted(set(a) | set(e)) if a.get(k) != e.get(k)]
    # invariantes independentes do JSON esperado
    if a.get("enforcement") != "active":
        dif.append(f"INVARIANTE enforcement deve ser active (é {a.get('enforcement')})")
    if a.get("bypass"):
        dif.append("INVARIANTE bypass indevido: há atores que podem furar o ruleset")
    for t in ("deletion", "non_fast_forward"):
        if not a.get(t):
            dif.append(f"INVARIANTE regra ausente: {t}")
    if "pr" not in a:
        dif.append("INVARIANTE regra ausente: pull_request")
    if not any(i in ("~DEFAULT_BRANCH", "refs/heads/main") for i in a.get("include", [])):
        dif.append("INVARIANTE o ruleset não cobre a main")
    if "checks" not in a:
        dif.append("INVARIANTE regra ausente: required_status_checks")
    else:
        exigidos = {c for c, _ in a["checks"]}
        for j in sorted(j for j in jobs if j == "resultado" or j.startswith("resultado-")):
            if j not in exigidos:
                dif.append(f"INVARIANTE agregador dos workflows não é exigido: {j}")
        for c, i in a["checks"]:
            if i is None:
                dif.append(f"INVARIANTE check '{c}' sem fonte fixa (integration_id): qualquer app poderia atendê-lo")
        if a.get("strict") is not True:
            dif.append("INVARIANTE 'branch atualizada' (strict) deve estar ligado")
    for ctx, _ in e["checks"]:
        if ctx not in jobs:
            dif.append(f"contexto exigido sem job correspondente nos workflows: {ctx}")
    return dif


def autoteste():
    esp = json.loads(pathlib.Path(".github/rulesets/main.json").read_text(encoding="utf-8"))
    jobs = jobs_dos_workflows()

    def rules(r):
        return r["rules"]

    def sem(tipo):
        c = copy.deepcopy(esp); c["rules"] = [x for x in rules(c) if x["type"] != tipo]; return c

    def mut(f):
        c = copy.deepcopy(esp); f(c); return c

    def chk(c):
        return next(x for x in c["rules"] if x["type"] == "required_status_checks")["parameters"]

    casos = [
        ("igual ao esperado", esp, False),
        ("enforcement desligado", mut(lambda c: c.update(enforcement="disabled")), True),
        ("modo evaluate", mut(lambda c: c.update(enforcement="evaluate")), True),
        ("bypass indevido", mut(lambda c: c.update(bypass_actors=[{"actor_id": 5, "actor_type": "RepositoryRole", "bypass_mode": "always"}])), True),
        ("sem bloqueio de deleção", sem("deletion"), True),
        ("sem bloqueio de force-push", sem("non_fast_forward"), True),
        ("sem pull request obrigatório", sem("pull_request"), True),
        ("sem required_status_checks", sem("required_status_checks"), True),
        ("falta um agregador", mut(lambda c: chk(c).update(required_status_checks=[x for x in chk(c)["required_status_checks"] if x["context"] != "resultado-etapa-c"])), True),
        ("branch desatualizada permitida", mut(lambda c: chk(c).update(strict_required_status_checks_policy=False)), True),
        ("check sem fonte fixa", mut(lambda c: chk(c).update(required_status_checks=[{"context": x["context"]} for x in chk(c)["required_status_checks"]])), True),
        ("não cobre a main", mut(lambda c: c["conditions"]["ref_name"].update(include=["refs/heads/outra"])), True),
    ]
    falhas = 0
    for nome, rs, deve_reprovar in casos:
        reprovou = bool(avaliar(rs, esp, jobs))
        ok = reprovou == deve_reprovar
        falhas += not ok
        print(("OK   " if ok else "FALHA"), nome, "->", "reprovado" if reprovou else "aprovado")
    print("autoteste do verificador do ruleset:", "FALHOU" if falhas else f"{len(casos)} casos OK")
    return 1 if falhas else 0


if len(sys.argv) > 1 and sys.argv[1] == "--autoteste":
    sys.exit(autoteste())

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

dif = avaliar(atual, esperado, jobs_dos_workflows())
for d in dif:
    print("DIVERGENTE", d)
print("ruleset:", "DIVERGENTE do esperado" if dif else "IGUAL ao esperado")
sys.exit(1 if dif else 0)
