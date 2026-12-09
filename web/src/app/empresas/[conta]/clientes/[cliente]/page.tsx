import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { accessLog, customer as readCustomer, memberNames, mergedRecords, recordView, responsibles, teamTerm, timeline, transfers } from "@/lib/data/customers";
import {
  ASSET_KINDS,
  CHANNELS,
  PURPOSES,
  TRANSFER_REASONS,
  TRANSFER_REASON_LABELS,
  type TransferReason,
  assetKindLabel,
  channelLabel,
  customerNotice,
  customerStatusLabel,
  purposeLabel,
} from "@/lib/customers";
import { careTemplates, customerFollowups } from "@/lib/data/followups";
import { OUTCOMES, OUTCOME_LABEL, KINDS, KIND_LABEL, kindLabel, outcomeLabel } from "@/lib/followups";
import { customerShares } from "@/lib/data/shares";
import { channelThread, customerCheckins, customerClosures, customerLinks } from "@/lib/data/channel";
import { CHECKIN_PURPOSE_LABEL, CLOSURE_DAYS, CLOSURE_REASON_LABEL, CLOSURE_REASONS, closureReasonLabel, CHECKIN_PURPOSES, checkinAnswerLabel, checkinPurposeLabel, kindLabel as reportKindLabel, REPLY_KINDS, replyKindLabel } from "@/lib/channel";
import { ChannelForm } from "./channel-form";
import { Dependents } from "./dependents";
import { FieldSections } from "./field-sections";
import { SECTION_LABEL, SHARE_DAYS, SHARE_SECTIONS, sectionLabel } from "@/lib/shares";
import { TEAM_WORDS } from "@/lib/team-term";
import { CustomerFinanceSection } from "./finance-section";
import { kindLabel as eventLabel, money, PAGE, readBefore, statusLabel } from "@/lib/timeline";
import { personLabel } from "@/lib/customers";
import { formatDate, isUuid } from "@/lib/invitations";
import { getT } from "@/lib/preferences.server";
import {
  addAsset,
  addResponsible,
  editCustomer,
  recordConsent,
  removeResponsible,
  transferCustomer,
  revokeChannelLink,
  announceClosure,
  cancelClosure,
  completeClosure,
  replyChannel,
  revokeShare,
  sendCheckin,
  setCustomerStatus,
  shareCustomer,
  unmergeCustomer,
} from "../actions";
import { addTask, cancelPlan, finishTask, startPlan } from "../../acompanhamento/actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Cliente · Bortys") };
}

export default async function CustomerPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string; cliente: string }>;
  searchParams: Promise<{ aviso?: string | string[]; antes?: string | string[] }>;
}) {
  await requireUser();
  const { conta, cliente } = await params;
  const t = await getT();
  const account = isUuid(conta) && isUuid(cliente) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const found = await readCustomer(account.id, cliente);
  // cliente alheio, fora da carteira e inexistente respondem igual
  if (!found) notFound();
  await recordView(account.id, cliente);
  const before = readBefore((await searchParams).antes);
  const [log, team, names, term, events, shares, followups, careModels, unidos, links, thread, checkins, closures, moves] = await Promise.all([
    accessLog(account.id, cliente),
    responsibles(account.id, cliente),
    memberNames(account.id),
    teamTerm(account.id),
    timeline(account.id, cliente, before),
    customerShares(account.id, cliente),
    customerFollowups(account.id, cliente),
    careTemplates(account.id),
    mergedRecords(account.id, cliente),
    customerLinks(account.id, cliente),
    channelThread(account.id, cliente),
    customerCheckins(account.id, cliente),
    customerClosures(account.id, cliente),
    transfers(account.id, cliente),
  ]);
  const who = (id: string) => personLabel(id, names, new Map(), t("saiu"));
  const { customer, assets, consents } = found;
  const { aviso } = await searchParams;
  const message = customerNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const hidden = (
    <>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="customer" value={customer.id} />
    </>
  );
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/clientes`}>{t("Voltar aos clientes")}</Link>
      </p>
      <h1>{customer.name}</h1>
      {customer.merged_into ? (
        <div className="card" role="status">
          {t("Este cadastro foi unido a outro e está guardado.")}{" "}
          <Link href={`/empresas/${account.id}/clientes/${customer.merged_into}`}>{t("Abrir o cadastro que permanece")}</Link>
          <form action={unmergeCustomer}>
            <input type="hidden" name="tenant" value={account.id} />
            <input type="hidden" name="duplicate" value={customer.id} />
            <input type="hidden" name="back" value={customer.merged_into} />
            <button type="submit">{t("Desfazer a união")}</button>
          </form>
        </div>
      ) : null}
      {unidos.length > 0 ? (
        <section className="card" aria-label={t("Cadastros unidos")}>
          <h2>{t("Cadastros unidos")}</h2>
          <ul>
            {unidos.map((record) => (
              <li key={record.id}>
                <Link href={`/empresas/${account.id}/clientes/${record.id}`}>{record.name}</Link>{" "}
                <span className="muted">· {formatDate(t.locale, record.merged_at)}</span>
              </li>
            ))}
          </ul>
        </section>
      ) : null}
      <p className="muted">{t(customerStatusLabel(customer.status))}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      <section className="card" aria-label={t("Dados do cliente")}>
        <h2>{t("Dados do cliente")}</h2>
        <form action={editCustomer} className="stack">
          {hidden}
          <label>
            {t("Nome")}
            <input name="name" required maxLength={200} defaultValue={customer.name} />
          </label>
          <label>
            {t("Telefone")}
            <input name="phone" type="tel" maxLength={40} defaultValue={customer.phone ?? ""} />
          </label>
          <label>
            {t("E-mail")}
            <input name="email" type="email" maxLength={254} defaultValue={customer.email ?? ""} />
          </label>
          <button type="submit">{t("Salvar")}</button>
        </form>
        {customer.source_system ? (
          <p className="muted" data-testid="customer-origin">
            {customer.source_code
              ? t("Origem do cadastro: {system}, código {code}.", { system: customer.source_system, code: customer.source_code })
              : t("Origem do cadastro: {system}.", { system: customer.source_system })}
          </p>
        ) : null}
        {customer.status === "closed" ? null : (
          <form action={setCustomerStatus}>
            {hidden}
            <input type="hidden" name="status" value={customer.status === "active" ? "inactive" : "active"} />
            <button type="submit">{customer.status === "active" ? t("Inativar") : t("Reativar")}</button>
          </form>
        )}
      </section>
      <Dependents tenant={account.id} customer={cliente} aviso={Array.isArray(aviso) ? aviso[0] : aviso} />
      <section className="card" aria-label={t("Itens atendidos")}>
        <h2>{t("Itens atendidos")}</h2>
        {assets.length === 0 ? (
          <p className="muted">{t("Nenhum item cadastrado.")}</p>
        ) : (
          <ul>
            {assets.map((asset) => (
              <li key={asset.id}>
                {asset.label} <span className="muted">· {t(assetKindLabel(asset.kind))}</span>
              </li>
            ))}
          </ul>
        )}
        <form action={addAsset} className="stack">
          {hidden}
          <label>
            {t("Tipo")}
            <select name="kind" defaultValue="animal">
              {ASSET_KINDS.map((kind) => (
                <option key={kind} value={kind}>
                  {t(assetKindLabel(kind))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Nome ou descrição")}
            <input name="label" required maxLength={200} autoComplete="off" />
          </label>
          <button type="submit">{t("Adicionar item")}</button>
        </form>
      </section>
      <section className="card" aria-label={t("Consentimento por canal")}>
        <h2>{t("Consentimento por canal")}</h2>
        <p className="muted">{t("Cada canal e cada finalidade valem sozinhos. O histórico não é apagado.")}</p>
        {consents.length === 0 ? (
          <p className="muted">{t("Nenhum registro de consentimento.")}</p>
        ) : (
          <ul>
            {consents.map((consent) => (
              <li key={consent.id}>
                {t(purposeLabel(consent.purpose))} · {t(channelLabel(consent.channel))}:{" "}
                <strong>{consent.granted ? t("autorizou") : t("não autorizou")}</strong>{" "}
                <span className="muted">· {formatDate(t.locale, consent.recorded_at)}</span>
              </li>
            ))}
          </ul>
        )}
        <form action={recordConsent} className="stack">
          {hidden}
          <label>
            {t("Finalidade")}
            <select name="purpose" defaultValue="service_updates">
              {PURPOSES.map((purpose) => (
                <option key={purpose} value={purpose}>
                  {t(purposeLabel(purpose))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Canal")}
            <select name="channel" defaultValue="email">
              {CHANNELS.map((channel) => (
                <option key={channel} value={channel}>
                  {t(channelLabel(channel))}
                </option>
              ))}
            </select>
          </label>
          <label>
            {t("Resposta do cliente")}
            <select name="granted" defaultValue="true">
              <option value="true">{t("Autorizou")}</option>
              <option value="false">{t("Não autorizou")}</option>
            </select>
          </label>
          <button type="submit">{t("Registrar")}</button>
        </form>
      </section>
      <CustomerFinanceSection tenant={account.id} customer={customer.id} units={account.units} t={t} />
      <section className="card" aria-label={t("Linha do tempo")}>
        <h2>{t("Linha do tempo")}</h2>
        <p className="muted">{t("Tudo sobre este cliente em ordem, só com o que o seu acesso permite ver.")}</p>
        {events.length === 0 ? (
          <p className="muted">{t("Nada mais antigo.")}</p>
        ) : (
          <ol>
            {events.map((event) => {
              const label = eventLabel(event.kind);
              const status = event.status ? statusLabel(event.status) : null;
              const detail = event.kind === "responsible" ? who(event.ref_id) : event.kind === "quote" ? null : event.detail;
              return (
                <li key={`${event.kind}-${event.ref_id}-${event.at}`}>
                  <span className="muted">{formatDate(t.locale, event.at)}</span> <strong>{label ? t(label) : event.kind}</strong>
                  {detail ? <> · {detail}</> : null}
                  {event.status ? <span className="muted"> · {status ? t(status) : event.status}</span> : null}
                  {event.amount_cents !== null ? <> · {money(t.locale, event.amount_cents, event.detail)}</> : null}
                </li>
              );
            })}
          </ol>
        )}
        {events.length === PAGE ? (
          <p>
            <Link href={`/empresas/${account.id}/clientes/${cliente}?antes=${encodeURIComponent(events[events.length - 1]!.at)}`}>
              {t("Ver mais antigos")}
            </Link>
          </p>
        ) : null}
      </section>
      {followups === null ? null : (
        <section className="card" aria-label={t("Acompanhamento")}>
          <h2>{t("Acompanhamento")}</h2>
          <form action={startPlan} className="stack">
            {hidden}
            <label>
              {t("Iniciar um plano")}
              <select name="template" defaultValue="">
                <option value="" disabled>
                  {t("Escolha o modelo")}
                </option>
                {(careModels ?? []).filter((model) => model.active).map((model) => (
                  <option key={model.id} value={model.id}>
                    {model.name}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Começa em")}
              <input name="start" type="date" />
            </label>
            <button type="submit">{t("Iniciar plano")}</button>
          </form>
          <form action={addTask} className="stack">
            {hidden}
            <label>
              {t("Lembrete avulso")}
              <input name="title" maxLength={120} autoComplete="off" required />
            </label>
            <label>
              {t("Tipo")}
              <select name="kind" defaultValue="contact">
                {KINDS.map((kind) => (
                  <option key={kind} value={kind}>
                    {t(KIND_LABEL[kind])}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Para o dia")}
              <input name="due" type="date" required />
            </label>
            <button type="submit">{t("Anotar lembrete")}</button>
          </form>
          {followups.length === 0 ? (
            <p className="muted">{t("Nenhum acompanhamento neste cliente ainda.")}</p>
          ) : (
            <ul>
              {followups.map((task) => {
                const kind = kindLabel(task.kind);
                const outcome = outcomeLabel(task.outcome);
                return (
                  <li key={task.task_id}>
                    {task.due_on} · {task.title}{" "}
                    <span className="muted">
                      {kind ? `· ${t(kind)}` : ""}
                      {task.plan_title ? ` · ${task.plan_title}` : ""}
                      {task.status === "done" && outcome ? ` · ${t(outcome)}` : ""}
                      {task.status === "skipped" ? ` · ${t("dispensada")}` : ""}
                      {task.note ? ` · ${task.note}` : ""}
                    </span>
                    {task.status === "open" ? (
                      <form action={finishTask} className="stack">
                        {hidden}
                        <input type="hidden" name="task" value={task.task_id} />
                        <select name="outcome" defaultValue="reached" aria-label={t("Como foi")}>
                          {OUTCOMES.map((value) => (
                            <option key={value} value={value}>
                              {t(OUTCOME_LABEL[value])}
                            </option>
                          ))}
                        </select>
                        <input name="note" maxLength={500} autoComplete="off" aria-label={t("Observação")} />
                        <button type="submit" name="status" value="done">
                          {t("Concluir")}
                        </button>
                        <button type="submit" name="status" value="skipped">
                          {t("Dispensar")}
                        </button>
                      </form>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
          {[...new Map(followups.filter((task) => task.plan_status === "active" && task.plan_id).map((task) => [task.plan_id!, task.plan_title])).entries()].map(([plan, title]) => (
            <form action={cancelPlan} key={plan}>
              {hidden}
              <input type="hidden" name="plan" value={plan} />
              <button type="submit">{t("Cancelar plano «{title}»", { title: title ?? "" })}</button>
            </form>
          ))}
        </section>
      )}
      {shares === null ? null : (
        <section className="card" aria-label={t("Compartilhar com alguém de fora")}>
          <h2>{t("Compartilhar com alguém de fora")}</h2>
          <p className="muted">
            {t("A pessoa entra com o e-mail dela e só lê o nome do cliente e as seções escolhidas, até o prazo. Nunca vê contato, conversas nem consentimentos.")}
          </p>
          <form action={shareCustomer} className="stack">
            {hidden}
            <label>
              {t("E-mail da pessoa")}
              <input name="email" type="email" autoComplete="off" autoCapitalize="none" maxLength={254} required />
            </label>
            <fieldset>
              <legend>{t("O que ela pode ler")}</legend>
              {SHARE_SECTIONS.map((section) => (
                <label key={section}>
                  <input type="checkbox" name="sections" value={section} /> {t(SECTION_LABEL[section])}
                </label>
              ))}
            </fieldset>
            <label>
              {t("Vale por")}
              <select name="days" defaultValue="7">
                {SHARE_DAYS.map((days) => (
                  <option key={days} value={days}>
                    {days === 1 ? t("1 dia") : t("{count} dias", { count: days })}
                  </option>
                ))}
              </select>
            </label>
            <button type="submit">{t("Compartilhar")}</button>
          </form>
          {shares.length === 0 ? (
            <p className="muted">{t("Esta ficha ainda não foi compartilhada.")}</p>
          ) : (
            <ul>
              {shares.map((share) => {
                const active = share.active;
                return (
                  <li key={share.id}>
                    {share.email}{" "}
                    <span className="muted">
                      · {share.sections.map((section) => { const label = sectionLabel(section); return label ? t(label) : section; }).join(", ") || t("só o nome")}
                      {" · "}
                      {share.revoked_at ? t("revogado") : active ? t("vale até {date}", { date: formatDate(t.locale, share.expires_at) }) : t("vencido")}
                      {" · "}
                      {t("{count} aberturas", { count: share.views })}
                      {share.last_view ? ` · ${t("última em {date}", { date: formatDate(t.locale, share.last_view) })}` : ""}
                    </span>
                    {active ? (
                      <form action={revokeShare}>
                        {hidden}
                        <input type="hidden" name="share" value={share.id} />
                        <button type="submit">{t("Revogar")}</button>
                      </form>
                    ) : null}
                  </li>
                );
              })}
            </ul>
          )}
        </section>
      )}
      {links === null && thread === null ? null : (
        <section className="card" aria-label={t("Canal do cliente")}>
          <h2>{t("Canal do cliente")}</h2>
          <p className="muted">
            {t("O cliente entra com o e-mail dele, vê só o que ele mesmo enviou e decide o que a empresa pode fazer. Cada mensagem dele vira uma tarefa de retorno com responsável e prazo, nunca uma caixa de e-mail sem dono.")}
          </p>
          {links === null ? null : (
            <>
              <ChannelForm tenant={account.id} customer={cliente} />
              {links.length === 0 ? null : (
                <ul>
                  {links.map((row) => (
                    <li key={row.link_id}>
                      {row.link_mode === "counter" ? t("QR do atendimento") : row.link_email}
                      {row.link_account ? <> ({row.link_account})</> : null}{" "}
                      <span className="muted">
                        ·{" "}
                        {row.link_status === "pending"
                          ? t("aguardando o cliente, vale até {date}", { date: formatDate(t.locale, row.link_expires_at) })
                          : row.link_status === "active"
                            ? t("ativo desde {date}", { date: formatDate(t.locale, row.link_accepted_at ?? row.link_expires_at) })
                            : row.link_status === "expired"
                              ? t("vencido")
                              : row.link_status === "unlinked"
                                ? t("encerrado pelo cliente")
                                : t("revogado")}
                      </span>
                      {row.link_status === "pending" || row.link_status === "active" ? (
                        <form action={revokeChannelLink}>
                          {hidden}
                          <input type="hidden" name="link" value={row.link_id} />
                          <button type="submit">{t("Encerrar vínculo")}</button>
                        </form>
                      ) : null}
                    </li>
                  ))}
                </ul>
              )}
            </>
          )}
          {thread === null ? null : thread.length === 0 ? (
            <p className="muted">{t("Nenhuma mensagem do cliente ainda.")}</p>
          ) : (
            <>
              <h3>{t("Conversa com o cliente")}</h3>
              <p className="muted">
                <Link href={`/empresas/${account.id}/canal/fila`}>{t("Ver a fila de conversas")}</Link>
              </p>
              <ul>
                {thread.map((row) => (
                  <li key={row.msg_id}>
                    {row.msg_direction === "out" ? (
                      <>
                        <strong>{t(replyKindLabel(row.msg_kind))}</strong>{" "}
                        <span className="muted">
                          · {row.msg_author ? `${who(row.msg_author)} · ` : ""}
                          {formatDate(t.locale, row.msg_at)} ·{" "}
                          {row.msg_read_at ? t("lida pelo cliente em {date}", { date: formatDate(t.locale, row.msg_read_at) }) : t("ainda não lida")}
                          {row.msg_kind === "guidance"
                            ? ` · ${row.msg_confirmed_at ? t("entendimento confirmado em {date}", { date: formatDate(t.locale, row.msg_confirmed_at) }) : t("aguardando confirmação do cliente")}`
                            : ""}
                        </span>
                      </>
                    ) : (
                      <>
                        <strong>{t(reportKindLabel(row.msg_kind))}</strong> <span className="muted">· {formatDate(t.locale, row.msg_at)}</span>
                      </>
                    )}
                    <p>{row.msg_body}</p>
                    {row.msg_direction === "in" ? (
                      <span className="muted">
                        {row.task_status === "open"
                          ? t("retorno até {date}{who}", { date: row.task_due ?? "", who: row.task_assignee ? ` · ${who(row.task_assignee)}` : "" })
                          : row.task_status
                            ? t("tratada")
                            : t("sem tarefa de retorno")}
                      </span>
                    ) : null}
                  </li>
                ))}
              </ul>
            </>
          )}
          {thread === null || !links?.some((row) => row.link_status === "active") ? null : (
            <form action={replyChannel} className="stack">
              {hidden}
              <input type="hidden" name="link" value={links.find((row) => row.link_status === "active")!.link_id} />
              <label>
                {t("Tipo")}
                <select name="kind" defaultValue="answer">
                  {REPLY_KINDS.map((kind) => (
                    <option key={kind} value={kind}>
                      {t(replyKindLabel(kind))}
                    </option>
                  ))}
                </select>
              </label>
              <label>
                {t("Responder ao cliente")}
                <textarea name="body" rows={3} maxLength={1000} required />
              </label>
              <label>
                <input type="checkbox" name="keep" value="yes" /> {t("Manter a tarefa de retorno aberta")}
              </label>
              <p className="muted">
                {t("Resposta operacional: horário, orientação de atendimento, pedido de retorno. Nada de diagnóstico ou receita por aqui.")}
              </p>
              <button type="submit">{t("Enviar resposta")}</button>
            </form>
          )}
          {checkins === null ? null : (
            <>
              <h3>{t("Check-ins")}</h3>
              {checkins.length === 0 ? (
                <p className="muted">{t("Nenhum check-in enviado.")}</p>
              ) : (
                <ul>
                  {checkins.map((row) => {
                    const purpose = checkinPurposeLabel(row.ck_purpose);
                    const answer = checkinAnswerLabel(row.ck_answer);
                    return (
                      <li key={row.ck_id}>
                        <strong>{purpose ? t(purpose) : row.ck_purpose}</strong>{" "}
                        <span className="muted">
                          · {formatDate(t.locale, row.ck_asked_at)} ·{" "}
                          {row.ck_answered_at
                            ? `${answer ? t(answer) : ""} · ${t("respondido em {date}", { date: formatDate(t.locale, row.ck_answered_at) })}`
                            : row.ck_expired
                              ? t("sem resposta no prazo de 14 dias")
                              : t("aguardando resposta")}
                        </span>
                        {row.ck_note ? <p>{row.ck_note}</p> : null}
                        {row.ck_answer_note ? <p>{row.ck_answer_note}</p> : null}
                      </li>
                    );
                  })}
                </ul>
              )}
              {links?.some((row) => row.link_status === "active") ? (
                <form action={sendCheckin} className="stack">
                  {hidden}
                  <input type="hidden" name="link" value={links.find((row) => row.link_status === "active")!.link_id} />
                  <label>
                    {t("Tipo")}
                    <select name="purpose" defaultValue="checkin">
                      {CHECKIN_PURPOSES.map((purpose) => (
                        <option key={purpose} value={purpose}>
                          {t(CHECKIN_PURPOSE_LABEL[purpose])}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {t("Pergunta curta (opcional)")}
                    <input name="note" maxLength={200} />
                  </label>
                  <button type="submit">{t("Enviar check-in")}</button>
                </form>
              ) : null}
            </>
          )}
          {closures === null ? null : (
            <>
              <h3>{t("Encerrar o vínculo")}</h3>
              <p className="muted">
                {t("Encerrar tem aviso e caminho para continuar o cuidado: decisão da empresa pede pelo menos 30 dias e um plano de continuidade que a pessoa lê no canal.")}
              </p>
              {closures.length === 0 ? null : (
                <ul>
                  {closures.map((row) => {
                    const reason = closureReasonLabel(row.cl_reason);
                    return (
                      <li key={row.cl_id}>
                        <strong>{reason ? t(reason) : row.cl_reason}</strong>{" "}
                        <span className="muted">
                          ·{" "}
                          {row.cl_status === "announced"
                            ? row.cl_due
                              ? t("aviso terminou em {date}", { date: formatDate(t.locale, row.cl_notice_until) })
                              : t("aviso até {date}", { date: formatDate(t.locale, row.cl_notice_until) })
                            : row.cl_status === "completed"
                              ? t("concluído em {date}", { date: formatDate(t.locale, row.cl_ended_at ?? row.cl_notice_until) })
                              : t("cancelado")}
                        </span>
                        {row.cl_continuity ? <p>{row.cl_continuity}</p> : null}
                        {row.cl_status === "announced" && row.cl_can_close ? (
                          <>
                            {row.cl_due ? (
                              <form action={completeClosure}>
                                {hidden}
                                <input type="hidden" name="closure" value={row.cl_id} />
                                <button type="submit">{t("Concluir o encerramento")}</button>
                              </form>
                            ) : null}
                            <form action={cancelClosure}>
                              {hidden}
                              <input type="hidden" name="closure" value={row.cl_id} />
                              <button type="submit">{t("Cancelar o encerramento")}</button>
                            </form>
                          </>
                        ) : null}
                      </li>
                    );
                  })}
                </ul>
              )}
              {links?.some((row) => row.link_status === "active") && !closures.some((row) => row.cl_status === "announced") ? (
                <form action={announceClosure} className="stack">
                  {hidden}
                  <input type="hidden" name="link" value={links.find((row) => row.link_status === "active")!.link_id} />
                  <label>
                    {t("Motivo")}
                    <select name="reason" defaultValue="care_completed">
                      {CLOSURE_REASONS.map((reason) => (
                        <option key={reason} value={reason}>
                          {t(CLOSURE_REASON_LABEL[reason])}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {t("Dias de aviso")}
                    <select name="days" defaultValue="30">
                      {CLOSURE_DAYS.map((days) => (
                        <option key={days} value={days}>
                          {days}
                        </option>
                      ))}
                    </select>
                  </label>
                  <label>
                    {t("Como a pessoa continua o cuidado")}
                    <textarea name="continuity" rows={2} maxLength={300} />
                  </label>
                  <button type="submit">{t("Anunciar encerramento")}</button>
                </form>
              ) : null}
            </>
          )}
        </section>
      )}
      {team ? (
        <section className="card" aria-label={t(TEAM_WORDS[term].responsibles)}>
          <h2>{t(TEAM_WORDS[term].responsibles)}</h2>
          <ul>
            {team.current.map((id) => (
              <li key={id}>
                {who(id)}
                {team.current.length > 1 ? (
                  <form action={removeResponsible}>
                    {hidden}
                    <input type="hidden" name="membership" value={id} />
                    <button type="submit">{id === team.self ? t("Sair desta ficha") : t("Retirar")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
          <form action={addResponsible} className="stack">
            {hidden}
            <label>
              {t("Incluir outro responsável")}
              <select name="membership" required defaultValue="">
                <option value="" disabled>
                  {t("Escolha")}
                </option>
                {team.active
                  .filter((id) => !team.current.includes(id))
                  .map((id) => (
                    <option key={id} value={id}>
                      {who(id)}
                    </option>
                  ))}
              </select>
            </label>
            <button type="submit">{t("Incluir")}</button>
          </form>
          <form action={transferCustomer} className="stack">
            {hidden}
            <h3>{t("Transferir o cliente")}</h3>
            <label>
              {t("De")}
              <select name="from" required defaultValue={team.self && team.current.includes(team.self) ? team.self : ""}>
                <option value="" disabled>
                  {t("Escolha")}
                </option>
                {team.current.map((id) => (
                  <option key={id} value={id}>
                    {who(id)}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Para")}
              <select name="to" required defaultValue="">
                <option value="" disabled>
                  {t("Escolha")}
                </option>
                {team.active
                  .filter((id) => !team.current.includes(id))
                  .map((id) => (
                    <option key={id} value={id}>
                      {who(id)}
                    </option>
                  ))}
              </select>
            </label>
            <label>
              {t("Motivo")}
              <select name="reason" required defaultValue="">
                <option value="" disabled>
                  {t("Escolha")}
                </option>
                {TRANSFER_REASONS.map((reason) => (
                  <option key={reason} value={reason}>
                    {t(TRANSFER_REASON_LABELS[reason])}
                  </option>
                ))}
              </select>
            </label>
            <label>
              {t("Observação (opcional)")}
              <textarea name="note" rows={2} maxLength={300} />
            </label>
            <p className="muted">{t("As tarefas abertas de quem passa o cliente vão junto. O histórico fica registrado e não pode ser alterado.")}</p>
            <button type="submit">{t("Transferir")}</button>
          </form>
          {moves.length > 0 ? (
            <>
              <h3>{t("Transferências anteriores")}</h3>
              <ul>
                {moves.map((m, i) => (
                  <li key={`${m.created_at}-${i}`}>
                    {who(m.from_membership)} → {who(m.to_membership)} · {t(TRANSFER_REASON_LABELS[m.reason as TransferReason] ?? "Outro motivo")}{" "}
                    <span className="muted">· {formatDate(t.locale, m.created_at)}</span>
                    {m.note ? <span className="muted"> · {m.note}</span> : null}
                  </li>
                ))}
              </ul>
            </>
          ) : null}
        </section>
      ) : null}
      <FieldSections tenant={account.id} customer={customer.id} />
      {log ? (
        <section className="card" aria-label={t("Quem consultou")}>
          <h2>{t("Quem consultou")}</h2>
          <p className="muted">{t("Cada consulta fica registrada e não pode ser alterada nem apagada.")}</p>
          {log.length === 0 ? (
            <p className="muted">{t("Nenhuma consulta registrada.")}</p>
          ) : (
            <ul>
              {log.map((entry, i) => (
                <li key={`${entry.at}-${i}`}>
                  {entry.membership_id ? who(entry.membership_id) : `#${entry.user_id.slice(0, 8)}`}{" "}
                  <span className="muted">· {formatDate(t.locale, entry.at)}</span>
                  {entry.custody ? <strong> · {t("pela guarda")}</strong> : null}
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
    </main>
  );
}
