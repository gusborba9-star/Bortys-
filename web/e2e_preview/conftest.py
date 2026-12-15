"""Homologação da prévia: sobe o app COMPILADO como no Preview da Vercel e abre as páginas de verdade.

Não há banco aqui. As variáveis SUPABASE_* (quando presentes) apontam para um soquete-armadilha local: qualquer
conexão que o app tente fazer é contada, e o teste falha se a conta for diferente de zero.
Uso: `npm --prefix web run build` e depois `python3 -m pytest web/e2e_preview -c web/e2e_preview/pytest.ini`.
"""
import os
import pathlib
import socket
import subprocess
import threading
import time
import urllib.request

import pytest
from playwright.sync_api import sync_playwright

WEB = pathlib.Path(__file__).resolve().parents[1]
TENANT = "00000000-0000-4000-8000-0000000000a1"
CUSTOMER = "00000000-0000-4000-8000-00000000c001"
QUOTE = "00000000-0000-4000-8000-00000000aa01"
ORDER = "00000000-0000-4000-8000-00000000bb01"


class Trap:
    """Escuta numa porta local e conta conexões: é o 'banco hospedado' que nunca pode ser tocado."""

    def __init__(self):
        self.sock = socket.socket()
        self.sock.bind(("127.0.0.1", 0))
        self.sock.listen(16)
        self.port = self.sock.getsockname()[1]
        self.hits = 0
        threading.Thread(target=self._run, daemon=True).start()

    def _run(self):
        while True:
            try:
                conn, _ = self.sock.accept()
            except OSError:
                return
            self.hits += 1
            conn.close()


def free_port():
    s = socket.socket()
    s.bind(("127.0.0.1", 0))
    port = s.getsockname()[1]
    s.close()
    return port


class App:
    def __init__(self, env, trap):
        self.trap = trap
        self.port = free_port()
        self.base = f"http://127.0.0.1:{self.port}"
        full = {k: v for k, v in os.environ.items() if not k.startswith(("SUPABASE_", "VERCEL_", "BORTYS_"))}
        full.update(env)
        self.proc = subprocess.Popen(["npx", "next", "start", "-p", str(self.port)], cwd=WEB, env=full,
                                     stdout=open(os.devnull, 'w'), stderr=subprocess.STDOUT, text=True)
        for _ in range(240):
            try:
                urllib.request.urlopen(self.base + "/login", timeout=2)
                return
            except Exception:
                time.sleep(0.5)
        self.stop()
        raise RuntimeError("o app não subiu")

    def stop(self):
        self.proc.terminate()
        try:
            self.proc.wait(10)
        except subprocess.TimeoutExpired:
            self.proc.kill()


def _app(env_builder):
    trap = Trap()
    app = App(env_builder(trap), trap)
    yield app
    app.stop()


# Preview COM as variáveis de banco presentes (apontando para a armadilha) e SEM elas
@pytest.fixture(scope="module", params=["com_variaveis", "sem_variaveis"])
def preview(request):
    def env(trap):
        base = {"VERCEL_ENV": "preview"}
        if request.param == "com_variaveis":
            base.update({"SUPABASE_URL": f"http://127.0.0.1:{trap.port}", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_armadilha"})
        return base
    yield from _app(env)


# Production de controle: usa as variáveis e tenta falar com o banco (a armadilha); nunca simula
@pytest.fixture(scope="module")
def production():
    yield from _app(lambda trap: {"VERCEL_ENV": "production", "SUPABASE_URL": f"http://127.0.0.1:{trap.port}", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_armadilha"})


@pytest.fixture(scope="module")
def off():
    yield from _app(lambda trap: {"VERCEL_ENV": "preview", "BORTYS_BACKEND": "off", "SUPABASE_URL": f"http://127.0.0.1:{trap.port}", "SUPABASE_PUBLISHABLE_KEY": "sb_publishable_armadilha"})


@pytest.fixture(scope="session")
def browser():
    with sync_playwright() as p:
        b = p.chromium.launch()
        yield b
        b.close()


class Watch:
    """Tudo que a página faz de errado ou de proibido, para a asserção final."""

    def __init__(self, page, base):
        self.problems, self.outside = [], []
        page.on("console", lambda m: self.problems.append(m.text) if m.type == "error" or "ydrat" in m.text else None)
        page.on("pageerror", lambda e: self.problems.append(str(e)))
        page.on("request", lambda r: self.outside.append(r.url) if not r.url.startswith((base, "data:", "blob:")) else None)


@pytest.fixture
def make_page(browser):
    pages = []

    def make(app):
        page = browser.new_page()
        pages.append(page)
        return page, Watch(page, app.base)

    yield make
    for p in pages:
        p.close()
