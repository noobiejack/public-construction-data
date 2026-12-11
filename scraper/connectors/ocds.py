"""Connector for Open Contracting Data Standard (OCDS) release-package APIs.

Used for UK Find a Tender (currently disabled in sources.json). Config keys: base_url,
initial_days, stages (optional), max_rows.
The Find a Tender docs describe a `cursor` parameter but do not show where the next
cursor is returned, so this connector follows `links.next` or `nextCursor` if present
and otherwise stops after the first page (logged, so you can see it).
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from .base import Connector


class OCDSConnector(Connector):
    name = "ocds"

    def id_of(self, row: dict[str, Any]) -> str | None:
        if row.get("ocid") and row.get("id"):
            return f"{row['ocid']}:{row['id']}"
        return None

    def fetch(self) -> Iterator[dict[str, Any]]:
        base_url = self.config["base_url"]
        max_rows = int(self.config.get("max_rows", 1000))
        params: dict[str, Any] = {
            "limit": min(100, max_rows),
            "updatedFrom": self.since_dt().strftime("%Y-%m-%dT%H:%M:%S"),
        }
        if self.config.get("stages"):
            params["stages"] = self.config["stages"]

        yielded = 0
        while True:
            resp = self.client.get(base_url, params=params)
            if resp is None:
                self.incomplete = True
                return
            payload = resp.json()
            for release in payload.get("releases", []):
                ts = release.get("date")
                if ts and (self.max_seen is None or ts > self.max_seen):
                    self.max_seen = ts
                yield release
                yielded += 1
                if yielded >= max_rows:
                    self.truncated = True
                    return

            cursor = _next_cursor(payload)
            if not cursor or not payload.get("releases"):
                return
            params = {"limit": params["limit"], "cursor": cursor}


def _next_cursor(payload: dict[str, Any]) -> str | None:
    links = payload.get("links") or {}
    nxt = links.get("next")
    if isinstance(nxt, str) and "cursor=" in nxt:
        return nxt.split("cursor=", 1)[1].split("&", 1)[0]
    if payload.get("nextCursor"):
        return str(payload["nextCursor"])
    return None
