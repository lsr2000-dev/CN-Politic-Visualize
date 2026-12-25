"""Export the two historical committees from the same facts used for migration."""
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from . import central_seed as cs
    from .atomic_json import write_json_atomic
else:
    import central_seed as cs
    from atomic_json import write_json_atomic

COMP = cs.TERM_COMPOSITION
OUTPUT = Path(__file__).with_name("_historical_committee_facts.json")


def gen():
    terms, actions = cs.historical_committee_facts()
    mandate_owner = {}
    by_locator = {}
    for number, action in enumerate(actions, 1):
        # Keep the existing export IDs. The seed uses mandate-based action IDs.
        action["id"] = f"cc-a{number:05d}"
        if action["kind"] == "elect":
            mid = action["mandate_id"]
            mandate_owner[mid] = action["term_id"], action["role"], action.get("officer_id")
            by_locator[action["locator"]] = mid
    return terms, actions, mandate_owner, by_locator


def reconcile(terms, actions, mandate_owner):
    """Replay actions per term and check conservation: members + alternates + departed == initial."""
    by_mid = defaultdict(list)
    for a in actions:
        by_mid[a["mandate_id"]].append(a)
    by_mid = {k: sorted(v, key=lambda a: a["effective_on"]) for k, v in by_mid.items()}

    report = {}
    for term in (18, 19):
        tid = f"cc:{term}"
        mids = [m for m, (t, _, _) in mandate_owner.items() if t == tid]
        initial = Counter()
        departed = Counter()
        promoted = 0
        for mid in mids:
            acts = by_mid[mid]
            entry = acts[0]
            if entry["kind"] != "elect":
                raise ValueError(f"Missing election for {mid}")
            role = entry["role"]
            initial[role] += 1
            for a in acts[1:]:
                if a["kind"] == "promote" and role == "alternate":
                    promoted += 1
                    role = "member"
                elif a["kind"] == "leave" and role is not None:
                    departed[role] += 1
                    role = None
                else:
                    raise ValueError(f"Invalid transition for {mid}: {a['kind']}")
        final_members = initial["member"] - departed["member"] + promoted
        final_alts = initial["alternate"] - departed["alternate"] - promoted
        report[term] = dict(initial_members=initial["member"], initial_alts=initial["alternate"],
                            departed_members=departed["member"], departed_alts=departed["alternate"],
                            promoted=promoted, final_members=final_members, final_alts=final_alts)
    return report


def main():
    terms, actions, mandate_owner, by_locator = gen()
    report = reconcile(terms, actions, mandate_owner)
    print("== committee_terms ==")
    for t in terms:
        print(f"  {t['id']} {t['start_date']}..{t['end_date']} (ordinal {t['ordinal']})")
    print(f"\n== committee_actions: {len(actions)} ==")
    kinds = Counter(a["kind"] for a in actions)
    print("  by kind:", dict(kinds))
    print("\n== per-term conservation ==")
    for term, r in report.items():
        total_initial = r["initial_members"] + r["initial_alts"]
        total_departed = r["departed_members"] + r["departed_alts"]
        total_final = r["final_members"] + r["final_alts"]
        ok = (r["initial_members"] == COMP[term]["members"] and
              r["initial_alts"] == COMP[term]["alternates"] and
              total_final == total_initial - total_departed)
        print(f"  term {term}: initial M={r['initial_members']} A={r['initial_alts']} "
              f"departed M={r['departed_members']} A={r['departed_alts']} promoted={r['promoted']} "
              f"final M={r['final_members']} A={r['final_alts']} "
              f"conservation {total_initial} = {total_final} + {total_departed} -> ok={ok}")
        if not ok:
            raise ValueError(f"Failed roster conservation for term {term}")

    # linked vs unresolved mandates
    linked = sum(1 for m, (_, _, oid) in mandate_owner.items() if oid is not None)
    unresolved = sum(1 for m, (_, _, oid) in mandate_owner.items() if oid is None)
    print(f"\nmandates total={len(mandate_owner)} linked={linked} unresolved={unresolved}")

    out = {"committee_terms": terms, "committee_actions": actions}
    write_json_atomic(OUTPUT, out)
    print(f"\nwrote {OUTPUT}")


if __name__ == "__main__":
    main()
