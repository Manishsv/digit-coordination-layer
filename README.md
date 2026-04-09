# digit-coordination-layer (examples)

This repository contains **reference examples, schemas, and runbooks** for using the DIGIT **coordination** + **governance** services.

> Source-of-truth service implementations now live in `digit3/src/services/coordination` and `digit3/src/services/governance`.

## What’s here

- `docs/` — end-to-end runbooks
- `provision/` — Registry schemas and IdGen template scripts used by the examples
- `examples/` — runnable demo assets (rulesets, facts, curl scripts)
- `docs/CLEANUP.md` — how to remove generated local artifacts

## Quickstart (local, via digit3 docker-compose)

1. Start digit3 (includes Registry, IdGen, MDMS, plus coordination+governance once wired into compose).
2. Follow `docs/GOVERNANCE_DEMO_RUNBOOK.md`.

# DIGIT land coordination tenant (configuration + thin service)

**→ Full multi-system demo (UI + landdemo tenant + flows): see [DEMO_README.md](./DEMO_README.md).**

This package implements a **coordination layer** for an existing land-records estate on DIGIT: canonical IDs, cross-system links, events, traces, and participant/authority metadata. It is **not** a second master cadastre.

DIGIT platform **service source code is not modified**; only tenant configuration and this standalone service are added.

## Layout

| Path | Purpose |
|------|---------|
| `provision/TENANT_SETUP.md` | Account/tenant creation and load order |
| `provision/registry/*.yaml` | Registry JSON schemas (`coordination.*`) |
| `provision/mdms/` | MDMS schema + vocabulary seed |
| `provision/idgen/templates.sh` | IdGen template bootstrap script |
| `provision/keycloak/realm-roles-coordination.json` | Role names to create in Keycloak |
| `coordination-service/` | FastAPI coordination APIs |
| `docs/API.md` | Endpoint reference |
| `docs/INTEGRATION.md` | How legacy and DIGIT-native apps integrate |
| `docs/EXAMPLE_WORKFLOW.md` | End-to-end curl example |
| `scripts/example_workflow.sh` | Runnable workflow script (set `JWT`) |

## Quick integration

1. Create the **Coordination** account (realm) and users (see `provision/TENANT_SETUP.md`).
2. Load **MDMS** schema + vocabulary, **Registry** schemas, **IdGen** templates.
3. Create Keycloak **realm roles** from `provision/keycloak/realm-roles-coordination.json` and assign to clients/users.
4. Run **coordination-service** and point integrators at `http://<host>:8090/coordination/...` with the same JWT and `X-Tenant-ID` / `X-Client-ID` headers as other DIGIT APIs.

## Principles

- **Glue, not truth** — ownership, geometry, and final decisions remain in source systems.
- **Stable canonical IDs** — issued via IdGen; mappings are idempotent on `(entityType, sourceSystem, localId)`.
- **Extend MDMS** — add rows under `coordination.vocabulary` with new `category` / `code` values; mirror codes in `coordination-service/app/vocab.py` when `VALIDATE_VOCAB=true`.

## Acceptance mapping

| Criterion | How it is met |
|-----------|----------------|
| Coordination tenant | Provision steps + realm-scoped headers |
| Resolve Application / Parcel IDs | `POST /coordination/entity/resolve` |
| Links Application→Parcel, Parcel→Record | `POST /coordination/link` |
| Publish `MUTATION_SUBMITTED` + trace | `POST /coordination/event` (`appendTrace` default true) |
| Timeline | `GET /coordination/entity/{type}/{canonicalId}/timeline` |
| Participant + authority | `POST /coordination/participant`, `POST /coordination/authority`, `GET /coordination/authority` |
