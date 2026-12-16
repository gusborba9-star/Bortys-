"""Perfil público (O3-11): única leitura anônima do produto, publicação controlada, direito avulso e isolamento."""
import uuid

import psycopg
import pytest

from test_attachments import explicit_revoke_holds
from test_customer_portfolio import clinic, provision  # noqa: F401

FEATURE = "select public.platform_set_tenant_feature(%s, 'crm.public_profile', %s, null, 'motivo de teste')"
SAVE = ("select public.save_public_profile(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)")
PUBLISH = "select public.publish_public_profile(%s, %s)"
SERVICES = "select public.set_public_services(%s, %s::uuid[])"
READ = "select public.public_profile(%s)"
KEYS = {"slug", "display_name", "tagline", "about", "phone", "whatsapp", "email", "city", "state", "address_line", "hours",
        "policy", "searchable", "accent", "contact_form", "services"}


def enable(db, c, on=True):
    db.platform(FEATURE, [c["tenant"], on])


def args(c, slug="casa-azul", name="Casa Azul", phone="(11) 98888-7777", whatsapp=None, email=None, show_prices=False,
         searchable=False, about="Atendimento com hora marcada", state="sp", accent="azul"):
    return [c["tenant"], slug, name, "Cuidado perto de você", about, phone, whatsapp, email, "São Paulo", state,
            "Rua das Flores, 10", "Seg a sex, 9h às 18h", "Cancelamento até 24 h antes", show_prices, searchable, accent]


def save(db, c, who="owner", **kw):
    return db.run(c[who], SAVE, args(c, **kw))


def public(db, slug):
    return db.run(None, READ, [slug], role="anon")[0][0]


def service(db, c, name="Consulta", price=15000, kind="service", active=True, tenant=None):
    item = str(uuid.uuid4())
    db.admin("insert into public.catalog_items (tenant_id, id, kind, name, price_cents, duration_min, active) "
             "values (%s, %s, %s, %s, %s, 30, %s)", [tenant or c["tenant"], item, kind, name, price, active])
    return item


def live(db, c, **kw):
    enable(db, c)
    save(db, c, **kw)
    db.run(c["owner"], PUBLISH, [c["tenant"], True])


def test_the_right_is_off_by_default_so_nothing_is_published_until_the_platform_decides(db, clinic):
    c = clinic
    db.fails("0A000", c["owner"], SAVE, args(c))
    assert db.admin("select count(*) from public.public_profiles where tenant_id = %s", [c["tenant"]])[0][0] == 0


def test_only_the_published_page_is_visible_and_with_a_fixed_projection(db, clinic):
    c = clinic
    enable(db, c)
    save(db, c, slug="  Casa-Azul ")  # o endereço é normalizado
    assert public(db, "casa-azul") is None  # rascunho não aparece
    db.run(c["owner"], PUBLISH, [c["tenant"], True])
    page = public(db, "casa-azul")
    assert set(page) == KEYS
    assert page["phone"] == "11988887777" and page["state"] == "SP" and page["services"] == []
    assert str(c["tenant"]) not in str(page)  # nenhum identificador interno
    assert page["searchable"] is False


def test_a_page_needs_a_way_to_contact_the_company_to_go_live(db, clinic):
    c = clinic
    enable(db, c)
    save(db, c, phone=None)
    db.fails("23514", c["owner"], PUBLISH, [c["tenant"], True])
    save(db, c, phone=None, email="Contato@Exemplo.com")
    db.run(c["owner"], PUBLISH, [c["tenant"], True])
    assert public(db, "casa-azul")["email"] == "contato@exemplo.com"


def test_only_who_manages_access_edits_and_publishes(db, clinic):
    c = clinic
    enable(db, c)
    save(db, c)
    for call, sql, params in [("save", SAVE, args(c)), ("publish", PUBLISH, [c["tenant"], True]),
                              ("services", SERVICES, [c["tenant"], []]), ("read", "select public.my_public_profile(%s)", [c["tenant"]])]:
        db.fails("42501", c["d1"], sql, params)
    stranger = str(uuid.uuid4())
    db.fails("42501", stranger, SAVE, args(c))


def test_addresses_are_validated_reserved_words_are_refused_and_each_one_belongs_to_one_company(db, clinic):
    c = clinic
    enable(db, c)
    for bad in ["ab", "x" * 41, "-casa", "casa-", "casa--azul", "casa azul", "casa_azul", "casá", "login", "admin", "canal", "api",
                "empresas", "'; drop table x;--", ""]:
        db.fails("22023", c["owner"], SAVE, args(c, slug=bad))
    save(db, c)
    other, other_owner, _ = provision(db, "by_professional")
    o = {"tenant": other, "owner": other_owner}
    enable(db, o)
    db.fails("23505", o["owner"], SAVE, args(o))
    save(db, o, slug="casa-verde", name="Casa Verde")
    assert db.admin("select count(*) from public.public_profiles where slug = 'casa-azul'")[0][0] == 1


def test_the_address_of_a_published_page_does_not_change_until_it_is_taken_down(db, clinic):
    c = clinic
    live(db, c)
    db.fails("22023", c["owner"], SAVE, args(c, slug="outra-casa"))
    db.admin_fails("22023", "update public.public_profiles set slug = 'outra-casa' where tenant_id = %s", [c["tenant"]])
    db.run(c["owner"], PUBLISH, [c["tenant"], False])
    assert public(db, "casa-azul") is None
    save(db, c, slug="outra-casa")
    db.run(c["owner"], PUBLISH, [c["tenant"], True])
    assert public(db, "outra-casa") is not None and public(db, "casa-azul") is None


def test_services_are_chosen_one_by_one_and_prices_show_only_when_asked(db, clinic):
    c = clinic
    live(db, c)
    a, b = service(db, c, "Consulta", 15000), service(db, c, "Retorno", 8000)
    inactive = service(db, c, "Antigo", 100, active=False)
    product = service(db, c, "Ração", 500, kind="product")
    assert public(db, "casa-azul")["services"] == []  # nada entra sozinho
    db.run(c["owner"], SERVICES, [c["tenant"], [b, a]])
    page = public(db, "casa-azul")
    assert page["services"] == [{"position": 1, "name": "Retorno", "duration_min": 30, "price_cents": None},
                                {"position": 2, "name": "Consulta", "duration_min": 30, "price_cents": None}]
    save(db, c, show_prices=True)
    assert [s["price_cents"] for s in public(db, "casa-azul")["services"]] == [8000, 15000]
    db.admin("update public.catalog_items set active = false where id = %s", [a])
    assert [s["name"] for s in public(db, "casa-azul")["services"]] == ["Retorno"]
    for bad in ([inactive], [product], [str(uuid.uuid4())], [a, a], [a] + [str(uuid.uuid4()) for _ in range(30)]):
        db.fails("22023", c["owner"], SERVICES, [c["tenant"], bad])
    other, other_owner, _ = provision(db, "by_professional")
    foreign = service(db, c, "De outra", 1, tenant=other)
    db.fails("22023", c["owner"], SERVICES, [c["tenant"], [foreign]])
    assert db.run(c["owner"], "select public.my_public_profile(%s)", [c["tenant"]])[0][0]["services"] == [b, a]  # a escolha fica; o ativo é conferido na leitura pública


def test_withdrawing_the_right_hides_the_page_at_once_and_keeps_the_data(db, clinic):
    c = clinic
    live(db, c)
    assert public(db, "casa-azul")
    enable(db, c, False)
    assert public(db, "casa-azul") is None
    db.fails("0A000", c["owner"], SAVE, args(c, name="Novo nome"))
    db.run(c["owner"], PUBLISH, [c["tenant"], False])  # retirar do ar nunca fica atrás de degrau
    assert db.run(c["owner"], "select public.my_public_profile(%s)", [c["tenant"]])[0][0]["display_name"] == "Casa Azul"
    db.fails("0A000", c["owner"], PUBLISH, [c["tenant"], True])


def test_a_suspended_company_has_no_page(db, clinic):
    c = clinic
    live(db, c)
    db.admin("update public.tenants set status = 'suspended' where id = %s", [c["tenant"]])
    assert public(db, "casa-azul") is None
    db.admin("update public.tenants set status = 'active' where id = %s", [c["tenant"]])
    assert public(db, "casa-azul") is not None


def test_hostile_input_to_the_public_read_finds_nothing_and_breaks_nothing(db, clinic):
    c = clinic
    live(db, c)
    for slug in ["CASA-AZUL", "casa-azul ", "casa-azul%", "' or true --", "casa-azul' or '1'='1", "x" * 5000, "", None]:
        assert public(db, slug) is None
    assert public(db, "casa-azul") is not None


def test_anonymous_reaches_exactly_two_functions_and_no_table(db, clinic):
    tables = db.admin("""select c.relname from pg_class c where c.relnamespace = 'public'::regnamespace and c.relkind in ('r', 'S')
                         and (has_table_privilege('anon', c.oid, 'select') or has_table_privilege('anon', c.oid, 'insert')
                              or has_table_privilege('anon', c.oid, 'update') or has_table_privilege('anon', c.oid, 'delete'))""")
    assert tables == []
    assert db.admin("""select p.oid::regprocedure::text from pg_proc p where p.pronamespace in ('public'::regnamespace, 'app'::regnamespace)
                       and has_function_privilege('anon', p.oid, 'execute') order by 1""") == [("acceptance_accept(text,text,text,text,boolean,text)",), ("acceptance_deposit(text)",), ("acceptance_request_change(text,text,text)",), ("acceptance_request_payment(text,text)",), ("acceptance_view(text)",), ("link_answer(text,text,text,text)",), ("link_booking_cancel(text,text,text)",), ("link_booking_change(text,timestamp with time zone,text)",), ("link_booking_slots(text,date,integer)",), ("link_message(text,text,text)",), ("link_pay(text,text)",), ("link_view(text)",), ("public_booking_slots(text,integer,uuid,date,integer)",), ("public_booking_status(text,text)",), ("public_profile(text)",),
        ("request_public_booking(text,integer,uuid,timestamp with time zone,text,text,text,text,boolean,text,text)",), ("request_public_contact(text,text,text,text,text,text,integer,boolean,text)",)]
    assert db.admin("select has_function_privilege('authenticated', 'public.public_profile(text)', 'execute')")[0][0] is False
    for table in ("public_profiles", "public_profile_services"):
        for role in ("authenticated", "service_role", "bortys_worker"):
            for right in ("select", "insert", "update", "delete"):
                assert db.admin("select has_table_privilege(%s, %s, %s)", [role, f"public.{table}", right])[0][0] is False
    # quem está dentro lê o próprio cadastro só pelas funções e não consegue ler a página pela mesma função
    db.fails("42501", clinic["owner"], READ, ["casa-azul"])
    db.fails("42501", clinic["owner"], "select * from public.public_profiles")
    db.fails("42501", None, SAVE, args(clinic), role="anon")
    db.fails("42501", None, PUBLISH, [clinic["tenant"], True], role="anon")


def test_one_company_cannot_touch_the_page_of_another(db, clinic):
    c = clinic
    live(db, c)
    other, other_owner, _ = provision(db, "by_professional")
    o = {"tenant": other, "owner": other_owner}
    enable(db, o)
    save(db, o, slug="casa-verde", name="Casa Verde")
    for sql, params in [(SAVE, args(c, name="Invadida")), (PUBLISH, [c["tenant"], False]), (SERVICES, [c["tenant"], []]),
                        ("select public.my_public_profile(%s)", [c["tenant"]])]:
        db.fails("42501", other_owner, sql, params)
    assert public(db, "casa-azul")["display_name"] == "Casa Azul"


def test_the_table_refuses_a_change_of_company_and_a_truncate(db, clinic):
    c = clinic
    enable(db, c)
    save(db, c)
    other, _, _ = provision(db, "by_professional")
    db.admin_fails("23514", "update public.public_profiles set tenant_id = %s where tenant_id = %s", [other, c["tenant"]])
    with pytest.raises(psycopg.Error):
        db.admin("truncate public.public_profiles cascade")


def test_every_change_is_audited_without_the_text_of_the_page(db, clinic):
    c = clinic
    live(db, c)
    a = service(db, c)
    db.run(c["owner"], SERVICES, [c["tenant"], [a]])
    db.run(c["owner"], PUBLISH, [c["tenant"], False])
    actions = [r[0] for r in db.admin("select action from public.audit_events where tenant_id = %s and entity_type = 'public_profiles' order by id",
                                      [c["tenant"]])]
    assert actions == ["public_profile_saved", "public_profile_published", "public_profile_services", "public_profile_unpublished"]
    assert db.admin("select count(*) from public.audit_events where tenant_id = %s and (after::text like '%%Rua das Flores%%' "
                    "or after::text like '%%11988887777%%')", [c["tenant"]])[0][0] == 0


def test_field_limits_are_enforced_in_the_database(db, clinic):
    c = clinic
    enable(db, c)
    for bad in [dict(phone="123"), dict(whatsapp="12345678901234567"), dict(name="A"), dict(name="x" * 81), dict(state="SAO"),
                dict(email="sem-arroba"), dict(about="x" * 1001)]:
        with pytest.raises(psycopg.Error) as err:
            save(db, c, **bad)
        assert err.value.sqlstate == "23514", bad


def test_the_accent_is_a_closed_list_and_reaches_the_public_page(db, clinic):
    c = clinic
    enable(db, c)
    save(db, c)
    db.run(c["owner"], PUBLISH, [c["tenant"], True])
    assert public(db, "casa-azul")["accent"] == "azul"
    save(db, c, accent="vinho")
    assert public(db, "casa-azul")["accent"] == "vinho"
    for bad in ["red; background:url(x)", "#ff0000", "VINHO", "<script>"]:
        with pytest.raises(psycopg.Error) as err:
            save(db, c, accent=bad)
        assert err.value.sqlstate == "22023", bad
    assert public(db, "casa-azul")["accent"] == "vinho"


def test_the_anonymous_read_is_rate_limited_without_trusting_any_header(db, clinic):
    c = clinic
    live(db, c)
    zero = "00000000-0000-0000-0000-000000000000"
    db.admin("delete from app.rate_hits where actor = %s", [zero])
    # uma varredura de endereços inexistentes divide um único balde: não cria uma linha por endereço
    for n in range(40):
        assert public(db, f"nao-existe-{n}") is None
    buckets = {b for (b,) in db.admin("select bucket from app.rate_hits where actor = %s", [zero])}
    assert buckets == {"public_profile:all", "public_profile:unknown"}
    # o balde de uma empresa estoura sozinho e não derruba o das outras
    db.admin("insert into app.rate_hits (actor, bucket, window_start, hits) values (%s, 'public_profile:casa-azul', date_trunc('minute', now()), 300) "
             "on conflict (actor, bucket, window_start) do update set hits = 300", [zero])
    with pytest.raises(psycopg.Error) as err:
        public(db, "casa-azul")
    assert err.value.sqlstate == "53400"
    assert public(db, "outra-empresa") is None
    # o teto global protege o banco inteiro
    db.admin("update app.rate_hits set hits = 3000 where actor = %s and bucket = 'public_profile:all' and window_start = date_trunc('minute', now())", [zero])
    with pytest.raises(psycopg.Error) as err:
        public(db, "outra-empresa")
    assert err.value.sqlstate == "53400"
    db.admin("delete from app.rate_hits where actor = %s", [zero])
    assert public(db, "casa-azul") is not None


def test_nobody_but_the_database_can_touch_the_counters_of_the_public_read(db, clinic):
    assert db.admin("select has_function_privilege('anon', 'app.public_read_guard(text, integer)', 'execute')")[0][0] is False
    assert db.admin("select has_function_privilege('authenticated', 'app.public_read_guard(text, integer)', 'execute')")[0][0] is False
    assert db.admin("select has_table_privilege('anon', 'app.rate_hits', 'insert')")[0][0] is False


def test_the_explicit_revoke_closes_the_counter_function_on_its_own(db):
    explicit_revoke_holds(db, "20261207130000_public_profile_review.sql", "app.public_read_guard(text, integer)",
                          ("anon", "authenticated"), function=True)


def test_the_table_itself_refuses_a_color_outside_the_list(db, clinic):
    c = clinic
    enable(db, c)
    save(db, c)
    for bad in ("vermelho", "Azul", "", "azul; x"):
        with pytest.raises(psycopg.Error) as err:
            db.admin("update public.public_profiles set accent = %s where tenant_id = %s", [bad, c["tenant"]])
        assert err.value.sqlstate == "23514", bad
    assert db.admin("select accent from public.public_profiles where tenant_id = %s", [c["tenant"]])[0][0] == "azul"


def test_a_suspended_company_cannot_be_published_even_by_its_owner(db, clinic):
    """A recusa vem da permissão (que exige empresa ativa); a conferência de situação dentro da função é a segunda camada."""
    c = clinic
    enable(db, c)
    save(db, c)
    db.admin("update public.tenants set status = 'suspended' where id = %s", [c["tenant"]])
    with pytest.raises(psycopg.Error) as err:
        db.run(c["owner"], PUBLISH, [c["tenant"], True])
    assert err.value.sqlstate == "42501", err.value
    assert db.admin("select published from public.public_profiles where tenant_id = %s", [c["tenant"]])[0][0] is False


def test_every_service_up_to_the_ceiling_is_accepted_and_one_more_is_not(db, clinic):
    c = clinic
    live(db, c)
    items = [service(db, c, f"Serviço {i}", 100) for i in range(31)]
    db.run(c["owner"], SERVICES, [c["tenant"], items[:30]])
    assert len(db.run(c["owner"], "select public.my_public_profile(%s)", [c["tenant"]])[0][0]["services"]) == 30
    db.fails("22023", c["owner"], SERVICES, [c["tenant"], items])


def test_each_table_trigger_refuses_the_truncate_on_its_own(db, clinic):
    c = clinic
    enable(db, c)
    save(db, c)
    for table in ("public_profiles", "public_profile_services"):
        with db.owner() as conn:
            other = "public_profile_services" if table == "public_profiles" else "public_profiles"
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                with conn.transaction(force_rollback=True):
                    conn.execute(f"alter table public.{other} disable trigger no_truncate")  # só o gatilho desta tabela fica de pé
                    conn.execute(f"truncate public.{table} cascade")
