from __future__ import annotations

import json
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "backend" / "app" / "data" / "central.json"

data = json.loads(DATA.read_text(encoding="utf-8"))
institutions = data["institutions"]
ids = {item["id"] for item in institutions}
problems: list[str] = []

for item in institutions:
    if item.get("parent_id") and item["parent_id"] not in ids:
        problems.append(f"missing parent: {item['id']} -> {item['parent_id']}")
    if item.get("valid_from") and item.get("valid_to") and item["valid_from"] > item["valid_to"]:
        problems.append(f"invalid lifecycle: {item['id']}")

for item in institutions:
    seen: dict[tuple[int, str], tuple[date, date | None]] = {}
    seat_ids: set[str] = set()
    for leader in item.get("leaders", []):
        start = date.fromisoformat(leader["start_date"])
        end = date.fromisoformat(leader["end_date"]) if leader.get("end_date") else None
        if end and end < start:
            problems.append(f"invalid tenure: {item['id']} {leader['name']} {leader['title']}")
        if not leader.get("seat_id"):
            problems.append(f"missing seat_id: {item['id']} {leader['name']} {leader['title']}")
        elif leader["seat_id"] in seat_ids:
            pass
        else:
            seat_ids.add(leader["seat_id"])
        key = (leader["officer_id"], leader.get("seat_id"))
        if key in seen:
            previous = seen[key]
            if previous[1] is None or start <= previous[1]:
                problems.append(f"overlapping tenure: {item['id']} {leader['name']} {leader['title']}")
        seen[key] = (start, end)

by_team = defaultdict(int)
for item in institutions:
    if item["institution_type"] != "group" and not item["institution_type"].endswith("_group"):
        by_team[item["team"]] += 1

# 第十四届全国政协：固定口径与分类校验（详见 docs/reference/第十四届全国政协组织建制.md）。
cppcc = [item for item in institutions if item["team"] == "cppcc"]
cppcc_real = [
    item for item in cppcc
    if item["institution_type"] != "group" and not item["institution_type"].endswith("_group")
]
cppcc_counts = data.get("team_notes", {}).get("cppcc", {}).get("counts", {})
expected_cppcc = {
    "leadership": 2,
    "deliberative": 1,
    "committees": 10,
    "general_office": 1,
    "public_institutions": 9,
    "enterprises": 1,
    "standing_total": 24,
    "budget_other_groups": 3,
    "nodes_total": 31,
    "groups_total": 2,
    "hidden_nodes": 38,
    "hidden_group_nodes": 2,
}
cppcc_full_counts = data.get("team_notes", {}).get("cppcc", {}).get("full_counts", {})
expected_cppcc_full = {
    "leadership": 2,
    "deliberative": 3,
    "committees": 10,
    "general_office": 1,
    "office_internal": 19,
    "office_general": 7,
    "office_committee_offices": 10,
    "office_party_service": 2,
    "public_institutions": 9,
    "enterprises": 1,
    "standing_total": 45,
    "budget_other_groups": 3,
    "party_organizations": 13,
    "temporary": 4,
    "nodes_total": 69,
    "party_organizations_with_office_committee": 14,
}
for key, expected in expected_cppcc.items():
    if cppcc_counts.get(key) != expected:
        problems.append(f"cppcc count {key}: {cppcc_counts.get(key)} != {expected}")
for key, expected in expected_cppcc_full.items():
    if cppcc_full_counts.get(key) != expected:
        problems.append(f"cppcc full count {key}: {cppcc_full_counts.get(key)} != {expected}")
visible_cppcc_real = [item for item in cppcc_real if not item.get("hidden")]
actual_standing = sum(1 for item in visible_cppcc_real if item.get("counted") is True)
if actual_standing != expected_cppcc["standing_total"]:
    problems.append(f"cppcc visible counted nodes: {actual_standing} != {expected_cppcc['standing_total']}")
if len(visible_cppcc_real) != expected_cppcc["nodes_total"]:
    problems.append(f"cppcc visible nodes: {len(visible_cppcc_real)} != {expected_cppcc['nodes_total']}")
if data.get("teams", {}).get("cppcc", {}).get("count") != expected_cppcc["standing_total"]:
    problems.append("cppcc team count does not use the visible standing count")
hidden_real = sum(1 for item in cppcc_real if item.get("hidden"))
hidden_groups = sum(1 for item in cppcc if item.get("institution_type") == "group" and item.get("hidden"))
if hidden_real != expected_cppcc["hidden_nodes"] or hidden_groups != expected_cppcc["hidden_group_nodes"]:
    problems.append(f"cppcc hidden nodes: {hidden_real} / groups {hidden_groups}")
committees = [item for item in cppcc if item["institution_type"] == "cppcc_committee"]
if len(committees) != 10:
    problems.append(f"cppcc committees: {len(committees)} != 10")
for item in committees:
    if item.get("parent_id") != "cppcc:committees" or item.get("group_type") != "cppcc_committee":
        problems.append(f"cppcc committee placement: {item['id']}")
    if any(leader.get("title") != "主任" for leader in item.get("leaders", [])):
        problems.append(f"cppcc committee chair title: {item['id']}")
office_children = [item for item in cppcc if item.get("parent_id") == "cppcc:general_office"]
if len(office_children) != 19:
    problems.append(f"cppcc general office children: {len(office_children)} != 19")
for group, expected in (
    ("cppcc_office_general", 7),
    ("cppcc_office_committee_service", 10),
    ("cppcc_office_party_service", 2),
):
    actual = sum(1 for item in office_children if item.get("group_type") == group)
    if actual != expected:
        problems.append(f"cppcc office group {group}: {actual} != {expected}")
for item in cppcc_real:
    if not item.get("source_ids"):
        problems.append(f"cppcc missing source_ids: {item['id']}")
    if any(word in item["name"] for word in ("界别", "民主党派", "工商联", "纪检监察组")):
        problems.append(f"cppcc non-subordinate node in tree: {item['id']}")

print("nodes", len(institutions), "real", dict(by_team))
print("problems", len(problems))
for problem in problems[:30]:
    print(" -", problem)
sys.exit(1 if problems else 0)
