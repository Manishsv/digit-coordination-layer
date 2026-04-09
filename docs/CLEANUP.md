# Cleanup

This repo is now **examples + provisioning + runbooks**. Service implementations live in `digit3/src/services/*`.

## Recommended local cleanup (generated artifacts)

If you previously ran Python/Node services from this repo, you may have large generated directories (`.venv/`, caches, sqlite dbs).

From repo root:

```bash
rm -rf coordination-service/.venv governance-service/.venv
rm -rf **/.pytest_cache **/__pycache__
rm -rf coordination-service/data governance-service/data
rm -f  **/*.db **/*.sqlite **/*.sqlite3
```

## What we keep

- `docs/` — runbooks
- `provision/` — schemas + idgen templates
- `examples/` — runnable demo assets (e.g. SBL)

