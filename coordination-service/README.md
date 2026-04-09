# Coordination thin service

> **Deprecated here**: the source-of-truth implementation moved to `digit3/src/services/coordination`.
> This directory is kept temporarily for reference while examples are migrated.

HTTP facade for the **land coordination** DIGIT tenant. Clients call these APIs with the same `Authorization` (Bearer JWT), `X-Tenant-ID`, and `X-Client-ID` headers used for other DIGIT services. The service forwards those headers to **Registry**, **IdGen**, and optionally **MDMS**.

## What lives here vs domain systems


| In coordination tenant                   | Stays in authoritative domain systems                      |
| ---------------------------------------- | ---------------------------------------------------------- |
| Canonical IDs, local mappings, links     | Parcel geometry, ownership, full record payloads           |
| Event/trace *references* and correlation | Business rules, approval outcomes, workflow state machines |
| Participant and authority *metadata*     | Operational data entry UIs, registers of deeds             |


## Local query index

The bundled DIGIT client only exposes registry reads by `registryId`. This service keeps a small **SQLite** file (`COORDINATION_DB_PATH`) to resolve mappings and timelines quickly. **Registry rows remain the durable coordination record**; the index is a query accelerator (replace with registry search when your stack exposes it).

## Configuration


| Variable               | Default                        | Description                                                         |
| ---------------------- | ------------------------------ | ------------------------------------------------------------------- |
| `REGISTRY_BASE_URL`    | `http://localhost:8085`        | Registry service                                                    |
| `MDMS_BASE_URL`        | `http://localhost:8084`        | MDMS v2                                                             |
| `IDGEN_BASE_URL`       | `http://localhost:8080`        | IdGen                                                               |
| `COORDINATION_DB_PATH` | `./data/coordination_index.db` | SQLite index path                                                   |
| `IDGEN_ORG_VARIABLE`   | `REGISTRY`                     | `ORG` variable for `/idgen/v1/generate`                             |
| `VALIDATE_VOCAB`       | `true`                         | Validate codes against embedded vocabulary (aligned with MDMS seed) |


Requires **Python 3.10+** (3.9 will fail on `str | None` typing with current Pydantic).

**digit3 `deploy/local/docker-compose.yml` host ports (typical):**


| Service  | Base URL                |
| -------- | ----------------------- |
| Registry | `http://localhost:8104` |
| IdGen    | `http://localhost:8100` |
| MDMS v2  | `http://localhost:8099` |


## Run

```bash
cd coordination-service
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export REGISTRY_BASE_URL=http://localhost:8104 IDGEN_BASE_URL=http://localhost:8100 MDMS_BASE_URL=http://localhost:8099
uvicorn app.main:app --host 0.0.0.0 --port 8090 --reload
```

Open `http://localhost:8090/docs` for interactive OpenAPI.

## Roles (Keycloak realm)

Incoming JWTs must include `realm_access.roles`. At minimum:

- **COORDINATION_ADMIN** — all routes  
- **COORDINATION_WRITER** — resolve, link, trace  
- **COORDINATION_READER** — links, timeline, authority GET  
- **SYSTEM_EMITTER** — publish events (with WRITER/ADMIN)  
- **PARTICIPANT_ADMIN** — register participants  
- **AUTHORITY_ADMIN** — register authority rules

## IdGen templates

Create templates listed in `../provision/idgen/templates.sh` before using resolve/event flows.