"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import {
  CHANGEABLE,
  INVITE_INVALID,
  inviteError,
  isUuid,
  noticeFor,
  readAccountantInvite,
  readDeadline,
  readInvite,
} from "@/lib/invitations";
import { readAssignment } from "@/lib/roles";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";
import type { InviteState } from "./state";

export async function createInvitation(_previous: InviteState, form: FormData): Promise<InviteState> {
  await requireUser();
  const request = readInvite(form);
  if (!request) return { error: INVITE_INVALID, created: null };
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("create_invitation", {
    p_tenant: request.tenant,
    p_email: request.email,
    p_role: request.role,
    p_unit: request.unit,
    p_days: request.days,
  });
  const row = (data as { invitation_token: string; invitation_expires_at: string }[] | null)?.[0];
  if (error || !row) {
    await reportFailure("create_invitation", error ?? {});
    return { error: inviteError(error?.code), created: null };
  }
  revalidatePath(`/empresas/${request.tenant}/acessos`);
  // o código só existe nesta resposta: o banco guarda o resumo dele
  return {
    error: "",
    created: { email: request.email, token: row.invitation_token, expires: row.invitation_expires_at },
  };
}

export async function changeAccess(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const member = form.get("member");
  const status = CHANGEABLE.find((allowed) => allowed === form.get("status"));
  if (!isUuid(tenant) || !isUuid(member) || !status) redirect("/");
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_membership_status", {
    p_tenant: tenant,
    p_membership: member,
    p_status: status,
  });
  if (error) await reportFailure("set_membership_status", error);
  redirect(`/empresas/${tenant}/acessos?aviso=${error ? noticeFor(error.code) : "feito"}`);
}

export async function giveRole(form: FormData): Promise<void> {
  await requireUser();
  const request = readAssignment(form);
  if (!request) redirect("/");
  const supabase = await createClient();
  const { error } = await supabase.rpc("assign_role", {
    p_tenant: request.tenant,
    p_membership: request.member,
    p_role: request.role,
    p_unit: request.unit,
  });
  if (error) await reportFailure("assign_role", error);
  redirect(`/empresas/${request.tenant}/acessos?aviso=${error ? noticeFor(error.code) : "feito"}`);
}

export async function takeRole(form: FormData): Promise<void> {
  await requireUser();
  const tenant = form.get("tenant");
  const assignment = form.get("assignment");
  if (!isUuid(tenant) || !isUuid(assignment)) redirect("/");
  const supabase = await createClient();
  const { error } = await supabase.rpc("unassign_role", { p_tenant: tenant, p_assignment: assignment });
  if (error) await reportFailure("unassign_role", error);
  redirect(`/empresas/${tenant}/acessos?aviso=${error ? noticeFor(error.code) : "feito"}`);
}

export async function inviteAccountant(_previous: InviteState, form: FormData): Promise<InviteState> {
  await requireUser();
  const request = readAccountantInvite(form);
  if (!request) return { error: INVITE_INVALID, created: null };
  const supabase = await createClient();
  const { data, error } = await supabase.rpc("invite_accountant", {
    p_tenant: request.tenant,
    p_email: request.email,
    p_days: request.days,
    p_access_days: request.accessDays,
  });
  const row = (data as { invitation_token: string; invitation_expires_at: string }[] | null)?.[0];
  if (error || !row) {
    await reportFailure("invite_accountant", error ?? {});
    return { error: inviteError(error?.code), created: null };
  }
  revalidatePath(`/empresas/${request.tenant}/acessos`);
  return {
    error: "",
    created: { email: request.email, token: row.invitation_token, expires: row.invitation_expires_at },
  };
}

export async function changeDeadline(form: FormData): Promise<void> {
  await requireUser();
  const request = readDeadline(form);
  if (!request) redirect("/");
  const supabase = await createClient();
  const { error } = await supabase.rpc("set_access_deadline", {
    p_tenant: request.tenant,
    p_member: request.member,
    p_days: request.days,
  });
  if (error) await reportFailure("set_access_deadline", error);
  redirect(`/empresas/${request.tenant}/acessos?aviso=${error ? noticeFor(error.code) : "feito"}`);
}
