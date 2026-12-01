import { getT } from "@/lib/preferences.server";

/** O motivo de toda ação da equipe: fica na trilha de auditoria com o nome de quem agiu. */
export async function Reason() {
  const t = await getT();
  return (
    <label>
      {t("Motivo")}
      <textarea name="reason" minLength={5} maxLength={2000} rows={2} autoComplete="off" required />
    </label>
  );
}
