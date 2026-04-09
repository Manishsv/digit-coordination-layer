# Governance service (demo)

> **Deprecated here**: the source-of-truth implementation moved to `digit3/src/services/governance`.
> This directory is kept temporarily for reference while examples are migrated.

Owns rulesets, decisions (compute + receipts), immutable decision trace emission, and appeals/orders for governed public services.

This service is intended to pair with `coordination-service/` (the hourglass waist) and uses the same header model:

- `Authorization: Bearer <jwt>`
- `X-Tenant-ID: <tenant>`
- `X-Client-ID: <client>`

## Configuration

| Variable                | Default                 | Description |
| ----------------------- | ----------------------- | ----------- |
| `REGISTRY_BASE_URL`     | `http://localhost:8085` | DIGIT Registry |
| `MDMS_BASE_URL`         | `http://localhost:8084` | DIGIT MDMS v2 (optional) |
| `IDGEN_BASE_URL`        | `http://localhost:8080` | DIGIT IdGen |
| `FILESTORE_BASE_URL`    | `http://localhost:8083` | DIGIT Filestore (optional for demo) |
| `NOTIFICATION_BASE_URL` | `http://localhost:8086` | DIGIT Notification (optional for demo) |
| `IDGEN_ORG_VARIABLE`    | `REGISTRY`              | `ORG` variable for `/idgen/v1/generate` |
| `SKIP_JWT_SIGNATURE_VERIFY` | `true`              | Demo mode: JWT signature not verified |
| `DEV_AUTH_ENABLED`      | `false`                 | Accept fixed bearer token and grant all roles |
| `DEV_AUTH_TOKEN`        | `dev-local`             | Fixed bearer token for dev auth |

Requires **Python 3.10+**.

## Run

```bash
cd governance-service
python3.12 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export REGISTRY_BASE_URL=http://localhost:8104 IDGEN_BASE_URL=http://localhost:8100 MDMS_BASE_URL=http://localhost:8099
uvicorn app.main:app --host 0.0.0.0 --port 8098 --reload
```

Open `http://localhost:8098/docs`.

