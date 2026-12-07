"use server";

import { readFeatureDefault, readLifecycle, readRollout, readSuspension } from "@/lib/modules";
import { staffAct } from "../act";

const page = () => "/plataforma/modulos";

export async function setLifecycle(form: FormData): Promise<void> {
  await staffAct(form, readLifecycle, page, (supabase, request, reason) =>
    supabase.rpc("platform_set_module_lifecycle", {
      p_module: request.module,
      p_to: request.to,
      p_reason: reason,
      p_expected: request.from,
    }),
  );
}

export async function setRollout(form: FormData): Promise<void> {
  await staffAct(form, readRollout, page, (supabase, request, reason) =>
    supabase.rpc("platform_set_module_rollout", {
      p_module: request.module,
      p_rollout: request.rollout,
      p_reason: reason,
      p_expected: request.from,
    }),
  );
}

export async function setSuspension(form: FormData): Promise<void> {
  await staffAct(form, readSuspension, page, (supabase, request, reason) =>
    supabase.rpc("platform_suspend_module", {
      p_module: request.module,
      p_suspended: request.suspended,
      p_reason: reason,
    }),
  );
}

export async function setFeatureDefault(form: FormData): Promise<void> {
  await staffAct(form, readFeatureDefault, page, (supabase, request, reason) =>
    supabase.rpc("platform_set_feature_default", {
      p_feature: request.feature,
      p_default_on: request.on,
      p_reason: reason,
    }),
  );
}
