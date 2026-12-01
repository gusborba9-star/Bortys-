import type { Metadata } from "next";
import { currentUser } from "@/lib/auth/session";
import { Invitation } from "./invitation";
import { getT } from "@/lib/preferences.server";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Convite · Bortys") };
}

export default async function InvitationPage() {
  const user = await currentUser();
  const t = await getT();
  return (
    <main>
      <h1>{t("Convite para a Bortys")}</h1>
      <Invitation email={user?.email ?? null} />
    </main>
  );
}
