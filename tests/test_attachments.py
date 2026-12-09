"""Anexos tipados (T-11): tipo, formato e tamanho no banco; varredura antes do acesso; chave nunca exposta; retenção; apagamento."""
import hashlib
import re
import uuid

import psycopg
import pytest

from conftest import sql_text, uid
from test_customer_portfolio import WORK, clinic, count, patient, provision  # noqa: F401

SHA = hashlib.sha256(b"conteudo").hexdigest()
REGISTER = "select * from public.register_attachment(%s, %s, 'customer', %s, %s, %s, %s, %s, %s)"
WORKER = "bortys_worker"


def register(db, c, customer, who="d1", kind="document", name="exame.pdf", mime="application/pdf", size=1000, sha=SHA, subject=None,
             subject_type="customer"):
    sql = "select * from public.register_attachment(%s, %s, %s, %s, %s, %s, %s, %s, %s)"
    row = db.run(c[who], sql, [c["tenant"], customer, subject_type, subject or customer, kind, name, mime, size, sha])[0]
    return str(row[0]), row[1]


def scan(db, c, att, clean=True):
    return db.run(None, "select public.worker_attachment_scan(%s, %s, %s)", [c["tenant"], att, clean], role=WORKER)[0][0]


def status(db, att):
    return db.admin("select status from public.attachments where id = %s", [att])[0][0]


def test_an_attachment_is_registered_pending_and_opens_only_after_a_clean_scan(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, key = register(db, c, customer)
    assert key == f"{c['tenant']}/{att}" and status(db, att) == "pending"
    db.fails("22023", c["d1"], "select * from public.open_attachment(%s, %s)", [c["tenant"], att])  # ainda sem varredura
    assert scan(db, c, att) is True and status(db, att) == "clean"
    row = db.run(c["d1"], "select * from public.open_attachment(%s, %s)", [c["tenant"], att])[0]
    assert tuple(row) == (key, "exame.pdf", "application/pdf", 1000)
    assert db.admin("select count(*) from public.audit_events where action = 'attachment_opened' and entity_id = %s", [att])[0][0] == 1
    assert scan(db, c, att, False) is False and status(db, att) == "clean"  # varredura não se repete


def test_a_blocked_file_never_opens(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    assert scan(db, c, att, False) is True and status(db, att) == "blocked"
    db.fails("22023", c["d1"], "select * from public.open_attachment(%s, %s)", [c["tenant"], att])


def test_type_format_size_name_and_fingerprint_are_checked_in_the_database(db, clinic):
    c = clinic
    customer = patient(db, c)
    bad = [dict(kind="nao_existe"), dict(mime="application/x-msdownload"), dict(kind="photo", mime="application/pdf"),
           dict(size=0), dict(size=10485761), dict(kind="invoice", size=5242881), dict(name=""), dict(name="a/b.pdf"),
           dict(name="..\\x.pdf"), dict(name=".htaccess"), dict(name="x" * 121), dict(name="a\nb.pdf"),
           dict(sha="abc"), dict(sha="G" * 64), dict(sha=SHA.upper()), dict(subject_type="customer", subject=str(uuid.uuid4())),
           dict(subject_type="booking", subject=str(uuid.uuid4())), dict(subject_type="outro")]
    for args in bad:
        with pytest.raises(psycopg.Error) as err:
            register(db, c, customer, **args)
        assert err.value.sqlstate == "22023", (args, err.value)
    assert db.admin("select count(*) from public.attachments where customer_id = %s", [customer])[0][0] == 0


def test_the_list_never_carries_the_storage_key_and_nobody_reads_the_table(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, key = register(db, c, customer)
    rows = db.run(c["d1"], "select * from public.customer_attachments(%s, %s)", [c["tenant"], customer])
    assert len(rows) == 1 and str(rows[0][0]) == att and key not in str(rows[0]) and SHA not in str(rows[0])
    for role in ("anon", "authenticated", "service_role", WORKER):
        for right in ("select", "insert", "update", "delete"):
            assert db.admin("select has_table_privilege(%s, 'public.attachments', %s)", [role, right])[0][0] is False
    db.fails("42501", c["d1"], "select storage_key from public.attachments")


def test_only_who_sees_the_customer_registers_lists_opens_or_removes(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    scan(db, c, att)
    for sql, params in ((REGISTER, [c["tenant"], customer, customer, "document", "x.pdf", "application/pdf", 10, SHA]),
                        ("select * from public.customer_attachments(%s, %s)", [c["tenant"], customer]),
                        ("select * from public.open_attachment(%s, %s)", [c["tenant"], att]),
                        ("select public.remove_attachment(%s, %s, 'motivo')", [c["tenant"], att])):
        for other in (c["d2"], c["owner"]):
            with pytest.raises(psycopg.Error) as err:
                db.run(other, sql, params)
            assert err.value.sqlstate in ("22023", "42501")
    assert status(db, att) == "clean"


def test_removal_needs_a_reason_keeps_the_trail_and_hides_the_name(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    scan(db, c, att)
    for reason in (None, "", "ab", "x" * 301):
        db.fails("22023", c["d1"], "select public.remove_attachment(%s, %s, %s)", [c["tenant"], att, reason])
    db.run(c["d1"], "select public.remove_attachment(%s, %s, 'enviado por engano')", [c["tenant"], att])
    row = db.admin("select status, file_name, removed_reason, removed_by is not null from public.attachments where id = %s", [att])[0]
    assert tuple(row) == ("removed", "removido", "enviado por engano", True)
    db.fails("22023", c["d1"], "select * from public.open_attachment(%s, %s)", [c["tenant"], att])
    db.fails("22023", c["d1"], "select public.remove_attachment(%s, %s, 'de novo')", [c["tenant"], att])
    assert db.admin("select count(*) from public.audit_events where action = 'attachment_removed' and entity_id = %s", [att])[0][0] == 1


def test_the_state_machine_and_identity_cannot_be_changed_by_hand(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    for sql in ("update public.attachments set status = 'clean' where id = %s",
                "update public.attachments set sha256 = repeat('a', 64) where id = %s",
                "update public.attachments set file_name = 'outro.pdf' where id = %s",
                "delete from public.attachments where id = %s", "truncate public.attachments"):
        with pytest.raises(psycopg.Error) as err:
            db.admin(sql, [att] if "%s" in sql else None)
        assert err.value.sqlstate == "42501", sql
    scan(db, c, att)
    # clean não volta a pending, removed não volta
    with pytest.raises(psycopg.Error) as err:
        db.admin(f"do $$ begin perform set_config('app.attachment_op', 'on', true); update public.attachments set status = 'pending' where id = '{att}'; end $$")
    assert err.value.sqlstate == "42501"
    db.run(c["d1"], "select public.remove_attachment(%s, %s, 'motivo ok')", [c["tenant"], att])
    with pytest.raises(psycopg.Error) as err:
        db.admin(f"do $$ begin perform set_config('app.attachment_op', 'on', true); update public.attachments set status = 'clean' where id = '{att}'; end $$")
    assert err.value.sqlstate == "42501"


def test_only_the_worker_scans_and_purges(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    for who in (c["d1"], c["owner"]):
        db.fails("42501", who, "select public.worker_attachment_scan(%s, %s, true)", [c["tenant"], att])
        db.fails("42501", who, "select * from public.worker_attachment_purge_queue(10)")
        db.fails("42501", who, "select public.worker_attachment_purged(%s)", [[att]])
    db.fails("42501", None, "select public.worker_attachment_scan(%s, %s, true)", [c["tenant"], att], role="anon")
    db.fails("22023", None, "select public.worker_attachment_scan(%s, %s, null)", [c["tenant"], att], role=WORKER)
    assert status(db, att) == "pending"


def test_removed_files_go_to_the_purge_queue_once_and_expired_ones_are_removed_first(db, clinic):
    c = clinic
    customer = patient(db, c)
    gone, key_gone = register(db, c, customer)
    old, key_old = register(db, c, customer, kind="photo", name="a.png", mime="image/png")
    keep, key_keep = register(db, c, customer, name="b.pdf")
    db.run(c["d1"], "select public.remove_attachment(%s, %s, 'motivo ok')", [c["tenant"], gone])
    db.admin(f"do $$ begin alter table public.attachments disable trigger attachments_guard; update public.attachments set retain_until = (now() at time zone 'America/Sao_Paulo')::date - 1 where id = '{old}'; alter table public.attachments enable trigger attachments_guard; end $$")
    queue = db.run(None, "select * from public.worker_attachment_purge_queue(10)", role=WORKER)
    assert {(str(r[0]), str(r[1]), r[2]) for r in queue if str(r[1]) in (gone, old, keep)} == {
        (c["tenant"], gone, key_gone), (c["tenant"], old, key_old)}
    assert status(db, old) == "removed" and status(db, keep) == "pending"
    assert db.run(None, "select public.worker_attachment_purged(%s)", [[gone, old, keep]], role=WORKER)[0][0] == 2
    assert not [r for r in db.run(None, "select * from public.worker_attachment_purge_queue(100)", role=WORKER)
                if str(r[1]) in (gone, old)]
    assert db.run(None, "select public.worker_attachment_purged(%s)", [[gone, old]], role=WORKER)[0][0] == 0


def test_retention_follows_the_kind(db, clinic):
    c = clinic
    customer = patient(db, c)
    a, _ = register(db, c, customer, kind="clinical_report")
    b, _ = register(db, c, customer, name="b.pdf")
    years = db.admin("select (retain_until - (now() at time zone 'America/Sao_Paulo')::date) / 365 from public.attachments where id = %s", [a])[0][0]
    assert years >= 19
    years = db.admin("select (retain_until - (now() at time zone 'America/Sao_Paulo')::date) / 365 from public.attachments where id = %s", [b])[0][0]
    assert 4 <= years <= 5


def test_erasing_the_customer_takes_the_files_out_of_circulation(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, key = register(db, c, customer)
    scan(db, c, att)
    db.admin("update public.customers set erased_at = now(), retain_until = now() + interval '5 years', erasure_request = gen_random_uuid() "
             "where tenant_id = %s and id = %s", [c["tenant"], customer])
    row = db.admin("select status, file_name, removed_reason from public.attachments where id = %s", [att])[0]
    assert tuple(row) == ("removed", "removido", "titular apagado")
    db.fails("22023", c["d1"], "select * from public.open_attachment(%s, %s)", [c["tenant"], att])
    assert key in [r[2] for r in db.run(None, "select * from public.worker_attachment_purge_queue(100)", role=WORKER)]
    with pytest.raises(psycopg.Error) as err:  # cliente apagado não recebe anexo novo
        register(db, c, customer)
    assert err.value.sqlstate in ("42501", "22023")


def test_an_attachment_belongs_to_its_company_and_is_exported_without_the_key(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, key = register(db, c, customer)
    other = patient(db, c, who="d2")
    with pytest.raises(psycopg.Error):
        register(db, c, other, who="d1")  # cliente que não é da carteira
    sections = [r[0] for r in db.admin("select section from app.export_sections()")]
    assert "attachments" in sections
    omit = db.admin("select omit from app.export_sections() where section = 'attachments'")[0][0]
    assert omit == ["storage_key"]
    assert count(db, c["d1"], "customers", "id = %s", [customer]) == 1


def test_a_customer_cannot_pile_up_attachments(db, clinic):
    c = clinic
    customer = patient(db, c)
    db.admin("insert into public.attachments (tenant_id, customer_id, subject_type, subject_id, kind, file_name, mime, size_bytes, sha256, storage_key, retain_until, created_by) "
             "select %s, %s, 'customer', %s, 'document', 'a.pdf', 'application/pdf', 10, %s, %s || '/' || gen_random_uuid(), current_date + 100, %s from generate_series(1, 200)",
             [c["tenant"], customer, customer, SHA, c["tenant"], c["d1"]])
    db.fails("53400", c["d1"], "select * from public.register_attachment(%s, %s, 'customer', %s, 'document', 'x.pdf', 'application/pdf', 10, %s)",
             [c["tenant"], customer, customer, SHA])
    first = db.admin("select id from public.attachments where customer_id = %s limit 1", [customer])[0][0]
    db.run(c["d1"], "select public.remove_attachment(%s, %s, 'abrir vaga')", [c["tenant"], first])
    assert register(db, c, customer)[0]  # removido abre vaga


def test_without_the_company_right_nothing_new_is_attached_but_what_exists_stays_reachable(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    scan(db, c, att)
    db.platform("select public.platform_set_tenant_feature(%s, 'crm.attachments', false, null, 'motivo de teste')", [c["tenant"]])
    with pytest.raises(psycopg.Error) as err:
        register(db, c, customer)
    assert err.value.sqlstate == "0A000"
    assert db.run(c["d1"], "select * from public.open_attachment(%s, %s)", [c["tenant"], att])[0][1] == "exame.pdf"
    assert len(db.run(c["d1"], "select * from public.customer_attachments(%s, %s)", [c["tenant"], customer])) == 1
    db.run(c["d1"], "select public.remove_attachment(%s, %s, 'sem o recurso ainda remove')", [c["tenant"], att])
    assert status(db, att) == "removed"


def test_the_scan_is_audited_and_a_removed_file_keeps_its_reason(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    scan(db, c, att)
    assert db.admin("select count(*) from public.audit_events where action = 'attachment_scanned' and entity_id = %s", [att])[0][0] == 1
    db.run(c["d1"], "select public.remove_attachment(%s, %s, 'motivo original')", [c["tenant"], att])
    with pytest.raises(psycopg.Error) as err:
        db.admin(f"do $$ begin perform set_config('app.attachment_op', 'on', true); update public.attachments set removed_reason = 'outro motivo' where id = '{att}'; end $$")
    assert err.value.sqlstate == "42501"
    assert db.admin("select removed_reason from public.attachments where id = %s", [att])[0][0] == "motivo original"


def test_a_merged_customer_receives_no_attachment(db, clinic):
    c = clinic
    keep, gone = patient(db, c), patient(db, c)
    db.admin("update public.customers set merged_into = %s, merged_at = now() where id = %s", [keep, gone])
    with pytest.raises(psycopg.Error) as err:
        register(db, c, gone)
    assert err.value.sqlstate == "22023"


def explicit_revoke_holds(db, migration, target, roles, function=False):
    """A revogação escrita na migração fecha o acesso sozinha, sem depender do privilégio padrão do banco.

    Os privilégios padrão do esquema já negam anon e authenticated; esta é a segunda camada. Sem este teste, tirar a
    revogação explícita passaria despercebido. O privilégio é concedido de volta (como um padrão errado faria), o comando
    da migração é executado e o acesso tem de sumir. Tudo numa transação que volta atrás."""
    statements = [x for x in re.findall(r"^revoke all on [^;]*;", sql_text(migration), re.M) if target in x]
    assert statements, (migration, target)
    kind, right = ("function", "execute") if function else ("table", "select")
    with db.owner() as conn:
        with conn.transaction(force_rollback=True):
            conn.execute(f"grant {'execute' if function else 'all'} on {kind} {target} to public, anon, authenticated, bortys_worker")
            for statement in statements:
                conn.execute(statement)
            for role in roles:
                assert conn.execute(f"select has_{kind}_privilege(%s, %s, %s)", [role, target, right]).fetchone()[0] is False, (target, role)


def test_the_explicit_revokes_close_the_attachment_tables_on_their_own(db):
    migration = "20261207100000_attachments.sql"
    explicit_revoke_holds(db, migration, "public.attachments", ("anon", "authenticated", WORKER))
    explicit_revoke_holds(db, migration, "public.attachment_kinds", ("anon", "authenticated", WORKER))


def test_each_attachment_function_asks_for_its_own_permission_before_anything_else(db):
    tenant, owner, _ = provision(db, "shared")
    writer, _, _ = db.member(tenant, owner, 790001, ["customers.read", "customers.write"], role_key="escreve")
    reader, _, _ = db.member(tenant, owner, 790002, ["customers.read"], role_key="le")
    blind, _, _ = db.member(tenant, owner, 790003, ["customers.write"], role_key="cego")
    c = {"tenant": tenant, "d1": writer}
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    scan(db, c, att)
    # quem só lê vê a ficha e abre o arquivo limpo, mas não registra nem remove
    assert db.run(reader, "select * from public.open_attachment(%s, %s)", [tenant, att])[0][1] == "exame.pdf"
    db.fails("42501", reader, REGISTER, [tenant, customer, customer, "document", "x.pdf", "application/pdf", 10, SHA])
    db.fails("42501", reader, "select public.remove_attachment(%s, %s, 'motivo ok')", [tenant, att])
    # quem só escreve não lê: a recusa é de permissão, não "anexo desconhecido"
    db.fails("42501", blind, "select * from public.open_attachment(%s, %s)", [tenant, att])
    db.fails("42501", blind, "select * from public.customer_attachments(%s, %s)", [tenant, customer])
    assert status(db, att) == "clean"
    assert db.admin("select count(*) from public.attachments where customer_id = %s", [customer])[0][0] == 1


def test_registering_is_audited_by_row_and_the_trail_names_columns_not_values(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    row = db.admin("select actor_user_id::text, after::text from public.audit_events where action = 'insert' "
                   "and entity_type = 'attachments' and entity_id = %s", [att])
    assert len(row) == 1 and row[0][0] == c["d1"] and "storage_key" in row[0][1] and "exame.pdf" not in row[0][1]


def test_even_through_the_functions_key_name_and_retention_never_change(db, clinic):
    c = clinic
    customer = patient(db, c)
    att, _ = register(db, c, customer)
    for column, value in (("storage_key", f"{c['tenant']}/{uuid.uuid4()}"), ("file_name", "outro.pdf"),
                          ("retain_until", "2099-01-01"), ("sha256", "a" * 64), ("kind", "photo")):
        with pytest.raises(psycopg.Error) as err:  # a chave que as funções ligam: só o gatilho de identidade barra
            db.admin(f"do $$ begin perform set_config('app.attachment_op', 'on', true); "
                     f"update public.attachments set {column} = '{value}' where id = '{att}'; end $$")
        assert err.value.sqlstate == "42501", column
    row = db.admin("select file_name, retain_until, kind from public.attachments where id = %s", [att])[0]
    assert row[0] == "exame.pdf" and str(row[1]) != "2099-01-01" and row[2] == "document"
