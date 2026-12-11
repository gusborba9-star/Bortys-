# 21 — Universalidade (F3): segmentos fora dos presets

Atualizado em 2026-12-11. Fonte de verdade: código e `tests/test_universality.py`. Este documento não declara F3 concluída.

## 1. Mecanismos existentes (inventário antes de criar algo novo)

| Necessidade | Mecanismo que já existe | Suficiente para segmentos novos? |
|---|---|---|
| Catálogo de produtos e serviços | `catalog_items` (`kind` product/service) | Sim para nome, preço, ativo; **sem atributos próprios** |
| Estoque fracionado e movimentos | `stock_items`, `stock_movements` (`numeric(14,3)`, motivos fixos) | Sim para kg/litro e perdas como ajuste; **sem lote, validade, unidade de medida** |
| Fornecedores, compras, mínimo/máximo | `suppliers`, `set_stock_rule`, `purchase_needs`, pedidos/recebimentos | Sim |
| Receita de componentes (1 nível) | `service_recipes` + materiais da ordem | Sim, 1 nível |
| Campos configuráveis versionados | `field_definitions` (I-1) | Só `customer_asset` e `work_order` |
| Presets e automações | I-2, I-3 | Sim; independentes de segmento |
| Isolamento, auditoria, exportação, apagamento | RLS, `audit_row`, `export_sections`, travas | Sim, e testados |

## 2. Resultado por segmento (provado em `tests/test_universality.py`)

- **Farmácia.** Cobertos: produtos, estoque, fornecedor, preço de fornecedor, mínimo e necessidade de compra. **Lacunas:** lote, validade, rastreabilidade por lote e regras de controlados. Não foram simulados com campo livre, porque isso faria o sistema parecer rastrear o que não rastreia.
- **Supermercado.** Cobertos: estoque fracionado (item pesado), perda e contagem de inventário como movimentos auditáveis, compras e fornecedores. **Lacunas:** unidade de medida no cadastro, preço por peso, operação de caixa.
- **Indústria.** Cobertos: componente como item de catálogo, etapa como serviço com receita de 1 nível, consumo na ordem com custo congelado. **Lacunas:** lista de materiais multinível, ordem de produção, plano de etapas, controle de qualidade, rastreabilidade de lote.

## 3. Mudança estrutural necessária (causa) e o que não foi feito

`field_definitions.entity` e `app.validate_custom_fields()` conhecem as duas entidades por nome fixo (checks e `case` em 4 pontos da migration `20261210150000`). Para uma terceira entidade (por exemplo atributos de produto: registro sanitário, controlado, peso variável) é preciso um registro declarativo de entidades extensíveis (tabela alvo, coluna de tipo, permissões de leitura/escrita) em vez de repetir o `case`. Isso é uma refatoração do I-1 já validado e **não foi feita nesta rodada**: fica como lacuna A da próxima rodada, antes de declarar F3 concluída.

Especializações com tabelas próprias (lote/validade, BOM, produção, caixa) ainda não têm um ponto de registro comum (tabelas, funções, eventos, permissões, exportação, apagamento, módulo). Hoje cada tabela nova depende de manter manualmente sete registros (`export_sections`, allowlist de funções, `down.sql`, registro de esquema, contagens de teste, stub de RPC, traduções). O custo é conhecido e os testes falham alto quando algo é esquecido; não há ainda um manifesto único.

## 4. Respostas diretas

- O núcleo adaptativo está pronto para novos segmentos **que usam catálogo, estoque, compras, ordens, campos de item/ordem, presets e automações**.
- Segmentos que exigem lote/validade, unidade de medida, BOM multinível, produção, caixa ou atributos de produto **exigem especialização com migration própria**; não há como declará-los apenas por configuração.
- Isolamento, auditoria e exportação valem para toda tabela nova porque os testes de contrato impedem esquecê-las.
- Combinar especializações na mesma empresa funciona para as capacidades acima (presets são aditivos e por empresa); combinação de especializações com tabelas próprias ainda não foi exercitada.
