# Governance demo runbook (end-to-end, all layers)

This runbook demonstrates an end-to-end governed decisioning scenario (“Small Business License”) across:

- **Experience** (what a portal would do)
- **Intelligence** (optional AI artifact)
- **Domain service** (case preparation)
- **Coordination layer** (IDs, links, events, timeline)
- **Governance plane** (rules, facts, decisions, immutable trace, appeals & orders)
- **Shared services** (Registry, IdGen, MDMS, Filestore, Notification, Workflow)

It is designed for **local digit3 docker-compose** where **coordination** and **governance** run as digit3 services.

> Note: The source-of-truth implementations live in `digit3/src/services/coordination` and `digit3/src/services/governance`.
> Governance records (rulesets, decision traces/receipts, appeals, orders) are stored in **Registry schemas** under the tenant.

---

## 0) Prereqs

### Start DIGIT local stack

```bash
cd /Users/manishsv/Documents/Projects/digit3/deploy/local
docker compose up -d
```

### Start coordination + governance (via docker-compose)

```bash
cd /Users/manishsv/Documents/Projects/digit3/deploy/local
docker compose up -d --build coordination governance
```

Endpoints:

- coordination: `http://127.0.0.1:8090`
- governance: `http://127.0.0.1:8098`

### Environment variables for curl

```bash
export COORDINATION_API=http://127.0.0.1:8090
export GOVERNANCE_API=http://127.0.0.1:8098
export REGISTRY=http://127.0.0.1:8104
export IDGEN=http://127.0.0.1:8100
export FILESTORE=http://127.0.0.1:8102
export MDMS=http://127.0.0.1:8099

# Set tenant and a JWT that includes appropriate roles for your current step
export TENANT_ID=CITY_A
export JWT='dev-local'

# Use X-Client-ID <= 64 chars for audit-safety where required
export X_CLIENT_ID='system-emitter'
```

Shared headers:

```bash
H_AUTH=(-H "Authorization: Bearer ${JWT}")
H_TENANT=(-H "X-Tenant-ID: ${TENANT_ID}")
H_CLIENT=(-H "X-Client-ID: ${X_CLIENT_ID}")
H_JSON=(-H "Content-Type: application/json")
```

---

## 1) Governance setup (once per environment)

### 1.1 Load coordination tenant configuration

Follow `provision/TENANT_SETUP.md` and then load:

- MDMS schema + vocabulary (`provision/mdms/`)
- Registry schemas (`provision/registry/*.yaml`)
- IdGen templates (`provision/idgen/templates.sh`)
- Keycloak roles (`provision/keycloak/realm-roles-coordination.json`)

This runbook assumes those exist and focuses on the demo flow.

---

## 2) Experience layer: applicant uploads policy / evidence docs (Filestore)

In a real portal, the applicant uploads evidence; the regulator uploads policy PDFs.

### 2.1 Upload a policy document (regulator)

Upload (example uses multipart form; adapt to your filestore API in this stack):

```bash
# Placeholder: you may already have another upload flow. The important output is a stable file reference + digest.
echo "POLICY PDF PLACEHOLDER" > /tmp/sbl-policy.pdf
```

Record:

- `policyDocRef.storage = "filestore"`
- `policyDocRef.ref = <fileStoreId or URL>`
- `policyDocRef.digest = {alg,value}` (compute SHA-256 of the file bytes)

Example digest:

```bash
POLICY_SHA256=$(shasum -a 256 /tmp/sbl-policy.pdf | awk '{print $1}')
echo "$POLICY_SHA256"
```

---

## 3) Rules registry: publish structured ruleset (regulator)

The rules extractor (AI/manual/mixed) produces structured rules + a report.  
The regulator approves and signs the ruleset.

### 3.1 Publish ruleset (governance-service)

Ruleset YAML (minimal DSL used by this demo):

```bash
RULES_YAML=$(cat <<'YAML'
ruleset:
  code: SBL_LICENSE
  version: "1.0.0"
inputs:
  - facts.fireNocId
rules:
  - id: missingFireNoc
    predicate: eq
    args: { path: "facts.fireNocId", value: "" }
    outcome: { status: "REJECTED", code: "MISSING_FIRE_NOC" }
    reason: "Fire NOC missing"
  - id: hasFireNoc
    predicate: present
    args: { path: "facts.fireNocId" }
    outcome: { status: "APPROVED" }
    reason: "Fire NOC present"
YAML
)
```

Publish:

```bash
curl -sS -X POST "${GOVERNANCE_API}/governance/v1/rulesets" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d "$(jq -nc --arg y "$RULES_YAML" \
    '{yamlText:$y,status:"ACTIVE",humanVersion:"G.O. SBL/2026 Rev 3",issuerAuthorityId:"authority.regulator.sbl",policyDocuments:[]}')"
```

Example ruleset record fields (stored in Registry schema `governance.ruleset`):

```json
{
  "code": "SBL_LICENSE",
  "version": "1.0.0",
  "humanVersion": "G.O. SBL/2026 Rev 3",
  "policyDocuments": [
    {
      "docType": "GOVERNMENT_ORDER",
      "title": "SBL Policy 2026",
      "issuedBy": "Department of Municipal Administration",
      "issuedAt": "2026-04-01T00:00:00Z",
      "jurisdiction": "WARD-001",
      "language": "en",
      "storage": "filestore",
      "ref": "FILESTORE_ID_OR_URL",
      "digest": { "alg": "sha256", "value": "..." },
      "citations": [{ "label": "§4.2", "page": 3 }]
    }
  ],
  "digest": { "alg": "sha256", "value": "RULESET_DIGEST_OF_STRUCTURED_RULES" },
  "issuerAuthorityId": "authority.regulator.sbl",
  "signatureRef": { "kid": "regulator-key-2026", "alg": "ed25519", "signature": "BASE64..." },
  "extraction": {
    "method": "ai",
    "extractorName": "rules-extractor",
    "extractorVersion": "0.1.0",
    "model": "gpt-5.x",
    "reportRef": { "storage": "filestore", "ref": "EXTRACTION_REPORT_ID", "digest": { "alg": "sha256", "value": "..." } },
    "createdAt": "2026-04-08T00:00:00Z"
  }
}
```

---

## 4) Facts: registrar manages authoritative facts (domain registries)

For this demo, assume these facts exist:

- Applicant identity verified (ref)
- Business category code valid (MDMS)
- Boundary/jurisdiction code valid (boundary service)

The key governance requirement is that the decision trace references either:

- immutable **fact references**, and/or
- a **facts snapshot** with a digest.

---

## 5) Domain service: prepare a case

Case: “Small Business License (SBL)” for applicant `A-123`, business category `FOOD_STALL`, ward `WARD-001`.

The domain service creates a case record (domain registry) and requests a governed decision.

For the demo, we’ll:

1. create canonical IDs using coordination-service,
2. link entities,
3. publish an event for “CASE_SUBMITTED”.

### 5.1 Resolve canonical IDs (coordination-service)

Resolve applicant:

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/entity/resolve" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "entityType": "Applicant",
    "sourceSystem": "SBL_PORTAL",
    "localId": "A-123"
  }'
```

Resolve application/case:

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/entity/resolve" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "entityType": "Case",
    "sourceSystem": "SBL_DOMAIN",
    "localId": "SBL-REQ-0001"
  }'
```

### 5.2 Link applicant → case

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/link" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "fromEntityType": "Applicant",
    "fromCanonicalId": "APPLICANT_CANONICAL_ID",
    "relationType": "APPLICANT_TO_CASE",
    "toEntityType": "Case",
    "toCanonicalId": "CASE_CANONICAL_ID",
    "sourceSystem": "SBL_DOMAIN",
    "status": "ACTIVE",
    "confidence": 1.0
  }'
```

### 5.3 Publish CASE_SUBMITTED event (and append trace)

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/event" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "eventType": "CASE_SUBMITTED",
    "subjectEntityType": "Case",
    "subjectCanonicalId": "CASE_CANONICAL_ID",
    "correlationId": "corr-sbl-0001",
    "sourceSystem": "SBL_DOMAIN",
    "actor": "provider.user1",
    "payloadSummary": "SBL submitted (category FOOD_STALL, boundary WARD-001)",
    "appendTrace": true,
    "traceAction": "SUBMIT"
  }'
```

---

## 6) Governance decision: compute decision and emit immutable trace + receipt

### 6.1 DecisionTrace payload (matches `schemas/decision-trace.schema.json`)

This is the authoritative record that allows reconstruction.

```json
{
  "decisionId": "DEC-20260408-0001",
  "decisionType": "SBL_ELIGIBILITY",
  "tenantId": "COORDINATION",
  "correlationId": "corr-sbl-0001",
  "requestId": "req-sbl-0001",
  "channel": "web",
  "caseRef": { "system": "coordination", "entityType": "Case", "entityId": "CASE_CANONICAL_ID", "tenantId": "COORDINATION" },
  "applicantRef": { "system": "coordination", "entityType": "Applicant", "entityId": "APPLICANT_CANONICAL_ID", "tenantId": "COORDINATION" },
  "actor": { "principalId": "provider.user1", "principalType": "user", "roles": ["PROVIDER"], "clientId": "auth-server" },
  "ruleset": {
    "rulesetId": "sbl.eligibility",
    "version": "1.3.0",
    "humanVersion": "G.O. SBL/2026 Rev 3",
    "policyDocuments": [
      {
        "docType": "GOVERNMENT_ORDER",
        "title": "SBL Policy 2026",
        "issuedBy": "Department of Municipal Administration",
        "issuedAt": "2026-04-01T00:00:00Z",
        "jurisdiction": "WARD-001",
        "language": "en",
        "storage": "filestore",
        "ref": "FILESTORE_ID_OR_URL",
        "digest": { "alg": "sha256", "value": "POLICY_SHA256" },
        "citations": [{ "label": "§4.2", "page": 3 }]
      }
    ],
    "digest": { "alg": "sha256", "value": "RULESET_DIGEST" },
    "issuerAuthorityId": "authority.regulator.sbl",
    "signatureRef": { "kid": "regulator-key-2026", "alg": "ed25519", "signature": "BASE64..." },
    "extraction": {
      "method": "ai",
      "extractorName": "rules-extractor",
      "extractorVersion": "0.1.0",
      "model": "gpt-5.x",
      "reportRef": { "storage": "filestore", "ref": "EXTRACTION_REPORT_ID", "digest": { "alg": "sha256", "value": "..." } },
      "createdAt": "2026-04-08T00:00:00Z"
    }
  },
  "ruleExecutionId": "exec-0001",
  "explanations": [
    { "ruleId": "R-ELIG-4.2", "matched": true, "reason": "Food stall in residential ward requires fire NOC" }
  ],
  "facts": {
    "factsRefs": [
      { "system": "mdms", "entityType": "BusinessCategory", "entityId": "FOOD_STALL", "digest": { "alg": "sha256", "value": "..." } },
      { "system": "boundary", "entityType": "Boundary", "entityId": "WARD-001" },
      { "system": "filestore", "entityType": "Document", "entityId": "FIRE_NOC", "digest": { "alg": "sha256", "value": "..." } }
    ],
    "factsSnapshotRef": { "storage": "filestore", "ref": "FACTS_SNAPSHOT_ID", "digest": { "alg": "sha256", "value": "FACTS_SHA256" } },
    "factsDigest": { "alg": "sha256", "value": "FACTS_SHA256" }
  },
  "outcome": {
    "status": "REJECTED",
    "decision": { "code": "MISSING_FIRE_NOC", "message": "Fire NOC is required for FOOD_STALL in WARD-001" },
    "effectiveFrom": "2026-04-08T00:00:00Z"
  },
  "integrity": { "traceDigest": { "alg": "sha256", "value": "TRACE_SHA256" }, "signatureRef": { "kid": "provider-key-2026", "alg": "ed25519", "signature": "BASE64..." } },
  "timestamp": "2026-04-08T00:00:00Z"
}
```

### 6.2 DecisionReceipt payload (matches `schemas/decision-receipt.schema.json`)

```json
{
  "receiptId": "RCPT-20260408-0001",
  "decisionId": "DEC-20260408-0001",
  "tenantId": "COORDINATION",
  "caseRef": { "system": "coordination", "entityType": "Case", "entityId": "CASE_CANONICAL_ID", "tenantId": "COORDINATION" },
  "applicantRef": { "system": "coordination", "entityType": "Applicant", "entityId": "APPLICANT_CANONICAL_ID", "tenantId": "COORDINATION" },
  "ruleset": {
    "rulesetId": "sbl.eligibility",
    "version": "1.3.0",
    "humanVersion": "G.O. SBL/2026 Rev 3",
    "policyDocuments": [
      {
        "docType": "GOVERNMENT_ORDER",
        "storage": "filestore",
        "ref": "FILESTORE_ID_OR_URL",
        "digest": { "alg": "sha256", "value": "POLICY_SHA256" }
      }
    ],
    "digest": { "alg": "sha256", "value": "RULESET_DIGEST" },
    "issuerAuthorityId": "authority.regulator.sbl"
  },
  "factsDigest": { "alg": "sha256", "value": "FACTS_SHA256" },
  "factsSnapshotRef": { "storage": "filestore", "ref": "FACTS_SNAPSHOT_ID", "digest": { "alg": "sha256", "value": "FACTS_SHA256" } },
  "explanations": [{ "ruleId": "R-ELIG-4.2", "matched": true, "reason": "Fire NOC missing" }],
  "outcome": { "status": "REJECTED", "decision": { "code": "MISSING_FIRE_NOC" }, "effectiveFrom": "2026-04-08T00:00:00Z" },
  "issuedAt": "2026-04-08T00:00:00Z",
  "signature": { "kid": "provider-key-2026", "alg": "ed25519", "signature": "BASE64..." }
}
```

### 6.3 Record decision in coordination timeline (current APIs)

Compute decision via coordination → governance, then publish a coordination event for timeline/query UX.

### 6.0 Compute decision (via coordination → governance)

For the demo implementation, governance requires `factsSnapshot.rulesYaml` (until Registry search is wired in).

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/v1/cases/CASE_CANONICAL_ID/governance:decide" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d "$(jq -nc --arg y "$RULES_YAML" \
    '{correlationId:"corr-sbl-0001",requestId:"req-sbl-0001",rulesetId:"SBL_LICENSE",rulesetVersion:"1.0.0",factsSnapshot:{rulesYaml:$y,facts:{fireNocId:""}}}')"
```

Publish decision event:

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/event" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "eventType": "DECISION_ISSUED",
    "subjectEntityType": "Case",
    "subjectCanonicalId": "CASE_CANONICAL_ID",
    "correlationId": "corr-sbl-0001",
    "sourceSystem": "GOVERNANCE",
    "actor": "decision-engine",
    "payloadRef": { "decisionId": "DEC-20260408-0001", "receiptId": "RCPT-20260408-0001" },
    "payloadSummary": "Decision REJECTED (missing FIRE_NOC). Receipt RCPT-20260408-0001",
    "appendTrace": true,
    "traceAction": "DECIDE"
  }'
```

---

## 7) Appeal + order + recompute

### 7.1 Applicant files appeal (portal)

Applicant uploads appointment proof; appeal references receiptId.

Create appeal record (governance-service):

```bash
curl -sS -X POST "${GOVERNANCE_API}/governance/v1/appeals" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "receiptId":"RECEIPT_ID_FROM_STEP_6",
    "decisionId":"DECISION_ID_FROM_STEP_6",
    "filedBy":"applicant.A-123",
    "grounds":"Evidence of NOC appointment; request reconsideration"
  }'
```

Optionally publish appeal event (timeline):

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/event" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "eventType": "APPEAL_FILED",
    "subjectEntityType": "Case",
    "subjectCanonicalId": "CASE_CANONICAL_ID",
    "correlationId": "corr-sbl-0001",
    "sourceSystem": "SBL_PORTAL",
    "actor": "applicant.A-123",
    "payloadRef": { "appealId": "APL-20260408-0001", "receiptId": "RCPT-20260408-0001" },
    "payloadSummary": "Appeal filed with evidence of NOC appointment",
    "appendTrace": true,
    "traceAction": "APPEAL"
  }'
```

### 7.2 Appellate authority issues signed order

Order types:

- fix fact (registrar) OR grant exception (service provider).

Issue order record (governance-service):

```bash
curl -sS -X POST "${GOVERNANCE_API}/governance/v1/orders" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "appealId":"APPEAL_ID_FROM_7_1",
    "decisionId":"DECISION_ID_FROM_STEP_6",
    "receiptId":"RECEIPT_ID_FROM_STEP_6",
    "issuedBy":"appeals.judge1",
    "outcome":"REMAND",
    "instructions":"Grant temporary exception for 30 days pending NOC"
  }'
```

Optionally publish order event (timeline):

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/event" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "eventType": "ORDER_ISSUED",
    "subjectEntityType": "Case",
    "subjectCanonicalId": "CASE_CANONICAL_ID",
    "correlationId": "corr-sbl-0001",
    "sourceSystem": "APPEALS",
    "actor": "appeals.judge1",
    "payloadRef": { "orderId": "ORD-20260408-0001", "directive": "TEMP_EXCEPTION_30D" },
    "payloadSummary": "Order: grant temporary exception for 30 days pending NOC",
    "appendTrace": true,
    "traceAction": "ORDER"
  }'
```

### 7.3 Recompute decision (new DecisionTrace with parentDecisionId)

Emit:

- new decision trace with `lineage.parentDecisionId = "DEC-20260408-0001"`
- references the order
- new receipt

Recompute decision (governance-service):

```bash
curl -sS -X POST "${GOVERNANCE_API}/governance/v1/decisions:recompute" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d "$(jq -nc --arg y "$RULES_YAML" \
    '{correlationId:"corr-sbl-0001",requestId:"req-sbl-0002",parentDecisionId:"DECISION_ID_FROM_STEP_6",appealId:"APPEAL_ID_FROM_7_1",orderId:"ORDER_ID_FROM_7_2",caseRef:{system:"coordination",entityType:"Case",entityId:"CASE_CANONICAL_ID",tenantId:env.TENANT_ID},ruleset:{rulesetId:"SBL_LICENSE",version:"1.0.0"},factsSnapshot:{rulesYaml:$y,facts:{fireNocId:"TEMP_EXCEPTION_30D"}}}')"
```

Optionally publish recompute decision event (timeline):

```bash
curl -sS -X POST "${COORDINATION_API}/coordination/event" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}" "${H_JSON[@]}" \
  -d '{
    "eventType": "DECISION_RECOMPUTED",
    "subjectEntityType": "Case",
    "subjectCanonicalId": "CASE_CANONICAL_ID",
    "correlationId": "corr-sbl-0001",
    "sourceSystem": "GOVERNANCE",
    "actor": "decision-engine",
    "payloadRef": { "decisionId": "DEC-20260408-0002", "parentDecisionId": "DEC-20260408-0001", "receiptId": "RCPT-20260408-0002" },
    "payloadSummary": "Decision CONDITIONAL_APPROVED (temporary exception 30d). Receipt RCPT-20260408-0002",
    "appendTrace": true,
    "traceAction": "RECOMPUTE"
  }'
```

---

## 8) Auditor: trace all decisions for a case

### 8.1 Timeline (coordination-service index)

```bash
curl -sS "${COORDINATION_API}/coordination/entity/Case/CASE_CANONICAL_ID/timeline" \
  "${H_AUTH[@]}" "${H_TENANT[@]}" "${H_CLIENT[@]}"
```

This returns a combined view of:

- `events` (submitted, decision issued, appeal filed, order issued, recomputed)
- `trace` (append-only trace rows)
- `linkedReferences` (links to applicant, parcels, etc.)

Auditors then fetch:

- DecisionTrace rows by registryId / decisionId (governance record)
- Ruleset artifacts and their signatures
- Policy documents by filestore ref and digest

---

## 9) What to implement next (to make this fully “through coordination”)

To satisfy “all governance calls via coordination” without direct registry writes, add endpoints to `coordination-service`:

- `POST /governance/ruleset/publish` → validates signature + writes ruleset registry row
- `POST /governance/decision/compute` → computes decision, writes DecisionTrace + Receipt, emits event
- `POST /governance/appeal/file` and `POST /governance/order/issue` → writes records, emits events
- `GET /governance/case/{id}/decisions` → reconstructable view for auditors/applicants

The JSON payloads should conform to the schemas in:

- `schemas/decision-trace.schema.json`
- `schemas/decision-receipt.schema.json`

