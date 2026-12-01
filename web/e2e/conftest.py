"""Sobe o app compilado contra o substituto local ou contra um Supabase de verdade.

Local:  BORTYS_TARGETS=web/e2e tools/test_db.sh -c web/e2e/pytest.ini   (depois de `npm run build`)
Real:   defina E2E_SUPABASE_URL, E2E_PUBLISHABLE_KEY, E2E_SERVICE_KEY e E2E_DB_URL e rode
        `python3 -m pytest web/e2e -c web/e2e/pytest.ini`. Só em ambiente descartável.
"""
import contextlib
import importlib.util
import json
import os
import pathlib
import socket
import subprocess
import tempfile
import time
import urllib.error
import urllib.request
import uuid

import psycopg
import pytest
from playwright.sync_api import sync_playwright

WEB = pathlib.Path(__file__).resolve().parents[1]
REAL = "E2E_SUPABASE_URL" in os.environ
PASSWORD = "Senha-sintetica-de-teste-1"


def cnpj(root, branch):
    number = root + branch
    for weights in ([5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2], [6, 5, 4, 3, 2, 9, 8, 7, 6, 5, 4, 3, 2]):
        rest = sum((ord(c) - 48) * w for c, w in zip(number, weights)) % 11
        number += str(0 if rest < 2 else 11 - rest)
    return number


class Backend:
    def __init__(self, url, publishable, service, connect, stub=None):
        self.url, self.publishable, self.service, self.connect, self.stub = url, publishable, service, connect, stub

    def api(self, path, body=None, token=None, key=None, method=None):
        """Chamada direta à autenticação ou à API de dados; devolve (código, conteúdo)."""
        key = key or self.publishable
        headers = {"apikey": key, "content-type": "application/json"}
        if token or not key.startswith("sb_"):
            headers["authorization"] = f"Bearer {token or key}"
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.url + path, data=data, headers=headers,
                                         method=method or ("POST" if body is not None else "GET"))
        try:
            with urllib.request.urlopen(request, timeout=20) as response:
                raw = response.read()
                return response.status, json.loads(raw) if raw else None
        except urllib.error.HTTPError as error:
            raw = error.read()
            return error.code, json.loads(raw) if raw else None

    def create_user(self, email):
        status, body = self.api("/auth/v1/admin/users", {"email": email, "password": PASSWORD, "email_confirm": True},
                                key=self.service)
        assert status in (200, 201), (status, body)
        return body["id"]

    def sql(self, statement, params=None, user=None, aal="aal1"):
        """Como administrador do banco, ou como a pessoa indicada."""
        with self.connect() as conn, conn.transaction():
            if user:
                conn.execute("set local role authenticated")
                conn.execute("select set_config('request.jwt.claims', %s, true)",
                             [json.dumps({"sub": user, "aal": aal})])
            cursor = conn.execute(statement, params)
            return cursor.fetchall() if cursor.description else []


@pytest.fixture(scope="session")
def backend():
    if REAL:
        yield Backend(os.environ["E2E_SUPABASE_URL"], os.environ["E2E_PUBLISHABLE_KEY"],
                      os.environ["E2E_SERVICE_KEY"], lambda: psycopg.connect(os.environ["E2E_DB_URL"]))
        return
    # o instalador do modelo é o mesmo dos testes do banco
    spec = importlib.util.spec_from_file_location("modelo", WEB.parent / "tests" / "conftest.py")
    db = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(db)
    from stub import PUBLISHABLE, SERVICE, Stub
    root = db.Db("postgres")
    root.admin(db.SUPABASE_ROLES)
    root.admin(f"create database e2e owner {db.OWNER_ROLE}")
    model = db.Db("e2e")
    with model.owner() as conn:
        conn.execute(db.SUPABASE_DEFAULTS)
    db.install(model)
    stub = Stub(model.connect)
    yield Backend(stub.url, PUBLISHABLE, SERVICE, model.connect, stub)
    stub.close()


@pytest.fixture(scope="session")
def world(backend):
    """Duas empresas sintéticas e pessoas em situações diferentes."""
    run = uuid.uuid4().hex[:8]
    people = {name: f"{name}-{run}@exemplo.test" for name in
              ["plataforma", "dona-a", "dono-b", "sem-conta", "suspensa", "convidada"]}
    ids = {name: backend.create_user(email) for name, email in people.items()}
    backend.sql("insert into public.platform_staff (user_id, role) values (%s, 'owner')", [ids["plataforma"]])
    accounts = {}
    base = int(run, 16) % 80_000_000
    for index, (key, owner) in enumerate([("a", "dona-a"), ("b", "dono-b")]):
        root = f"{10_000_000 + base + index:08d}"
        tenant = str(backend.sql(
            # vagas de sobra: os testes de acesso convidam várias pessoas
            "select public.platform_provision_tenant(%s, %s, %s, 5, 200, 2, 'company', %s)",
            [f"Empresa {key.upper()} {run}", f"e2e-{key}-{run}", ids[owner], root],
            user=ids["plataforma"], aal="aal2")[0][0])
        for branch, name in [("0001", f"Matriz {key.upper()}"), ("0002", f"Filial {key.upper()}")]:
            backend.sql("select public.create_unit(%s, %s, null, %s)", [tenant, name, cnpj(root, branch)],
                        user=ids[owner])
        accounts[key] = {"id": tenant, "name": f"Empresa {key.upper()} {run}"}
    for name in ["suspensa", "convidada"]:
        membership = backend.sql("select public.invite_member(%s, %s)", [accounts["a"]["id"], ids[name]],
                                 user=ids["dona-a"])[0][0]
        if name == "suspensa":
            backend.sql("select public.accept_invitation(%s)", [accounts["a"]["id"]], user=ids[name])
            backend.sql("select public.set_membership_status(%s, %s, 'suspended')",
                        [accounts["a"]["id"], membership], user=ids["dona-a"])
    return {"people": people, "ids": ids, "accounts": accounts, "password": PASSWORD}


def free_port():
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class AppUrl(str):
    """O endereço do app, com o arquivo para onde vai o que o servidor registra."""
    log_path: str


@contextlib.contextmanager
def running_app(env):
    port = free_port()
    # a saída vai para um arquivo: num cano que ninguém lê, o servidor para quando ele enche
    log = tempfile.NamedTemporaryFile()
    process = subprocess.Popen(
        ["node", "node_modules/next/dist/bin/next", "start", "-H", "127.0.0.1", "-p", str(port)], cwd=WEB,
        env={**os.environ, "NODE_ENV": "production", "NEXT_TELEMETRY_DISABLED": "1", **env},
        stdout=log, stderr=subprocess.STDOUT)
    url = AppUrl(f"http://localhost:{port}")
    url.log_path = log.name
    try:
        for _ in range(150):
            try:
                urllib.request.urlopen(url + "/favicon.ico", timeout=2)
                break
            except urllib.error.HTTPError:
                break
            except OSError:
                time.sleep(0.2)
        yield url
    finally:
        process.terminate()
        process.wait(timeout=20)
        log.seek(0)
        (WEB / "e2e" / "app.log").write_bytes(log.read())
        log.close()


@pytest.fixture(scope="session")
def app(backend):
    assert (WEB / ".next" / "BUILD_ID").exists(), "compile antes: npm run build (em web/)"
    with running_app({"SUPABASE_URL": backend.url, "SUPABASE_PUBLISHABLE_KEY": backend.publishable}) as url:
        yield url


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch()
        yield instance
        instance.close()


@pytest.fixture
def page(browser, app):
    context = browser.new_context(base_url=app)
    page = context.new_page()
    page.problems = []
    page.on("pageerror", lambda error: page.problems.append(str(error)))
    page.on("console", lambda message: page.problems.append(message.text)
            if "Content Security Policy" in message.text else None)
    yield page
    context.close()


@pytest.fixture
def stub_only(backend):
    if backend.stub is None:
        pytest.skip("depende de controlar o servidor de autenticação")
    return backend.stub


@pytest.fixture
def real_only(backend):
    if backend.stub is not None:
        pytest.skip("só prova algo contra o servidor de autenticação de verdade")
    return backend
