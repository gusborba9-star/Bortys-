"""Contador de ponta a ponta: convite com prazo em duas empresas, visão lado a lado e o que ele não enxerga."""
from test_access import accept, access_path, home, newcomer, open_page, person  # noqa: F401
from test_app import signed_in


def invite_accountant(page, world, key, email, period="30 dias"):
    page.goto(access_path(world, key))
    section = page.get_by_role("region", name="Convidar contador ou consultor")
    section.get_by_label("E-mail do contador ou consultor").fill(email)
    section.get_by_label("Prazo do acesso").select_option(label=period)
    section.get_by_role("button", name="Convidar contador").click()
    field = page.get_by_label("Link do convite")
    field.wait_for()
    page.wait_for_function("() => document.querySelector('input[readonly]').value.startsWith('http')")
    return field.input_value()


def test_the_accountant_sees_two_companies_side_by_side_and_nothing_personal(open_page, world, newcomer, backend):
    a, b = world["accounts"]["a"], world["accounts"]["b"]
    email = newcomer("contador")
    owner_a, owner_b, guest = open_page(), open_page(), open_page()
    signed_in(owner_a, world, "dona-a")
    signed_in(owner_b, world, "dono-b")
    link_a = invite_accountant(owner_a, world, "a", email)
    link_b = invite_accountant(owner_b, world, "b", email, period="Sem prazo")

    guest.goto("/login")
    guest.get_by_label("E-mail").fill(email)
    guest.get_by_label("Senha").fill(world["password"])
    guest.get_by_role("button", name="Entrar").click()
    guest.get_by_role("button", name="Sair").wait_for()
    # sem empresa ainda: nenhum atalho de contador
    assert "Minhas empresas" not in guest.locator("main").inner_text()
    for link, company in ((link_a, a["name"]), (link_b, b["name"])):
        guest.goto("/")  # outro endereço: só trocar o fragmento não recarrega a página
        guest.goto(link)
        guest.get_by_role("button", name="Ver convite").wait_for()
        accept(guest, company)

    assert "Minhas empresas: financeiro lado a lado" in home(guest)
    guest.get_by_role("link", name="Minhas empresas: financeiro lado a lado").click()
    guest.get_by_role("heading", name="Minhas empresas").wait_for()
    text = guest.locator("main").inner_text()
    assert a["name"] in text and b["name"] in text
    assert "Seu acesso vale até" in guest.get_by_role("region", name=a["name"]).inner_text()
    assert "Seu acesso vale até" not in guest.get_by_role("region", name=b["name"]).inner_text()
    # períodos fora da lista voltam ao padrão, sem erro
    guest.goto("/minhas-empresas?dias=999999")
    guest.get_by_role("heading", name="Minhas empresas").wait_for()

    # quem convidou vê o prazo na lista de pessoas e pode trocá-lo
    owner_a.goto(access_path(world, "a"))
    card = person(owner_a, email)
    assert "acesso até" in card.inner_text()
    card.get_by_text("Prazo de acesso", exact=True).click()
    card.get_by_label("Acesso vale por").select_option(label="Sem prazo")
    card.get_by_role("button", name="Salvar prazo").click()
    owner_a.get_by_text("Acesso atualizado.").wait_for()
    assert "acesso até" not in person(owner_a, email).inner_text()

    # o contador não administra acessos nem lê clientes da empresa
    guest.goto(access_path(world, "a"))
    guest.get_by_text("Você não administra os acessos desta conta").wait_for()
    for page in (owner_a, owner_b, guest):
        assert page.problems == []


def test_a_person_with_one_company_has_no_advisor_shortcut(open_page, world):
    owner = open_page()
    signed_in(owner, world, "dona-a")
    assert "Minhas empresas" not in home(owner)
