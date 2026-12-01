import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { platformRole, secondFactor } from "@/lib/data/security";
import { mfaNotice } from "@/lib/mfa";
import { CodeForm } from "./code-form";
import { Enroll } from "./enroll";

export const metadata: Metadata = { title: "Segundo fator · Bortys" };

export default async function SecurityPage({
  searchParams,
}: {
  searchParams: Promise<{ aviso?: string | string[]; fator?: string | string[] }>;
}) {
  await requireUser();
  // só a equipe da Bortys usa segundo fator por enquanto; para o resto a página não existe
  if ((await platformRole()) === null) notFound();
  const factor = await secondFactor();
  const query = await searchParams;
  const message = mfaNotice(query.aviso);
  // código errado durante o cadastro: o formulário volta para o mesmo cadastro, sem mostrar a chave
  const retry = factor.unfinished.find((id) => id === query.fator);
  return (
    <main>
      <p>
        <Link href="/">Voltar às contas</Link>
      </p>
      <h1>Segundo fator</h1>
      {message ? (
        <p role="status" className={message.failed ? "card error" : "card"}>
          {message.text}
        </p>
      ) : null}
      <div className="card">
        {factor.active && factor.confirmed ? (
          <>
            <p>Ativo e confirmado nesta sessão.</p>
            <p>
              <Link href="/plataforma" prefetch={false}>
                Abrir o painel da Bortys
              </Link>
            </p>
          </>
        ) : factor.active ? (
          <>
            <p>Digite o código do seu aplicativo autenticador para liberar as operações da plataforma.</p>
            <CodeForm factor={factor.active} />
          </>
        ) : (
          <>
            <p>As operações da plataforma exigem um código do aplicativo autenticador, além da senha.</p>
            {retry ? <CodeForm factor={retry} /> : null}
            <Enroll />
          </>
        )}
      </div>
      <p className="muted">Perdeu o aparelho? A troca é feita por quem administra o projeto de autenticação.</p>
    </main>
  );
}
