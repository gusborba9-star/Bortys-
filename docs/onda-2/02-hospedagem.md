# Etapa 4 — Hospedagem na Vercel

- **Data:** 2026-12-01
- **Alcance:** prévias controladas. Nenhuma publicação liberada ao público.
- **Situação:** concluída em 2026-12-01: GitHub ligado ao projeto pelo responsável, prévia conferida e acesso sem login barrado. Plano pago decidido para o fim da construção. A regra de firewall virou condição para liberar acesso externo.

## Decisões

| Tema | Como fica |
|---|---|
| Projeto | `bortys`, pasta raiz `web/`, Next.js, Node 24 |
| Região | São Paulo (`gru1`), a mesma do banco |
| O que publica | só ramos `previa/…`. A `main` e os demais ramos não publicam sozinhos (`web/vercel.json`, cobrado por `web/tests/hosting.test.ts`) |
| Quem acessa | autenticação da Vercel em **todos** os endereços (`ssoProtection: all`), inclusive `bortys.vercel.app`. A proteção padrão deixaria o domínio de produção público |
| Barra de comentários da Vercel | desligada em prévia e produção: nenhum script de terceiro é injetado nas páginas |
| Variáveis | `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY`, só no ambiente de prévia. Nenhuma chave secreta |
| Produção | não liberada. Exige o plano pago (ver abaixo) e decisão de publicar. Liberar também exige rever a proteção de acesso |

Para gerar uma prévia: enviar o que se quer ver para um ramo `previa/<assunto>`.

## A primeira publicação saiu como produção

A Vercel [marca como produção a primeira publicação de um projeto](https://vercel.com/docs/deployments/environments), mesmo vinda de ramo que não é o de produção. Aconteceu em 2026-12-01 com o commit `a4cec8e`, enviado a `previa/etapa-4`.

| Ponto | Situação |
|---|---|
| Acesso ao banco | nenhum: as variáveis existem só em prévia; a publicação responde erro 500 |
| Exposição | `bortys.vercel.app` foi atribuído a ela. Enquanto a proteção era a padrão (alguns minutos), esse domínio podia estar público. A proteção passou a `all` no mesmo dia |
| Correção | mantida no histórico: é a partir dela que as publicações seguintes saem como prévia |

## Prévia conferida em 2026-12-01

Conferido por pedidos autenticados à prévia (a ferramenta da Vercel cria para isso um link temporário, que não foi compartilhado).

| Item | Resultado |
|---|---|
| Ambiente | prévia, e não produção |
| Função do servidor | executa em `gru1` |
| `/login` | 200, política de conteúdo com nonce novo a cada pedido, `Cache-Control` privado sem armazenamento, cabeçalhos fixos |
| Página fechada sem sessão | leva ao login |
| Scripts de terceiro | nenhum |
| Serviço de imagens | recusa com 400, em `/_next/image` e `/_vercel/image` |
| Acesso sem login | conferido pelo responsável: `https://bortys.vercel.app/login` abre a tela de entrada da Vercel, e não o app |

O serviço de imagens continua ligado na Vercel mesmo com `unoptimized: true`, que o desliga fora dela, e respondia a pedidos por arquivos do próprio site (não havia imagem para entregar; endereços externos já eram recusados). Ele atende antes do proxy do app, então recusar no proxy não funciona. O que fecha é `localPatterns` e `remotePatterns` vazios em `next.config.ts`. Quem precisar de imagem no futuro libera o caminho exato.

Não conferido na prévia:

- entrada com usuário: os ataques com autenticação rodam na CI, contra um Supabase descartável.

## Regra de firewall a criar

**Ainda não criada, e obrigatória antes de qualquer acesso de pessoa de fora.** Decisão em 2026-12-01: seguir sem ela agora, porque a prévia só abre para quem entra na conta da Vercel, não há produção e os dados são sintéticos. A conexão usada para configurar a Vercel lê o firewall, mas não tem permissão para alterá-lo, e a criação pelo painel não deu certo na primeira tentativa. Pelo painel: projeto `bortys` → Firewall → nova regra, e publicar a mudança:

| Campo | Valor |
|---|---|
| Condições (todas) | método igual a `POST`; caminho igual a `/login` |
| Ação | limite de requisições, janela fixa de 300 segundos, 10 por endereço IP; excedeu, responde 429 |

O caminho basta porque o envio do login só é processado em `/login`, com e sem JavaScript, inclusive para quem já tem sessão (`test_login_only_runs_at_its_own_address` e `test_signed_in_cannot_try_passwords_through_another_address`; a segunda recusa foi acrescentada na [etapa 5](03-acessos.md)).

A mesma regra deve cobrir `/seguranca` (código do segundo fator, [etapa 5](03-acessos.md)), que também só aceita envio no próprio endereço. E o painel da Bortys, nos caminhos que começam com `/plataforma` ([etapa 6](04-paineis.md)), cujas ações também recusam envio repassado de outro endereço.

## Plano pago

Decisão do responsável em 2026-12-01: construir toda a Bortys e, ao terminar, antes do mercado real, passar a Vercel para plano pago e o Supabase para o Pro. Até lá não há produção.

**A confirmar:** os pilotos usam empresas externas e dado real, e o [ADR-0012](../onda-1/adr/ADR-0012-banco-unico-provisorio-e-migracoes.md) exige plano com cópia de segurança antes do primeiro dado real. Recomendação: contratar antes dos pilotos, e não só antes do mercado.

## Limites conhecidos

- A prévia usa o banco definitivo provisório: só dado sintético.
- O limite de tentativas de login por IP continua compartilhado ([etapa 3](01-aplicacao.md)). A regra acima reduz o abuso por visitante, mas poucos endereços ainda esgotam o limite compartilhado. A solução completa (repassar o IP ao Supabase) exige chave secreta configurada pelo responsável. **Obrigatório antes de usuário externo.**
