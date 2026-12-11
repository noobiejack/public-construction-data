"""Base connector interface. Every connector yields raw rows; run.py handles state and output."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from ..http_client import PoliteClient


class Connector(ABC):
    name: str = "base"

    def __init__(self, config: dict[str, Any], client: PoliteClient):
        self.config = config
        self.client = client
        self.incomplete = False  # a request failed partway through
        self.truncated = False   # max_rows reached; more data may remain
        self.max_seen: str | None = None  # newest source timestamp seen, for cursor advancement

    @abstractmethod
    def fetch(self) -> Iterator[dict[str, Any]]:
        """Yield raw source rows as dicts."""

    def since_dt(self) -> datetime:
        """Start of the query window: the saved cursor, or initial_days ago on a first run."""
        prior = self.config.get("_since")
        if prior:
            dt = datetime.fromisoformat(prior)
            return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
        days = int(self.config.get("initial_days", self.config.get("days_back", 7)))
        return datetime.now(timezone.utc) - timedelta(days=days)

    def id_of(self, row: dict[str, Any]) -> str | None:
        """Stable record ID used for dedupe across runs. None disables dedupe for this connector."""
        return None

    def save_raw(self, content: bytes, name: str) -> None:
        """Save a source response byte-for-byte as received, under output/raw/<source id>/.

        Nothing is re-encoded or reformatted here, so the file is the original response.
        """
        stamp = self.config.get("_run_stamp", "unstamped")
        folder = Path(self.config["_out_dir"]) / "raw" / self.config["id"]
        folder.mkdir(parents=True, exist_ok=True)
        (folder / f"{stamp}_{name}").write_bytes(content)

    def normalize(self, row: dict[str, Any]) -> dict[str, Any]:
        """Wrap a raw row with provenance metadata."""
        return {
            "source": self.name,
            "source_url": self.config.get("source_url"),
            "license": self.config.get("license", "unknown - verify before reuse"),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "data": row,
        }
