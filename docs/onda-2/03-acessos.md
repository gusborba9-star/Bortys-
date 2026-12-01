# Etapa 5 — Convite, aceite, revogação e segundo fator

- **Data:** 2026-12-01
- **Pronto quando:** o fluxo ponta a ponta passa com dois tenants.
- **Situação:** convite no banco e no app testados, com o fluxo ponta a ponta em duas empresas. Faltam a tela de papéis e o segundo fator da plataforma.

## Partes, na ordem

| Parte | Entrega | Estado |
|---|---|---|
| 5a-banco | convite por e-mail com link de uso único | testado e conferido no banco do projeto |
| 5a-app | tela de acessos por empresa (convidar, listar, suspender, reativar, revogar) e tela de aceite | testado (abaixo) |
| 5c | tela de papéis (criar, editar e atribuir). Incluída porque conta nova só tem o papel de proprietário: sem ela, não há outro papel para convidar (Blueprint §21) | pendente |
| 5b | segundo fator para a equipe da plataforma | pendente |

## Como o convite funciona

1. Quem administra acessos informa e-mail, papel e, se quiser, unidade. Validade de 1 a 30 dias (padrão 7).
2. O banco cria um vínculo pendente, sem pessoa. Ele ocupa vaga ([ADR-0008](../onda-1/adr/ADR-0008-hierarquia-e-limites.md)) e não dá acesso.
3. O código do convite aparece uma única vez; o banco guarda só o resumo dele.
4. Vira acesso só quando a pessoa, com o código **e** logada com aquele e-mail, aceita ([ADR-0003](../onda-1/adr/ADR-0003-multiempresa-e-autorizacao.md)).

## Telas

| Endereço | Quem | O que faz |
|---|---|---|
| `/empresas/<conta>/acessos` | quem administra acessos | convida, mostra o link uma única vez, lista, suspende, reativa, cancela e revoga (revogar pede um segundo toque). Ninguém muda o próprio acesso por ali |
| `/convite` | aberta para leitura | recebe o código, pede o login com o e-mail convidado, mostra empresa e papel e aceita |

O código vai no link depois do `#`, parte que o navegador não envia a servidor nenhum: não aparece em endereço registrado. A tela o tira da barra, guarda só naquela aba para sobreviver ao login e apaga depois do aceite. Sem JavaScript, a pessoa cola o link.

`/convite` é o segundo caminho aberto, e só para leitura: envio sem sessão para na porta.

## Falha encontrada e corrigida: senha testada por outro endereço

Quem já tinha sessão podia enviar o formulário de entrada a outro caminho; o Next repassa o envio a `/login`, e a resposta mostrava se a senha estava certa. O limite de tentativas previsto na hospedagem olha o caminho do pedido e não veria isso. O envio repassado agora é recusado (`test_signed_in_cannot_try_passwords_through_another_address`).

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

Pelas telas:

| Tentativa | Resultado |
|---|---|
| Reenviar o formulário de convidar ou de revogar sem sessão, como outra empresa, como o próprio alvo, por outro caminho ou de outro site | nada muda |
| Abrir os acessos de conta alheia, inexistente ou com identificador malformado | mesma resposta, 404 |
| Membro sem poder abrir a tela | não vê pessoas nem formulário |
| Quem administra duas contas | cada tela lista só a sua |
| Texto vindo do endereço ou do nome de um papel | nunca vira marcação |
| Chamar as funções de acesso só com a chave pública | recusado |

## Limites conhecidos

- A Bortys não envia o convite: quem convida copia o link. Envio automático e criação de conta pela própria pessoa pedem um provedor de e-mail; decidir antes dos pilotos.
- Até lá, a conta da pessoa é criada pelo responsável no painel do Supabase.
- A conferência do e-mail confia no e-mail da sessão. Por isso o cadastro público deve ficar desligado e a conta só pode existir com e-mail confirmado.
- Um convite pendente vencido continua ocupando vaga até ser cancelado.

## Provas

- Banco (PR #17): 823 testes locais; CI aprovada no PostgreSQL 17, com a auditoria completa das proteções; [conferência no banco do projeto](../onda-1/09-validacao-supabase.md).
- App, local: 75 testes unitários; navegador contra o app compilado, 78 aprovados e 3 pulados (só valem no Supabase real); 44 de 44 proteções retiradas detectadas.
- App na CI, inclusive contra um Supabase descartável real: a registrar depois do merge.
