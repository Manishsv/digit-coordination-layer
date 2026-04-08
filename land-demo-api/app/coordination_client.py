from __future__ import annotations

import json
from typing import Any
from urllib.parse import quote

import httpx

from app.config import Settings


class CoordinationClient:
    def __init__(self, s: Settings) -> None:
        self.base = s.coordination_url.rstrip("/")
        self.token = s.auth_token
        self.tenant = s.coordination_tenant
        self.client_id = s.client_id[:64]

    def _h(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self.token}",
            "X-Tenant-ID": self.tenant,
            "X-Client-ID": self.client_id,
            "Content-Type": "application/json",
        }

    def _post(self, path: str, body: dict[str, Any]) -> dict[str, Any]:
        with httpx.Client(timeout=120.0) as c:
            r = c.post(f"{self.base}{path}", headers=self._h(), json=body)
            text = r.text or ""
            if r.status_code >= 400:
                raise RuntimeError(f"Coordination {path} HTTP {r.status_code}: {text}")
            if not text.strip():
                raise RuntimeError(f"Coordination {path} returned empty body (HTTP {r.status_code})")
            try:
                out = json.loads(text)
            except json.JSONDecodeError:
                raise RuntimeError(f"Coordination {path} non-JSON (HTTP {r.status_code}): {text[:400]}") from None
            if not isinstance(out, dict):
                raise RuntimeError(f"Coordination {path} expected JSON object, got {type(out)}")
            return out

    def _get(self, path: str, params: dict[str, str] | None = None) -> dict[str, Any]:
        with httpx.Client(timeout=60.0) as c:
            r = c.get(f"{self.base}{path}", headers=self._h(), params=params)
            text = r.text or ""
            if r.status_code >= 400:
                raise RuntimeError(f"Coordination {path} HTTP {r.status_code}: {text}")
            if not text.strip():
                return {}
            try:
                out = json.loads(text)
            except json.JSONDecodeError:
                raise RuntimeError(f"Coordination {path} non-JSON (HTTP {r.status_code}): {text[:400]}") from None
            return out if isinstance(out, dict) else {}

    def resolve(
        self,
        entity_type: str,
        source_system: str,
        local_id: str,
        canonical_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        p: dict[str, Any] = {
            "entityType": entity_type,
            "sourceSystem": source_system,
            "localId": local_id,
            "metadata": metadata or {},
        }
        if canonical_id:
            p["canonicalId"] = canonical_id
        return self._post("/api/coordination/entity/resolve", p)

    def link(
        self,
        from_type: str,
        from_cid: str,
        relation: str,
        to_type: str,
        to_cid: str,
        source_system: str,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._post(
            "/api/coordination/link",
            {
                "fromEntityType": from_type,
                "fromCanonicalId": from_cid,
                "relationType": relation,
                "toEntityType": to_type,
                "toCanonicalId": to_cid,
                "sourceSystem": source_system,
                "metadata": metadata or {},
            },
        )

    def event(
        self,
        event_type: str,
        subject_type: str,
        subject_cid: str,
        correlation_id: str,
        source_system: str,
        actor: str,
        payload_summary: str = "",
        metadata: dict[str, Any] | None = None,
        append_trace: bool = True,
    ) -> dict[str, Any]:
        return self._post(
            "/api/coordination/event",
            {
                "eventType": event_type,
                "subjectEntityType": subject_type,
                "subjectCanonicalId": subject_cid,
                "correlationId": correlation_id,
                "sourceSystem": source_system,
                "actor": actor,
                "payloadSummary": payload_summary,
                "metadata": metadata or {},
                "appendTrace": append_trace,
            },
        )

    def trace(
        self,
        entity_type: str,
        canonical_id: str,
        action: str,
        actor: str,
        source_system: str,
        related_event_id: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        b: dict[str, Any] = {
            "entityType": entity_type,
            "canonicalId": canonical_id,
            "action": action,
            "actor": actor,
            "sourceSystem": source_system,
            "metadata": metadata or {},
        }
        if related_event_id:
            b["relatedEventId"] = related_event_id
        return self._post("/api/coordination/trace", b)

    def timeline(self, entity_type: str, canonical_id: str) -> dict[str, Any]:
        enc_t = quote(entity_type, safe="")
        enc_c = quote(canonical_id, safe="")
        return self._get(f"/api/coordination/entity/{enc_t}/{enc_c}/timeline")

    def observability(self) -> dict[str, Any]:
        return self._get("/api/coordination/observability/summary")

    def register_participant(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._post("/api/coordination/participant", body)

    def register_authority(self, body: dict[str, Any]) -> dict[str, Any]:
        return self._post("/api/coordination/authority", body)

    def resolve_authority(self, fact_type: str | None = None, jurisdiction: str | None = None) -> dict[str, Any]:
        p = {}
        if fact_type:
            p["factType"] = fact_type
        if jurisdiction:
            p["jurisdiction"] = jurisdiction
        return self._get("/api/coordination/authority", p if p else None)
