# Onda 3 — fatia 15: solicitação → orçamento → ordem de serviço (telas)

**Estado:** construída e testada (2026-12-05). Sem SQL novo: as regras já estavam no banco (Onda 3, contratos de operação); a tela só as expõe e traduz as recusas.

## O caminho
1. **Solicitação:** o que o cliente pediu, por unidade. Triar → *Gerar orçamento* (cria o rascunho ligado à solicitação e marca a solicitação como convertida) ou cancelar.
2. **Orçamento:** rascunho com linhas do catálogo (descrição e preço lidos do catálogo **no servidor**) ou avulsas; o total é sempre a soma feita pelo banco. Enviar com validade de 1 a 90 dias; depois de enviado, o conteúdo congela. Registrar aprovação ou recusa (permissão própria `quotes.approve`, que não exige poder editar) ou cancelar.
3. **Ordem de serviço:** do orçamento aprovado, um botão gera a ordem — no máximo uma ativa por orçamento (índice único no banco). Também dá para abrir ordem avulsa. A ordem anda: iniciar → espera/retomar → concluir; concluída ou cancelada congela.

## Decisões
- A tela só oferece os passos que a máquina de estados do banco aceita **e** o servidor reconfere se o passo pedido existe para aquela máquina (um formulário forjado com «concluída» num orçamento é recusado antes do banco, e o banco recusa de novo).
- «Gerar orçamento» não deixa solicitação convertida sem orçamento: o orçamento é criado primeiro.
- Orçamento sem linha: aviso claro antes de tentar; o banco recusa de qualquer jeito.
- Cada recusa do banco (sem permissão, congelado, vencido, ordem duplicada, passo proibido) vira um aviso próprio em português/inglês.

## Comparação com o mercado
| | Conta Azul | Salesforce | TOTVS | Bortys |
|---|---|---|---|---|
| Orçamento a partir de pedido | sim | sim (Quote) | sim | sim, com vínculo preservado |
| Total calculado | na tela | na aplicação | na aplicação | **no banco** (valor enviado pelo navegador é ignorado) |
| Congela depois de enviado | parcial | por regra de aprovação | por parametrização | **sempre**, sem configuração |
| Quem registra a aprovação | quem edita | quem edita | perfil | **permissão própria**, com data e quem aprovou gravados pelo banco |
| Uma ordem por orçamento | não garante | não garante | por regra | **garantido por índice único** |

## Fica para as próximas fatias
Estoque e financeiro (fatia 16), ligação da ordem com o agendamento e baixa de estoque na conclusão, PDF/link público do orçamento para o cliente aprovar (canal do cliente, Onda 5).

## Verificação
Vitest (`web/tests/sales.test.ts`), e2e (`web/e2e/test_sales.py`: caminho completo solicitação → orçamento → ordem concluída, regras do orçamento mantidas pelo banco, outra empresa → 404). O simulador do e2e aprendeu `DELETE`, ordenação decrescente e as tabelas novas.
