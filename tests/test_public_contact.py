"""Captação protegida (O3-11/C1): única escrita anônima do produto. Camadas de abuso, quarentena, caixa da equipe e isolamento."""
import uuid

import psycopg
import pytest

from test_customer_portfolio import clinic, provision  # noqa: F401
from test_public_profile import PUBLISH, SERVICES, args, enable, live, public, save, service  # noqa: F401

FEATURE = "select public.platform_set_tenant_feature(%s, 'crm.public_contact', %s, null, 'motivo de teste')"
ASK = "select public.request_public_contact(%s, %s, %s, %s, %s, %s, %s, %s, %s)"
INBOX = "select id, kind, name, phone, email, message, service, status, reason from public.public_contact_inbox(%s, %s)"
HANDLE = "select public.handle_public_contact(%s, %s, %s)"
PENDING = "select public.public_contact_pending(%s)"
ZERO = "00000000-0000-0000-0000-000000000000"


def contact_on(db, c, on=True):
    db.platform(FEATURE, [c["tenant"], on])


def open_form(db, c, **kw):
    live(db, c, **kw)
    contact_on(db, c)


def ask(db, slug="casa-azul", kind="contact", name="Maria Souza", phone="(11) 97777-6666", email=None,
        message="Gostaria de saber os horários", service_pos=None, consent=True, trap=None):
    return db.run(None, ASK, [slug, kind, name, phone, email, message, service_pos, consent, trap], role="anon")[0][0]


def ask_fails(db, sqlstate, **kw):
    """Recusa por formato (`invalid`) ou por endereço fechado (`unavailable`) volta como resultado; o excesso é erro 53400."""
    if sqlstate == "53400":
        with pytest.raises(psycopg.Error) as err:
            ask(db, **kw)
        assert err.value.sqlstate == "53400", f"{err.value.sqlstate}: {err.value}"
        return str(err.value)
    result = ask(db, **kw)
    assert result["ok"] is False and set(result) == {"ok", "error"}
    return result["error"]


def inbox(db, c, status="new", who="owner"):
    return db.run(c[who], INBOX, [c["tenant"], status])


def reset_counters(db):
    db.admin("delete from app.rate_hits where actor = %s", [ZERO])
    # o limite por minuto usa a janela do relógio: perto da virada do minuto o teste inseriria numa janela e chamaria em outra
    # (falha intermitente observada no CI); espera a virada passar para a sequência caber inteira na mesma janela
    db.admin("select pg_sleep(greatest(0, 62 - extract(second from clock_timestamp()))) where extract(second from clock_timestamp()) > 55")


def count_all(db):
    return db.admin("select count(*) from public.public_contact_requests")[0][0]


def test_the_form_is_closed_by_default_and_opens_only_with_the_page_and_the_right(db, clinic):
    c = clinic
    live(db, c)
    assert public(db, "casa-azul")["contact_form"] is False
    ask_fails(db, "22023")
    contact_on(db, c)
    assert public(db, "casa-azul")["contact_form"] is True
    assert ask(db) == {"ok": True}
    # o direito do formulário sem o da página não abre nada
    enable(db, c, False)
    ask_fails(db, "22023")
    assert public(db, "casa-azul") is None
    assert count_all(db) == 1


def test_a_request_reaches_the_inbox_with_the_service_chosen_by_position_and_no_internal_id(db, clinic):
    c = clinic
    live(db, c)
    contact_on(db, c)
    item = service(db, c, name="Banho e tosa")
    db.run(c["owner"], SERVICES, [c["tenant"], [item]])
    page = public(db, "casa-azul")
    assert page["services"][0]["position"] == 1 and item not in str(page)
    assert ask(db, kind="booking", name="  Maria Souza ", phone="(11) 97777-6666", email="Maria@Exemplo.com",
               message="Quero um horário na quinta", service_pos=1) == {"ok": True}
    rows = inbox(db, c)
    assert len(rows) == 1
    _id, kind, name, phone, email, message, service_name, status, reason = rows[0]
    assert (kind, name, phone, email, message, service_name, status, reason) == (
        "booking", "Maria Souza", "11977776666", "maria@exemplo.com", "Quero um horário na quinta", "Banho e tosa", "new", None)
    assert db.one(c["owner"], PENDING, [c["tenant"]]) == 1
    row = db.admin("select consent_version, consent_at is not null from public.public_contact_requests")[0]
    assert row == ("contato-v1", True)


def test_a_format_error_never_says_whether_the_address_exists(db, clinic):
    c = clinic
    open_form(db, c)
    bad = [dict(kind="spam"), dict(name="x"), dict(name="n" * 81), dict(message=" "), dict(message="m" * 601),
           dict(phone=None, email=None), dict(phone="123"), dict(phone=None, email="sem-arroba"), dict(consent=False),
           dict(consent=None), dict(service_pos=0), dict(service_pos=31)]
    for kw in bad:
        assert ask_fails(db, "22023", **kw) == "invalid"
        assert ask_fails(db, "22023", slug="nao-existe", **kw) == "invalid"  # formato primeiro: nada diz se o endereço existe
    for slug in ["CASA-AZUL", "casa azul", "' or true --", "x" * 500, "", None]:
        ask_fails(db, "22023", slug=slug)
    assert count_all(db) == 0
    # a mesma resposta vale para o que não existe e para o que está fechado
    assert ask_fails(db, "22023", slug="nao-existe") == "unavailable"
    contact_on(db, c, False)
    assert ask_fails(db, "22023") == "unavailable"


def test_a_service_must_be_one_the_page_shows(db, clinic):
    c = clinic
    open_form(db, c)
    ask_fails(db, "22023", service_pos=1)
    item = service(db, c)
    db.run(c["owner"], SERVICES, [c["tenant"], [item]])
    assert ask(db, service_pos=1) == {"ok": True}
    db.admin("update public.catalog_items set active = false where id = %s", [item])
    ask_fails(db, "22023", service_pos=1, message="outro pedido")
    ask_fails(db, "22023", service_pos=2, message="outro pedido")


def test_the_decoy_field_gets_the_same_answer_and_stores_nothing(db, clinic):
    c = clinic
    open_form(db, c)
    assert ask(db, trap="http://spam.example") == {"ok": True}
    assert count_all(db) == 0
    # o robô também é contado, num balde só, sem crescer com o volume
    for n in range(10):
        ask(db, trap=f"x{n}")
    assert {b for (b,) in db.admin("select bucket from app.rate_hits where actor = %s", [ZERO])} >= {"public_contact:trap"}


def test_consent_is_explicit_and_recorded(db, clinic):
    c = clinic
    open_form(db, c)
    ask_fails(db, "22023", consent=False)
    assert count_all(db) == 0
    ask(db)
    assert db.admin("select consent_version from public.public_contact_requests")[0][0] == "contato-v1"


def test_the_same_request_twice_is_one_and_one_contact_has_a_daily_limit(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db)
    ask(db)  # duplo clique
    assert count_all(db) == 1
    ask(db, message="segunda pergunta")
    ask(db, message="terceira pergunta")
    assert ask_fails(db, "53400", message="quarta pergunta")
    assert count_all(db) == 3
    # o limite é do contato, não da empresa: outra pessoa passa
    assert ask(db, phone="(11) 95555-4444", message="quarta pergunta") == {"ok": True}
    # e o mesmo contato em outra empresa não é afetado
    other, other_owner, _ = provision(db, "by_professional")
    o = {"tenant": other, "owner": other_owner}
    open_form(db, o, slug="casa-verde", name="Casa Verde")
    assert ask(db, slug="casa-verde", message="quinta pergunta") == {"ok": True}


def test_a_company_has_a_limit_per_minute_and_per_hour_and_a_neighbour_is_unaffected(db, clinic):
    c = clinic
    open_form(db, c)
    other, other_owner, _ = provision(db, "by_professional")
    o = {"tenant": other, "owner": other_owner}
    open_form(db, o, slug="casa-verde", name="Casa Verde")
    reset_counters(db)
    db.admin("insert into app.rate_hits (actor, bucket, window_start, hits) values (%s, %s, date_trunc('minute', now()), 20)",
             [ZERO, f"public_contact:{c['tenant']}"])
    ask_fails(db, "53400")
    assert ask(db, slug="casa-verde") == {"ok": True}
    reset_counters(db)
    for n in range(60):
        db.admin("insert into public.public_contact_requests (tenant_id, kind, name, phone, message, consent_version, contact_key) "
                 "values (%s, 'contact', 'Pessoa', '11999990000', %s, 'contato-v1', %s)", [c["tenant"], f"m{n}", f"k{n}"])
    ask_fails(db, "53400", message="a de número sessenta e um")
    assert ask(db, slug="casa-verde", message="ainda passa") == {"ok": True}


def test_unknown_addresses_share_one_bucket_and_the_global_ceiling_protects_the_database(db, clinic):
    c = clinic
    open_form(db, c)
    reset_counters(db)
    for n in range(30):
        ask_fails(db, "22023", slug=f"nao-existe-{n}")
    assert {b for (b,) in db.admin("select bucket from app.rate_hits where actor = %s", [ZERO])} == {"public_contact:all", "public_contact:unknown"}
    db.admin("update app.rate_hits set hits = 60 where actor = %s and bucket = 'public_contact:unknown'", [ZERO])
    ask_fails(db, "53400", slug="nao-existe-outro")
    reset_counters(db)
    db.admin("insert into app.rate_hits (actor, bucket, window_start, hits) values (%s, 'public_contact:all', date_trunc('minute', now()), 600)", [ZERO])
    ask_fails(db, "53400")
    reset_counters(db)
    assert ask(db) == {"ok": True}


def test_suspicious_requests_go_to_quarantine_and_leave_the_inbox_clean(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db, message="Veja https://promo.example/ganhe")
    ask(db, phone="(11) 96666-5555", message="Compre em www.loja-barata.top agora")
    ask(db, phone="(11) 95555-4444", message="Horário na quarta?")
    assert [r[5] for r in inbox(db, c)] == ["Horário na quarta?"]
    quarantine = inbox(db, c, "quarantine")
    assert len(quarantine) == 2 and {r[8] for r in quarantine} == {"link"}
    assert db.one(c["owner"], PENDING, [c["tenant"]]) == 1
    # a mesma mensagem vinda de contatos diferentes na última hora é campanha
    ask(db, phone="(11) 94444-3333", message="Promoção imperdível para você")
    ask(db, phone="(11) 93333-2222", message="Promoção imperdível para você")
    assert {r[8] for r in inbox(db, c, "quarantine")} == {"link", "repeat"}
    # nome com link também
    ask(db, name="Visite loja.xyz", phone="(11) 92222-1111", message="Olá, tudo bem")
    assert len(inbox(db, c, "quarantine")) == 4


def test_the_team_handles_requests_with_a_closed_set_of_transitions(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db, message="Quero um orçamento", kind="quote")
    ask(db, phone="(11) 91111-0000", message="veja http://x.example")
    good = inbox(db, c)[0][0]
    bad = inbox(db, c, "quarantine")[0][0]
    # da quarentena não se aceita direto
    db.fails("22023", c["owner"], HANDLE, [c["tenant"], bad, "accept"])
    db.fails("22023", c["owner"], HANDLE, [c["tenant"], good, "release"])
    db.fails("22023", c["owner"], HANDLE, [c["tenant"], good, "apaga"])
    db.fails("22023", c["owner"], HANDLE, [c["tenant"], str(uuid.uuid4()), "dismiss"])
    db.run(c["owner"], HANDLE, [c["tenant"], bad, "release"])
    assert len(inbox(db, c)) == 2 and inbox(db, c, "quarantine") == []
    db.run(c["owner"], HANDLE, [c["tenant"], good, "accept"])
    db.run(c["owner"], HANDLE, [c["tenant"], bad, "dismiss"])
    assert [r[0] for r in inbox(db, c, "accepted")] == [good] and [r[0] for r in inbox(db, c, "dismissed")] == [bad]
    # descartar direto da quarentena também vale, e o motivo fica registrado
    ask(db, phone="(11) 90000-1111", message="outro com link http://z.example")
    spam = inbox(db, c, "quarantine")[0][0]
    db.run(c["owner"], HANDLE, [c["tenant"], spam, "dismiss"])
    assert {r[0]: r[8] for r in inbox(db, c, "dismissed")}[spam] == "link"
    # o que foi tratado é definitivo, no banco e na função
    db.fails("22023", c["owner"], HANDLE, [c["tenant"], good, "dismiss"])
    db.admin_fails("22023", "update public.public_contact_requests set status = 'new', handled_at = null where id = %s", [good])
    assert db.admin("select handled_by is not null and handled_at is not null from public.public_contact_requests where id = %s", [good])[0][0]


def test_only_people_who_edit_customers_of_that_company_reach_the_inbox(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db)
    request = inbox(db, c)[0][0]
    other, other_owner, _ = provision(db, "by_professional")
    for sql, params in [(INBOX, [c["tenant"], "new"]), (HANDLE, [c["tenant"], request, "dismiss"]), (PENDING, [c["tenant"]])]:
        db.fails("42501", other_owner, sql, params)
        db.fails("42501", None, sql, params, role="anon")
    db.fails("22023", c["owner"], INBOX, [c["tenant"], "tudo"])
    assert len(inbox(db, c, who="d1")) == 1  # o profissional que edita clientes também vê
    # outra empresa não toca no pedido pelo identificador
    db.fails("22023", other_owner, HANDLE, [other, request, "dismiss"])
    assert inbox(db, c)[0][7] == "new"


def test_anonymous_has_no_table_and_nobody_but_the_database_touches_the_requests(db, clinic):
    for role in ("anon", "authenticated", "service_role", "bortys_worker"):
        for right in ("select", "insert", "update", "delete"):
            assert db.admin("select has_table_privilege(%s, 'public.public_contact_requests', %s)", [role, right])[0][0] is False
    for fn in ("app.public_write_guard(text, integer)", "app.contact_suspect(text, text)", "app.gate_public_contact()"):
        for role in ("anon", "authenticated"):
            assert db.admin("select has_function_privilege(%s, %s, 'execute')", [role, fn])[0][0] is False
    for fn in ("public_contact_inbox(uuid,text)", "handle_public_contact(uuid,uuid,text)", "public_contact_pending(uuid)"):
        assert db.admin("select has_function_privilege('anon', %s, 'execute')", [f"public.{fn}"])[0][0] is False
    db.fails("42501", clinic["owner"], "select * from public.public_contact_requests")


def test_the_right_is_enforced_by_the_table_too_and_the_data_survives_withdrawal(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db)
    contact_on(db, c, False)
    # nem o dono do banco grava sem o recurso
    with pytest.raises(psycopg.Error) as err:
        db.admin("insert into public.public_contact_requests (tenant_id, kind, name, phone, message, consent_version, contact_key) "
                 "values (%s, 'contact', 'Pessoa', '11999990000', 'oi', 'contato-v1', 'k')", [c["tenant"]])
    assert err.value.sqlstate
    ask_fails(db, "22023", message="outra")
    assert len(inbox(db, c)) == 1  # a equipe continua vendo o que já chegou
    contact_on(db, c)
    assert ask(db, message="de novo") == {"ok": True}


def test_a_suspended_or_unpublished_company_takes_no_requests(db, clinic):
    c = clinic
    open_form(db, c)
    db.run(c["owner"], PUBLISH, [c["tenant"], False])
    ask_fails(db, "22023")
    db.run(c["owner"], PUBLISH, [c["tenant"], True])
    assert ask(db) == {"ok": True}
    db.admin("update public.tenants set status = 'suspended' where id = %s", [c["tenant"]])
    ask_fails(db, "22023", message="outra")


def test_a_request_cannot_be_rewritten_and_the_table_refuses_truncate(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db)
    rid = inbox(db, c)[0][0]
    for col, val in [("message", "'outra'"), ("name", "'Outro'"), ("phone", "'11888887777'"), ("created_at", "now()"),
                     ("expires_at", "now() + interval '1 year'"), ("tenant_id", f"'{uuid.uuid4()}'")]:
        with pytest.raises(psycopg.Error):
            db.admin(f"update public.public_contact_requests set {col} = {val} where id = %s", [rid])
    with pytest.raises(psycopg.Error):
        db.admin("truncate public.public_contact_requests")
    for sql in ["insert into public.public_contact_requests (tenant_id, kind, name, message, consent_version, contact_key) values (%s, 'contact', 'Pessoa', 'oi', 'contato-v1', 'k')",
                "insert into public.public_contact_requests (tenant_id, kind, name, phone, message, consent_version, contact_key, status) values (%s, 'contact', 'Pessoa', '11999990000', 'oi', 'contato-v1', 'k', 'quarantine')"]:
        with pytest.raises(psycopg.Error):
            db.admin(sql, [c["tenant"]])


def test_expired_requests_leave_the_inbox_and_are_cleaned_up(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db, message="velho")
    db.admin("alter table public.public_contact_requests disable trigger a_guard")
    db.admin("update public.public_contact_requests set expires_at = now() - interval '1 minute', created_at = now() - interval '91 days'")
    db.admin("alter table public.public_contact_requests enable trigger a_guard")
    assert inbox(db, c) == [] and db.one(c["owner"], PENDING, [c["tenant"]]) == 0
    ask(db, phone="(11) 95555-4444", message="novo")
    assert [r[5] for r in inbox(db, c)] == ["novo"]
    assert db.admin("select count(*) from public.public_contact_requests where message = 'velho'")[0][0] == 0


def test_handling_is_audited_without_the_personal_data_and_the_export_carries_the_requests(db, clinic):
    c = clinic
    open_form(db, c)
    ask(db, name="Maria Souza", message="Meu pedido sigiloso")
    rid = inbox(db, c)[0][0]
    db.run(c["owner"], HANDLE, [c["tenant"], rid, "dismiss"])
    events = db.admin("select action, after::text from public.audit_events where tenant_id = %s and action = 'public_contact_dismiss'",
                      [c["tenant"]])
    assert len(events) == 1
    assert "Maria" not in events[0][1] and "sigiloso" not in events[0][1] and "11977776666" not in events[0][1]
    sections = {r[0]: r for r in db.admin("select section, kind, omit from app.export_sections()")}
    assert sections["public_contact_requests"] == ("public_contact_requests", "uuid", ["contact_key"])


def test_the_inbox_lists_only_the_requests_of_its_own_company(db, clinic):
    c = clinic
    open_form(db, c)
    other, other_owner, _ = provision(db, "by_professional")
    o = {"tenant": other, "owner": other_owner}
    open_form(db, o, slug="casa-verde", name="Casa Verde")
    ask(db, name="Pessoa da casa azul")
    ask(db, slug="casa-verde", name="Pessoa da casa verde", phone="(21) 98888-7777")
    assert [r[2] for r in inbox(db, c)] == ["Pessoa da casa azul"]
    assert [r[2] for r in inbox(db, o)] == ["Pessoa da casa verde"]
