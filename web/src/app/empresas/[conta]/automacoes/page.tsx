import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import {
  automationActionLabel,
  automationDashboard,
  automationEventLabel,
  automationOutcomeLabel,
} from "@/lib/data/automations";
import { isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import type { Message } from "@/lib/i18n/translate";
import {
  markAutomationNotificationRead,
  saveAutomationRule,
  setAutomationTaskStatus,
  toggleAutomationRule,
} from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Automações · Bortys") };
}

const one = (value: string | string[] | undefined) => Array.isArray(value) ? value[0] : value;
const dateTime = (locale: string, value: string) =>
  new Intl.DateTimeFormat(locale, { dateStyle: "short", timeStyle: "short" }).format(new Date(value));

export default async function AutomationsPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((item) => item.id === conta) : undefined;
  if (!account) notFound();
  const [dashboard, search] = await Promise.all([automationDashboard(account.id), searchParams]);
  if (!dashboard) notFound();

  const notices: Record<string, Message> = {
    salvo: "Regra de automação salva.",
    atualizado: "Automação atualizada.",
    negado: "Seu acesso não permite administrar automações.",
    invalido: "Confira os campos da regra e tente novamente.",
    falhou: "Não foi possível concluir a operação.",
  };
  const notice = one(search.aviso);
  const base = `/empresas/${account.id}`;

  return (
    <main>
      <h1>{t("Automações")}</h1>
      <p className="muted">{account.name}</p>
      <p>{t("Configure regras simples a partir de eventos reais do sistema. As condições são comparações exatas e as ações são limitadas a tarefas e notificações internas.")}</p>
      <section className="card">
        <strong>{t("Limites e segurança")}</strong>
        <p>{t("Até 20 regras por empresa e 200 execuções bem-sucedidas por hora. Cada regra é executada uma vez por evento. As ações não alteram ordens, estoque ou financeiro e não enviam mensagens aos clientes.")}</p>
        <p className="muted">{t("Para iniciar, escolha o evento, informe opcionalmente os status de origem e destino e selecione a ação autorizada.")}</p>
      </section>
      {notice && notices[notice] ? <p role={notice === "salvo" || notice === "atualizado" ? "status" : "alert"}>{t(notices[notice]!)}</p> : null}

      {dashboard.can_manage ? (
      <section className="card stack">
        <h2>{t("Nova regra")}</h2>
        <form action={saveAutomationRule} className="stack">
          <input type="hidden" name="tenant" value={account.id} />
          <label>{t("Nome da regra")}<input name="name" required minLength={3} maxLength={80} /></label>
          <label>
            {t("Evento")}
            <select name="event_type" defaultValue="work_orders.status_changed">
              <option value="work_orders.status_changed">{t("Mudança de status da ordem de serviço")}</option>
              <option value="quotes.status_changed">{t("Mudança de status do orçamento")}</option>
              <option value="bookings.status_changed">{t("Mudança de status do agendamento")}</option>
              <option value="service_requests.status_changed">{t("Mudança de status da solicitação")}</option>
              <option value="customers.status_changed">{t("Mudança de status do cliente")}</option>
            </select>
          </label>
          <div className="grid">
            <label>{t("Status anterior (opcional)")}<input name="from" maxLength={40} placeholder={t("ex.: open")} /></label>
            <label>{t("Novo status (opcional)")}<input name="to" maxLength={40} placeholder={t("ex.: in_progress")} /></label>
          </div>
          <label>
            {t("Ação")}
            <select name="action_type" defaultValue="notify_internal">
              <option value="notify_internal">{t("Notificação interna")}</option>
              <option value="create_followup_task">{t("Criar tarefa de acompanhamento")}</option>
            </select>
          </label>
          <label>{t("Título da ação")}<input name="title" required minLength={3} maxLength={120} /></label>
          <label>{t("Descrição da tarefa (opcional)")}<textarea name="description" maxLength={300} rows={2} /></label>
          <div className="grid">
            <label>{t("Prazo da tarefa (horas)")}<input name="due_in_hours" type="number" min={1} max={720} defaultValue={24} /></label>
            <label>
              {t("Severidade da notificação")}
              <select name="severity" defaultValue="info">
                <option value="info">{t("Informativa")}</option>
                <option value="warning">{t("Atenção")}</option>
              </select>
            </label>
          </div>
          <button type="submit">{t("Salvar regra")}</button>
        </form>
      </section>
      ) : <p className="muted">{t("Você pode consultar as automações, mas precisa de permissão de catálogo para alterá-las.")}</p>}

      <section>
        <h2>{t("Regras ativas e pausadas")}</h2>
        {dashboard.rules.length === 0 ? <p className="card">{t("Nenhuma regra cadastrada.")}</p> : (
          <ul className="card">
            {dashboard.rules.map((rule) => (
              <li key={rule.id}>
                <strong>{rule.name}</strong> · {t(automationEventLabel(rule.event_type))} · {t(automationActionLabel(rule.action_type))}
                <p className="muted">
                  {rule.conditions.from ? t("De: {value}", { value: rule.conditions.from }) : null}
                  {rule.conditions.from && rule.conditions.to ? " · " : null}
                  {rule.conditions.to ? t("Para: {value}", { value: rule.conditions.to }) : null}
                  {" · "}{t("Versão {version}", { version: rule.rule_version })}
                  {" · "}{rule.enabled ? t("Ativa") : t("Pausada")}
                </p>
                {dashboard.can_manage ? (
                  <form action={toggleAutomationRule}>
                    <input type="hidden" name="tenant" value={account.id} />
                    <input type="hidden" name="rule" value={rule.id} />
                    <input type="hidden" name="enabled" value={rule.enabled ? "false" : "true"} />
                    <button type="submit">{rule.enabled ? t("Pausar regra") : t("Ativar regra")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2>{t("Tarefas de acompanhamento")}</h2>
        {dashboard.tasks.length === 0 ? <p className="card">{t("Nenhuma tarefa em aberto.")}</p> : (
          <ul className="card">
            {dashboard.tasks.map((task) => (
              <li key={task.id}>
                <strong>{task.title}</strong>
                {task.description ? <p>{task.description}</p> : null}
                <p className="muted">{t("Prazo: {date}", { date: dateTime(t.locale, task.due_at) })} · {t(automationEventLabel(task.related_type === "work_orders" ? "work_orders.status_changed" : task.related_type === "quotes" ? "quotes.status_changed" : task.related_type === "bookings" ? "bookings.status_changed" : task.related_type === "service_requests" ? "service_requests.status_changed" : "customers.status_changed"))}</p>
                {dashboard.can_manage ? (
                  <form action={setAutomationTaskStatus}>
                    <input type="hidden" name="tenant" value={account.id} />
                    <input type="hidden" name="task" value={task.id} />
                    <input type="hidden" name="status" value="done" />
                    <button type="submit">{t("Concluir tarefa")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2>{t("Notificações internas")}</h2>
        {dashboard.notifications.length === 0 ? <p className="card">{t("Nenhuma notificação.")}</p> : (
          <ul className="card">
            {dashboard.notifications.map((notification) => (
              <li key={notification.id}>
                <strong>{notification.title}</strong> · {t(notification.severity === "warning" ? "Atenção" : "Informativa")}
                <p>{notification.body}</p>
                <p className="muted">{dateTime(t.locale, notification.created_at)} · {notification.read_at ? t("Lida") : t("Não lida")}</p>
                {!notification.read_at ? (
                  <form action={markAutomationNotificationRead}>
                    <input type="hidden" name="tenant" value={account.id} />
                    <input type="hidden" name="notification" value={notification.id} />
                    <button type="submit">{t("Marcar como lida")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        )}
      </section>

      <section>
        <h2>{t("Execuções recentes")}</h2>
        {dashboard.runs.length === 0 ? <p className="card">{t("Nenhuma execução registrada.")}</p> : (
          <ul className="card">
            {dashboard.runs.map((run) => (
              <li key={run.id}>
                <strong>{run.rule_name}</strong> · {t(automationEventLabel(run.event_type))} · {t(automationOutcomeLabel(run.outcome))}
                <p className="muted">{dateTime(t.locale, run.created_at)}</p>
              </li>
            ))}
          </ul>
        )}
      </section>
      <p><Link href={`${base}/catalogo`}>{t("Voltar ao catálogo")}</Link></p>
    </main>
  );
}
