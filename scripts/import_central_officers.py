"""Rebuild central positions and tenures for registered officer IDs."""

from __future__ import annotations

import json
import sys
from pathlib import Path

if __package__:
    from .atomic_json import write_json_atomic
    from .provincial_seed import provincial_registry
else:
    from atomic_json import write_json_atomic
    from provincial_seed import provincial_registry

ROOT = Path(__file__).resolve().parent.parent
DATASET = ROOT / "backend" / "app" / "data" / "dataset.json"
CENTRAL = ROOT / "backend" / "app" / "data" / "central.json"
sys.path.insert(0, str(ROOT / "backend"))
from app.temporal.model import migrate, overlap, validate


def canonical_title(institution: dict, title: str) -> str:
    inst_id = institution["id"]
    name = institution["name"]
    if name.endswith(title):
        return name
    if title.startswith(name):
        return title
    if inst_id in {"party:politburo_standing", "party:politburo"}:
        return f"中央{title}"
    if inst_id == "party:secretariat":
        if title == "书记处书记":
            return "中央书记处书记"
        return f"中央书记处{title}" if not title.startswith("中央") else title
    if inst_id == "party:discipline":
        return f"中央纪委{title}" if not title.startswith("中央") else title
    if inst_id == "government:state_council":
        return f"国务院{title}" if not title.startswith("国务院") else title
    if inst_id == "government:vice_premiers":
        return "国务院副总理"
    if inst_id == "government:state_councillors":
        return "国务委员"
    if inst_id == "government:secretary":
        return "国务院秘书长"
    if inst_id == "government:state_office":
        return "国务院秘书长" if title == "秘书长" else f"国务院办公厅{title}"
    if inst_id == "cppcc:standing_committee":
        return "全国政协主席" if title == "主席" else f"{name}{title}"
    if inst_id == "cppcc:chair_meeting":
        return {
            # 主席会议成员是依章程产生的会议成员身份，不是另设一个
            # “主席会议主席”职位；与常委会/副主席办公室的岗位标题分开，
            # 避免把同一办公室误计为两个可独立统计的岗位。
            "主席": "全国政协主席会议成员（主席）",
            "副主席": "全国政协主席会议成员（副主席）",
            "副主席兼秘书长": "全国政协主席会议成员（副主席兼秘书长）",
            "秘书长": "全国政协主席会议成员（秘书长）",
        }.get(title, f"{name}{title}")
    if inst_id == "cppcc:vice_chairs" and title == "副主席兼秘书长":
        return "全国政协副主席兼秘书长"
    if inst_id == "cppcc:secretary_meeting":
        return "全国政协秘书长会议成员（秘书长）"
    if inst_id == "cppcc:temporary_presidium_executive":
        return "全国政协十四届一次会议主席团常务主席"
    if inst_id == "cppcc:temporary_secretariat":
        return "全国政协十四届一次会议秘书长"
    if inst_id == "cppcc:temporary_proposal_review":
        return "全国政协十四届一次会议提案审查委员会主任"
    if inst_id == "party:central_committee":
        return title
    return f"{name}{title}"


# Keep existing IDs across the first correction of provisional appointment dates.
CORRECTED_STARTS = {
    (182, 47, "2020-04-29"): "2022-10-23",
    (185, 374, "2022-06-24"): "2022-10-23",
    (193, 196, "2020-08-11"): "2022-10-23",
    (193, 377, "2023-12-29"): "2023-03-12",
    (194, 514, "2018-03-19"): "2022-10-23",
    (194, 378, "2024-06-28"): "2023-03-12",
    (175, 366, "2021-08-20"): "2022-10-23",
    (176, 512, "2018-03-19"): "2022-10-23",
    (176, 367, "2023-10-24"): "2023-03-12",
    (177, 368, "2022-09-02"): "2022-10-23",
    (178, 369, "2022-06-24"): "2022-10-23",
    (184, 373, "2022-12-30"): "2022-10-23",
    (199, 382, "2020-06-30"): "2022-10-23",
    (174, 221, "2018-03-19"): "2022-10-23",
    (179, 342, "2022-06-24"): "2022-10-23",
    (180, 370, "2022-10-30"): "2022-10-23",
    (181, 30, "2022-02-28"): "2022-10-23",
    (181, 371, "2023-12-29"): "2023-03-12",
    (183, 513, "2018-03-19"): "2022-10-23",
    (183, 33, "2023-10-24"): "2023-03-12",
    (188, 376, "2022-06-24"): "2022-10-23",
    (190, 99, "2021-02-28"): "2022-10-23",
    (191, 202, "2020-12-26"): "2022-10-23",
    (191, 57, "2024-09-13"): "2023-03-12",
    (192, 62, "2020-12-26"): "2022-10-23",
    (196, 379, "2022-06-24"): "2022-07-01",
    (197, 599, "2021-04-29"): "2021-01-01",
    (197, 380, "2022-09-02"): "2022-08-01",
    (173, 511, "2018-03-19"): "2022-10-23",
    (198, 515, "2018-03-19"): "2022-10-23",
    (198, 381, "2023-07-25"): "2023-03-12",
    (167, 67, "2023-03-11"): "2023-03-12",
    # 2026-12-25 质量中心 priority 1：按公开任免决定校正的起任日期。
    # 键为校正后的起任日，值为原数据起任日，用于沿用已发布 tenure_id。
    (203, 385, "2023-05-19"): "2023-03-12",
    (258, 436, "2024-04-19"): "2022-10-23",
    (259, 292, "2024-04-19"): "2024-04-01",
    (301, 455, "2023-07-07"): "2023-03-12",
    (356, 490, "2023-07-28"): "2022-10-23",
    (351, 486, "2024-02-01"): "2022-10-23",
    (352, 487, "2021-05-12"): "2022-10-23",
    (354, 489, "2023-08-30"): "2022-10-23",
    (355, 499, "2024-12-13"): "2022-10-23",
    (357, 500, "2025-01-10"): "2022-10-23",
    (360, 502, "2025-02-10"): "2022-10-23",
    (361, 503, "2025-08-29"): "2022-10-23",
    (365, 495, "2023-07-23"): "2022-10-23",
    (366, 504, "2024-09-27"): "2022-10-23",
    (368, 505, "2024-03-27"): "2022-10-23",
    (369, 497, "2023-12-08"): "2022-10-23",
    (371, 613, "2023-01-14"): "2023-02-01",
    (371, 506, "2025-05-30"): "2022-10-23",
    (373, 508, "2023-07-18"): "2022-10-23",
}

# 角色调整需换岗位时，沿用已发布 tenure_id，不删除或重编号。
POSITION_MOVES = {
    (349, "central:party:state_org:seat:8f6a7c168d8d", "2023-04-04"): (349, 158, "2022-10-23"),
}


def reviewed_tenure_keys(prior, corrections):
    """Keep published tenure IDs across a reviewed owner or start correction."""
    for tid, (position, before, start, after, corrected) in corrections.items():
        old = (before, position, start)
        new = (after, position, corrected)
        if prior.get(new) == int(tid) and old not in prior:
            continue
        if prior.get(old) != int(tid) or new in prior:
            raise ValueError(f"Unexpected owner or start for tenure {tid}")
        prior[new] = prior.pop(old)


def correct_beijing_congress(data):
    positions = {p["id"]: p["position_uid"] for p in data["positions"]}
    rows = {t["id"]: t for t in data["tenures"]}
    if positions[88] != "110000:congress_chair":
        raise ValueError("Unexpected Beijing congress position")
    for tid, old, new, source in (
        (25, (292, "2017-01-01", "2022-12-31"), (967, "2017-01-20", "2023-01-18"), 1372),
        (26, (246, "2023-01-01", None), (246, "2023-01-19", None), 1373),
    ):
        row = rows[tid]
        current = (row["officer_id"], row["start_date"], row["end_date"])
        if row["position_id"] != 88:
            raise ValueError(f"Unexpected position for tenure {tid}")
        if current[:2] == new[:2] and row["source_id"] == source:
            continue
        if current != old or row["source_id"] != 1:
            raise ValueError(f"Review Beijing congress tenure {tid}")
        row.update(officer_id=new[0], start_date=new[1], end_date=new[2],
                   source_id=source, previous_source_id=1, verified=True,
                   notes="北京市人民代表大会选举记录")
        if tid == 25:
            row.update(end_precision="day", end_source_id=1373)


def main() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    central = json.loads(CENTRAL.read_text(encoding="utf-8"))
    officers = data["officers"]
    positions = data["positions"]
    tenures = data["tenures"]
    prior_positions = {p["seat_key"]: p["id"] for p in positions}
    provisional_ids = {t['id'] for t in tenures if t.get('previous_source_id', t['source_id']) == 1}
    prior_tenures = {(t["officer_id"], t["position_id"], t["start_date"]): t["id"] for t in tenures}
    reviewed_tenure_keys(prior_tenures, central["reviewed_tenures"])
    next_position_id = max(prior_positions.values(), default=0) + 1
    next_tenure_id = max(prior_tenures.values(), default=0) + 1

    # Rebuild all central positions/tenures from the canonical central snapshot.
    central_position_ids = {
        position["id"] for position in positions
        if str(position.get("seat_key", "")).startswith("central:")
        or position.get("team_group") == "central"
    }
    positions = [position for position in positions if position["id"] not in central_position_ids]
    tenures = [tenure for tenure in tenures if tenure["position_id"] not in central_position_ids]
    data["positions"] = positions
    data["tenures"] = tenures

    by_id = {officer["id"]: officer for officer in officers}
    for key, correction in central["officer_corrections"].items():
        row = by_id[int(key)]
        if any(row[k] != correction[k] for k in ("slug", "name")):
            raise ValueError(f"Conflicting profile correction for {key}")
        row.update(correction)
    for item in central["additional_officers"]:
        if item["id"] in by_id:
            if any(by_id[item["id"]].get(k) != item.get(k)
                   for k in ("slug", "name", "birth_year")):
                raise ValueError(f"Officer ID collision: {item['id']}")
            continue
        if any(p["slug"] == item["slug"] for p in officers):
            raise ValueError(f"Officer slug collision: {item['slug']}")
        officers.append(item)
        by_id[item["id"]] = item
    correct_beijing_congress(data)
    for section in ("memberships", "party_roles"):
        for key in central[section]:
            if not key.isdecimal() or key != str(int(key)) or int(key) not in by_id:
                raise ValueError(f"Unresolved {section} officer_id: {key!r}")
    positions_by_key = {position["seat_key"]: position for position in positions}
    tenure_keys = {
        (t["officer_id"], t["position_id"], t.get("start_date"))
        for t in tenures
    }

    added_positions = 0
    added_tenures = 0

    for institution in central["institutions"]:
        if institution.get("institution_type", "").endswith("group"):
            continue
        for leader in institution.get("leaders", []):
            officer = by_id.get(leader.get("officer_id"))
            if officer is None or officer["name"] != leader["name"]:
                raise ValueError(f"Stale or unknown officer_id: {leader.get('officer_id')!r}. Rebuild central.json.")

            seat_key = f"central:{leader.get('seat_id') or institution['id'] + ':' + leader.get('seat_type', 'principal')}"
            full_title = canonical_title(institution, leader["title"])
            position = positions_by_key.get(seat_key)
            if not position:
                position = {
                    "id": prior_positions.get(seat_key, next_position_id),
                    "region_code": None,
                    "organization_id": institution["id"],
                    "code": leader.get("seat_id") or seat_key,
                    "category": "other",
                    "seat_key": seat_key,
                    "position_uid": seat_key,
                    "title": full_title,
                    "full_title": full_title,
                    "rank": 1,
                    "rank_level": institution.get("institution_rank") or "ministerial",
                    "team_group": "central_principal",
                    "is_singular": not leader["is_plural"],
                    "is_leader": True,
                    "org_name": institution["name"],
                }
                next_position_id += 1
                positions.append(position)
                positions_by_key[seat_key] = position
                added_positions += 1
            else:
                position["title"] = full_title
                position["full_title"] = full_title
                # 机构调整/负责人岗位改隶时，沿用已发布的 position_uid，
                # 但归属机构要跟随当前建制。委员长岗位即由全国人大改隶常委会。
                position["organization_id"] = institution["id"]
                position["org_name"] = institution["name"]

            position["is_singular"] = not leader["is_plural"]
            key = (officer["id"], position["id"], leader.get("start_date"))
            if key in tenure_keys:
                continue
            source = leader.get("source_id", 1)
            prior_day = CORRECTED_STARTS.get((key[1], key[0], key[2]))
            if source == 109:
                prior_day = "2013-03-15"
            old_id = prior_tenures.get(key) or prior_tenures.get((key[0], key[1], prior_day))
            if old_id is None:
                moved = POSITION_MOVES.get((officer["id"], seat_key, leader.get("start_date")))
                if moved:
                    old_id = prior_tenures.get(moved)
            tenures.append({
                "officer_id": officer["id"],
                "position_id": position["id"],
                "region_code": None,
                "category": "other",
                "title": leader.get("historical_title") or full_title,
                "start_date": leader["start_date"],
                "end_date": leader.get("end_date"),
                "start_precision": "day",
                "end_precision": "day" if leader.get("end_date") else None,
                "is_acting": False,
                "is_concurrent": leader.get("is_concurrent", False),
                "is_plural": leader["is_plural"],
                "rank_level": institution.get("institution_rank") or "ministerial",
                "end_reason": None,
                "end_reason_detail": None,
                "appointment_basis": None,
                "verified": leader.get("verified", source != 1),
                "source_id": source,
                **({"end_source_id": leader["end_source_id"]} if leader.get("end_source_id") else {}),
                **({"source_locator": leader["locator"]} if leader.get("locator") else {}),
                **({"end_source_locator": leader["end_locator"]} if leader.get("end_locator") else {}),
                **({"previous_source_id": 1} if old_id in provisional_ids and source != 1 else {}),
                "notes": "中央机构试点导入" if source == 1 else "按公开任命决定记录",
                "id": old_id or next_tenure_id,
            })
            next_tenure_id += 1
            tenure_keys.add(key)
            added_tenures += 1

    actual = {t["id"]: (t["position_id"], t["officer_id"], t["start_date"]) for t in tenures}
    for tid, (position, _, _, owner, start) in central["reviewed_tenures"].items():
        if actual.get(int(tid)) != (position, owner, start):
            raise ValueError(f"Missing corrected tenure {tid}")

    # Keep pre-pilot behavior outside the window. Within the pilot only
    # explicitly registered display aliases may share an appointment.
    position_by_id = {position["id"]: position for position in positions}
    unique_tenures = []
    seen_roles: set[tuple[int, str, str, str | None]] = set()
    for tenure in tenures:
        position = position_by_id.get(tenure["position_id"], {})
        role = position.get("title", "")
        if overlap(tenure):
            seat = position.get("code", position["position_uid"])
            role = central["term20_seat_aliases"].get(seat, seat)
        key = (
            tenure["officer_id"],
            role,
            tenure["start_date"],
            tenure.get("end_date"),
        )
        if key in seen_roles:
            continue
        seen_roles.add(key)
        unique_tenures.append(tenure)
    tenures = unique_tenures

    used_position_ids = {tenure["position_id"] for tenure in tenures}
    positions = [
        position for position in positions
        if position["id"] in used_position_ids
        or not str(position.get("seat_key", "")).startswith("central:")
    ]
    data["positions"] = positions
    data["tenures"] = tenures

    identities = [
        item for item in data.get("identities", [])
        if item.get("source") not in {"central_import", "central_import_implied"}
    ]
    identity_keys = {
        (item["person_id"], item["term"], item["role"], item.get("start_date"))
        for item in identities
    }
    next_identity_id = max((item["id"] for item in identities), default=0) + 1
    for institution in central["institutions"]:
        identity_institution = {
            "party:politburo_standing": "politburo_standing",
            "party:politburo": "politburo_member",
            "party:secretariat": "secretariat_member",
            "party:discipline": "discipline_secretary",
        }.get(institution["id"])
        if not identity_institution:
            continue
        for leader in institution.get("leaders", []):
            if identity_institution == "discipline_secretary":
                officer_id = leader.get("officer_id")
                start = leader.get("start_date") or ""
                term = 17 if start < "2012-11-15" else (
                    18 if start < "2017-10-25" else (19 if start < "2022-10-23" else 20)
                )
                term_label = {17: "十七届", 18: "十八届", 19: "十九届", 20: "二十届"}.get(term, f"{term}届")
                key = (officer_id, term, "discipline_secretary", start)
                if officer_id and key not in identity_keys:
                    identities.append({
                        "id": next_identity_id,
                        "person_id": officer_id,
                        "term": term,
                        "term_label": term_label,
                        "role": "discipline_secretary",
                        "label": f"{term_label}中央纪委书记",
                        "start_date": start,
                        "end_date": leader.get("end_date"),
                        "source": "central_import",
                        "source_id": 1,
                    })
                    identity_keys.add(key)
                    next_identity_id += 1
                continue
            for role in leader.get("party_roles", []):
                if role.get("role") != identity_institution:
                    continue
                key = (
                    leader.get("officer_id"), role.get("term"), role.get("role"),
                    leader.get("start_date"),
                )
                if not key[0] or key in identity_keys:
                    continue
                identities.append({
                    "id": next_identity_id,
                    "person_id": key[0],
                    "term": role.get("term"),
                    "term_label": role.get("term_label"),
                    "role": role.get("role"),
                    "label": role.get("label"),
                    "start_date": leader.get("start_date"),
                    "end_date": leader.get("end_date"),
                    "source": "central_import",
                    "source_id": 1,
                })
                identity_keys.add(key)
                next_identity_id += 1
    implied_keys = set(identity_keys)
    for item in list(identities):
        if item.get("role") != "politburo_standing":
            continue
        key = (item["person_id"], item["term"], "politburo_member", item.get("start_date"))
        if key in implied_keys:
            continue
        identities.append({
            "id": next_identity_id,
            "person_id": item["person_id"],
            "term": item["term"],
            "term_label": item.get("term_label"),
            "role": "politburo_member",
            "label": f"{item.get('term_label') or ''}中央政治局委员",
            "start_date": item.get("start_date"),
            "end_date": item.get("end_date"),
            "source": "central_import_implied",
            "source_id": 1,
        })
        implied_keys.add(key)
        next_identity_id += 1
    consolidated: dict[tuple[int, int, str], dict] = {}
    for item in identities:
        key = (item["person_id"], item["term"], item["role"])
        previous = consolidated.get(key)
        if previous is None:
            consolidated[key] = item
            continue
        previous["start_date"] = min(previous["start_date"], item["start_date"])
        if previous.get("end_date") is None or item.get("end_date") is None:
            previous["end_date"] = None
        else:
            previous["end_date"] = max(previous["end_date"], item["end_date"])
    identities = list(consolidated.values())
    data["identities"] = identities
    data["organizations"] = central["institutions"]
    # The supplemental registry is generated from the seed, including during rollback.
    sources = {source["id"]: source for source in data["sources"] if "term20_registry_id" not in source}
    for source in central["committee_sources"] + central["appointment_sources"] + central["term20_sources"]:
        existing = sources.get(source["id"])
        if existing and existing.get("url") != source["url"]:
            raise ValueError(f"Source ID already assigned: {source['id']}")
        sources[source["id"]] = source
    data["sources"] = list(sources.values())
    data["central_memberships"] = central.get("memberships", {})
    data["central_unlinked_roster"] = central["unlinked_roster"]
    data["central_party_roles"] = central.get("party_roles", {})
    data["central_terms"] = central.get("terms", [])
    data["central_term_composition"] = central.get("term_composition", {})

    data["central_overview"] = {
        "teams": {
            key: {field: team[field] for field in ("label", "short", "color")}
            for key, team in central["teams"].items()
        },
        "coverage_start": central["coverage_start"],
        "team_coverage": central["team_coverage"],
        "team_notes": central.get("team_notes", {}),
    }
    for section in data["meta"]["counts"]:
        if isinstance(data.get(section), list):
            data["meta"]["counts"][section] = len(data[section])
    provinces, links = provincial_registry(data)
    data["organizations"].extend(provinces)
    migrate(data, central["term20_facts"], links)
    # Keep explicit display-equivalence seats as views of the one canonical
    # appointment.  These are not additional tenures and never count twice.
    by_code = {position.get("code"): position for position in positions if position.get("code")}
    aliases = []
    for alias_seat, canonical_seat in central.get("term20_seat_aliases", {}).items():
        canonical = by_code.get(canonical_seat)
        alias_org = next(
            (org["id"] for org in data["organizations"]
             if any(leader.get("seat_id") == alias_seat for leader in org.get("leaders", []))),
            None,
        )
        if canonical and alias_org:
            aliases.append({
                "organization_id": alias_org,
                "seat_id": alias_seat,
                "position_id": canonical["id"],
                "equivalent_seat_id": canonical_seat,
                "policy": "same_raw_appointment_not_duplicate_tenure",
            })
    data["position_view_aliases"] = aliases
    data["temporal"]["position_view_aliases"] = aliases
    validate(data, json.loads(DATASET.with_name("vocabulary.json").read_bytes())["ranks"])
    write_json_atomic(DATASET, data)
    print(
        f"officers {len(officers)}, "
        f"positions rebuilt {added_positions} (total {len(positions)}), "
        f"tenures rebuilt {added_tenures} (total {len(tenures)})"
    )


if __name__ == "__main__":
    main()
