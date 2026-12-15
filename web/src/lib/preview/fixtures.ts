// Dados sintéticos da prévia. Tudo aqui é inventado: nada vem de banco, de Production ou de pessoa real.
// Os identificadores são fixos para que as telas e os testes sejam repetíveis.

export const PREVIEW_USER = { id: "00000000-0000-4000-8000-000000000001", email: "demonstracao@previa.invalid" };
export const PREVIEW_TENANT = "00000000-0000-4000-8000-0000000000a1";
export const PREVIEW_UNIT = "00000000-0000-4000-8000-0000000000b1";
const UNIT = PREVIEW_UNIT;
const T = PREVIEW_TENANT;
export const PREVIEW_QUOTE = "00000000-0000-4000-8000-00000000aa01";
export const PREVIEW_ORDER = "00000000-0000-4000-8000-00000000bb01";
const id = (prefix: string, n: number) => `00000000-0000-4000-8000-${prefix}${String(n).padStart(12 - prefix.length, "0")}`;

const MODULES = [
  ["customers", "Clientes"], ["requests", "Solicitações"], ["quotes", "Orçamentos"], ["orders", "Ordens de serviço"],
  ["schedule", "Agenda"], ["catalog", "Catálogo"], ["stock", "Estoque"], ["finance", "Financeiro"],
  ["followups", "Acompanhamento"], ["channel", "Canal do cliente"],
] as const;

export const MODULE_KEYS: string[] = MODULES.map(([key]) => key);

export const moduleRows = MODULES.map(([module_key, name]) => ({
  module_key, name, state: "active", enabled: true, entitled: true, entitled_until: null,
  rollout: null, allowlisted: null, waiting_on: [], required_by: [],
}));

const customer = (n: number, name: string, status = "active") => ({
  id: `00000000-0000-4000-8000-00000000c${String(n).padStart(3, "0")}`, tenant_id: PREVIEW_TENANT, name,
  phone: `+55 11 90000-00${String(n).padStart(2, "0")}`, email: `cliente${n}@previa.invalid`, status, merged_into: null,
  source_system: null, source_code: null,
});

export const TABLES: Record<string, Record<string, unknown>[]> = {
  tenants: [{ id: PREVIEW_TENANT, name: "Empresa de demonstração", status: "active", timezone: "America/Sao_Paulo", team_term: "team" }],
  units: [{ id: UNIT, tenant_id: PREVIEW_TENANT, name: "Unidade Centro", state: "active" }],
  memberships: [{ id: "00000000-0000-4000-8000-0000000000d1", tenant_id: PREVIEW_TENANT, user_id: PREVIEW_USER.id, status: "active" }],
  customers: [customer(1, "Ana Souza"), customer(2, "Bruno Lima"), customer(3, "Carla Mendes"), customer(4, "Diego Rocha", "inactive")],
  catalog_items: [
    { id: "00000000-0000-4000-8000-00000000e001", tenant_id: PREVIEW_TENANT, name: "Banho e tosa", kind: "service", price_cents: 8000, duration_minutes: 60, active: true },
    { id: "00000000-0000-4000-8000-00000000e002", tenant_id: PREVIEW_TENANT, name: "Troca de tela", kind: "service", price_cents: 25000, duration_minutes: 90, active: true },
    { id: "00000000-0000-4000-8000-00000000e003", tenant_id: PREVIEW_TENANT, name: "Ração 10 kg", kind: "product", price_cents: 17000, duration_minutes: null, active: true },
  ],
  resources: [{ id: "00000000-0000-4000-8000-00000000f001", tenant_id: PREVIEW_TENANT, unit_id: UNIT, name: "Bancada 1", active: true }],
  bookings: [],
  service_requests: [
    { id: id("5e", 1), tenant_id: T, unit_id: UNIT, customer_id: customer(2, "").id, summary: "Orçamento de troca de tela", status: "open", created_at: "2026-12-10T13:00:00Z" },
  ],
  quotes: [
    { id: PREVIEW_QUOTE, tenant_id: T, unit_id: UNIT, customer_id: customer(1, "").id, status: "approved", total_cents: 33000, valid_until: "2026-12-31", created_at: "2026-12-01T12:00:00Z" },
    { id: id("aa", 2), tenant_id: T, unit_id: UNIT, customer_id: customer(2, "").id, status: "sent", total_cents: 8000, valid_until: "2026-12-30", created_at: "2026-12-08T12:00:00Z" },
    { id: id("aa", 3), tenant_id: T, unit_id: UNIT, customer_id: customer(3, "").id, status: "draft", total_cents: 17000, valid_until: null, created_at: "2026-12-12T12:00:00Z" },
  ],
  quote_lines: [
    { id: id("a1", 1), tenant_id: T, quote_id: PREVIEW_QUOTE, description: "Troca de tela", quantity: 1, unit_price_cents: 25000, catalog_item_id: "00000000-0000-4000-8000-00000000e002" },
    { id: id("a1", 2), tenant_id: T, quote_id: PREVIEW_QUOTE, description: "Banho e tosa", quantity: 1, unit_price_cents: 8000, catalog_item_id: "00000000-0000-4000-8000-00000000e001" },
    { id: id("a1", 3), tenant_id: T, quote_id: id("aa", 2), description: "Banho e tosa", quantity: 1, unit_price_cents: 8000, catalog_item_id: "00000000-0000-4000-8000-00000000e001" },
    { id: id("a1", 4), tenant_id: T, quote_id: id("aa", 3), description: "Ração 10 kg", quantity: 1, unit_price_cents: 17000, catalog_item_id: "00000000-0000-4000-8000-00000000e003" },
  ],
  work_orders: [
    { id: PREVIEW_ORDER, tenant_id: T, unit_id: UNIT, customer_id: customer(1, "").id, quote_id: PREVIEW_QUOTE, status: "done", created_at: "2026-12-02T12:00:00Z" },
  ],
  stock_items: [{ id: id("57", 1), tenant_id: T, unit_id: UNIT, catalog_item_id: "00000000-0000-4000-8000-00000000e003", on_hand: 12 }],
  stock_movements: [
    { id: id("58", 1), tenant_id: T, unit_id: UNIT, stock_item_id: id("57", 1), delta: 20, reason: "purchase", created_at: "2026-12-01T10:00:00Z" },
    { id: id("58", 2), tenant_id: T, unit_id: UNIT, stock_item_id: id("57", 1), delta: -8, reason: "sale", created_at: "2026-12-05T10:00:00Z" },
  ],
  ledger_entries: [
    { id: id("1e", 1), tenant_id: T, unit_id: UNIT, direction: "in", amount_cents: 33000, source_type: "work_order", source_id: PREVIEW_ORDER, reverses_id: null, created_at: "2026-12-03T12:00:00Z" },
  ],
  legal_entities: [{ id: "00000000-0000-4000-8000-00000000ee01", tenant_id: T, name: "Empresa de demonstração LTDA", active: true }],
  customer_assets: [],
  consent_records: [],
  roles: [{ id: "00000000-0000-4000-8000-0000000000e1", tenant_id: PREVIEW_TENANT, name: "Proprietário", is_owner: true }],
  role_assignments: [{ id: "00000000-0000-4000-8000-0000000000e2", tenant_id: PREVIEW_TENANT, membership_id: "00000000-0000-4000-8000-0000000000d1", role_id: "00000000-0000-4000-8000-0000000000e1", unit_id: null }],
  permissions: [{ code: "customers.read", description: "Ler clientes" }],
  role_permissions: [{ role_id: "00000000-0000-4000-8000-0000000000e1", permission_code: "customers.read" }],
};

/** Respostas das funções (RPC) que a prévia sabe dar. O resto é recusado em voz alta, nunca inventado em silêncio. */
export const RPC: Record<string, (args: Record<string, unknown>) => unknown> = {
  my_platform_role: () => null,
  my_preferences: () => [],
  my_menu: () => MODULE_KEYS,
  tenant_module_status: () => moduleRows,
  invitation_directory: () => [],
  access_deadlines: () => [],
  activity_presets_list: () => [],
  advisor_companies: () => [],
  my_channel_companies: () => [],
  my_customer_shares: () => [],
  my_channel_unread: () => 0,
  orphan_customers: () => [],
  carteira_overview: () => [],
  customer_workers: () => [],
  member_names: () => [],
  record_customer_view: () => null,
  customer_access_log: () => [],
  customer_timeline: () => [],
  cash_report: () => [],
  customer_finance: () => [],
};

const list = () => [];
const receivable = (n: number, title: string, customer_id: string, total: number, paid: number, due: string, status: string, overdue = false) => ({
  id: id("7e", n), plan_id: id("7f", n), installment_no: 1, installments: 1, cancel_reason: null, source_type: "quote", source_id: null, kind: "service",
  title, customer_id, total_cents: total, paid_cents: paid, currency: "BRL", due_on: due, status, overdue, created_at: "2026-12-01T12:00:00Z",
});
const receivables = [
  receivable(1, "Orçamento aprovado — Ana Souza", customer(1, "").id, 33000, 33000, "2026-12-05", "paid"),
  receivable(2, "Banho e tosa — Bruno Lima", customer(2, "").id, 8000, 0, "2026-12-05", "open", true),
  receivable(3, "Ração 10 kg — Carla Mendes", customer(3, "").id, 17000, 0, "2026-12-28", "open"),
];

Object.assign(RPC, {
  my_support_access: list,
  tenant_features_status: () => moduleRows.map((m) => ({ ...m, feature_key: m.module_key })),
  sentinel_policy: () => [{ return_days: 30, checkin_wait_days: 7 }],
  channel_policy: () => [],
  merge_candidates: list,
  wallet_alerts: () => ({ expiring: [], low_balance: [], idle: [], expired_pending: 0 }),
  service_recipes_list: list,
  retention_rules: list,
  receivables_overview: () => ({
    today: "2026-12-15",
    summary: { to_receive_cents: 25000, overdue_cents: 8000, received_cents: 33000 },
    items: receivables,
  }),
  receivable_payments_list: list,
  receivable_history: list,
  payables_overview: () => ({ today: "2026-12-15", summary: { to_pay_cents: 0, overdue_cents: 0, due_7_cents: 0, due_30_cents: 0, paid_cents: 0 }, items: [], unbilled: [] }),
  purchasing_overview: () => ({ today: "2026-12-15", threshold_cents: null, suppliers: [], items: [], requests: [], orders: [], savings_cents: 0 }),
  public_contact_pending: () => 0,
  public_contact_inbox: list,
  provider_accounts_list: list,
  payment_attempts_list: list,
  my_public_profile: () => null,
  my_followup_queue: list,
  my_channel_requests: list,
  incident_notices_list: list,
  followup_metrics: list,
  field_visits_pending: list,
  extensible_entities_list: list,
  due_care_closures: list,
  data_requests_list: list,
  company_privacy: list,
  channel_sentinel: list,
  channel_requests: list,
  channel_queue: list,
  channel_indicators: list,
  channel_entries: list,
  channel_capacity: list,
  care_templates: list,
  adulthood_notices: list,
  automation_dashboard: () => ({ can_manage: false, rules: [], runs: [], tasks: [], notifications: [] }),
});

Object.assign(RPC, {
  receivables_report: () => ({
    period: { from: "2026-12-01", to: "2026-12-31" }, open_cents: 25000, overdue_cents: 8000, overdue_bps: 3200, aging: {},
    due_in_period_cents: 25000, received_cents: 33000, received_by_method: { pix: 33000 },
    top_overdue: [{ customer_id: customer(2, "").id, cents: 8000, installments: 1 }],
  }),
  receivables_integrity: () => ({ checked: 3, inconsistent: [] }),
  payables_report: () => ({ aging: { not_due: 0, d1_30: 0, d31_60: 0, d61_90: 0, d90_plus: 0 }, by_supplier: [] }),
  payables_integrity: () => ({ balance_mismatches: 0, ledger_mismatches: 0, stock_mismatches: 0 }),
  payments_reconciliation: () => ({ confirmed_unsettled_cents: 0, settled_net_cents: 0, dead_events: 0, open_issues: [] }),
  wallet_integrity: () => ({ checked: 0, inconsistent: [], payments_inconsistent: [], cash_inconsistent: [] }),
  fiscal_documents_list: list,
  purchase_needs: list,
  public_booking_requests: list,
  customer_share_list: list,
  customer_merged_records: list,
  customer_links: list,
  customer_followups: list,
  customer_closures: list,
  channel_thread: list,
  channel_checkins: list,
  field_definitions_list: list,
  work_order_costing: () => null,
  agenda_setup: () => ({
    policy: { unit_id: UNIT, default_mode: "request", hold_minutes: 15, min_notice_min: 60, max_advance_days: 60, slot_step_min: 30 },
    unit_hours: [1, 2, 3, 4, 5].map((weekday) => ({ weekday, opens: "09:00", closes: "18:00" })),
    services: [
      { id: "00000000-0000-4000-8000-00000000e001", name: "Banho e tosa", duration_min: 60, mode: "book" },
      { id: "00000000-0000-4000-8000-00000000e002", name: "Troca de tela", duration_min: 90, mode: "request" },
    ],
    resources: [{ id: "00000000-0000-4000-8000-00000000f001", name: "Bancada 1", public_label: null, active: true, items: [], hours: [] }],
    absences: [],
  }),
});
TABLES.customer_transfers = [];
TABLES.customer_relationships = [];
TABLES.customer_imports = [];

Object.assign(RPC, {
  customer_match: list,
  customer_attachments: list,
  customer_field_visits: list,
  customer_guardians_list: list,
  wallet_policies_list: () => ({ share_units: false, default: { notice_hours: 24, late_cancel_action: "none", no_show_action: "none" }, items: [] }),
  customer_wallet: () => ({ today: "2026-12-15", instruments: [], entries: [], totals: { money_available_cents: 0, units_available: 0 } }),
  channel_policy: () => [{ first_response_hours: 24, hours_text: "Seg a sex, 9h às 18h", urgency_notice: null }],
  company_privacy: () => [{ care_sector: "other", privacy_contact: "privacidade@previa.invalid", open_requests: 0, overdue_requests: 0, notices_pending: 0, can_manage: true }],
  cash_report: () => ({
    period: { from: "2026-12-01", to: "2026-12-31" }, today: "2026-12-15", received_cents: 33000, reversed_cents: 0, fees_cents: 0,
    overdue_cents: 8000, paid_cents: 0, paid_reversed_cents: 0, net_cents: 33000, payables_overdue_cents: 0, paid_by_day: [],
    outflow_forecast: [], by_day: [{ day: "2026-12-03", received_cents: 33000, reversed_cents: 0 }],
    by_method: [{ method: "pix", received_cents: 33000, reversed_cents: 0 }], forecast: [{ week_start: "2026-12-28", cents: 17000, installments: 1 }],
  }),
  customer_finance: () => ({
    today: "2026-12-15",
    summary: { to_receive_cents: 0, overdue_cents: 0, paid_cents: 33000, last_payment_on: "2026-12-05" },
    items: [receivables[0]!].map((r) => ({ id: r.id, title: r.title, installment_no: 1, installments: 1, total_cents: r.total_cents, paid_cents: r.paid_cents, due_on: r.due_on, status: r.status, overdue: false })),
    attempts: [], documents: [],
  }),
});
