"""Connector for Socrata open-data portals (many US cities, states and agencies).

Uses the public SODA API: https://dev.socrata.com/docs/endpoints.html
Config keys: domain, dataset_id, page_size, max_rows, initial_days, optional where (SoQL filter).
Incremental: filters on the system column :updated_at after the saved cursor.
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from .base import Connector


class SocrataConnector(Connector):
    name = "socrata"

    def id_of(self, row: dict[str, Any]) -> str | None:
        rid = row.get(":id") or row.get("id")
        return f"{self.config['dataset_id']}:{rid}" if rid is not None else None

    def fetch(self) -> Iterator[dict[str, Any]]:
        domain = self.config["domain"]
        dataset = self.config["dataset_id"]
        page_size = int(self.config.get("page_size", 1000))
        max_rows = int(self.config.get("max_rows", 10000))
        url = f"https://{domain}/resource/{dataset}.json"
        since = self.since_dt().strftime("%Y-%m-%dT%H:%M:%S")
        clauses = [f":updated_at > '{since}'"]
        if self.config.get("where"):
            clauses.append(f"({self.config['where']})")

        offset = 0
        yielded = 0
        while True:
            if yielded >= max_rows:
                self.truncated = True
                return
            params: dict[str, Any] = {
                "$limit": min(page_size, max_rows - yielded),
                "$offset": offset,
                "$order": ":updated_at, :id",
                "$where": " AND ".join(clauses),
            }
            resp = self.client.get(url, params=params)
            if resp is None:
                self.incomplete = True
                return
            self.save_raw(resp.content, f"offset{offset:08d}.json")
            rows = resp.json()
            if not rows:
                return
            for row in rows:
                ts = row.get(":updated_at")
                if ts and (self.max_seen is None or ts > self.max_seen):
                    self.max_seen = ts
                yield row
                yielded += 1
                if yielded >= max_rows:
                    break
            offset += len(rows)
