"""Run enabled public-data connectors and write JSON Lines output.

Usage:  python -m scraper.run --config sources.json --out output
Set SCRAPER_CONTACT in the environment to a contact string for the User-Agent.
"""
from __future__ import annotations

import argparse
import json
from datetime import date
from pathlib import Path

from .connectors import REGISTRY
from .http_client import PoliteClient


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="sources.json")
    parser.add_argument("--out", default="output")
    args = parser.parse_args()

    sources = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    client = PoliteClient(min_delay=float(sources.get("min_delay_seconds", 2)))

    total = 0
    for src in sources["sources"]:
        if not src.get("enabled", False):
            continue
        connector_cls = REGISTRY.get(src["type"])
        if connector_cls is None:
            print(f"[skip] unknown connector type: {src['type']}")
            continue
        out_file = out_dir / f"{src['id']}_{date.today().isoformat()}.jsonl"
        count = 0
        src = {**src, "_out_dir": str(out_dir)}  # lets file connectors write binaries next to the manifest
        with out_file.open("w", encoding="utf-8") as fh:
            for record in connector_cls(src, client).run():
                fh.write(json.dumps(record, ensure_ascii=False) + "\n")
                count += 1
        print(f"[ok] {src['id']}: {count} records -> {out_file}")
        total += count
    print(f"done: {total} records total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
