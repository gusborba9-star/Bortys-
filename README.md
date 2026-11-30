# BORTYS

**Business ecosystem platform — product blueprint and roadmap**

A Bortys is being conceived as a modular, multi-tenant SaaS ecosystem connecting business operations, digital presence, customer engagement, growth intelligence and, later, a consumer marketplace.

## Product direction

- [Master Product Blueprint](docs/BLUEPRINT.md)
- [Product Roadmap](docs/ROADMAP.md)
- [Execution Plan in Waves](docs/ROADMAP_ONDAS.md)
- [Wave 1: definitions and evidence](docs/onda-1/README.md)

## Current status

This repository contains the product direction, roadmap, Wave 1 definitions and a tested reference database model (`db/reference`, `contracts`, `tests`). There is no application and nothing runs in production.

Run the model tests (PostgreSQL 16 required):

```
pip install pytest "psycopg[binary]" jsonschema
tools/test_db.sh -c tests/pytest.ini
```

## Working principles

- Shared core, configurable by business and segment.
- Secure tenant isolation from the first implementation.
- Configuration before customer-specific forks.
- Build a narrow operational MVP before expanding the ecosystem.
- Validate with real businesses and measurable outcomes.
- Treat security, privacy, auditability and reliability as product requirements.

## Language

The founding product documentation is maintained in Brazilian Portuguese. Technical artifacts may be written in English where that improves interoperability.
