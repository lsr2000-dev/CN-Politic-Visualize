from __future__ import annotations

import json
import sys
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

from validate_profiles import validate_profiles

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "backend" / "app" / "data" / "dataset.json"

data = json.loads(DATASET.read_text(encoding="utf-8"))
validate_profiles(data)
officers = {item["id"]: item for item in data["officers"]}
positions = {item["id"]: item for item in data["positions"]}
source_ids = {item["id"] for item in data.get("sources", [])}
position_uids = {item.get("position_uid") for item in positions.values()}
problems: list[str] = []
sources = {s["id"]: s for s in data["sources"]}
official = {sid for sid, s in sources.items() if s.get("source_type") in ("official", "official_media")
            and s.get("confidence") == "verified" and (s.get("url") or "").startswith("https://")}
if len({t["id"] for t in data["tenures"]}) != len(data["tenures"]):
    problems.append("duplicate tenure id")
for officer in officers.values():
    for key in ("profile_source_id", "native_place_source_id", "birth_year_source_id"):
        if key in officer and officer[key] not in sources:
            problems.append(f"orphan {key}: {officer['id']}")

uids = [item.get("position_uid") for item in positions.values()]
if any(not uid for uid in uids):
    problems.append("position without position_uid")
if len(uids) != len(set(uids)):
    problems.append("duplicate position_uid")

seen: dict[tuple[int, str], list[tuple[date, date | None]]] = defaultdict(list)
for item in data["tenures"]:
    if item["officer_id"] not in officers:
        problems.append(f"orphan officer: {item['id']}")
    if item.get("source_id") not in source_ids:
        problems.append(f"orphan source: {item['id']}")
    if item.get("verified") and item.get("source_id") not in official:
        problems.append(f"unverified appointment source: {item['id']}")
    source = sources.get(item.get("source_id"), {})
    if source.get("event_date") and source["event_date"] != item["start_date"]:
        problems.append(f"appointment date mismatch: {item['id']}")
    if "previous_source_id" in item and item["previous_source_id"] not in sources:
        problems.append(f"orphan previous source: {item['id']}")
    if "end_source_id" in item:
        sid = item["end_source_id"]
        change = sources.get(sid, {}).get("event_date")
        if sid not in official or not item.get("end_date"):
            problems.append(f"invalid end source: {item['id']}")
        elif change and (date.fromisoformat(change) - date.fromisoformat(item["end_date"])).days != 1:
            problems.append(f"end boundary mismatch: {item['id']}")
    position = positions.get(item["position_id"])
    if position is None:
        problems.append(f"orphan position: {item['id']}")
        continue
    start = date.fromisoformat(item["start_date"])
    end = date.fromisoformat(item["end_date"]) if item.get("end_date") else None
    if end and end < start:
        problems.append(f"invalid tenure: {item['id']}")
    seen[(item["officer_id"], position["position_uid"])].append((start, end))

for key, spans in seen.items():
    spans.sort(key=lambda span: span[0])
    for previous, current in zip(spans, spans[1:]):
        if previous[1] is None or current[0] <= previous[1]:
            problems.append(f"overlap: {key[0]} {key[1]}")

for item in data.get("position_equivalences", []):
    if item.get("position_uid") not in position_uids or item.get("equivalent_uid") not in position_uids:
        problems.append(f"bad position equivalence: {item}")

by_title: dict[tuple[int, str], list[tuple[str, str | None, str]]] = defaultdict(list)
for item in data["tenures"]:
    position = positions[item["position_id"]]
    by_title[(item["officer_id"], position["title"])].append(
        (item["start_date"], item.get("end_date"), position["position_uid"])
    )
for key, spans in by_title.items():
    spans.sort()
    for previous, current in zip(spans, spans[1:]):
        if previous[1] is None or current[0] <= previous[1]:
            if previous[2] != current[2]:
                problems.append(f"semantic overlap: {key[0]} {key[1]}")

print("officers", len(officers), "positions", len(positions), "tenures", len(data["tenures"]))
print("problems", len(problems))
for problem in problems[:30]:
    print(" -", problem)
sys.exit(1 if problems else 0)
