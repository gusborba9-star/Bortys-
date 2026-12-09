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
    if new != REG:
        new["registryVersion"] += 1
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
    new["registryVersion"] += 1
    gone = new["entities"].pop("customer")
    new["relations"] = [r for r in new["relations"] if "customer" != r["from"]]
    assert gone and any("customer: removida sem plano" in e for e in schema_check.compat(REG, new)[2])
    new["removals"] = {"customer": PLAN}
    new["registryVersion"] += 1
    assert not any(e.startswith("customer:") for e in schema_check.compat(REG, new)[2])


@pytest.mark.parametrize("change", [
    lambda rels: rels.pop(0),
    lambda rels: rels[0].update(optional=not rels[0]["optional"]),
])
def test_changing_a_relation_needs_a_new_version_and_plan(change):
    new = copy.deepcopy(REG)
    new["registryVersion"] += 1
    source = new["relations"][0]["from"]
    change(new["relations"])
    assert schema_check.compat(REG, new)[2]
    new["entities"][source].update(version=REG["entities"][source]["version"] + 1, migration=PLAN)
    new["registryVersion"] += 1
    assert schema_check.compat(REG, new)[2] == []


def test_a_version_cannot_go_back():
    old = copy.deepcopy(REG)
    old["registryVersion"] += 1
    old["entities"]["customer"]["version"] = REG["entities"]["customer"]["version"] + 1
    assert schema_check.compat(old, REG)[2] == [
        "registro: registryVersion voltou atrás",
        "customer: a versão voltou atrás",
    ]


def test_the_plan_of_an_earlier_change_does_not_cover_a_new_one():
    old = copy.deepcopy(REG)
    old["registryVersion"] += 1
    base = REG["entities"]["customer"]["version"]
    old["entities"]["customer"].update(version=base + 1, migration=PLAN)
    new = copy.deepcopy(old)
    new["registryVersion"] += 1
    new["entities"]["customer"]["version"] = base + 2
    new["entities"]["customer"]["fields"].pop("phone")
    assert schema_check.compat(old, new)[2]
    new["entities"]["customer"]["migration"] = {"up": "y.sql", "rollback": "y.down.sql"}
    new["registryVersion"] += 1
    assert schema_check.compat(old, new)[2] == []


# ───────────────────────────── migrações do banco ─────────────────────────────

FIRST = "supabase/migrations/20260101000000_inicio.sql"
LATER = "supabase/migrations/20260102000000_depois.sql"
RISK_NOTE = "-- risco: apaga a coluna antiga; volta recriando e copiando do backup\n"


def migrated(repo):
    """Repositório com uma migração já integrada."""
    repo.write(FIRST, "create table public.a (id int);\n")
    repo.base = repo.commit()
    return repo


def gate(repo):
    repo.commit()
    return repo.tool("migration_check.py", "gate", repo.base)


def test_the_repository_migrations_pass_the_folder_check():
    done = subprocess.run([sys.executable, "tools/migration_check.py"], cwd=ROOT, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout


def test_a_new_later_migration_is_accepted(repo):
    migrated(repo).write(LATER, "create table public.b (id int);\n")
    assert gate(repo)[0] == 0


def test_the_first_migrations_of_a_repository_are_accepted(repo):
    repo.write(FIRST, "create table public.a (id int);\n")
    assert gate(repo)[0] == 0


@pytest.mark.parametrize("text", ["create table public.a (id bigint);\n", "create table public.a (id int);\n\n"])
def test_an_integrated_migration_cannot_change(repo, text):
    migrated(repo).write(FIRST, text)
    code, out = gate(repo)
    assert code == 1 and "já integrada foi alterada" in out


def test_an_integrated_migration_cannot_be_removed_or_renamed(repo):
    migrated(repo)
    (repo.path / FIRST).rename(repo.path / "supabase/migrations/20260101000000_outro.sql")
    code, out = gate(repo)
    assert code == 1 and "removida ou renomeada" in out


REALIGN = "supabase/migrations/20260101000001_inicio.sql"


def realign(repo, text):
    """Troca a versão do arquivo integrado pela que o banco hospedado registrou."""
    (repo.path / FIRST).unlink()
    repo.write(REALIGN, text)
    repo.write("supabase/realigned.json", '{"20260101000000_inicio.sql": "20260101000001_inicio.sql"}\n')


def test_a_listed_rename_with_identical_content_is_accepted(repo):
    realign(migrated(repo), "create table public.a (id int);\n")
    assert gate(repo)[0] == 0


def test_a_listed_rename_cannot_change_the_content(repo):
    realign(migrated(repo), "create table public.a (id bigint);\n")
    code, out = gate(repo)
    assert code == 1 and "conteúdo idêntico" in out


def test_a_rename_not_listed_is_still_refused(repo):
    migrated(repo)
    (repo.path / FIRST).unlink()
    repo.write(REALIGN, "create table public.a (id int);\n")
    code, out = gate(repo)
    assert code == 1 and "removida ou renomeada" in out


def test_a_new_migration_cannot_come_before_an_integrated_one(repo):
    migrated(repo).write("supabase/migrations/20251231000000_antes.sql", "create table public.b (id int);\n")
    code, out = gate(repo)
    assert code == 1 and "versão anterior" in out


@pytest.mark.parametrize("name", ["down.sql", "20260103_curta.sql", "20260103000000_Maiuscula.sql",
                                  "20260103000000_notas.md"])
def test_only_migration_files_live_in_the_folder(repo, name):
    migrated(repo).write(f"supabase/migrations/{name}", "select 1;\n")
    repo.commit()
    code, out = repo.tool("migration_check.py")
    assert code == 1 and name in out


def test_two_migrations_cannot_share_a_version(repo):
    migrated(repo).write("supabase/migrations/20260101000000_gemea.sql", "select 1;\n")
    repo.commit()
    code, out = repo.tool("migration_check.py")
    assert code == 1 and "versão repetida" in out


@pytest.mark.parametrize("sql", [
    "drop table public.a;",
    "  DROP\n  POLICY p on public.a;",
    "drop trigger t on public.a;",
    "drop function app.f();",
    "truncate public.a;",
    "delete from public.a;",
    "alter table public.a drop column id;",
    "alter table public.a drop id;",
    "alter table public.a rename column id to code;",
    "alter table public.a disable row level security;",
    "alter table public.a disable trigger all;",
    "alter table public.a no force row level security;",
    "with x as (delete from public.a returning *) select count(*) from x;",
    "do $$ begin execute 'drop table public.a'; end $$;",
    "do $x$ begin delete from public.a; end $x$;",
    "select 'a;b'; /* ; */ drop schema app cascade;",
])
def test_a_destructive_migration_needs_a_written_risk(repo, sql):
    migrated(repo).write(LATER, sql + "\n")
    code, out = gate(repo)
    assert code == 1 and "-- risco:" in out
    repo.write(LATER, RISK_NOTE + sql + "\n")
    assert gate(repo)[0] == 0


@pytest.mark.parametrize("note", ["-- risco:\n", "-- risco: sim\n", "select 1; -- risco: texto longo o bastante aqui\n"])
def test_an_empty_risk_note_does_not_count(repo, note):
    migrated(repo).write(LATER, note + "drop table public.a;\n")
    assert gate(repo)[0] == 1


@pytest.mark.parametrize("sql", [
    "-- drop table public.a;\nselect 1;",
    "create function app.f() returns void language sql as $$ delete from public.a $$;",
    "create or replace function app.f() returns void language plpgsql as $f$ begin truncate public.a; end $f$;",
    "create trigger t before truncate on public.a for each statement execute function app.f();",
    "create trigger t before update or delete on public.a for each row execute function app.f();",
    "create trigger t before truncate or delete on public.a for each statement execute function app.f();",
    "revoke truncate, references on public.a from authenticated;",
    "grant select on public.a to authenticated;",
])
def test_ordinary_changes_do_not_ask_for_a_risk_note(repo, sql):
    migrated(repo).write(LATER, sql + "\n")
    code, out = gate(repo)
    assert code == 0, out


def test_the_migration_gate_refuses_an_unknown_base(repo):
    migrated(repo)
    assert repo.tool("migration_check.py", "gate", "0" * 40)[0] != 0


def test_a_price_in_code_of_a_merged_branch_is_not_taken_for_a_commercial_document(repo):
    """Em commit de merge o diff vinha junto da mensagem e um preço em arquivo de código reprovava o envio."""
    repo.git("checkout", "-qb", "lado")
    repo.write("web/teste.py", "assert texto == 'Total: R$ 80,00'\n")
    repo.commit()
    repo.git("checkout", "-q", "-")
    repo.write("outro.txt", "x\n")
    repo.commit()
    repo.git("merge", "-q", "--no-ff", "-m", "junta", "lado")
    assert repo.tool("secret_scan.py", "--range", repo.base)[0] == 0
    # num documento, continua reprovando
    repo.git("checkout", "-qb", "lado2")
    repo.write("docs/plano.md", "O plano custa R$ 80 por mês.\n")
    repo.commit()
    code, out = repo.tool("secret_scan.py", "--range", repo.base)
    assert code == 1 and "valor comercial em documento" in out
