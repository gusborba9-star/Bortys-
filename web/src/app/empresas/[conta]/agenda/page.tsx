import type { Metadata } from "next";
import Link from "next/link";
import { notFound } from "next/navigation";
import { requireUser } from "@/lib/auth/session";
import { myAccounts } from "@/lib/data/access";
import { bookingsOfDay, catalogItems, customerNames, pickableCustomers, resources, tenantZone } from "@/lib/data/operations";
import { isUuid } from "@/lib/invitations";
import { NEXT_STATUS, bookingStatusLabel, operationsNotice, readDay } from "@/lib/operations";
import { getT } from "@/lib/preferences.server";
import { bookingServices, customerWallet, type CustomerWallet } from "@/lib/data/wallet";
import { randomUUID } from "node:crypto";
import { createBooking, createResource, moveBooking, reserveFromPackage, setBookingServices } from "./actions";

export async function generateMetadata(): Promise<Metadata> {
  return { title: (await getT())("Agenda · Bortys") };
}

const one = (v: string | string[] | undefined) => (Array.isArray(v) ? v[0] : v);

const todayIn = (tz: string) => new Intl.DateTimeFormat("en-CA", { timeZone: tz }).format(new Date());

const shift = (day: string, by: number) => new Date(Date.parse(`${day}T00:00:00Z`) + by * 86400000).toISOString().slice(0, 10);

export default async function SchedulePage({
  params,
  searchParams,
}: {
  params: Promise<{ conta: string }>;
  searchParams: Promise<{ unidade?: string | string[]; dia?: string | string[]; aviso?: string | string[] }>;
}) {
  await requireUser();
  const { conta } = await params;
  const t = await getT();
  const account = isUuid(conta) ? (await myAccounts()).find((a) => a.id === conta) : undefined;
  if (!account) notFound();
  const query = await searchParams;
  const units = account.units;
  const unit = units.find((u) => u.id === one(query.unidade)) ?? units[0];
  const tz = await tenantZone(account.id);
  const day = readDay(one(query.dia)) ?? todayIn(tz);
  const message = operationsNotice(one(query.aviso));
  if (!unit) {
    return (
      <main>
        <h1>{t("Agenda")}</h1>
        <p className="card">{t("Esta empresa ainda não tem unidades.")}</p>
      </main>
    );
  }
  const [rooms, bookings, items, people] = await Promise.all([
    resources(account.id, unit.id),
    bookingsOfDay(account.id, unit.id, day, tz),
    catalogItems(account.id),
    pickableCustomers(account.id),
  ]);
  const names = await customerNames(account.id, bookings.flatMap((b) => (b.customer_id ? [b.customer_id] : [])));
  // Carteira do cliente: pacotes com saldo para reservar no agendamento (só aparece a quem lê o financeiro).
  // É um complemento: se a leitura falhar, a agenda continua funcionando sem o botão.
  const openIds = [...new Set(bookings.filter((b) => b.customer_id && ["held", "confirmed", "in_progress"].includes(b.status)).map((b) => b.customer_id as string))];
  const wallets = new Map<string, CustomerWallet | null>(await Promise.all(openIds.map(async (id) => [id, await customerWallet(account.id, unit.id, id).catch(() => null)] as const)));
  const bookingItems = await bookingServices(account.id, unit.id, bookings.map((b) => b.id)).catch((e: unknown) => {
    console.error("booking_services_of", e);
    return new Map<string, Awaited<ReturnType<typeof bookingServices>> extends Map<string, infer V> ? V : never>();
  });
  const reserved = (w: CustomerWallet | null | undefined, booking: string) =>
    (w?.entries ?? []).filter((e) => e.kind === "hold" && e.ref_id === booking).length > (w?.entries ?? []).filter((e) => (e.kind === "release" || e.kind === "consume") && e.ref_id === booking).length;
  const clock = new Intl.DateTimeFormat("pt-BR", { timeZone: tz, hour: "2-digit", minute: "2-digit" });
  const link = (d: string) => `/empresas/${account.id}/agenda?unidade=${unit.id}&dia=${d}`;
  const services = items.filter((i) => i.kind === "service" && i.active);
  const activeRooms = rooms.filter((r) => r.active);
  return (
    <main>
      <h1>{t("Agenda")}</h1>
      <p className="muted">
        {account.name} · {unit.name}
      </p>
      {message ? (
        <p role={message.failed ? "alert" : "status"} className={message.failed ? "error" : "ok"}>
          {t(message.text)}
        </p>
      ) : null}
      {units.length > 1 ? (
        <form method="get" className="stack">
          <input type="hidden" name="dia" value={day} />
          <label>
            {t("Unidade")}
            <select name="unidade" defaultValue={unit.id}>
              {units.map((u) => (
                <option key={u.id} value={u.id}>
                  {u.name}
                </option>
              ))}
            </select>
          </label>
          <button type="submit">{t("Ver")}</button>
        </form>
      ) : null}
      <p>
        <Link href={`/empresas/${account.id}/agenda/disponibilidade?unidade=${unit.id}`}>{t("Horários, equipe e reserva pública")}</Link>
        {" · "}
        <Link href={`/empresas/${account.id}/agenda/remarcacao?unidade=${unit.id}`}>{t("Remarcação por link")}</Link>
      </p>
      <p>
        <Link href={link(shift(day, -1))} prefetch={false}>{t("Dia anterior")}</Link> · <strong>{day}</strong> ·{" "}
        <Link href={link(shift(day, 1))} prefetch={false}>{t("Dia seguinte")}</Link>
      </p>
      {rooms.length === 0 ? (
        <p className="card">{t("Nenhum recurso nesta unidade ainda. Cadastre uma sala, cadeira ou profissional abaixo.")}</p>
      ) : (
        rooms.map((room) => {
          const mine = bookings.filter((b) => b.resource_id === room.id);
          return (
            <section key={room.id} className="card" aria-label={room.name}>
              <h2>{room.name}</h2>
              {mine.length === 0 ? (
                <p className="muted">{t("Nada marcado neste dia.")}</p>
              ) : (
                <ul>
                  {mine.map((b) => (
                    <li key={b.id}>
                      {clock.format(new Date(b.starts_at))}–{clock.format(new Date(b.ends_at))} ·{" "}
                      {b.customer_id ? (names.get(b.customer_id) ?? t("Cliente")) : t("Reserva pelo perfil público")} ·{" "}
                      {t(bookingStatusLabel(b.status))}
                      {(bookingItems.get(b.id) ?? []).length > 0 ? <> · {(bookingItems.get(b.id) ?? []).map((x: { name: string }) => x.name).join(", ")}</> : null}
                      {b.customer_id === null && b.status === "held" ? (
                        <>
                          {" "}
                          <Link href={`/empresas/${account.id}/pedidos-de-contato`}>{t("Tratar nos pedidos de contato")}</Link>
                        </>
                      ) : null}
                      {b.customer_id && ["held", "confirmed", "in_progress"].includes(b.status) && wallets.get(b.customer_id) ? (
                        reserved(wallets.get(b.customer_id), b.id) ? (
                          <> · <strong>{t("Pacote reservado")}</strong></>
                        ) : (
                          (() => {
                            const own = new Set<string>((bookingItems.get(b.id) ?? []).map((x: { item: string }) => x.item));
                            const open = wallets.get(b.customer_id as string)!.instruments.filter((i) => i.measure === "units" && i.situation === "active" && Number(i.available) > 0);
                            // só reserva o pacote cujo serviço é o do agendamento; sem serviço registrado (agendamento antigo), pede para registrar
                            const packs = open.filter((i) => i.catalog_item_id === null || own.has(i.catalog_item_id));
                            if (open.length > 0 && packs.length === 0) {
                              return (
                                <form action={setBookingServices} className="inline">
                                  <input type="hidden" name="tenant" value={account.id} />
                                  <input type="hidden" name="unit" value={unit.id} />
                                  <input type="hidden" name="day" value={day} />
                                  <input type="hidden" name="booking" value={b.id} />
                                  <select name="item" aria-label={t("Serviço do agendamento")} defaultValue={open[0]?.catalog_item_id ?? ""}>
                                    {services.map((sv) => (
                                      <option key={sv.id} value={sv.id}>{sv.name}</option>
                                    ))}
                                  </select>
                                  <button type="submit">{t("Registrar serviço")}</button>
                                </form>
                              );
                            }
                            return packs.length > 0 ? (
                              <form action={reserveFromPackage} className="inline">
                                <input type="hidden" name="tenant" value={account.id} />
                                <input type="hidden" name="unit" value={unit.id} />
                                <input type="hidden" name="day" value={day} />
                                <input type="hidden" name="booking" value={b.id} />
                                <input type="hidden" name="key" value={randomUUID()} />
                                <select name="instrument" aria-label={t("Pacote do cliente")}>
                                  {packs.map((i) => (
                                    <option key={i.id} value={i.id}>{i.title} · {i.service_name ?? ""} · {t("restam")} {i.available}</option>
                                  ))}
                                </select>
                                <button type="submit">{t("Reservar do pacote")}</button>
                              </form>
                            ) : null;
                          })()
                        )
                      ) : null}
                      {(NEXT_STATUS[b.status] ?? [])
                        .filter((next) => b.customer_id !== null || next.to !== "confirmed")
                        .map((next) => (
                        <form key={next.to} action={moveBooking} className="inline">
                          <input type="hidden" name="tenant" value={account.id} />
                          <input type="hidden" name="unit" value={unit.id} />
                          <input type="hidden" name="day" value={day} />
                          <input type="hidden" name="id" value={b.id} />
                          <input type="hidden" name="to" value={next.to} />
                          <button type="submit">{t(next.label)}</button>
                        </form>
                      ))}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          );
        })
      )}
      {activeRooms.length > 0 && services.length > 0 && people.length > 0 ? (
        <section className="card" aria-label={t("Novo agendamento")}>
          <h2>{t("Novo agendamento")}</h2>
          <form action={createBooking} className="stack">
            <input type="hidden" name="tenant" value={account.id} />
            <input type="hidden" name="unit" value={unit.id} />
            <input type="hidden" name="day" value={day} />
            <label>
              {t("Recurso")}
              <select name="resource" required>
                {activeRooms.map((r) => (
                  <option key={r.id} value={r.id}>{r.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Cliente")}
              <select name="customer" required>
                {people.map((p) => (
                  <option key={p.id} value={p.id}>{p.name}</option>
                ))}
              </select>
            </label>
            <label>
              {t("Serviço")}
              <select name="item" required>
                {services.map((s) => (
                  <option key={s.id} value={s.id}>{s.name} ({t("{count} min", { count: s.duration_min ?? 0 })})</option>
                ))}
              </select>
            </label>
            <label>
              {t("Início")}
              <input type="datetime-local" name="start" required defaultValue={`${day}T09:00`} />
            </label>
            <label>
              <input type="checkbox" name="hold" /> {t("Só reservar por 15 minutos")}
            </label>
            <button type="submit">{t("Agendar")}</button>
          </form>
        </section>
      ) : (
        <p className="muted">
          {t("Para agendar é preciso ter um recurso, um serviço no catálogo e um cliente ativo.")}
        </p>
      )}
      <section className="card" aria-label={t("Novo recurso")}>
        <h2>{t("Novo recurso")}</h2>
        <form action={createResource} className="stack">
          <input type="hidden" name="tenant" value={account.id} />
          <input type="hidden" name="unit" value={unit.id} />
          <input type="hidden" name="day" value={day} />
          <label>
            {t("Nome do recurso")}
            <input name="name" required maxLength={200} />
          </label>
          <button type="submit">{t("Cadastrar recurso")}</button>
        </form>
      </section>
    </main>
  );
}
