"""Only exercise synthetic additions on fresh, in-memory snapshots."""
import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET, CentralService
from app.services.committee_evolution import committee_evolution
from app.temporal.membership import END, START, TERM_ID, legacy_memberships
from app.temporal.model import validate
from app.temporal.query import TemporalIndex


def action(key, day, kind, mid="m1", tid="test:1", source=2, **extra):
    return dict(id=key, mandate_id=mid, kind=kind, effective_on=day, source_id=source,
                locator=key, term_id=tid, **extra)


@pytest.fixture
def data():
    result = json.loads(DATASET.read_bytes())
    model = result["temporal"]
    model["committee_terms"] = [
        dict(id="test:1", organization_id="party:secretariat", ordinal=1,
             start_date="2023-01-01", end_date="2023-12-31", source_id=2, locator="test"),
        dict(id="test:2", organization_id="party:secretariat", ordinal=2,
             start_date="2024-01-01", source_id=117, locator="test")]
    model["committee_actions"] = [
        action("first", "2023-01-01", "elect", role="alternate", officer_id=333),
        action("pause", "2023-02-01", "suspend"),
        action("up", "2023-03-01", "promote", role="member"),
        action("return", "2023-04-01", "resume"),
        action("exit", "2023-05-01", "leave", reason="recalled", source=117),
        action("fill", "2023-05-01", "by_elect", "m2", role="member", replaces_id="m1"),
        action("appoint", "2023-05-01", "appoint", "m3", role="member", officer_id=364),
        action("add", "2023-06-01", "co_opt", "m4", role="alternate"),
        action("next", "2024-01-01", "reelect", "m5", "test:2", role="member", officer_id=364)]
    return result


def test_independent_terms_and_continuous_qualification(data):
    validate(data)
    idx = TemporalIndex(data)
    for day, member, alternate, departed, paused in [
        ("2022-12-31", 0, 0, 0, 0), ("2023-02-01", 0, 1, 0, 1),
        ("2023-03-01", 1, 0, 0, 1), ("2023-04-01", 1, 0, 0, 0),
        ("2023-05-01", 2, 0, 1, 0), ("2023-12-31", 2, 1, 1, 0),
        ("2024-01-01", 0, 0, 4, 0)]:
        view = idx.committee(day, "test:1")
        counts = view["counts"]
        assert (counts["member"], counts["alternate"], counts["departed"]) == (member, alternate, departed)
        assert view["suspended_count"] == paused
        assert len(view["mandates"]) == member + alternate + departed
    assert view["counts"]["unresolved"] == 2 and not view["related_npc_notices"]
    assert view["mandates"][0]["periods"] == [
        dict(role="alternate", start_date="2023-01-01", end_date="2023-02-28"),
        dict(role="member", start_date="2023-03-01", end_date="2023-04-30")]
    assert idx.committee("2024-01-01", "test:2")["counts"]["member"] == 1
    rows = [m for m in idx.officer(364, END)["memberships"] if m["term_id"].startswith("test:")]
    assert [m["status"] for m in rows] == ["term_ended", "active"]
    assert rows[0]["periods"][0]["end_date"] == "2023-12-31"
    assert idx.committee(END)["counts"]["member"] == 191


def test_evolution_independent_terms_and_duty(data):
    idx = TemporalIndex(data)
    def get(day):
        return committee_evolution(idx, day, "test:1")

    paused = get("2023-03-01")
    assert paused["groups"]["actual"]["member"] == 0
    assert paused["mandates"][0]["status"] == "suspension"
    assert get("2023-04-01")["groups"]["actual"]["member"] == 1
    changes = get("2023-05-01")
    assert len(changes["mandates"]) == 3
    assert changes["mandates"][1]["history"][0]["replaces_id"] == "m1"
    assert changes["mandates"][1]["binding"] == "unresolved"
    assert changes["groups"]["initial"] == {"member": 0, "alternate": 1}
    assert get("2023-12-31")["groups"]["departed"]["member"] == 1
    ended = get("2024-01-01")
    assert len(ended["terms"]) == 3
    assert ended["mandates"][-1]["history"][-1]["kind"] == "term_ended"
    assert ended["timeline"][-1]["date"] == "2024-01-01"
    assert ended["timeline"][-1]["before"] == get("2023-12-31")["groups"]["current"]
    assert ended["timeline"][-1]["after"] == {"member": 0, "alternate": 0}
    assert changes["timeline"][-1]["after"] == changes["groups"]["current"]
    assert sum(ended["groups"]["departed"].values()) == 4
    assert committee_evolution(idx, "2024-01-01", "test:2")["groups"]["initial"]["member"] == 1


def test_continuations_on_imported_promotion(data):
    original = legacy_memberships(data)
    data["temporal"]["committee_actions"].extend([
        action("pause2", "2024-08-01", "suspend", "cc:20:3:1", TERM_ID, source=117),
        action("return2", "2024-09-01", "resume", "cc:20:3:1", TERM_ID),
        action("exit2", "2024-10-01", "leave", "cc:20:3:1", TERM_ID, reason="terminated")])
    validate(data)
    idx = TemporalIndex(data)
    row, = [m for m in idx.committee(END)["mandates"] if m["mandate_id"] == "cc:20:3:1"]
    assert row["status"] == "terminated" and len(row["actions"]) == 5
    assert row["periods"][-1]["end_date"] == "2024-09-30"
    assert idx.committee(END)["counts"]["member"] == 190
    assert legacy_memberships(data) == original


def test_publication_does_not_skip_missing_steps(data):
    data["temporal"]["committee_actions"][1]["source_id"] = 117
    validate(data)
    idx = TemporalIndex(data)
    early = idx.at_publication("2023-10-23")
    assert "test:2" not in early.committees
    before = early.committee(END, "test:1")["mandates"]
    assert len(before[0]["actions"]) == 1
    assert "replaces_id" not in before[1]["actions"][0]
    after = idx.at_publication("2023-10-24").committee(END, "test:1")["mandates"]
    assert len(after[0]["actions"]) == 5 and after[1]["actions"][0]["replaces_id"] == "m1"


@pytest.mark.parametrize("extra", [
    action("x", "2023-05-02", "resume"), action("x", "2023-03-02", "suspend"),
    action("x", "2023-01-02", "resume"), action("x", "2023-01-02", "leave", reason="recalled"),
    action("x", "2023-02-01", "change_role", role="member"),
    action("x", "2023-01-03", "appoint", "other", role="member", officer_id=333),
    action("x", "2023-01-03", "by_elect", "other", role="member", replaces_id="m1"),
    action("x", "2024-01-01", "leave", "m2", reason="dismissed"),
    action("x", "2023-09-01", "leave", "m2", reason="unknown"),
    action("x", "2023-09-01", "leave", "m2", "test:2", reason="resigned"),
])
def test_invalid_chains(data, extra):
    data["temporal"]["committee_actions"].append(extra)
    with pytest.raises(ValueError, match="invalid committee"):
        validate(data)


def test_terms_must_not_overlap(data):
    data["temporal"]["committee_terms"][1]["start_date"] = "2023-12-31"
    with pytest.raises(ValueError, match="overlapping terms"):
        validate(data)


def test_term_selection_http():
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    url = "/api/v1/temporal/committee?as_of=2024-07-18"
    assert client.get(url + "&term_id=missing").status_code == 404
    assert client.get(url + "&term_id=cc:20").json() == client.get(url).json()


def test_v1_projects_continuous_actions_and_unlinked_vacancy(data, monkeypatch):
    data["temporal"]["committee_actions"].extend([
        action("a", "2024-08-01", "suspend", "cc:20:3:1", TERM_ID),
        action("b", "2024-09-01", "resume", "cc:20:3:1", TERM_ID),
        action("c", "2024-10-01", "leave", "cc:20:3:1", TERM_ID, reason="recalled"),
        action("d", "2024-10-01", "by_elect", "unlinked", TERM_ID, role="member", replaces_id="cc:20:3:1"),
        action("e", "2024-11-01", "leave", "unlinked", TERM_ID, reason="terminated"),
    ])
    validate(data)
    idx = TemporalIndex(data)
    service = CentralService()
    monkeypatch.setattr(service, "_temporal", idx)
    for month, status in [(8, "suspension"), (9, "active"), (10, "recalled"), (11, "recalled")]:
        day = date(2024, month, 1)
        stats = service.committee_stats(day)
        counts = idx.committee(day.isoformat())["counts"]
        assert (stats["current_members"], stats["current_alternates"]) == (counts["member"], counts["alternate"])
        assert stats["initial_members"] == 205
        if month == 8:
            paused = stats["actual_members"]
        if month == 9:
            assert stats["actual_members"] == paused + 1
        roster = service.committee_members(day)["members"]
        badge = service.committee(818, day)
        assert next(r for r in roster if r["officer_id"] == 818)["status"] == badge["status"] == status
        assert next(r for r in service.committee_alternates(day)["members"]
                    if r["officer_id"] == 818)["status"] == "promoted"
        unknown = [r for r in roster if r["officer_id"] is None]
        if month >= 10:
            row, = unknown
            assert row["roster_ref"] == "unlinked" and not row["initial"]
            assert row["status"] == ("active" if month == 10 else "terminated")
        else:
            assert not unknown


def test_legacy_person_and_roster_agree_on_membership_and_review_boundaries():
    service = CentralService()
    idx = service.temporal()
    boundaries = {START, END}
    for m in idx.model["mandates"]:
        boundaries.update(a["effective_on"] for a in m["actions"])
        if review := m.get("review"):
            boundaries.add(review["start_date"])
            boundaries.update(idx.sources[r["source_id"]]["published_at"] for r in review["evidence"])
    for day in sorted(boundaries | {(date.fromisoformat(d) - timedelta(days=1)).isoformat() for d in boundaries}):
        if not START <= day <= END:
            continue
        on = date.fromisoformat(day)
        snapshot = idx.committee(day)
        stats = service.committee_stats(on)
        assert stats["current_members"] == snapshot["counts"]["member"]
        assert stats["current_alternates"] == snapshot["counts"]["alternate"]
        roster = {(r["officer_id"], r["type"]): r["status"]
                  for section in (service.committee_members(on), service.committee_alternates(on))
                  for r in section["members"]}
        for mandate in snapshot["mandates"]:
            if mandate["binding"] != "linked":
                continue
            oid = mandate["officer_id"]
            badge = service.committee(oid, on)
            assert badge["type"] == mandate["periods"][-1]["role"]
            assert badge["status"] == roster[oid, badge["type"]], (day, oid)
            assert badge["label"].startswith("原") == (mandate["role"] is None)
