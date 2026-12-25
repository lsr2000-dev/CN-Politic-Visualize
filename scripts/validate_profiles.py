"""Shared validation of per-field references on officer profiles."""
from datetime import date

FIELDS = {"birth_year", "birth_month", "native_place", "gender", "ethnicity", "party_join_date",
          "work_start_date", "education", "school", "degree", "bio"}


def validate_profiles(data):
    sources = {s["id"]: s for s in data["sources"]}
    owners = {m["id"]: m.get("officer_id") for m in data.get("temporal", {}).get("mandates", [])}
    for person in data["officers"]:
        oid = person["id"]
        if "profile_review" in person:
            review = person["profile_review"]
            if (owners.get(review["mandate_id"]) != oid or person.get("bio")
                    or not review["reason"].strip() or not review["leads"]):
                raise ValueError(f"Invalid profile review #{oid}")
            seen = set()
            for ref in review["leads"]:
                sid = ref["source_id"]
                source = sources.get(sid, {})
                if (sid in seen or set(ref) != {"source_id", "locator"} or not ref["locator"].strip()
                        or source.get("source_type") not in ("official", "official_media")
                        or source.get("confidence") != "verified" or not source.get("published_at")
                        or not (source.get("url") or "").startswith("https://")):
                    raise ValueError(f"Invalid profile lead #{oid} {sid}")
                seen.add(sid)
        if "profile_evidence" not in person:
            continue
        covered = set()
        for ref in person["profile_evidence"]:
            source = sources.get(ref["source_id"], {})
            fields = ref["fields"]
            if not (fields and set(fields) <= FIELDS and ref["locator"].strip()
                    and all(person.get(k) for k in fields)
                    and source.get("source_type") in ("official", "official_media")
                    and source.get("confidence") == "verified"
                    and (source.get("url") or "").startswith("https://")):
                raise ValueError(f"Invalid profile evidence #{oid} {ref}")
            covered.update(fields)
        if not covered or ("birth_month" in covered and
                           ("birth_year" not in covered or not 1 <= person["birth_month"] <= 12)):
            raise ValueError(f"Invalid profile coverage #{oid}")
        if "gender" in covered and person["gender"] not in ("F", "M"):
            raise ValueError(f"Invalid gender #{oid}")
        for key in covered & {"party_join_date", "work_start_date"}:
            when = date.fromisoformat(person[key])
            if (when.year <= person["birth_year"] or when.day != 1
                    or person.get(key + "_precision") != "month"):
                raise ValueError(f"Invalid profile date #{oid} {key}")
