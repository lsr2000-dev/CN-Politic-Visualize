"""Reapply reviewed BIO-20 fields by officer ID and mandate ID. No appointment writes."""
import argparse
import json
from pathlib import Path

from atomic_json import write_json_atomic
from validate_profiles import FIELDS, validate_profiles

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "backend/app/data/dataset.json"
SEED = ROOT / "scripts/term20_profiles.json"


def apply(data, seed):
    officials = {p["id"]: p for p in data["officers"]}
    bindings = {m["id"]: m.get("officer_id") for m in data["temporal"]["mandates"]}
    sources = {s["id"]: s for s in data["sources"]}
    urls = {s["url"]: s["id"] for s in sources.values() if s.get("url")}
    for row in seed["sources"]:
        sid = row["id"]
        if sources.get(sid, row) != row or urls.get(row["url"], sid) != sid:
            raise ValueError(f"Source conflict #{sid}")
        if sid not in sources:
            data["sources"].append(row)
            sources[sid] = row
            urls[row["url"]] = sid

    amended = set()
    for review in seed.get("reviews", []):
        oid = review["officer_id"]
        person = officials[oid]
        if (oid in amended or person["name"] != review["name"]
                or bindings.get(review["mandate_id"]) != oid or person.get("bio")):
            raise ValueError(f"Recheck profile lead for #{oid}")
        amended.add(oid)
        person["profile_review"] = {key: review[key] for key in ("mandate_id", "reason", "leads")}

    for row in seed["profiles"]:
        oid = row["officer_id"]
        person = officials[oid]
        if (oid in amended or person["name"] != row["name"]
                or bindings.get(row["mandate_id"]) != oid):
            raise ValueError(f"Recheck binding for #{oid}")
        amended.add(oid)
        values = row["values"]
        covered = {key for ref in row["evidence"] for key in ref["fields"]}
        if set(values) != covered or not covered or not covered <= FIELDS:
            raise ValueError(f"Incomplete evidence for #{oid}")
        for key, value in values.items():
            if person.get(key) not in (row["previous"].get(key), value):
                raise ValueError(f"Review new value for #{oid} {key}")
            person[key] = value
            if key in ("party_join_date", "work_start_date"):
                person[key + "_precision"] = "month"
        if "bio" in values:
            person.pop("profile_review", None)
        person["profile_evidence"] = row["evidence"]
    return data


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Atomically publish checked fields")
    args = parser.parse_args()
    original = DATA.read_bytes()
    data = apply(json.loads(original), json.loads(SEED.read_bytes()))
    validate_profiles(data)
    if args.apply:
        if original != DATA.read_bytes():
            raise ValueError("Dataset changed during import")
        write_json_atomic(DATA, data)
    elif data != json.loads(original):
        raise SystemExit("Profile seed and dataset differ. Review before using --apply.")
    print("BIO-20 profile references checked")


if __name__ == "__main__":
    main()
