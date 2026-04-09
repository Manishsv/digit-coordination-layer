# Platform contract — Governance + Coordination on DIGIT

This document defines a **hard contract** between platform layers to ensure:

- **Rules**, **Facts**, **Decisions**, **Audit/Trace**, and **Appeals** are separable concerns.
- Every authoritative decision leaves an **immutable, reconstructable trace**: *which rules were applied to which facts, by whom, when, and why*.

Status: **draft** (intended to become the integration baseline for modules that participate in governed decisioning).

---

## 1) Layer responsibilities (may / must / must not)

### Experience layer (UI)

- **May**: collect inputs, show status, display receipts, initiate appeals.
- **Must**: present a **Decision Receipt** verbatim (or a faithful rendering) and provide verification instructions (trust directory lookup).
- **Must not**: compute authoritative decisions, forge receipts, or modify provenance fields.

### Intelligence layer (agents)

- **May**: recommend actions, draft evidence summaries, propose rule candidates, detect anomalies.
- **Must**: be treated as **advisory**; if agent output influences a decision, reference it in the trace as an input artifact.
- **Must not**: publish final decisions; bypass trace/audit; mutate facts outside authorized registrar flows.

### Domain services layer (case preparation + domain records)

- **May**: validate payload shape, maintain domain records, prepare cases, run non-governance workflows.
- **Must**:
  - request authoritative decisions via the **Coordination layer** (or via Governance APIs directly if permitted), and
  - include stable references to facts and case entities in decision requests.
- **Must not**:
  - embed “hidden policy” without versioning (rules must be publishable artifacts),
  - issue a final decision without a **Decision Trace** + **Decision Receipt**, or
  - edit immutable trace records (supersede via new events only).

### Coordination layer (the waist / integration plane)

In this repo, the coordination layer is implemented as a **thin service** that forwards headers and writes coordination records into DIGIT services (Registry/IdGen/MDMS) and maintains an index (SQLite) for query.

- **May**:
  - authenticate/authorize caller context (JWT, roles, tenancy),
  - assign correlation IDs, canonical IDs, and cross-system links,
  - orchestrate requests to Governance plane services,
  - write/query coordination records (links, timelines, trace references).
- **Must**:
  - enforce that any authoritative decision request results in a **Decision Trace** event (append-only) and a **Decision Receipt** reference,
  - preserve end-to-end context: `tenantId`, `actor`, `correlationId`, `requestId`,
  - be **idempotent**: retries must not create duplicate canonical IDs or duplicate decision traces.
- **Must not**:
  - contain “hidden rules” (policy logic belongs in Governance plane),
  - silently transform facts or rules without recording exactly what changed,
  - create decisions without emitting trace events.

### Governance plane (authoritative decisioning)

Includes: **Rules Registry**, **Fact Registry/Attestation**, **Decision Engine**, **Audit Log**, **Appeals**.

- **May**:
  - validate rule signatures and authority,
  - resolve applicable ruleset versions,
  - fetch/attest facts (or accept fact snapshots/digests),
  - compute decisions, generate receipts, process appeals, issue orders/exceptions.
- **Must**:
  - emit an immutable **Decision Trace** for every decision,
  - emit a verifiable **Decision Receipt** for applicants (signed),
  - support reconstruction from trace: rule version + facts snapshot/refs + outcome.
- **Must not**:
  - mutate prior traces (append-only; supersede via new decisions with parent links),
  - accept unsigned rule artifacts / unsigned appellate orders when signatures are required.

### Shared services (platform substrate)

Identity (Keycloak), Registry, MDMS, IdGen, Filestore, Notification, Gateway, etc.

- **May**: provide storage, ids, reference vocabularies, files, comms.
- **Must**: be usable independently by multiple layers.
- **Must not**: become an implicit decision authority (unless explicitly designated).

---

## 2) Non-negotiable enforcement rule

**No decision is valid unless both are true:**

1. A `DecisionTrace` exists in the immutable trace store (append-only), and
2. A signed `DecisionReceipt` exists that references that trace.

Enforcement can happen at:

- Coordination layer (reject responses without trace/receipt), and/or
- Governance layer (refuse to emit decisions without writing trace first).

---

## 3) Mandatory Decision Trace Contract

Every authoritative decision MUST emit a `DecisionTrace` event. The canonical JSON Schema lives in:

- `schemas/decision-trace.schema.json`
- `schemas/decision-receipt.schema.json`

### Field intent (human summary)

The trace must capture:

- **What** was decided (outcome)
- **For which case** (subject references)
- **By whom** (actor + roles)
- **Based on what facts** (refs and/or snapshot + digest)
- **Under which rules** (ruleset id + version/hash + issuer + signature ref)
- **Why** (explanations, matched rules)
- **Any discretion** (overrides, exceptions, manual interventions)
- **Lineage** (appeal/order links, parentDecisionId on recompute)

---

## 4) Trust directory contract (verification)

Rulesets, receipts, and orders must be verifiable against a **Trust Directory**:

- Authorities are listed with public keys.
- Artifacts include signature + signer identity reference.

Minimum requirement:

- `issuerAuthorityId` and `signatureRef` in the trace/receipt must map to a valid key in the trust directory at the artifact timestamp.

---

## 5) Policy documents + rule extraction (human → structured)

Rulesets SHOULD carry two parallel forms:

- **Human policy artifacts** (source of legitimacy): Acts / G.Os / circulars / annexures stored in Filestore (immutable refs + hashes).
- **Structured rules** (source of execution): versioned records in the Rules Registry (hash + signature).

An AI-enabled “rules extractor” pipeline is allowed, but it is **not the authority**:

1. Authorized publisher uploads policy documents.
2. Extractor produces structured rules + an extraction report (citations/anchors).
3. Authorized regulator reviews and **signs** the ruleset for publication.

Decision traces and receipts MUST include:
- a human-readable `humanVersion` label, and
- `policyDocuments[]` references (filestore refs + digests),
so applicants and auditors can verify decisions against the policy source.

