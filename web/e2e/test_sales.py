"""Telas de solicitações, orçamentos e ordens de serviço: do pedido do cliente à ordem concluída."""
import uuid

from playwright.sync_api import expect

from test_access import captured, cookie_of, home, newcomer, open_page  # noqa: F401
from test_app import fetch, signed_in
from test_customers import press, register
from test_operations import add_item
from test_team_panels import entitle

SAVED = "Salvo."
MODULES = ("crm", "sales", "service")


def prepare(backend, world, key="a"):
    backend.sql("update public.modules set lifecycle = 'released', rollout = 'general' where key = any(%s)",
                [list(MODULES)])
    owner = world["ids"]["dona-a" if key == "a" else "dono-b"]
    for module in MODULES:
        entitle(backend, world, key, {"key": module})
        backend.sql("select public.set_tenant_module(%s, %s, true)", [world["accounts"][key]["id"], module], user=owner)


def url(world, section, key="a"):
    return f"/empresas/{world['accounts'][key]['id']}/{section}"


def start(page, backend, world):
    prepare(backend, world)
    signed_in(page, world, "dona-a")
    marker = uuid.uuid4().hex[:6]
    register(page, world, f"Cliente {marker}")
    add_item(page, world, f"Banho {marker}", price="80,00", duration="60")
    page.get_by_text(SAVED).wait_for()
    return marker


def new_quote(page, world, marker):
    page.goto(url(world, "orcamentos"))
    form = page.locator("form", has=page.get_by_role("button", name="Criar orçamento"))
    form.locator("select[name=customer]").select_option(label=f"Cliente {marker}")
    press(page, form.get_by_role("button", name="Criar orçamento"))
    page.get_by_role("heading", name="Orçamento", exact=True).wait_for()


def add_line(page, item=None, description="", price="", quantity="1"):
    form = page.locator("form", has=page.get_by_role("button", name="Incluir linha"))
    # o formulário volta ao padrão quando a ação anterior termina: só então se preenche
    expect(form.get_by_label("Quantidade")).to_have_value("1")
    expect(form.get_by_label("Descrição da linha avulsa")).to_have_value("")
    if item:
        form.get_by_label("Item do catálogo").select_option(label=item)
    form.get_by_label("Descrição da linha avulsa").fill(description)
    form.get_by_label("Valor da linha avulsa (R$)").fill(price)
    form.get_by_label("Quantidade").fill(quantity)
    expect(form.get_by_label("Quantidade")).to_have_value(quantity)
    expect(form.get_by_label("Descrição da linha avulsa")).to_have_value(description)
    press(page, form.get_by_role("button", name="Incluir linha"))


def test_request_to_quote_to_work_order(backend, world, page):
    marker = start(page, backend, world)
    # solicitação → triar → gerar orçamento
    page.goto(url(world, "solicitacoes"))
    form = page.locator("form", has=page.get_by_role("button", name="Registrar solicitação"))
    form.locator("select[name=customer]").select_option(label=f"Cliente {marker}")
    form.get_by_label("O que o cliente pediu").fill("Banho e tosa para sexta")
    press(page, form.get_by_role("button", name="Registrar solicitação"))
    page.get_by_text(SAVED).wait_for()
    press(page, page.locator("li", has_text="Banho e tosa").get_by_role("button", name="Triar"))
    page.get_by_text("Triada").wait_for()
    press(page, page.locator("li", has_text="Banho e tosa").get_by_role("button", name="Gerar orçamento"))
    page.get_by_role("heading", name="Orçamento", exact=True).wait_for()
    tenant = world["accounts"]["a"]["id"]
    assert backend.sql("select status from public.service_requests where tenant_id = %s", [tenant]) == [("converted",)]
    assert backend.sql("select status, request_id is not null from public.quotes where tenant_id = %s", [tenant]) == [("draft", True)]
    # linhas: uma do catálogo (preço do catálogo, não do formulário) e uma avulsa; o total é do banco
    add_line(page, item=f"Banho {marker} (R$ 80,00)", quantity="2")
    page.get_by_text(SAVED).wait_for()
    add_line(page, description="Taxa de busca", price="15,50")
    page.get_by_text("Total: R$ 175,50").wait_for()
    assert backend.sql("select total_cents from public.quotes where tenant_id = %s", [tenant]) == [(17550,)]
    # remover uma linha refaz o total
    press(page, page.locator("li", has_text="Taxa de busca").get_by_role("button", name="Remover linha"))
    page.get_by_text("Total: R$ 160,00").wait_for()
    # enviar com validade; depois de enviado não aceita linhas
    form = page.locator("form", has=page.get_by_role("button", name="Marcar como enviado"))
    form.get_by_label("Validade em dias").fill("10")
    press(page, form.get_by_role("button", name="Marcar como enviado"))
    page.get_by_text("Enviado ao cliente").first.wait_for()
    assert page.get_by_role("button", name="Incluir linha").count() == 0
    # aprovar e gerar a ordem, uma só
    press(page, page.get_by_role("button", name="Registrar aprovação"))
    page.get_by_text("Aprovado").first.wait_for()
    press(page, page.get_by_role("button", name="Gerar ordem de serviço"))
    page.get_by_role("heading", name="Ordens de serviço", exact=True).wait_for()
    page.go_back()
    assert backend.sql("select count(*) from public.work_orders where tenant_id = %s", [tenant])[0][0] == 1
    page.goto(url(world, "orcamentos"))
    page.get_by_role("link", name=f"Cliente {marker}").click()
    page.get_by_role("heading", name="Orçamento", exact=True).wait_for()
    assert page.get_by_role("button", name="Gerar ordem de serviço").count() == 0
    # a ordem anda: iniciar → concluir; concluída não oferece passos
    page.goto(url(world, "ordens"))
    press(page, page.get_by_role("button", name="Iniciar"))
    page.get_by_text("Em execução").wait_for()
    press(page, page.get_by_role("button", name="Concluir"))
    page.get_by_text("Concluída").wait_for()
    assert page.locator("li", has_text="Concluída").get_by_role("button").count() == 0
    assert backend.sql("select status from public.work_orders where tenant_id = %s", [tenant]) == [("done",)]


def test_quote_rules_are_kept_by_the_database(backend, world, page):
    marker = start(page, backend, world)
    new_quote(page, world, marker)
    tenant = world["accounts"]["a"]["id"]
    quote = page.url.split("?")[0].rstrip("/").split("/")[-1]
    # sem linha não se envia
    press(page, page.get_by_role("button", name="Marcar como enviado"))
    page.get_by_text("Inclua ao menos uma linha antes de enviar.").wait_for()
    # dados inválidos não chegam ao banco
    add_line(page, description="Sem preço")
    page.get_by_text("Confira os dados informados.").wait_for()
    add_line(page, description="Quantidade zero", price="10", quantity="0")
    page.get_by_text("Confira os dados informados.").wait_for()
    add_line(page, description="Preço negativo", price="-5")
    page.get_by_text("Confira os dados informados.").wait_for()
    assert backend.sql("select description, quantity, unit_price_cents from public.quote_lines where tenant_id = %s and description in ('Sem preço', 'Quantidade zero', 'Preço negativo')", [tenant]) == []
    # validade fora do limite é recusada na leitura
    add_line(page, description="Peça", price="10")
    page.get_by_text(SAVED).wait_for()
    form = page.locator("form", has=page.get_by_role("button", name="Marcar como enviado"))
    expect(form.get_by_label("Validade em dias")).to_have_value("7")
    form.get_by_label("Validade em dias").fill("0")
    press(page, form.get_by_role("button", name="Marcar como enviado"))
    page.get_by_text("Confira os dados informados.").wait_for()
    assert backend.sql("select status from public.quotes where id = %s", [quote]) == [("draft",)]
    # cancelar rascunho
    press(page, page.get_by_role("button", name="Cancelar"))
    page.get_by_text("Cancelado").first.wait_for()
    assert backend.sql("select status from public.quotes where id = %s", [quote]) == [("cancelled",)]


def test_another_company_cannot_open_these_screens(backend, world, page):
    prepare(backend, world)
    signed_in(page, world, "dono-b")
    for section in ("solicitacoes", "orcamentos", "ordens"):
        assert page.goto(url(world, section, "a")).status == 404, section
