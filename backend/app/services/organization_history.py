"""Organization history for one temporal snapshot. Never split the original appointment."""
from collections import defaultdict
from datetime import date

from ..temporal.membership import previous
from ..temporal.time_rules import interval
from ..temporal.versions import active, display_version


def name_at(index, oid, day):
    version = display_version(index.history.organizations.get(oid, []), day)
    if version and version["start_date"] <= day and version.get("name"):
        return version["name"]
    return oid if index.known_at else index.orgs[oid]["name"]


def regional_organizations(index, code, day):
    items = [{"id": oid, "name": name_at(index, oid, day), "team": org["team"]}
             for oid, org in index.orgs.items()
             if oid in index.lives and org.get("region_code") == code]
    return index.envelope(day, region_code=code, organizations=items)


def duration(row, day):
    """Possible elapsed days of this appointment, including the final day, never after day."""
    first, latest, earliest, last, state = interval(row)
    if not first or state == "unknown":
        return None

    def days(start, end):
        finish = min(day, end or day)
        return max(0, (date.fromisoformat(finish) - date.fromisoformat(start)).days + 1)

    return [days(latest, earliest), days(first, last)]


def local_status(index, row, day, current):
    # A post may be active elsewhere during an interval between two local versions.
    if row["status"] != "active" or row["id"] in current:
        return row["status"]
    windows = index.history.by_org[row["organization_id"]][row["position_id"]]
    return "future" if day < windows[0]["start_date"] else "ended"


def organization_history(index, oid, day):
    view = index.organization(oid, day)
    citations = set()

    def cite(record):
        for field in ("source_id", "end_source_id"):
            if record.get(field) in index.sources:
                citations.add(record[field])
        return record

    events = [cite(dict(c)) for c in view["changes"]]
    for doc in view["documents"]:
        events.append(cite({**{k: v for k, v in doc.items() if k != "source"},
                            "date": doc["observed_on"], "document": True}))
    for edge in view["successions"]:
        outbound = edge["from_org"] == oid
        target = edge["to_org"] if outbound else edge["from_org"]
        events.append(cite({**edge, "date": edge["effective_on"], "kind": edge.get("kind", "transfer"),
                            "outbound": outbound, "related_id": target,
                            "related_name": name_at(index, target, edge["effective_on"])}))

    appointments = defaultdict(list)
    current = set(view["active_tenure_ids"])
    for row in view["tenures"]:
        result = {k: row.get(k) for k in (
            "tenure_id", "officer_id", "officer_name", "position_title", "seat_id",
            "start_date", "end_date", "start_precision", "end_precision", "end_state",
            "is_acting", "is_concurrent", "is_plural", "issues", "source_id", "end_source_id", "verified")}
        status = local_status(index, row, day, current)
        result.update(status=status, duration=duration(row, day),
                      other_organization=status != row["status"])
        appointments[row["position_uid"]].append(cite(result))

    positions = []
    for uid in view["positions"]:
        pid = index.by_uid[uid]
        group = index.history.by_org[oid][pid]
        version = display_version(group, day)
        status = "active" if active(group, day) else "future" if day < group[0]["start_date"] else "ended"
        changes = []
        for change in index.history.post_changes[pid]:
            when = change["effective_on"]
            if when > day:
                continue
            # Keep a revision if the post was assigned here immediately before or after it.
            owners = index.history.positions[pid]
            prior = active(owners, previous(when))
            after = active(owners, when)
            if not any(v and v["organization_id"] == oid for v in (prior, after)):
                continue
            event = {**change, "date": when, "kind": change.get("kind", "revision")}
            if owner := change.get("fields", {}).get("organization_id"):
                event["owner_name"] = name_at(index, owner, when)
            changes.append(cite(event))
        positions.append({
            "position_uid": uid, "seat_id": version["seat_id"], "title": version.get("title"),
            "status": "uncertain" if index.known_at else status,
            "versions": [v for v in group if not index.known_at or v.get("change_ids")],
            "changes": changes, "tenures": appointments[uid],
        })
    cite(view)
    return index.envelope(day, organization_id=oid, name=name_at(index, oid, day),
                          status=view["status"], verification_status=view["verification_status"],
                          source_id=view["source_id"], versions=view["versions"],
                          events=sorted(events, key=lambda event: event["date"]),
                          positions=positions, active_tenure_ids=view["active_tenure_ids"],
                          sources=[index.sources[s] for s in sorted(citations)])
