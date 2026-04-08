from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import httpx


def extract_registry_id(obj: Any) -> str | None:
    if obj is None:
        return None
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        for k in ("id", "registryId", "registry_id"):
            v = obj.get(k)
            if isinstance(v, str) and v:
                return v
        for w in ("Registrydata", "registryData", "data", "Data"):
            inner = obj.get(w)
            if isinstance(inner, dict):
                found = extract_registry_id(inner)
                if found:
                    return found
    return None


class DigitLandClient:
    def __init__(
        self, registry_base: str, idgen_base: str, token: str, tenant: str, client_id: str
    ) -> None:
        self.registry_base = registry_base.rstrip("/")
        self.idgen_base = idgen_base.rstrip("/")
        self.token = token
        self.tenant = tenant
        self.client_id = client_id[:64]

    def _h(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "X-Tenant-ID": self.tenant,
            "X-Client-ID": self.client_id,
            "Content-Type": "application/json",
        }

    def idgen(self, template_code: str) -> str:
        url = f"{self.idgen_base}/idgen/v1/generate"
        body = {"templateCode": template_code, "variables": {"ORG": "LANDDEMO"}}
        with httpx.Client(timeout=60.0) as c:
            r = c.post(url, headers=self._h(), json=body)
            text = r.text
            if r.status_code >= 400:
                raise RuntimeError(f"IdGen HTTP {r.status_code}: {text}")
            try:
                data = json.loads(text) if text.strip() else {}
            except json.JSONDecodeError:
                raise RuntimeError(f"IdGen non-JSON response ({r.status_code}): {text[:400]}") from None
        gid = data.get("id") or data.get("generatedId") if isinstance(data, dict) else None
        if not gid:
            raise RuntimeError(f"IdGen missing id in body: {data!r}")
        return str(gid)

    def registry_create(self, schema_code: str, data: dict[str, Any]) -> tuple[dict[str, Any], str | None]:
        enc = quote(schema_code, safe="")
        url = f"{self.registry_base}/registry/v1/schema/{enc}/data"
        with httpx.Client(timeout=60.0) as c:
            r = c.post(url, headers=self._h(), json={"data": data})
            text = r.text
            if r.status_code >= 400:
                raise RuntimeError(f"Registry {r.status_code}: {text}")
            try:
                parsed = json.loads(text) if text else {}
            except json.JSONDecodeError:
                parsed = {"_raw": text}
        return parsed, extract_registry_id(parsed)
