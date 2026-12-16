import type { Metadata } from "next";
import { randomUUID } from "node:crypto";
import { PrintButton } from "@/components/print-button";
import { publicNotice, readDeposit, readPublicView, readToken, type PublicView } from "@/lib/closing";
import { formatDateTime } from "@/lib/i18n/format";
import { formatMoney } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { reportFailure } from "@/lib/report";
import { createAnonymousClient } from "@/lib/supabase/anon";
import { acceptProposal, requestChange, requestDepositPayment } from "./actions";

/** Página sem login, para quem recebeu o link: nunca indexa, nunca manda a origem para outro site. */
export async function generateMetadata(): Promise<Metadata> {
  return { title: "Bortys", robots: { index: false, follow: false }, referrer: "no-referrer" };
}

type Params = { params: Promise<{ codigo: string }>; searchParams: Promise<{ aviso?: string | string[] }> };

/** Uma resposta só para tudo o que não vale (código malformado, inexistente, vencido, revogado, empresa suspensa). */
async function unavailable() {
  const t = await getT();
  return (
    <main>
      <h1>{t("Proposta indisponível")}</h1>
      <p>{t("Este link não está mais disponível. Peça um novo link à empresa que o enviou.")}</p>
    </main>
  );
}

export default async function AcceptancePage({ params, searchParams }: Params) {
  const token = readToken((await params).codigo);
  if (!token) return unavailable();
  const { data, error } = await (await createAnonymousClient()).rpc("acceptance_view", { p_token: token });
  if (error) {
    if (error.code !== "53400") await reportFailure("acceptance_view", error);
    const t = await getT();
    return (
      <main>
        <h1>{t("Não foi possível abrir agora")}</h1>
        <p>{t("Tente de novo em instantes.")}</p>
      </main>
    );
  }
  const view: PublicView | null = readPublicView(data);
  if (!view) return unavailable();
  const t = await getT();
  // o sinal só aparece depois do aceite; a leitura falhar não derruba a proposta (o cliente continua vendo o comprovante)
  const deposit = view.accepted ? readDeposit((await (await createAnonymousClient()).rpc("acceptance_deposit", { p_token: token })).data) : null;
  const { aviso } = await searchParams;
  const notice = publicNotice(Array.isArray(aviso) ? aviso[0] : aviso);
  const p = view.proposal;
  const when = (iso: string) => formatDateTime(t.locale, iso, "short");
  // gerada a cada abertura; o mesmo envio repetido (duplo clique, rede ruim) reaproveita a chave e não duplica
  const key = randomUUID().replaceAll("-", "");
  return (
    <main className="stack">
      <header>
        <p className="muted">{p.company}</p>
        <h1>{t("Sua proposta")}</h1>
        {p.customer ? <p>{t("Para {name}", { name: p.customer })}</p> : null}
      </header>
      {notice ? (
        <p role={notice.failed ? "alert" : "status"} className={notice.failed ? "error" : "ok"}>{t(notice.text)}</p>
      ) : null}
      <section className="card" aria-label={t("Itens da proposta")}>
        <ul className="stack">
          {p.lines.map((l, i) => (
            <li key={i}>
              <strong>{l.description}</strong>
              <br />
              <span className="muted">{Number(l.quantity)} × {formatMoney(l.unit_price_cents)}</span> = {formatMoney(l.subtotal_cents)}
            </li>
          ))}
        </ul>
        <p>
          <strong>{t("Total")}: {formatMoney(p.total_cents)}</strong>
        </p>
        {p.valid_until ? <p className="muted">{t("Proposta válida até {date}", { date: when(p.valid_until) })}</p> : null}
      </section>
      {p.terms ? (
        <section className="card" aria-label={t("Termos")}>
          <h2>{p.terms.title}</h2>
          <p className="pre-wrap">{p.terms.body}</p>
        </section>
      ) : null}
      {view.accepted && deposit && deposit.state !== "none" ? (
        <section className="card" aria-label={t("Sinal")}>
          <h2>{t("Sinal")}</h2>
          {deposit.state === "paid" ? (
            <p role="status">{t("O sinal está pago. Obrigado.")}</p>
          ) : (
            <>
              <p>
                {t("Valor a pagar")}: <strong>{formatMoney(deposit.amount_cents ?? 0)}</strong>
                {deposit.state === "partial" ? <span className="muted"> ({t("já pago parte do total de {total}", { total: formatMoney(deposit.total_cents ?? 0) })})</span> : null}
              </p>
              {deposit.attempt?.live && deposit.attempt.checkout_url ? (
                <p>
                  <a href={deposit.attempt.checkout_url} rel="noopener noreferrer nofollow" target="_blank">{t("Ir para o pagamento")}</a>
                </p>
              ) : deposit.attempt?.live ? (
                <p className="muted" role="status">{t("Preparando o seu pagamento. Atualize esta página em instantes.")}</p>
              ) : deposit.provider === "ready" ? (
                <form action={requestDepositPayment} className="stack">
                  <input type="hidden" name="token" value={token} />
                  <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
                  <button type="submit">{t("Pagar o sinal")}</button>
                </form>
              ) : (
                <p className="muted">{t("O pagamento online ainda não está disponível nesta empresa. Combine a forma de pagamento com ela.")}</p>
              )}
              <p className="muted">{t("O pagamento só é confirmado quando o provedor avisa a empresa. Voltar para esta página não confirma nada.")}</p>
            </>
          )}
        </section>
      ) : null}
      {view.accepted ? (
        <section className="card" role="status" aria-label={t("Comprovante de aceite")}>
          <h2>{t("Proposta aceita")}</h2>
          <p>
            {t("Aceita por {name} em {date}.", { name: view.signer ?? "", date: view.accepted_at ? when(view.accepted_at) : "" })}
          </p>
          <p className="muted">{t("Referência")}: {view.reference} · {t("Versão da proposta")}: {view.proposal_hash.slice(0, 12)}</p>
          <p className="muted">{t("Guarde este comprovante. A empresa tem o mesmo registro.")}</p>
          <PrintButton />
        </section>
      ) : view.can_accept ? (
        <>
          <section className="card" aria-label={t("Aceitar a proposta")}>
            <h2>{t("Aceitar a proposta")}</h2>
            <form action={acceptProposal} className="stack">
              <input type="hidden" name="token" value={token} />
              <input type="hidden" name="proposal_hash" value={view.proposal_hash} />
              <input type="hidden" name="terms_hash" value={view.terms_hash ?? ""} />
              <input type="hidden" name="key" value={key} />
              <label>
                {t("Seu nome completo")}
                <input name="name" autoComplete="name" minLength={2} maxLength={80} required />
              </label>
              <label className="inline">
                <input type="checkbox" name="consent" required /> {t("Li a proposta e os termos e aceito.")}
              </label>
              <button type="submit">{t("Aceitar")}</button>
            </form>
            <p className="muted">{t("Registramos o seu nome, a data e a versão que você viu, e um resumo do seu aparelho e da sua rede para a segurança do aceite.")}</p>
          </section>
          <section className="card" aria-label={t("Pedir um ajuste")}>
            <h2>{t("Pedir um ajuste")}</h2>
            <p className="muted">{t("Quer mudar algo antes de aceitar? Escreva aqui; a empresa vê o seu recado.")}</p>
            <form action={requestChange} className="stack">
              <input type="hidden" name="token" value={token} />
              <input type="hidden" name="key" value={randomUUID().replaceAll("-", "")} />
              <label>
                {t("Seu recado")}
                <textarea name="message" rows={3} minLength={3} maxLength={500} required />
              </label>
              <button type="submit">{t("Enviar pedido de ajuste")}</button>
            </form>
          </section>
        </>
      ) : (
        <p className="muted">{t("Esta proposta não está mais aberta para aceite. Fale com a empresa.")}</p>
      )}
      <p className="muted">{t("O link vale até {date}.", { date: when(view.expires_at) })}</p>
    </main>
  );
}
