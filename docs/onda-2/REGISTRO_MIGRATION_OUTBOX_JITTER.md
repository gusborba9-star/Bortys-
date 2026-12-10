# Registro da migration 20261210001226 (jitter do outbox) — verificação de 2026-12-10

**Houve alteração de comportamento no Supabase hospedado (compartilhado por Preview e Produção) sem deploy da aplicação na Vercel.** A partir da aplicação, a espera entre tentativas de eventos do outbox ganhou variação de 0 a 25%.

| Verificação | Resultado |
|---|---|
| Versão e nome no histórico hospedado | `20261210001226` / `outbox_backoff_jitter` (único novo item; 63 = 63 arquivos) |
| Conteúdo aplicado × arquivo | Mesmo texto: hash md5 `d67eec7fcfcfaf3761a2798de7e3616e` do texto aplicado (`supabase_migrations.schema_migrations`) e do arquivo sem comentários |
| Definição atual de `public.worker_fail_event` | Igual à da migration (`pg_get_functiondef`, só leitura) |
| Segurança | `SECURITY DEFINER`, `search_path = ''`, dono `postgres`; ACL `{postgres=X, bortys_worker=X}`; `anon`, `authenticated` e `public` **sem** execução |
| Compatibilidade com a aplicação em produção (`89dcb5f`) | A aplicação não chama a função (0 ocorrências em `web/src`); só o executor do outbox dentro do banco a usa. Mesma assinatura e retorno |
| Procedimento que autorizou a aplicação | Diretriz executiva do responsável (2026-12-06): permite aplicar migrations no Supabase existente depois de validação local e de forma explícita e rastreável. Validação local: `test_events_audit`, `test_worker`; conferência posterior em leitura. **A partir de agora**, por instrução de 2026-12-10, toda alteração no hosted exige autorização específica |
| Rollback | `supabase/rollbacks/20261210001226_outbox_backoff_jitter.down.sql` (fora de `migrations`, nunca roda sozinho). Executabilidade provada por `test_the_documented_rollback_of_the_jitter_runs_and_restores_the_exact_wait` (aplica o script, mede a espera de 2 s exatos e confere as permissões) |
| Reversão | **Não recomendada**: nenhum risco ou defeito concreto; a mudança é monotônica (espera entre 1× e 1,25× a anterior, mesmo teto) |
