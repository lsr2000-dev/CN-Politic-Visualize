"""Two-point diff across provincial teams, committee roster, organizations and tenures."""
from collections import Counter
from datetime import date

from ..temporal.membership import END, TERM_COVERAGE_START
from .committee_evolution import committee_evolution

TEAMS = ("party", "congress", "government", "cppcc")


def _member_summary(member):
    return {
        "officer_id": member["officer"]["id"],
        "name": member["officer"]["name"],
        "title": member.get("title"),
        "position_uid": member.get("position_uid"),
        "tenure_id": member.get("tenure_id"),
        "is_acting": bool(member.get("is_acting")),
        "is_concurrent": bool(member.get("is_concurrent")),
    }


def _team_signature(members):
    return sorted((m.get("position_uid") or m.get("seat_key"), m["officer"]["id"])
                  for m in members)


def _region_diff(query, before, after):
    before_snapshot, _ = query.snapshot(date.fromisoformat(before))
    after_snapshot, _ = query.snapshot(date.fromisoformat(after))
    before_regions = {r["region_code"]: r for r in before_snapshot["regions"]}
    after_regions = {r["region_code"]: r for r in after_snapshot["regions"]}
    changes = []
    for code in sorted(before_regions.keys() | after_regions.keys()):
        old_region = before_regions.get(code) or {}
        new_region = after_regions.get(code) or {}
        region_name = new_region.get("region_name") or old_region.get("region_name") or code
        short_name = new_region.get("short_name") or old_region.get("short_name") or region_name
        for team in TEAMS:
            old_team = old_region.get("teams", {}).get(team) or {}
            new_team = new_region.get("teams", {}).get(team) or {}
            old_members = old_team.get("members") or []
            new_members = new_team.get("members") or []
            if _team_signature(old_members) == _team_signature(new_members):
                continue
            if not old_members:
                kind = "filled"
            elif not new_members:
                kind = "vacated"
            else:
                kind = "changed"
            changes.append({
                "region_code": code,
                "region_name": region_name,
                "short_name": short_name,
                "team": team,
                "label": new_team.get("label") or old_team.get("label") or team,
                "kind": kind,
                "before": [_member_summary(m) for m in old_members],
                "after": [_member_summary(m) for m in new_members],
                "verified": bool(old_members and new_members and
                                 all(m.get("verified") for m in (*old_members, *new_members))),
            })
    by_team = Counter(row["team"] for row in changes)
    return {
        "changes": changes,
        "summary": {
            "changed_regions": len({row["region_code"] for row in changes}),
            "changed_teams": len(changes),
            "by_team": {team: by_team.get(team, 0) for team in TEAMS},
        },
    }


def _committee_diff(index, before, after):
    old_view = committee_evolution(index, before)
    new_view = committee_evolution(index, after)
    events = []
    for row in new_view["mandates"]:
        for event in row["history"]:
            if event["kind"] == "elect" or not (before < event["date"] <= after):
                continue
            events.append({
                "mandate_id": row["mandate_id"],
                "officer_id": row.get("officer_id"),
                "name": row.get("name"),
                "kind": event["kind"],
                "date": event["date"],
                "before": event.get("before"),
                "after": event.get("after"),
                "reason": event.get("reason"),
                "refs": event.get("refs") or [],
                "verified": bool(event.get("refs")),
            })
    events.sort(key=lambda item: (item["date"], item["mandate_id"], item["kind"]))
    by_kind = Counter(event["kind"] for event in events)
    return {
        "groups_before": old_view["groups"],
        "groups_after": new_view["groups"],
        "events": events,
        "summary": {
            "events": len(events),
            "by_kind": dict(sorted(by_kind.items())),
            "pending": sum(1 for event in events if not event["verified"]),
        },
    }


def _organization_diff(index, before, after):
    changes = []
    for change in index.model.get("organization_changes", []):
        if before < change["effective_on"] <= after:
            org = index.orgs.get(change["organization_id"], {})
            changes.append({
                "id": change["id"],
                "organization_id": change["organization_id"],
                "organization_name": org.get("name") or change["organization_id"],
                "kind": change.get("kind", "revision"),
                "effective_on": change["effective_on"],
                "fields": change.get("fields", {}),
                "source_id": change.get("source_id"),
                "verified": bool(change.get("verified")),
            })
    for change in index.model.get("position_changes", []):
        if before < change["effective_on"] <= after:
            changes.append({
                "id": change["id"],
                "position_id": change["position_id"],
                "kind": change.get("kind", "revision"),
                "effective_on": change["effective_on"],
                "fields": change.get("fields", {}),
                "source_id": change.get("source_id"),
                "verified": bool(change.get("verified")),
            })
    changes.sort(key=lambda item: (item["effective_on"], item["id"]))
    return changes


def _relation_diff(index, before, after):
    added, removed = [], []
    for edge in index.model.get("organization_relations", []):
        start, end = edge["start_date"], edge.get("end_date") or END
        old_active = start <= before <= end
        new_active = start <= after <= end
        if old_active == new_active:
            continue
        item = {
            "id": edge["id"],
            "from_org": edge["from_org"],
            "to_org": edge["to_org"],
            "from_name": index.orgs.get(edge["from_org"], {}).get("name", edge["from_org"]),
            "to_name": index.orgs.get(edge["to_org"], {}).get("name", edge["to_org"]),
            "kind": edge.get("kind"),
            "start_date": start,
            "end_date": edge.get("end_date"),
            "source_id": edge.get("source_id"),
            "verified": bool(edge.get("verified")),
        }
        (added if new_active else removed).append(item)
    return {"added": added, "removed": removed,
            "summary": {"added": len(added), "removed": len(removed)}}


def _tenure_diff(index, before, after):
    rows = []
    data = index._data
    for tenure in data["tenures"]:
        start = tenure["start_date"]
        end = tenure.get("end_date") or END
        old_active = start <= before <= end
        new_active = start <= after <= end
        if old_active == new_active:
            continue
        post = index.posts.get(tenure["position_id"], {})
        person = index.people.get(tenure["officer_id"], {})
        rows.append({
            "tenure_id": tenure["id"],
            "officer_id": tenure["officer_id"],
            "officer_name": person.get("name", "未知档案"),
            "position_uid": post.get("position_uid"),
            "title": tenure.get("title") or post.get("title"),
            "kind": "appointed" if new_active else "departed",
            "start_date": start,
            "end_date": tenure.get("end_date"),
            "end_precision": tenure.get("end_precision"),
            "verified": bool(tenure.get("verified")),
            "source_id": tenure.get("source_id"),
            "end_source_id": tenure.get("end_source_id"),
        })
    rows.sort(key=lambda item: (item["start_date"], item["tenure_id"]))
    by_kind = Counter(row["kind"] for row in rows)
    return {
        "changes": rows,
        "summary": {
            "events": len(rows),
            "by_kind": dict(sorted(by_kind.items())),
            "pending": sum(1 for row in rows if not row["verified"]),
        },
    }


def temporal_diff(index, query, before: str, after: str) -> dict:
    """Return one deterministic diff; both dates must be inside the temporal coverage."""
    if not (TERM_COVERAGE_START <= before < after <= END):
        raise ValueError("outside_temporal_coverage")
    regions = _region_diff(query, before, after)
    committee = _committee_diff(index, before, after)
    organizations = _organization_diff(index, before, after)
    relations = _relation_diff(index, before, after)
    tenures = _tenure_diff(index, before, after)
    return {
        "before": before,
        "after": after,
        "dataset_version": index.version,
        "scope": {"coverage_start": TERM_COVERAGE_START, "coverage_end": END},
        "basis": "current_dataset_two_point_diff",
        "notes": [
            "同一数据版本下两个观察日的状态差异；资料补录、字段订正与真实变化尚未按公开时间拆分。",
            "未核验或缺少依据的记录标记 pending，复核前不等同于事实变化或空缺。",
        ],
        "summary": {
            "regions": regions["summary"],
            "committee": committee["summary"],
            "organizations": len(organizations),
            "relations": relations["summary"],
            "tenures": tenures["summary"],
        },
        "regions": regions,
        "committee": committee,
        "organizations": organizations,
        "relations": relations,
        "tenures": tenures,
    }
