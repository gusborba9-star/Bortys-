# Etapa 3 — Aplicação: login, sessão no servidor e cabeçalhos

- **Data:** 2026-12-01
- **Código:** `web/`
- **Alcance:** esqueleto. Entrar, ver as próprias empresas e unidades, sair. Sem hospedagem, sem produção, só dado sintético.

## Como funciona

Next.js 16 (App Router, TypeScript, Node 24 LTS), um monólito. O navegador fala só com o app; quem fala com o Supabase é o servidor. A chave publicável e o endereço do projeto não vão para o navegador, e o app **não tem chave secreta**.

| Momento | Onde | O que acontece |
|---|---|---|
| Toda requisição | `src/proxy.ts` | gera o nonce da política de conteúdo, renova o token vencido, confere a assinatura e manda para o login quem não entrou. Fechado por padrão: só `/login` é aberto, e `/convite` apenas para leitura ([etapa 5](03-acessos.md)) |
| Cada página e ação que lê dado | `src/lib/auth/session.ts` | pergunta ao servidor de autenticação quem é a pessoa (`getUser`). Sessão encerrada deixa de valer na página seguinte |
| Leitura de dados | `src/lib/data/access.ts` | consulta com o token da pessoa; quem decide o que aparece é a RLS do banco |
| Entrar e sair | ações no servidor | funcionam sem JavaScript; sair encerra só o aparelho atual |

## Proteções e onde são provadas

| Risco | Proteção |
|---|---|
| Página nova esquecida aberta | porta única no proxy; lista de caminhos abertos |
| Cookie roubado por script ou enviado por outro site | `HttpOnly`, `Secure`, `SameSite=Lax`, prefixo `__Host-` em produção |
| Token forjado, vencido ou de sessão encerrada | assinatura no proxy e conferência no servidor de autenticação em cada página |
| Descobrir quem tem conta | uma só mensagem de recusa |
| Redirecionamento para fora depois do login | destino conferido no servidor |
| Envio forjado por outro site ou corpo gigante | origem conferida pelo Next.js; limite de 32 kB |
| Script injetado, quadro, dado em cache | política de conteúdo com nonce por requisição, cabeçalhos fixos, `Cache-Control: private, no-store` |
| Serviço de imagens da Next exposto sem uso | sem nenhuma origem aceita ([comportamento na Vercel](02-hospedagem.md)) |
| Envio sem sessão a uma página fechada | para na porta, com 303 |
| Chave secreta configurada por engano | o app recusa qualquer chave que não seja publicável ou `anon` |
| Sessão anônima | recusada no proxy e na página |
| Coluna ou tela fora do controle de impacto | `web/tests/screens.test.ts` exige o registro em `contracts/schema-registry.json` |

## Verificação (CI `app`)

| Parte | O que prova |
|---|---|
| verificação | lint, tipos, testes unitários, compilação, falhas conhecidas e assinaturas das dependências |
| segredos | Gitleaks em todo o histórico (além da trava própria da CI `auditoria`) |
| ataques | navegador real contra o app compilado, com um substituto local do servidor de autenticação sobre o banco com as migrações; depois cada proteção é retirada, uma por vez, e algum teste precisa reprovar |
| Supabase | os mesmos ataques contra um Supabase descartável com autenticação e API de dados verdadeiras: `request.jwt.claims`, `aal2` com segundo fator, cadastro público e anônimo desligados, schema `app` fora da API |

A configuração desse Supabase descartável é `web/e2e/supabase-ci.toml`. Ela fica fora de `supabase/` para a integração com o projeto hospedado não a ler. Ela **não** prova a configuração do projeto hospedado.

Para rodar localmente, depois de `npm ci && npm run build` em `web/`:

```
pip install -r web/e2e/requirements.txt && python3 -m playwright install chromium
BORTYS_TARGETS=web/e2e tools/test_db.sh -c web/e2e/pytest.ini
python3 web/e2e/sabotage.py
```

## Desempenho

Cada página confere o token (local no proxy, com chave assimétrica) e faz uma chamada ao servidor de autenticação e até três consultas, duas delas em paralelo. A hospedagem precisa ficar na mesma região do banco (etapa 4). A lista da página inicial mostra até 200 vínculos, empresas e unidades. A [etapa 6](04-paineis.md) paginou a lista de contas do painel da Bortys; a da página inicial segue com esse limite, a resolver junto do primeiro módulo que a use.

## Limites conhecidos

| Limite | Efeito | Quando se resolve |
|---|---|---|
| O limite de tentativas do Supabase é por endereço IP, e quem chama é o servidor | todos os usuários dividem o mesmo limite: um ataque de senha pode travar o login de todos | **antes de qualquer usuário externo** (etapa 4): repassar o IP do visitante (exige chave secreta configurada pelo responsável) e regra no firewall da hospedagem |
| Token de acesso copiado e usado direto na API do Supabase | vale até vencer (padrão de 1 hora), mesmo depois de sair; as páginas do app recusam na hora | decidir o prazo do token antes de dado real |
| Convite, recuperação de senha e segundo fator sem tela | contas são criadas só pela administração | etapa 5 |
| Cadastro público no projeto hospedado | conta sem vínculo não alcança dado, mas pode ser criada por qualquer um | responsável desligar no painel do Supabase |
