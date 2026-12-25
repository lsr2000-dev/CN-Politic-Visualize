"""Append-only, field-specific evidence. The imported records remain immutable."""
from collections import defaultdict

from .committees import compile_terms
from .membership import START, END
from .time_rules import effective, iso, overlap

FIELDS = {"tenure": ("start_date", "end_date", "end_reason", "destination"),
          "mandate": ("officer_id",)}
COLUMNS = {"id", "subject", "subject_id", "field", "source_id", "locator", "stance",
           "value", "verified", "supersedes", "reason"}


def require(ok, detail):
    if not ok:
        raise ValueError(f"invalid field evidence: {detail}")


def official(source):
    return (source.get("source_type") in {"official", "official_media"}
            and source.get("confidence") == "verified"
            and (source.get("url") or "").startswith(("https://", "http://")))


def base_claim(row, field, sources):
    """Legacy start/end references prove only their own fields."""
    value = row.get(field)
    if value is None:
        return None
    if field == "officer_id":
        ref = row.get("profile_evidence") or row["actions"][0].get("evidence", {})
        sid = ref.get("source_id")
        verified = "profile_evidence" in row
    elif field in {"start_date", "end_date"}:
        sid = row.get("source_id" if field == "start_date" else "end_source_id")
        verified = field == "end_date" or row.get("verified", False)
    else:
        sid, verified = None, False
    return {"id": "base", "stance": "support", "value": value, "source_id": sid,
            "verified": bool(verified and official(sources.get(sid, {})))}


class EvidenceIndex:
    def __init__(self, data, cutoff=None):
        self.cutoff = cutoff
        self.sources = {s["id"]: s for s in data["sources"]
                        if not cutoff or effective(s.get("published_at"), cutoff)}
        self.groups = defaultdict(list)
        for claim in data["temporal"].get("field_evidence", []):
            if claim["source_id"] in self.sources:
                self.groups[claim["subject"], claim["subject_id"], claim["field"]].append(claim)

    def resolve(self, subject, row, field):
        claims = list(self.groups.get((subject, row["id"], field), ()))
        base = base_claim(row, field, self.sources)
        if base and (not self.cutoff or base["source_id"] in self.sources):
            claims.insert(0, base)
        retired = {c["supersedes"] for c in claims if "supersedes" in c}
        live = [c for c in claims if c["id"] not in retired and c["stance"] != "withdraw"]
        support = [c for c in live if c["stance"] == "support" and (c["id"] == "base" or c.get("verified"))]
        values = {c["value"] for c in support}
        disputed = len(values) > 1 or any(c["stance"] == "refute" and c.get("verified")
                                          and c["value"] in values for c in live)
        selected = None if disputed else next((c for c in reversed(support) if c.get("verified")),
                                               support[0] if support else None)
        status = ("disputed" if disputed else "verified" if selected and selected.get("verified")
                  else "provisional" if selected else "withdrawn" if retired else "unknown")
        return {"status": status, "value": selected["value"] if selected else None,
                "source_id": selected["source_id"] if selected else None,
                "history": [{**c, "superseded": c["id"] in retired} for c in claims]}

    def fields(self, subject, row, *, audit=False):
        return {key: self.resolve(subject, row, key) for key in FIELDS[subject]
                if audit or (subject, row["id"], key) in self.groups}

    def tenure(self, original):
        fields = self.fields("tenure", original)
        if not fields:
            return original
        row = {**original, "field_evidence": fields}
        for name in ("start_date", "end_date"):
            if name not in fields:
                continue
            field = fields[name]
            start = name == "start_date"
            if field["value"] is None:
                if field["status"] == "unknown":
                    # A lead does not turn an open appointment into an uncertain exit.
                    continue
                if start:
                    # No appointment can be asserted. Keep its audit trail separately.
                    return None
                row.update(end_date=None, end_state="unknown")
                for key in ("end_source_id", "end_precision", "end_reason", "end_reason_detail",
                            "destination", "exit_id", "notes"):
                    row.pop(key, None)
                continue
            if field["value"] != original.get(name):
                row["start_precision" if start else "end_precision"] = "day"
                row.pop("notes", None)
                if not start:
                    for key in ("end_state", "end_reason", "end_reason_detail", "destination", "exit_id"):
                        row.pop(key, None)
            row[name] = field["value"]
            if field["source_id"] is not None:
                row["source_id" if start else "end_source_id"] = field["source_id"]
            if start:
                row["verified"] = field["status"] == "verified"
        for key in ("end_reason", "destination"):
            if key in fields:
                row.pop(key, None)
                if key == "end_reason":
                    row.pop("end_reason_detail", None)
                if row.get("end_date") and fields[key]["status"] == "verified":
                    row[key] = fields[key]["value"]
        return row

    def mandate(self, original):
        fields = self.fields("mandate", original)
        if not fields:
            return original
        field = fields["officer_id"]
        row = {**original, "field_evidence": fields}
        row.pop("profile_evidence", None)
        row.pop("officer_id", None)
        if field["value"] is not None:
            row["officer_id"] = field["value"]
            if field["status"] == "verified":
                row.pop("binding_conflict", None)
                row["profile_evidence"] = {"scope": "profile", "source_id": field["source_id"]}
        return row


def materialize(data, cutoff=None):
    """Resolve claims before filtering periods, constructing indexes or counting members."""
    model = data.get("temporal", {})
    if not model.get("field_evidence"):
        return data
    index = EvidenceIndex(data, cutoff)
    tenures = [item for t in data["tenures"] if (item := index.tenure(t)) is not None]
    terms = compile_terms(model)
    for term in terms.values():
        term["mandates"] = [index.mandate(m) for m in term["mandates"]]
    model = {**model, "committee_views": terms}
    if len(tenures) != len(data["tenures"]):
        model = visible_links(model, {t["id"] for t in tenures})
    return {**data, "tenures": tenures, "temporal": model}


def visible_links(model, visible):
    """Retain public text without dangling links to unavailable appointments."""
    documents = [
        {k: v for k, v in doc.items() if k not in {"tenure_id", "officer_id"}}
        if "tenure_id" in doc and doc["tenure_id"] not in visible else doc
        for doc in model["documents"]
    ]
    entries = [
        {k: v for k, v in r.items() if k not in {"tenure_ids", "mapping", "unmapped_text"}}
        if not set(r.get("tenure_ids", ())) <= visible else r
        for r in model["resume_entries"]
    ]
    return {**model, "documents": documents, "resume_entries": entries}


def _check_intervals(view):
    jobs = defaultdict(list)
    for row in view["tenures"]:
        start, end = row["start_date"], row.get("end_date") or "9999-12-31"
        require(start <= end, "reversed appointment")
        jobs[row["officer_id"], row["position_id"]].append((start, end))
    for spans in jobs.values():
        spans.sort()
        require(all(a[1] < b[0] for a, b in zip(spans, spans[1:])), "overlapping appointments")
    for term in view["temporal"]["committee_views"].values():
        bindings = defaultdict(list)
        for m in term["mandates"]:
            actions = m["actions"]
            stop = actions[-1]["effective_on"] if actions[-1]["kind"] == "leave" else "9999-12-31"
            people = [m["officer_id"]] if "officer_id" in m else []
            if conflict := m.get("binding_conflict"):
                people = [conflict["before"], conflict["after"]]
            for person in people:
                bindings[person].append((actions[0]["effective_on"], stop))
        for spans in bindings.values():
            spans.sort()
            require(all(a[1] <= b[0] for a, b in zip(spans, spans[1:])), "overlapping bindings")


def validate_evidence(data, keys, people, sources):
    model = data["temporal"]
    claims = model.get("field_evidence", [])
    require(isinstance(claims, list), "expected a list")
    if not claims:
        return
    subjects = {"tenure": {t["id"]: t for t in data["tenures"] if overlap(t)},
                "mandate": {m["id"]: m for term in compile_terms(model).values() for m in term["mandates"]}}
    prior, retired, seen, cutoffs = {}, set(), set(), set()
    for c in claims:
        require(isinstance(c, dict) and c.keys() <= COLUMNS, "unexpected columns")
        cid, kind, target, key = c["id"], c["subject"], c["subject_id"], c["field"]
        require(isinstance(cid, str) and cid.strip() and cid != "base" and cid not in keys, "claim ID")
        keys.add(cid)
        require(kind in FIELDS and key in FIELDS[kind] and type(target) is (int if kind == "tenure" else str)
                and target in subjects[kind], "unknown subject or field")
        row = subjects[kind][target]
        sid, stance = c["source_id"], c["stance"]
        require(type(sid) is int and sid in sources and stance in {"support", "refute", "withdraw"},
                "unknown source or stance")
        require(isinstance(c.get("locator"), str) and c["locator"].strip(), "missing locator")
        source, verified = sources[sid], c.get("verified", False)
        published = source.get("published_at")
        if published:
            cutoffs.add(iso(published))
        require(type(verified) is bool and (not verified or (official(source) and published)),
                "verification requires dated official evidence")
        if stance == "withdraw":
            require("value" not in c and "supersedes" in c, "withdrawal needs a target, no value")
        else:
            value = c.get("value")
            if key in {"start_date", "end_date"}:
                require(START <= iso(value) <= END, "date outside coverage")
                require(not row.get(key) or START <= row[key] <= END, "boundary outside coverage")
            elif key == "officer_id":
                require(type(value) is int and value in people, "unknown officer")
                if conflict := row.get("binding_conflict"):
                    require(value in (conflict["before"], conflict["after"]), "not a recorded candidate")
            else:
                require(isinstance(value, str) and value.strip(), "missing field value")
        group = kind, target, key
        signature = (group, sid, c["locator"], stance, c.get("value"), c.get("supersedes"))
        require(signature not in seen, "duplicate citation")
        seen.add(signature)
        if "supersedes" in c:
            parent = c["supersedes"]
            require(verified and isinstance(c.get("reason"), str) and c["reason"].strip(), "revision justification")
            require((group, parent) not in retired, "already superseded")
            prev = base_claim(row, key, sources) if parent == "base" else prior.get((group, parent))
            require(prev and prev["stance"] != "withdraw", "invalid predecessor")
            before = sources.get(prev["source_id"], {}).get("published_at")
            require((parent == "base" or before) and (not before or before <= published),
                    "revision predates its evidence")
            retired.add((group, parent))
        else:
            require("reason" not in c, "orphan revision reason")
        prior[group, cid] = c

    # A valid final snapshot must not conceal an invalid intermediate revision.
    _check_intervals(materialize(data))
    for cutoff in cutoffs:
        _check_intervals(materialize(data, cutoff))
