"""Connector for the SAM.gov Get Opportunities Public API (US federal contract notices).

Requires an API key from SAM.gov, read from the SAM_API_KEY environment variable
(never stored in the repo). Dates are MM/dd/yyyy and the range may be at most one year.
Docs: https://open.gsa.gov/api/get-opportunities-public-api/
"""
from __future__ import annotations

import os
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from typing import Any

from .base import Connector

ENDPOINT = "https://api.sam.gov/opportunities/v2/search"


class SamGovConnector(Connector):
    name = "sam_gov"

    def id_of(self, row: dict[str, Any]) -> str | None:
        rid = row.get("noticeId")
        return str(rid) if rid else None

    def fetch(self) -> Iterator[dict[str, Any]]:
        api_key = os.environ.get("SAM_API_KEY")
        if not api_key:
            print("[skip] sam_gov: SAM_API_KEY not set")
            self.incomplete = True
            return
        max_rows = int(self.config.get("max_rows", 1000))
        now = datetime.now(timezone.utc)
        since = max(self.since_dt(), now - timedelta(days=365))  # API caps the window at one year
        base_params: dict[str, Any] = {
            "api_key": api_key,
            "postedFrom": since.strftime("%m/%d/%Y"),
            "postedTo": now.strftime("%m/%d/%Y"),
            "limit": min(1000, int(self.config.get("page_size", max_rows))),
        }
        if self.config.get("ptype"):
            base_params["ptype"] = self.config["ptype"]

        yielded = 0
        page = 0  # offset is a page index in this API
        while True:
            if yielded >= max_rows:
                self.truncated = True
                return
            resp = self.client.get(ENDPOINT, params={**base_params, "offset": page})
            if resp is None:
                self.incomplete = True
                return
            payload = resp.json()
            rows = payload.get("opportunitiesData", [])
            for row in rows:
                yield row
                yielded += 1
                if yielded >= max_rows:
                    break
            total = int(payload.get("totalRecords", 0))
            if not rows or (page + 1) * base_params["limit"] >= total:
                return
            page += 1
