import type { Metadata } from "next";
import { currentUser } from "@/lib/auth/session";
import { Invitation } from "./invitation";

export const metadata: Metadata = { title: "Convite · Bortys" };

export default async function InvitationPage() {
  const user = await currentUser();
  return (
    <main>
      <h1>Convite para a Bortys</h1>
      <Invitation email={user?.email ?? null} />
    </main>
  );
}
