# Etapa 8.1 — Limite de requisições (WAF) e isolamento da prévia

- **Data:** 2026-12-06
- **Origem:** três verificações complementares à auditoria da Vercel. Não repete a auditoria.
- **Estado:** proposta versionada e testada; **nada aplicado na Vercel**. Aplicar exige autorização do responsável.

## 1. Compatibilidade entre a publicação e o banco
- Publicação em `7b0e3cd`. Entre ela e a `main`, `web/src`, `package.json`, `vercel.json`, `next.config.ts` e `supabase/` só diferem pelas 5 migrações novas (#68, #69).
- Conferência somente leitura no banco hospedado das 157 funções que o aplicativo publicado chama: nenhuma ausente, nenhuma sem execução para `authenticated`, nenhuma com execução para `anon`.
- Três funções passaram a leitura auditada (VOLATILE). Compatível: o aplicativo não usa RPC por GET nem `head`.
- **Conclusão:** novo deployment não é necessário por compatibilidade.

## 2. Isolamento da prévia
- Configuração: 2 variáveis do Supabase, só no alvo `preview`, sem escopo por ramo, sem variáveis em Development, sem ambientes customizados. Só ramos `previa/**` geram prévia ([etapa 4](02-hospedagem.md)); a prévia é fechada a quem não entra na Vercel.
- Os valores não são legíveis pela API; **isolamento não comprovado**. O ADR-0012 decide um único banco provisório, só com dado sintético.
- **Classificação:** pendência de segurança P2, **bloqueante antes do primeiro dado real** (já listada no ADR-0012: "decidir a separação de homologação e produção"). Não é falha hoje, porque não há dado real.
- **Ação (depende do responsável):** criar projeto Supabase separado para a prévia (pode gerar custo) ou conferir no painel da Vercel se a URL do banco da prévia difere da de produção. Depois, trocar as 2 variáveis e aplicar as migrações no projeto novo.

## 3. Limite de requisições recomendado
Arquivo: [`contracts/vercel-waf.proposed.json`](../../contracts/vercel-waf.proposed.json). Teste: `web/tests/waf-contract.test.ts` (todo caminho aberto em `proxy.ts` precisa de regra própria).

Superfície sem sessão, por `proxy.ts`: só `POST /login`, leitura (GET/HEAD) de `/convite`, `/canal`, `/canal/entrada` e o trabalhador `/api/worker/email` (exige Bearer). Qualquer outro envio sem sessão é redirecionado ao login (303); por isso não há regra de envio público separada para convite ou canal.

| Regra | Alvo | Limite / janela (por IP) | Ação |
|---|---|---|---|
| login-envio | `POST /login` | 10 / 60 s | desafio; reincidência: negar 10 min |
| worker-sem-segredo | `/api/worker/email` sem `Authorization` | qualquer | negar |
| worker-volume | `/api/worker/email` | 30 / 60 s | negar |
| leitura-publica | GET/HEAD `/convite`, `/canal`, `/canal/entrada` | 120 / 60 s | desafio |
| envios-com-sessao | POST em qualquer caminho | 120 / 60 s | limitar (429) |
| piso-global | tudo | 300 / 60 s | desafio |
| CRS (gen, rce, sqli, xss) | — | — | hoje em registro; negar após 7 dias sem falso positivo |

Todas começam em modo de registro. O plano gratuito limita as regras personalizadas e de limite: se não couberem, aplicar na ordem da prioridade do arquivo. Complemento já existente, independente da hospedagem: contador por pessoa e por minuto no banco ([limite de envios](../onda-4/10-limite-de-envios.md)).

## Limitações reais
- A regra atual da Vercel ("Limite de envios por IP") só registra e não limita.
- Retenção de registros de 1 hora no plano gratuito: a observação de 7 dias exige amostragem periódica ou drenagem de logs.

## Como a Preview sem banco é homologada de verdade (2026-12-19)

`web/vercel.json` só constrói na Vercel os ramos que casam com `previa/**` (o resto não gera deployment). O ramo desta entrega, `previa-sem-backend`, **não casa** com esse padrão e por isso nunca gerou uma Preview. A solução preserva os dois nomes: `previa/sem-backend` é um ramo espelho, sempre no mesmo commit de `previa-sem-backend` (a PR continua apontando para `previa-sem-backend`). Nenhum ramo foi apagado nem renomeado, e nenhuma variável da Vercel foi alterada.

Homologação esperada na Preview resultante: (1) a faixa de demonstração aparece; (2) entrar com a sessão simulada funciona; (3) nenhuma gravação persiste (recarregar volta ao dado de fábrica); (4) nenhuma requisição sai para o domínio do Supabase (aba de rede); (5) ao esconder as variáveis `SUPABASE_*` o resultado é o mesmo. As variáveis `SUPABASE_URL` e `SUPABASE_PUBLISHABLE_KEY` do alvo Preview **só podem ser removidas depois dessa homologação e com autorização específica**.
