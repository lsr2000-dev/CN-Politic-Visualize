import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = json.loads((ROOT / "backend/app/data/dataset.json").read_text(encoding="utf-8"))

print("=== TOP-LEVEL KEYS ===")
for k, v in DATA.items():
    if isinstance(v, list):
        print(f"  {k}: list[{len(v)}]")
    elif isinstance(v, dict):
        print(f"  {k}: dict[{len(v)} keys]")
    else:
        print(f"  {k}: {v!r}")

print("\n=== OFFICER FIELDS (union) ===")
officers = DATA["officers"]
keys = set()
for o in officers:
    keys.update(o.keys())
print("  ", sorted(keys))

# sample officer
print("\n=== SAMPLE OFFICER ===")
import json as _j
print(_j.dumps(officers[0], ensure_ascii=False, indent=1)[:1500])

print("\n=== OFFICER FIELD COVERAGE ===")
n = len(officers)
for f in ["gender", "ethnicity", "birth_year", "birth_month", "birth_day", "birth_precision",
          "native_place", "party_join_date", "party_join_precision", "work_start_date",
          "work_start_precision", "education", "degree", "bio", "profile_source_id",
          "native_place_source_id"]:
    cnt = sum(1 for o in officers if o.get(f) not in (None, "", []))
    print(f"  {f}: {cnt}/{n}")

print("\n=== IDENTITIES BY TERM/ROLE ===")
ids = DATA["identities"]
print("  total identities:", len(ids))
by = Counter((i.get("term"), i.get("role")) for i in ids)
for k, v in sorted(by.items()):
    print(f"    term={k[0]} role={k[1]}: {v}")

print("\n=== CENTRAL TERMS ===")
for t in DATA.get("central_terms", []):
    print("  ", t)

print("\n=== CENTRAL TERM COMPOSITION ===")
for k, v in DATA.get("central_term_composition", {}).items():
    print("  ", k, v)

print("\n=== CENTRAL MEMBERSHIPS (term 18/19/20 counts) ===")
cm = DATA.get("central_memberships", {})
print("  officers with memberships:", len(cm))
term_counter = Counter()
type_counter = Counter()
status_counter = Counter()
total_rows = 0
for key, rows in cm.items():
    for r in rows:
        total_rows += 1
        term_counter[r.get("term")] += 1
        type_counter[r.get("type")] += 1
        status_counter[r.get("status")] += 1
print("  total rows:", total_rows)
print("  by term:", dict(term_counter))
print("  by type:", dict(type_counter))
print("  by status:", dict(status_counter))

print("\n=== CENTRAL UNLINKED ROSTER ===")
cur = DATA.get("central_unlinked_roster", {})
print("  keys:", len(cur))

print("\n=== SOURCES (sample + counts) ===")
srcs = DATA["sources"]
print("  total sources:", len(srcs))
st = Counter(s.get("source_type") for s in srcs)
print("  by source_type:", dict(st))
sc = Counter(s.get("confidence") for s in srcs)
print("  by confidence:", dict(sc))

print("\n=== TEMPORAL ===")
tmp = DATA.get("temporal", {})
if tmp:
    for k, v in tmp.items():
        if isinstance(v, list):
            print(f"  temporal.{k}: list[{len(v)}]")
        elif isinstance(v, dict):
            print(f"  temporal.{k}: dict[{len(v)}]")
        else:
            print(f"  temporal.{k}: {v!r}")
    # scope
    print("  scope keys:", [k for k in tmp if k in ("schema_version","term_id","organization_id","ordinal","coverage_start","coverage_end")])
    for k in ("schema_version","term_id","organization_id","ordinal","coverage_start","coverage_end"):
        print(f"    {k} = {tmp.get(k)}")
    for sect in ("committee_terms", "committee_actions", "resume_entries"):
        rows = tmp.get(sect, [])
        print(f"  --- {sect}: {len(rows)} rows")
        if rows:
            print("    sample:", _j.dumps(rows[0], ensure_ascii=False)[:800])
