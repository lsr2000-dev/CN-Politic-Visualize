"""Display rows derived exclusively from one version and one public-time projection."""
from datetime import date

from ..core.vocabulary import VOCABULARY, committee_label, identity_label, rank_label
from ..temporal.identities import identity_bands, is_identity_tenure
from ..temporal.membership import TERM_ID
from ..temporal.query import visible_mandate
from ..temporal.time_rules import interval


def references(row, start="记录依据"):
    refs = []
    if row.get("source_id") is not None:
        refs.append({"label": start, "source_id": row["source_id"], "locator": row.get("locator"),
                     "verified": row.get("verified")})
    if row.get("end_source_id") is not None:
        refs.append({"label": "结束依据", "source_id": row["end_source_id"]})
    return refs


def membership_refs(m):
    from ..temporal.identities import membership_refs as _membership_refs
    return _membership_refs(m)


def _duration_days(record, day):
    start = record.get("start_date")
    if not start:
        return 0
    first = date.fromisoformat(start)
    end = record.get("end_date")
    if end:
        last = date.fromisoformat(end)
    elif record.get("status") == "future" or start > day:
        return 0
    else:
        last = date.fromisoformat(day)
    return max(0, (last - first).days + 1)


def exceptions(index, oid, day):
    # A candidate ID is never proof of membership. Do not infer candidates from names.
    for term in index.committees.values():
        for raw in term["mandates"]:
            field = raw.get("field_evidence", {}).get("officer_id", {})
            conflict = raw.get("binding_conflict")
            if not conflict and field.get("status") not in {"withdrawn", "disputed", "unknown"}:
                continue
            m = visible_mandate(raw, day, term)
            if not m:
                continue
            conflict = m.get("binding_conflict")
            candidates = {c.get("value") for c in field.get("history", [])}
            if conflict:
                candidates.update((conflict["before"], conflict["after"]))
            if oid not in candidates:
                continue
            yield {"kind": "membership", "record_id": m["mandate_id"], "title": "委员档案关联待核",
                   "note": conflict["review"] if conflict else "关联依据存在争议或已撤回",
                   "candidate_ids": sorted(i for i in candidates if type(i) is int),
                   "refs": membership_refs(m), "fields": m.get("field_evidence", {})}
    for t in index.excluded_appointments():
        if t["officer_id"] == oid:
            yield {"kind": "tenure", "record_id": t["id"], "title": t["title"],
                   "note": "起任依据有争议或已撤回，未计入任职。",
                   "refs": references(t, "原起任依据"), "fields": t["field_evidence"]}


def dossier(index, oid, day):
    profile = index.officer(oid, day)
    tables = {kind: {r["id"]: r for r in profile[key]} for kind, key in (
        ("tenure", "tenures"), ("identity", "identities"), ("event", "events"), ("resume", "resume_entries"))}
    tables["membership"] = {m["mandate_id"]: m for m in profile["memberships"]}
    rows = []
    for span in profile["timeline"]:
        kind = span["kind"]
        record = tables[kind][span["record_id"]]
        if kind in ("identity", "membership"):
            continue
        if kind == "tenure" and is_identity_tenure(record):
            continue
        period = {**span, "end_state": record["end_state"]} if "end_state" in record else span
        first, latest, earliest, last, end_state = interval(period)
        item = {**span, "bounds": [first, latest, earliest, last], "end_state": end_state,
                "refs": references(record), "fields": record.get("field_evidence", {})}
        if kind == "tenure":
            region = index.regions.get(record.get("region_code"))
            item.update(title=record["position_title"] or record["title"],
                        position_uid=record["position_uid"], seat_id=record["seat_id"],
                        region_code=record.get("region_code"), region=region["short_name"] if region else None,
                        rank=rank_label(record.get("rank_level")), issues=record["issues"],
                        is_acting=record["is_acting"], is_concurrent=record["is_concurrent"],
                        is_plural=record["is_plural"], duration_days=_duration_days(record, day),
                        refs=references(record, "起任依据"))
            for doc in record["documents"]:
                item["refs"].extend(references(doc, "任职公告"))
            excerpts = []
            for key in span["resume_entry_ids"]:
                entry = tables["resume"][key]
                excerpts.append({"id": key, "text": entry["reported_text"], "kind": entry["kind"]})
                item["refs"].extend(references(entry, "履历原文"))
            item["excerpts"] = excerpts
        elif kind == "resume":
            item.update(title=record[span["text_field"]], resume_kind=record["kind"],
                        detail={k: record[k] for k in ("school", "program", "degree", "education_level",
                                "in_service", "rank_system", "reported_text", "tenure_ids") if k in record})
            if record.get("rank_code"):
                item["rank"] = rank_label(record["rank_code"])
        elif kind == "identity":
            item["title"] = identity_label(record["term"], record["role"])
        elif kind == "event":
            item.update(title=record["title"], note=record.get("description"))
            if record.get("source_url") and not index.known_at:
                item["refs"].append({"label": "事件依据", "url": record["source_url"],
                                     "title": record.get("source_title"), "verified": record.get("verified")})
        elif kind == "membership":
            term = index.committees[record["term_id"]]
            if term["ordinal"] in (18, 19, 20):
                item["title"] = committee_label(term["ordinal"], span["role"])
            else:
                org = index.orgs[term["organization_id"]]
                label = org["name"] if not index.known_at else org["id"]
                role = VOCABULARY["committee_roles"][span["role"]]
                item["title"] = f"{label} · 第{term['ordinal']}届{role}"
            item.update(refs=membership_refs(record), duty=record["status"])
            if term["ordinal"] in (18, 19, 20) and "profile_evidence" not in record:
                item["note"] = "名单依据用于核对资格，未单列此资格与人员档案的关联依据。"
        rows.append(item)

    bands = profile.get("identity_bands") or identity_bands(index, oid, day)
    alerts = list(exceptions(index, oid, day))
    ids = set()
    for row in rows + alerts + bands:
        ids.update(r.get("source_id") for r in row["refs"])
        for field in row.get("fields", {}).values():
            ids.update(c.get("source_id") for c in field["history"])
    sources = [index.sources[s] for s in sorted(ids.intersection(index.sources))]
    linked = any(m["binding"] == "linked" for m in profile["memberships"])
    resume_coverage = {
        "covered_officers": len(index.resume),
        "total_officers": len(index.people),
    }
    return index.envelope(day, officer_id=oid, central_mandate_linked=linked,
                          rows=rows, identity_bands=bands, alerts=alerts, sources=sources,
                          resume_coverage=resume_coverage)
