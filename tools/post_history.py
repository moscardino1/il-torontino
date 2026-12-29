"""Post history: the record that stops a reel from being published twice.

data/post_history.json is committed to the repo, so the next run can see what
already went out even though the artifact is gone after seven days.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HISTORY = ROOT / 'data' / 'post_history.json'


def load() -> list[dict]:
    if not HISTORY.is_file():
        return []
    return json.loads(HISTORY.read_text(encoding='utf-8'))


def find_by_hash(reel_sha256: str) -> dict | None:
    for entry in load():
        if entry.get('reel_sha256') == reel_sha256:
            return entry
    return None


def record(entry: dict) -> dict:
    """Append one published post and write the file back, newest last."""
    history = load()
    entry = {'published_at': datetime.now(timezone.utc).isoformat(timespec='seconds'), **entry}
    history.append(entry)
    HISTORY.parent.mkdir(parents=True, exist_ok=True)
    HISTORY.write_text(json.dumps(history, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')
    return entry
