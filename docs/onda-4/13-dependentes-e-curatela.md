# Onda 4 — J1c: menor e adulto sob curatela

Migração `…032`. Cumpre as decisões de [11](11-decisoes-juridicas-retencao-e-dependentes.md) e a resposta do advogado sobre adultos com deficiência.

## Regras
- Menor: o canal só abre depois da **declaração do responsável** (nome, CPF validado, contato, relação e o texto de declaração `decl-1`), com data, hora, IP e conta. O IP vem da hospedagem; sem IP válido a declaração não é gravada.
- **Aos 18 anos** o acesso do responsável termina, o histórico fica, e o canal volta quando a própria pessoa ativar a conta e der os seus consentimentos. A empresa e o responsável veem o **aviso de 30 dias** antes.
- **Adulto sem curatela** (autismo, esquizofrenia, síndrome de Down etc. não tiram a capacidade por si): é o titular dos dados e pode compartilhar com a família pelo recurso de compartilhamento que já existe.
- **Adulto sob curatela judicial**: a equipe marca «adulto sob curatela / representação legal» no cadastro; o acesso do responsável **não é cortado aos 18**; o curador assina a mesma declaração como curador, com o número do processo; a clínica confere o termo na recepção e marca «documento conferido».
- Só quem tem `customers.write` marca nascimento, curatela e conferência; só quem tem `privacy.manage` encerra a representação. Um gatilho impede que o cadastro mude essas colunas por fora das funções.
- CPF do responsável aparece mascarado para a equipe.

## Pendência jurídica
Confirmar com o advogado a figura da «pessoa de apoio / tomada de decisão apoiada», que o sistema ainda não trata à parte.
