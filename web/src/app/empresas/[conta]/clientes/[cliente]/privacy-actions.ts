"use server";

import { revalidatePath } from "next/cache";
import { redirect } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { isUuid } from "@/lib/invitations";
import { privacyFailure, readBirth, readGuardianConfirm, readGuardianEnd, readRegister, readRepresentation } from "@/lib/privacy";
import { reportFailure } from "@/lib/report";
import { createClient } from "@/lib/supabase/server";

const page = (tenant: string, customer: string) => `/empresas/${tenant}/clientes/${customer}`;

function back(tenant: string, customer: string, notice: string): never {
  revalidatePath(page(tenant, customer));
  redirect(`${page(tenant, customer)}?aviso=${notice}`);
}
function invalid(form: FormData): never {
  const tenant = form.get("tenant");
  const customer = form.get("customer");
  return redirect(isUuid(tenant) && isUuid(customer) ? `${page(tenant, customer)}?aviso=invalido` : "/");
}
const report = async (name: string, error: { code?: string }) => {
  if (error.code !== "42501" && error.code !== "22023" && error.code !== "23514") await reportFailure(name, error);
};

export async function saveBirth(form: FormData): Promise<void> {
  await requireUser();
  const input = readBirth(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("set_customer_birth_date", { p_tenant: input.tenant, p_customer: input.customer, p_birth: input.birth });
  if (error) await report("set_customer_birth_date", error);
  back(input.tenant, input.customer, error ? privacyFailure(error.code) : "nascimento");
}

export async function markRepresentation(form: FormData): Promise<void> {
  await requireUser();
  const input = readRepresentation(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("mark_legal_representation", { p_tenant: input.tenant, p_customer: input.customer, p_on: input.on });
  if (error) await report("mark_legal_representation", error);
  back(input.tenant, input.customer, error ? privacyFailure(error.code) : "curatela");
}

export async function confirmGuardian(form: FormData): Promise<void> {
  await requireUser();
  const input = readGuardianConfirm(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("confirm_guardian_document", { p_tenant: input.tenant, p_guardian: input.guardian });
  if (error) await report("confirm_guardian_document", error);
  back(input.tenant, input.customer, error ? privacyFailure(error.code) : "conferido");
}

export async function endGuardianship(form: FormData): Promise<void> {
  await requireUser();
  const input = readGuardianEnd(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("end_guardianship", { p_tenant: input.tenant, p_customer: input.customer });
  if (error) await report("end_guardianship", error);
  back(input.tenant, input.customer, error ? privacyFailure(error.code) : "encerrado");
}

export async function registerCounterRequest(form: FormData): Promise<void> {
  await requireUser();
  const input = readRegister(form);
  if (!input) invalid(form);
  const { error } = await (await createClient()).rpc("register_data_request", {
    p_tenant: input.tenant,
    p_customer: input.customer,
    p_kind: input.kind,
    p_note: input.note,
  });
  if (error) await report("register_data_request", error);
  back(input.tenant, input.customer, error ? privacyFailure(error.code) : "registrado");
}
