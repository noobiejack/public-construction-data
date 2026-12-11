"""Connector that downloads specific openly licensed files (e.g. IFC/CAD sample models).

Only URLs listed in sources.json are fetched. Each entry must declare a license, and
the connector refuses entries without one. Files are saved under output/files/<source id>/
and a JSONL manifest records URL, license, size and SHA-256 for each file.
Files already listed in a previous run are skipped via their URL as the record ID.
"""
from __future__ import annotations

import hashlib
from collections.abc import Iterator
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

from .base import Connector


class FileConnector(Connector):
    name = "files"

    def id_of(self, row: dict[str, Any]) -> str | None:
        return row.get("url")

    def fetch(self) -> Iterator[dict[str, Any]]:
        out_root = Path(self.config["_out_dir"]) / "files" / self.config["id"]
        out_root.mkdir(parents=True, exist_ok=True)
        max_bytes = int(self.config.get("max_bytes", 50 * 1024 * 1024))
        for item in self.config.get("files", []):
            if not item.get("license"):
                print(f"[skip] {item.get('url')}: no license declared")
                continue
            url = item["url"]
            resp = self.client.get(url)
            if resp is None:
                self.incomplete = True
                continue
            if len(resp.content) > max_bytes:
                print(f"[skip] {url}: larger than max_bytes")
                continue
            name = Path(urlparse(url).path).name or "download.bin"
            dest = out_root / name
            dest.write_bytes(resp.content)
            yield {
                "url": url,
                "license": item["license"],
                "attribution": item.get("attribution"),
                "file": str(dest.relative_to(Path(self.config["_out_dir"]))).replace("\\", "/"),
                "bytes": len(resp.content),
                "sha256": hashlib.sha256(resp.content).hexdigest(),
            }
