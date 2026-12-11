"""Connector for Open Contracting Data Standard (OCDS) release-package APIs.

Used for UK Find a Tender. Config keys: base_url, days_back, stages (optional), max_rows.
The Find a Tender docs describe a `cursor` parameter but do not show where the next
cursor is returned, so this connector follows `links.next` or `nextCursor` if present
and otherwise stops after the first page (logged, so you can see it).
"""
from __future__ import annotations

from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

from .base import Connector


class OCDSConnector(Connector):
    name = "ocds"

    def fetch(self) -> Iterator[dict[str, Any]]:
        base_url = self.config["base_url"]
        max_rows = int(self.config.get("max_rows", 1000))
        now = datetime.now(timezone.utc)
        days_back = int(self.config.get("days_back", 7))
        params: dict[str, Any] = {
            "limit": min(100, max_rows),
            "updatedFrom": (now - timedelta(days=days_back)).strftime("%Y-%m-%dT%H:%M:%S"),
            "updatedTo": now.strftime("%Y-%m-%dT%H:%M:%S"),
        }
        if self.config.get("stages"):
            params["stages"] = self.config["stages"]

        yielded = 0
        while yielded < max_rows:
            resp = self.client.get(base_url, params=params)
            if resp is None:
                break
            payload = resp.json()
            for release in payload.get("releases", []):
                yield release
                yielded += 1
                if yielded >= max_rows:
                    return

            cursor = _next_cursor(payload)
            if not cursor:
                if yielded == 0 or not payload.get("releases"):
                    break
                print("[info] no next-page cursor found in response; stopping after first page")
                break
            params = {"limit": params["limit"], "cursor": cursor}


def _next_cursor(payload: dict[str, Any]) -> str | None:
    links = payload.get("links") or {}
    nxt = links.get("next")
    if isinstance(nxt, str) and "cursor=" in nxt:
        return nxt.split("cursor=", 1)[1].split("&", 1)[0]
    if payload.get("nextCursor"):
        return str(payload["nextCursor"])
    return None
