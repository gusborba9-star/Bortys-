# Diferenciação competitiva — registro objetivo (aberto em 2026-12-10, Etapa 2)

Ligado à [MATRIZ_FECHAMENTO](MATRIZ_FECHAMENTO.md) (§7). Fontes que este registro **não duplica**: [PARIDADE_COMPETITIVA](PARIDADE_COMPETITIVA.md) (matriz, lacunas G1–G20, método), [DIFERENCIAIS](DIFERENCIAIS.md) (lista de diferenciais por fatia), `pesquisa-competitiva/` (evidência bruta). Este documento só responde: **o que está provado, o que não está, e o que falta para chamar algo de superior.**

## 1. Regras de evidência

| Classe | Significa | Pode sustentar «superior»? |
|---|---|---|
| **F** fato comprovado | Visto no código/teste do Bortys, ou comportamento do concorrente observado em uso (trial/demo) | Sim, junto com comparação equivalente |
| **D** declarado pelo fornecedor | Página comercial, documentação oficial do concorrente | Não sozinho |
| **R** relato de usuário | Reclamação ou experiência pública | Não; só orienta onde procurar lacuna |
| **I** inferência | Conclusão nossa a partir de F, D ou R | Não |
| **H** hipótese | Ainda sem validação | Não |

Estado da pesquisa (herdado de PARIDADE §2): fontes oficiais limitadas; Reclame Aqui, G2 e Reddit inacessíveis; **nenhum concorrente foi testado em uso**. Logo, **toda coluna «concorrente» abaixo é D, R ou I**, e **nenhuma superioridade está provada**. Isto não muda por haver muitos módulos, interface moderna, IA decorativa ou integração apenas nominal: nada disso conta.

## 2. As cinco dimensões: situação real

| Dimensão | O que já é fato (F) no Bortys | O que falta | Estado |
|---|---|---|---|
| 1. Núcleo adaptativo | Vocabulário por segmento («rótulo»), módulos ativáveis por empresa, trilha de direitos por empresa (T-10), anexos tipados (T-11), visita em campo (T-12), tipo de ativo; permissões e papéis por unidade | Campos, regras, fluxos, indicadores e automações **definíveis por segmento** (hoje a adaptação alcança nomes, módulos e permissões, não ainda campos e fluxos configuráveis); sem teste com dois segmentos reais | Parcial (H para «adaptativo ponta a ponta») |
| 2. Profundidade operacional | Agenda sem dupla reserva, orçamento→ordem, estoque, recebíveis com parcelas e estorno, compras→pagar→caixa, canal do cliente com prazo | Prontuário, convênio, pacote/assinatura, comissão/repasse, placa/veículo, peça de lavanderia (G3, G7–G9, G13, G14); profundidade da agenda dos concorrentes **não confirmada** (G20) | Insuficiente para afirmar solução de segmento |
| 3. Orquestração | Ciclo comprado→recebido→estoque→pagável→caixa (A5) e recebível→cobrança→taxa→conciliação (A3, simulador) com idempotência, estorno e histórico, em teste de banco | Venda/serviço → baixa de estoque → custo (F3-4) e e2e único do ciclo (F3-9); indicadores e automações a partir dos eventos; **não** há integração externa real | Parcial |
| 4. Assistant operacional | Nada implementado (não há código de Assistant) | Tudo: ações autorizadas por permissão, limites, auditoria, coordenação | **Não iniciado** (Onda 5/6; fora deste programa) |
| 5. Integração e interoperabilidade | Importação CSV/colar com prévia e desfazer; cópia completa da empresa (exportação); webhook de entrada de pagamentos assinado (simulador); fila de eventos confiável por dentro | API pública, webhooks de saída, conectores, `.xlsx`, agente local/CDC (G16, F3-1) — **nada disto está implementado; não anunciar** | Mínimo |

## 3. Registro por capacidade (as que já têm evidência técnica)

Estado = painel §1 (máx. 4). Critério de «superior» = comparação equivalente com o concorrente (classe F) **e** homologação por quem opera (estado 6).

| Capacidade | Problema operacional | Concorrente (classe) | Bortys (F) | Não cobre ainda | Vantagem objetiva | Critério para «superior» |
|---|---|---|---|---|---|---|
| Carteira e guarda de clientes, entrega em lote ao sair | Cliente fica órfão quando o profissional sai | Reatribuição manual ou em massa, dono fixo (D/I, ver DIFERENCIAIS #1–3) | Guarda automática, lote auditado, vários responsáveis, `test_customer_portfolio` | Homologação em empresa real | **Não comprovada** (sem trial do concorrente) | Trial do concorrente + homologação |
| Registro de leitura inalterável da ficha | Saber quem consultou dado pessoal | Opcional/genérico fora de saúde (D/I) | Registro append-only, `test_customer_access_log` | Alertas de acesso anômalo | Não comprovada | Idem |
| Importação com prévia e **desfazer total** | Migrar base sem risco | Limites e sem desfazer, segundo a documentação pesquisada (D) | Prévia, proveniência, desfazer, sem duplicar (`test_customer_import`) | `.xlsx` (F3-1) | Não comprovada | Teste lado a lado com a ferramenta de import do concorrente |
| União de duplicados reversível | Unir por engano é incidente | Une e reescreve histórico (D/R/I) | União reversível, só quem vê os dois (`test_customer_merge`) | — | Não comprovada | Idem |
| Compartilhar ficha com contador, com prazo e sem link público | Acesso que fica aberto para sempre | Link/PDF sem prazo (D/I) | Prazo que vence, só o que o próprio compartilhador vê (`test_customer_shares`) | Parecer jurídico (F3-12) | Não comprovada | Parecer + comparação |
| Compras → contas a pagar → caixa | Custo e saída de caixa fora do estoque | Compras em ERPs maduros e baratos (D, G19) | Ciclo completo com segunda aprovação, custo médio, estorno (`test_purchasing`) | Lotes/validade, XML de NF-e (F3-6/7) | **Nenhuma** (paridade parcial) | Cobrir F3-4 a F3-7 |
| Ciclo de dinheiro (cobrança, taxa, reembolso, contestação, conciliação) | Receber e conciliar | Gateways reais (D) | Só **simulador** | Provedor real, certificado fiscal | **Nenhuma**; é paridade de modelo, não de produto | Integração real homologada (EXT) |
| Confiabilidade de eventos e envios (esta etapa) | Perder ou duplicar efeito | Não pesquisado (H) | Outbox transacional, lease, fila morta, reprocesso auditado, saúde da fila, **chave de idempotência no e-mail**, jitter (Etapa 2B) | Alerta ativo de incidente (canal externo) | Não é diferencial de mercado; é condição de confiança | — |

## 4. O que se registra como «não implementar por ora» (justificativa)

Varejo completo com marketplaces e grade (G19): concorrentes maduros e baratos; o caminho é integrar, não substituir. Convênios/TISS (G8): custo e regulação desproporcionais antes de existir saúde particular homologada. Assistant (dimensão 4): não iniciar antes da Onda 5.

## 5. Próximos passos de evidência (internos, sem custo)

1. Resolver G20 por trial/demo dos concorrentes da agenda (depende de conta externa; registrar como pendência do responsável se exigir cadastro).
2. Escolher dois segmentos e medir a dimensão 1 de ponta a ponta (campos, regras, fluxos) antes de usar a palavra «adaptativo».
3. Fechar F3-4 e F3-9 (orquestração real) na Etapa 3.

## 6. Etapa 3 — ciclo venda/serviço → estoque → custo → margem, e compras (acréscimo de 2026-12-10)

Método: páginas oficiais e blogs dos próprios fornecedores (classe **D**), lidos em 2026-12-10; **nenhum concorrente foi testado em uso** (classe F inexistente). Logo, nada abaixo prova superioridade.

### 6.1 O que os concorrentes declaram (D)

| Fornecedor | Declarado | Fonte |
|---|---|---|
| Omie | Ordem de serviço integrada a vendas, estoque e financeiro; pedido vira ordem que reserva material; precificação considera materiais, mão de obra e despesas | omie.com.br/blog/sistema-para-marcenaria-nao-perca-margem-no-orcamento · omie.com.br/blog/ordem-de-servico-o-que-e-e-para-que-serve |
| Conta Azul | Ordem de serviço lista peças e produtos usados, com quantidades e valores; estoque com custo médio, kit de produtos, baixa automática nas vendas | contaazul.com/blog/ordem-de-servico · contaazul.com/funcionalidades/controle-de-estoque |
| Actana (oficina) | Baixa de peças na ordem, comissão por mecânico, histórico por placa | actana.com.br/sistema-para-oficina-mecanica |
| Una ERP (oficina) | Item adicionado à ordem aparece como reservado; histórico de manutenção do veículo | unasistemas.com.br/una-erp/sistema-oficinas-mecanicas |
| Saipos (restaurante) | Ficha técnica: venda baixa os ingredientes automaticamente | saipos.com/controle-de-estoque/controle-de-estoque-para-restaurante |

### 6.2 Leitura honesta (I = inferência)

- **Baixa de material pela ordem e ficha técnica já são básico de mercado (D).** O Bortys passou a ter o mesmo núcleo; isso é **paridade parcial**, não vantagem.
- O que o Bortys entrega e foi **provado em teste interno** (F do lado dele): baixa e devolução **idempotentes e atômicas**, sob concorrência real (quatro ordens disputando o último estoque; chamada repetida simultânea), custo **congelado** por linha, margem por ordem com **valores financeiros ocultos de quem só lança material**, travas de unidade/conta, auditoria e evento na mesma transação, e a mesma função em quatro segmentos. Não há como saber se os concorrentes fazem igual (não testados): **hipótese H**, a comparar em trial.
- **O que o Bortys não tem e eles declaram:** mão de obra e comissão na margem (Omie, Actana), reserva de material ao orçar (Una, Omie), histórico por placa (Actana, Una), kit, múltiplos locais de estoque (Conta Azul). Registrados como lacunas B/C na [matriz](MATRIZ_FECHAMENTO.md) e em [19](onda-3/19-materiais-custo-e-margem.md) §5.
- **Compras:** concorrentes maduros cobrem cotação, pedido e importação de NF-e (D, Conta Azul). O Bortys cobre cotação → comparação → alçada → recebimento parcial → custo médio → pagar → caixa com estorno; **não** importa XML (F3-7) e **não** tem devolução ao fornecedor (F3-14).

### 6.3 Conclusão da etapa
Nenhuma superioridade é declarada. Vantagem **técnica interna** (consistência sob falha e concorrência, isolamento por permissão) está comprovada por teste; vantagem **de mercado** depende de comparação equivalente (trial dos concorrentes) e de homologação por quem opera.
