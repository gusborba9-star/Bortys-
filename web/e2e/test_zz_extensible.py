"""F3: campos configuráveis num item de catálogo (entidade registrada), da definição ao valor salvo e validado."""
from test_app import signed_in  # noqa: F401
from test_customers import press
from test_operations import add_item
from test_sales import SAVED, start, url


def test_catalog_item_custom_field_from_definition_to_value(backend, world, page):
    marker = start(page, backend, world)
    tenant = world["accounts"]["a"]["id"]
    name = f"Remédio {marker}"
    add_item(page, world, name, kind="product", price="12,00", duration="")
    page.get_by_text(SAVED).wait_for()

    page.goto(url(world, "catalogo/campos"))
    section = page.locator("section", has=page.get_by_role("heading", name="Itens do catálogo", exact=True))
    section.get_by_label("Tipo do registro").select_option("product")
    section.get_by_label("Chave técnica").fill("registro")
    section.get_by_label("Rótulo").fill("Registro sanitário")
    press(page, section.get_by_role("button", name="Adicionar ou atualizar definição"))
    page.wait_for_url("**aviso=*")
    assert "aviso=salvo" in page.url, page.url
    page.get_by_text("Campo personalizado salvo.").wait_for()
    assert backend.sql("select count(*) from public.field_definitions where tenant_id = %s and entity = 'catalog_item' and field_key = 'registro' and active", [tenant]) == [(1,)]

    page.goto(url(world, "catalogo"))
    page.locator("li", has_text=name).get_by_role("link", name="Campos do item").click()
    page.get_by_label("Registro sanitário").fill("MS-9")
    press(page, page.get_by_role("button", name="Salvar campos"))
    page.wait_for_url("**aviso=*")
    assert "aviso=salvo" in page.url, page.url
    page.get_by_text("Alterações salvas.").wait_for()
    assert backend.sql("select attributes->>'registro', attributes_versions->>'registro' from public.catalog_items where tenant_id = %s and name = %s", [tenant, name]) == [("MS-9", "1")]
