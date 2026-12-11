<!-- Valores em reais omitidos de propósito (regra do repositório: sem valores comerciais em documentos); a estrutura foi mantida. Evidência original com valores: fora do repositório. -->
# 04 - Quantos sistemas um negocio de servico combina? (F) - consulta 2026-12-11

AVISO: NAO encontrei pesquisa/levantamento quantitativo publicado (nem Sebrae, o PDF do Sebrae-PE nao foi lido) dizendo "pet shops usam N sistemas". Os numeros abaixo sao INFERENCIAS minhas, construidas a partir de arquiteturas que os proprios fornecedores descrevem e dos pacotes publicados. Tratar como hipotese a validar em entrevistas.

## Evidencias de composicao
1. Omie descreve para clinica veterinaria: ERP (financeiro/estoque/fiscal) + PDV de recepcao + OS em kanban + software parceiro de prontuario/agenda conectado via Omie.Store + Conta PJ para boletos/conciliacao. Fonte: https://www.omie.com.br/blog/erp-para-clinicas-veterinarias-gestao-de-agenda-e-caixa/index.md (vies de fornecedor, mas e a propria arquitetura que ele recomenda: 4-5 pecas).
2. SocialHub (CRM de WhatsApp) descreve uso de CRM de WhatsApp + chatbot + API oficial + e-mail marketing e "API aberta para conectar com software de clinicas e ERPs" - ou seja, WhatsApp/CRM como camada separada do sistema de gestao. Fonte: https://www.socialhub.pro/blog/whatsapp-veterinaria-pet-shop-automacao-fidelizacao-tutores/ (marketing, numeros nao verificaveis).
3. Pacotes verticais de oficina ja agregam OS + NF + agenda, mas catalogo de pecas (Fraga, PartsLink24) e cobranca (Pix/boleto) entram como integracoes ou so em plano alto (Ultracar, Oficina Integrada). Fonte: hackceleration oficina.
4. Saloes/servicos: agenda online + NF e WhatsApp pagos a parte (Trinks, Avec) significa, na pratica, agenda + emissor fiscal + mensageria. Fonte: hackceleration salao.
5. Clinicas: sistema de prontuario/agenda (iClinic, Feegow) separado do ERP financeiro; telemedicina, WhatsApp e integracoes de CRM (RD/Pipedrive) como extras (Clinica nas Nuvens).
6. Plataformas fiscais como servico separado existem e sao compradas por ERPs/lojas: Focus NFe, NFE.io, eNotas ([valor omitido]/mes conforme volume) - a emissao e uma "camada" fiscal comprada a parte quando o ERP nao emite.

## Estimativa por perfil (INFERENCIA)
Camadas consideradas: (1) sistema principal (ERP/OS/prontuario/PDV), (2) agenda/booking online, (3) CRM/relacionamento, (4) WhatsApp/mensageria, (5) fiscal/NF, (6) financeiro/bancario (conta PJ, cobranca, conciliacao), (7) contabilidade/portal do contador. Obs.: muitos produtos agrupam 1+2+5 (ex.: OficinaTop, Pet Shop Control, Ultracar); a contagem e de sistemas distintos efetivamente assinados ou usados.

| Perfil | Minimo realista | Tipico | Maximo plausivel | Composicao tipica (hipotese) |
|---|---|---|---|---|
| Pet shop com clinica veterinaria | 2 | 4-5 | 6-7 | sistema vet/pet (prontuario+PDV+agenda de banho e tosa) + emissor fiscal ou modulo NFC-e + WhatsApp comum/Business + conta PJ/maquininha + planilha/portal do contador; extras: CRM de recompra (SocialHub-like), e-commerce/delivery |
| Assistencia tecnica | 2 | 3-5 | 5-6 | sistema de OS + emissor fiscal (NFS-e/NF-e) + WhatsApp + conta PJ/cobranca + planilha de pecas/garantia; extras: catalogo/consulta de pecas, marketplace |
| Oficina mecanica | 2 | 3-5 | 5-6 | sistema de oficina com OS e NF + catalogo de pecas (Fraga/PartsLink) + WhatsApp + financeiro/banco + agenda; extras: consulta de placa |
Faixa agregada: 3 a 5 ferramentas distintas e o cenario mais provavel; 1 sistema unico cobre tudo apenas em planos de topo de poucos verticais.

## Custo agregado ilustrativo (INFERENCIA numerica; usa precos publicados)
Pet shop com clinica (tipico): sistema vet ([valor omitido] ex.: UpGestao/SimplesVet) + emissor fiscal separado se necessario ([valor omitido]) + CRM/WhatsApp (RD CRM Basic [valor omitido] por usuario; ou provedor de API: tarifas Meta mensais) + conta PJ (gratuita em ERPs) = aproximadamente [valor omitido]/mes, sem contar tempo de duplicar cadastros. Oficina/assistencia: sistema com NF ([valor omitido]) + WhatsApp + cobranca = [valor omitido]/mes. Referencia para posicionar o Bortys (ver 03, secao 9).

## O que isso implica (INFERENCIA)
- O valor percebido do Bortys esta em substituir 3-5 contratos por um, com cadastro unico de cliente/pet/aparelho/veiculo e automacao entre eles - mas a compra e justificada so se NF e WhatsApp estiverem incluidos de forma previsivel.
- Integrar em vez de construir (ver 05): emissao fiscal via provedor, conta/cobranca via bancos, mensageria via API oficial, BI via embed (Power BI/Metabase).
