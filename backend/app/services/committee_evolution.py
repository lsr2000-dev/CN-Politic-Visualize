"""One entry per continuous mandate, using the existing temporal projection."""
from collections import Counter, defaultdict
from datetime import date, timedelta

from ..core.vocabulary import term_label
from ..temporal.membership import TERM_ID
from ..temporal.query import review_status
from ..temporal.roster import UNAVAILABLE
from .organization_history import name_at


def _term(index, term, day):
    return {
        **{k: v for k, v in term.items() if k != "mandates"},
        "organization_name": name_at(index, term["organization_id"], day),
        "term_label": term_label(term["ordinal"]),
    }


def _history(row, term):
    events = []
    role = None
    for action in row["actions"]:
        ref = action.get("evidence")
        after = None if action["kind"] == "leave" else action.get("role", role)
        events.append({
            "kind": action["kind"], "date": action["effective_on"],
            "before": role, "after": after, "reason": action.get("reason"),
            "replaces_id": action.get("replaces_id"), "refs": [ref] if ref else [],
        })
        role = after
    if review := row.get("review"):
        refs = review["evidence"]
        events.append({"kind": "review", "date": review["start_date"],
                       "reason": review_status(review), "refs": refs})
    if row["status"] == "term_ended":
        sid = term.get("end_source_id")
        # Citation uses the inclusive end. Qualification changes on the following day.
        events.append({"kind": "term_ended", "date": term["end_date"],
                       "effective_on": _next_day(term["end_date"]), "before": role,
                       "after": None, "refs": [{"source_id": sid}] if sid else []})
    return sorted(events, key=lambda event: event["date"])


def _next_day(day):
    return (date.fromisoformat(day) + timedelta(days=1)).isoformat()


def _timeline(rows, day):
    """Sweep disjoint inclusive role periods from the already projected snapshot."""
    deltas = defaultdict(Counter)
    changes = defaultdict(Counter)
    for row in rows:
        for period in row["periods"]:
            deltas[period["start_date"]][period["role"]] += 1
            if period["end_date"] and period["end_date"] < day:
                deltas[_next_day(period["end_date"])][period["role"]] -= 1
        for event in row["history"]:
            effective = event.get("effective_on", event["date"])
            pending = not event["refs"] or any(ref.get("verified") is False for ref in event["refs"])
            changes[effective][event["kind"], event.get("before"), event.get("after"), pending] += 1

    counts = {"member": 0, "alternate": 0}
    points = []
    for stamp in sorted(changes):
        before = counts
        counts = {role: total + deltas[stamp][role] for role, total in before.items()}
        points.append({"date": stamp, "before": before, "after": counts, "changes": [
            {"kind": kind, "before": prior, "after": current, "pending": pending, "count": count}
            for (kind, prior, current, pending), count in changes[stamp].items()
        ]})
    return points


def committee_evolution(index, day, term_id=TERM_ID):
    view = index.committee(day, term_id)
    term = view["committee_term"]
    rows, source_ids = [], set()
    groups = {key: {"member": 0, "alternate": 0} for key in
              ("initial", "current", "actual", "departed", "pending")}
    for row in view["mandates"]:
        first = row["actions"][0]
        history = _history(row, term)
        profile = row.get("profile_evidence")
        refs = [ref for event in history for ref in event["refs"]]
        if profile:
            refs.append(profile)
        source_ids.update(ref["source_id"] for ref in refs)
        flags = []
        if row["binding"] != "linked":
            flags.append(row["binding"])
        if any(not event["refs"] for event in history):
            flags.append("missing_evidence")
        if any(ref.get("verified") is False for ref in refs):
            flags.append("provisional")
        current = row["role"]
        last = row["periods"][-1]["role"]
        roles = {
            "initial": first["role"] if first["effective_on"] == term["start_date"] else None,
            "current": current,
            "actual": current if row["status"] not in UNAVAILABLE else None,
            "departed": last if not current else None,
            "pending": last if flags else None,
        }
        for group, role in roles.items():
            if role:
                groups[group][role] += 1
        oid = row["officer_id"] if row["binding"] == "linked" else None
        rows.append({
            "mandate_id": row["mandate_id"], "officer_id": oid,
            "name": index.people[oid]["name"] if oid is not None and not index.known_at else None,
            "binding": row["binding"], "status": row["status"], "roles": roles, "flags": flags,
            "periods": row["periods"], "history": history, "profile_evidence": profile,
            "binding_note": None if index.known_at else row.get("binding_conflict", {}).get("review"),
        })
    for field in ("source_id", "end_source_id"):
        if term.get(field) is not None:
            source_ids.add(term[field])
    terms = [_term(index, t, day) for t in index.committees.values()
             if t["start_date"] <= day or t["id"] == term_id]
    return index.envelope(day, committee_term=_term(index, term, day), terms=terms,
                          groups=groups, mandates=rows, timeline=_timeline(rows, day),
                          sources=[index.sources[sid] for sid in sorted(source_ids)])
