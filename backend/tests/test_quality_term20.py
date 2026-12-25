"""Regression tests for the read-only term-20 queue and cross-entry checks."""
from collections import Counter
from copy import deepcopy
from datetime import date
import json

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET, CentralService
from app.services.quality_term20 import term20_report
from app.temporal.membership import START, END
from app.temporal.query import TemporalIndex


@pytest.fixture
def app():
    return create_app(Settings(data_mode="json", redis_url=None, environment="test"))


def test_quality_endpoint_tracks_fields_and_checks_stable_ids(app):
    client = TestClient(app)
    url = "/api/v1/quality/term20"
    before = DATASET.read_bytes()
    report = client.get(url).json()
    rows = report["issues"]
    assert report["as_of"] == END
    assert len(report["categories"]) == 9
    assert len(rows) == len({r["id"] for r in rows}) == sum(c["count"] for c in report["categories"])
    assert not any(r["group"] == "consistency" for r in rows)
    assert report["checks"]["地区地图"] == 31
    counts = Counter(r["code"] for r in rows)
    assert counts["province_link"] == 124
    assert counts["start_source"] == 573 and counts["end_source"] == 243
    assert counts["review_source"] == 0 and counts["action_leave"] == 0
    assert {r["key"] for r in rows if r["code"] == "before_organization"} == {
        1276, 1277, 1279, 1280, 1492}
    assert {r["key"] for r in rows if r["priority"] == 1} == {1276, 1277, 1279, 1280, 1492}
    assert not counts["binding_conflict"]
    assert {292, 796} <= {r["key"] for r in rows if r["code"] == "profile" and "出生年待核验" in r["detail"]}
    assert all(url.startswith(("https://", "http://")) for s in report["sources"] if (url := s["url"]))
    early = client.get("/api/v1/quality/term20", params={"as_of": START}).json()
    assert early["issues"] == rows and early["dataset_version"] == report["dataset_version"]
    assert client.post("/api/v1/quality/term20").status_code == 405
    assert client.get("/api/v1/quality/term20?as_of=2022-10-22").status_code == 422
    assert DATASET.read_bytes() == before


def test_candidate_conflict_links_both_profiles(disputed_data, app):
    rows = term20_report(TemporalIndex(disputed_data), CentralService(), app.state.service,
                         date.fromisoformat(END))["issues"]
    conflict, = [r for r in rows if r["code"] == "binding_conflict"]
    assert {"officer:825", "officer:836"} <= set(conflict["links"]) and conflict["officer_id"] is None


def test_injected_mismatch_is_localized_and_evidence_can_close_a_gap(app, monkeypatch):
    data = json.loads(DATASET.read_bytes())
    model = data["temporal"]
    model["organization_relations"][0]["verified"] = False
    model["field_evidence"] = [
        dict(id="test", subject="tenure", subject_id=17, field="end_date", value="2022-10-31",
             source_id=4, locator="test", verified=True, stance="support"),
        dict(id="deny", subject="tenure", subject_id=1845, field="end_date", value="2023-10-23",
             source_id=5, locator="test", verified=True, stance="refute"),
        dict(id="withdraw", subject="tenure", subject_id=18, field="start_date", supersedes="base",
             source_id=5, locator="test", verified=True, stance="withdraw", reason="test"),
    ]
    query = app.state.service
    central = CentralService()
    day = date.fromisoformat(END)
    original = query.snapshot
    snapshot = deepcopy(original(day)[0])
    region = next(r for r in snapshot["regions"] if r["region_code"] != "110000" and r["teams"]["party"]["members"])
    region["teams"]["party"]["members"].clear()
    monkeypatch.setattr(query, "snapshot", lambda _: (snapshot, "test"))
    rows = term20_report(TemporalIndex(data), central, query, day)["issues"]
    assert any(r["group"] == "relations" and r["key"] == model["organization_relations"][0]["id"] for r in rows)
    assert any(r["group"] == "consistency" and r["key"] == region["region_code"] for r in rows)
    assert any(r["code"] == "field_end_date_disputed" and r["key"] == 1845 for r in rows)
    assert any(r["code"] == "field_start_date_withdrawn" and r["key"] == 18 for r in rows)
    assert not any(r["group"] == "tenures" and r["key"] == 18 for r in rows)
    assert not any(r["code"] == "end_source" and r["key"] == 17 for r in rows)
