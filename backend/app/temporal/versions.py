"""Compile dated revisions into non-overlapping, inclusive observation periods."""
from collections import defaultdict
from datetime import date, timedelta
from itertools import groupby

from .membership import END, ORG_START, previous
from .time_rules import iso

ORG_FIELDS = {"name", "short_name", "aliases", "institution_type", "institution_rank"}
POST_FIELDS = {"organization_id", "title", "rank_level", "is_singular"}
MILESTONES = {"approval", "inauguration", "begin_operations"}
BOUNDARIES = {"establish", "abolish", "restore"}


def active(rows, day):
    return next((r for r in rows if r["start_date"] <= day <= r["end_date"]), None)


def display_version(rows, day):
    """Use the first matching version for future rows, the last known one for past rows."""
    return next((v for v in reversed(rows) if v["start_date"] <= day), rows[0] if rows else None)


def covers(rows, first, last):
    """Check continuous coverage even across a rename."""
    cursor = first
    for row in rows:
        if row["end_date"] < cursor:
            continue
        if row["start_date"] > cursor:
            return False
        if row["end_date"] >= last:
            return True
        cursor = (date.fromisoformat(row["end_date"]) + timedelta(days=1)).isoformat()
    return False


def _changes(rows, key, catalog, allowed, ranks, strict):
    groups = defaultdict(list)
    seen = set()
    for r in sorted(rows, key=lambda x: (x["effective_on"], x["id"])):
        entity = r[key]
        day = iso(r["effective_on"])
        kind = r.get("kind", "revision")
        fields = r.get("fields", {})
        if entity not in catalog or not ORG_START <= day <= END:
            raise ValueError(f"unknown or out of scope {key}: {entity}")
        if kind not in BOUNDARIES | {"revision"} | (MILESTONES if allowed == ORG_FIELDS else set()):
            raise ValueError(f"unknown change kind {kind}")
        if not isinstance(fields, dict) or not fields.keys() <= allowed or (
                kind == "revision" and not fields) or (kind in MILESTONES | {"abolish"} and fields):
            raise ValueError(f"invalid revision fields: {r['id']}")
        for field, value in fields.items():
            if field == "aliases":
                valid = isinstance(value, list) and all(isinstance(x, str) and x.strip() for x in value)
            elif field == "is_singular":
                valid = type(value) is bool
            else:
                valid = isinstance(value, str) and value.strip()
            if not valid or (strict and field in {"institution_rank", "rank_level"} and value not in ranks):
                raise ValueError(f"invalid {field}: {r['id']}")
        for field in list(fields) + ([] if kind == "revision" else [
                "lifecycle" if kind in BOUNDARIES else kind]):
            marker = (entity, day, field)
            if marker in seen:
                raise ValueError(f"conflicting revisions: {marker}")
            seen.add(marker)
        groups[entity].append(r)
    return groups


def _compile(base, changes, strict):
    """A change is effective on its first day. No synthetic appointments."""
    first, last = base["start_date"], base["end_date"]
    start = first
    initial = any(r.get("kind") == "establish" for r in changes)
    opened = not initial
    result = []
    current = dict(base)

    def emit(end):
        if opened and start <= end:
            result.append({**current, "start_date": start, "end_date": end})

    for day, batch in groupby(changes, key=lambda r: r["effective_on"]):
        edits = [r for r in batch if r.get("kind") not in MILESTONES]
        if not edits:
            continue
        boundary = next((r["kind"] for r in edits if r.get("kind") in BOUNDARIES), None)
        if strict and (not first <= day <= last or
                       (boundary in {"establish", "restore"} and opened) or
                       (not opened and boundary not in {"establish", "restore"}) or
                       (boundary == "abolish" and len(edits) != 1) or
                       (initial and boundary == "restore" and not result)):
            raise ValueError(f"invalid lifecycle transition {edits[0]['id']}")
        emit(previous(day))
        opened = boundary != "abolish"
        start = day
        if opened:
            for change in edits:
                current.update(change.get("fields", {}))
            current["change_ids"] = [r["id"] for r in edits]
    emit(last)
    return result


class VersionIndex:
    def __init__(self, data, *, strict=False, ranks=(), published=False):
        model = data["temporal"]
        orgs = {o["id"]: o for o in data["organizations"]}
        posts = {p["id"]: p for p in data["positions"]}
        lives = {r["organization_id"]: r for r in model["organization_lives"]}
        bases = {r["position_id"]: r for r in model["position_versions"]}
        self.org_changes = _changes(model["organization_changes"], "organization_id", lives,
                                    ORG_FIELDS, ranks, strict)
        self.post_changes = _changes(model.get("position_changes", []), "position_id", bases,
                                     POST_FIELDS, ranks, strict)
        self.organizations = {}
        self.positions = {}
        self.by_org = defaultdict(dict)
        for oid, life in lives.items():
            fields = {} if published else {k: orgs[oid].get(k) for k in ORG_FIELDS}
            self.organizations[oid] = _compile({**life, **fields}, self.org_changes[oid], strict)
        for pid, base in bases.items():
            fields = {} if published else {k: posts[pid][k] for k in POST_FIELDS - {"organization_id"}}
            # The original owner's end is not the end of a transferred post.
            seed = {**base, **fields, "end_date": END}
            versions = _compile(seed, self.post_changes[pid], strict)
            result = []
            interrupted = False
            for row in versions:
                if interrupted:
                    reopening = any(r["effective_on"] == row["start_date"] and r.get("kind") == "restore"
                                    for r in self.post_changes[pid])
                    if not reopening:
                        if strict:
                            raise ValueError(f"post {pid} needs explicit restoration")
                        continue
                owner = row["organization_id"]
                windows = self.organizations.get(owner, [])
                life = active(windows, row["start_date"])
                if not life and not row.get("change_ids") and windows and windows[0]["start_date"] <= row["end_date"]:
                    life = windows[0]
                    row["start_date"] = life["start_date"]
                if not life:
                    if strict and row.get("change_ids"):
                        raise ValueError(f"post {pid} outside organization lifetime: {owner}")
                    continue
                # Stop at the first gap. Restoring the agency alone cannot restore a post.
                end = life["end_date"]
                for w in windows:
                    if w["start_date"] > end and previous(w["start_date"]) == end:
                        end = w["end_date"]
                if owner != base["organization_id"]:
                    row["region_code"] = orgs[owner].get("region_code")
                    row.pop("verification_status", None)
                    row.pop("source_id", None)
                interrupted = end < row["end_date"]
                row["end_date"] = min(end, row["end_date"])
                result.append(row)
                self.by_org[owner].setdefault(pid, []).append(row)
            self.positions[pid] = result
