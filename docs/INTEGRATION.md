# Integration guide

## What the coordination tenant stores

- **Identifiers:** canonical coordination IDs and source `localId` mappings (`coordination.entityId` in Registry).
- **Relationships:** typed edges between canonical entities (`coordination.entityLink`).
- **Events:** lightweight business event records with correlation and payload references (`coordination.eventRecord`).
- **Traces:** provenance / audit entries (`coordination.traceRecord`).
- **Governance:** participants and authority rules (`coordination.participant`, `coordination.authorityRule`).
- **Vocabulary:** MDMS `coordination.vocabulary` for extensible code lists.

## What remains in domain systems

Authoritative registers, survey/mutation workflows, spatial data, financial ledgers, and final legal outcomes. The coordination layer records **that something happened** and **how entities connect**, not the full legal or geometric truth.

## Legacy systems

1. Obtain OAuth2 client credentials or user tokens in the **coordination** realm.
2. Call **only** the coordination service (or a gateway in front of it) — do not fan out to Registry/IdGen/MDMS directly.
3. On each business action:
   - **Resolve** application/parcel/case IDs once per source key.
   - **Publish** events with `correlationId` aligned to your workflow instance.
   - **Link** entities when your process knows a stable relationship.

## DIGIT-native services

Use the same APIs. Prefer shared MDMS codes for enums. You may read registry rows by `registryId` for advanced use cases, but the thin API is the supported contract for modules.

## Authority rules (v1)

Rules are persisted and exposed via `GET /coordination/authority`. **Strict emitter enforcement** against `allowedEmitters` can be extended in the service without changing DIGIT core services.

## SQLite index

The service maintains a local index for mapping and timeline queries. Operate with persistent disk for `COORDINATION_DB_PATH` in production. Back up this file alongside your registry database per your RPO/RTO needs.
