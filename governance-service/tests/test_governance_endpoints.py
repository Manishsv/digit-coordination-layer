import hashlib
import json
import os
from dataclasses import dataclass
from typing import Any

import pytest
from fastapi.testclient import TestClient


def _sha256_hex(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _canonical_json(obj: object) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@dataclass
class Call:
    schema: str
    payload: dict[str, Any]


class FakeDigit:
    def __init__(self) -> None:
        self.calls: list[Call] = []
        self._seq: dict[str, int] = {}

    def idgen_generate(self, headers: dict[str, str], template_code: str) -> str:
        n = self._seq.get(template_code, 0) + 1
        self._seq[template_code] = n
        return f"{template_code}-{n:04d}"

    def registry_create(self, headers: dict[str, str], schema_code: str, data: dict[str, Any]):
        self.calls.append(Call(schema=schema_code, payload=data))
        # return (response, registryId)
        return {"data": data, "registryId": f"reg-{data.get('id') or data.get('receiptId') or 'x'}"}, f"reg-{data.get('id') or data.get('receiptId') or 'x'}"

    def registry_read(self, headers: dict[str, str], schema_code: str, registry_id: str) -> dict[str, Any]:
        return {"schemaCode": schema_code, "registryId": registry_id}


@pytest.fixture()
def client(tmp_path: Any):
    os.environ["DEV_AUTH_ENABLED"] = "true"
    os.environ["DEV_AUTH_TOKEN"] = "dev-local"
    os.environ["GOVERNANCE_DB_PATH"] = str(tmp_path / "gov.db")

    from app.main import app  # imported after env set

    with TestClient(app) as c:
        app.state.digit = FakeDigit()
        yield c


def test_requires_bearer_header(client: TestClient):
    r = client.get("/governance/v1/health")
    assert r.status_code == 200

    r2 = client.get("/governance/v1/whoami")
    assert r2.status_code == 401


def test_compute_emits_hash_chained_trace(client: TestClient):
    rules_yaml = """
ruleset:
  code: SBL_LICENSE
  version: "1.0.0"
inputs: {}
rules:
  - id: missing
    predicate: eq
    args: { path: "facts.fireNocId", value: "" }
    outcome: { status: "REJECTED", code: "MISSING_FIRE_NOC" }
"""
    headers = {
        "Authorization": "Bearer dev-local",
        "X-Tenant-ID": "LANDCOORDINATION",
        "X-Client-ID": "system-emitter",
    }
    body = {
        "correlationId": "corr-1",
        "requestId": "req-1",
        "caseRef": {"system": "coordination", "entityType": "Case", "entityId": "CASE-1", "tenantId": "LANDCOORDINATION"},
        "ruleset": {"rulesetId": "SBL_LICENSE", "version": "1.0.0"},
        "factsSnapshot": {"rulesYaml": rules_yaml, "facts": {"fireNocId": ""}},
    }
    r = client.post("/governance/v1/decisions:compute", headers=headers, json=body)
    assert r.status_code == 200, r.text
    out = r.json()
    assert "decisionId" in out and "receiptId" in out

    fake: FakeDigit = client.app.state.digit
    trace_calls = [c for c in fake.calls if c.schema == "governance.decisionTrace"]
    assert len(trace_calls) == 1
    trace = trace_calls[0].payload
    assert trace["prevTraceHash"] is None or isinstance(trace["prevTraceHash"], str)

    # verify hash chain computation: sha256(prev + canonicalHash)
    prev = trace.get("prevTraceHash") or ""
    base = dict(trace)
    base.pop("traceCanonicalJsonHash", None)
    base.pop("prevTraceHash", None)
    base.pop("traceHash", None)
    canonical_hash = _sha256_hex(_canonical_json(base).encode("utf-8"))
    assert trace["traceCanonicalJsonHash"] == canonical_hash
    assert trace["traceHash"] == _sha256_hex((prev + canonical_hash).encode("utf-8"))

