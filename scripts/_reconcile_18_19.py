"""Reconcile the 18th/19th committee roster + changes from the seed.

Reads central_seed.HISTORICAL_ROSTERS / HISTORICAL_CHANGES / HISTORICAL_DEATHS /
HISTORICAL_NOTICES and reproduces the per-term roster, verifying count conservation
and listing every unlinked (name-only) member together with their change events.
Pure extraction — no data mutation.
"""
from collections import defaultdict
from datetime import date, timedelta

if __package__:
    from . import central_seed as cs
    from ._gen_historical_committee import gen, reconcile
else:
    import central_seed as cs
    from _gen_historical_committee import gen, reconcile

TERMS = {t["ordinal"]: t for t in cs.TERMS}
COMP = cs.TERM_COMPOSITION
DATES = {s["id"]: s["published_at"] for s in cs.HISTORICAL_SOURCES}


def prev(d):
    return (date.fromisoformat(d) - timedelta(days=1)).isoformat()


def build():
    # locator "source:ordinal" -> record
    entries = {}   # locator -> row
    order = {}     # locator -> (term, kind, ordinal, name_or_id)
    for sid, term, kind, ids in cs.historical_lists():
        for ordinal, ref in enumerate(ids, 1):
            loc = f"{sid}:{ordinal}"
            row = {"term": term, "type": kind, "start": TERMS[term]["start"],
                   "end": TERMS[term]["end"], "status": "term_ended",
                   "roster_ref": loc, "officer_id": ref if isinstance(ref, int) else None,
                   "source_name": ref if isinstance(ref, str) else None,
                   "evidence": [{"source_id": sid, "ordinal": ordinal, "scope": "election"}],
                   "changes": []}
            entries[loc] = row
            order[loc] = (term, kind, ordinal, ref)

    # changes
    for sid, changes in cs.HISTORICAL_CHANGES.items():
        day = DATES[sid]
        for scope, refs in changes.items():
            for ordinal, ref in enumerate(refs, 1):
                loc = f"{ref[0]}:{ref[1]}"
                row = entries[loc]
                row["changes"].append({"scope": scope, "date": day, "source": sid, "ordinal": ordinal})
                if scope == "promotion":
                    if row["type"] != "alternate":
                        raise ValueError(f"promotion of non-alternate {loc}")
                    row["status"] = "promoted"
                    row["end"] = prev(day)
                    row["status_date"] = day
                else:
                    row["status"] = scope
                    row["end"] = prev(day)
                    row["status_date"] = day

    # deaths
    for sid, initial, ordinal, day in cs.HISTORICAL_DEATHS:
        loc = f"{initial}:{ordinal}"
        row = entries[loc]
        row["changes"].append({"scope": "deceased", "date": day or DATES[sid],
                               "source": sid, "event_date": day})
        if day:
            row["status"] = "deceased"; row["end"] = prev(day); row["status_date"] = day
        else:
            row["status"] = "deceased"; row["status_date"] = DATES[sid]

    # notices (review only — do not change status here)
    for n in cs.HISTORICAL_NOTICES:
        for ref in n["refs"]:
            loc = f"{ref[0]}:{ref[1]}"
            entries[loc]["changes"].append({"scope": n["scope"], "date": n["published_at"],
                                            "source": n["id"], "review": True})
    return entries, order


def main():
    entries, order = build()
    report = defaultdict(list)
    for loc, row in entries.items():
        report[(row["term"], row["type"])].append(row)

    terms, actions, owners, _ = gen()
    counts = reconcile(terms, actions, owners)
    print("== per-term initial / departed / changes ==")
    for term in (18, 19):
        for kind in ("member", "alternate"):
            rows = report[(term, kind)]
            initial = len(rows)
            departed = counts[term]["departed_members" if kind == "member" else "departed_alts"]
            promoted = counts[term]["promoted"] if kind == "alternate" else 0
            linked = sum(1 for r in rows if r["officer_id"] is not None)
            unlinked = sum(1 for r in rows if r["officer_id"] is None)
            print(f"  term {term} {kind:9s}: initial={initial} (comp={COMP[term][kind+'s']}) "
                  f"linked={linked} unlinked={unlinked} promoted={promoted} departed={departed}")

    print("\n== conservation: initial - departed + promoted(as member) ==")
    for term in (18, 19):
        final_member = counts[term]["final_members"]
        final_alt = counts[term]["final_alts"]
        print(f"  term {term}: final members={final_member}, final alternates={final_alt}, "
              f"total={final_member + final_alt}")

    print("\n== unlinked names by term/role (with change events) ==")
    unlinked = []
    for (term, kind), rows in sorted(report.items()):
        for r in rows:
            if r["officer_id"] is None:
                unlinked.append((term, kind, r))
    unlinked.sort(key=lambda x: (x[0], 0 if x[1] == "member" else 1,
                                 int(x[2]["roster_ref"].split(":")[1])))
    for term, kind, r in unlinked:
        changes = "; ".join(f"{c['scope']}@{c['date']}" for c in r["changes"])
        print(f"  t{term} {kind:9s} {r['roster_ref']:8s} {r['source_name']!r:24s} [{changes}]")

    names = [r["source_name"] for _, _, r in unlinked]
    print(f"\nunlinked name-strings: {len(names)}, unique: {len(set(names))}")

    # dedup names that appear in both terms
    from collections import Counter as C
    c = C(names)
    dup = {k: v for k, v in c.items() if v > 1}
    print("names appearing >1x (cross-term):", dup)


if __name__ == "__main__":
    main()
