"""Compose committee action histories without changing the imported v1 roster."""
from collections import defaultdict

from .membership import BODY, END, START, TERM, TERM_COVERAGE_START, TERM_ID, previous
from .time_rules import iso
from .versions import covers

ENTRY = {"elect", "reelect", "appoint", "co_opt", "by_elect"}
EXIT = {"resigned", "dismissed", "recalled", "terminated", "deceased", "removed", "expelled", "probation"}
ROLES = {"member", "alternate"}


def require(ok, detail):
    if not ok:
        raise ValueError(f"invalid committee {detail}")


def compile_terms(model):
    """Group by stable IDs. Never attach a later action via a person's name."""
    terms = {TERM_ID: {"id": TERM_ID, "organization_id": BODY, "ordinal": TERM,
                       "start_date": START, "end_date": None, "mandates": []}}
    for term in model.get("committee_terms", []):
        require(term["id"] not in terms, "term ID")
        terms[term["id"]] = {**term, "mandates": []}

    by_id = {}
    for base in model["mandates"]:
        mandate = {**base, "actions": list(base["actions"])}
        by_id[base["id"]] = TERM_ID, mandate
        terms[TERM_ID]["mandates"].append(mandate)
    for r in sorted(model.get("committee_actions", []), key=lambda a: a["effective_on"]):
        tid, mid, kind = r["term_id"], r["mandate_id"], r["kind"]
        require(tid in terms and isinstance(mid, str) and mid.strip(), "term or mandate ID")
        if kind in ENTRY:
            require(mid not in by_id, "duplicate entry")
            mandate = {"id": mid, "actions": []}
            if "officer_id" in r:
                mandate["officer_id"] = r["officer_id"]
            by_id[mid] = tid, mandate
            terms[tid]["mandates"].append(mandate)
        else:
            require(mid in by_id and by_id[mid][0] == tid and "officer_id" not in r, "action target")
            mandate = by_id[mid][1]
        action = {k: r[k] for k in ("id", "kind", "effective_on", "role", "reason", "replaces_id") if k in r}
        action["evidence"] = {"source_id": r["source_id"], "locator": r["locator"],
                              "verified": r.get("verified", False)}
        mandate["actions"].append(action)
    for _, mandate in by_id.values():
        mandate["actions"].sort(key=lambda a: a["effective_on"])
    return terms


def validate_terms(model, people, sources, versions):
    if not (model.get("committee_terms") or model.get("committee_actions")):
        return
    intervals = defaultdict(list)
    for term in compile_terms(model).values():
        oid, ordinal = term["organization_id"], term["ordinal"]
        start, end = iso(term["start_date"]), iso(term.get("end_date") or END)
        require(type(ordinal) is int and ordinal > 0 and TERM_COVERAGE_START <= start <= end <= END and
                covers(versions.organizations.get(oid, []), start, end), "term lifetime")
        if "end_source_id" in term:
            require(term.get("end_date") and term["end_source_id"] in sources, "term end evidence")
        for a, b, n in intervals[oid]:
            require((b < start and n < ordinal) or (end < a and ordinal < n), "overlapping terms")
        intervals[oid].append((start, end, ordinal))
        mandates = {m["id"]: m for m in term["mandates"]}
        occupied = defaultdict(list)
        replaced = set()
        for m in mandates.values():
            first, *later = m["actions"]
            day, role = iso(first["effective_on"]), first.get("role")
            require(first["kind"] in ENTRY and start <= day <= end and role in ROLES
                    and "reason" not in first, "entry")
            if "replaces_id" in first:
                target = first["replaces_id"]
                require(first["kind"] == "by_elect" and target in mandates and target not in replaced,
                        "replacement")
                prior = mandates[target]["actions"]
                require(prior[-1]["kind"] == "leave" and prior[-1]["effective_on"] <= day
                        and next((a["role"] for a in reversed(prior) if "role" in a), None) == role,
                        "replacement before vacancy or wrong role")
                replaced.add(target)
            suspended, left = False, False
            for action in later:
                kind, date = action["kind"], iso(action["effective_on"])
                require(not left and day < date <= end and "replaces_id" not in action, "transition date")
                require(("role" in action) == (kind in {"promote", "change_role"}) and
                        ("reason" in action) == (kind == "leave"), "transition fields")
                if kind in {"promote", "change_role"}:
                    require(action["role"] in ROLES and role != action["role"] and
                            (kind != "promote" or role == "alternate"), "role transition")
                    role = action["role"]
                elif kind == "leave":
                    require(action["reason"] in EXIT, "exit reason")
                    left = True
                elif kind in {"suspend", "resume"}:
                    require(suspended == (kind == "resume"), "duty transition")
                    suspended = kind == "suspend"
                else:
                    raise ValueError(f"invalid committee action {kind}")
                day = date
            last = previous(day) if left else end
            candidates = [m["officer_id"]] if "officer_id" in m else []
            if conflict := m.get("binding_conflict"):
                candidates = [conflict["before"], conflict["after"]]
            for person in candidates:
                require(type(person) is int and person in people, "officer")
                require(all(b < first["effective_on"] or last < a for a, b in occupied[person]),
                        "overlapping mandates")
                occupied[person].append((first["effective_on"], last))
