<!-- Valores em reais omitidos de propósito (regra do repositório: sem valores comerciais em documentos); a estrutura foi mantida. Evidência original com valores: fora do repositório. -->
# 05 - Lacunas recorrentes e oportunidades de produto (INFERENCIA fundamentada em 01-04)

Cada lacuna cita os itens de 02-dores.md (#). Oportunidades sao hipoteses de produto para o Bortys; nenhuma foi validada com clientes.

| # | Lacuna que concorrentes nao resolvem | Evidencia | Oportunidade concreta |
|---|---|---|---|
| L1 | NF/NFS-e tratada como degrau de preco ou limite por plano | #18, #24, #23 | Emissao fiscal incluida em todos os planos com franquia clara e preco publico por nota excedente (custo de provedor [valor omitido] por nota, 03 secao 7). Painel de consumo e alerta antes do limite. |
| L2 | Pet shop com clinica: prontuario, agenda e PDV em sistemas diferentes; visita mista (consulta + banho + produto) cobrada em separado | #26, #27 | Comanda unica por atendimento (cliente+pet) que junta servico clinico, banho/tosa e venda, com um pagamento e dois documentos fiscais (NFS-e + NFC-e) emitidos automaticamente. Lote/validade de medicamentos e vacinas com alerta. |
| L3 | Cliente/ativo nao e modelado de forma generica: ERPs horizontais sem campos de OS, vertical rigido | #10 | Campos configuraveis e presets por atividade (pet, aparelho, veiculo, peca de roupa) sobre um nucleo unico - ja e a tese do Bortys; tornar o preset trocavel e importavel como diferencial de implantacao em dias. |
| L4 | Migracao: exigem planilha no formato do fornecedor, falham quando o sistema antigo nao exporta | #3 | Importador tolerante com mapeamento assistido de colunas, validacao previa com relatorio de erros, importacao incremental e "migracao feita por nos" como pacote opcional. Pet Shop Control promete 7 dias com planilha padrao; SimplesVet importa de outros softwares - o padrao ja existe, a tolerancia a planilha suja e o ponto de melhoria. |
| L5 | Suporte/implantacao: IA sem humano, treinamento em grupo, ajuda individual paga | #1, #19, #32, #9 | Onboarding humano curto incluido no plano base (checklist guiado + 1 sessao), IA de suporte com escalonamento garantido para humano e SLA publico. Custo de pessoal a precificar (fora do escopo). |
| L6 | Reajuste e reclassificacao de plano por faturamento na renovacao, mudancas unilaterais de limite | #14, #17, #25 | Preco por uso previsivel (unidades/usuarios/franquias), sem reclassificacao por faturamento; trava de reajuste documentada (ex.: indice anual + aviso de 60 dias) e exportacao de dados no cancelamento (Terapee ja oferece exportacao) |
| L7 | WhatsApp pago por mensagem ou so no plano alto | #24, #31 | Automacoes por evento (confirmacao, lembrete, pronto para retirada, vacina/revisao vencendo) usando mensagens de utilidade, que ficam gratis dentro da janela de 24h ou custam ~[valor omitido] fora dela (03 secao 7); franquia incluida e contador visivel. Evitar prometer "ilimitado": marketing custa [valor omitido] por mensagem. |
| L8 | Reconciliacao de cartao e credito/vale de cliente | #2 | Conciliacao por parcela com data de repasse (via API de conciliacao das adquirentes/Open Finance) e carteira de credito do cliente (vale, devolucao, sinal). Concorrente sugeriu "caderninho" (citacao curta da reclamacao #2). |
| L9 | Operar sem internet (balcao, oficina) | #8, #20 | Modo offline/contingencia no PDV/OS com sincronizacao (PWA), pelo menos para abrir OS, vender e emitir em contingencia. Produttivo ja oferece app offline para OS; ERPs de PME em geral nao. |
| L10 | Muitos sistemas: 3-5 contratos para um pet shop/oficina | 04 | Posicionar como "substitui agenda + OS + PDV + fiscal + WhatsApp + caixa" com economia comparavel de [valor omitido]/mes em soma de contas (04) e cadastro unico. |
| L11 | Degraus de usuarios/permissoes: usuario limitado por plano (Conta Azul 1-15; Wust 3-10) ou cobrado por profissional (clinicas) | #15, 03 | Usuarios internos incluidos em faixas largas e perfis de permissao por funcao (balconista, tecnico, veterinario, caixa) desde o plano base; cobrar por unidade/filial, nao por pessoa. |
| L12 | IA: oferecida como diferencial isolado (Mecanica Facil diagnostico, OficinaTop IA, Gendo pacotes, ZenClinic agendamento) mas sem ligacao com o dado do negocio | 01 | IA ancorada no historico do proprio cliente (pet, aparelho, placa): resumo de historico, sugestao de orcamento por OS anterior, mensagem de retorno. Franquia de IA com pacote pago (padrao Gendo: pacotes de conversas) para proteger margem. |

## O que integrar em vez de construir (C do escopo)
| Capacidade | Recomendacao | Motivo/evidencia |
|---|---|---|
| Emissao fiscal (NF-e, NFC-e, NFS-e) | Integrar provedor (Focus NFe, NFE.io, eNotas) | Provedores cobram [valor omitido]/mes por volume (03 secao 7); construir exige manter regras por municipio. NFE.io e eNotas aparecem em reclamacoes de suporte (so titulos) - exige SLA e redundancia de provedor |
| Mensageria WhatsApp | API oficial via provedor BSP | tarifas Meta repassadas; Pipedrive ainda em beta com WhatsApp |
| Pagamentos/cobranca (Pix, boleto) | Integrar Asaas/Stone/bancos | Conta Azul cobra a partir de [valor omitido] por cobranca; ZenClinic usa Asaas |
| BI | Embutir dashboards nativos basicos + conector para Power BI (Pro [valor omitido]/usuario) | publico PME raramente compra Power BI; oferecer exportacao/API |
| CRM de vendas B2B (HubSpot, Pipedrive, RD, Zoho, Salesforce) | Nao construir pipeline B2B completo; oferecer webhooks/API e integracao nativa com RD Station/Pipedrive | Clinica nas Nuvens ja lista integracoes RD/Pipedrive como extra; o publico-alvo do Bortys precisa de relacionamento com cliente final (pos-venda, recompra), nao de funil enterprise |
| Slack/Jira/MuleSoft | Fora de escopo; usar webhooks | Mulesoft inicia em US$ 2.000/mes (irrelevante para PME); Slack/Jira sao ferramentas internas de equipe de TI |
| Contabilidade | Exportacao para contador e conexao (Conta Azul tem "conexao com contador"; Omie parceiro contador gratis) | diferencial de aquisicao via contadores |
| ERP pesado (SAP B1, NetSuite, Dynamics, TOTVS) | Nao competir; so integracao de exportacao | custos de implantacao tipica US$ 10 mil-100 mil (AIMultiple) e foco em medio/grande |

## Riscos e pontos de atencao (INFERENCIA)
1. Evidencia em pet/vet e fraca (precos nao publicados): validar com 10-15 entrevistas e propostas de concorrentes por "cliente misterioso".
2. Varios precos vem de comparadores, nao dos sites; reconfirmar antes de divulgar qualquer comparacao publica (risco juridico de publicidade comparativa).
3. Reclame Aqui e Reddit nao puderam ser mineradas em profundidade nesta sessao; reabrir com acesso direto.
4. "Sem subprecificar": a hipotese H1-H3 (03 secao 9) deve ser checada contra custo variavel real (NF, WhatsApp, IA, suporte humano) antes de qualquer decisao comercial. Decisao de preco e do dono do produto.
