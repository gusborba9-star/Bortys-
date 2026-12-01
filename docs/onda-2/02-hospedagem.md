# Etapa 4 — Hospedagem na Vercel

- **Data:** 2026-12-01
- **Alcance:** prévias controladas. Sem produção.
- **Situação:** repositório e projeto configurados. Falta ligar o GitHub ao projeto (ação do responsável), conferir a primeira prévia e criar a regra de firewall.

## Decisões

| Tema | Como fica |
|---|---|
| Projeto | `bortys`, pasta raiz `web/`, Next.js, Node 24 |
| Região | São Paulo (`gru1`), a mesma do banco |
| O que publica | só ramos `previa/…`. A `main` e os demais ramos não publicam sozinhos (`web/vercel.json`, cobrado por `web/tests/hosting.test.ts`) |
| Quem acessa | proteção da Vercel: só quem entra com a conta da equipe, nas prévias e nos endereços `vercel.app` |
| Variáveis | `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY`, só no ambiente de prévia. Nenhuma chave secreta |
| Produção | não há. Exige plano comercial aprovado pelo responsável e decisão de publicar |

Para gerar uma prévia: enviar o que se quer ver para um ramo `previa/<assunto>`.

## Regra de firewall a criar

A conexão usada para configurar a Vercel não teve acesso ao firewall do projeto. No painel: projeto `bortys` → Firewall → nova regra:

| Campo | Valor |
|---|---|
| Condições (todas) | método igual a `POST`; caminho igual a `/login` |
| Ação | limite de requisições, janela fixa de 300 segundos, 10 por endereço IP; excedeu, responde 429 |

O caminho basta porque o envio do login só é processado em `/login`, com e sem JavaScript (`test_login_only_runs_at_its_own_address`).

## Limites conhecidos

- A prévia usa o banco definitivo provisório: só dado sintético.
- O limite de tentativas de login por IP continua compartilhado ([etapa 3](01-aplicacao.md)). A regra acima reduz o abuso por visitante, mas poucos endereços ainda esgotam o limite compartilhado. A solução completa (repassar o IP ao Supabase) exige chave secreta configurada pelo responsável. **Obrigatório antes de usuário externo.**
