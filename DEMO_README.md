# Land Systems Coordination Demo

> Note: coordination + governance services are now part of `digit3/src/services/*`.
> This land demo remains as a reference example of the “coordination hourglass” pattern.

Runnable reference demo: **multiple simulated land systems** share a **coordination tenant** for IDs, links, events, trace, and authority metadata. **Rich domain rows** live in the **landdemo** operational tenant (Registry). The **browser never calls DIGIT Registry/IdGen/MDMS directly**—only `land-demo-api` and `coordination-service`.

> Cleanup note: if you no longer run the legacy Python services from this repo, see `docs/CLEANUP.md` to remove `.venv/` and other generated artifacts.

## What lives where

| Layer | Tenant | Contents |
|--------|--------|----------|
| **Coordination** | `coordination` (realm) | EntityId, EntityLink, EventRecord, TraceRecord, Participant, AuthorityRule (+ local SQLite index in `coordination-service` for list/timeline) |
| **Operational demo** | `landdemo` | CitizenApplication, OfficeCase, SurveyRecord, GISReference, RegistrationRecord, PaymentRecord, DisputeCase |
| **Authoritative production systems** | (not modeled) | Full cadastre, legal registers, geometry masters—the demo only illustrates the **glue** pattern |

## Architecture

```
land-demo-web (Vite, :5174)  →  land-demo-api (:8170)  →  DIGIT Registry/IdGen (landdemo headers)
                                      ↓
                               coordination-service (:8090)  →  DIGIT Registry/IdGen/MDMS (coordination headers)
```

## Prerequisites

- Local DIGIT stack (e.g. `digit3/deploy/local/docker-compose.yml`) with **Registry** `8104`, **IdGen** `8100`, **MDMS** `8099`, **Keycloak** `8080`.
- **Python 3.10+** for backend services.
- **Node 18+** for the frontend.

## 1. Create two Keycloak realms / DIGIT accounts

Create accounts (names must match env defaults or change env):

- **`coordination`** — coordination Registry schemas, MDMS vocabulary, IdGen templates.
- **`landdemo`** — landdemo Registry schemas, MDMS `landdemo.demoCodes`, IdGen `landdemo.*` templates, workflow definitions (optional runtime coupling).

Use DIGIT CLI (`digit create-account`) or your account API. See `provision/TENANT_SETUP.md` for the coordination tenant; repeat for **landdemo** with email/user as needed.

**JWT option:** Real realm tokens with the coordination roles from `provision/keycloak/realm-roles-coordination.json`.

**Demo shortcut:** `coordination-service` supports **`DEV_AUTH_ENABLED=true`** and **`Authorization: Bearer dev-local`** with **`X-Tenant-ID`** set per request. `land-demo-api` uses the same token when calling coordination.

## 2. Provision coordination tenant

1. MDMS: create schema from `provision/mdms/schema-coordination.vocabulary.yaml`, load `provision/mdms/data-coordination.vocabulary.yaml` **and** merge `provision/coordination/mdms-vocabulary-extra.yaml`.
2. Registry: `digit create-registry-schema --file` for each `provision/registry/coordination.*.yaml`.
3. IdGen: run `provision/idgen/templates.sh` (includes `coordination.domain.payment`, `coordination.domain.deed`).

## 3. Provision landdemo tenant

1. Registry: all YAMLs under `provision/landdemo/registry/`.
2. MDMS: `provision/landdemo/mdms/schema-landdemo.demoCodes.yaml` + `data-landdemo.demoCodes.yaml`.
3. IdGen: `provision/landdemo/idgen-templates.sh`.
4. Workflow (definitions for operators / future integration): YAML under `provision/landdemo/workflow/`. Load with DIGIT CLI workflow commands. **The demo UI advances state by updating `OfficeCase` in SQLite + landdemo Registry create on submit**; full Workflow Service wiring is optional.

## 4. Run coordination-service

```bash
cd coordination-service
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export REGISTRY_BASE_URL=http://localhost:8104
export MDMS_BASE_URL=http://localhost:8099
export IDGEN_BASE_URL=http://localhost:8100
export DEV_AUTH_ENABLED=true
uvicorn app.main:app --host 0.0.0.0 --port 8090 --reload
```

OpenAPI: `http://127.0.0.1:8090/docs`  
Coordination APIs exist at **`/coordination/...`** and **`/api/coordination/...`** (same handlers).

## 5. Run land-demo-api

```bash
cd land-demo-api
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export COORDINATION_URL=http://127.0.0.1:8090
export REGISTRY_URL=http://localhost:8104
export IDGEN_URL=http://localhost:8100
export COORDINATION_TENANT=coordination
export LANDDEMO_TENANT=landdemo
export AUTH_TOKEN=dev-local
uvicorn app.main:app --host 0.0.0.0 --port 8170 --reload
```

## 6. Run land-demo-web

```bash
cd land-demo-web
npm install
npm run dev
```

Browse **`http://127.0.0.1:5174`**. The dev server **proxies `/api` → `8170`** (ports **8091–8099** are often used by DIGIT services in local compose).

## 7. Personas (UI only)

The header **Persona** selector gates buttons (citizen, verifier, approver, record-officer, registrar, payment-operator, coordination-admin). The API does not enforce Keycloak yet; architecture is ready to add JWT + role checks.

## 8. Seed & scripted flow

- **UI:** Coordination tab → **Run seed** (parcels via coordination resolve, GIS/survey/registration rows, participants, authority rules).
- **CLI:** `chmod +x scripts/demo-mutation-flow.sh && ./scripts/demo-mutation-flow.sh`  
  (requires `jq`; uses `LAND_DEMO_API` if set.)

## 9. End-to-end mutation flow (manual)

1. **Citizen:** Submit mutation (`demo-PCL-001` after seed).
2. **Office:** Select case → Start verification → Approve.
3. **Registration:** Verify deed (enter **CAP-…** application number).
4. **Office:** Simulate record update (persona record-officer or coordination-admin).
5. **Coordination tab:** Inspect observability summary (mappings, links, events, traces).
6. **Dashboard:** Timeline preview from coordination + entity counts from demo DB.

## Assumptions & limitations

- **Registry list/search:** DIGIT client in-repo only documents fetch-by-id. `land-demo-api` keeps a **SQLite index** for list UIs; Registry POST is still used for durable landdemo rows.
- **OfficeCase updates:** Mutable fields are updated in **demo SQLite** (and initial row POST’d to Registry). If your Registry supports PUT for data updates, you can extend `DigitLandClient` to sync writes.
- **Vocabulary validation** in `coordination-service` uses embedded `vocab.py`; keep it in sync with MDMS seeds.
- **Two tenants ⇒ two JWTs** in production; demo uses **dev token + `X-Tenant-ID`** on coordination-service and explicit tenant env vars in land-demo-api.

## Deliverables checklist

| Item | Location |
|------|-----------|
| Tenants | You create `coordination` + `landdemo` (see above) |
| Coordination registry schemas | `provision/registry/coordination.*.yaml` |
| landdemo registry schemas | `provision/landdemo/registry/*.yaml` |
| MDMS | `provision/mdms/*`, `provision/coordination/mdms-vocabulary-extra.yaml`, `provision/landdemo/mdms/*` |
| IdGen | `provision/idgen/templates.sh`, `provision/landdemo/idgen-templates.sh` |
| Workflow YAML | `provision/landdemo/workflow/*.yaml` |
| coordination-service | `coordination-service/` |
| Demo domain API | `land-demo-api/` |
| Frontend | `land-demo-web/` |
| Seed + script | `POST /api/demo/seed`, `scripts/demo-mutation-flow.sh` |

## Acceptance mapping

- **Submit mutation / office steps / registration / record update / coordination visibility / dashboard** — implemented as above.
- **NOC flow** — `POST /api/citizen/noc/submit` + coordination `NOC_SUBMITTED`.
- **Payment / dispute** — APIs + UI tabs; link `APPLICATION_TO_PAYMENT`, `PARCEL_TO_CASE`, events `PAYMENT_RECEIVED`, `DISPUTE_OPENED`, `CASE_CLOSED`.

For questions about the original coordination package, see the root `README.md` and `docs/API.md`.

## Troubleshooting

- **Restart `land-demo-api` after pulling or editing code** (`uvicorn … --reload` restarts on save; without it, stop the process and start again). A **plain-text** response body `Internal Server Error` usually means an old process or an exception type that was not yet mapped to JSON—current builds return `{"detail":"…"}`.
- **Mutation submit returns 502** with `IdGen HTTP …` / `record not found`: IdGen has no template for that code in the **landdemo** tenant. Run (same token/tenant as the demo API uses):

  ```bash
  export JWT="${AUTH_TOKEN:-dev-local}"
  export TENANT_ID="${LANDDEMO_TENANT:-landdemo}"
  export CLIENT_ID="${CLIENT_ID:-land-demo-api}"
  bash provision/landdemo/idgen-templates.sh
  ```

  The script now fails fast on HTTP errors; fix JWT/URL/tenant if a `curl` step errors.
- **Coordination / Registry errors** appear in `detail` as `Coordination …` or `Registry …`; start `coordination-service` on **8090** and confirm `COORDINATION_URL`, `REGISTRY_URL`, and `IDGEN_URL`.
