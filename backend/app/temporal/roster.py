"""Role-by-role projection for the original committee list and statistics."""
from collections import Counter

from .membership import START, TERM, TERM_ID
from .query import visible_mandate

UNAVAILABLE = {"under_investigation", "suspension", "review_pending"}


def roster_rows(index, day, term_id=TERM_ID):
    term = index.committees[term_id]
    for m in term["mandates"]:
        row = visible_mandate(m, day, term, review_sources=index.sources)
        if not row:
            continue
        actions = row["actions"]
        first = actions[0]
        conflict = m.get("binding_conflict")
        # V1 displays a promoted alternate in both lists. Its earlier role is
        # closed, even when the new member later leaves the committee.
        for period in row["periods"]:
            start = period["start_date"]
            entry = next(a for a in actions if a["effective_on"] == start)
            after = next((a for a in actions if a["effective_on"] > start and
                          a["kind"] in {"promote", "change_role", "leave"}), None)
            status = row["status"]
            if after and after["kind"] != "leave":
                status = "promoted" if after["kind"] == "promote" else "role_changed"
            officer = row["officer_id"]
            if conflict:
                officer = conflict["before" if entry is first else "after"]
            refs = []
            for a in actions:
                if "evidence" not in a or (after and a["effective_on"] > after["effective_on"]):
                    continue
                if a["effective_on"] < start and (conflict or a is not first):
                    continue
                ref = a["evidence"]
                if conflict and a is entry and entry is not first:
                    ref = {**ref, "review": conflict["review"]}
                if "scope" not in ref:
                    ref = {**ref, "scope": a.get("reason", a["kind"])}
                refs.append(ref)
            if entry is first and "profile_evidence" in row:
                refs.append(row["profile_evidence"])
            if "review" in row and (not after or row["review"]["start_date"] <= after["effective_on"]):
                refs.extend(row["review"]["evidence"])
            initial = start == term["start_date"] and entry["kind"] in {"elect", "reelect"}
            yield {"officer_id": officer, "type": period["role"], "initial": initial,
                   "replacement": entry["kind"] == "promote", "status": status,
                   "roster_ref": m["id"] if officer is None else None,
                   "current": after is None, "transition": after and after["effective_on"],
                   "evidence": refs}


def roster_stats(index, day, label, composition, term_id=TERM_ID):
    rows = list(roster_rows(index, day, term_id))
    members = [r for r in rows if r["type"] == "member"]
    alternates = [r for r in rows if r["type"] == "alternate"]
    current = [r for r in members if r["current"]]
    candidates = [r for r in alternates if r["current"]]
    unavailable = sum(r["status"] in UNAVAILABLE for r in current)
    paused = sum(r["status"] in UNAVAILABLE for r in candidates)
    statuses = Counter(r["status"] for r in members)
    alt = Counter(r["status"] for r in alternates)
    actual = len(current) - unavailable
    actual_alt = len(candidates) - paused
    term = index.committees[term_id]
    return {
        "term": term["ordinal"], "term_label": label, "elected_members": composition["members"],
        "elected_alternates": composition["alternates"],
        "initial_members": sum(r["initial"] for r in members),
        "initial_alternates": sum(r["initial"] for r in alternates),
        "initial_members_remaining": sum(r["initial"] for r in current),
        "initial_alternates_remaining": sum(r["initial"] for r in candidates),
        "departed_members": len(members) - len(current),
        "departed_alternates": len(alternates) - len(candidates) - alt["promoted"],
        "promoted_alternates": alt["promoted"],
        "replacement_members": sum(r["replacement"] for r in members),
        "member_list_collected": len(members), "alternate_list_collected": len(alternates),
        "recorded_members": len(members), "recorded_alternates": len(alternates),
        "recorded_total": len(rows),
        # The original active_members includes the end day. current_members
        # instead switches on the effective day, as does the temporal API.
        "active_members": len(current) + sum(r["transition"] == day for r in members),
        "current_members": len(current), "current_alternates": len(candidates),
        "actual_members": actual, "actual_alternates": actual_alt, "actual_total": actual + actual_alt,
        "under_investigation": unavailable, "under_investigation_alternates": paused,
        "pending_confirmation_members": 0, "pending_confirmation_alternates": 0,
        "review_pending_members": statuses["review_pending"],
        "review_pending_alternates": alt["review_pending"],
        "unverified_exit_members": sum(
            r["status"] == "review_pending" and not r["current"] for r in members
        ),
        "unverified_exit_alternates": sum(
            r["status"] == "review_pending" and not r["current"] for r in alternates
        ),
        "probation_members": statuses["removed"], "expelled_members": statuses["expelled"],
        "resigned_members": statuses["resigned"], "deceased_members": statuses["deceased"],
        "alternate_removed": alt["removed"], "alternate_deceased": alt["deceased"],
        "alternate_expelled": alt["expelled"], "expelled_alternates": alt["expelled"],
    }
