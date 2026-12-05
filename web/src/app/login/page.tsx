import type { Metadata } from "next";
import { redirect } from "next/navigation";
import { currentUser } from "@/lib/auth/session";
import { safeNextPath } from "@/lib/security/redirect";
import { LoginForm } from "./login-form";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Entrar · Bortys") };
}

export default async function LoginPage({
  searchParams,
}: {
  searchParams: Promise<{ next?: string | string[] }>;
}) {
  const next = safeNextPath((await searchParams).next);
  if (await currentUser()) redirect(next);
  const t = await getT();
  return (
    <main>
      <p className="brand-mark">Bortys</p>
      <h1>{t("Entrar na Bortys")}</h1>
      <div className="card">
        <LoginForm next={next} />
      </div>
      <p className="muted">{t("O acesso é criado por convite. Não há cadastro aberto.")}</p>
      <p className="muted">{t("Esqueceu a senha? Peça ao responsável da sua empresa para criar um novo convite.")}</p>
    </main>
  );
}
