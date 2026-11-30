# Bortys

**Instruções obrigatórias para agentes de código:** leia [CLAUDE.md](CLAUDE.md) antes de qualquer alteração. O mesmo contrato é referenciado por [AGENTS.md](AGENTS.md).

# BORTYS

**Business ecosystem platform — product blueprint and roadmap**

A Bortys is being conceived as a modular, multi-tenant SaaS ecosystem connecting business operations, digital presence, customer engagement, growth intelligence and a governed consumer marketplace.

## Product direction

- [Master Product Blueprint](docs/BLUEPRINT.md)
- [Product Roadmap](docs/ROADMAP.md)
- [Execution Plan in Waves](docs/ROADMAP_ONDAS.md)
- [Wave 1: definitions and evidence](docs/onda-1/README.md)
- [Execution governance](docs/EXECUTION_GOVERNANCE.md)
- [Market intelligence from public evidence](docs/MARKET_INTELLIGENCE.md)

## Current status

This repository contains the product direction, roadmap, Wave 1 definitions and a tested reference database model (`db/reference`, `contracts`, `tests`). There is no application and nothing runs in production.

Run the model tests (PostgreSQL 17 is the CI target):

```
pip install pytest "psycopg[binary]" jsonschema
tools/test_db.sh -c tests/pytest.ini
```

## Current execution direction

The approved product scope is the complete scope described by docs/BLUEPRINT.md and docs/ROADMAP.md. External pilots begin only after planned capabilities have been implemented, integrated, tested, security-reviewed and internally homologated. Modules may remain unavailable to tenants until their release gates and entitlements allow activation. Pilot selection is based on operational coverage and economic/regulatory readiness, across at least two distinct operating profiles; pet shops and technical assistance are reference profiles, not market limits.

Execution rules: [Execution Governance](docs/EXECUTION_GOVERNANCE.md). Commercial pricing and package details are maintained in the private document `bortys-valores-comerciais-privado.md`, intentionally kept outside GitHub. Blueprint sections 11, 25, 29 and 44 describe monetization architecture, entitlements and usage mechanics; they do not replace the private commercial source. Do not copy prices or commercial limits into this repository.

The PostgreSQL 17 CI and full adversarial audit run in PR #2. The current correction adds regression tests for release consumption, shared CNPJ ownership and blocking already-closed units; report exact passing counts only after the active run completes.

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
