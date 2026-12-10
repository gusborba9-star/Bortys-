# Inventário de segurança dos serviços (Etapa 2A, 2026-12-10)

Só leitura. Nenhuma configuração externa foi alterada, nenhum teste mutou o banco hospedado, nenhum plano mudou.
Classes: **1** ativo e comprovado · **2** inativo, mas controlado por mecanismo interno comprovado · **3** inativo e sem controle compensatório · **4** depende de plano, credencial ou ação externa · **5** não verificável com o acesso atual.

**Limite de acesso desta sessão:** o host do Supabase (`*.supabase.co`) não é alcançável pelo shell (bloqueado pela rede da sessão; não contornado) e não há ferramenta de leitura da configuração de Auth. Por isso as configurações do GoTrue ficam em classe 5 até o responsável liberar o host (leitura pública de `/auth/v1/settings`, sem mutação) ou enviar captura do painel.

| # | Item | Classe | Evidência / motivo | Pendência e critério |
|---|---|---|---|---|
| 1 | Proteção contra senha vazada | **3 e 4** | Advisor `auth_leaked_password_protection` ativo (WARN); exige plano Pro; org é Free. A aplicação não define nem troca senha (só `signInWithPassword` e aceite de convite) | Upgrade autorizado + ativação; prova: advisor some. Não contornado |
| 2 | MFA da equipe da Bortys | 1 | `platform_*` exigem aal2 no banco (`test_authorization::test_platform_operations_require_staff_role_and_mfa`, `test_worker` aal2) | — |
| 3 | MFA de proprietárias/gestoras de empresa | 3 | Não há política aplicada; decisão do responsável (F1-4b) | Decisão + teste de aplicação |
| 4 | Cadastro público (signup do Auth) | 5 | Interface sem tela de cadastro e `/entrar` diz «Não há cadastro aberto» (declaração do app, não do Auth). Risco limitado: usuário sem vínculo não lê dado (RLS, `test_isolation`) | Leitura de `/auth/v1/settings` (`disable_signup`) |
| 5 | Confirmação de e-mail | 5 | Não lida. Acesso nasce por convite com token de uso único (`test_invitations`) | Idem |
| 6 | Limite de tentativas de login / abuso | 5 | O app não tem limite próprio; depende do limite padrão do Auth (declarado pelo fornecedor, não lido). WAF de requisições proposto e **não aplicado** (O2-8) | Leitura da configuração; WAF com autorização |
| 7 | Política de senha | 5 | App valida só e-mail ≤254 e senha ≤72 bytes; tamanho mínimo e complexidade são do Auth (não lidos) | Leitura |
| 8 | Recuperação de conta | 2 | Fluxo é novo convite pelo responsável da empresa (texto da tela de login); convite expira, uso único, não devolve privilégios antigos (`test_invitations`, `test_authorization`) | — |
| 9 | Duração e renovação de sessão | 5 | Cookie HttpOnly, `__Host-`, Secure, SameSite=Lax, sem `maxAge` no código (`web/src/lib/auth/cookies.ts`); expiração do token é do Auth (não lida) | Leitura da duração do JWT e do refresh |
| 10 | Segurança dos cookies/tokens no navegador | 1 | Código + `web/e2e/test_security`; token nunca em JS | — |
| 11 | Cabeçalhos HTTP da produção | 1 | Resposta real de `/entrar`: CSP com nonce e `strict-dynamic`, HSTS 2 anos, `X-Frame-Options: DENY`, `nosniff`, COOP/CORP, Permissions-Policy, Referrer-Policy | — |
| 12 | Proteção de deployment da Vercel | 1 (com efeito a reavaliar) | `get_project`: SSO protection ativa para **todos** os deployments; senha e IP confiável desligados. Efeito: o app não é público; coerente com «sem uso externo». Antes de piloto é decisão do responsável | Decisão antes do piloto |
| 13 | Regra WAF de limite | 4 | Proposta testada, não aplicada (F2-1) | Autorização expressa |
| 14 | Backup real e restauração | 4 | Só ensaio em banco descartável (F2-3); backups/PITR dependem do plano | Plano + restauração demonstrada |
| 15 | Preview × Produção no mesmo Supabase | 2 | Git auto-deploy desligado salvo `previa/**` (`web/vercel.json`); isolamento real é pago (F2-2) | Decisão do responsável |
| 16 | Segredos de cron/worker externos (e-mail, pagamentos) | 2 | Rotas `/api/worker/*` exigem segredo (comparação em tempo constante) e respondem 503 sem ele; recursos desligados; processamento real roda no banco (pg_cron) | — |
| 17 | Banco: RLS e funções `SECURITY DEFINER` | 1 | Advisors: RLS sem policy por desenho; funções executáveis por `authenticated` com checagem interna. O WARN de `anon` examinado em 2026-12-10 (catálogo, leitura): 5 funções, todas da superfície pública planejada (`public_profile`, `public_booking_slots`, `public_booking_status`, `request_public_booking`, `request_public_contact`); as de escrita têm isca (`p_trap`), consentimento e limite interno (erro 53400); testes `test_public_profile`, `test_public_contact` | Limite por IP real só com WAF (F2-1)
| 18 | Agendador do banco (pg_cron) | 1 | Leitura: 7 jobs ativos (outbox a cada minuto, e-mail a cada 5, lembretes a cada 15…), heartbeat do outbox com menos de 1 min de idade, 0 eventos pendentes ou mortos | — |

Divergências documentação × configuração efetiva: nenhuma encontrada nos itens verificáveis; os itens 4–7 e 9 permanecem sem confronto por falta de leitura.
