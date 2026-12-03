"""Banco descartável por teste, clonado de um molde já semeado.

Os testes agem como o cliente real: papel `authenticated` com claims JWT.
A conexão administrativa serve só para preparar cenários e para ataques
"por dentro" (por exemplo, tentar violar chaves estrangeiras sem RLS).

Com BORTYS_REMOTE=1 os testes rodam num projeto Supabase descartável. Ver `tests/remote.py`.
"""
import contextlib
import itertools
import json
import os
import pathlib
import threading
import time
import uuid

import psycopg
import pytest

import remote

ROOT = pathlib.Path(__file__).resolve().parents[1]
MIGRATIONS = ROOT / "supabase" / "migrations"
# a mesma lista, na mesma ordem, que o Supabase aplica
SQL_FILES = sorted(p.name for p in MIGRATIONS.glob("*.sql"))
MODULE_ORDER = ["crm", "sales", "scheduling", "service", "inventory", "finance", "connect"]


def sql_text(name):
    folder = ROOT / "db" if name == "down.sql" else MIGRATIONS
    return (folder / name).read_text(encoding="utf-8")


def uid(n):
    return str(uuid.UUID(int=n))


PLATFORM, SUPPORT = uid(1), uid(2)
OWNER_A, OWNER_B = uid(10), uid(20)
TAX_ROOTS = {"a": "10000001", "b": "20000002"}
NEW_UNIT = "select public.create_unit(%s, %s, %s, %s)"
_branches = itertools.count(100)

# Como no Supabase: quem instala é o dono do banco e não é superusuário (lá, o papel `postgres`).
# Assim as funções privilegiadas rodam, aqui, com o mesmo poder que terão no projeto real.
OWNER_ROLE = "bortys_dono"
SUPABASE_ROLES = """
do $$
declare r text;
begin
  foreach r in array array['anon', 'authenticated', 'service_role'] loop
    if not exists (select 1 from pg_roles where rolname = r) then
      execute format('create role %I nologin', r);
    end if;
  end loop;
  if not exists (select 1 from pg_roles where rolname = 'bortys_dono') then
    create role bortys_dono login nosuperuser createrole createdb bypassrls;
  end if;
end $$;
grant anon, authenticated, service_role to bortys_dono with admin option;
"""
# O que o Supabase concede, por padrão, a tudo que o dono cria em `public`. Reproduzido no banco local
# para que a instalação seja testada contra os mesmos privilégios do projeto real.
SUPABASE_DEFAULTS = """
alter default privileges in schema public grant all on tables to anon, authenticated, service_role;
alter default privileges in schema public grant all on sequences to anon, authenticated, service_role;
alter default privileges in schema public grant all on functions to anon, authenticated, service_role;
grant usage on schema public to service_role;
"""


def cnpj(root, branch="0001"):
    """Implementação independente da do banco, com os pesos escritos por extenso."""
    number = root + branch
    for weights in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        rest = sum((ord(c) - 48) * w for c, w in zip(number, weights)) % 11
        number += str(0 if rest < 2 else 11 - rest)
    return number


def pytest_collection_modifyitems(config, items):
    """`BORTYS_SHARD=2/4` roda só uma parte da suíte; juntas, as partes cobrem todos os testes."""
    shard = os.environ.get("BORTYS_SHARD")
    if not shard:
        return
    part, parts = map(int, shard.split("/"))
    if not 1 <= part <= parts:
        raise pytest.UsageError("BORTYS_SHARD inválido")
    keep = items[part - 1::parts]
    config.hook.pytest_deselected(items=[i for i in items if i not in set(keep)])
    items[:] = keep


class Db:
    def __init__(self, name):
        self.name = name

    def connect(self, autocommit=True, user=None):
        return psycopg.connect(
            host=os.environ["BORTYS_PGHOST"], port=os.environ["BORTYS_PGPORT"],
            user=user or os.environ.get("BORTYS_PGUSER", "postgres"), dbname=self.name, autocommit=autocommit)

    def owner(self, autocommit=True):
        """Conexão de quem instala e reverte o modelo; no remoto, a própria conta informada."""
        return self.connect(autocommit, None if remote.ENABLED else OWNER_ROLE)

    @contextlib.contextmanager
    def pooled(self):
        """Conexão em modo de confirmação automática; no remoto é reaproveitada, pelo custo de abrir.

        Linhas de execução paralelas abrem e fecham a própria conexão: o pool tem poucas vagas.
        """
        if not remote.ENABLED or threading.current_thread() is not threading.main_thread():
            with self.connect() as conn:
                yield conn
        else:
            with remote.reused(self) as conn:
                yield conn

    @contextlib.contextmanager
    def session(self, user=None, role="authenticated", aal="aal1", email=None):
        """Uma transação com o papel do cliente; confirma se não houver erro."""
        with self.pooled() as conn, conn.transaction():
            conn.execute(f"set local role {role}")
            claims = {"sub": user, "aal": aal} if user else {}
            if email is not None:
                claims["email"] = email
            conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps(claims)])
            yield conn

    def run(self, user, sql, params=None, **kw):
        with self.session(user, **kw) as conn:
            cur = conn.execute(sql, params)
            return cur.fetchall() if cur.description else cur.rowcount

    def one(self, user, sql, params=None, **kw):
        return self.run(user, sql, params, **kw)[0][0]

    def platform(self, sql, params=None):
        return self.run(PLATFORM, sql, params, aal="aal2")

    def admin(self, sql, params=None):
        with self.pooled() as conn:
            cur = conn.execute(sql, params)
            return cur.fetchall() if cur.description else cur.rowcount

    def fails(self, sqlstate, user, sql, params=None, **kw):
        """Exige que o comando falhe com o código informado e devolve a mensagem."""
        with pytest.raises(psycopg.Error) as err:
            self.run(user, sql, params, **kw)
        assert err.value.sqlstate == sqlstate, f"{err.value.sqlstate}: {err.value}"
        return str(err.value)

    def admin_fails(self, sqlstate, sql, params=None):
        with pytest.raises(psycopg.Error) as err:
            self.admin(sql, params)
        assert err.value.sqlstate == sqlstate, f"{err.value.sqlstate}: {err.value}"

    def unit_args(self, tenant, name="x", entity=None):
        """Argumentos de `NEW_UNIT` com um CNPJ válido para a empresa legal."""
        sql = "select id::text, tax_root from public.legal_entities where tenant_id = %s"
        if entity is None:
            entity, tax_root = self.admin(sql + " and active order by created_at, id limit 1", [tenant])[0]
        else:
            tax_root = self.admin(sql + " and id = %s", [tenant, entity])[0][1]
        number = next(_branches)
        if tax_root is None:
            tax_root = f"{90000000 + number}"
            self.admin("update public.legal_entities set tax_root = %s where id = %s", [tax_root, entity])
        return [tenant, name, entity, cnpj(tax_root, f"{number:04d}")]

    def new_unit(self, tenant, owner, name="x", entity=None):
        return str(self.one(owner, NEW_UNIT, self.unit_args(tenant, name, entity)))

    def member(self, tenant, owner, n, permissions, unit=None, role_key=None):
        """Convida, aceita e atribui um papel com as permissões dadas."""
        user = uid(n)
        membership = self.one(owner, "select public.invite_member(%s, %s)", [tenant, user])
        self.run(user, "select public.accept_invitation(%s)", [tenant])
        role = self.one(owner, "select public.save_role(%s, %s, %s, %s)",
                        [tenant, role_key or f"r{n}", f"Papel {n}", permissions])
        self.run(owner, "select public.assign_role(%s, %s, %s, %s)", [tenant, membership, role, unit])
        return user, membership, role


def insert(db, user, table, values):
    cols = ", ".join(values)
    marks = ", ".join(["%s"] * len(values))
    returning = "returning id" if table not in ("role_permissions",) else ""
    return str(db.one(user, f"insert into public.{table} ({cols}) values ({marks}) {returning}",
                      list(values.values())))


def seed_company(db, slug, owner):
    # quantidades de teste, folgadas; os limites têm testes próprios
    tax_root = TAX_ROOTS[slug]
    t = str(db.platform("select public.platform_provision_tenant(%s, %s, %s, 10, 60, 3, 'company', %s)",
                        [f"Empresa {slug}", slug, owner, tax_root])[0][0])
    d = {"tenant": t, "owner": owner, "tax_root": tax_root}
    d["unit"] = str(db.one(owner, NEW_UNIT, [t, "Matriz", None, cnpj(tax_root, "0001")]))
    d["unit2"] = str(db.one(owner, NEW_UNIT, [t, "Filial", None, cnpj(tax_root, "0002")]))
    for module in MODULE_ORDER:
        db.platform("select public.platform_set_entitlement(%s, %s, null, 'teste de contrato')", [t, module])
        db.run(owner, "select public.set_tenant_module(%s, %s, true)", [t, module])
    base = {"tenant_id": t}
    unit = {"tenant_id": t, "unit_id": d["unit"]}
    d["customer"] = insert(db, owner, "customers", {**base, "name": f"Cliente secreto {slug}", "phone": "11 90000-0000"})
    d["asset"] = insert(db, owner, "customer_assets", {**base, "customer_id": d["customer"], "kind": "pet", "label": "Rex"})
    d["item"] = insert(db, owner, "catalog_items", {**base, "kind": "product", "name": "Peça", "price_cents": 1000})
    d["request"] = insert(db, owner, "service_requests", {**unit, "customer_id": d["customer"], "summary": "Revisar"})
    d["quote"] = insert(db, owner, "quotes", {**unit, "customer_id": d["customer"], "request_id": d["request"]})
    d["line"] = insert(db, owner, "quote_lines", {**unit, "quote_id": d["quote"], "description": "Serviço",
                                                  "quantity": 2, "unit_price_cents": 5000})
    d["resource"] = insert(db, owner, "resources", {**unit, "name": "Bancada"})
    d["booking"] = insert(db, owner, "bookings", {**unit, "resource_id": d["resource"], "customer_id": d["customer"],
                                                  "starts_at": "2031-01-10 10:00+00", "ends_at": "2031-01-10 11:00+00",
                                                  "status": "confirmed"})
    d["work_order"] = insert(db, owner, "work_orders", {**unit, "customer_id": d["customer"]})
    d["stock"] = insert(db, owner, "stock_items", {**unit, "catalog_item_id": d["item"]})
    d["movement"] = insert(db, owner, "stock_movements", {**unit, "stock_item_id": d["stock"], "delta": 5,
                           "reason": "receipt", "source_type": "seed", "source_id": "1"})
    d["ledger"] = insert(db, owner, "ledger_entries", {**unit, "direction": "in", "amount_cents": 10000,
                                                       "source_type": "seed", "source_id": "1"})
    d["payment"] = insert(db, owner, "payment_references", {**unit, "provider": "manual", "external_id": "p-1"})
    d["conversation"] = insert(db, owner, "conversations", {**unit, "customer_id": d["customer"], "channel": "phone"})
    d["message"] = insert(db, owner, "messages", {**unit, "conversation_id": d["conversation"],
                                                  "direction": "inbound", "body": "olá"})
    d["consent"] = insert(db, owner, "consent_records", {**base, "customer_id": d["customer"], "purpose": "marketing", "channel": "email",
                                                         "version": "1", "granted": False, "origin": "balcao"})
    d["link"] = insert(db, owner, "external_links", {**base, "entity_type": "customer", "entity_id": d["customer"],
                       "system": "erp", "external_id": "c1", "direction": "inbound", "source_of_truth": "external"})
    return d


def release(db, module, rollout="general"):
    for state in ["implemented", "tested", "security_reviewed", "homologated", "released"]:
        db.platform("select public.platform_set_module_lifecycle(%s, %s, 'teste de liberação')", [module, state])
    db.platform("select public.platform_set_module_rollout(%s, %s, 'teste de liberação')", [module, rollout])


def install(db):
    """Cada migração na própria transação, como o Supabase aplica."""
    with db.owner() as conn:
        for name in SQL_FILES:
            with conn.transaction():
                conn.execute(sql_text(name))


def seed(db):
    db.admin("insert into public.platform_staff (user_id, role) values (%s, 'owner'), (%s, 'support')",
             [PLATFORM, SUPPORT])
    for module in MODULE_ORDER + ["channel"]:  # o canal é liberado, mas cada empresa liga o seu
        release(db, module)
    return {"A": seed_company(db, "a", OWNER_A), "B": seed_company(db, "b", OWNER_B)}


MOLD = "bortys_molde"


def drop_database(root, name):
    """No Supabase um processo interno pode estar no banco, e a conta de teste não pode encerrá-lo."""
    for attempt in range(30):
        try:
            root.admin(f"drop database if exists {name} with (force)")
            return
        except (psycopg.errors.InsufficientPrivilege, psycopg.errors.ObjectInUse):
            if not remote.ENABLED or attempt == 29:
                raise
            time.sleep(1)


def create_copy(root, name):
    """Cópia do molde, com o mesmo dono (sem isso o esquema `public` mudaria de mãos)."""
    owner = "" if remote.ENABLED else f" owner {OWNER_ROLE}"
    root.admin(f"create database {name} template {MOLD}{owner}")


@pytest.fixture(scope="session")
def template():
    """Um banco molde, instalado e semeado uma vez. No modo `reset` remoto, nada a preparar."""
    root = Db("postgres")
    if remote.RESET:
        yield None
        remote.wipe(root, sql_text("down.sql"))
        return
    if remote.CLONE:
        remote.check(root)
        drop_database(root, MOLD)
    if remote.CLONE:
        root.admin(f"create database {MOLD}")
    else:
        root.admin(SUPABASE_ROLES)
        root.admin(f"create database {MOLD} owner {OWNER_ROLE}")
    db = Db(MOLD)
    with db.owner() as conn:
        conn.execute(SUPABASE_DEFAULTS)
    install(db)
    if remote.CLONE:
        remote.allow_test_roles(db)
    world = seed(db)
    if remote.CLONE:
        remote.seal(root, MOLD)
    yield world
    if remote.CLONE:
        drop_database(root, MOLD)


_counter = [0]


@pytest.fixture
def prepared(template):
    """(banco do teste, cenário semeado)."""
    if remote.RESET:
        db = Db("postgres")
        remote.wipe(db, sql_text("down.sql"))
        install(db)
        remote.allow_test_roles(db)
        yield db, seed(db)
        return
    _counter[0] += 1
    name = f"bortys_t{_counter[0]}"
    root = Db("postgres")
    drop_database(root, name)
    create_copy(root, name)
    yield Db(name), template
    remote.forget(name)
    drop_database(root, name)


@pytest.fixture
def db(prepared):
    return prepared[0]


@pytest.fixture
def a(prepared):
    return prepared[1]["A"]


@pytest.fixture
def b(prepared):
    return prepared[1]["B"]
