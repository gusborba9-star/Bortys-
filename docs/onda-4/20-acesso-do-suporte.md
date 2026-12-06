# Acesso do suporte da Bortys, com consentimento

**Data:** 2026-12-05 · **Onda 4.1**

## O que é
A equipe de suporte da Bortys não vê nada de uma empresa por conta própria. A proprietária libera por prazo, vê cada consulta e revoga quando quiser.

## Como funciona
- **Pedido ou liberação espontânea.** O suporte pode pedir acesso informando o motivo (um pedido aberto por empresa); a proprietária também pode liberar sem pedido, escrevendo o motivo.
- **Prazo de 1 a 72 horas**, escolhido por ela. O acesso vence sozinho; só existe uma liberação vigente por empresa.
- **Alcance único: diagnóstico.** Módulos ligados, quantidades (membros, unidades, clientes) e fila de e-mail com falha ou pendente. Nunca nome, contato ou conteúdo de cliente; o campo de alcance só aceita `diagnostic` (ampliar exige nova decisão e nova migração).
- **Cada consulta é registrada** (quem, quando) em tabela que não se altera nem se apaga e a proprietária vê o total e a última consulta.
- **Revogar vale na hora.** Recusar um pedido o encerra; um pedido recusado não se aprova depois.
- **Quem decide:** só a proprietária da empresa. Gestores, equipe e a própria Bortys não liberam nem revogam. A equipe da Bortys exige papel de plataforma e MFA.

## Onde
- Banco: `supabase/migrations/20261205000039_support_access.sql` (tabelas `support_access`, `support_access_log`; funções `platform_request_support_access`, `platform_support_diagnostic`, `grant_support_access`, `deny_support_request`, `revoke_support_access`, `my_support_access`). Tabelas sem acesso direto do aplicativo.
- Tela: `/empresas/[conta]/suporte` (atalho «Suporte» só para a proprietária).

## Testes
- Banco: 12 testes (sem liberação nada se vê; pedido não libera; só a proprietária decide; prazo e motivo; vencimento; revogação imediata; isolamento entre empresas; equipe e MFA; tabelas fechadas e registro imutável; diagnóstico sem dado de cliente).
- Sabotagens automáticas: 20 no banco e 6 no aplicativo, todas detectadas.
- Aplicativo: 8 testes de unidade e 4 de navegador (liberar, ver o uso, revogar, recusar, não-proprietária recebe 404).

## Comparação com o mercado
Sistemas consolidados costumam dar ao suporte acesso amplo por padrão ou por "impersonação" sem prazo nem registro visível ao cliente. No Bortys o suporte parte de zero, o cliente escolhe o prazo e vê cada uso. Diferencial registrado em [DIFERENCIAIS](../DIFERENCIAIS.md).

## Erro encontrado no caminho
Duas travas do próprio repositório pegaram problemas da primeira versão: referência entre tabelas sem a empresa (o registro de uso apontava só para o `id`) e a coluna de motivo sem limite superior. Ambos corrigidos antes do envio.
