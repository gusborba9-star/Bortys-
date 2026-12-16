import "server-only";

import { headers } from "next/headers";
import { readEmailEnv } from "@/lib/env";
import { safeOrigin } from "@/lib/links";

/** O endereço público: o APP_URL configurado ou, na falta, o do próprio pedido (https; http só na própria máquina). */
export async function publicOrigin(): Promise<string | null> {
  const incoming = await headers();
  const configured = safeOrigin(readEmailEnv(process.env).appUrl);
  const host = incoming.get("x-forwarded-host") ?? incoming.get("host");
  const proto = incoming.get("x-forwarded-proto") !== "https" && /^(localhost|127\.0\.0\.1)(:\d+)?$/.test(host ?? "") ? "http" : "https";
  return configured ?? safeOrigin(host ? `${proto}://${host}` : null);
}
