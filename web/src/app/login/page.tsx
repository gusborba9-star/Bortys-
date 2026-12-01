import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { currentUser } from "@/lib/auth/session";
import { safeNextPath } from "@/lib/security/redirect";
import { LoginForm } from "./login-form";

export const metadata: Metadata = { title: "Entrar · Bortys" };

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[] }>;
}) {
  const next = safeNextPath((await searchParams).next);
  if (await currentUser()) redirect(next);
  return (
    <main>
      <h1>Entrar na Bortys</h1>
      <div className="card">
        <LoginForm next={next} />
      </div>
      <p className="muted">O acesso é criado por convite. Não há cadastro aberto.</p>
    </main>
  );
}
