# Regras estruturais antes de congelar o Core (Roadmap §22-A)

**Modelo** = executável e testado em `supabase/migrations`. **Especificado** = definido aqui, sem código. Valores (percentuais, prazos, tarifas) são configuração de cada empresa ou decisão do responsável do produto; nenhum é fixado.

## 1. Agenda
- **Modelo:** recurso por unidade; intervalos antes e depois; sem sobreposição; reserva provisória de até 24 h; estados em [`state-machines.json`](../../contracts/state-machines.json).
- **Especificado:** capacidade maior que um = vários recursos ou vagas numeradas. Serviço que exige profissional e sala reserva todos na mesma transação, em ordem fixa de recurso para evitar impasse. Lista de espera ordenada por prioridade configurada e depois chegada. Vaga liberada é oferecida a uma pessoa por vez, com prazo; aceite revalida a disponibilidade; recusa ou vencimento passa à próxima. Antecedência mínima, janela máxima, horário de funcionamento e exceções são avaliados no servidor.

## 2. Sinal, pré-pagamento, cancelamento, falta e reembolso (especificado)
- Política versionada por empresa: quando exigir, valor ou percentual, prazo para cancelar, efeito da falta.
- A reserva guarda a versão aceita, com data, canal e evidência. Mudança de política não altera reservas existentes.
- Sinal: `solicitado → pago → aplicado | devolvido | retido | expirado`.
- Reembolso: `pedido → aprovado | recusado → enviado ao provedor → confirmado | falhou`. Só “confirmado” permite afirmar que foi devolvido. Quem pede não aprova acima do limite configurado.
- Retenção e arrependimento dependem de regras de consumo: validar com advogado.

## 3. Venda de balcão e caixa (especificado)
- Venda com itens; várias formas de pagamento cuja soma fecha o total; troco só em dinheiro.
- Venda: `aberta → paga → cancelada | estornada`. Estorno gera lançamentos e movimentos inversos, nunca apaga.
- Caixa: `aberto → em conferência → fechado`. Fechamento registra contado, esperado, diferença e responsável; caixa fechado não reabre.
- Conciliação: referência do provedor × lançamento; divergência entra em fila.

## 4. Livro financeiro e fronteiras
- **Modelo:** centavos, somente inclusão, origem única, estorno espelhado. A referência de pagamento não troca de provedor, identificação nem lançamento ligado.
- **Modelo:** a origem é única por unidade, no lançamento e na referência de pagamento: uma unidade não ocupa nem descobre a origem de outra. As origens das operações pós-encerramento só as próprias funções gravam.
- **Modelo:** o recebimento de ordem (`work_order`) é uma entrada de ordem concluída da unidade e, havendo orçamento, pelo valor e moeda aprovados. Sinal e parcela usam outra origem (Onda 3).
- **Modelo:** contestação ganha (`dispute_won`) exige permissão de estorno e devolve, uma vez e pelo mesmo valor, um recebimento contestado da unidade.
- **Modelo:** o saldo de estoque muda somente junto da gravação do movimento.
- Cobre contas e caixa operacionais. **Fora:** escrituração, apuração de tributos, emissão fiscal e folha; entram por integração.

## 5. Importação e migração (especificado)
`enviado → mapeado → validado → prévia aprovada → aplicando → aplicado | falhou → revertido`
- Prévia mostra criações, atualizações, rejeições e possíveis duplicados; nada é gravado antes da aprovação.
- Deduplicação por chaves configuradas; fusão nunca é automática quando houver dúvida.
- Aplicação em lotes idempotentes, marcando a origem de cada registro.
- Reversão desfaz só o que o lote criou e que não foi alterado depois; o restante é listado.
- Arquivo tratado como dado hostil: limite de tamanho, tipo verificado e neutralização de fórmulas ao exportar.

## 6. Busca global (especificado)
- Executa com a identidade do usuário: as mesmas políticas de empresa, unidade e permissão; contagens e sugestões também.
- Índice não guarda classe sensível; remover ou revogar reflete no índice.
- Ordenação: correspondência exata, vínculo com a unidade atual, recência.
- Termos de busca com dado pessoal não vão para logs.

## 7. Formulários, documentos, contratos e aceites (especificado)
- Modelo versionado e publicado é imutável; resposta aponta para a versão.
- Documento: `rascunho → publicado → enviado → aceito | recusado | expirado | substituído`.
- Evidência do aceite: identidade ou link usado, versão, resumo criptográfico do conteúdo, data, IP e canal.
- Link seguro: segredo aleatório de pelo menos 128 bits, guardado só como resumo; validade; escopo de um registro; uso único para ações; revogável; limite de tentativas.
- O aceite eletrônico não equivale automaticamente a assinatura qualificada.

## 8. Casos de aceitação e exceções
Cada caso vira teste na onda que implementar a regra. **✔** = já coberto no modelo.

| Área | Caso | Resultado exigido |
|---|---|---|
| Agenda | dois pedidos simultâneos para o mesmo horário ✔ | só um vence |
| Agenda | reserva provisória vencida ✔ | libera o horário |
| Lista de espera | aceite depois do prazo ou de a vaga sumir | recusa e informa; oferta segue |
| Sinal | pagamento confirmado após a reserva expirar | não reserva sozinho; devolve ou remarca com aceite |
| Cancelamento | política mudou depois da reserva | vale a versão aceita |
| Reembolso | provedor falha ou repete a confirmação | não marca devolvido sem confirmação; sem dupla devolução |
| Caixa | soma das formas diferente do total | venda não fecha |
| Caixa | estorno com caixa já fechado | lança no caixa aberto, referenciando a venda |
| Livro | mesmo fato duas vezes ou estorno repetido ✔ | recusa |
| Contrato | duas criações disputando a última vaga ✔ | só uma vence |
| Contrato | convite pendente ou acesso suspenso para liberar vaga ✔ | continua ocupando |
| Unidade | início de operação nova em encerramento, ou escrita genérica depois de encerrada ✔ | recusada; histórico legível |
| Unidade | repetição de operação financeira após o encerramento ✔ | mesmo resultado, sem novo efeito |
| Contrato | redução abaixo da ocupação ✔ | recusada; nada é apagado |
| Empresa legal | usar cliente de outra empresa legal ✔ | invisível e sem ligação possível |
| Importação | arquivo repetido ou interrompido | não duplica; retoma ou reverte |
| Importação | registro alterado depois do lote | não é revertido; aparece na lista |
| Busca | permissão revogada | resultado some na consulta seguinte |
| Aceite | link vencido, usado, revogado ou adivinhado | mesma resposta genérica; tentativas limitadas |
| Documento | texto muda depois de enviado | nova versão; a anterior é substituída, não editada |
