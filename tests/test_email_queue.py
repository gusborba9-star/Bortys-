"""J3: fila de avisos de prazo por e-mail. Genérica, sem dado do titular, com envio feito por um trabalhador."""
import pytest

from test_customer_channel import case  # noqa: F401
from test_data_requests import age, open_request, priv  # noqa: F401
from test_channel_thread import started


def queue_alerts(db):
    return db.admin("select app.queue_privacy_alerts()")[0][0]


def rows(db, c):
    return db.admin("select stage, to_scope, to_email, status from public.email_queue where tenant_id = %s order by created_at, stage", [c["tenant"]])


def claim(db, limit=10, lease=120):
    return db.run(None, "select * from public.worker_claim_emails(%s, %s)", [limit, lease], role="bortys_worker")


def finish(db, item, ok, error=None):
    return db.one(None, "select public.worker_finish_email(%s, %s, %s, %s)", [item[0], item[7], ok, error], role="bortys_worker")


def open_aged(db, c, days):
    lid = started(db, c)
    rid = open_request(db, c, lid, "access")
    age(db, rid, days)
    return rid


def test_nothing_is_queued_before_day_ten_and_the_stage_follows_the_age(db, priv):
    c = priv
    rid = open_aged(db, c, 9)
    assert queue_alerts(db) == 0 and rows(db, c) == []
    age(db, rid, 10.5)
    assert queue_alerts(db) == 1
    assert [r[0] for r in rows(db, c)] == ["soon"]
    age(db, rid, 13)
    assert queue_alerts(db) == 0                         # entre o dia 10 e o dia 14 não há aviso novo
    age(db, rid, 14.5)
    assert queue_alerts(db) == 1
    age(db, rid, 15.5)
    assert queue_alerts(db) == 1
    assert [r[0] for r in rows(db, c)] == ["soon", "urgent", "overdue"]


def test_each_stage_is_queued_once_even_if_the_job_runs_again(db, priv):
    c = priv
    open_aged(db, c, 10.5)
    assert queue_alerts(db) == 1
    assert queue_alerts(db) == 0
    assert len(rows(db, c)) == 1


def test_a_late_job_queues_only_the_highest_stage_reached(db, priv):
    c = priv
    open_aged(db, c, 16)
    assert queue_alerts(db) == 1
    assert [r[0] for r in rows(db, c)] == ["overdue"]


def test_answered_requests_no_longer_warn(db, priv):
    c = priv
    rid = open_aged(db, c, 12)
    db.one(c["priv"], "select public.resolve_data_request(%s, %s, 'done', 'answered', null)", [c["tenant"], rid])
    assert queue_alerts(db) == 0


def test_the_recipient_is_the_privacy_contact_or_the_owners(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    assert rows(db, c) == [("soon", "owners", None, "pending")]
    db.admin("delete from public.email_queue where tenant_id = %s", [c["tenant"]])
    db.run(c["owner"], "select public.set_company_privacy_contact(%s, %s)", [c["tenant"], "dpo@exemplo.com"])
    queue_alerts(db)
    assert rows(db, c) == [("soon", "contact", "dpo@exemplo.com", "pending")]


def test_the_queue_never_carries_data_of_the_person(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    cols = [x[0] for x in db.admin("select column_name from information_schema.columns where table_name = 'email_queue' and table_schema = 'public'")]
    assert not {"name", "body", "note", "subject", "customer_id", "phone"} & set(cols)
    claimed = claim(db)
    assert len(claimed) == 1 and claimed[0][3:6] == ("privacy_due", "soon", "owners")


def test_the_worker_claims_sends_and_retries(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    first = claim(db)[0]
    assert claim(db) == []                                    # em envio: ninguém mais pega
    assert finish(db, first, False, "provedor fora do ar") is True
    assert rows(db, c)[0][3] == "pending"
    assert claim(db) == []                                    # espera a próxima tentativa
    db.admin("update public.email_queue set next_attempt_at = now()")
    second = claim(db)[0]
    assert finish(db, second, True) is True
    assert rows(db, c)[0][3] == "sent"
    assert db.admin("select sent_at is not null, attempts from public.email_queue") == [(True, 2)]
    assert finish(db, second, True) is False                  # não conclui duas vezes


def test_a_wrong_lease_cannot_finish_the_send(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    item = claim(db)[0]
    wrong = list(item)
    wrong[7] = "00000000-0000-0000-0000-000000000000"
    assert finish(db, wrong, True) is False
    assert rows(db, c)[0][3] == "sending"


def test_an_abandoned_send_is_taken_again_and_dies_after_six_tries(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    for _ in range(6):
        assert len(claim(db, lease=1)) == 1
        db.admin("update public.email_queue set locked_until = now() - interval '1 second'")
    assert claim(db) == []
    assert rows(db, c)[0][3] == "failed"


def test_the_queue_is_closed_to_the_app(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    for who in ("priv", "owner", "client"):
        db.fails("42501", c[who], "select * from public.email_queue")
        db.fails("42501", c[who], "select * from public.worker_claim_emails(1, 1)")
        db.fails("42501", c[who], "select app.queue_privacy_alerts()")
    db.fails("42501", None, "select count(*) from public.email_queue", role="bortys_worker")


def test_a_send_that_keeps_failing_gives_up_after_six_tries(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    for _ in range(6):
        db.admin("update public.email_queue set next_attempt_at = now()")
        item = claim(db)[0]
        assert finish(db, item, False, "fora do ar") is True
    assert rows(db, c)[0][3] == "failed"
    db.admin("update public.email_queue set next_attempt_at = now()")
    assert claim(db) == []


def aged_claim(db, hours):
    db.admin("update public.email_queue set first_claimed_at = now() - make_interval(hours => %s)", [hours])


def test_a_lost_send_inside_the_key_window_is_retried_and_after_it_is_not(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    claim(db, lease=1)                                         # envio feito, baixa perdida: a concessão vence
    db.admin("update public.email_queue set locked_until = now() - interval '1 second'")
    aged_claim(db, 10)
    assert len(claim(db)) == 1                                 # dentro da janela a chave externa protege
    db.admin("update public.email_queue set locked_until = now() - interval '1 second'")
    aged_claim(db, 21)                                         # passou da janela: resultado desconhecido
    assert claim(db) == []
    assert db.admin("select status, last_error from public.email_queue") == [("failed", "unconfirmed after key window")]


@pytest.mark.parametrize("error,retries", [("provider unreachable", False), ("internal error", False), ("provider http 408", False), ("provider http 503", False), ("provider http 429", True)])
def test_a_retry_after_the_window_depends_on_what_the_provider_said(db, priv, error, retries):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    item = claim(db)[0]
    assert finish(db, item, False, error) is True
    db.admin("update public.email_queue set next_attempt_at = now()")
    aged_claim(db, 30)
    assert (len(claim(db)) == 1) is retries


def test_an_item_never_claimed_before_waits_any_time_without_losing_its_send(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    db.admin("update public.email_queue set created_at = now() - interval '3 days', next_attempt_at = now() - interval '2 days'")
    assert len(claim(db)) == 1                                 # worker parado por dias: nunca foi enviado, então envia
    assert db.admin("select first_claimed_at is not null from public.email_queue") == [(True,)]


def test_legacy_unknown_pending_attempt_is_failed_closed(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    db.admin("update public.email_queue set attempts = 1, first_claimed_at = null, last_error = 'provider unreachable', created_at = now() - interval '3 days'")
    assert claim(db) == []
    assert db.admin("select status, last_error from public.email_queue") == [("failed", "unconfirmed legacy attempt")]


def test_legacy_expired_sending_attempt_is_failed_closed(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    db.admin("update public.email_queue set status = 'sending', attempts = 1, first_claimed_at = null, locked_until = now() - interval '1 second'")
    assert claim(db) == []
    assert db.admin("select status, last_error from public.email_queue") == [("failed", "unconfirmed legacy attempt")]


def test_legacy_explicit_rate_limit_remains_retryable(db, priv):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    db.admin("update public.email_queue set attempts = 1, first_claimed_at = null, last_error = 'provider http 429', next_attempt_at = now()")
    assert len(claim(db)) == 1


@pytest.mark.parametrize("error", ["provider http 408", "provider http 503"])
def test_legacy_ambiguous_http_response_fails_closed(db, priv, error):
    c = priv
    open_aged(db, c, 11)
    queue_alerts(db)
    db.admin("update public.email_queue set attempts = 1, first_claimed_at = null, last_error = %s, next_attempt_at = now()", [error])
    assert claim(db) == []
    assert db.admin("select status, last_error from public.email_queue") == [("failed", "unconfirmed legacy attempt")]
