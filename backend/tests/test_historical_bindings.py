"""Historical exports must round-trip the published roster by source position."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import sys

import pytest

from app.services.central import DATASET
from app.temporal.committees import EXIT

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from scripts import central_seed as seed
    from scripts import _gen_historical_committee as export
    from scripts import _reconcile_18_19 as audit
finally:
    sys.path.pop(0)


def test_all_legacy_positions_and_transitions_match_export():
    data = json.loads(DATASET.read_bytes())
    terms, actions, owners, locators = export.gen()
    assert json.loads(export.OUTPUT.read_bytes()) == {
        "committee_terms": terms, "committee_actions": actions,
    }
    assert len(actions) == len({a["id"] for a in actions}) == 821
    by_position = defaultdict(list)
    for action in actions:
        by_position[action["locator"]].append(action)
    rows = defaultdict(list)
    for section in ("central_memberships", "central_unlinked_roster"):
        for key, group in data[section].items():
            oid = int(key) if section == "central_memberships" else None
            for row in group:
                if row["term"] in (18, 19):
                    rows[row["roster_ref"]].append((oid, row))

    checked, _ = audit.build()
    assert rows.keys() == by_position.keys() == checked.keys() == locators.keys()
    assert len(rows) == len(owners) == 752
    for loc, records in rows.items():
        (oid, first), *later = sorted(records, key=lambda pair: pair[1]["start"])
        term = first["term"]
        mid = f"cc:{term}:{loc}"
        assert checked[loc]["officer_id"] == oid
        assert locators[loc] == mid
        assert owners[mid] == (f"cc:{term}", first["type"], oid)
        election, *changes = sorted(by_position[loc], key=lambda a: a["effective_on"])
        assert election["kind"] == "elect" and election["effective_on"] == first["start"]
        assert election["source_id"] == first["evidence"][0]["source_id"]
        assert all(row_oid == oid and row.get("replacement") for row_oid, row in later)
        expected = []
        for _, row in sorted(records, key=lambda pair: pair[1]["start"]):
            if row["status"] == "term_ended":
                continue
            kind = "promote" if row["status"] == "promoted" else "leave"
            reason = row["status"] if kind == "leave" else None
            expected.append((kind, reason, row["status_date"], row["evidence"][-1]["source_id"]))
        assert all(a["mandate_id"] == mid and "officer_id" not in a for a in changes)
        assert [(a["kind"], a.get("reason"), a["effective_on"], a["source_id"])
                for a in changes] == expected, loc
    assert Counter(t for t, _, oid in owners.values() if oid) == {"cc:18": 371, "cc:19": 370}
    assert all(a["reason"] in EXIT for a in actions if a["kind"] == "leave")
    totals = export.reconcile(terms, actions, owners)
    assert (totals[18]["promoted"], totals[18]["departed_members"]) == (19, 19)
    assert (totals[19]["promoted"], totals[19]["departed_members"]) == (5, 5)


def test_equal_labels_never_create_bindings(monkeypatch):
    refs = seed.HISTORICAL_ROSTERS[22].copy()
    refs[1] = refs[2] = "金东寒"
    monkeypatch.setitem(seed.HISTORICAL_ROSTERS, 22, refs)
    _, _, owners, _ = export.gen()
    assert owners["cc:18:22:2"][2] is owners["cc:18:22:3"][2] is None
    assert owners["cc:18:22:128"][2] == owners["cc:19:24:45"][2] == 882


def test_reject_duplicate_officer_across_roles_within_term(monkeypatch):
    refs = seed.HISTORICAL_ROSTERS[22].copy()
    refs[1] = seed.HISTORICAL_ROSTERS[21][0]
    monkeypatch.setitem(seed.HISTORICAL_ROSTERS, 22, refs)
    with pytest.raises(ValueError, match="Repeated officer"):
        seed.historical_committee_facts()

