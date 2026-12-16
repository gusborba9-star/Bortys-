-- Reversão da migration 20261215120000 (modalidades do Solo e medição de uso). NÃO está em supabase/migrations: nunca roda sozinha.
-- Só deve ser usada com autorização e se houver defeito concreto. Remove apenas o que a migration criou; nenhuma tabela
-- anterior foi alterada. ATENÇÃO: apaga o histórico de trocas e o ledger de uso; exporte antes se houver dado real.
drop function if exists public.platform_modality_preview(uuid, text), public.platform_set_modality(uuid, text, text, boolean),
  public.platform_tenant_modality(uuid), public.platform_set_modality_limits(text, int, int, int, text),
  public.platform_set_allowance(text, text, int, text), public.platform_upsert_addon(text, text, text, text, text, int, boolean, text),
  public.platform_grant_addon(uuid, text, timestamptz, text), public.platform_revoke_addon(uuid, text),
  public.platform_grant_credits(uuid, text, text, int, timestamptz, text, text),
  public.platform_set_meter_terms(uuid, text, int, int, text), public.my_usage(uuid), public.platform_tenant_usage(uuid);
drop function if exists app.modality_plan(uuid, text), app.usage_report(uuid, text), app.release_usage(uuid), app.settle_usage(uuid),
  app.reserve_usage(uuid, text, int, text, text), app.usage_buckets(uuid, text), app.usage_sync_cycle(uuid, text),
  app.usage_cycle(timestamptz), app.modality_closed(text);
drop table if exists public.usage_ledger, public.usage_reservations, public.tenant_meter_terms, public.tenant_addons,
  public.tenant_modality_history, public.tenant_modality, public.addons, public.modality_allowances, public.usage_meters,
  public.modality_modules, public.modalities;
drop function if exists app.guard_usage_reservation(), app.guard_usage_history();
