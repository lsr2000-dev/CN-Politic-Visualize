"""Committee UI totals, roster history, and evidence share one snapshot."""
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services.central import DATASET
from app.services.committee_evolution import committee_evolution
from app.temporal.membership import END, START
from app.temporal.query import TemporalIndex
from app.temporal.roster import roster_stats


@pytest.fixture(scope="module")
def index():
    return TemporalIndex(json.loads(DATASET.read_bytes()))


def test_all_transitions_reconcile_with_both_rosters(index):
    last = committee_evolution(index, END)
    days = {event["date"] for m in last["mandates"] for event in m["history"]}
    days |= {(date.fromisoformat(day) - timedelta(days=1)).isoformat() for day in days if day > START}
    for day in sorted(days):
        view = committee_evolution(index, day)
        rows, groups = view["mandates"], view["groups"]
        assert len(rows) == len({r["mandate_id"] for r in rows}) == 376
        assert groups["initial"] == {"member": 205, "alternate": 171}
        assert all(event["date"] <= day for r in rows for event in r["history"])
        stats = roster_stats(index, day, "", {"members": 205, "alternates": 171})
        base = index.committee(day)["counts"]
        for role in ("member", "alternate"):
            assert groups["current"][role] == base[role] == stats["current_" + role + "s"]
            assert groups["actual"][role] == stats["actual_" + role + "s"]
        assert sum(groups["departed"].values()) == base["departed"]
        assert sum(groups["current"].values()) + base["departed"] == 376
        assert view["timeline"][-1]["after"] == groups["current"]
        assert all(point["date"] <= day for point in view["timeline"])
    assert last["groups"]["actual"] == {"member": 183, "alternate": 127}
    assert sum(last["groups"]["pending"].values()) == 0


def test_timeline_changes_keep_transfer_and_exit_separate(index):
    view = committee_evolution(index, END)
    points = {p["date"]: p for p in view["timeline"]}
    july = points["2024-07-18"]
    assert july["before"] == {"member": 205, "alternate": 171}
    assert july["after"] == {"member": 205, "alternate": 167}
    assert {(e["kind"], e["before"], e["count"]) for e in july["changes"]} == {
        ("promote", "alternate", 3), ("leave", "alternate", 1), ("leave", "member", 3)}
    december = points["2024-12-10"]
    assert {(e["kind"], e["count"], e["pending"]) for e in december["changes"]} == {("leave", 1, False)}
    for p in points.values():
        if all(c["kind"] == "review" for c in p["changes"]):
            assert p["before"] == p["after"]
    public = committee_evolution(index.at_publication(END), END)
    assert all(p["date"] != "2024-12-11" for p in public["timeline"])
    assert public["timeline"][-1]["after"] == public["groups"]["current"]


def test_promotion_keeps_one_qualification_and_no_candidate_binding(disputed_data):
    index = TemporalIndex(disputed_data)
    rows = committee_evolution(index, END)["mandates"]
    promoted = [r for r in rows if any(e["kind"] == "promote" for e in r["history"])]
    assert len(promoted) == 24
    row, = [r for r in promoted if r["binding"] == "disputed"]
    assert row["roles"]["initial"] == "alternate" and row["roles"]["current"] == "member"
    assert row["name"] is row["officer_id"] is None
    assert row["binding_note"] and row["flags"] == ["disputed"]
    assert row["periods"][0]["end_date"] == "2025-10-22"
    assert row["history"][-1]["refs"][0]["ordinal"] == 6
    assert row["history"][-1]["before"] == "alternate" and row["history"][-1]["after"] == "member"


def test_review_and_missing_exit_citations(index):
    view = committee_evolution(index, END)
    rows = view["mandates"]
    missing = [r for r in rows if "missing_evidence" in r["flags"]]
    assert not missing
    for oid in (413, 419, 428, 438, 799):
        row, = [r for r in rows if r["officer_id"] == oid]
        assert row["status"] == "under_investigation" and not row["roles"]["actual"]
        assert any(e["kind"] == "review" and e["refs"] for e in row["history"])
    referenced = {ref["source_id"] for r in rows for e in r["history"] for ref in e["refs"]}
    referenced.update(r["profile_evidence"]["source_id"] for r in rows if r["profile_evidence"])
    assert {s["id"] for s in view["sources"]} == referenced
    assert {1837, 1838} <= referenced


def test_evolution_http_version_scope_and_publication():
    client = TestClient(app)
    path = "/api/v1/temporal/committee/evolution"
    params = {"as_of": "2025-10-23", "known_at": "2025-10-22"}
    before = client.get(path, params=params).json()
    after = client.get(path, params={**params, "known_at": "2025-10-23"}).json()
    assert all(s["published_at"] <= params["known_at"] for s in before["sources"])
    assert all(not r["name"] and not r["binding_note"] for r in after["mandates"])
    assert before["groups"]["current"]["alternate"] > after["groups"]["current"]["alternate"]
    empty = client.get(path, params={**params, "known_at": "2022-01-01"}).json()
    assert not empty["mandates"] and not empty["timeline"]
    assert before["timeline"][-1]["date"] < params["as_of"]
    assert after["timeline"][-1]["date"] == params["as_of"]
    assert client.get(path, params={**params, "dataset_version": "stale"}).status_code == 409
    assert client.get(path, params={**params, "term_id": "absent"}).status_code == 404
    assert client.get(path, params={"as_of": "2022-10-22"}).status_code == 422
