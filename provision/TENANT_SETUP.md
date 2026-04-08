# Coordination DIGIT tenant setup

This layer adds a **coordination** account (tenant) that sits beside an existing land-records estate. It does not replace authoritative domain systems.

## 1. Create the account

Using [DIGIT CLI](https://github.com/digitnxt/digit-client-tools) (or your platform’s account API):

```bash
digit create-account --name Coordination --email coordination-admin@example.com --server http://localhost:8095
```

Use an account/realm code your environment accepts (often uppercase, e.g. `COORDINATION`). MDMS audit columns limit realm length (VARCHAR(64) in typical stacks).

## 2. Configure CLI context

```bash
digit config set --server http://localhost:8095 --account COORDINATION --client-id auth-server --client-secret changeme --username coordination-admin@example.com --password default
```

Obtain a JWT (CLI login flow or Keycloak token endpoint) and export it for provisioning scripts.

## 3. Load MDMS

1. Create schema from `provision/mdms/schema-coordination.vocabulary.yaml` (Provision Console **MDMS schema** or equivalent API).
2. Load data from `provision/mdms/data-coordination.vocabulary.yaml` (`digit create-mdms-data` or `POST /mdms-v2/v2`).

## 4. Create Registry schemas

For each file under `provision/registry/`:

```bash
digit create-registry-schema --file provision/registry/coordination.entityId.yaml
# ... repeat for entityLink, eventRecord, traceRecord, participant, authorityRule
```

## 5. Create IdGen templates

Run `provision/idgen/templates.sh` after setting `JWT`, `TENANT_ID`, `CLIENT_ID`, and service base URLs.

## 6. Keycloak roles

Create the realm roles listed in `provision/keycloak/realm-roles-coordination.json` and assign them to human operators and service accounts that call the coordination APIs.

## 7. Run the thin coordination service

See `coordination-service/README.md`. Point it at your Registry, MDMS, and IdGen base URLs. Clients send the same `Authorization`, `X-Tenant-ID`, and `X-Client-ID` headers they would use for other DIGIT services; the service forwards them when calling DIGIT.
