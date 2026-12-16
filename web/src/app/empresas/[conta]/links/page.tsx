import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { ACTOR_LABEL, closingNotice, SHARE_LABEL, type ShareHow } from "@/lib/closing";
import { myAccounts } from "@/lib/data/access";
import { linksOverview, linkTimeline } from "@/lib/data/links";
import { formatDateTime } from "@/lib/i18n/format";
import { isUuid } from "@/lib/invitations";
import { KIND_LABEL, POWER_LABEL, STATE_LABEL, type OverviewRow } from "@/lib/links";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { revokeDocumentLink } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Links e documentos · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);
const EVENT: Record<string, string> = {
  link_created: "Link gerado", link_opened: "Aberto pelo cliente", link_shared: "Compartilhado (declarado pela equipe)",
  link_revoked: "Revogado", link_unavailable: "Tentativa de abrir um link que não vale", payment_requested: "Cliente pediu para pagar",
  customer_message: "Recado do cliente", request_answered: "Cliente respondeu ao pedido", booking_rescheduled: "Cliente remarcou o horário",
  booking_cancelled: "Cliente cancelou o horário", message_queued: "Mensagem colocada na fila",
};

/** Onde está o assunto de cada tipo: a tela do dono do dado, nunca uma cópia dele aqui. */
function subjectHref(tenant: string, r: OverviewRow): string {
  if (r.kind === "charge_payment") return `/empresas/${tenant}/financeiro/recebiveis`;
  if (r.kind === "order_tracking") return `/empresas/${tenant}/ordens/${r.subject}/canal`;
  if (r.kind === "order_response") return `/empresas/${tenant}/ordens`;
  if (r.kind === "booking_change") return `/empresas/${tenant}/agenda/remarcacao`;
  return `/empresas/${tenant}/orcamentos/${r.subject}`;
}

export default async function LinksPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; aviso?: string | string[]; link?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const unit = account.units.find((u) => u.id === one(query.unidade)) ?? account.units.find((u) => u.state === "active") ?? account.units[0];
  const message = closingNotice(one(query.aviso));
  const when = (iso: string) => formatDateTime(t.locale, iso, "short");
  if (!unit) {
    return (
      <main>
        <h1>{t("Links e documentos")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const rows = await linksOverview(account.id, unit.id);
  const focus = one(query.link);
  const timeline = rows && isUuid(focus) && rows.some((r) => r.id === focus && r.kind !== "acceptance") ? await linkTimeline(account.id, unit.id, focus) : [];
  return (
    <main className="stack">
      <h1>{t("Links e documentos")}</h1>
      <p className="muted">{t("Todos os links que você enviou aos clientes, com o poder de cada um. Um link só faz o que o tipo dele permite.")}</p>
      {account.units.length > 1 ? (
        <p className="inline">
          {account.units.filter((u) => u.state === "active").map((u) => (
            <Link key={u.id} href={`/empresas/${account.id}/links?unidade=${u.id}`} aria-current={u.id === unit.id ? "page" : undefined}>{u.name}</Link>
          ))}
        </p>
      ) : null}
      {message ? <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>{t(message.text)}</p> : null}
      {rows === null ? (
        <p className="card">{t("Seu acesso não permite ver os links desta unidade.")}</p>
      ) : rows.length === 0 ? (
        <p className="muted">{t("Nenhum link gerado ainda. Gere pela cobrança (Contas a receber) ou pela ordem de serviço.")}</p>
      ) : (
        <ul className="stack">
          {rows.map((r) => (
            <li key={`${r.kind}-${r.id}`} className="card" data-state={r.state}>
              <p>
                <strong>{t(KIND_LABEL[r.kind] ?? "Link")}</strong> · {t(STATE_LABEL[r.state] ?? "Ativo")}
                {r.amount_cents ? <> · {t("valor parcial")} {formatMoney(r.amount_cents)}</> : null}
              </p>
              <p className="muted">
                {t(POWER_LABEL[r.power] ?? "Só leitura")} · {t("criado em {date}", { date: when(r.created_at) })} · {t("vale até {date}", { date: when(r.expires_at) })}
              </p>
              <p className="muted">
                {t("aberto {n} vez(es)", { n: r.views })}
                {r.shares > 0 ? ` · ${t("compartilhado (declarado)")}: ${r.shares}` : ""}
                {r.blocked_count > 0 ? ` · ${t("tentativas em link que não vale")}: ${r.blocked_count}` : ""}
              </p>
              <p className="inline">
                <Link href={subjectHref(account.id, r)}>{t("Abrir o item")}</Link>
                {r.kind !== "acceptance" ? <Link href={`/empresas/${account.id}/links?unidade=${unit.id}&link=${r.id}`}>{t("Ver histórico")}</Link> : null}
              </p>
              {r.state === "active" && r.kind !== "acceptance" ? (
                <form action={revokeDocumentLink} className="inline">
                  <input type="hidden" name="tenant" value={account.id} />
                  <input type="hidden" name="unit" value={unit.id} />
                  <input type="hidden" name="link" value={r.id} />
                  <label>
                    {t("Motivo")}
                    <input name="reason" required minLength={3} maxLength={300} />
                  </label>
                  <button type="submit">{t("Revogar")}</button>
                </form>
              ) : null}
              {r.kind === "acceptance" && r.state === "active" ? <p className="muted">{t("O Link de Aceite se revoga na tela do orçamento.")}</p> : null}
            </li>
          ))}
        </ul>
      )}
      {timeline.length > 0 ? (
        <section className="card" aria-label={t("Histórico do link")}>
          <h2>{t("Histórico do link")}</h2>
          <ol className="stack">
            {timeline.map((e, i) => (
              <li key={i}>
                {when(e.at)} · {t(ACTOR_LABEL[e.actor] ?? "Sistema")} · {t((EVENT[e.kind] ?? "Registro") as "Registro")}
                {e.kind === "link_shared" && typeof e.data?.how === "string" ? ` (${t(SHARE_LABEL[e.data.how as ShareHow] ?? "Outro meio")})` : ""}
                {e.kind === "customer_message" && typeof e.data?.message === "string" ? <span className="pre-wrap"> — {e.data.message}</span> : null}
              </li>
            ))}
          </ol>
        </section>
      ) : null}
    </main>
  );
}
