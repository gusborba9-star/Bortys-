import type { ProviderAdapter } from "./contract";
import { simulatorAdapter } from "./simulator";

/** Um novo provedor entra aqui, com o próprio adaptador; o resto do sistema não muda. */
const ADAPTERS: Record<string, ProviderAdapter> = {
  [simulatorAdapter.id]: simulatorAdapter,
  fiscal_sim: { ...simulatorAdapter, id: "fiscal_sim" },
};

export function adapterFor(provider: string): ProviderAdapter | undefined {
  return Object.hasOwn(ADAPTERS, provider) ? ADAPTERS[provider] : undefined;
}

/**
 * O banco guarda só a referência do segredo (nunca o valor). A referência vira variável de ambiente por nome fixo:
 * nada que venha do banco ou da requisição escolhe qual variável é lida.
 */
export function resolveSecret(secretRef: string, env: Record<string, string | undefined>): string | undefined {
  if (secretRef === "cofre/simulador") return env.PAYMENTS_SIMULATOR_SECRET?.trim() || undefined; // gitleaks:allow (nome da variável, não valor)
  return undefined;
}
