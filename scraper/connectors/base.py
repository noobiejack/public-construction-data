"""Base connector interface. Every connector yields normalized records."""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Iterator
from datetime import datetime, timezone
from typing import Any

from ..http_client import PoliteClient


class Connector(ABC):
    name: str = "base"

    def __init__(self, config: dict[str, Any], client: PoliteClient):
        self.config = config
        self.client = client

    @abstractmethod
    def fetch(self) -> Iterator[dict[str, Any]]:
        """Yield raw source rows as dicts."""

    def normalize(self, row: dict[str, Any]) -> dict[str, Any]:
        """Wrap a raw row with provenance metadata. Connectors may override for field mapping."""
        return {
            "source": self.name,
            "source_url": self.config.get("source_url"),
            "license": self.config.get("license", "unknown - verify before reuse"),
            "retrieved_at": datetime.now(timezone.utc).isoformat(),
            "data": row,
        }

    def run(self) -> Iterator[dict[str, Any]]:
        for row in self.fetch():
            yield self.normalize(row)
