# ADR-0014 — Solo: modalidades comerciais e medição de uso

Data: 2026-12-15. Estado: decidido pela proprietária; implementado em PR, **não** integrado, **não** aplicado ao banco hospedado.

## Decisão
1. PactFlow deixa de existir como produto, banco, identidade ou assinatura. Tudo é Bortys. **Pacto e Link de Pacto também não são mais nomenclatura do produto** (decisão de 2026-12-15, 21:03): o conceito transversal é **Fechamento** e o link externo inicial é o **Link de Aceite**. Fechamento é o processo que transforma uma oportunidade comercial em operação efetivada; seus conceitos ficam separados e não obrigatoriamente lineares: Proposta, Aceite, Formalização, Pagamento, Efetivação e Conclusão. Não há entidade monolítica. Detalhe e matriz: `docs/FECHAMENTO.md`.
2. Hierarquia: Bortys → Solo → modalidades Individual, Essencial e Operacional. Modalidades são comerciais, não produtos nem sistemas separados.
3. O motor de direitos existente é reaproveitado (módulos, vigências, limites, features). Só o que faltava foi criado: catálogo de modalidades, medição de uso, franquias, pacotes, complementos.
4. Nenhum valor comercial entra no repositório; entra pela plataforma, com motivo e auditoria.

## Consequências
- Trocar de modalidade nunca apaga dado; downgrade que não cabe na ocupação é recusado inteiro.
- Sem excedente automático: só com autorização por empresa e teto.
- Reversão: `supabase/rollbacks/20261215120000_solo_modalities.down.sql` (manual, só com autorização).
- Fechamento e Link de Aceite: trilha 2, sobre orçamento, ordem de serviço, anexos e recebíveis já existentes.
- Auditoria do PR #116 (2026-12-15): nenhuma ocorrência de PactFlow/Pacto em código, SQL, testes, contratos ou workflows (0 em 0); apenas as menções de documentação, agora corrigidas. A estrutura do Solo não foi reaberta.
