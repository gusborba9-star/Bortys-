import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { WEEKDAYS } from "@/lib/availability";
import { myAccounts } from "@/lib/data/access";
import { tenantZone } from "@/lib/data/operations";
import { agendaSetup } from "@/lib/data/profile";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { addAbsence, removeAbsence, saveResource, savePolicy, saveServiceMode, saveUnitHours } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Disponibilidade · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const NOTICES = {
  salvo: ["Salvo.", false],
  invalido: ["Confira os dados: não foi possível salvar.", true],
  sem_permissao: ["Seu acesso não permite alterar a agenda.", true],
  sem_direito: ["O agendamento público não está liberado para esta empresa.", true],
} as const;

type Hours = { weekday: number; opens: string; closes: string }[];

export default async function AvailabilityPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units[0];
  if (!unit) notFound();
  const setup = await agendaSetup(account.id, unit.id);
  if (!setup) notFound();
  const tz = await tenantZone(account.id);
  const code = one(query.aviso);
  const notice = code && Object.hasOwn(NOTICES, code) ? NOTICES[code as keyof typeof NOTICES] : null;
  const policy = setup.policy;
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="unit" value={unit.id} />
    </>
  );
  const hoursFields = (rows: Hours) =>
    WEEKDAYS.map((name, weekday) => {
      const row = rows.find((r) => r.weekday === weekday);
      return (
        <div key={name} className="actions">
          <span>{t(name)}</span>
          <input type="time" name={`h${weekday}_open`} defaultValue={row?.opens ?? ""} aria-label={`${t(name)} ${t("abre")}`} />
          <input type="time" name={`h${weekday}_close`} defaultValue={row?.closes ?? ""} aria-label={`${t(name)} ${t("fecha")}`} />
        </div>
      );
    });
  const clock = new Intl.DateTimeFormat(t.locale, { timeZone: tz, dateStyle: "short", timeStyle: "short" });
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/agenda?unidade=${unit.id}`}>{t("Voltar")}</Link>
      </p>
      <h1>{t("Disponibilidade e reserva pública")}</h1>
      <p className="muted">
        {account.name} · {unit.name} · {tz}
      </p>
      {notice ? (
        <p role={notice[1] ? "alert" : "status"} className={notice[1] ? "error" : "ok"}>
          {t(notice[0])}
        </p>
      ) : null}

      <section className="card" aria-label={t("Regras da reserva pública")}>
        <h2>{t("Regras da reserva pública")}</h2>
        <p className="muted">{t("Sem estas regras o canal fica desligado. O modo de cada serviço pode ser diferente do padrão.")}</p>
        <form action={savePolicy} className="stack">
          {hidden}
          <label>
            {t("Modo padrão")}
            <select name="mode" defaultValue={policy?.default_mode ?? "request"}>
              <option value="request">{t("Solicitar atendimento (a empresa decide)")}</option>
              <option value="book">{t("Reservar horário (a empresa confirma)")}</option>
            </select>
          </label>
          <label>
            {t("Validade da reserva pendente (minutos)")}
            <input type="number" name="hold" min={5} max={1440} defaultValue={policy?.hold_minutes ?? 120} required />
          </label>
          <label>
            {t("Antecedência mínima (minutos)")}
            <input type="number" name="notice" min={0} max={20160} defaultValue={policy?.min_notice_min ?? 120} required />
          </label>
          <label>
            {t("Antecedência máxima (dias)")}
            <input type="number" name="advance" min={1} max={365} defaultValue={policy?.max_advance_days ?? 60} required />
          </label>
          <label>
            {t("Intervalo entre horários oferecidos (minutos)")}
            <input type="number" name="step" min={5} max={240} defaultValue={policy?.slot_step_min ?? 30} required />
          </label>
          <button type="submit" className="primary">
            {t("Salvar regras")}
          </button>
        </form>
      </section>

      {policy ? (
        <section className="card" aria-label={t("Modo por serviço")}>
          <h2>{t("Modo por serviço")}</h2>
          <ul className="stack">
            {setup.services.map((s) => (
              <li key={s.id}>
                <form action={saveServiceMode} className="actions">
                  {hidden}
                  <input type="hidden" name="item" value={s.id} />
                  <strong>{s.name}</strong>
                  <select name="mode" defaultValue={s.mode ?? ""} aria-label={s.name}>
                    <option value="">{t("Usar o padrão")}</option>
                    <option value="off">{t("Não aparece para agendar")}</option>
                    <option value="request">{t("Solicitar atendimento")}</option>
                    <option value="book">{t("Reservar horário")}</option>
                  </select>
                  <button type="submit">{t("Salvar")}</button>
                </form>
              </li>
            ))}
          </ul>
        </section>
      ) : null}

      <section className="card" aria-label={t("Funcionamento da unidade")}>
        <h2>{t("Funcionamento da unidade")}</h2>
        <p className="muted">{t("Se a unidade informar horários, ninguém é oferecido fora deles. Em branco, vale só a escala de cada profissional.")}</p>
        <form action={saveUnitHours} className="stack">
          {hidden}
          {hoursFields(setup.unit_hours)}
          <button type="submit">{t("Salvar funcionamento")}</button>
        </form>
      </section>

      {setup.resources.map((r) => (
        <section key={r.id} className="card" aria-label={r.name}>
          <h2>{r.name}</h2>
          <form action={saveResource} className="stack">
            {hidden}
            <input type="hidden" name="resource" value={r.id} />
            <label>
              {t("Nome mostrado ao público (vazio = não aparece)")}
              <input name="label" maxLength={60} defaultValue={r.public_label ?? ""} />
            </label>
            <fieldset>
              <legend>{t("Serviços que atende")}</legend>
              {setup.services.map((s) => (
                <label key={s.id} className="check">
                  <input type="checkbox" name="items" value={s.id} defaultChecked={r.items.includes(s.id)} />
                  {s.name}
                </label>
              ))}
            </fieldset>
            <fieldset>
              <legend>{t("Escala semanal")}</legend>
              {hoursFields(r.hours)}
            </fieldset>
            <button type="submit" className="primary">
              {t("Salvar profissional")}
            </button>
          </form>
        </section>
      ))}

      <section className="card" aria-label={t("Ausências e bloqueios")}>
        <h2>{t("Ausências e bloqueios")}</h2>
        <ul className="stack">
          {setup.absences.map((a) => (
            <li key={a.id}>
              {clock.format(new Date(a.starts_at))} – {clock.format(new Date(a.ends_at))} ·{" "}
              {a.resource_id ? (setup.resources.find((r) => r.id === a.resource_id)?.name ?? "") : t("Unidade inteira")}
              {a.reason ? ` · ${a.reason}` : ""}
              <form action={removeAbsence} className="inline">
                {hidden}
                <input type="hidden" name="id" value={a.id} />
                <button type="submit" className="ghost">
                  {t("Remover")}
                </button>
              </form>
            </li>
          ))}
        </ul>
        <form action={addAbsence} className="stack">
          {hidden}
          <label>
            {t("Quem")}
            <select name="resource" defaultValue="">
              <option value="">{t("Unidade inteira (feriado, obra)")}</option>
              {setup.resources.map((r) => (
                <option key={r.id} value={r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("De")}
            <input type="date" name="from" required />
          </label>
          <label>
            {t("Até (inclusive)")}
            <input type="date" name="until" required />
          </label>
          <label>
            {t("Motivo")}
            <input name="reason" maxLength={120} />
          </label>
          <button type="submit">{t("Adicionar ausência")}</button>
        </form>
      </section>
    </main>
  );
}
