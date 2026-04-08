# Coordination API reference

Base path: service root (e.g. `http://localhost:8090`). All routes except `/health` require:

- `Authorization: Bearer <JWT>`
- `X-Tenant-ID: <realm / account code>` (optional if JWT `iss` ends with `/realms/{realm}`)
- `X-Client-ID: <caller id>` (optional; defaults to `preferred_username` or `sub`, truncated to 64 chars)

Machine-readable OpenAPI: `/openapi.json` and `/docs`.

## POST `/coordination/entity/resolve`

**Roles:** `COORDINATION_WRITER` or `COORDINATION_ADMIN`

Resolves or creates a mapping from `(entityType, sourceSystem, localId)` to a canonical ID. Idempotent.

Body (JSON):

- `entityType` — e.g. `Application`, `Parcel`
- `sourceSystem` — logical source system code
- `localId` — id in the source system
- `canonicalId` (optional) — use supplied canonical instead of IdGen
- `aliasType`, `status`, `metadata` (optional)

Response: `canonicalId`, `mappingKey`, `registryRecordId`, `status`

## POST `/coordination/link`

**Roles:** `COORDINATION_WRITER` or `COORDINATION_ADMIN`

Body: `fromEntityType`, `fromCanonicalId`, `relationType`, `toEntityType`, `toCanonicalId`, `sourceSystem`, optional `status`, `confidence`, `metadata`

## POST `/coordination/event`

**Roles:** `SYSTEM_EMITTER`, `COORDINATION_WRITER`, or `COORDINATION_ADMIN`

Body: `eventType`, `subjectEntityType`, `subjectCanonicalId`, `correlationId`, `sourceSystem`, `actor`, optional `schemaRef`, `sourceEventId`, `payloadRef`, `payloadSummary`, `status`, `metadata`, `appendTrace` (default `true`), `traceAction`

**`MUTATION_SUBMITTED` helpers:** optional `relatedParcelLocalId` + `relatedParcelSourceSystem` — if a mapping exists, creates an `APPLICATION_TO_PARCEL` link; otherwise creates a **pending** parcel mapping and a tentative link (`confidence` 0.5, link `PENDING`).

## POST `/coordination/trace`

**Roles:** `COORDINATION_WRITER` or `COORDINATION_ADMIN`

Body: `entityType`, `canonicalId`, `action`, `actor`, `sourceSystem`, optional `relatedEventId`, `traceType`, `metadata`

## GET `/coordination/entity/{entityType}/{canonicalId}/links`

**Roles:** reader roles (see service README)

## GET `/coordination/entity/{entityType}/{canonicalId}/timeline`

**Roles:** reader roles

Returns `events`, `trace`, `linkedReferences` from the local index (plus `registryId` fields where captured).

## POST `/coordination/participant`

**Roles:** `PARTICIPANT_ADMIN` or `COORDINATION_ADMIN`

## POST `/coordination/authority`

**Roles:** `AUTHORITY_ADMIN` or `COORDINATION_ADMIN`

## GET `/coordination/authority`

Query: optional `factType`, `jurisdiction` — filters indexed authority rules.

## GET `/coordination/vocab/check`

Compares embedded vocabulary with MDMS `coordination.vocabulary` rows (best-effort).

## GET `/health`

No auth.
