# ADR-0012 — Banco único provisório e entrega das migrações

- **Data:** 2026-12-01
- **Estado:** aprovado pelo responsável; implantado em 2026-12-01 ([conferência](../09-validacao-supabase.md))
- **Autoridade superior:** Blueprint, Roadmap, [ADR-0002](ADR-0002-stack-ambientes-deploy.md)
- **Altera:** a separação entre homologação e produção do ADR-0002, de forma provisória

## Contexto
Não há aplicação nem dado real. Manter um projeto descartável e outro definitivo duplica a instalação e a conferência sem proteger nada que exista hoje.

## Decisão
1. O projeto Supabase hoje chamado `bortys-teste` passa a ser o banco definitivo da Bortys. Só recebe dado sintético.
2. O banco só muda por migração versionada em `supabase/migrations`, aplicada pela integração do Supabase com o GitHub quando a mudança entra na `main`.
3. Ordem obrigatória: testes locais, inclusive ataques e sabotagens → CI no PostgreSQL 17 → merge → aplicação → conferência no banco (estrutura, permissões, avisos). Divergência interrompe a sequência.
4. Migração integrada não é editada; correção é migração nova. Comando destrutivo exige registro do risco e da volta (`tools/migration_check.py`).
5. Testes que apagam o modelo (`db/down.sql`, modo `reset`) não rodam nesse banco depois da primeira migração.

## Antes do primeiro dado real (todos obrigatórios)
- plano do Supabase com cópia de segurança e restauração testada;
- reinstalação limpa, sem dados sintéticos, com autorização do responsável;
- revisão independente de segurança da aplicação e do banco;
- revisão jurídica LGPD;
- decidir a separação de homologação e produção, retomando o ADR-0002;
- decidir o cadastro público de acessos (hoje ligado no projeto, sem aplicação).

## Consequências
Um erro de migração atinge o único banco: por isso a ordem acima e a volta por migração nova. A integração precisa de acesso do Supabase ao repositório, concedido pelo responsável.

## Evidência de aplicação (2026-12-06, leitura)
- Mecanismo: a integração Supabase↔GitHub aplica ao banco principal as migrações que entram na `main` (item 2 acima). Os fluxos do repositório (`app.yml`, `auditoria.yml`) só validam em bancos descartáveis: nenhum executa `db push` nem guarda token do Supabase.
- Conferência: `20261206130000_company_export` já constava em `supabase_migrations` com as funções criadas e `anon` sem execução, minutos depois da integração do PR #72. Este mecanismo aplica **sem passo manual**; torná-lo controlado (aplicar só após autorização) exige desligar a implantação automática na integração, no painel do Supabase, ação do responsável.
