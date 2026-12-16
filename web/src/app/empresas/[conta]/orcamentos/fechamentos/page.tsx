import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { ATTENTION_LABEL, WAITING_LABEL, closingNotice, rankBoard, type BoardRow } from "@/lib/closing";
import { myAccounts } from "@/lib/data/access";
import { closingBoard, closingSettings } from "@/lib/data/closing";
import { customerNames } from "@/lib/data/operations";
import { formatDateTime } from "@/lib/i18n/format";
import { isUuid } from "@/lib/invitations";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { quoteStatusLabel } from "@/lib/sales";
import { retireTerms, saveTerms, savePolicy } from "../closing-actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Fechamentos · Bortys") };
}

export default async function ClosingBoardPage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const { aviso } = await searchParams;
  const message = closingNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const units = account.units.filter((u) => u.state === "active");
  const [perUnit, settings] = await Promise.all([Promise.all(units.map((u) => closingBoard(account.id, u.id))), closingSettings(account.id)]);
  const unitName = new Map(units.map((u) => [u.id, u.name]));
  const rows: (BoardRow & { unit_id: string })[] = rankBoard(
    perUnit.flatMap((list, i) => (list ?? []).map((r) => ({ ...r, unit_id: units[i]!.id }))),
  ) as (BoardRow & { unit_id: string })[];
  const names = await customerNames(account.id, rows.map((r) => r.customer_id));
  const when = (iso: string) => formatDateTime(t.locale, iso, "short");
  const denied = perUnit.every((list) => list === null) && !settings;
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/orcamentos`}>{t("Voltar aos orçamentos")}</Link>
      </p>
      <h1>{t("Fechamentos")}</h1>
      <p className="muted">{t("Do orçamento enviado ao aceite, à efetivação e à ordem de serviço. O que pede ação aparece primeiro.")}</p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>{t(message.text)}</p>
      ) : null}
      {denied ? (
        <p className="muted">{t("Seu acesso não permite ver os fechamentos.")}</p>
      ) : rows.length === 0 ? (
        <p className="muted">{t("Nenhum orçamento enviado ainda.")}</p>
      ) : (
        <ul className="stack">
          {rows.map((r) => (
            <li key={`${r.unit_id}-${r.quote_id}`} className="card" data-attention={r.attention ?? ""}>
              <p>
                <Link href={`/empresas/${account.id}/orcamentos/${r.quote_id}`}>{names.get(r.customer_id) ?? t("Cliente")}</Link>
                {" · "}{formatMoney(r.total_cents)} · {t(quoteStatusLabel(r.status))}
                {units.length > 1 ? ` · ${unitName.get(r.unit_id) ?? ""}` : ""}
              </p>
              {r.attention ? <p role="status"><strong>{t(ATTENTION_LABEL[r.attention] ?? "Registro")}</strong></p> : null}
              <p className="muted">
                {t(WAITING_LABEL[r.waiting_on] ?? "Registro")}
                {r.proposed ? ` · ${r.views > 0 ? t("aberto {count} vez(es)", { count: Number(r.views) }) : t("ainda não aberto")}` : ""}
                {r.accepted && r.accepted_at ? ` · ${t("aceito em {date}", { date: when(r.accepted_at) })}` : ""}
                {r.valid_until && r.status === "sent" ? ` · ${t("vale até {date}", { date: when(r.valid_until) })}` : ""}
              </p>
            </li>
          ))}
        </ul>
      )}
      {settings ? (
        <>
          <section className="card" aria-label={t("Regras do fechamento")}>
            <h2>{t("Regras do fechamento")}</h2>
            {settings.can_edit ? (
              <form action={savePolicy} className="stack">
                <input type="hidden" name="tenant" value={account.id} />
                <label className="inline"><input type="checkbox" name="acceptance" defaultChecked={settings.policy.require_acceptance} /> {t("Exigir o aceite do cliente")}</label>
                <label className="inline"><input type="checkbox" name="formalization" defaultChecked={settings.policy.require_formalization} /> {t("Exigir formalização")}</label>
                <label className="inline"><input type="checkbox" name="deposit" defaultChecked={settings.policy.require_deposit} /> {t("Exigir o sinal pago para abrir a ordem de serviço")}</label>
                <label className="inline"><input type="checkbox" name="auto" defaultChecked={settings.policy.auto_effectuate} /> {t("Efetivar sozinho quando tudo estiver cumprido")}</label>
                <label>
                  {t("Validade padrão do Link de Aceite em dias")}
                  <input name="days" inputMode="numeric" defaultValue={String(settings.policy.link_days)} pattern="\d{1,2}" required />
                </label>
                <button type="submit">{t("Salvar regras")}</button>
              </form>
            ) : (
              <p className="muted">{t("Só quem aprova orçamentos altera as regras.")}</p>
            )}
          </section>
          <section className="card" aria-label={t("Termos")}>
            <h2>{t("Termos")}</h2>
            <p className="muted">{t("O cliente lê o texto dos termos junto com a proposta. Cada mudança cria uma nova versão; as propostas já emitidas mantêm a versão que o cliente viu.")}</p>
            <ul>
              {settings.terms.map((x) => (
                <li key={x.id}>
                  <strong>{x.title}</strong> · {t("versão {version}", { version: x.version })} · {x.active ? t("ativo") : t("aposentado")}
                  {x.active && settings.can_edit ? (
                    <form action={retireTerms} className="inline">
                      <input type="hidden" name="tenant" value={account.id} />
                      <input type="hidden" name="terms" value={x.id} />
                      <button type="submit">{t("Aposentar")}</button>
                    </form>
                  ) : null}
                </li>
              ))}
            </ul>
            {settings.can_edit ? (
              <form action={saveTerms} className="stack">
                <input type="hidden" name="tenant" value={account.id} />
                <label>
                  {t("Título")}
                  <input name="title" minLength={2} maxLength={120} required />
                </label>
                <label>
                  {t("Texto dos termos")}
                  <textarea name="body" rows={8} minLength={10} maxLength={20000} required />
                </label>
                <button type="submit">{t("Salvar nova versão dos termos")}</button>
              </form>
            ) : null}
          </section>
        </>
      ) : null}
    </main>
  );
}
