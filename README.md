# Bortys

**Instruções obrigatórias para agentes de código:** leia [CLAUDE.md](CLAUDE.md) antes de qualquer alteração. O mesmo contrato é referenciado por [AGENTS.md](AGENTS.md).

# BORTYS

**Business ecosystem platform — product blueprint and roadmap**

A Bortys is being conceived as a modular, multi-tenant SaaS ecosystem connecting business operations, digital presence, customer engagement, growth intelligence and a governed consumer marketplace.

## Product direction

- [Master Product Blueprint](docs/BLUEPRINT.md)
- [Product Roadmap](docs/ROADMAP.md)
- [Progress panel (official status)](docs/PAINEL_DE_PROGRESSO.md)
- [Execution Plan in Waves](docs/ROADMAP_ONDAS.md)
- [Wave 1: definitions and evidence](docs/onda-1/README.md)
- [Execution governance](docs/EXECUTION_GOVERNANCE.md)
- [Market intelligence from public evidence](docs/MARKET_INTELLIGENCE.md)

## Current status

This repository contains the product direction, roadmap, Wave 1 definitions, a tested database model (`supabase/migrations`, `contracts`, `tests`) and an application skeleton (`web/`: sign-in, server-side session and tenant-isolated reading; see [Wave 2](docs/onda-2/README.md)). The application is deployed manually to Vercel for testing against a synthetic-data Supabase project; it is not released for external users and holds no real data. Official wave and capability status: [Progress panel](docs/PAINEL_DE_PROGRESSO.md).

Run the application checks (Node 24):

```
cd web && npm ci && npm test && npm run build
```

Run the model tests (PostgreSQL 17 is the CI target):

```
pip install -r tools/requirements-test.txt
tools/test_db.sh -c tests/pytest.ini
```

## Current execution direction

The approved product scope is the complete scope described by docs/BLUEPRINT.md and docs/ROADMAP.md. External pilots begin only after planned capabilities have been implemented, integrated, tested, security-reviewed and internally homologated. Modules may remain unavailable to tenants until their release gates and entitlements allow activation. Pilot selection is based on operational coverage and economic/regulatory readiness, across at least two distinct operating profiles; pet shops and technical assistance are reference profiles, not market limits.

Execution rules: [Execution Governance](docs/EXECUTION_GOVERNANCE.md). Commercial pricing and package details are maintained in the private document `bortys-valores-comerciais-privado.md`, intentionally kept outside GitHub. Blueprint sections 11, 25, 29 and 44 describe monetization architecture, entitlements and usage mechanics; they do not replace the private commercial source. Do not copy prices or commercial limits into this repository.

The PostgreSQL 17 suite and the adversarial audit run on every pull request and on `main` (see `tools/audit/README.md`). Current counts and run evidence are in [the Wave 1 index](docs/onda-1/README.md).

## Working principles

- Shared core, configurable by business and segment.
- Secure tenant isolation from the first implementation.
- Configuration before customer-specific forks.
- Build the complete approved Blueprint/Roadmap scope before external pilots; release capabilities progressively through governed module lifecycle and admin entitlements.
- Use public market evidence and competitive adoption signals continuously; interviews are optional gap-filling, not a construction gate.
- Validate the completed product with real businesses and measurable operational outcomes in the external pilot wave.
- Treat security, privacy, auditability and reliability as product requirements.

## Language

The founding product documentation is maintained in Brazilian Portuguese. Technical artifacts may be written in English where that improves interoperability.
