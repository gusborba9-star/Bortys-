# Etapa B — Roteiro de conferências manuais

Objetivo: levantar no painel o que as ferramentas da sessão não leem (integração, Preview, backups, Auth, Storage) para fechar o [plano de nivelamento](NIVELAMENTO_PLANO_TECNICO.md). Este roteiro não altera nada e não substitui a homologação. Contexto técnico: relatório da Etapa A (`ETAPA_A_COMPATIBILIDADE.md`, registrado em PR própria).

Duração estimada: 15 a 20 minutos.

**Regras.** Só olhar e anotar. Não salvar, ligar, desligar, apagar nem restaurar nada. Não copiar chaves, senhas ou tokens. O único valor a anotar é o **ref do projeto** (trecho antes de `.supabase.co`), que não é segredo. O projeto do Bortys é `bortys-teste` (ref iniciado em `hexap…`); a organização tem outro projeto, de outro produto (ref iniciado em `filsj…`). Os refs completos ficam fora do repositório, que é público.

## 1. Supabase: integração com o GitHub e aplicação automática de migrations
- **Onde:** Supabase → projeto `bortys-teste` → Project Settings → Integrations → GitHub. Se não achar, Database → Branches e Project Settings → Branching. No GitHub: Settings do repositório → Integrations → GitHub Apps → app "Supabase".
- **Conferir:** repositório conectado (esperado `gusborba9-star/Bortys-`); branch de produção do Git (esperado `main`); diretório de trabalho; se existe opção de deploy automático ("Deploy to production" ou equivalente) e se está ligada; se o branching automático está ligado; data de instalação do app.
- **Registrar:** repositório, branch, deploy automático (ligado/desligado), branching (ligado/desligado), data de instalação.

## 2. Vercel: destino das variáveis de Preview
- **Onde:** Vercel → projeto `bortys` → Settings → Environment Variables, filtro "Preview"; depois "Production".
- **Conferir:** em `SUPABASE_URL`, ler só o endereço (`https://<ref>.supabase.co`) nos dois ambientes. Não abrir nem copiar `SUPABASE_PUBLISHABLE_KEY`. Conferir também Settings → Git (Ignored Build Step) e Settings → Deployment Protection.
- **Registrar:** ref do Preview e ref de Production, e se cada um é igual ao do `bortys-teste`, igual ao do outro projeto ou diferente de ambos.
- **Regra de decisão:** se não for possível comprovar que o Preview **não escreve** no banco de produção, os previews permanecem bloqueados até a correção (ver o plano, passo 2).

## 3. Supabase: backups, PITR e recuperação
- **Onde:** Supabase → `bortys-teste` → Database → Backups (abas Scheduled backups e Point in time); plano em Organization settings → Billing.
- **Conferir:** plano da organização; backups diários com datas; PITR ativo e janela de retenção; se a restauração está disponível (não clicar).
- **Registrar:** plano, data do backup diário mais recente, retenção em dias, PITR sim/não e janela.
- **Regra de decisão:** backup listado não basta. Antes de qualquer deploy é preciso evidência de backup recente **e** um procedimento de restauração verificável (ver o plano, passo 3). A cópia da Bortys (`tools/backup.py`) já foi restaurada e conferida em banco novo; a cópia das contas é a do plano do Supabase.

## 4. Supabase Auth: configuração essencial
- **Onde:** Authentication → Sign In / Providers; URL Configuration; Emails (SMTP Settings); Sessions; Attack Protection.
- **Conferir:** provedores ligados (esperado só e-mail); confirmação de e-mail ligada; cadastro livre; tamanho mínimo da senha; Site URL e Redirect URLs (esperado só o domínio de produção; sem curinga amplo; sem localhost em produção); SMTP próprio ou padrão; duração do token e da sessão; CAPTCHA e limite de tentativas; proteção contra senha vazada.
- **Registrar:** cada item como ligado/desligado ou valor; Site URL; lista de Redirect URLs.

## 5. Storage
- **Onde:** Storage → Files, Storage → Policies, Storage → Settings.
- **Conferir:** número de buckets (medido por consulta: 0, com 0 objetos); bucket público; limite global de tamanho de arquivo; políticas.
- **Registrar:** "0 buckets, nenhuma política" ou a lista.

Devolver as anotações em texto, um item por linha. Itens não conferidos continuam como pendência aberta; nenhum deles é tratado como aprovado por omissão.
