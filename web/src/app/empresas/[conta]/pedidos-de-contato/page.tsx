import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { contactInbox, contactMatches, type ContactMatch, type ContactRequest, type ContactStatus } from "@/lib/data/profile";
import { isUuid } from "@/lib/invitations";
import { formatPhone, mailLink, telLink, whatsappLink } from "@/lib/profile";
import type { Message } from "@/lib/i18n/translate";
import { getT } from "@/lib/preferences.server";
import { convertContact, handleContact } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Pedidos de contato · Bortys") };
}

const TABS = { novos: "new", quarentena: "quarantine", aceitos: "accepted", descartados: "dismissed" } as const;
const TAB_NAMES = { novos: "Novos", quarentena: "Em quarentena", aceitos: "Aceitos", descartados: "Descartados" } as const;
const KINDS = { contact: "Contato", quote: "Orçamento", booking: "Horário" } as const;
const REASONS = { link: "Contém link", repeat: "Mensagem repetida por outros contatos" } as const;
const NOTICES = {
  accept: ["Pedido aceito. Siga com o cliente e o orçamento no fluxo normal.", false],
  dismiss: ["Pedido descartado.", false],
  release: ["Pedido liberado da quarentena.", false],
  convertido: ["Pedido convertido em cliente e solicitação. Nada foi confirmado: o orçamento é rascunho e o horário se marca na agenda.", false],
  escolha: ["Já existe cadastro parecido: escolha usar um deles ou confirme que é outra pessoa.", true],
  invalido: ["Não foi possível tratar este pedido.", true],
  sem_permissao: ["Seu acesso não permite tratar pedidos.", true],
} as const;

export default async function ContactInbox({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aba?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const query = await searchParams;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const tabParam = Array.isArray(query.aba) ? query.aba[0] : query.aba;
  const tab = tabParam && Object.hasOwn(TABS, tabParam) ? (tabParam as keyof typeof TABS) : "novos";
  const rows = await contactInbox(account.id, TABS[tab] as ContactStatus);
  // só quem edita clientes vê a caixa
  if (rows === undefined) notFound();
  // só os pedidos com cadastro parecido pedem a lista
  const matches = new Map<string, ContactMatch[]>(
    await Promise.all(rows.filter((r) => r.matches > 0).map(async (r) => [r.id, await contactMatches(account.id, r.id)] as const)),
  );
  const code = Array.isArray(query.aviso) ? query.aviso[0] : query.aviso;
  const notice = code && Object.hasOwn(NOTICES, code) ? NOTICES[code as keyof typeof NOTICES] : null;
  const button = (row: ContactRequest, action: string, label: Message, primary = false) => (
    <form action={handleContact}>
      <input type="hidden" name="tenant" value={account.id} />
      <input type="hidden" name="id" value={row.id} />
      <input type="hidden" name="action" value={action} />
      <button type="submit" className={primary ? "primary" : "ghost"}>
        {t(label)}
      </button>
    </form>
  );
  return (
    <main>
      <p>
        <Link href={`/empresas/${account.id}/perfil-publico`}>{t("Voltar")}</Link>
      </p>
      <h1>{t("Pedidos de contato")}</h1>
      <p className="muted">{account.name}</p>
      <nav aria-label={t("Situação")} className="actions">
        {(Object.keys(TABS) as (keyof typeof TABS)[]).map((key) => (
          <Link key={key} href={`?aba=${key}`} className={key === tab ? "button primary" : "button"} aria-current={key === tab ? "page" : undefined}>
            {t(TAB_NAMES[key])}
          </Link>
        ))}
      </nav>
      {notice ? (
        <p role={notice[1] ? "alert" : "status"} className={notice[1] ? "error" : "muted"}>
          {t(notice[0])}
        </p>
      ) : null}
      {tab === "quarentena" ? <p className="muted">{t("Estes pedidos pareciam lixo e não entram na caixa. Libere os que forem de pessoas reais.")}</p> : null}
      {rows.length === 0 ? <p className="muted">{t("Nenhum pedido aqui.")}</p> : null}
      <ul className="stack">
        {rows.map((row) => (
          <li key={row.id} className="card">
            <h2>
              {row.name} <span className="muted">· {t(KINDS[row.kind])}</span>
            </h2>
            <p>{row.message}</p>
            {row.service ? <p className="muted">{t("Serviço de interesse")}: {row.service}</p> : null}
            {row.reason ? <p className="muted">{t(REASONS[row.reason])}</p> : null}
            <p className="actions">
              {row.phone ? <a href={whatsappLink(row.phone)} rel="noopener noreferrer">{formatPhone(row.phone)}</a> : null}
              {row.phone ? <a href={telLink(row.phone)}>{t("Ligar")}</a> : null}
              {row.email ? <a href={mailLink(row.email)}>{row.email}</a> : null}
            </p>
            <p className="muted">{new Date(row.created_at).toLocaleString(t.locale)}</p>
            {row.status === "new" ? (
              <>
                {account.units.length > 0 ? (
                  <form action={convertContact} className="stack">
                    <input type="hidden" name="tenant" value={account.id} />
                    <input type="hidden" name="id" value={row.id} />
                    {(matches.get(row.id) ?? []).length > 0 ? (
                      <fieldset>
                        <legend>{t("Já existe cadastro parecido")}</legend>
                        {(matches.get(row.id) ?? []).map((m) => (
                          <label key={m.customer_id} className="check">
                            <input type="radio" name="customer" value={m.customer_id} required />
                            {t("Usar")} {m.name} · {m.matched_by === "phone" ? t("mesmo telefone") : t("mesmo e-mail")}
                          </label>
                        ))}
                        <label className="check">
                          <input type="radio" name="customer" value="new" required />
                          {t("É outra pessoa: criar cadastro novo")}
                        </label>
                      </fieldset>
                    ) : null}
                    {account.units.length > 1 ? (
                      <label>
                        {t("Unidade")}
                        <select name="unit" required>
                          {account.units.map((u) => (
                            <option key={u.id} value={u.id}>
                              {u.name}
                            </option>
                          ))}
                        </select>
                      </label>
                    ) : (
                      <input type="hidden" name="unit" value={account.units[0]?.id ?? ""} />
                    )}
                    <label className="check">
                      <input type="checkbox" name="quote" />
                      {t("Gerar orçamento em rascunho")}
                    </label>
                    <button type="submit" className="primary">
                      {t("Converter em cliente")}
                    </button>
                  </form>
                ) : null}
                <div className="actions">
                  {button(row, "dismiss", "Descartar")}
                  {button(row, "accept", "Só marcar como aceito")}
                </div>
              </>
            ) : null}
            {row.status === "accepted" && row.customer_id ? (
              <p className="actions">
                <Link href={`/empresas/${account.id}/clientes/${row.customer_id}`}>{t("Abrir cliente")}</Link>
                {row.quote_id ? <Link href={`/empresas/${account.id}/orcamentos/${row.quote_id}`}>{t("Abrir orçamento")}</Link> : null}
              </p>
            ) : null}
            {row.status === "quarantine" ? (
              <div className="actions">
                {button(row, "release", "Liberar", true)}
                {button(row, "dismiss", "Descartar")}
              </div>
            ) : null}
          </li>
        ))}
      </ul>
    </main>
  );
}
