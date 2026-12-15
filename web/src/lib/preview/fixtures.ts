// Dados sintéticos da prévia. Tudo aqui é inventado: nada vem de banco, de Production ou de pessoa real.
// Os identificadores são fixos para que as telas e os testes sejam repetíveis.

export const PREVIEW_USER = { id: "00000000-0000-4000-8000-000000000001", email: "demonstracao@previa.invalid" };
export const PREVIEW_TENANT = "00000000-0000-4000-8000-0000000000a1";
const UNIT = "00000000-0000-4000-8000-0000000000b1";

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
  units: [{ id: UNIT, tenant_id: PREVIEW_TENANT, name: "Unidade Centro", state: "open" }],
  memberships: [{ id: "00000000-0000-4000-8000-0000000000d1", tenant_id: PREVIEW_TENANT, user_id: PREVIEW_USER.id, status: "active" }],
  customers: [customer(1, "Ana Souza"), customer(2, "Bruno Lima"), customer(3, "Carla Mendes"), customer(4, "Diego Rocha", "inactive")],
  catalog_items: [
    { id: "00000000-0000-4000-8000-00000000e001", tenant_id: PREVIEW_TENANT, name: "Banho e tosa", kind: "service", price_cents: 8000, duration_minutes: 60, active: true },
    { id: "00000000-0000-4000-8000-00000000e002", tenant_id: PREVIEW_TENANT, name: "Troca de tela", kind: "service", price_cents: 25000, duration_minutes: 90, active: true },
    { id: "00000000-0000-4000-8000-00000000e003", tenant_id: PREVIEW_TENANT, name: "Ração 10 kg", kind: "product", price_cents: 17000, duration_minutes: null, active: true },
  ],
  resources: [{ id: "00000000-0000-4000-8000-00000000f001", tenant_id: PREVIEW_TENANT, unit_id: UNIT, name: "Bancada 1", active: true }],
  bookings: [],
  service_requests: [],
  quotes: [],
  quote_lines: [],
  work_orders: [],
  legal_entities: [],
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
