import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { memberNames } from "@/lib/data/customers";
import { careTemplates, followupMetrics, followupQueue } from "@/lib/data/followups";
import { personLabel } from "@/lib/customers";
import { KINDS, KIND_LABEL, MAX_STEPS, OUTCOMES, OUTCOME_LABEL, followupNotice, kindLabel } from "@/lib/followups";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import { finishTask, reassignTask, saveTemplate, setTemplateActive } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Acompanhamento · Bortys") };
}

const STATE: Record<string, "Atrasada" | "Para hoje" | "Em breve"> = { overdue: "Atrasada", today: "Para hoje", upcoming: "Em breve" };

export default async function FollowupPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[]; todos?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const all = (Array.isArray(query.todos) ? query.todos[0] : query.todos) === "1";
  const [rows, templates, metrics, names] = await Promise.all([
    followupQueue(account.id, all ? "all" : "mine"),
    careTemplates(account.id),
    followupMetrics(account.id, 90),
    memberNames(account.id),
  ]);
  if (rows === null) notFound();
  const message = followupNotice(Array.isArray(query.aviso) ? query.aviso[0] : query.aviso);
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar")}</Link>
      </p>
      <h1>{t("Acompanhamento")}</h1>
      <p className="muted">{account.name}</p>
      {message ? <p role={message.failed ? "alert" : "status"}>{t(message.text)}</p> : null}
      <section className="card" aria-label={t("Fila de trabalho")}>
        <h2>{t("Fila de trabalho")}</h2>
        <p className="actions">
          <Link href={`/empresas/${account.id}/acompanhamento`}>{t("Só as minhas")}</Link>
          <Link href={`/empresas/${account.id}/acompanhamento?todos=1`}>{t("Todas que eu enxergo")}</Link>
        </p>
        {rows.length === 0 ? (
          <p className="muted">{t("Nenhuma tarefa aberta.")}</p>
        ) : (
          <ul>
            {rows.map((row) => {
              const label = kindLabel(row.kind);
              return (
                <li key={row.task_id}>
                  <strong>{t(STATE[row.state] ?? "Em breve")}</strong> · {row.due_on} ·{" "}
                  <Link href={`/empresas/${account.id}/clientes/${row.customer_id}`}>{row.customer}</Link> — {row.title}{" "}
                  <span className="muted">{label ? `· ${t(label)}` : ""}</span>
                  <form action={finishTask} className="stack">
                    {hidden}
                    <input type="hidden" name="task" value={row.task_id} />
                    <label>
                      {t("Como foi")}
                      <select name="outcome" defaultValue="reached">
                        {OUTCOMES.map((outcome) => (
                          <option key={outcome} value={outcome}>
                            {t(OUTCOME_LABEL[outcome])}
                          </option>
                        ))}
                      </select>
                    </label>
                    <label>
                      {t("Observação")}
                      <input name="note" maxLength={500} autoComplete="off" />
                    </label>
                    <button type="submit" name="status" value="done">
                      {t("Concluir")}
                    </button>
                    <button type="submit" name="status" value="skipped">
                      {t("Dispensar")}
                    </button>
                  </form>
                  {all ? (
                    <form action={reassignTask}>
                      {hidden}
                      <input type="hidden" name="task" value={row.task_id} />
                      <label>
                        {t("Passar para")}
                        <select name="to" defaultValue="">
                          <option value="" disabled>
                            {t("Escolha a pessoa")}
                          </option>
                          {[...names.keys()].map((id) => (
                            <option key={id} value={id}>
                              {personLabel(id, names, new Map(), t("saiu"))}
                            </option>
                          ))}
                        </select>
                      </label>
                      <button type="submit">{t("Passar")}</button>
                    </form>
                  ) : null}
                </li>
              );
            })}
          </ul>
        )}
      </section>
      {templates === null ? null : (
        <section className="card" aria-label={t("Modelos de acompanhamento")}>
          <h2>{t("Modelos de acompanhamento")}</h2>
          <ul>
            {templates.map((template) => (
              <li key={template.id}>
                {template.name}{" "}
                <span className="muted">
                  · {t("{count} passos", { count: template.steps.length })} · {template.active ? t("ativo") : t("desativado")}
                </span>
                <form action={setTemplateActive}>
                  {hidden}
                  <input type="hidden" name="template" value={template.id} />
                  <input type="hidden" name="active" value={template.active ? "false" : "true"} />
                  <button type="submit">{template.active ? t("Desativar") : t("Ativar")}</button>
                </form>
              </li>
            ))}
          </ul>
          {metrics === null ? (
            <p className="muted">{t("Criar modelos e ver indicadores exige a permissão de gestão do acompanhamento.")}</p>
          ) : (
            <form action={saveTemplate} className="stack">
              {hidden}
              <h3>{t("Novo modelo")}</h3>
              <label>
                {t("Nome do modelo")}
                <input name="name" maxLength={80} required autoComplete="off" />
              </label>
              {Array.from({ length: MAX_STEPS }, (_, i) => i + 1).map((n) => (
                <fieldset key={n}>
                  <legend>{t("Passo {n}", { n })}</legend>
                  <label>
                    {t("O que fazer")}
                    <input name={`title${n}`} maxLength={120} autoComplete="off" />
                  </label>
                  <label>
                    {t("Tipo")}
                    <select name={`kind${n}`} defaultValue="contact">
                      {KINDS.map((kind) => (
                        <option key={kind} value={kind}>
                          {t(KIND_LABEL[kind])}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {t("Dias depois do início")}
                    <input name={`days${n}`} type="number" min={0} max={730} defaultValue={n === 1 ? 1 : 7 * n} />
                  </label>
                </fieldset>
              ))}
              <button type="submit">{t("Salvar modelo")}</button>
            </form>
          )}
        </section>
      )}
      {metrics === null ? null : (
        <section className="card" aria-label={t("Continuidade nos últimos 90 dias")}>
          <h2>{t("Continuidade nos últimos 90 dias")}</h2>
          <p className="muted">
            {t("Cumprida no prazo: concluída até o dia combinado. Atrasada: concluída depois, ou aberta e vencida. Retorno: tarefas de retorno concluídas com o desfecho «a pessoa voltou». São fatos de agenda, nunca avaliação clínica.")}
          </p>
          {metrics.length === 0 ? (
            <p className="muted">{t("Ainda não há tarefas vencidas neste período.")}</p>
          ) : (
            <table>
              <thead>
                <tr>
                  <th>{t("Plano")}</th>
                  <th>{t("Previstas")}</th>
                  <th>{t("No prazo")}</th>
                  <th>{t("Atrasadas")}</th>
                  <th>{t("Dispensadas")}</th>
                  <th>{t("Abertas e vencidas")}</th>
                  <th>{t("Retornos")}</th>
                </tr>
              </thead>
              <tbody>
                {metrics.map((row) => (
                  <tr key={row.template}>
                    <td>{row.template}</td>
                    <td>{row.planned}</td>
                    <td>{row.on_time}</td>
                    <td>{row.late}</td>
                    <td>{row.skipped}</td>
                    <td>{row.overdue_open}</td>
                    <td>{`${row.returned}/${row.return_tasks_done}`}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          )}
        </section>
      )}
    </main>
  );
}
