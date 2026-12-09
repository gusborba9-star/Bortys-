# A2 — Paridade competitiva: pagamentos, conciliação e fiscal

Pesquisa objetiva e limitada (2026-12-08), em documentação oficial e páginas de produto. Evidência: Asaas (webhooks e eventos de cobrança), Mercado Pago (webhooks, assinatura `x-signature`, chargebacks), NFE.io e portal nacional da NFS-e (eventos fiscais), Conta Azul (conciliação, baixa automática, cobrança). Focus NFe, PlugNotas/TecnoSpeed, Nuvem Fiscal, Omie, Nibo, Granatum e Bling não foram lidos a fundo: ficam como pesquisa de acompanhamento antes da escolha do provedor (decisão comercial pendente). Nada aqui é integração real.

## 1. O que a pesquisa mostrou (fatos que moldam a arquitetura)

- **Entrega "ao menos uma vez".** Asaas e Mercado Pago repetem eventos; a recomendação é deduplicar pelo identificador do evento e responder 2xx depressa, processando depois. Eventos ficam disponíveis por tempo limitado (Asaas: 14 dias), então perder a fila é perder dinheiro: a caixa de entrada precisa persistir antes de qualquer lógica.
- **Ordem não garantida.** Asaas tem modo sequencial e não sequencial; o integrador deve tolerar eventos fora de ordem.
- **Confirmado não é recebido.** No cartão o Asaas separa "confirmada" de "recebida" (saldo disponível dias depois); no Pix as duas coincidem. Logo, aprovação e liquidação são estados diferentes.
- **Autenticidade.** Mercado Pago assina o evento (HMAC, cabeçalho `x-signature` + `x-request-id`); Asaas usa token no cabeçalho. O adaptador precisa verificar antes de gravar.
- **Chargeback e reclamação** chegam como tópicos próprios; reembolso pode ser parcial.
- **Fiscal.** No padrão nacional da NFS-e o cancelamento é um evento fiscal autônomo, com XML próprio; prefeituras fora do padrão nacional não têm esse evento. NF-e tem eventos (cancelamento, carta de correção) e a Reforma Tributária adiciona eventos novos. Cancelamento é assíncrono. Emissão e consulta são por webhook e/ou consulta.
- **Conciliação (Conta Azul).** Importa extrato, casa lançamentos automaticamente, dá baixa e deixa o restante como pendente manual; funciona em lote.

## 2. Matriz de paridade

Classe: **A** essencial · **B** diferencial · **C** especialização · **D** dispensável ou dependente de provedor.
Estado: o que existe hoje (A1) × o que o A2 entrega agora (estrutura + simulador, nada com provedor real).

| Capacidade | Quem oferece (profundidade) | Bortys antes do A2 | Lacuna | Cl. | Solução e critério de aceitação (A2) |
|---|---|---|---|---|---|
| Contas a receber, parcelas, baixa parcial/total, estorno | ERPs (todos); profundidade alta | Completo (A1b) | — | A | Já entregue |
| Cobrança por Pix, boleto, cartão, link | Asaas, Mercado Pago, Conta Azul | Só baixa manual | Sem tentativa de pagamento | A | Tentativa ligada à parcela, uma por vez ativa por parcela e método; criada por adaptador; aceite: duas ativas para a mesma parcela e método recusadas |
| Webhook seguro, idempotente | Asaas, Mercado Pago | Inexistente | Caixa de entrada, dedupe, retentativa | A | Caixa persistente com chave (conta, id do evento); repetição vira no-op; aceite: mesmo evento 10 vezes em paralelo = 1 efeito |
| Eventos fora de ordem | Asaas (modo não sequencial) | Inexistente | Ordem por posto do estado | A | Estado só avança; evento atrasado é gravado como `stale` e não altera nada |
| Baixa automática ao pagar | Conta Azul, Asaas | Manual | Baixa de origem externa | A | Confirmação gera baixa `external` com a taxa; aceite: valor, taxa e razão conferem |
| Pagamento aprovado ≠ liquidado | Asaas (confirmada × recebida) | Inexistente | Dois estados e lote de repasse | A | `confirmed` baixa o recebível; `settled` só por lote de repasse conciliado; aceite: caixa líquido só conta repasse |
| Taxas e valor líquido | Asaas, Mercado Pago | Campo `fee_cents` sem uso | Taxa por tentativa e por repasse | A | Tentativa guarda bruto, taxa e líquido; relatório de repasse |
| Reembolso parcial/total | Asaas, Mercado Pago | Estorno manual só | Estorno vindo do provedor | A | Reembolso do provedor cria reversão parcial ou total; soma de reembolsos nunca passa do valor pago |
| Chargeback / disputa | Mercado Pago, Asaas | Inexistente | Disputa com estados | A | Aberta não mexe no caixa; perdida estorna; ganha encerra; aceite: perda estorna uma vez só |
| Conciliação repasse × tentativas × baixas × razão | Conta Azul (extrato), Asaas | Só conferência interna | Divergência vira pendência | A | Repasse casa por tentativa; sobra, falta e diferença de valor viram pendência, nunca ajuste silencioso |
| Retentativa e fila morta | Asaas (interrompe fila) | Inexistente | Backoff e visibilidade | A | Falha agenda nova tentativa com espera crescente; esgotou = fila morta visível |
| Isolamento por empresa, trilha | (diferencial de plataforma) | Já existe | — | A | Tudo por empresa e unidade, com histórico append-only |
| Assinaturas e recorrência, Pix Automático | Asaas, Mercado Pago | Inexistente | Contrato e ciclo | C | Roadmap (depende de provedor e política comercial) |
| Split e subcontas | Asaas, Mercado Pago | Inexistente | Marketplace | D | Roadmap; depende de provedor e regra comercial |
| Antecipação de recebíveis | Asaas, Mercado Pago | Inexistente | Crédito | D | Fora; dependente de provedor |
| Documento fiscal ligado à operação | Focus NFe, NFE.io, Conta Azul | Inexistente | Ciclo fiscal | A | Documento ligado ao recebível ou à origem; estados: rascunho → fila → processando → autorizado/rejeitado → cancelamento solicitado → cancelado/substituído; contingência |
| Eventos fiscais (cancelamento, substituição) | NFE.io, portal nacional | Inexistente | Histórico de eventos | A | Evento fiscal é registro próprio, append-only; cancelamento só de documento autorizado |
| XML/DANFE e consulta | todos | Inexistente | Referência ao arquivo | A | Guarda referência (anexos) e chave de acesso, não conteúdo em linha |
| Emissão real, certificado, municípios | Focus, Nuvem Fiscal, NFE.io | — | Depende de provedor e certificado | D | Pendência do responsável; adaptador simulado |
| Financeiro ↔ CRM ↔ orçamento ↔ ordem ↔ assistente | (nenhum concorrente nativo) | Já ligado (recebível por orçamento, ordem e cliente) | Assistente executar cobrança | B | Roadmap: o assistente consulta pendências e age com permissão |

## 3. Princípios de arquitetura (vinculantes para o A2)

1. **Seis coisas separadas:** recebível/parcela → tentativa de pagamento → evento externo (caixa de entrada) → baixa → repasse (liquidação) → documento fiscal. Nenhuma tabela faz dois papéis.
2. **Adaptador por contrato** (TypeScript, sem acoplar ao banco): criar cobrança, consultar, cancelar, reembolsar, verificar assinatura, normalizar evento. O banco só conhece o **evento normalizado**, nunca o formato de um provedor.
3. **Caixa de entrada primeiro:** o endpoint verifica a assinatura, grava o evento e responde; o processamento é separado, repetível e idempotente.
4. **Estado só avança** (posto por estado); o que chega atrasado é guardado e ignorado, com motivo.
5. **Sem credencial no banco.** Conta do provedor guarda só referência e impressão do segredo; modo `live` é recusado pela estrutura até haver autorização.
6. **Dinheiro nunca por "ajuste silencioso":** diferença vira pendência de conciliação.

## 4. Estado da entrega (2026-12-09)

| Item | Especificado | Implementado | Testado | Integrado a provedor real | Em produção |
|---|---|---|---|---|---|
| Contas, tentativas, caixa de eventos, baixa, reembolso, chargeback, liquidação, conciliação | sim | sim (banco) | sim | não | não |
| Ciclo fiscal (estados, eventos, rejeição, substituição, cancelamento) | sim | sim (banco) | sim | não | não |
| Adaptadores TS, simulador, rota de aviso, rota do trabalhador | sim | sim | sim | não (só simulador) | não |
| Tela de cobrança Pix/boleto, conciliação e lista de notas (A3, só simulador) | sim | sim | sim | não | não |
| Antecipação, split, assinaturas recorrentes (D/C) | registrado | não | não | não | não |

Pendências do responsável: provedor de pagamento, provedor fiscal, credenciais, certificado, política de taxas e prazos, agendamento do trabalhador (`PAYMENTS_PROCESSING=on` e `PAYMENTS_SIMULATOR_SECRET` só em ambiente de teste).
