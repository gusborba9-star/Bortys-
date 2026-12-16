import { resultReading, ACTOR_LABEL, ATTENTION_LABEL, LINK_STATE_LABEL, SHARE_LABEL, STAGES, STAGE_LABEL, VIA_LABEL, ASSISTED_VIA, eventLabel, stageStates, type ClosingResult, type ClosingStatus, type LinkRow, type ShareHow } from "@/lib/closing";
import type { ClosingTerms, TimelineEvent } from "@/lib/data/closing";
import { formatDateTime } from "@/lib/i18n/format";
import { formatMoney } from "@/lib/operations";
import type { T } from "@/lib/i18n/translate";
import { assistedAcceptance, effectuate, formalize, issueProposal, openDeposit, revokeLink, withdrawProposal } from "../closing-actions";
import { LinkPanel } from "./link-panel";

const MARK: Record<string, string> = { done: "✓", now: "→", todo: "·", skip: "–" };
const STAGE_NOTE: Record<string, string> = { done: "feito", now: "agora", todo: "depois", skip: "não exigido" };

/** A seção "Fechamento" do orçamento: de onde está a proposta até o que falta para efetivar. O banco decide tudo; aqui só se mostra e se pede. */
export function ClosingSection(props: {
  t: T; tenant: string; unit: string; quote: string; company: string; quoteStatus: string;
  status: ClosingStatus; links: LinkRow[]; timeline: TimelineEvent[]; terms: ClosingTerms[]; linkDays: number; canApprove: boolean; canCharge: boolean; result: ClosingResult | null;
}) {
  const { t, tenant, unit, quote, status: s, links, timeline } = props;
  const when = (iso: string) => formatDateTime(t.locale, iso, "short");
  const states = stageStates(s);
  const proposal = s.proposal.state === "current" ? s.proposal : null;
  const open = props.quoteStatus === "sent" && !s.acceptance.done;
  const base = (
    <>
      <input type="hidden" name="tenant" value={tenant} />
      <input type="hidden" name="unit" value={unit} />
      <input type="hidden" name="quote" value={quote} />
    </>
  );
  const pending = s.requirements.unmet;
  return (
    <section className="card" aria-label={t("Fechamento")}>
      <h2>{t("Fechamento")}</h2>
      <ol className="inline" aria-label={t("Fases do fechamento")}>
        {STAGES.map((stage) => (
          <li key={stage} data-state={states[stage]}>
            <span aria-hidden="true">{MARK[states[stage]]}</span> {t(STAGE_LABEL[stage])}
            <span className="muted"> ({t(STAGE_NOTE[states[stage]] as "feito")})</span>
          </li>
        ))}
      </ol>

      <h3>{t("Proposta")}</h3>
      {proposal ? (
        <p>
          {t("Versão {version} emitida em {date}.", { version: proposal.version ?? 1, date: s.proposal.issued_at ? when(s.proposal.issued_at) : "" })}
        </p>
      ) : (
        <p className="muted">{props.quoteStatus === "sent" ? t("Nenhuma proposta emitida ainda.") : t("A proposta só pode ser emitida depois que o orçamento é enviado.")}</p>
      )}
      {open ? (
        <form action={issueProposal} className="stack">
          {base}
          <label>
            {t("Termos")}
            <select name="terms" defaultValue="">
              <option value="">{t("Sem termos")}</option>
              {props.terms.filter((x) => x.active).map((x) => (
                <option key={x.id} value={x.id}>{`${x.title} · ${t("versão {version}", { version: x.version })}`}</option>
              ))}
            </select>
          </label>
          <button type="submit">{proposal ? t("Reemitir proposta (nova versão)") : t("Emitir proposta")}</button>
        </form>
      ) : null}
      {proposal && open ? (
        <form action={withdrawProposal} className="stack">
          {base}
          <input type="hidden" name="proposal" value={proposal.id ?? ""} />
          <label>
            {t("Motivo para retirar")}
            <input name="reason" minLength={3} maxLength={300} required />
          </label>
          <button type="submit">{t("Retirar proposta")}</button>
        </form>
      ) : null}

      {proposal && open ? (
        <>
          <h3>{t("Link de Aceite")}</h3>
          <p className="muted">{t("O cliente abre o link no celular, lê a proposta e aceita sem criar conta. Cada link vale só para esta versão.")}</p>
          <LinkPanel tenant={tenant} unit={unit} quote={quote} proposal={proposal.id ?? ""} company={props.company} days={props.linkDays} />
        </>
      ) : null}

      {links.length > 0 ? (
        <>
          <h3>{t("Links desta proposta")}</h3>
          <ul>
            {links.map((l) => (
              <li key={l.id}>
                <strong>{t(LINK_STATE_LABEL[l.state])}</strong> · {t("versão {version}", { version: l.version })} · {t("criado em {date}", { date: when(l.created_at) })}
                {" · "}{t("vale até {date}", { date: when(l.expires_at) })}
                {" · "}{l.views > 0 ? t("aberto {count} vez(es)", { count: l.views }) : t("ainda não aberto")}
                {l.shares > 0 && l.last_shared_how ? ` · ${t("compartilhado (declarado)")}: ${t(SHARE_LABEL[l.last_shared_how as ShareHow] ?? "Outro meio")}` : ` · ${t("sem compartilhamento anotado")}`}
                {l.blocked_count > 0 ? ` · ${t(ATTENTION_LABEL.dead_link_visited!)}` : ""}
                {l.revoked_reason ? ` · ${t("motivo")}: ${l.revoked_reason}` : ""}
                {l.state === "active" ? (
                  <form action={revokeLink} className="inline">
                    {base}
                    <input type="hidden" name="link" value={l.id} />
                    <input name="reason" minLength={3} maxLength={300} required placeholder={t("Motivo para revogar")} aria-label={t("Motivo para revogar")} />
                    <button type="submit">{t("Revogar")}</button>
                  </form>
                ) : null}
              </li>
            ))}
          </ul>
        </>
      ) : null}

      <h3>{t("Aceite")}</h3>
      {s.acceptance.done ? (
        <p>{t("Aceito por {name} em {date}.", { name: s.acceptance.signer ?? "", date: s.acceptance.at ? when(s.acceptance.at) : "" })} ({s.acceptance.channel === "link" ? t("pelo link") : t("registrado pela equipe")})</p>
      ) : proposal && open ? (
        <form action={assistedAcceptance} className="stack">
          {base}
          <input type="hidden" name="proposal" value={proposal.id ?? ""} />
          <p className="muted">{t("O cliente aceitou fora do link (pessoalmente, por telefone, mensagem ou documento)? Registre aqui; a origem fica no histórico.")}</p>
          <label>
            {t("Nome de quem aceitou")}
            <input name="signer" minLength={2} maxLength={80} required />
          </label>
          <label>
            {t("Como foi")}
            <select name="via" defaultValue="mensagem">
              {ASSISTED_VIA.map((v) => <option key={v} value={v}>{t(VIA_LABEL[v])}</option>)}
            </select>
          </label>
          <label>
            {t("Observação")}
            <input name="note" maxLength={500} />
          </label>
          <label className="inline">
            <input type="checkbox" name="ack" defaultChecked /> {t("O cliente declarou ter lido a proposta e os termos")}
          </label>
          <button type="submit">{t("Registrar aceite")}</button>
        </form>
      ) : null}

      {proposal && s.acceptance.done && !s.formalization.done ? (
        <>
          <h3>{t("Formalização")}</h3>
          <form action={formalize} className="stack">
            {base}
            <input type="hidden" name="proposal" value={proposal.id ?? ""} />
            <label>
              {t("Observação")}
              <input name="note" maxLength={500} />
            </label>
            <button type="submit">{t("Registrar formalização")}</button>
          </form>
        </>
      ) : null}

      <h3>{t("Efetivação")}</h3>
      {s.effectuation.done ? (
        <p>{t("Orçamento efetivado.")}</p>
      ) : props.quoteStatus === "sent" ? (
        <form action={effectuate} className="stack">
          {base}
          {pending.length > 0 ? (
            <p className="muted">
              {t("Faltam: {list}.", { list: pending.map((k) => t(k === "acceptance" ? "Aceite" : k === "formalization" ? "Formalização" : "Pagamento")).join(", ") })}
              {props.canApprove ? ` ${t("Quem aprova pode efetivar mesmo assim, informando o motivo.")}` : ""}
            </p>
          ) : null}
          {pending.length > 0 && props.canApprove ? (
            <label>
              {t("Motivo para efetivar sem cumprir tudo")}
              <input name="reason" maxLength={300} />
            </label>
          ) : null}
          <label className="inline">
            <input type="checkbox" name="order" /> {t("Abrir a ordem de serviço junto")}
          </label>
          <button type="submit">{t("Efetivar orçamento")}</button>
        </form>
      ) : null}

      {s.requirements.required.deposit ? (
        <p className="muted">
          {s.requirements.met.deposit ? t("Sinal pago.") : t("O sinal ainda não foi pago; ele libera a abertura da ordem de serviço.")}
        </p>
      ) : null}
      {s.payment.requested ? (
        <p className="muted">{t("Sinal cobrado: {paid} pagos de {total}.", { paid: formatMoney(s.payment.paid_cents), total: formatMoney(s.payment.total_cents) })}</p>
      ) : s.effectuation.done && props.canCharge ? (
        <form action={openDeposit} className="stack">
          {base}
          <p className="muted">{t("Cobrar um sinal: ele aparece no Link de Aceite, e o cliente paga por lá quando a empresa tem uma conta de pagamento configurada.")}</p>
          <label>
            {t("Valor do sinal")}
            <input name="amount" inputMode="decimal" pattern="[0-9]{1,10}([.,][0-9]{1,2})?" required />
          </label>
          <label>
            {t("Vence em")}
            <input name="due" type="date" required />
          </label>
          <button type="submit">{t("Cobrar sinal")}</button>
        </form>
      ) : null}

      {props.result && s.effectuation.done ? (() => {
        const r = props.result!;
        const read = resultReading(r);
        return (
          <>
            <h3>{t("Resultado")}</h3>
            <dl className="stack" aria-label={t("Resultado do orçamento")}>
              <div><dt className="muted">{t("Valor do orçamento")}</dt><dd>{formatMoney(r.revenue_cents)}</dd></div>
              <div><dt className="muted">{t("Cobrado")}</dt><dd>{formatMoney(r.billed_cents)}</dd></div>
              <div><dt className="muted">{t("Recebido")}</dt><dd>{formatMoney(r.paid_cents)}{read.collectedPct !== null ? ` · ${read.collectedPct}%` : ""}</dd></div>
              <div><dt className="muted">{t("Em aberto")}</dt><dd>{formatMoney(r.open_cents)}</dd></div>
              {r.cost_cents !== null ? <div><dt className="muted">{t("Custo de materiais")}</dt><dd>{formatMoney(r.cost_cents)}</dd></div> : null}
              {read.hasMargin ? (
                <div><dt className="muted">{t("Margem")}</dt><dd>{formatMoney(r.margin_cents ?? 0)}{r.margin_pct !== null ? ` · ${Number(r.margin_pct)}%` : ""}</dd></div>
              ) : null}
            </dl>
            <p className="muted">{read.partial ? t("Resultado parcial: a ordem de serviço ainda não foi concluída, então o custo pode mudar.") : t("Ordem de serviço concluída: este é o resultado do orçamento.")}</p>
          </>
        );
      })() : null}

      <h3>{t("Histórico")}</h3>
      {timeline.length === 0 ? (
        <p className="muted">{t("Nada registrado ainda.")}</p>
      ) : (
        <ol>
          {timeline.map((e, i) => (
            <li key={`${e.at}-${i}`}>
              {when(e.at)} · {t(ACTOR_LABEL[e.actor] ?? "Sistema")} · {t(eventLabel(e.kind))}
              {e.kind === "change_requested" && typeof e.data?.message === "string" ? <blockquote>{e.data.message}</blockquote> : null}
              {e.kind === "link_shared" && typeof e.data?.how === "string" ? ` (${t(SHARE_LABEL[e.data.how as ShareHow] ?? "Outro meio")})` : ""}
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}
