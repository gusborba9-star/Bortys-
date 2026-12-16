"""Substituto local do Supabase para os testes do app, quando não há Docker.

Imita só o que o app usa da autenticação e da API de dados. A parte do banco é real: as migrações
do projeto, o papel `authenticated` e a RLS. Na automação os mesmos testes rodam contra o
Supabase de verdade; este arquivo não prova nada sobre o servidor de autenticação.
"""
import base64
import contextlib
import datetime
import hashlib
import hmac
import json
import re
import secrets
import struct
import threading
import time
import urllib.parse
import uuid
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import jwt
import psycopg
from psycopg.types.json import Jsonb
from cryptography.hazmat.primitives.asymmetric import ec
from psycopg import sql

PUBLISHABLE = "sb_publishable_local_de_teste"
SERVICE = "chave-de-servico-so-do-substituto"
TABLES = {"stock_items", "stock_movements", "ledger_entries", "catalog_items", "resources", "bookings", "service_requests", "quotes", "quote_lines", "work_orders", "memberships", "tenants", "units", "roles", "role_assignments", "permissions", "role_permissions",
          "customers", "legal_entities", "customer_assets", "consent_records", "customer_relationships", "customer_transfers",
          "customer_imports"}
FUNCTIONS = {"create_invitation", "invitation_preview", "accept_invitation_link", "invitation_directory",
             "set_membership_status", "save_role", "assign_role", "unassign_role", "my_platform_role",
             "tenant_module_status", "set_tenant_module", "platform_tenant_modules", "platform_modules",
             "platform_tenants", "platform_set_module_lifecycle", "platform_set_module_rollout",
             "platform_suspend_module", "platform_set_entitlement", "platform_allow_module",
             "platform_set_tenant_module", "tenant_features_status", "platform_tenant_features", "platform_features", "platform_set_tenant_feature", "platform_set_feature_default", "platform_queue", "platform_queue_events", "platform_replay_event",
             "my_preferences", "set_my_preferences", "record_customer_view", "customer_access_log",
             "orphan_customers", "carteira_overview", "reassign_departed_portfolio", "assign_orphan_customer",
             "customer_match", "start_customer_import", "import_customers", "finish_customer_import",
             "undo_customer_import", "extensible_entities_list", "save_field_definition", "deactivate_field_definition", "field_definitions_list", "activity_presets_list", "apply_activity_preset", "save_automation_rule", "create_document_link", "link_view", "link_pay", "link_message", "link_answer", "link_booking_slots", "link_booking_change", "link_booking_cancel", "publish_order_update", "create_order_request", "cancel_order_request", "share_order_item", "unshare_order_item", "order_channel", "set_booking_change_policy", "booking_change_policy_get", "create_booking_link", "queue_customer_message", "outbox_list", "cancel_outbound_message", "requeue_outbound_message", "document_links_list", "document_link_timeline", "mark_document_link_shared", "revoke_document_link", "links_overview", "set_automation_rule_enabled", "set_automation_task_status", "mark_automation_notification_read", "automation_dashboard", "set_team_term", "customer_timeline", "invite_accountant", "access_deadlines", "set_access_deadline", "advisor_companies", "create_customer_share", "revoke_customer_share", "customer_share_list", "my_customer_shares", "shared_customer_timeline", "save_care_template", "set_care_template_active", "care_templates", "start_care_plan", "add_care_task", "finish_care_task", "reassign_care_task", "cancel_care_plan", "my_followup_queue", "customer_followups", "followup_metrics", "merge_candidates", "merge_customers", "unmerge_customer", "customer_merged_records", "create_customer_link", "create_counter_link", "preview_customer_link", "my_channel_accesses", "my_channel_shares", "revoke_customer_link", "customer_links", "customer_reports", "accept_customer_link", "my_channel_companies", "send_channel_report", "my_channel_reports", "my_channel_consents", "set_my_consent", "my_channel_events", "unlink_channel", "member_names", "customer_workers", "my_menu", "set_my_display_name", "add_customer_professional", "remove_customer_professional", "transfer_customer", "create_channel_entry", "channel_entries", "revoke_channel_entry", "preview_channel_entry", "request_channel_link", "my_channel_requests", "cancel_channel_request", "channel_requests", "channel_request_matches", "approve_channel_request", "reject_channel_request", "reply_channel", "channel_thread", "my_channel_thread", "mark_channel_read", "my_channel_unread", "channel_policy", "set_channel_policy", "channel_queue", "transfer_channel", "hold_channel", "set_channel_mute", "confirm_channel_guidance", "my_channel_sla", "channel_sentinel", "sentinel_policy", "set_sentinel_policy", "resolve_sentinel", "send_channel_checkin", "channel_checkins", "my_channel_checkins", "answer_channel_checkin", "announce_care_closure", "cancel_care_closure", "complete_care_closure", "customer_closures", "my_channel_closure", "due_care_closures", "channel_indicators", "channel_capacity", "acknowledge_incident_notice", "adulthood_notices", "company_privacy", "confirm_guardian_document", "customer_data_export", "company_export_plan", "company_export_page", "company_export_check", "customer_guardians_list", "data_requests_list", "declare_guardian", "end_guardianship", "execute_erasure", "incident_notices_list", "incident_notices_pending", "mark_legal_representation", "my_channel_basis", "my_channel_guardianship", "my_channel_retention", "my_privacy_requests", "platform_close_incident", "platform_incident_add_tenant", "platform_incident_tenants", "platform_incidents", "platform_open_incident", "platform_send_incident_notice", "register_data_request", "reiterate_my_data_request", "request_my_data_right", "resolve_data_request", "retention_rules", "run_adulthood", "set_company_privacy_contact", "set_company_sector", "set_customer_birth_date", "set_my_channel_basis", "my_support_access", "grant_support_access", "deny_support_request", "revoke_support_access", "customer_attachments", "remove_attachment", "customer_field_visits", "field_visits_pending", "schedule_field_visit", "field_visit_checkin", "field_visit_finish", "cancel_field_visit", "resolve_field_visit_followup", "my_field_visits", "answer_field_visit", "confirm_field_visit_guidance", "save_public_profile", "publish_public_profile", "set_public_services", "my_public_profile", "public_profile", "request_public_contact", "public_contact_inbox", "handle_public_contact", "public_contact_pending", "public_contact_matches", "convert_public_contact", "public_booking_slots", "public_booking_status", "request_public_booking", "set_agenda_hours", "add_agenda_absence", "remove_agenda_absence", "set_resource_booking", "set_public_booking_policy", "set_public_booking_mode", "agenda_setup", "public_booking_requests", "decide_public_booking", "receivables_overview", "receivable_payments_list", "open_receivable", "receive_receivable", "reverse_receivable_payment", "cancel_receivable", "open_receivable_plan", "cancel_receivable_plan", "reschedule_receivable", "receivable_history", "receivables_report", "receivables_integrity", "provider_accounts_list", "register_provider_account", "disable_provider_account", "payment_attempts_list", "create_payment_attempt", "cancel_payment_attempt", "payments_reconciliation", "resolve_reconciliation_issue", "fiscal_documents_list", "request_fiscal_document", "request_fiscal_cancellation", "payments_simulator_gate", "customer_finance", "cash_report", "purchasing_overview", "purchase_needs", "compare_purchase_quotes", "upsert_supplier", "set_supplier_price", "set_stock_rule", "set_purchase_settings", "create_purchase_request", "add_purchase_quote", "award_purchase_request", "cancel_purchase_request", "create_purchase_order", "approve_purchase_order", "send_purchase_order", "close_purchase_order", "receive_purchase_order", "payables_overview", "payables_report", "payables_integrity", "bill_purchase_receipt", "open_payable", "pay_payable", "reverse_payable_payment", "cancel_payable", "set_service_recipe", "service_recipes_list", "record_work_order_materials", "return_work_order_material", "work_order_costing", "customer_wallet", "wallet_alerts", "wallet_integrity", "wallet_policies_list", "create_wallet_instrument", "wallet_hold", "wallet_release", "wallet_consume", "wallet_reverse", "apply_wallet_to_receivable", "reverse_wallet_application", "cancel_wallet_instrument", "expire_wallet_instruments", "set_wallet_policy", "refund_wallet_instrument", "reverse_wallet_refund", "sell_wallet_instrument", "set_booking_services", "booking_services_of", "wallet_settlement", "closing_status", "closing_links", "closing_timeline", "closing_board", "closing_settings", "issue_proposal", "withdraw_proposal", "create_acceptance_link", "revoke_acceptance_link", "mark_link_shared", "record_assisted_acceptance", "record_formalization", "effectuate_closing", "closing_result", "save_closing_terms", "retire_closing_terms", "set_closing_policy", "acceptance_view", "acceptance_accept", "acceptance_request_change", "acceptance_deposit", "acceptance_request_payment"}
NAME = re.compile(r"^[a-z_]+$")
MAX_ROWS = 1000


def totp(secret, moment=None):
    """O código de um aplicativo autenticador (RFC 6238)."""
    key = base64.b32decode(secret + "=" * (-len(secret) % 8))
    counter = struct.pack(">Q", int((moment or time.time()) // 30))
    digest = hmac.new(key, counter, hashlib.sha1).digest()
    offset = digest[-1] & 15
    return f"{(struct.unpack('>I', digest[offset:offset + 4])[0] & 0x7fffffff) % 1_000_000:06d}"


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
        self.factors = {}    # factor_id -> fator do segundo fator
        self.confirmed = set()  # sessões que passaram pelo segundo fator
        stub = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def do_GET(self):
                stub.handle(self, "GET")

            def do_POST(self):
                stub.handle(self, "POST")

            def do_DELETE(self):
                stub.handle(self, "DELETE")

            def do_PATCH(self):
                stub.handle(self, "PATCH")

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
                "created_at": "2026-01-01T00:00:00Z",
                "factors": [{"id": key, "factor_type": "totp", "status": f["status"], "friendly_name": f["name"],
                             "created_at": "2026-01-01T00:00:00Z", "updated_at": "2026-01-01T00:00:00Z"}
                            for key, f in list(self.factors.items()) if f["user"] == user["id"]]}

    def issue(self, user, session_id=None, lifetime=None):
        session_id = session_id or str(uuid.uuid4())
        self.sessions[session_id] = user["id"]
        expires = int(time.time()) + (self.lifetime if lifetime is None else lifetime)
        claims = {"sub": user["id"], "email": user["email"], "role": "authenticated", "aud": "authenticated",
                  "aal": "aal2" if session_id in self.confirmed else "aal1", "session_id": session_id, "is_anonymous": user["is_anonymous"], "exp": expires,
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
        if url.path.startswith("/auth/v1/factors"):
            claims = self.claims(bearer)
            if not claims or claims["session_id"] not in self.sessions:
                return self.reply(request, 403, {"code": 403, "error_code": "session_not_found", "msg": "no session"})
            return self.factor(request, method, url.path.removeprefix("/auth/v1/factors").strip("/"), body, claims)
        if url.path.startswith("/rest/v1/rpc/") and method == "POST":
            return self.rpc(request, url.path.removeprefix("/rest/v1/rpc/"), body, bearer)
        if url.path.startswith("/rest/v1/"):
            return self.rest(request, url.path.removeprefix("/rest/v1/"), query, bearer, method, body)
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

    # ───────── segundo fator: as mesmas recusas do servidor de autenticação ─────────
    def factor(self, request, method, path, body, claims):
        def refuse(status, code):
            return self.reply(request, status, {"code": status, "error_code": code, "msg": code})

        user, aal2 = claims["sub"], claims["aal"] == "aal2"
        mine = {key: f for key, f in self.factors.items() if f["user"] == user}
        verified = [f for f in mine.values() if f["status"] == "verified"]
        if method == "POST" and not path:
            if verified and not aal2:
                return refuse(403, "insufficient_aal")
            if any(f["name"] == body.get("friendly_name") for f in mine.values()):
                return refuse(422, "mfa_factor_name_conflict")
            key = str(uuid.uuid4())
            secret = base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")
            self.factors[key] = {"user": user, "status": "unverified", "secret": secret,
                                 "name": body.get("friendly_name"), "challenges": set()}
            uri = f"otpauth://totp/Bortys:teste?secret={secret}&issuer=Bortys"
            return self.reply(request, 200, {
                "id": key, "type": "totp", "factor_type": "totp", "friendly_name": body.get("friendly_name"),
                "totp": {"qr_code": '<svg xmlns="http://www.w3.org/2000/svg" width="1" height="1"/>',
                         "secret": secret, "uri": uri}})
        key, _, action = path.partition("/")
        if key not in mine:
            return refuse(404, "mfa_factor_not_found")
        found = mine[key]
        if method == "DELETE" and not action:
            if found["status"] == "verified" and not aal2:
                return refuse(422, "insufficient_aal")
            del self.factors[key]
            return self.reply(request, 200, {"id": key})
        if method == "POST" and action == "challenge":
            challenge = str(uuid.uuid4())
            found["challenges"].add(challenge)
            return self.reply(request, 200, {"id": challenge, "type": "totp", "expires_at": int(time.time()) + 300})
        if method == "POST" and action == "verify":
            if self.throttle:
                return refuse(429, "over_request_rate_limit")
            if body.get("challenge_id") not in found["challenges"]:
                return refuse(422, "mfa_challenge_expired")
            found["challenges"].discard(body["challenge_id"])
            accepted = {totp(found["secret"], time.time() + step) for step in (-30, 0, 30)}
            if str(body.get("code")) not in accepted:
                return refuse(422, "mfa_verification_failed")
            found["status"] = "verified"
            self.confirmed.add(claims["session_id"])
            return self.reply(request, 200, self.issue(self.user_by_id(user), claims["session_id"]))
        return refuse(404, "not_found")

    # ───────── dados: só o necessário, sempre como o papel do cliente ─────────
    def rest(self, request, table, query, bearer, method="GET", body=None):
        if table not in TABLES:
            return self.reply(request, 404, {"message": "not found"})
        claims = None
        if bearer and bearer != PUBLISHABLE:
            claims = self.claims(bearer)
            if not claims:
                return self.reply(request, 401, {"code": "PGRST301", "message": "invalid token"})
        wants_rows = "return=representation" in (request.headers.get("prefer") or "")
        columns = query.pop("select", ["*"] if method == "GET" else ["id"])[0].split(",")
        order = query.pop("order", [None])[0]
        limit = query.pop("limit", [None])[0]
        offset = query.pop("offset", [None])[0]
        assert all(NAME.match(c) for c in columns)
        where, params = [], []
        if method in ("POST", "PATCH"):
            assert all(NAME.match(c) for c in columns)
            changes = body if isinstance(body, list) else [body]
            assert changes and all(isinstance(row, dict) and row for row in changes)
            for row in changes:
                assert all(NAME.match(name) for name in row)
        statement = sql.SQL("select {} from public.{}").format(
            sql.SQL(",").join(map(sql.Identifier, columns)), sql.Identifier(table))
        for column, value in ((c, v) for c, vs in query.items() for v in vs):
            operator, _, operand = value.partition(".")
            if operator in ("gte", "lt"):
                where.append(sql.SQL("{} " + (">=" if operator == "gte" else "<") + " %s::timestamptz")
                             .format(sql.Identifier(column)))
                params.append(operand)
            elif operator in ("eq", "neq"):
                comparison = "=" if operator == "eq" else "<>"
                where.append(sql.SQL("{}::text " + comparison + " %s").format(sql.Identifier(column)))
                params.append(operand)
            elif operator == "is" and operand == "null":
                where.append(sql.SQL("{} is null").format(sql.Identifier(column)))
            elif operator == "ilike":
                where.append(sql.SQL("{}::text ilike %s").format(sql.Identifier(column)))
                params.append(operand.replace("*", "%"))
            elif operator == "in":
                where.append(sql.SQL("{}::text = any(%s)").format(sql.Identifier(column)))
                params.append([v.strip('"') for v in operand.strip("()").split(",")])
            else:
                return self.reply(request, 400, {"message": "unsupported filter"})
        if method == "POST":
            names = list(changes[0])
            statement = sql.SQL("insert into public.{} ({}) values ({})").format(
                sql.Identifier(table), sql.SQL(",").join(map(sql.Identifier, names)),
                sql.SQL(",").join(sql.Placeholder() * len(names)))
            params = [json.dumps(v) if isinstance(v, (dict, list)) else v for v in changes[0].values()]
            if wants_rows:
                statement += sql.SQL(" returning {}").format(sql.SQL(",").join(map(sql.Identifier, columns)))
        elif method == "PATCH":
            assert where, "alteração sem filtro"
            names = list(changes[0])
            statement = sql.SQL("update public.{} set {} where {}").format(
                sql.Identifier(table),
                sql.SQL(",").join(sql.SQL("{} = %s").format(sql.Identifier(n)) for n in names),
                sql.SQL(" and ").join(where))
            params = [json.dumps(v) if isinstance(v, (dict, list)) else v for v in changes[0].values()] + params
            if wants_rows:
                statement += sql.SQL(" returning {}").format(sql.SQL(",").join(map(sql.Identifier, columns)))
        elif method == "DELETE":
            assert where, "exclusão sem filtro"
            statement = sql.SQL("delete from public.{} where {}").format(sql.Identifier(table), sql.SQL(" and ").join(where))
            if wants_rows:
                statement += sql.SQL(" returning {}").format(sql.SQL(",").join(map(sql.Identifier, columns)))
        elif where:
            statement += sql.SQL(" where ") + sql.SQL(" and ").join(where)
        if method != "GET":
            pass
        elif order:
            statement += sql.SQL(" order by {}").format(
                sql.SQL(",").join(
                    sql.SQL("{} desc" if item.endswith(".desc") else "{}").format(sql.Identifier(item.split(".")[0]))
                    for item in order.split(",")))
        # como a API de dados: nunca entrega mais que o teto de linhas
        if method == "GET":
            statement += sql.SQL(" limit {}").format(sql.Literal(min(int(limit or MAX_ROWS), MAX_ROWS)))
        if method == "GET" and offset:
            statement += sql.SQL(" offset {}").format(sql.Literal(int(offset)))
        try:
            with self.client(claims, request) as conn:
                cursor = conn.execute(statement, params)
                rows = self.rows(cursor) if cursor.description else []
        except psycopg.Error as error:
            return self.reply(request, 403 if error.sqlstate == "42501" else 400,
                              {"code": error.sqlstate, "message": "refused"})
        if method == "POST":
            return self.reply(request, 201, rows if wants_rows else None)
        return self.reply(request, 200 if wants_rows or method == "GET" else 204, rows if wants_rows or method == "GET" else None)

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
            with self.client(claims, request) as conn:
                returns_set = conn.execute(
                    "select proretset from pg_proc where oid = %s::regproc", [f"public.{function}"]).fetchone()[0]
                signature = conn.execute(
                    "select pg_get_function_arguments(%s::regproc)", [f"public.{function}"]).fetchone()[0]
                as_json = set(re.findall(r"(\w+) jsonb", signature))
                values = [Jsonb(v) if name in as_json else v for name, v in body.items()]
                rows = self.rows(conn.execute(statement, values))
        except psycopg.Error as error:
            status = {"42501": 403, "23505": 409}.get(error.sqlstate, 400)
            return self.reply(request, status, {"code": error.sqlstate, "message": error.diag.message_primary})
        if returns_set:
            return self.reply(request, 200, rows)
        value = next(iter(rows[0].values()))
        return self.reply(request, 204, None) if value in (None, "") else self.reply(request, 200, value)

    @contextlib.contextmanager
    def client(self, claims, request):
        """Uma transação com o papel de quem pede, como a API de dados faz."""
        with self.connect() as conn, conn.transaction():
            conn.execute("set local role " + ("authenticated" if claims else "anon"))
            conn.execute("select set_config('request.jwt.claims', %s, true)", [json.dumps(claims or {})])
            headers = {name.lower(): value for name, value in request.headers.items()}
            conn.execute("select set_config('request.headers', %s, true)", [json.dumps(headers)])
            yield conn

    @staticmethod
    def rows(cursor):
        def plain(value):
            if isinstance(value, uuid.UUID):
                return str(value)
            if isinstance(value, list):
                return [plain(item) for item in value]
            return value.isoformat() if isinstance(value, datetime.datetime) else value

        names = [d.name for d in cursor.description]
        return [{n: plain(v) for n, v in zip(names, row)} for row in cursor.fetchall()]

    def reply(self, request, status, payload):
        data = b"" if payload is None else json.dumps(payload, default=str).encode()
        request.send_response(status)
        request.send_header("content-type", "application/json")
        request.send_header("content-length", str(len(data)))
        request.end_headers()
        request.wfile.write(data)
