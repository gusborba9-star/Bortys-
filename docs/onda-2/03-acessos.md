# Etapa 5 — Convite, aceite, revogação e segundo fator

- **Data:** 2026-12-01
- **Pronto quando:** o fluxo ponta a ponta passa com dois tenants.
- **Situação:** convite no banco testado. Faltam as telas, o fluxo ponta a ponta no app e o segundo fator da plataforma.

## Partes, na ordem

| Parte | Entrega | Estado |
|---|---|---|
| 5a-banco | convite por e-mail com link de uso único | testado (abaixo) |
| 5a-app | tela de acessos por empresa (convidar, listar, suspender, reativar, revogar) e tela de aceite | pendente |
| 5b | segundo fator para a equipe da plataforma | pendente |

## Como o convite funciona

1. Quem administra acessos informa e-mail, papel e, se quiser, unidade. Validade de 1 a 30 dias (padrão 7).
2. O banco cria um vínculo pendente, sem pessoa. Ele ocupa vaga ([ADR-0008](../onda-1/adr/ADR-0008-hierarquia-e-limites.md)) e não dá acesso.
3. O código do convite aparece uma única vez; o banco guarda só o resumo dele.
4. Vira acesso só quando a pessoa, com o código **e** logada com aquele e-mail, aceita ([ADR-0003](../onda-1/adr/ADR-0003-multiempresa-e-autorizacao.md)).

## Ataques cobertos por teste

| Tentativa | Resultado |
|---|---|
| Usar o link com outro e-mail, sem e-mail, sem login ou com login anônimo | recusado, sem dizer o motivo |
| Adivinhar o código ou usar o resumo guardado | recusado; a tabela não é legível por nenhum cliente |
| Usar duas vezes, depois de vencido ou depois de cancelado | recusado |
| Link emitido antes de a pessoa ser revogada naquela empresa | recusado |
| Autor do convite perdeu o poder de dar aquele papel (revogado, suspenso, rebaixado, vencido) | recusado |
| Convidar com papel maior que o próprio acesso; convidar proprietário só numa unidade | recusado |
| Aceitar sendo membro ativo ou suspenso | recusado: convite não muda acesso existente nem levanta suspensão |
| Dois aceites ou dois convites ao mesmo tempo | um só vale |
| Empresa suspensa | nada vale |
| Administrador de outra empresa | não vê nem altera |

Quem volta depois de revogado recebe só o que o convite novo dá.

## Limites conhecidos

- A Bortys não envia o convite: quem convida copia o link. Envio automático e criação de conta pela própria pessoa pedem um provedor de e-mail; decidir antes dos pilotos.
- Até lá, a conta da pessoa é criada pelo responsável no painel do Supabase.
- A conferência do e-mail confia no e-mail da sessão. Por isso o cadastro público deve ficar desligado e a conta só pode existir com e-mail confirmado.
- Um convite pendente vencido continua ocupando vaga até ser cancelado.

## Provas

- Banco local (PostgreSQL 16): 823 testes aprovados; 36 proteções novas retiradas uma a uma, todas detectadas.
- CI no PostgreSQL 17 e conferência no banco do projeto: a registrar depois do merge.
