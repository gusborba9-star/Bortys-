import "server-only";

import { requireUser } from "@/lib/auth/session";
import { readFailed } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { Message } from "@/lib/i18n/translate";

export type ActivityPreset = {
  preset_key: string;
  version: number;
  title: string;
  description: string;
  applied_version: number;
  fields_count: number;
  services_count: number;
  has_update: boolean;
  can_apply: boolean;
};

export async function activityPresets(tenant: string): Promise<ActivityPreset[] | null> {
  await requireUser();
  const { data, error } = await (await createClient()).rpc("activity_presets_list", { p_tenant: tenant });
  if (error?.code === "42501") return null;
  if (error) throw await readFailed("activity_presets_list", error, "Não foi possível ler os modelos de atividade.");
  return (data ?? []) as ActivityPreset[];
}

export function activityPresetNotice(value: string | string[] | undefined): { text: Message; failed: boolean } | null {
  const code = Array.isArray(value) ? value[0] : value;
  const notices: Record<string, { text: Message; failed: boolean }> = {
    aplicado: { text: "Modelo de atividade aplicado. Campos e serviços foram adicionados sem sobrescrever suas configurações.", failed: false },
    negado: { text: "Seu acesso não permite aplicar modelos de atividade.", failed: true },
    invalido: { text: "Não foi possível aplicar esse modelo de atividade.", failed: true },
    falhou: { text: "O modelo não foi aplicado. Tente novamente ou procure o suporte.", failed: true },
  };
  return code && Object.hasOwn(notices, code) ? notices[code]! : null;
}
