# Plano técnico de nivelamento: GitHub × Supabase × Vercel

Estado de partida (medido em 2026-12-12): `main` `88eca6df1dd0567b3e79043d8d69ab8ec02fb4e1`; produção na Vercel no commit `89dcb5f` (38 commits atrás da `main`); banco hospedado com 71 migrations, alinhado à `main`. O roteiro das conferências manuais está em [ETAPA_B_ROTEIRO_MANUAL.md](ETAPA_B_ROTEIRO_MANUAL.md). A compatibilidade técnica foi validada **preliminarmente** na Etapa A (relatório registrado em PR própria); isso não é homologação.

Nada deste plano é executado sem a autorização indicada. Cada passo só começa quando o anterior tem a evidência de saída registrada.

## Políticas

**P1. Código e migrations separados (recomendada).** O merge de código na `main` e a aplicação de migrations no banco hospedado são atos distintos, com autorização e registro independentes: quem autoriza o merge não autoriza, por isso, a aplicação. Hoje o merge com migration pode aplicá-la sozinho (hipótese forte, a confirmar na Etapa B). A recomendação é desligar a aplicação automática e aplicar de forma controlada e rastreável, com versão, hora, autor e conferência posterior. A decisão é do responsável; se adotada, atualizar o ADR-0012 e o `CLAUDE.md` em PR documental.

**P2. Preview não escreve no banco de produção.** Preview só pode apontar para banco descartável ou ficar bloqueado. Se o isolamento não puder ser comprovado, os previews permanecem bloqueados até a correção.

**P3. Rollback é candidato, não garantia.** O deploy anterior só pode ser promovido depois de verificar compatibilidade de dados, contratos e funções com o estado atual do banco naquele momento (ver o passo 6).

**P4. Smoke não é homologação.** Smoke test inicial verifica que o sistema sobe e lê; homologação funcional verifica, funcionalidade por funcionalidade, que o comportamento esperado acontece. Os 30 minutos sem erros de runtime são apenas um **gate operacional inicial**.

## Sequência

### 1. Confirmar a governança de migrations
- **Quem:** você (conferência no painel) e decisão.
- **Ação:** registrar o estado da integração (Etapa B, item 1). Decidir entre manter a aplicação automática com portões ou adotar P1.
- **Saída:** decisão escrita; ADR e documentos coerentes com ela; se P1, uma migration de teste não aplica sozinha.

### 2. Garantir o isolamento entre Preview e produção
- **Quem:** você (conferência) e autorização para qualquer mudança de variável.
- **Ação:** comparar os refs de Preview e Production (Etapa B, item 2). Se o Preview puder escrever no banco de produção, ou se não for possível provar o contrário, manter os previews bloqueados (P2) e corrigir: apontar o Preview para um banco descartável ou desativar os previews (`previa/**` em `web/vercel.json`).
- **Saída:** ref do Preview diferente do de produção, ou previews comprovadamente bloqueados.

### 3. Confirmar a recuperação do banco
- **Quem:** você (conferência) e Claude (procedimento).
- **Ação:** registrar plano, backup mais recente e PITR (Etapa B, item 3). Exigir, **antes do deploy**, evidência de backup recente e um procedimento de restauração verificável: restaurar em banco novo e conferir (como já feito com `tools/backup.py` para os dados da Bortys), sem tocar no banco hospedado.
- **Saída:** data do último backup, janela de PITR e restauração de teste conferida. Sem isso, não há deploy.

### 4. Selecionar o SHA de produção
- **Quem:** Claude propõe; você aprova.
- **Ação:** congelar o SHA da `main` vigente. Qualquer commit novo depois do congelamento exige repetir o passo 5.
- **Saída:** SHA e data registrados.

### 5. Executar os testes finais obrigatórios
- **Quem:** Claude.
- **Ação:** CI verde no SHA (suíte PG17, Supabase real, ataques no navegador, sabotagens, travas, Gitleaks); `npm run build`; `drift_check` (ledger e comparação, só SELECT) contra o hospedado; `secret_scan`. Teste da aplicação antiga contra Supabase real só se o ambiente permitir; senão, permanece como risco aceito e registrado.
- **Saída:** todos os checks verdes no SHA; ledger igual ao repositório; fingerprint 8 de 8.

### 6. Preparar deploy manual e rollback
- **Quem:** deploy exige sua autorização específica e atual.
- **Ação:** anotar o deploy atual de produção (`dpl_3b7q…`, commit `89dcb5f`) como **candidato** a rollback. Antes de qualquer promoção dele, verificar compatibilidade com o estado do banco **naquele momento**: dados gravados desde então, contratos de RPC e funções alteradas, constraints e colunas. Hoje o schema só cresceu em relação ao app antigo, e isso foi validado preliminarmente; novas migrations ou dados da carteira podem mudar essa conclusão. Confirmar que as variáveis de produção estão presentes (só nomes) e definir a janela.
- **Saída:** deploy READY com commit igual ao SHA do passo 4; alias de produção apontando para ele; verificação de rollback registrada.

### 7. Smoke tests e homologação integrada
- **Smoke inicial (gate operacional):** login, lista de empresas, leitura isolada entre duas empresas, painel de módulos; zero erros de runtime por 30 minutos. Isso libera começar a homologação; não a substitui.
- **Homologação funcional:** por funcionalidade (carteira do cliente, materiais da ordem de serviço, núcleo adaptativo), com dado sintético, contra o critério de aceite de cada uma. Cada funcionalidade termina registrada como homologada ou pendente, e o Roadmap é atualizado. Só depois disso se fala em liberação para uso real.

**Parar e voltar atrás se:** erro de runtime recorrente após o deploy, leitura entre empresas fora do esperado, ou migration inesperada aplicada.
