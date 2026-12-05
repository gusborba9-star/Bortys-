"""4.1: o banco chama o trabalhador de envio só quando há o que enviar e tudo está configurado."""
import pytest

from test_customer_channel import case  # noqa: F401
from test_data_requests import age, open_request, priv  # noqa: F401
from test_channel_thread import started

SECRET = "x" * 32


def queue_one(db, c):
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    age(db, rid, 10.5)
    assert db.admin("select app.queue_privacy_alerts()")[0][0] == 1


def stubs(db, url="https://app.exemplo.com/api/worker/email", secret=SECRET):
    db.admin("create schema if not exists vault")
    db.admin("create schema if not exists net")
    db.admin("create table if not exists vault.decrypted_secrets (name text, decrypted_secret text)")
    db.admin("create table if not exists public.zz_http_calls (url text, headers jsonb, body jsonb)")
    db.admin("create or replace function net.http_post(url text, body jsonb default '{}', params jsonb default '{}', "
             "headers jsonb default '{}', timeout_milliseconds integer default 5000) returns bigint language sql as "
             "$$ insert into public.zz_http_calls values (url, headers, body); select 1::bigint $$")
    owner = db.admin("select proowner::regrole::text from pg_proc where proname = 'dispatch_email_worker'")[0][0]
    db.admin(f"grant usage on schema vault, net to {owner}")
    db.admin(f"grant select on vault.decrypted_secrets to {owner}")
    db.admin(f"grant execute on function net.http_post(text, jsonb, jsonb, jsonb, integer) to {owner}")
    db.admin(f"grant insert on public.zz_http_calls to {owner}")
    db.admin("delete from vault.decrypted_secrets")
    if url is not None:
        db.admin("insert into vault.decrypted_secrets values ('email_worker_url', %s)", [url])
    if secret is not None:
        db.admin("insert into vault.decrypted_secrets values ('email_worker_secret', %s)", [secret])
    db.admin("delete from public.zz_http_calls")


def calls(db):
    return db.admin("select url, headers, body from public.zz_http_calls")


def test_without_the_vault_or_the_network_extension_nothing_happens(db, priv):
    queue_one(db, priv)
    assert db.admin("select app.dispatch_email_worker()")[0][0] is False


def test_an_empty_queue_makes_no_call(db, priv):
    stubs(db)
    assert db.admin("select app.dispatch_email_worker()")[0][0] is False
    assert calls(db) == []


def test_with_something_to_send_it_calls_the_worker_with_the_secret(db, priv):
    queue_one(db, priv)
    stubs(db)
    assert db.admin("select app.dispatch_email_worker()")[0][0] is True
    (url, headers, body), = calls(db)
    assert url == "https://app.exemplo.com/api/worker/email"
    assert headers["Authorization"] == "Bearer " + SECRET
    assert body == {}


@pytest.mark.parametrize("url,secret", [
    (None, SECRET), ("https://app.exemplo.com/x", None), ("http://app.exemplo.com/x", SECRET),
    ("ftp://app.exemplo.com/x", SECRET), ("https://app exemplo.com/x", SECRET), ("https://app.exemplo.com/x", "curto"),
])
def test_a_missing_insecure_or_weak_setting_makes_no_call(db, priv, url, secret):
    queue_one(db, priv)
    stubs(db, url, secret)
    assert db.admin("select app.dispatch_email_worker()")[0][0] is False
    assert calls(db) == []


def test_an_item_already_sent_or_waiting_for_its_retry_makes_no_call(db, priv):
    queue_one(db, priv)
    stubs(db)
    db.admin("update public.email_queue set status = 'sent', sent_at = now()")
    assert db.admin("select app.dispatch_email_worker()")[0][0] is False
    db.admin("update public.email_queue set status = 'pending', sent_at = null, next_attempt_at = now() + interval '1 hour'")
    assert db.admin("select app.dispatch_email_worker()")[0][0] is False
    db.admin("update public.email_queue set status = 'sending', locked_until = now() + interval '1 hour'")
    assert db.admin("select app.dispatch_email_worker()")[0][0] is False
    db.admin("update public.email_queue set locked_until = now() - interval '1 minute'")   # concessão vencida: volta a valer
    assert db.admin("select app.dispatch_email_worker()")[0][0] is True


def test_the_dispatcher_is_closed_to_the_app_and_the_worker(db, priv):
    c = priv
    db.fails("42501", c["owner"], "select app.dispatch_email_worker()")
    db.fails("42501", None, "select app.dispatch_email_worker()", role="bortys_worker")
