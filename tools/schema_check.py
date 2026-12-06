#!/usr/bin/env python3
"""Compatibilidade, redundância e impacto sobre contracts/schema-registry.json.

Uso:
  schema_check.py compat ANTIGO.json NOVO.json
  schema_check.py gate BASE        compara o registro deste diretório com o do commit BASE
  schema_check.py extension REGISTRO.json ENTIDADE CAMPO
  schema_check.py impact REGISTRO.json ENTIDADE[.CAMPO]
"""
import json
import re
import subprocess
import sys

# Nomes que significam a mesma coisa: um campo de extensão não pode recriar o dado.
SYNONYMS = [
    {"name", "nome", "full_name", "nome_completo", "razao_social"},
    {"phone", "telefone", "celular", "fone", "whatsapp", "phone_number"},
    {"email", "e_mail", "mail", "correio"},
    {"price_cents", "price", "preco", "valor"},
    {"status", "situacao", "estado"},
    {"created_at", "criado_em", "data_cadastro"},
    {"tenant_id", "empresa_id", "company_id"},
]
STRICTNESS = ["public", "internal", "confidential", "personal", "sensitive"]
CONSUMER_KINDS = {"screen", "report", "workflow", "integration", "automation"}
REGISTRY = "contracts/schema-registry.json"


def _norm(name):
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


def _planned(plan, previous):
    """Plano completo e escrito para esta mudança: o de uma mudança anterior não vale de novo."""
    return bool(plan and plan.get("up") and plan.get("rollback") and plan != previous)


def compat(old, new):
    """Retorna (mudanças incompatíveis, mudanças compatíveis, erros que reprovam)."""
    breaking, safe, errors = [], [], []
    old_registry_version = old.get("registryVersion")
    new_registry_version = new.get("registryVersion")
    if not isinstance(old_registry_version, int) or old_registry_version < 1:
        errors.append("registro anterior: registryVersion inválido")
    if not isinstance(new_registry_version, int) or new_registry_version < 1:
        errors.append("registro novo: registryVersion inválido")
    elif isinstance(old_registry_version, int):
        if new_registry_version < old_registry_version:
            errors.append("registro: registryVersion voltou atrás")
        elif new != old and new_registry_version == old_registry_version:
            errors.append("registro: mudou sem incrementar registryVersion")

    def consumer_map(registry, label):
        result = {}
        for consumer in registry.get("consumers", []):
            key = (consumer.get("kind"), consumer.get("ref"))
            if key in result:
                errors.append(f"{label}: consumidor duplicado: {key[0]} {key[1]}")
            result[key] = consumer
        return result

    old_consumers = consumer_map(old, "registro anterior")
    new_consumers = consumer_map(new, "registro novo")
    for key, before in old_consumers.items():
        after = new_consumers.get(key)
        if after is None:
            breaking.append(f"consumidor removido: {key[0]} {key[1]}")
            continue
        before_use = (sorted(before.get("fields", [])), sorted(before.get("functions", [])))
        after_use = (sorted(after.get("fields", [])), sorted(after.get("functions", [])))
        if before_use != after_use:
            breaking.append(f"consumidor alterado: {key[0]} {key[1]}")
    safe.extend(
        f"consumidor novo: {key[0]} {key[1]}"
        for key in new_consumers.keys() - old_consumers.keys()
    )

    removed_with_plan = set()
    for name, entity in old["entities"].items():
        if name not in new["entities"]:
            breaking.append(f"entidade removida: {name}")
            # a entidade some do registro, então o plano dela fica em `removals`
            if _planned(new.get("removals", {}).get(name), old.get("removals", {}).get(name)):
                removed_with_plan.add(name)
            else:
                errors.append(f"{name}: removida sem plano de migração e rollback em `removals`")
            continue
        nxt = new["entities"][name]
        changes_b, changes_s = [], []
        for key in ("table", "owner", "sourceOfTruth"):
            if entity[key] != nxt[key]:
                changes_b.append(f"{name}: {key} mudou")
        for field, spec in entity["fields"].items():
            if field not in nxt["fields"]:
                changes_b.append(f"campo removido: {name}.{field}")
                continue
            n = nxt["fields"][field]
            if n["type"] != spec["type"]:
                changes_b.append(f"tipo mudou: {name}.{field}")
            if n["required"] and not spec["required"]:
                changes_b.append(f"campo passou a obrigatório: {name}.{field}")
            if spec["required"] and not n["required"]:
                changes_b.append(f"campo deixou de ser garantido: {name}.{field}")
            before, after = STRICTNESS.index(spec["classification"]), STRICTNESS.index(n["classification"])
            if after < before:
                changes_b.append(f"classificação rebaixada: {name}.{field}")
            elif after > before:
                changes_s.append(f"classificação elevada: {name}.{field}")
        for field in nxt["fields"].keys() - entity["fields"].keys():
            target = changes_b if nxt["fields"][field]["required"] else changes_s
            target.append(f"campo novo: {name}.{field}")
        if (changes_b or changes_s) and nxt["version"] <= entity["version"]:
            errors.append(f"{name}: mudou sem subir a versão")
        elif nxt["version"] < entity["version"]:
            errors.append(f"{name}: a versão voltou atrás")
        if changes_b and not _planned(nxt.get("migration"), entity.get("migration")):
            errors.append(f"{name}: mudança incompatível sem plano de migração e rollback")
        breaking += changes_b
        safe += changes_s
    safe += [f"entidade nova: {n}" for n in new["entities"].keys() - old["entities"].keys()]
    old_rel = {r["name"]: r for r in old["relations"]}
    new_rel = {r["name"]: r for r in new["relations"]}
    for name, rel in old_rel.items():
        if new_rel.get(name) == rel:
            continue
        breaking.append(f"relação {'alterada' if name in new_rel else 'removida'}: {name}")
        source = rel["from"]
        before, after = old["entities"].get(source), new["entities"].get(source)
        if source in removed_with_plan:
            continue
        if not (before and after and after["version"] > before["version"]
                and _planned(after.get("migration"), before.get("migration"))):
            errors.append(f"{name}: relação mudou sem nova versão e plano em {source}")
    safe += [f"relação nova: {n}" for n in new_rel.keys() - old_rel.keys()]
    return breaking, safe, errors


def extension(registry, entity, field):
    """Motivos para recusar um campo de extensão; lista vazia = permitido."""
    if entity not in registry["entities"]:
        return [f"entidade desconhecida: {entity}"]
    wanted = _norm(field)
    family = next((s for s in SYNONYMS if wanted in s), {wanted})
    found = family & {_norm(f) for f in registry["entities"][entity]["fields"]}
    if found:
        return [f"já existe como {entity}.{f}" for f in sorted(found)]
    # o nome informado, e não a versão normalizada, precisa ser um identificador seguro
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,62}", field):
        return ["nome de campo inválido"]
    return []


def impact(registry, target):
    """Quem é afetado ao mudar uma entidade ou campo."""
    entity, _, field = target.partition(".")
    if entity not in registry["entities"] or (field and field not in registry["entities"][entity]["fields"]):
        raise KeyError(target)
    hits = []
    for consumer in registry["consumers"]:
        for used in consumer["fields"]:
            if used == target or (not field and used.startswith(entity + ".")):
                hits.append((consumer["kind"], consumer["ref"]))
                break
    for rel in registry["relations"]:
        uses_from = rel["from"] == entity and (not field or field in rel["columns"])
        uses_to = rel["to"] == entity and (not field or field in rel["references"])
        if uses_from or uses_to:
            hits.append(("relation", rel["name"]))
    return sorted(set(hits))


def _git(*args):
    return subprocess.run(["git", *args], capture_output=True, check=True, encoding="utf-8").stdout


def registry_at(base):
    """O registro como estava em BASE; None se ainda não existia. Commit desconhecido é erro."""
    _git("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
    if not _git("ls-tree", "--name-only", base, "--", REGISTRY).strip():
        return None
    return json.loads(_git("show", f"{base}:{REGISTRY}"))


def report(old, new):
    breaking, safe, errors = compat(old, new)
    for title, items in (("INCOMPATÍVEL", breaking), ("compatível", safe), ("ERRO", errors)):
        for item in items:
            print(f"{title}: {item}")
    return 1 if errors else 0


def main(argv):
    load = lambda p: json.load(open(p, encoding="utf-8"))
    if len(argv) == 2 and argv[0] == "gate":
        old = registry_at(argv[1])
        if old is None:
            print("registro novo: nada a comparar")
            return 0
        return report(old, load(REGISTRY))
    if len(argv) == 3 and argv[0] == "compat":
        return report(load(argv[1]), load(argv[2]))
    if len(argv) == 4 and argv[0] == "extension":
        reasons = extension(load(argv[1]), argv[2], argv[3])
        print("\n".join(reasons) or "permitido")
        return 1 if reasons else 0
    if len(argv) == 3 and argv[0] == "impact":
        for kind, ref in impact(load(argv[1]), argv[2]):
            print(f"{kind}: {ref}")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
