"""One date and one dataset version for the entire navigable graph."""
from collections import defaultdict

from ..temporal.time_rules import state
from ..temporal.versions import active
from .organization_history import name_at

# UI entry points only. These IDs do not establish hierarchy or jurisdiction.
ENTRY_IDS = ("party:central_committee", "congress:npc", "government:state_council", "cppcc:committee")


def organization_graph(index, day):
    assignments = defaultdict(list)
    aliases = defaultdict(list)
    for alias in index.model.get("position_view_aliases", []):
        aliases[alias["position_id"]].append(alias["organization_id"])
    for pid, rows in index.by_post.items():
        position = active(index.history.positions[pid], day)
        if not position:
            continue
        for t in rows:
            if state(t, day) != "active":
                continue
            assignment = {
                "tenure_id": t["id"], "officer_id": t["officer_id"],
                "officer_name": None if index.known_at else index.people[t["officer_id"]]["name"],
                "position_uid": index.posts[pid]["position_uid"],
                "title": position.get("title", t["title"]), "is_acting": t["is_acting"],
                "is_concurrent": t["is_concurrent"], "verified": t.get("verified", False),
            }
            for oid in dict.fromkeys([position["organization_id"], *aliases.get(pid, [])]):
                assignments[oid].append(assignment)

    nodes = []
    for oid, org in index.orgs.items():
        versions = index.history.organizations.get(oid, [])
        current = active(versions, day)
        directory = oid not in index.lives
        status = "active" if current else "future" if versions and day < versions[0]["start_date"] else "ended"
        attrs = current or ({} if index.known_at else org)
        nodes.append({
            "id": oid, "name": name_at(index, oid, day), "short_name": attrs.get("short_name"),
            "aliases": attrs.get("aliases") or [], "directory_only": directory,
            "status": None if directory else "uncertain" if index.known_at else status,
            "verification_status": None if index.known_at else org.get("verification_status"),
            "team": None if org.get("scope") == "province" or org.get("region_code") else
                    "military" if org.get("team") == "other" and org.get("group_type") == "military"
                    else org.get("team"),
            "assignments": assignments.get(oid, []),
        })

    relations = index.active_edges("organization_relations", day)
    source_ids = sorted({edge["source_id"] for edge in relations})
    entries = {} if index.known_at else {
        index.orgs[oid]["team"]: oid for oid in ENTRY_IDS if oid in index.orgs
    }
    return index.envelope(day, nodes=nodes, relations=relations, entry_points=entries,
                          navigation=index.active_edges("navigation", day),
                          sources=[index.sources[sid] for sid in source_ids])
