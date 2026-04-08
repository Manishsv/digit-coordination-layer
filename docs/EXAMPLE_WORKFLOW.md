# Example workflow: mutation submitted

Prerequisites: coordination realm JWT with `COORDINATION_ADMIN` (or split roles as appropriate), IdGen templates loaded, Registry schemas created, service running on `http://localhost:8090`.

Set:

```bash
export API=http://localhost:8090
export JWT=<access_token>
export H="Authorization: Bearer $JWT" "X-Tenant-ID: COORDINATION" "X-Client-ID: demo-client" "Content-Type: application/json"
```

## 1) Resolve Application ID

```bash
curl -sS "$API/coordination/entity/resolve" -H "$H" -d '{
  "entityType": "Application",
  "sourceSystem": "LRS-MUTATION",
  "localId": "MUT-2026-00042"
}'
```

Note `canonicalId` (e.g. `APP-000001`).

## 2) Resolve Parcel ID (optional if parcel already mapped)

```bash
curl -sS "$API/coordination/entity/resolve" -H "$H" -d '{
  "entityType": "Parcel",
  "sourceSystem": "CADASTRE",
  "localId": "KHASRA-77821"
}'
```

Note parcel `canonicalId` (e.g. `PAR-000001`).

## 3) Create Application → Parcel link

```bash
curl -sS "$API/coordination/link" -H "$H" -d '{
  "fromEntityType": "Application",
  "fromCanonicalId": "APP-000001",
  "relationType": "APPLICATION_TO_PARCEL",
  "toEntityType": "Parcel",
  "toCanonicalId": "PAR-000001",
  "sourceSystem": "LRS-MUTATION"
}'
```

## 4) Create Parcel → Record link (if record canonical id known)

```bash
curl -sS "$API/coordination/link" -H "$H" -d '{
  "fromEntityType": "Parcel",
  "fromCanonicalId": "PAR-000001",
  "relationType": "PARCEL_TO_RECORD",
  "toEntityType": "Record",
  "toCanonicalId": "REC-000099",
  "sourceSystem": "LRS-MUTATION"
}'
```

## 5) Publish `MUTATION_SUBMITTED`

```bash
curl -sS "$API/coordination/event" -H "$H" -d '{
  "eventType": "MUTATION_SUBMITTED",
  "subjectEntityType": "Application",
  "subjectCanonicalId": "APP-000001",
  "correlationId": "corr-mut-2026-00042",
  "sourceSystem": "LRS-MUTATION",
  "actor": "user:registry-clerk-01",
  "payloadSummary": "Mutation filed; payload in LRS doc store",
  "appendTrace": true
}'
```

Response includes `eventId`, `traceId`, and optional `relatedParcelCanonicalId` if parcel hints were supplied.

## 6) Fetch timeline

```bash
curl -sS "$API/coordination/entity/Application/APP-000001/timeline" -H "$H"
```

## 7) Register participant and authority (optional)

```bash
curl -sS "$API/coordination/participant" -H "$H" -d '{
  "participantType": "DEPARTMENT",
  "participantCode": "REV-STATE-01",
  "name": "State Revenue Department",
  "jurisdiction": "IN-STATE-EXAMPLE",
  "status": "ACTIVE",
  "effectiveFrom": "2026-01-01T00:00:00Z"
}'
```

```bash
curl -sS "$API/coordination/authority" -H "$H" -d '{
  "factType": "LAND_RECORD",
  "authoritativeParticipantId": "PRT-000001",
  "jurisdiction": "IN-STATE-EXAMPLE",
  "effectiveFrom": "2026-01-01T00:00:00Z",
  "allowedEmitters": ["REV-STATE-01"],
  "allowedApprovers": ["REV-STATE-01"],
  "verificationMode": "SOURCE_ATTESTATION",
  "status": "ACTIVE"
}'
```

```bash
curl -sS "$API/coordination/authority?factType=LAND_RECORD&jurisdiction=IN-STATE-EXAMPLE" -H "$H"
```
