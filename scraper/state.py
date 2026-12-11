"""Persistent run state: per-source cursor ("since") and recently seen record IDs.

State lives in state/state.json and is carried between GitHub Actions runs by actions/cache.
"""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

STATE_FILE = Path("state/state.json")
SEEN_KEEP_DAYS = 30
OVERLAP = timedelta(hours=1)  # re-query a little before the cursor; duplicates are dropped by ID


def load_state(path: Path = STATE_FILE) -> dict:
    if path.exists():
        return json.loads(path.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict, path: Path = STATE_FILE) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(state, indent=2), encoding="utf-8")


def prune_seen(seen: dict[str, str], now: datetime) -> dict[str, str]:
    """Drop IDs first seen more than SEEN_KEEP_DAYS ago."""
    cutoff = now - timedelta(days=SEEN_KEEP_DAYS)
    kept: dict[str, str] = {}
    for rid, ts in seen.items():
        try:
            t = datetime.fromisoformat(ts)
        except ValueError:
            continue
        if t.tzinfo is None:
            t = t.replace(tzinfo=timezone.utc)
        if t >= cutoff:
            kept[rid] = ts
    return kept
