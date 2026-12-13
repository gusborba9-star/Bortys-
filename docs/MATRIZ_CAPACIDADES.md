# Matriz real de capacidades e maturidade (técnica × produto)

> **Papel neste conjunto:** este documento é dono apenas das **notas de maturidade e do nível (0–4)** por capacidade. Estado 1–8, evidências e contagens: [PAINEL_DE_PROGRESSO](PAINEL_DE_PROGRESSO.md). Pendências, classes e critérios de encerramento: [MATRIZ_FECHAMENTO](MATRIZ_FECHAMENTO.md). Ordem e gates: [ROADMAP_ONDAS](ROADMAP_ONDAS.md).

Criada em 2026-12-09 por diretriz do responsável. Substitui a leitura única de «% pronto»: **um módulo pode estar tecnicamente completo e ser apenas uma fundação como produto.** Esta matriz parte da pesquisa de 2026-12-08 ([PARIDADE_COMPETITIVA.md](PARIDADE_COMPETITIVA.md), ~40 produtos, evidência em [pesquisa-competitiva/](pesquisa-competitiva/)) e do estado real do repositório; **não foi refeita uma pesquisa de mercado**, porque a existente cobre os concorrentes pedidos (limites de evidência em PARIDADE_COMPETITIVA §2: Reclame Aqui bloqueado, Doctoralia/Feegow/SimplesVet/Auvo sem acesso oficial). Nenhuma superioridade é declarada.

## 1. As duas escalas

**Maturidade técnica** (0–6, em meios pontos): (1) banco e integridade; (2) regras de negócio; (3) APIs/RPCs e contratos; (4) segurança, isolamento e permissões; (5) testes proporcionais ao risco (CI, sabotagem); (6) infraestrutura e integrações reais (provedor, domínio, armazenamento, revisão independente). Sem provedor ou revisão externa, o item 6 não pontua.

**Maturidade de produto** (0–6, em meios pontos): (1) telas utilizáveis; (2) fluxo completo de ponta a ponta, com permissões e histórico; (3) automações; (4) relatórios e indicadores; (5) usabilidade (estados e erros, responsivo/mobile, PT/EN); (6) paridade competitiva comprovada. Tabela ou RPC sem tela não pontua em produto.

**Nível** (pedido na diretriz): 0 ausente · 1 Fundação (estrutura sem operação completa) · 2 Funcional (o usuário opera de ponta a ponta, com tela, permissão, validação e histórico) · 3 Paridade competitiva · 4 Diferencial Bortys. **Nenhuma capacidade está nos níveis 3 ou 4**: paridade e diferencial exigem comparação de fluxo que ainda não foi feita (homologação com operador e teste do concorrente).

Pontuação feita por julgamento do autor sobre o código e os testes; é auditável (cada ponto se verifica nas evidências do [PAINEL_DE_PROGRESSO.md](PAINEL_DE_PROGRESSO.md)) e deve ser revista a cada entrega.

## 2. Resultado

| Indicador | Média nas 21 capacidades (recalculada em 2026-12-09, após remover a linha duplicada «Contas a pagar… Ausente», que contradizia a linha do A5) |
|---|---|
| **Maturidade técnica** | **62%** |
| **Maturidade de produto** | **35%** |

A distância entre os dois números é o retrato da etapa: a base técnica é ampla, o produto operável ainda é estreito. Nada aqui é «liberado», «homologado» ou «operacional» (estados 6–8 do painel).

## 3. Matriz de capacidades

Prioridade: A (essencial ao segmento/ERP), B (essencial e já iniciada), M (média).

| Capacidade | Referências | Técnica | Produto | Nível | Lacuna principal | Prior. |
|---|---|---|---|---|---|---|
| Núcleo multiempresa, acessos, papéis, governança e LGPD | Omie, Conta Azul, Bling (limitam multi-CNPJ por plano) | 5/6 | 3.5/6 | 2 Funcional | Sem visão consolidada por unidade; sem relatório de governança; homologação e revisão independente pendentes | M |
| CRM 360 (ficha, carteira, importação, duplicados, compartilhamento) | Conta Azul, Omie, Jobber; HubSpot/RD como referência de CRM | 5.5/6 | 4/6 | 2 Funcional | A4: financeiro (devido, atraso, pago, cobranças, notas) na ficha. Sem funil visual, metas, automação de marketing, relatórios de CRM | A |
| Canal do cliente (conversa, prazo, sentinela) | Doctoralia, Trinks, Jobber (portal) | 5/6 | 3/6 | 2 Funcional | Sem WhatsApp/e-mail real (provedor), sem app do cliente | M |
| Agenda e reserva (árbitro, reserva pública, disponibilidade) | Trinks, Doctoralia/Feegow, SimplesVet, Jobber | 5.5/6 | 3/6 | 2 Funcional | Sem lista de espera, sinal, recorrência, multi-serviço, pacotes; profundidade dos concorrentes não confirmada (G20) | A |
| Orçamento → ordem de serviço | Jobber, Auvo, sistemas de oficina, Bling/Tiny | 5/6 | 2.5/6 | 2 Funcional | Sem opcionais/aprovação do cliente por link, checklist, peças e mão de obra com custo | A |
| Catálogo e estoque | Bling, Tiny, Omie, Conta Azul | 4.5/6 | 2/6 | 2 Funcional | Sem mínimo/sugestão de compra, lote/validade, consumo por serviço, multi-local | A |
| Contas a receber (A1/A1b: parcelas, baixa, histórico, conferência) | Conta Azul, Omie, Nibo, Granatum | 5.5/6 | 3.5/6 | 2 Funcional | A4: caixa por período (forma, dia, estorno, taxa), previsão de 8 semanas, CSV, cliente na conta avulsa (com busca). Sem DRE, sem conciliação com extrato | B |
| Carteira do cliente (crédito, vale, sinal, pacote pré-pago; livro auditável, [modelo](MODELO_CARTEIRA.md)) | Sistemas de pet shop, clínica e estética com pacote e crédito; Conta Azul/Omie sem carteira | 4/6 | 3/6 | 2 Funcional | Implementada (agenda, venda pela cobrança, política de falta, filiais, reembolso, vencimento) e testada em banco descartável; faltam avisos automáticos e homologação. Fechamento (travas e repetição de impasse, compensação entre unidades, serviço no agendamento): implementado e testado (a repetição do impasse com teste de integração só no reembolso, no banco; no servidor, só teste unitário genérico; ver [modelo](MODELO_CARTEIRA.md)) na branch `carteira-fechamento`, integrado na main (commit 02ec2c4, PR #107) com CI verde; migrations da carteira (`20261211200000` e `20261212000000`) aplicadas no banco hospedado em 2026-12-12, cerca de 36 s após cada merge (origem e autoria não identificadas, [controle](CONTROLE_DE_IMPLANTACAO.md) §6); aplicação não implantada (Vercel em `89dcb5f`), não homologada, não liberada para uso real |
| Compras e contas a pagar (A5: necessidade, cotação, aprovação, pedido, recebimento, estoque, pagar, caixa) | Omie, Conta Azul, Bling, Odoo, Zoho Inventory | 5/6 | 3.5/6 | 2 Funcional | Ciclo completo no banco e no navegador com dados sintéticos; sem NF-e, sem envio ao fornecedor, sem extrato, sem lotes | B |
| Cobrança integrada (Pix, boleto, cartão) e reembolso/chargeback (A2) | Conta Azul/Omie (boleto/Pix integrados), Asaas | 5.5/6 | 2.5/6 | 2 Funcional | A3: tela de cobrança (gerar, cancelar, acompanhar, reembolso, contestação) exercida em navegador com o simulador; sem provedor real, sem lembretes/reenvio automático, sem link ao cliente, sem relatório próprio | B |
| Conciliação de repasses e pendências (A2) | Conta Azul (conciliação automática), Nibo, Omie | 4.5/6 | 2/6 | 2 Funcional | A3: resumo, pendências e resolução com justificativa na tela; sem conciliação bancária por extrato, sem filtros/período, sem exportação | B |
| Documento fiscal NFS-e/NF-e/NFC-e (A2) | Bling, Conta Azul, Omie, Tiny, SimplesVet | 4.5/6 | 2/6 | 2 Funcional | A3: pedir, acompanhar histórico e cancelar com motivo na tela, com emissor simulado; sem emissor real, sem certificado, sem impressão/envio da nota | B |
| Comissão e repasse por profissional | Trinks, SimplesVet, sistemas de oficina, Conta Azul (plano alto) | 0/6 | 0/6 | 0 Ausente | Ausente | A |
| Atendimento em campo (visita, check-in, desfecho, retorno) | Auvo, Jobber | 5/6 | 2.5/6 | 2 Funcional | Sem app móvel/offline, foto/assinatura, roteirização, despacho | A |
| Perfil público, captação e página de contato | Trinks, Doctoralia, Booksy/Fresha | 5/6 | 3/6 | 2 Funcional | Sem pagamento/sinal, avaliações, marketplace | M |
| Automações e avisos (e-mail, WhatsApp, lembretes, acompanhamento) | Trinks, Doctoralia, Jobber | 3.5/6 | 1/6 | 1 Fundação | Fila e consentimento prontos; envio desligado (sem provedor/domínio); sem construtor de regras | A |
| Relatórios e indicadores gerenciais | Conta Azul, Omie, Nibo, Granatum | 1.5/6 | 1.5/6 | 1 Fundação | Recebíveis (envelhecimento, inadimplência) e caixa com CSV; sem DRE, margem, comissão, relatórios de estoque/serviço, filtros salvos | A |
| Bortys Assistant (IA que executa com autorização) | iClinic (scribe), Jobber/Mindbody (IA) | 0/6 | 0/6 | 0 Ausente | Ausente; depende de funções de leitura/ação por módulo | A |
| API pública, webhooks e integrações | Omie, Bling, Conta Azul | 0.5/6 | 0/6 | 0 Ausente | Só webhooks de pagamento (entrada); sem API pública | M |
| Mobile e offline | Auvo, Jobber, SimplesVet, Trinks | 0/6 | 0.5/6 | 0 Ausente | Sem app; responsividade web não medida | A |
| Verticais: pet/vet, clínica, beleza, oficina, lavanderia | SimplesVet, Feegow, Trinks, oficinas, lavanderia | 1.5/6 | 0.5/6 | 1 Fundação | Só base genérica (ativo, acompanhamento, anexos); sem prontuário, vacinas, placa/veículo, etapas de peça | A/B |
| Exportação, cópia de segurança e direitos do titular | Poucos concorrentes documentam | 5/6 | 3/6 | 2 Funcional | Candidato a diferencial; falta revisão jurídica e homologação | M |

**Critério de conclusão por capacidade:** nível 2 = fluxo real exercido na interface por perfil autorizado, com teste de navegador, permissões, histórico e estados de erro. Nível 3 = o fluxo equivale ao do melhor concorrente documentado (comparação registrada). Nível 4 = vantagem demonstrável (ex.: pedido→cobrança→baixa→nota sem reconciliar à mão).

## 4. Núcleo adaptativo: onde está e onde falta profundidade

- **Já adaptam de verdade:** rótulo e papéis por segmento (carteira/equipe), módulos e direitos por empresa, catálogo de serviços e itens, agenda por recurso/unidade/horário, tipos de anexo, acompanhamento por modelo.
- **Adaptação ainda superficial (só nomes ou base genérica):** ativos tipados (veículo/placa, animal, equipamento), estados da OS por segmento, formulários por segmento, indicadores por segmento, experiência por porte (autônomo × rede).
- **Onde o vertical precisa de comportamento próprio** (sem duplicar infraestrutura): prontuário/vacina (saúde e vet), placa/quilometragem e peças (oficina), etapas por peça (lavanderia), comissão (beleza/saúde). Todos entram como **pacotes sobre o mesmo núcleo** (ativo tipado, anexo, modelo de etapa, recebível), nunca como ERP separado.

## 5. Fluxos integrados: o que existe

| Fluxo-alvo | Estado real |
|---|---|
| Lead → atendimento → orçamento → aprovação → OS → recebível | **Existe até o recebível** (pedido de contato → solicitação → orçamento → OS → recebível com parcelas), com telas; falta aprovação pelo cliente por link e contrato recorrente |
| Recebível → pagamento → liquidação → documento fiscal | **Só no banco** (A2, simulador). Sem tela; é o elo mais valioso já construído e ainda invisível ao usuário |
| Agenda → atendimento → cobrança | Agenda e cobrança existem separadas; falta gerar o recebível ao concluir o atendimento e o sinal na reserva |
| Necessidade → cotação → aprovação → pedido → recebimento → estoque → contas a pagar → caixa | **Existe (A5)**, com dados sintéticos. Falta o consumo por venda/serviço alimentar o estoque (F3-4 na [matriz de fechamento](MATRIZ_FECHAMENTO.md)) |
| Cliente → histórico unificado | Existe (linha do tempo, canal, visitas, ordens); falta incluir recebíveis e pagamentos na ficha |
| Pet / clínica (animal, vacina, prontuário) | Fundação genérica apenas |
| Equipes externas (despacho, materiais, custos, avaliação) | Visita e retorno existem; despacho, material e custo não |

## 6. Bortys Assistant

Ausente. Pré-requisito para executar com autorização: **funções de leitura e de ação por módulo, com permissão e trilha**, que a IA chame no lugar de criar caminho paralelo. Hoje há leitura/ação para clientes, agenda, orçamento/OS, recebíveis e, no banco, pagamentos. As primeiras ações candidatas (somente leitura e preparação, sem executar financeiro/fiscal): inadimplência com cobrança preparada, orçamentos sem retorno, horários vagos. Entra depois que cobrança e conciliação forem visíveis no produto.

## 7. Decisão do A3

Cruzamento: Blueprint/Roadmap, A1/A2, a matriz acima e as dependências. A maior distância entre técnica e produto está no **ciclo de dinheiro**: banco e processamento prontos, **zero tela** (cobrança 0,5/6; conciliação 0/6; fiscal 0/6). Concluir o que já foi iniciado e integrar módulos existentes (prioridades 1 e 2 da diretriz) aponta para fechar esse ciclo antes de abrir módulos novos.

**A3 = Ciclo de dinheiro como produto (simulado, sem provedor real).**
Escopo: (1) cobrança na tela do recebível: gerar Pix/boleto/cartão simulados, acompanhar tentativa, vencimento e reenvio; (2) visão de pagamentos, reembolso e contestação; (3) tela de pendências de conciliação e de repasses; (4) tela de documentos fiscais (emitir, acompanhar, rejeição com motivo, substituir, cancelar); (5) recebíveis e pagamentos na ficha 360 do cliente; (6) painel financeiro gerencial básico (a receber por período, recebido, atrasado, taxas, pendências), com PT/EN e responsivo; (7) simulador operável em ambiente de teste para exercer o fluxo inteiro.
**Aceite:** um usuário autorizado percorre, só pela interface e em teste de navegador, orçamento aprovado → recebível → cobrança → pagamento confirmado → (reembolso parcial) → repasse conciliado → nota emitida, com permissões por papel, isolamento entre empresas, histórico e estados de erro; indicadores batem com o banco. **Encerra** quando o aceite passa na CI; fica fora: provedor/emissor reais, conciliação por extrato, comissão.
**Depois (ordem proposta em 2026-12-09, reconciliada em 2026-12-09: A4 virou «financeiro na ficha e caixa» e A5 «compras e contas a pagar», ambos entregues; o restante segue na [matriz de fechamento](MATRIZ_FECHAMENTO.md)):** A4 contas a pagar + compras + estoque (fecha o fluxo de reposição); A5 comissão/repasse e pacotes; A6 relatórios gerenciais e DRE; em paralelo ao A5, pacotes verticais por demanda de piloto; Assistant (leitura e preparação) após A3/A6; mobile/offline com campo.

## 8. Dependências do responsável (sem elas o produto não chega a «liberado»)

Provedor de pagamento e emissor fiscal, certificado, política de taxas/prazos/cancelamento/reembolso, provedor de e-mail/WhatsApp, armazenamento privado de arquivos, revisão independente, homologação com operadores reais. O A3 não depende de nenhuma delas.
