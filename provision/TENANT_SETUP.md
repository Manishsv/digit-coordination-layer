# Tenant setup (examples)

These examples assume a **single tenant** representing a jurisdiction (e.g. a city). It does not replace authoritative domain systems.

## 1. Create the account

Using [DIGIT CLI](https://github.com/digitnxt/digit-client-tools) (or your platform’s account API), create a tenant (jurisdiction), for example `CITY_A`:

```bash
digit create-account --name CityA --email city-admin@example.com --server http://localhost:8095
```

Use an account/realm code your environment accepts (often uppercase, e.g. `CITY_A`). MDMS audit columns limit realm length (VARCHAR(64) in typical stacks).

## 2. Configure CLI context

```bash
digit config set --server http://localhost:8095 --account CITY_A --client-id auth-server --client-secret changeme --username city-admin@example.com --password default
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
# ... and for governance.* schemas (rulesets, policy docs, traces, receipts, appeals, orders, authority directory)
```

## 5. Create IdGen templates

Run `provision/idgen/templates.sh` after setting `JWT`, `TENANT_ID`, `CLIENT_ID`, and service base URLs.

## 6. Keycloak roles

Create the realm roles listed in `provision/keycloak/realm-roles-coordination.json` and assign them to human operators and service accounts that call the coordination APIs.

## 7. Run coordination + governance services

These live in `digit3/src/services/coordination` and `digit3/src/services/governance`. In local dev, start them via digit3 docker-compose.