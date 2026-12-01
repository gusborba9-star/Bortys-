# Etapa 5 — Convite, aceite, revogação e segundo fator

- **Data:** 2026-12-01
- **Pronto quando:** o fluxo ponta a ponta passa com dois tenants.
- **Situação:** concluída em 2026-12-01: telas na `main` (PR #19), CI aprovada, segundo fator conferido contra um servidor de autenticação Supabase real e descartável, e migrações conferidas no banco do projeto. Nenhuma publicação com usuário real.

## Partes, na ordem

| Parte | Entrega | Estado |
|---|---|---|
| 5a-banco | convite por e-mail com link de uso único | testado e conferido no banco do projeto |
| 5a-app | tela de acessos por empresa (convidar, listar, suspender, reativar, revogar) e tela de aceite | concluído |
| 5c | tela de papéis (criar, editar e atribuir). Incluída porque conta nova só tem o papel de proprietário: sem ela, não há outro papel para convidar (Blueprint §21) | concluído |
| 5b | segundo fator para a equipe da plataforma | concluído |

## Como o convite funciona

1. Quem administra acessos informa e-mail, papel e, se quiser, unidade. Validade de 1 a 30 dias (padrão 7).
2. O banco cria um vínculo pendente, sem pessoa. Ele ocupa vaga ([ADR-0008](../onda-1/adr/ADR-0008-hierarquia-e-limites.md)) e não dá acesso.
3. O código do convite aparece uma única vez; o banco guarda só o resumo dele.
4. Vira acesso só quando a pessoa, com o código **e** logada com aquele e-mail, aceita ([ADR-0003](../onda-1/adr/ADR-0003-multiempresa-e-autorizacao.md)).

## Telas

| Endereço | Quem | O que faz |
|---|---|---|
| `/empresas/<conta>/acessos` | quem administra acessos | convida, mostra o link uma única vez, lista, suspende, reativa, cancela e revoga (revogar pede um segundo toque). Ninguém muda o próprio acesso por ali |
| `/empresas/<conta>/acessos/papeis` | quem administra acessos | cria papel com nome e permissões e edita os que não são o de proprietário. Em `/acessos`, dá e retira papel de quem já tem acesso, na conta toda ou numa unidade |
| `/seguranca` | equipe da Bortys; para o resto não existe | ativa o aplicativo autenticador e confirma o código da sessão |
| `/convite` | aberta para leitura | recebe o código, pede o login com o e-mail convidado, mostra empresa e papel e aceita |

O código vai no link depois do `#`, parte que o navegador não envia a servidor nenhum: não aparece em endereço registrado. A tela o tira da barra, guarda só naquela aba para sobreviver ao login e apaga depois do aceite. Sem JavaScript, a pessoa cola o link.

`/convite` é o segundo caminho aberto, e só para leitura: envio sem sessão para na porta.

## Papéis

Quem decide o que cada um pode conceder é o banco (`save_role`, `assign_role`, `unassign_role`, já existentes): só se concede o que se tem, só se altera papel de quem não passa do próprio alcance, o papel de proprietário não muda e a conta nunca fica sem proprietário. Nenhuma migração nova. O app acrescenta:

- a chave de um papel novo é sorteada no servidor, porque `save_role` atualiza o papel que tiver a chave recebida: "criar" não sobrescreve outro;
- nomes que se leem iguais (caixa, acento, largura) são recusados, assim como caracteres invisíveis, para ninguém imitar "Proprietário". A conferência é do app: dois envios no mesmo instante poderiam passar, e o resultado é só um nome repetido;
- as permissões são lidas em partes até o fim: salvar com a lista cortada apagaria o que ficou de fora;
- convite pendente não troca de papel pela tela: cancela-se e convida-se de novo;
- apagar papel ainda não existe; um papel sem uso pode ficar sem permissão alguma.

## Segundo fator da plataforma

As operações da plataforma já exigiam segundo fator no banco (`app.require_platform`). Agora há tela para ativá-lo e confirmá-lo. A migração `20261201000005` acrescenta só `my_platform_role()`, que conta à pessoa o papel dela mesma.

| Tentativa | Resultado |
|---|---|
| Quem não é da equipe, ou está inativo, abrir a tela ou repetir os envios | não existe; nenhum fator criado |
| Só com a senha, acrescentar ou trocar o fator de quem já tem | a tela não oferece e recusa o envio repetido; a recusa do servidor de autenticação está num teste que só roda contra o Supabase real |
| Enviar o código por outro endereço, fora do alcance do limite por caminho | não conta |
| Cadastro largado no meio | a chave anterior é apagada ao gerar outra |
| Chave secreta | aparece uma vez, nunca no endereço |

Limites:
- **Quem tiver a senha de alguém da equipe que ainda não ativou o fator pode ativar o seu.** Ao dar o papel, a pessoa ativa na hora. O papel continua sendo concedido pelo responsável direto no banco.
- Aparelho perdido: o fator é removido no painel do Supabase.
- Proprietários e gestores de empresas também são perfis privilegiados (Blueprint §9) e **ainda não têm segundo fator**; falta decidir a exigência no banco para esses papéis.
- O limite de tentativas de código é o do Supabase, por endereço do servidor do app, compartilhado.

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
| Gerente limitado criar, editar, dar ou retirar papel acima do próprio alcance | nada muda |
| Trocar no formulário o identificador por um papel, pessoa, unidade ou atribuição de outra empresa | nada muda nas duas |
| Editar o papel de proprietário trocando o campo escondido | recusado |
| Reenviar os formulários de papel sem sessão, como quem não pode, por outro caminho ou de outro site | nada muda |

## Limites conhecidos

- A Bortys não envia o convite: quem convida copia o link. Envio automático e criação de conta pela própria pessoa pedem um provedor de e-mail; decidir antes dos pilotos.
- Até lá, a conta da pessoa é criada pelo responsável no painel do Supabase.
- A conferência do e-mail confia no e-mail da sessão. Por isso o cadastro público deve ficar desligado e a conta só pode existir com e-mail confirmado.
- Um convite pendente vencido continua ocupando vaga até ser cancelado.

## Provas

- Banco (PR #17): 823 testes locais; CI aprovada no PostgreSQL 17, com a auditoria completa das proteções; [conferência no banco do projeto](../onda-1/09-validacao-supabase.md).
- App, local: 75 testes unitários; navegador contra o app compilado, 78 aprovados e 3 pulados (só valem no Supabase real); 44 de 44 proteções retiradas detectadas.
- Papéis, local: 97 testes unitários; navegador, 95 aprovados e 3 pulados; 55 de 55 proteções do app retiradas e detectadas.
- Segundo fator, local: banco, 828 testes (PostgreSQL 16) e 3 de 3 proteções novas detectadas; 110 testes unitários; navegador, 108 aprovados e 4 pulados; 9 de 9 proteções novas detectadas. O servidor de autenticação é o substituto local.
- PR #18 (telas de convite): verificação, navegador com sabotagens, Supabase descartável real, suíte no PostgreSQL 17 e auditoria aprovados; Gitleaks reprovado por alarme falso num código de convite sintético de um teste. Sem exceção criada: o responsável apagou o ramo em 2026-12-01 e o trabalho foi reenviado num ramo novo, com o valor corrigido. Desde então o Gitleaks roda também localmente antes de cada envio.
- CI das três partes juntas (PR #19 e `main` no commit `0711345`; execuções [`auditoria`](https://github.com/gusborba9-star/Bortys-/actions/runs/46699561937) e [`app`](https://github.com/gusborba9-star/Bortys-/actions/runs/46699561663)): 828 testes no PostgreSQL 17; 463 de 463 proteções do banco retiradas e detectadas; 110 testes unitários; navegador, 108 aprovados e 4 pulados, e 64 de 64 proteções do app detectadas; Supabase descartável real, 104 aprovados e 8 pulados; Gitleaks sem vazamento.
- Migração `20261201000005` aplicada ao banco do projeto e [conferida](../onda-1/09-validacao-supabase.md).

## Ajuste de 2026-12-01 (revisão com os perfis de teste)
- Achado: quem tem `access.manage` conseguia suspender o próprio acesso e se trancar para fora. Agora ninguém suspende, reativa ou revoga o próprio acesso (migração `20261201000009`, erro 42501); outra pessoa com o poder decide. A regra do último proprietário continua valendo sobre os demais.
- A tela de acessos deixou de mostrar suspender, revogar e mudar papéis sobre um proprietário a quem não é proprietário (o servidor já recusava). Limite conhecido: outros papéis acima do de quem lê ainda aparecem com comandos e são recusados pelo servidor com aviso.
- A tela inicial de quem não tem o que abrir diz que o acesso está ativo e que ainda não há módulos liberados para o papel, e mantém Sair e Idioma e tema.
