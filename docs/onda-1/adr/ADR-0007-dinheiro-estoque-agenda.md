# ADR-0007 — Invariantes de dinheiro, estoque e agenda

- **Data:** 2026-11-29
- **Estado:** aceito; implementado no modelo de referência

| Tema | Regra garantida pelo banco |
|---|---|
| Dinheiro | Inteiro em centavos, com moeda. Livro somente de inclusão. Correção é estorno espelhado, uma única vez, com permissão própria. |
| Origem | Cada lançamento e movimento tem origem única: o mesmo fato não entra duas vezes. |
| Estoque | Saldo só muda por movimento; nunca fica negativo; sinal coerente com o motivo. |
| Orçamento | Total calculado pelas linhas; conteúdo congelado ao sair do rascunho; aprovação com permissão própria e dentro da validade. |
| Agenda | Sem sobreposição por recurso, considerando intervalos antes e depois; reserva provisória expira em no máximo 24 h. |
| Execução | Ordem a partir de orçamento exige aprovação; no máximo uma ordem ativa por orçamento. |
| Pagamento | Guarda só a referência do provedor; nunca dado de cartão. |

O financeiro é **operacional**: não substitui contabilidade nem escrituração fiscal.
