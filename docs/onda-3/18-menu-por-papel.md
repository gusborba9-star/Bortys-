# Casca — menu por papel (`my_menu`)

**Estado:** construída e testada (2026-12-05). Corrige uma lacuna da casca (#63): o menu mostrava todos os atalhos para todo mundo, e o cliente que não podia abrir uma tela caía numa página vazia.

## Como funciona
- O banco responde, para a pessoa e a empresa, a lista de telas que ela pode abrir: **módulo ligado e dependências em dia + permissão de leitura** (acompanhamento aceita «cumprir tarefas» ou «gerir modelos»). Quem não tem vínculo ativo recebe recusa (42501); a resposta nunca traz dado de cliente, só nomes fixos de tela.
- A casca monta o menu e os atalhos do início a partir dessa lista (`web/src/lib/menu.ts` é a fonte única dos nomes, endereços e frases). Gestão de acessos e módulos continuam aparecendo só para quem administra.
- **O menu é conforto, não segurança**: cada tela e cada gravação continuam decididas pelo banco (RLS e gatilhos). Esconder o atalho não abre nem fecha nada.

## Por que é melhor
Concorrentes mostram o menu inteiro e respondem «sem permissão» depois do clique. Aqui cada papel enxerga só o seu caminho (a recepção não vê Financeiro; a empresa que não ligou Estoque não vê Estoque), o que reduz erro de uso e suporte.

## Verificação
Banco: `tests/test_my_menu.py` (dona vê tudo dos módulos ligados; papel de trabalho vê só o que lê; módulo desligado some; sem papel, vazio; estranho e suspenso recusados; qualquer das duas permissões de acompanhamento abre a entrada), 6 proteções na auditoria (todas detectadas), isolamento (anônimo sem acesso). E2E: a empresa com módulos ligados mostra Clientes/Catálogo/Agenda; a que não ligou nenhum mostra só o início e a gestão.

## Correção de ferramenta junto
O leitor de segredos lia o diff de commits de merge junto das mensagens e reprovava preço em arquivo de código (um teste com um valor em reais). Agora lê só as mensagens nessa etapa; teste de regressão em `tests/test_ci_gates.py`.
