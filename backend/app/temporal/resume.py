"""A person's timeline references source rows, keeping parallel appointments distinct."""
from collections import defaultdict

from .membership import RESUME_START, END
from .time_rules import interval, overlap, state

STUDY = {"education", "training"}
WORK = {"work", "secondment", "temporary_assignment"}
KINDS = STUDY | WORK | {"personal_rank", "other"}


def validate_entry(row, people, lives, tenures, posts, rank_codes):
    def require(ok, message):
        if not ok:
            raise ValueError(f"resume {row['id']}: {message}")

    def text(key):
        return isinstance(row.get(key), str) and bool(row[key].strip())

    kind = row["kind"]
    org = row.get("organization_id")
    require(kind in KINDS and text("reported_text"), "invalid kind or original text")
    require(type(row["officer_id"]) is int and row["officer_id"] in people, "unknown officer")
    require(org is None or org in lives, "unknown organization")
    first, _, _, last, _ = interval(row)
    require((first or last) and overlap(row, start=RESUME_START, end=END),
            "outside resume window or entirely undated")
    require(not first or RESUME_START <= row["start_date"] <= END, "start outside resume window")
    require(not last or RESUME_START <= row["end_date"] <= END, "end outside resume window")
    if org:
        require(overlap(row, lives[org]["start_date"], lives[org]["end_date"]), "outside organization life")
    for field in ("school", "program", "degree", "education_level"):
        if field in row:
            require(kind in STUDY and text(field), f"invalid {field}")
    if "in_service" in row:
        require(kind in STUDY and type(row["in_service"]) is bool, "invalid study mode")
    if kind == "personal_rank":
        require(text("rank_system") and text("rank_code") and row["rank_code"] in rank_codes,
                "unknown rank code or system")
    else:
        require("rank_code" not in row and "rank_system" not in row, "rank must be a separate fact")

    links = row.get("tenure_ids", [])
    require(isinstance(links, list) and all(type(t) is int for t in links)
            and len(links) == len(set(links)), "invalid or duplicate tenure reference")
    if links:
        require(kind in WORK and row.get("mapping") in {"full", "partial"}, "unclassified mapping")
        if row["mapping"] == "partial":
            require(text("unmapped_text") and row["unmapped_text"] in row["reported_text"],
                    "missing or invented excerpt")
        else:
            require("unmapped_text" not in row, "complete entry with an excerpt")
    else:
        require(not {"mapping", "unmapped_text"}.intersection(row), "mapping without tenure IDs")
    for tid in links:
        t = tenures.get(tid)
        require(t and t["officer_id"] == row["officer_id"], "unknown tenure or different officer")
        require(not org or any(
            v["organization_id"] == org and overlap(row, v["start_date"], v["end_date"])
            and overlap(t, max(first or RESUME_START, v["start_date"]), min(last or END, v["end_date"]))
            for v in posts.get(t["position_id"], [])
        ), "different organization")
        require(overlap(t, max(RESUME_START, first or RESUME_START), min(END, last or END)),
                "disjoint tenure")


def career_timeline(day, tenures, identities, events, entries, memberships):
    """Return references, not a second copy of each source fact."""
    timeline = []
    refs = defaultdict(list)

    def add(kind, key, record, **extra):
        timeline.append({"kind": kind, "record_id": key,
                         "start_date": record.get("start_date"), "end_date": record.get("end_date"),
                         "start_precision": record.get("start_precision", "day") if record.get("start_date") else None,
                         "end_precision": record.get("end_precision", "day") if record.get("end_date") else None,
                         "status": state(record, day), **extra})

    for row in entries:
        for tid in row.get("tenure_ids", []):
            refs[tid].append(row["id"])
        if row.get("mapping") != "full":
            field = "unmapped_text" if row.get("mapping") == "partial" else "reported_text"
            add("resume", row["id"], row, text_field=field)
    for t in tenures:
        add("tenure", t["id"], t, status=t["status"], resume_entry_ids=sorted(refs[t["id"]]))
    for row in identities:
        add("identity", row["id"], row)
    for event in events:
        add("event", event["id"], {"start_date": event["event_date"], "end_date": event["event_date"]})
    for m in memberships:
        for p in m["periods"]:
            add("membership", m["mandate_id"], p, role=p["role"])
    return sorted(timeline, key=lambda r: (r["start_date"] or "9999-12-31", r["kind"], str(r["record_id"])))
