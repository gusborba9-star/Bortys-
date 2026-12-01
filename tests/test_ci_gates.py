"""Travas da automação: segredos no repositório e compatibilidade do registro de esquemas.

Os segredos de mentira são montados na hora, para este arquivo não ser acusado pela própria trava.
"""
import copy
import json
import subprocess
import sys

import pytest

import schema_check
from conftest import ROOT

REG = json.loads((ROOT / "contracts" / "schema-registry.json").read_text(encoding="utf-8"))
FILLER = "A1b2C3d4E5f6G7h8I9j0" * 5
FAKE = {
    "chave privada": "-----BEGIN " + "RSA PRIVATE KEY-----",
    "token do GitHub": "gh" + "p_" + FILLER[:36],
    "chave do Supabase": "sb_" + "secret_" + FILLER[:30],
    "token JWT": ".".join(["ey" + "J" + FILLER[:20], "ey" + "J" + FILLER[:30], FILLER[:40]]),
    "chave da AWS": "AK" + "IA" + "ABCDEFGH12345678",
    "chave de pagamento": "sk_" + "live_" + FILLER[:24],
    "chave de provedor de IA": "sk-" + "ant-" + FILLER[:40],
    "chave do Google": "AI" + "za" + FILLER[:35],
    "token do Slack": "xo" + "xb-" + FILLER[:20],
    "senha em endereço de banco": "postgres" + "ql://app:" + "s3nhaDeVerdade" + "@db.example.com/x",
    "verificador de senha do banco": "SCRAM-" + "SHA-256$4096:" + FILLER[:24] + "$x:y",
}


class Repo:
    def __init__(self, path):
        self.path = path
        self.git("init", "-q")
        self.write("README.md", "inicial\n")
        self.base = self.commit()

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false",
                               *args], cwd=self.path, check=True, capture_output=True, text=True).stdout.strip()

    def write(self, name, text):
        file = self.path / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text, encoding="utf-8")

    def commit(self, message="m"):
        self.git("add", "-A", "-f")
        self.git("commit", "-qm", message, "--allow-empty")
        return self.git("rev-parse", "HEAD")

    def tool(self, script, *args):
        done = subprocess.run([sys.executable, str(ROOT / "tools" / script), *args], cwd=self.path,
                              capture_output=True, text=True)
        return done.returncode, done.stdout + done.stderr


@pytest.fixture
def repo(tmp_path):
    return Repo(tmp_path)


@pytest.mark.parametrize("rule", FAKE)
def test_a_secret_in_a_file_is_refused_without_being_printed(repo, rule):
    repo.write("app/config.py", f"x = 1\nvalue = '{FAKE[rule]}'\n")
    repo.commit()
    code, out = repo.tool("secret_scan.py")
    assert code == 1 and f"{rule}: app/config.py:2" in out
    assert FAKE[rule] not in out


def test_a_secret_removed_in_a_later_commit_is_still_refused(repo):
    repo.write("a.txt", FAKE["token do GitHub"] + "\n")
    repo.commit()
    (repo.path / "a.txt").unlink()
    repo.commit()
    assert repo.tool("secret_scan.py")[0] == 0
    code, out = repo.tool("secret_scan.py", "--range", repo.base)
    assert code == 1 and "token do GitHub" in out and "a.txt" in out


def test_a_secret_brought_by_a_merged_branch_is_refused(repo):
    repo.git("checkout", "-qb", "lado")
    repo.write("b.txt", FAKE["chave de pagamento"] + "\n")
    repo.commit()
    repo.write("b.txt", "limpo\n")
    repo.commit()
    repo.git("checkout", "-q", "-")
    repo.git("merge", "-q", "--no-ff", "-m", "junta", "lado")
    code, out = repo.tool("secret_scan.py", "--range", repo.base)
    assert code == 1 and "chave de pagamento" in out


def test_added_lines_that_look_like_diff_headers_are_scanned(repo):
    repo.write("c.txt", "++ " + FAKE["chave da AWS"] + "\n")
    repo.commit()
    repo.write("c.txt", "limpo\n")
    repo.commit()
    assert repo.tool("secret_scan.py", "--range", repo.base)[0] == 1


@pytest.mark.parametrize("name", [".env", "web/.env.local", "certs/server.pem", "id_ed25519", "ops/prod.env",
                                  "docs/bortys-valores-comerciais-privado.md"])
def test_secret_files_are_refused_even_after_removal(repo, name):
    repo.write(name, "qualquer coisa\n")
    repo.commit()
    assert repo.tool("secret_scan.py")[0] == 1
    (repo.path / name).unlink()
    repo.commit()
    code, out = repo.tool("secret_scan.py", "--range", repo.base)
    assert code == 1 and "arquivo sigiloso no histórico" in out


def test_commercial_values_are_refused_in_documents_only(repo):
    price = "R" + "$ 10"
    repo.write("docs/plano.md", f"plano por {price}\n")
    repo.commit()
    code, out = repo.tool("secret_scan.py")
    assert code == 1 and "valor comercial em documento: docs/plano.md:1" in out
    (repo.path / "docs/plano.md").unlink()
    repo.write("app/money.py", f"EXEMPLO = '{price}'\n")
    repo.commit()
    assert repo.tool("secret_scan.py")[0] == 0


@pytest.mark.parametrize("secret", [FAKE["token do GitHub"], "plano por R" + "$ 10"], ids=["token", "valor"])
def test_secrets_and_prices_in_commit_messages_are_refused(repo, secret):
    repo.commit(f"assunto\n\ncorpo com {secret}")
    code, out = repo.tool("secret_scan.py", "--range", repo.base)
    assert code == 1 and "mensagem do commit" in out and secret not in out


def test_clean_files_and_placeholders_pass(repo):
    repo.write(".env.example", "DATABASE_URL=" + "postgres" + "ql://user:<senha>@host/db\n")
    repo.write("docs/a.md", "a chave fica no cofre; nunca em arquivo.\n")
    repo.commit()
    assert repo.tool("secret_scan.py", "--range", repo.base) == (0, "0 achado(s)\n")


@pytest.mark.parametrize("script, args", [
    ("secret_scan.py", ["--range", "0" * 40]),
    ("secret_scan.py", ["--desligar"]),
    ("schema_check.py", ["gate", "0" * 40]),
])
def test_gates_fail_closed(repo, script, args):
    assert repo.tool(script, *args)[0] != 0


def registry_repo(repo, mutate):
    repo.write(schema_check.REGISTRY, json.dumps(REG))
    base = repo.commit()
    new = copy.deepcopy(REG)
    mutate(new)
    repo.write(schema_check.REGISTRY, json.dumps(new))
    repo.commit()
    return repo.tool("schema_check.py", "gate", base)


def test_gate_passes_an_unchanged_or_new_registry(repo):
    assert registry_repo(repo, lambda r: None)[0] == 0
    assert repo.tool("schema_check.py", "gate", repo.base)[0] == 0


def test_gate_refuses_an_unplanned_breaking_change(repo):
    code, out = registry_repo(repo, lambda r: r["entities"]["customer"]["fields"].pop("phone"))
    assert code == 1 and "campo removido: customer.phone" in out


def test_gate_refuses_a_deleted_registry(repo):
    repo.write(schema_check.REGISTRY, json.dumps(REG))
    base = repo.commit()
    (repo.path / schema_check.REGISTRY).unlink()
    repo.commit()
    assert repo.tool("schema_check.py", "gate", base)[0] != 0


PLAN = {"up": "x.sql", "rollback": "x.down.sql"}


def test_removing_an_entity_needs_a_plan():
    new = copy.deepcopy(REG)
    gone = new["entities"].pop("customer")
    new["relations"] = [r for r in new["relations"] if "customer" != r["from"]]
    assert gone and any("customer: removida sem plano" in e for e in schema_check.compat(REG, new)[2])
    new["removals"] = {"customer": PLAN}
    assert not any(e.startswith("customer:") for e in schema_check.compat(REG, new)[2])


@pytest.mark.parametrize("change", [
    lambda rels: rels.pop(0),
    lambda rels: rels[0].update(optional=not rels[0]["optional"]),
])
def test_changing_a_relation_needs_a_new_version_and_plan(change):
    new = copy.deepcopy(REG)
    source = new["relations"][0]["from"]
    change(new["relations"])
    assert schema_check.compat(REG, new)[2]
    new["entities"][source].update(version=REG["entities"][source]["version"] + 1, migration=PLAN)
    assert schema_check.compat(REG, new)[2] == []


def test_a_version_cannot_go_back():
    old = copy.deepcopy(REG)
    old["entities"]["customer"]["version"] = 2
    assert schema_check.compat(old, REG)[2] == ["customer: a versão voltou atrás"]


def test_the_plan_of_an_earlier_change_does_not_cover_a_new_one():
    old = copy.deepcopy(REG)
    old["entities"]["customer"].update(version=2, migration=PLAN)
    new = copy.deepcopy(old)
    new["entities"]["customer"]["version"] = 3
    new["entities"]["customer"]["fields"].pop("phone")
    assert schema_check.compat(old, new)[2]
    new["entities"]["customer"]["migration"] = {"up": "y.sql", "rollback": "y.down.sql"}
    assert schema_check.compat(old, new)[2] == []
