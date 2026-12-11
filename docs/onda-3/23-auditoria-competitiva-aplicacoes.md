# 23 — Auditoria competitiva (2026-12-11): evidência, cruzamento com o código e aplicações

Pesquisa bruta em `docs/pesquisa-competitiva/2026-12-11/` (concorrentes, dores, preços, sistemas combinados, lacunas, fontes). Este documento é a **decisão**: cada lacuna é confrontada com o que o Bortys já tem (código e matriz de capacidades) antes de virar trabalho. Complementa o doc 22 e a matriz `docs/MATRIZ_CAPACIDADES.md`; não os substitui.

## 1. Limites da evidência (leia antes de usar qualquer número)

- A maioria das páginas do Reclame Aqui não abriu; só poucas reclamações foram lidas. As demais entram como **indício pelo título**, e estão marcadas assim na pesquisa. Reddit, Google Play, App Store e G2 **não renderam evidência**.
- Preços de vários concorrentes vêm de comparadores, não do fornecedor, e há divergência entre fontes (Omie [valor omitido] × [valor omitido]; Bling [valor omitido] × [valor omitido]). Não publicar comparação de preço antes de reconfirmar no fornecedor (risco de publicidade comparativa).
- Em pet/vet, clínicas e lavanderias muitos preços não são públicos. TOTVS e Sankhya só sob consulta; SAP, NetSuite e Dynamics só em dólar, via terceiro.
- "Quantos sistemas uma empresa combina" **não tem pesquisa publicada**; a estimativa de 3 a 5 ferramentas é inferência, apoiada em arquiteturas descritas pelos próprios fornecedores.
- A auditoria **não está concluída**: faltam entrevistas, propostas por cliente misterioso e leitura direta do Reclame Aqui. Ela continua como frente contínua (§5).

## 2. Cruzamento lacuna × código (nada é "inexistente" sem verificar)

| # | Dor recorrente (pesquisa) | O que o Bortys já tem (verificado) | Veredito | Decisão |
|---|---|---|---|---|
| L1 | Nota fiscal como degrau de preço ou limite por plano | Documento fiscal por recebível com `nfse`/`nfe`/`nfce` (um vivo por tipo), cancelamento com motivo, emissor **simulado**; emissor real é externo (matriz A2) | Parcial | Integrar provedor fiscal (não construir regras municipais). Preço/franquia por nota é **sua** decisão; falta painel de consumo |
| L2 | Pet com clínica: visita mista (consulta + banho + produto) cobrada em sistemas separados | Orçamento com serviço e produto → recebível único; materiais por ordem com baixa e custo; NFS-e e NFC-e podem coexistir no mesmo recebível. **Sem** prontuário e **sem** lote/validade | Parcial | Comanda única já é possível; falta provar de ponta a ponta no navegador (pet shop) e a especialização de lote/validade |
| L3 | Cliente/ativo genérico, campos de OS | Campos configuráveis versionados, presets por atividade, registro de entidades (Etapa 3) | **À frente** | Manter; é a tese. Falta importar/exportar preset |
| L4 | Migração exige planilha no formato do fornecedor | Importação com mapeamento sugerido por título e conteúdo, prévia, desfazer inteira, sem duplicar, completa só vazios (DIFERENCIAIS 9-11, 26) | **À frente** em segurança; **atrás** em formato | F3-1: ler `.xlsx` e planilha suja; "migração feita por nós" é pacote comercial |
| L5 | Suporte e implantação: IA sem humano, treino pago | Acesso de suporte com consentimento da proprietária; checklist de implantação do preset | Parcial | Decisão comercial (onboarding humano no plano) e SLA: sua |
| L6 | Reajuste por faturamento, limites mudados sem aviso | Exportação completa da empresa; direitos por empresa com validade e motivo | Parcial | Política de reajuste e preço por uso: **sua** decisão; o produto já suporta a trava e a exportação |
| L7 | WhatsApp pago por mensagem ou só em plano alto | Canal, consentimento e fila prontos; **envio desligado** (sem provedor) | Parcial | Integrar API oficial via provedor; franquia incluída + contador visível. Marketing custa ~[valor omitido] por mensagem, utilidade ~[valor omitido] (fonte secundária) |
| L8 | Vale/crédito do cliente e conciliação por parcela | Conciliação de repasses (A2), recebíveis em parcelas, caixa por forma. **Sem** carteira de crédito/vale/sinal; **sem** extrato OFX (F3-2) | **Atrás** | Construir carteira de crédito do cliente; extrato OFX/CSV |
| L9 | Operar sem internet | Nenhum modo offline (matriz: 0/6) | **Atrás** | Etapa própria (PWA para abrir OS e vender), não agora |
| L10 | 3 a 5 sistemas por empresa | Núcleo único: cadastro, agenda, ordem, estoque, compras, financeiro, permissões | **À frente** em integração | Posicionamento: provar com a jornada ponta a ponta; custo agregado é inferência |
| L11 | Usuários limitados por plano ou cobrados por profissional | Perfis de permissão por função e por unidade desde o início | **À frente** | Preço por unidade, não por pessoa: **sua** decisão |
| L12 | IA como recurso isolado, sem ligação com o dado | Nenhuma IA; base de funções com permissão e trilha existe (pré-requisito do Assistant) | Ausente | Depois das funções de leitura e ação por módulo; franquia de IA já decidida (100/500/1.700/3.400) |

## 3. Onde estamos à frente, atrás e igual

- **À frente (evidência no código e na pesquisa):** campos e presets configuráveis; importação segura e reversível; permissões finas por unidade; núcleo único em vez de 3 a 5 contratos; isolamento e auditoria por padrão.
- **Igual ou parcial:** fiscal (simulado, falta provedor), financeiro (a receber e a pagar, caixa), compras e estoque, canal do cliente (sem envio real).
- **Atrás:** carteira de crédito/vale, lote e validade, extrato bancário, offline, WhatsApp real, IA, prontuário.

## 4. Aplicações concretas (ordem proposta; cada uma é uma entrega pequena com migration, testes e implantação própria)

1. **Carteira do cliente (vale, devolução, sinal)** — dor documentada de concorrente (GestãoClick) e lacuna nossa; atravessa vendas, recebíveis, caixa e CRM. Aceite: crédito gerado por devolução ou sinal, abatido em venda ou ordem, com estorno, razão imutável e isolamento por empresa.
2. **Lote e validade** (especialização de estoque) — dor nº 26 do segmento pet/vet e requisito de farmácia/alimentos; já provada a ligação ao núcleo (coexistência com BOM). Aceite: lote no recebimento, consumo por validade, alerta de vencimento, rastreio e evento.
3. **Jornada pet "visita mista" de ponta a ponta no navegador** — consulta + banho + produto num pagamento, NFS-e + NFC-e simuladas. Sem construção nova: é prova e correção.
4. **Importação `.xlsx` e planilha suja** (F3-1) e **extrato OFX/CSV** (F3-2) — fecham L4 e L8.
5. **Painel de consumo de franquias** (notas fiscais, mensagens, IA) — pré-condição para qualquer precificação por franquia; não define preço.
6. **Integrações (externas):** emissor fiscal, WhatsApp oficial, cobrança Pix/boleto. Dependem de provedor e credenciais; o produto já tem o contrato.
7. **Offline e Assistant:** etapas próprias, depois das anteriores.

Nada acima duplica módulo existente: 3 e 5 reaproveitam fiscal, recebíveis e fila; 1 estende recebíveis e caixa; 2 usa o registro de entidades e o estoque.

## 5. Continuidade da auditoria (frente estratégica, sem prazo de fim até fechar as lacunas)

Pendentes, em ordem: (a) leitura direta de Reclame Aqui, Reddit e lojas de aplicativos com acesso que abra; (b) 10 a 15 entrevistas e propostas por "cliente misterioso" em pet/vet, assistência e oficina; (c) lavanderia e farmácia/supermercado; (d) reconfirmar preços direto no fornecedor; (e) cruzar custo variável real (nota, mensagem, IA, suporte) antes de qualquer faixa de preço.

## 6. Preço (hipótese, decisão do responsável)

A estrutura do benchmark (planos, limites e cobranças à parte) está em `docs/pesquisa-competitiva/2026-12-11/03-precos.md`. Valores não são registrados no repositório (regra de `tools/secret_scan.py`); ficam no arquivo privado de valores comerciais. O que a evidência mostra sem números: NF e WhatsApp são o degrau mais criticado; ERPs cobram por faturamento e usuários; clínicas cobram por profissional; o Bortys, por unidade, evita as duas armadilhas. Valores, franquias e reajuste continuam decisões do responsável, ainda não confrontadas com o custo variável real.
