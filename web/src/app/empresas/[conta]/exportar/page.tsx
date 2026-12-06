import type { Metadata } from "next";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { mySupportAccess } from "@/lib/data/support";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Cópia dos dados da empresa · Bortys") };
}

export default async function CompanyExportPage({ params }: { params: Promise<{ conta: string }> }) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  // só a proprietária: a leitura do acesso do suporte devolve nulo para as demais
  if ((await mySupportAccess(account.id)) === null) notFound();
  return (
    <main>
      <h1>{t("Cópia dos dados da empresa")}</h1>
      <p className="muted">{account.name}</p>
      <section className="card" aria-label={t("O que vem na cópia")}>
        <h2>{t("O que vem na cópia")}</h2>
        <p>
          {t("Tudo o que a empresa tem na Bortys: cadastro de clientes, agenda, orçamentos, ordens, estoque, financeiro, canal do cliente, equipe e papéis, consentimentos, pedidos de dados e o histórico de auditoria.")}
        </p>
        <p className="muted">
          {t("Ficam de fora, de propósito: credenciais (códigos e chaves de acesso), o CPF e o IP declarados por responsáveis legais, filas técnicas de envio e controles internos da plataforma.")}
        </p>
      </section>
      <section className="card" aria-label={t("Como usar o arquivo")}>
        <h2>{t("Como usar o arquivo")}</h2>
        <p>
          {t("O arquivo é de texto, uma linha por registro (JSON). A primeira linha descreve a cópia e a última diz se ela veio completa. Cada seção termina com a contagem esperada: se os números não baterem, alguém alterou dados durante a cópia e você pode baixar de novo.")}
        </p>
        <p className="muted">{t("A cópia contém dados pessoais de clientes e da equipe. Guarde o arquivo em local protegido e apague-o quando não precisar mais. Cada cópia fica registrada na auditoria.")}</p>
        <p>
          <a href={`/empresas/${account.id}/exportar/baixar`} download>
            {t("Baixar a cópia completa")}
          </a>
        </p>
      </section>
    </main>
  );
}
