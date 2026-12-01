"""Substituto local do Supabase para os testes do app, quando não há Docker.

Imita só o que o app usa da autenticação e da API de dados. A parte do banco é real: as migrações
do projeto, o papel `authenticated` e a RLS. Na automação os mesmos testes rodam contra o
Supabase de verdade; este arquivo não prova nada sobre o servidor de autenticação.
"""
import contextlib
import datetime
import json
import re
import secrets
import threading
import time
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
import psycopg
from cryptography.hazmat.primitives.asymmetric import ec
from psycopg import sql

PUBLISHABLE = "sb_publishable_local_de_teste"
SERVICE = "chave-de-servico-so-do-substituto"
TABLES = {"memberships", "tenants", "units", "roles", "role_assignments", "permissions", "role_permissions"}
FUNCTIONS = {"create_invitation", "invitation_preview", "accept_invitation_link", "invitation_directory",
             "set_membership_status", "save_role", "assign_role", "unassign_role"}
NAME = re.compile(r"^[a-z_]+$")
MAX_ROWS = 1000


class Stub:
    def __init__(self, connect):
        self.connect = connect
        # como nos projetos novos do Supabase: assinatura assimétrica, que o app confere sozinho
        self.key = ec.generate_private_key(ec.SECP256R1())
        self.kid = secrets.token_hex(8)
        self.logout_broken = False
        self.users = {}      # email -> dict
        self.sessions = {}   # session_id -> user id
        self.refresh = {}    # refresh token -> session_id
        self.lifetime = 3600
        self.throttle = False
        self.requests = []
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                stub.handle(self, "GET")

            def do_POST(self):
                stub.handle(self, "POST")

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_port}"
        threading.Thread(target=self.server.serve_forever, daemon=True).start()

    def close(self):
        self.server.shutdown()
        self.server.server_close()

    # ───────── autenticação ─────────
    def create_user(self, email, password, anonymous=False):
        user = {"id": str(uuid.uuid4()), "email": email, "password": password, "is_anonymous": anonymous}
        self.users[email] = user
        return user["id"]

    def public_user(self, user):
        return {"id": user["id"], "email": user["email"], "aud": "authenticated", "role": "authenticated",
                "is_anonymous": user["is_anonymous"], "app_metadata": {}, "user_metadata": {},
                "created_at": "2026-01-01T00:00:00Z"}

    def issue(self, user, session_id=None, lifetime=None):
        session_id = session_id or str(uuid.uuid4())
        self.sessions[session_id] = user["id"]
        expires = int(time.time()) + (self.lifetime if lifetime is None else lifetime)
        claims = {"sub": user["id"], "email": user["email"], "role": "authenticated", "aud": "authenticated",
                  "aal": "aal1", "session_id": session_id, "is_anonymous": user["is_anonymous"], "exp": expires,
                  "iat": int(time.time()), "jti": secrets.token_hex(8)}
        token = secrets.token_urlsafe(24)
        self.refresh[token] = session_id
        access = jwt.encode(claims, self.key, algorithm="ES256", headers={"kid": self.kid})
        return {"access_token": access, "token_type": "bearer",
                "expires_in": max(expires - int(time.time()), 0), "expires_at": expires, "refresh_token": token,
                "user": self.public_user(user)}

    def claims(self, bearer, allow_expired=False):
        try:
            return jwt.decode(bearer, self.key.public_key(), algorithms=["ES256"], audience="authenticated",
                              options={"verify_exp": not allow_expired})
        except jwt.PyJWTError:
            return None

    def jwks(self):
        public = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(self.key.public_key()))
        return {"keys": [{**public, "kid": self.kid, "alg": "ES256", "use": "sig", "key_ops": ["verify"]}]}

    def user_by_id(self, user_id):
        return next(u for u in self.users.values() if u["id"] == user_id)

    # ───────── roteamento ─────────
    def handle(self, request, method):
        url = urllib.parse.urlsplit(request.path)
        query = urllib.parse.parse_qs(url.query, keep_blank_values=True)
        length = int(request.headers.get("content-length") or 0)
        body = json.loads(request.rfile.read(length) or b"{}") if length else {}
        bearer = (request.headers.get("authorization") or "").removeprefix("Bearer ").strip()
        apikey = request.headers.get("apikey")
        self.requests.append((method, url.path, apikey))
        if url.path == "/auth/v1/.well-known/jwks.json":
            return self.reply(request, 200, self.jwks())
        if apikey not in (PUBLISHABLE, SERVICE):
            return self.reply(request, 401, {"message": "Invalid API key"})
        if url.path == "/auth/v1/token" and method == "POST":
            return self.token(request, query.get("grant_type", [""])[0], body)
        if url.path == "/auth/v1/admin/users" and method == "POST":
            if apikey != SERVICE:
                return self.reply(request, 401, {"msg": "not admin"})
            return self.reply(request, 200, {"id": self.create_user(body["email"], body["password"])})
        if url.path in ("/auth/v1/user", "/auth/v1/logout"):
            claims = self.claims(bearer)
            if not claims or claims["session_id"] not in self.sessions:
                return self.reply(request, 403, {"code": 403, "error_code": "session_not_found", "msg": "no session"})
            if url.path == "/auth/v1/user":
                return self.reply(request, 200, self.public_user(self.user_by_id(claims["sub"])))
            if self.logout_broken:
                return self.reply(request, 500, {"msg": "unavailable"})
            scope = query.get("scope", ["global"])[0]
            ended = {s for s, user in self.sessions.items()
                     if s == claims["session_id"] or (scope == "global" and user == claims["sub"])}
            for session_id in ended:
                del self.sessions[session_id]
            self.refresh = {t: s for t, s in self.refresh.items() if s not in ended}
            return self.reply(request, 204, None)
        if url.path.startswith("/rest/v1/rpc/") and method == "POST":
            return self.rpc(request, url.path.removeprefix("/rest/v1/rpc/"), body, bearer)
        if url.path.startswith("/rest/v1/"):
            return self.rest(request, url.path.removeprefix("/rest/v1/"), query, bearer)
        return self.reply(request, 404, {"message": "not found"})

    def token(self, request, grant, body):
        if self.throttle:
            return self.reply(request, 429, {"code": 429, "error_code": "over_request_rate_limit", "msg": "slow down"})
        if grant == "password":
            user = self.users.get(body.get("email", "").lower())
            if not user or not secrets.compare_digest(user["password"], body.get("password", "")):
                return self.reply(request, 400, {"code": 400, "error_code": "invalid_credentials",
                                                 "msg": "Invalid login credentials"})
            return self.reply(request, 200, self.issue(user))
        if grant == "refresh_token":
            session_id = self.refresh.pop(body.get("refresh_token"), None)
            if session_id not in self.sessions:
                return self.reply(request, 400, {"code": 400, "error_code": "refresh_token_not_found", "msg": "gone"})
            return self.reply(request, 200, self.issue(self.user_by_id(self.sessions[session_id]), session_id, 3600))
        return self.reply(request, 400, {"msg": "unsupported grant"})

    # ───────── dados: só o necessário, sempre como o papel do cliente ─────────
    def rest(self, request, table, query, bearer):
        if table not in TABLES:
            return self.reply(request, 404, {"message": "not found"})
        claims = None
        if bearer and bearer != PUBLISHABLE:
            claims = self.claims(bearer)
            if not claims:
                return self.reply(request, 401, {"code": "PGRST301", "message": "invalid token"})
        columns = query.pop("select", ["*"])[0].split(",")
        order = query.pop("order", [None])[0]
        limit = query.pop("limit", [None])[0]
        offset = query.pop("offset", [None])[0]
        assert all(NAME.match(c) for c in columns)
        statement = sql.SQL("select {} from public.{}").format(
            sql.SQL(",").join(map(sql.Identifier, columns)), sql.Identifier(table))
        where, params = [], []
        for column, (value,) in query.items():
            operator, _, operand = value.partition(".")
            if operator in ("eq", "neq"):
                comparison = "=" if operator == "eq" else "<>"
                where.append(sql.SQL("{}::text " + comparison + " %s").format(sql.Identifier(column)))
                params.append(operand)
            elif operator == "in":
                where.append(sql.SQL("{}::text = any(%s)").format(sql.Identifier(column)))
                params.append([v.strip('"') for v in operand.strip("()").split(",")])
            else:
                return self.reply(request, 400, {"message": "unsupported filter"})
        if where:
            statement += sql.SQL(" where ") + sql.SQL(" and ").join(where)
        if order:
            statement += sql.SQL(" order by {}").format(
                sql.SQL(",").join(sql.Identifier(item.split(".")[0]) for item in order.split(",")))
        # como a API de dados: nunca entrega mais que o teto de linhas
        statement += sql.SQL(" limit {}").format(sql.Literal(min(int(limit or MAX_ROWS), MAX_ROWS)))
        if offset:
            statement += sql.SQL(" offset {}").format(sql.Literal(int(offset)))
        try:
            with self.client(claims) as conn:
                rows = self.rows(conn.execute(statement, params))
        except psycopg.Error as error:
            return self.reply(request, 403, {"code": error.sqlstate, "message": "refused"})
        return self.reply(request, 200, rows)

    def rpc(self, request, function, body, bearer):
        if function not in FUNCTIONS:
            return self.reply(request, 404, {"code": "PGRST202", "message": "not found"})
        claims = None
        if bearer and bearer != PUBLISHABLE:
            claims = self.claims(bearer)
            if not claims:
                return self.reply(request, 401, {"code": "PGRST301", "message": "invalid token"})
        assert all(NAME.match(name) for name in body)
        arguments = sql.SQL(",").join(sql.SQL("{} => %s").format(sql.Identifier(name)) for name in body)
        statement = sql.SQL("select * from public.{}({})").format(sql.Identifier(function), arguments)
        try:
            with self.client(claims) as conn:
                returns_set = conn.execute(
                    "select proretset from pg_proc where oid = %s::regproc", [f"public.{function}"]).fetchone()[0]
                rows = self.rows(conn.execute(statement, list(body.values())))
        except psycopg.Error as error:
            status = {"42501": 403, "23505": 409}.get(error.sqlstate, 400)
            return self.reply(request, status, {"code": error.sqlstate, "message": error.diag.message_primary})
        if returns_set:
            return self.reply(request, 200, rows)
        value = next(iter(rows[0].values()))
        return self.reply(request, 204, None) if value in (None, "") else self.reply(request, 200, value)

    @contextlib.contextmanager
    def client(self, claims):
        """Uma transação com o papel de quem pede, como a API de dados faz."""
        with self.connect() as conn, conn.transaction():
            conn.execute("set local role " + ("authenticated" if claims else "anon"))
            conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps(claims or {})])
            yield conn

    @staticmethod
    def rows(cursor):
        def plain(value):
            if isinstance(value, uuid.UUID):
                return str(value)
            return value.isoformat() if isinstance(value, datetime.datetime) else value

        names = [d.name for d in cursor.description]
        return [{n: plain(v) for n, v in zip(names, row)} for row in cursor.fetchall()]

    def reply(self, request, status, payload):
        data = b"" if payload is None else json.dumps(payload).encode()
        request.send_response(status)
        request.send_header("content-type", "application/json")
        request.send_header("content-length", str(len(data)))
        request.end_headers()
        request.wfile.write(data)
