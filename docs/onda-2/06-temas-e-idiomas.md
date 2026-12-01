# Etapa 7, parte 2 — Temas e idiomas

- **Data:** 2026-12-01
- **Pronto quando:** cada pessoa escolhe idioma e tema, a escolha vale em todas as telas e em todos os aparelhos dela, e nenhuma tela mostra texto sem tradução ou ilegível em um dos temas.
- **Autoridade:** Blueprint §43.5 (idiomas) e §43.6 (temas); §19 (marca própria, tratada à parte, ver "Fora desta etapa").
- **Situação:** concluída em 2026-12-01: CI aprovada, merge (PR #23) e migração `20261201000008` conferida no banco do projeto. Nenhuma publicação com usuário real.
- **Banco:** migração `20261201000008_user_preferences.sql`.

## Definição

| Pergunta | Resposta |
|---|---|
| O que | português do Brasil e inglês; tema automático (segue o aparelho), claro e escuro |
| De quem é a escolha | de cada pessoa, em todas as contas dela. A empresa não escolhe pela pessoa |
| Onde fica | no banco (`user_preferences`, sem acesso direto de nenhum papel) e, para cada pedido, num cookie deste aparelho |
| Quando vale | ao salvar, neste aparelho, na hora; em outro aparelho, a partir do próximo login |
| Como se muda | `/preferencias`, pelo link "Idioma e tema" da página inicial |
| Padrão | português, tema automático |

**Por que um cookie além do banco.** Cada página precisa saber o idioma e o tema antes de desenhar; ir ao banco a cada pedido custaria uma viagem sem ganho. O cookie só diz *como a página se parece*: nunca dá acesso a nada e, se for forjado, o pior efeito é a própria pessoa ver a tela em outro idioma. O banco é a fonte da escolha; o login copia dele para o aparelho.

## Regras

1. **A frase em português é a chave.** O código se lê sozinho e o compilador recusa um texto que não esteja no dicionário (`Message`). Em inglês entra a tradução; em português, a própria frase.
2. **Dado digitado por empresa nunca é traduzido:** nome de empresa, unidade, papel criado por ela, módulo de teste. Só se traduzem o papel de dono (que nasce com toda conta) e o que nasce no banco por migração (descrição de permissão, nome de módulo), por `t.system`.
3. **Um papel não pode se passar pelo dono.** Como "Proprietário" aparece como "Owner" em inglês, nenhum outro papel pode ter um dos dois nomes, nem com maiúsculas, acento, espaço, caractere invisível ou letra de outra largura. A trava está na tela e no banco (`roles_owner_name_reserved`), para valer também a quem fala direto com a API.
4. **Valores conhecidos.** O banco só aceita `pt-BR`/`en` e `system`/`light`/`dark`. O cookie com qualquer outra forma vira o padrão.
5. **A pessoa seguinte não herda a escolha.** O login troca o cookie pelo que está guardado na conta de quem entrou; sem escolha guardada, volta ao padrão.
6. **Falha na leitura não impede o login.** Preferência é conforto, não porta.
7. **O cookie é `HttpOnly`, `Secure` e `SameSite=Lax`**, sem `Domain`, com o prefixo `__Host-` em produção.
8. **Datas** seguem o idioma (em inglês o mês vai por extenso, para ninguém trocar dia por mês) e sempre o horário de Brasília, onde os pilotos operam.
9. **Temas são nomes, não cores.** Todo componente usa os tokens da versão 1 (`--bg`, `--card`, `--text`, `--muted`, `--line`, `--field-line`, `--accent`, `--accent-text`, `--danger`). O contorno dos campos tem token próprio, com contraste mínimo de 3:1 contra o fundo.
10. **O leitor de código QR tem fundo claro nos dois temas**, porque o leitor do celular precisa dele.

## Ataques e falhas cobertos por teste

| Situação | Resultado |
|---|---|
| Pessoa lê ou grava a escolha de outra; equipe da Bortys lê a de uma pessoa | cada uma só alcança a própria; a equipe não vê |
| Valor desconhecido, maiúsculas trocadas, espaço sobrando, texto de ataque, valor ausente | recusado no banco |
| Gravar sem identidade, como anônimo ou como `service_role`; ler a tabela mesmo com permissão dada | recusado; sem política de acesso, nada passa |
| Gravar a mesma escolha de novo | nada muda, nem a data |
| Duas gravações ao mesmo tempo | uma linha, sem erro |
| Cookie forjado, truncado, com `~` a mais, vazio ou enorme | padrão |
| Formulário adulterado (idioma inventado, tema inventado, campo repetido) | nada é gravado; aviso de dado inválido |
| Envio repetido por outra pessoa, de outro site ou por outro caminho | grava só para quem enviou |
| Banco recusa a gravação | a tela não muda e avisa a falha |
| Banco não responde ao ler a escolha no login | a pessoa entra com o padrão |
| Outra pessoa entra no mesmo aparelho | recebe a própria escolha ou o padrão, nunca a anterior |
| Papel criado ou renomeado como dono, em qualquer idioma | recusado na tela; recusado no banco, mesmo direto pela API |
| Papel cujo nome só menciona o dono ("Co-owner") | permitido |
| Toda tela da empresa, a console da Bortys e as telas sem sessão, em inglês e em português, num celular de 320 px | sem texto em português no inglês, sem rolagem lateral |
| Texto de tela sem passar por tradução, atributo ou título sem tradução, aviso exibido sem `t()` | o teste de código reprova, e o detector tem teste próprio |
| Contraste de texto abaixo de 4,5:1 ou de contorno abaixo de 3:1, em qualquer dos dois temas | reprova |
| Os dois blocos escuros diferentes entre si, ou cor fora dos tokens | reprova |
| Valor digitado com `{chave}` no meio da frase | não é preenchido de novo |

## Fora desta etapa

- **Marca própria por empresa** (nome, logotipo, cores, tipografia, Blueprint §19): depende dos direitos comerciais e do que cada plano inclui, que são decisão do responsável. Os tokens versionados e o catálogo de textos foram feitos para recebê-la sem reescrever telas.
- **Idioma padrão sugerido pela empresa** (§43.5): mesma dependência. Hoje o padrão é português.
- **Outros idiomas:** acrescentar um é incluir o código em `LOCALES`, a coluna aceita por migração nova e o dicionário correspondente; o compilador aponta cada frase que faltar.

## Limites conhecidos

- Mudar a escolha em um aparelho só chega aos outros no próximo login deles.
- Depois de sair, o cookie continua no aparelho até o próximo login (vale a escolha da última pessoa na tela de entrada).
- Quem não entrou e não tem cookie não troca de idioma: a tela de entrada fica em português até a primeira escolha.
- Mensagens que o próprio navegador desenha (campo obrigatório, por exemplo) seguem o idioma do navegador.
- Texto escrito pela empresa, por clientes ou por quem opera a Bortys não é traduzido.
- Letras parecidas de outros alfabetos (um "О" cirílico no lugar do "O") não são barradas no nome dos papéis; vale para qualquer nome, não só o do dono.

## Provas

| Onde | Resultado |
|---|---|
| Banco, suíte local e CI | 51 testes de preferências e do nome do dono; 15 proteções retiradas, todas reprovam algum teste |
| App, testes unitários | 210 (idiomas, cookie, contraste, tokens, detector de texto sem tradução com teste próprio) |
| Navegador | 30 testes novos: padrão e aparelho, aplicação imediata com e sem JavaScript, outro aparelho, pessoa seguinte, cookie e formulário forjados, gravação recusada, leitura que falha, envio repetido, toda tela da empresa e da Bortys nos dois idiomas num celular de 320 px, telas sem sessão, convite em inglês, permissões e dono, nome do dono imitado |
| Sabotagens do app | 119 no total, 27 novas ou corrigidas nesta parte; todas detectadas, localmente e na CI (agora em 4 partes, para caber no prazo) |
| Banco do projeto, estrutura | idêntica à local nos 11 grupos conferidos |
| Banco do projeto, ataques numa transação desfeita | 28 verificações, 0 falhas |
| Banco do projeto, depois dos ataques | nada gravado: 0 empresas, equipe, papéis e escolhas; só os 11 eventos de auditoria da carga de referência |
| Avisos do Supabase | segurança: só os intencionais; nenhuma função nova alcançável por anônimo. Desempenho: índices ainda sem uso |

Falha encontrada e corrigida durante a etapa: um papel criado com o nome "Owner" se passaria pelo dono nas telas em inglês. Fechado na tela e no banco.

Registro completo em [conferência do banco](../onda-1/09-validacao-supabase.md).
