# J2 — limpeza física ao vencer a guarda

**Estado:** construída, testada (auditoria de sabotagem 22/22, suíte completa), mesclada (#56) e conferida no banco hospedado (2026-12-05).

## O que faz
Quando a empresa executa a exclusão de um titular, o contato some na hora e o histórico fica trancado pelo prazo legal da classe de dado. Ao fim desse prazo, a rotina diária `bortys-purge` (06:40 UTC) **apaga de fato o conteúdo**: mensagens, conversas, respostas, relatos, compartilhamentos, planos e tarefas de acompanhamento, ordens de serviço, orçamentos, pedidos de entrada, decisões da Sentinela. O cadastro fica como «Titular removido», sem nascimento nem dados importados, marcado com `purged_at`; responsáveis viram «Responsável removido» (o curador mantém só a palavra «removido» no lugar do termo, porque a regra exige o campo).

## Prova mínima
Ficam por 5 anos o registro de que a exclusão e a limpeza ocorreram, o consentimento (somente inserção) e o cadastro vazio. Depois dos 5 anos, `expire_evidence` apaga também pedidos, vínculos, trilha de acessos, visualizações de compartilhamento e eventos do canal.

## Segurança
- Só o banco executa (função sem concessão ao aplicativo, nem a anônimos).
- Nunca toca em titular que não foi excluído, nem antes do fim da guarda; não repete o que já limpou.
- As tabelas «somente inserção» aceitam apagar apenas dentro dessas funções (marca local `app.erasing`), nunca por requisição de cliente.
- Erro antigo corrigido: a exclusão de um responsável curador violava a regra do termo; a função de limpeza do responsável foi redefinida.
