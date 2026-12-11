# 22 — Matriz competitiva (Etapa 3, rodada de 2026-12-11)

Escopo honesto: esta rodada consultou fontes oficiais de **Omie, Bling e Conta Azul** para as capacidades que os segmentos novos exigem (lote/validade, ficha técnica e produção). TOTVS, SAP, NetSuite, Dynamics 365, Tiny, Salesforce, HubSpot, Zoho, Pipedrive, RD Station, Power BI, MuleSoft, Slack, Jira e os concorrentes verticais **não foram consultados** nesta rodada; nenhuma afirmação sobre eles é feita. Classificação: **F** = fato documentado pelo fornecedor; **I** = inferência técnica; **H** = hipótese não validada. Não há avaliações de usuários (Reclame Aqui, G2, Capterra) nesta rodada. Consulta: 2026-12-11.

| Capacidade | Concorrente / fonte | Tipo | O que a fonte diz | Bortys hoje | Lacuna | Classe |
|---|---|---|---|---|---|---|
| Lote e validade | Omie, ajuda.omie.com.br (artigos "Controle de Lote e Validade") | F | Ativação por produto, lote na entrada, consumo automático por método, alerta de vencimento, rastreabilidade em relatório, API e PDV | Ausente (provado em `test_universality.py`) | Especialização com tabela de lotes ligada aos movimentos | C (vertical: farmácia, alimentos) |
| Lote na nota e produto pai/variação | Bling, ajuda.bling.com.br | F | Lote em produto simples e variações; lote informado no XML da nota de saída (função em Beta, segundo a página) | Ausente | Idem; depende de fiscal | C / D |
| Ficha técnica e ordem de produção | Omie (blog), Bling (blog de 2020) | F | Ficha técnica como receita de insumos, ordem de produção com baixa de estoque e apontamento; lote consumido e produzido na OP (Omie) | Parcial: receita de 1 nível para serviço e baixa por ordem (PR #101); sem BOM multinível nem OP | BOM multinível, OP, apontamento | C (indústria) |
| Estoque com baixa automática por venda | Conta Azul (páginas de estoque) | F | Baixa automática e reserva até confirmação de pagamento | Parcial: baixa na ordem (materiais), sem reserva | Reserva de estoque por orçamento | B |
| Automação/IA | Conta Azul IA | F | Importa documentos, notifica, repete automações "ensinadas" | Parcial: I-3 (regras, tarefa e aviso interno, allowlist) | Sem IA e sem ações externas, por decisão | B / E |
| Campos configuráveis | nenhum dos três consultado | — | Não verificado | Entregue para item do cliente e ordem | Produto (ver doc 21) | B |

## Cobertura e conclusão

- Documentado: Omie e Bling cobrem lote e validade e produção como capacidade nativa de ERP; o Bortys **não** cobre. Para pet shop, oficina, clínica e lavanderia isso não é requisito; para farmácia, alimentos e indústria é.
- Sem avaliar usabilidade, custo ou reclamações recorrentes: não houve levantamento. O quadro acima **não** sustenta declarar superioridade nem equivalência com nenhum concorrente.
- Próxima rodada de pesquisa (pendente): TOTVS, Conta Azul/Omie/Tiny (campos e automação), Salesforce/HubSpot (objetos e regras personalizados), concorrentes verticais por segmento, avaliações de usuários e custos publicados.
