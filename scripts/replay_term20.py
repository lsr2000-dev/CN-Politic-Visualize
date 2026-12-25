"""Read-only replay of a trusted local term-20 JSON snapshot, never served by the API."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.temporal.membership import END, TERM_COVERAGE_START, TERM_ID
from app.temporal.model import SCOPE
from app.temporal.query import TemporalIndex
from app.temporal.time_rules import iso


def replay(path, version, topic, day, key=None, known_at=None):
    data = json.loads(path.read_bytes())
    if any(data.get("temporal", {}).get(k) != v for k, v in SCOPE.items()):
        raise ValueError("unsupported term or schema")
    if not TERM_COVERAGE_START <= iso(day) <= END:
        raise ValueError("outside term coverage")
    snapshot = TemporalIndex(data)
    if snapshot.version != version:
        raise ValueError("dataset_version_mismatch")
    index = snapshot.at_publication(known_at)
    if topic == "committee":
        term_id = key or TERM_ID
        if term_id not in snapshot.committees:
            raise ValueError("unknown committee term")
        term = snapshot.committees[term_id]
        if not term["start_date"] <= iso(day) <= (term.get("end_date") or END):
            raise ValueError("outside term coverage")
        return index.committee(day, term_id)
    if not key:
        raise ValueError("entity ID required")
    if topic == "officer":
        return index.officer(int(key), day)
    if topic in {"tenure-evidence", "mandate-evidence"}:
        subject = topic.split("-")[0]
        return index.evidence(subject, int(key) if subject == "tenure" else key, day)
    return {"position": index.position, "organization": index.organization,
            "relations": index.relations}[topic](key, day)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("topic", choices=["officer", "position", "organization", "relations", "committee",
                                           "tenure-evidence", "mandate-evidence"])
    parser.add_argument("key", nargs="?")
    parser.add_argument("--as-of", required=True)
    parser.add_argument("--known-at")
    parser.add_argument("--dataset-version", required=True)
    args = parser.parse_args()
    try:
        result = replay(args.snapshot, args.dataset_version, args.topic, args.as_of, args.key, args.known_at)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    except (OSError, KeyError, ValueError, TypeError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
