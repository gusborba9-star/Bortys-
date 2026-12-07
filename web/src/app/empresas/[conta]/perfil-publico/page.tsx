import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { companyFeatures } from "@/lib/data/modules";
import { catalogServices, contactPending, myPublicProfile } from "@/lib/data/profile";
import { isUuid } from "@/lib/invitations";
import { ACCENTS } from "@/lib/profile";
import { getT } from "@/lib/preferences.server";
import { saveProfile, saveServices, setPublished } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Perfil público · Bortys") };
}

const ACCENT_NAMES = { azul: "Azul", verde: "Verde", grafite: "Grafite", vinho: "Vinho", laranja: "Laranja" } as const;

const NOTICES = {
  salvo: ["Salvo. A página só muda para o público depois de publicada.", false],
  servicos: ["Serviços atualizados.", false],
  no_ar: ["A página está no ar.", false],
  fora_do_ar: ["A página saiu do ar.", false],
  invalido: ["Confira os dados informados.", true],
  endereco_em_uso: ["Este endereço já é de outra empresa. Escolha outro.", true],
  sem_recurso: ["O perfil público não está liberado para esta empresa.", true],
  sem_permissao: ["Seu acesso não permite esta alteração.", true],
} as const;

export default async function PublicProfileAdmin({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const { aviso } = await searchParams;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const [draft, features, services, pending] = await Promise.all([myPublicProfile(account.id), companyFeatures(account.id), catalogServices(account.id), contactPending(account.id)]);
  // só quem administra o acesso da empresa vê esta página
  if (draft === undefined) notFound();
  const enabled = features?.some((f) => f.feature_key === "crm.public_profile" && f.available) ?? false;
  const code = Array.isArray(aviso) ? aviso[0] : aviso;
  const notice = code && Object.hasOwn(NOTICES, code) ? NOTICES[code as keyof typeof NOTICES] : null;
  const livePath = draft ? `/p/${draft.slug}` : "";
  const chosen = new Set(draft?.services ?? []);
  const hidden = <input type="hidden" name="tenant" value={account.id} />;
  const v = (key: keyof NonNullable<typeof draft>) => (draft ? ((draft[key] as string | null) ?? "") : "");
  return (
    <main>
      <p>
        <Link href="/">{t("Voltar")}</Link>
      </p>
      <h1>{t("Perfil público")}</h1>
      <p className="muted">{account.name}</p>
      {notice ? (
        <p role={notice[1] ? "alert" : "status"} className={notice[1] ? "error" : "muted"}>
          {t(notice[0])}
        </p>
      ) : null}
      {draft ? (
        <p>
          <Link href={`/empresas/${account.id}/pedidos-de-contato`}>{t("Ver pedidos de contato")}</Link>
          {pending > 0 ? <span className="muted"> · {t("Pedidos aguardando")}: {pending}</span> : null}
        </p>
      ) : null}
      {!enabled ? (
        <p className="muted">{t("O perfil público não está liberado para esta empresa. Peça à Bortys para liberar.")}</p>
      ) : null}

      <section className="card" aria-label={t("Situação da página")}>
        <h2>{t("Situação da página")}</h2>
        {draft?.published ? (
          <>
            <p>
              {t("No ar em")}: <Link href={livePath}>{livePath}</Link>
            </p>
            <form action={setPublished}>
              {hidden}
              <input type="hidden" name="to" value="off" />
              <button type="submit">{t("Tirar do ar")}</button>
            </form>
          </>
        ) : (
          <>
            <p className="muted">{draft ? t("Rascunho: ninguém de fora vê esta página.") : t("Ainda não há página.")}</p>
            {draft && enabled ? (
              <form action={setPublished}>
                {hidden}
                <input type="hidden" name="to" value="on" />
                <button type="submit">{t("Publicar")}</button>
              </form>
            ) : null}
          </>
        )}
      </section>

      {enabled ? (
        <section className="card" aria-label={t("Dados da página")}>
          <h2>{t("Dados da página")}</h2>
          <p className="muted">{t("Tudo o que você preencher aqui aparece para qualquer pessoa quando a página estiver no ar.")}</p>
          <form action={saveProfile} className="stack">
            {hidden}
            <label>
              {t("Endereço da página")}
              <input name="slug" required minLength={3} maxLength={40} defaultValue={v("slug")} readOnly={draft?.published} pattern="[a-zA-Z0-9]+(-[a-zA-Z0-9]+)*" />
            </label>
            {draft?.published ? <p className="muted">{t("Para trocar o endereço, tire a página do ar antes.")}</p> : null}
            <label>
              {t("Nome")}
              <input name="name" required minLength={2} maxLength={80} defaultValue={v("display_name")} />
            </label>
            <label>
              {t("Frase de apresentação (opcional)")}
              <input name="tagline" maxLength={120} defaultValue={v("tagline")} />
            </label>
            <label>
              {t("Sobre (opcional)")}
              <textarea name="about" maxLength={1000} defaultValue={v("about")} />
            </label>
            <label>
              {t("Telefone (opcional)")}
              <input name="phone" inputMode="tel" maxLength={20} defaultValue={v("phone")} />
            </label>
            <label>
              {t("WhatsApp (opcional)")}
              <input name="whatsapp" inputMode="tel" maxLength={20} defaultValue={v("whatsapp")} />
            </label>
            <label>
              {t("E-mail de contato (opcional)")}
              <input name="email" type="email" maxLength={254} defaultValue={v("email")} />
            </label>
            <p className="muted">{t("Para publicar, informe pelo menos um destes três contatos.")}</p>
            <label>
              {t("Cidade (opcional)")}
              <input name="city" maxLength={80} defaultValue={v("city")} />
            </label>
            <label>
              {t("Estado, sigla (opcional)")}
              <input name="state" maxLength={2} defaultValue={v("state")} />
            </label>
            <label>
              {t("Endereço (opcional)")}
              <input name="address" maxLength={160} defaultValue={v("address_line")} />
            </label>
            <label>
              {t("Horários (opcional)")}
              <textarea name="hours" maxLength={400} defaultValue={v("hours")} />
            </label>
            <label>
              {t("Política de cancelamento (opcional)")}
              <textarea name="policy" maxLength={500} defaultValue={v("policy")} />
            </label>
            <label>
              {t("Cor de destaque")}
              <select name="accent" defaultValue={draft?.accent ?? "azul"}>
                {ACCENTS.map((accent) => (
                  <option key={accent} value={accent}>
                    {t(ACCENT_NAMES[accent])}
                  </option>
                ))}
              </select>
            </label>
            <label>
              <input type="checkbox" name="show_prices" defaultChecked={draft?.show_prices ?? false} /> {t("Mostrar os preços dos serviços")}
            </label>
            <label>
              <input type="checkbox" name="searchable" defaultChecked={draft?.searchable ?? false} /> {t("Permitir que buscadores como o Google indexem a página")}
            </label>
            <button type="submit">{t("Salvar rascunho")}</button>
          </form>
        </section>
      ) : null}

      {enabled && draft ? (
        <section className="card" aria-label={t("Serviços da página")}>
          <h2>{t("Serviços da página")}</h2>
          <p className="muted">{t("Nenhum serviço aparece sozinho: marque os que quer mostrar (até 30).")}</p>
          {services.length === 0 ? (
            <p className="muted">{t("Cadastre serviços no catálogo para poder mostrá-los.")}</p>
          ) : (
            <form action={saveServices} className="stack">
              {hidden}
              {services.map((service) => (
                <label key={service.id}>
                  <input type="checkbox" name="service" value={service.id} defaultChecked={chosen.has(service.id)} disabled={!service.active && !chosen.has(service.id)} />{" "}
                  {service.name}
                  {service.active ? "" : ` (${t("inativo")})`}
                </label>
              ))}
              <button type="submit">{t("Salvar serviços")}</button>
            </form>
          )}
        </section>
      ) : null}
    </main>
  );
}
