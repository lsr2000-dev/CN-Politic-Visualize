"""Term 20 migration and lossless projection for the original central API."""
from datetime import date, timedelta

TERM = 20
BODY = "party:central_committee"
TERM_ID = "cc:20"
# Committee/roster unified-temporal window covers cc:18 through cc:20, starting
# at the 18th Central Committee's first plenum closing day.
TERM_COVERAGE_START = "2012-11-15"
# Term-20 committee/roster/tenure window. Elections and membership actions are
# anchored to the 20th Central Committee's first plenum closing day.
START = "2022-10-23"
END = "2026-12-24"
# Organizational temporal window. Organization lives, versions, changes,
# successions and relations extend back to the 2015 military reform decision so
# the abolished/reorganized/predecessor bodies can be queried at 2015-2016.
ORG_START = "2015-11-24"
# Resume entries describe a person's full career from their first job onward,
# which can predate the 2012 map/committee coverage window. A lower bound aligned
# with officers.birth_year (1920) keeps dates sane without limiting history.
RESUME_START = "1920-01-01"


def previous(day):
    return (date.fromisoformat(day) - timedelta(days=1)).isoformat()


def locator(ref):
    return f"{ref['source_id']}:{ref['ordinal']}"


def migrate_memberships(data):
    """Only the importer calls this, with fresh seed data. Never join by name."""
    historical, mandates, promotions, later = {}, {}, {}, []
    for key, records in data["central_memberships"].items():
        for row in records:
            if row["term"] != TERM:
                historical.setdefault(key, []).append(row)
                continue
            refs = row["evidence"]
            if row.get("replacement"):
                ref, = refs
                address = locator(ref)
                if ref["scope"] != "promotion" or address in promotions:
                    raise ValueError(f"invalid promotion entry {address}")
                promotions[address] = (int(key), row)
                continue
            election, = [e for e in refs if e["scope"] == "election"]
            mid = f"{TERM_ID}:{locator(election)}"
            if mid in mandates:
                raise ValueError(f"duplicate mandate {mid}")
            mandate = mandates[mid] = {
                "id": mid, "officer_id": int(key),
                "actions": [{"kind": "elect", "effective_on": row["start"],
                             "role": row["type"], "evidence": election}],
            }
            status = row["status"]
            if row.get("status_date", "") > END:
                # Preserve the legacy, out-of-coverage update outside the pilot.
                later.append({"mandate_id": mid, "status": status, "status_date": row["status_date"],
                              "review_date": row["review_date"], "evidence": refs[1:]})
                continue
            if row.get("review_date"):
                mandate["review"] = {"start_date": row["review_date"],
                                     "evidence": [e for e in refs if e["scope"] in ("review", "suspension")]}
                if not mandate["review"]["evidence"]:
                    mandate["review"]["verification"] = "unverified"
            if status not in ("active", "under_investigation"):
                action = {"kind": "promote" if status == "promoted" else "leave",
                          "effective_on": row["status_date"]}
                if status == "promoted":
                    action["role"] = "member"
                else:
                    action["reason"] = status
                evidence = [e for e in refs if e["scope"] in ("promotion", status)]
                if evidence:
                    action["evidence"], = evidence
                else:
                    action["verification"] = "unverified"
                mandate["actions"].append(action)
            for ref in refs:
                if ref["scope"] == "profile":
                    mandate["profile_evidence"] = ref

    for mandate in mandates.values():
        change = mandate["actions"][-1]
        if change["kind"] != "promote":
            continue
        oid, row = promotions.pop(locator(change["evidence"]))
        if change["effective_on"] != row["start"]:
            raise ValueError("promotion date conflict")
        if oid != mandate["officer_id"]:
            # The two records cite the same published promotion but not the same
            # profile. Preserve both candidates without asserting an identity.
            mandate["binding_conflict"] = {
                "before": mandate.pop("officer_id"), "after": oid,
                "review": row["evidence"][0]["review"],
            }
    if promotions:
        raise ValueError(f"promotion without alternate: {list(promotions)}")
    data["central_memberships"] = historical
    data["central_membership_updates"] = later
    return sorted(mandates.values(), key=lambda m: m["id"])


def segments(mandate, term_end=None):
    """One mandate, disjoint role periods. A change takes effect at day start."""
    actions = [a for a in mandate["actions"] if a["kind"] not in {"suspend", "resume"}]
    for i, action in enumerate(actions):
        if action["kind"] == "leave":
            break
        next_action = actions[i + 1] if i + 1 < len(actions) else None
        yield {"role": action["role"], "start_date": action["effective_on"],
               "end_date": previous(next_action["effective_on"]) if next_action else term_end}


def legacy_memberships(data):
    """Reconstruct the v1 roster (including its status-day convention) in memory."""
    if "temporal" not in data:
        return data["central_memberships"]
    result = {key: list(rows) for key, rows in data["central_memberships"].items()}
    updates = {x["mandate_id"]: x for x in data["central_membership_updates"]}
    for m in data["temporal"]["mandates"]:
        conflict = m.get("binding_conflict", {})
        oid = m.get("officer_id", conflict.get("before"))
        initial, *changes = m["actions"]
        record = {"term": TERM, "type": initial["role"], "start": initial["effective_on"],
                  "status": "active", "end": None, "evidence": [initial["evidence"]]}
        result.setdefault(str(oid), []).append(record)
        if "profile_evidence" in m:
            record["evidence"].append(m["profile_evidence"])
        if changes:
            change, = changes
            day = change["effective_on"]
            record["status_date"] = day
            if "evidence" in change:
                record["evidence"].append(change["evidence"])
            if change["kind"] == "promote":
                record["status"] = "promoted"
                ref = dict(change["evidence"])
                if conflict:
                    ref["review"] = conflict["review"]
                result.setdefault(str(conflict.get("after", oid)), []).append({
                    "term": TERM, "type": change["role"], "start": day, "status": "active",
                    "end": None, "replacement": True, "evidence": [ref],
                })
            else:
                record["status"] = change["reason"]
                if change["reason"] != "removed":
                    record["end"] = day
        if review := m.get("review"):
            record["review_date"] = review["start_date"]
            record["evidence"].extend(review["evidence"])
            if not changes:
                record.update(status="under_investigation", status_date=review["start_date"])
        if update := updates.get(m["id"]):
            record.update({k: update[k] for k in ("status", "status_date", "review_date")})
            record["evidence"].extend(update["evidence"])
    return result
