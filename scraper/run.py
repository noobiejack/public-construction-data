"""Run enabled public-data connectors incrementally and write JSON Lines output.

Usage:  python -m scraper.run --config sources.json --out output
Set SCRAPER_CONTACT in the environment to a contact string for the User-Agent.

Per source, state/state.json keeps:
  since: the cursor the next run queries from
  seen:  record IDs already written, with the time first seen (pruned after 30 days)
"""
from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

from .connectors import REGISTRY
from .http_client import PoliteClient
from .state import OVERLAP, STATE_FILE, load_state, prune_seen, save_state


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", default="sources.json")
    parser.add_argument("--out", default="output")
    args = parser.parse_args()

    sources = json.loads(Path(args.config).read_text(encoding="utf-8-sig"))
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    client = PoliteClient(min_delay=float(sources.get("min_delay_seconds", 2)))
    state = load_state(STATE_FILE)
    run_start = datetime.now(timezone.utc)
    run_stamp = f"{run_start:%Y%m%dT%H%M%SZ}"

    total = 0
    for src in sources["sources"]:
        if not src.get("enabled", False):
            continue
        sid = src["id"]
        connector_cls = REGISTRY.get(src["type"])
        if connector_cls is None:
            print(f"[skip] unknown connector type: {src['type']}")
            continue

        prior = state.get(sid, {})
        seen: dict[str, str] = dict(prior.get("seen", {}))
        cfg = {**src, "_out_dir": str(out_dir), "_since": prior.get("since"), "_run_stamp": run_stamp}
        connector = connector_cls(cfg, client)

        out_file = out_dir / f"{sid}_{run_stamp}.jsonl"
        count = skipped = 0
        with out_file.open("w", encoding="utf-8") as fh:
            for raw in connector.fetch():
                rid = connector.id_of(raw)
                if rid is not None:
                    if rid in seen:
                        skipped += 1
                        continue
                    seen[rid] = run_start.isoformat()
                fh.write(json.dumps(connector.normalize(raw), ensure_ascii=False) + "\n")
                count += 1
        if count == 0:
            out_file.unlink(missing_ok=True)

        # Advance the cursor only as far as is safe.
        if connector.truncated and connector.max_seen:
            since = connector.max_seen  # more data remains: resume from the newest timestamp seen
        elif connector.truncated or connector.incomplete:
            since = prior.get("since")  # failed or unclear: retry from the same point
        else:
            since = (run_start - OVERLAP).isoformat()

        state[sid] = {"since": since, "seen": prune_seen(seen, run_start)}
        flags = " (truncated, will continue next run)" if connector.truncated else ""
        flags += " (incomplete, will retry)" if connector.incomplete else ""
        print(f"[ok] {sid}: {count} new, {skipped} already seen{flags}")
        total += count

    save_state(state, STATE_FILE)
    print(f"done: {total} new records total")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
