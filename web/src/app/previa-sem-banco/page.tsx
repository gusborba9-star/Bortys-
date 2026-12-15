import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { backendDisabled } from "@/lib/env";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Prévia sem banco · Bortys"), robots: { index: false, follow: false } };
}

/** Só existe onde o banco está desligado (Preview). Em Production e no desenvolvimento a rota não existe. Nenhuma consulta. */
export default async function PreviaSemBancoPage() {
  if (!backendDisabled(process.env)) notFound();
  const t = await getT();
  return (
    <main>
      <p className="brand-mark">Bortys</p>
      <h1>{t("Prévia sem banco de dados")}</h1>
      <div className="card">
        <p>{t("Este endereço é uma prévia de revisão de código. Não está ligado a nenhum banco de dados, nem ao banco oficial: não há entrada, cadastro, dados nem envio de e-mail ou cobrança.")}</p>
        <p>{t("Indisponível aqui: entrar, telas de empresa, clientes, agenda, vendas, finanças, carteira, estoque, anexos, e-mail e pagamentos.")}</p>
        <p>{t("A validação funcional (banco, permissões, módulos e integrações) é feita no ambiente isolado de desenvolvimento, com dados sintéticos.")}</p>
      </div>
    </main>
  );
}
