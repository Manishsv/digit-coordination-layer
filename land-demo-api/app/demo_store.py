from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any, Iterator


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class DemoStore:
    """Local list/detail index for landdemo entities (registry remains system of record for creates)."""

    def __init__(self, path: str) -> None:
        self.path = path

    @contextmanager
    def _conn(self) -> Iterator[sqlite3.Connection]:
        conn = sqlite3.connect(self.path)
        conn.row_factory = sqlite3.Row
        try:
            yield conn
            conn.commit()
        finally:
            conn.close()

    def init(self) -> None:
        with self._conn() as c:
            c.execute(
                """
                CREATE TABLE IF NOT EXISTS entity (
                  id TEXT PRIMARY KEY,
                  kind TEXT NOT NULL,
                  registry_id TEXT,
                  payload TEXT NOT NULL,
                  updated_at TEXT NOT NULL
                )
                """
            )
            c.execute("CREATE INDEX IF NOT EXISTS idx_entity_kind ON entity(kind)")

    def upsert(self, eid: str, kind: str, registry_id: str | None, payload: dict[str, Any]) -> None:
        with self._conn() as c:
            c.execute(
                """INSERT OR REPLACE INTO entity (id, kind, registry_id, payload, updated_at)
                VALUES (?,?,?,?,?)""",
                (eid, kind, registry_id, json.dumps(payload), utc_now()),
            )

    def list_kind(self, kind: str) -> list[dict[str, Any]]:
        with self._conn() as c:
            rows = c.execute(
                "SELECT * FROM entity WHERE kind = ? ORDER BY updated_at DESC", (kind,)
            ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["data"] = json.loads(d.pop("payload"))
            out.append(d)
        return out

    def get(self, eid: str) -> dict[str, Any] | None:
        with self._conn() as c:
            row = c.execute("SELECT * FROM entity WHERE id = ?", (eid,)).fetchone()
        if not row:
            return None
        d = dict(row)
        d["data"] = json.loads(d.pop("payload"))
        return d

    def update_payload(self, eid: str, payload: dict[str, Any]) -> None:
        with self._conn() as c:
            c.execute(
                "UPDATE entity SET payload = ?, updated_at = ? WHERE id = ?",
                (json.dumps(payload), utc_now(), eid),
            )

    def counts(self) -> dict[str, int]:
        with self._conn() as c:
            rows = c.execute("SELECT kind, COUNT(*) FROM entity GROUP BY kind").fetchall()
        return {r[0]: r[1] for r in rows}
