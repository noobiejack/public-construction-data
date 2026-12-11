"""Connector for Socrata open-data portals (many US cities, states and agencies).

Uses the public SODA API: https://dev.socrata.com/docs/endpoints.html
Config keys: domain, dataset_id, page_size, max_rows, optional where (SoQL filter).
"""
from __future__ import annotations

from collections.abc import Iterator
from typing import Any

from .base import Connector


class SocrataConnector(Connector):
    name = "socrata"

    def fetch(self) -> Iterator[dict[str, Any]]:
        domain = self.config["domain"]
        dataset = self.config["dataset_id"]
        page_size = int(self.config.get("page_size", 1000))
        max_rows = int(self.config.get("max_rows", 10000))
        url = f"https://{domain}/resource/{dataset}.json"

        offset = 0
        yielded = 0
        while yielded < max_rows:
            params: dict[str, Any] = {
                "$limit": min(page_size, max_rows - yielded),
                "$offset": offset,
                "$order": ":id",
            }
            if self.config.get("where"):
                params["$where"] = self.config["where"]
            resp = self.client.get(url, params=params)
            if resp is None:
                break
            rows = resp.json()
            if not rows:
                break
            for row in rows:
                yield row
                yielded += 1
                if yielded >= max_rows:
                    break
            offset += len(rows)
