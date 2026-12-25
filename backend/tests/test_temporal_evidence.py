"""Isolated synthetic claims. No historical source is changed or reinterpreted on disk."""
from datetime import date
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

from app.core.cache import CacheLayer
from app.core.config import Settings
from app.main import create_app
from app.repositories.json_repo import JsonRepository
from app.services import central
from app.services.query import QueryService
from app.temporal.membership import END, TERM_ID
from app.temporal.model import validate
from app.temporal.query import TemporalIndex

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from scripts.replay_term20 import replay
finally:
    sys.path.pop(0)


@pytest.fixture
def data():
    return json.loads(central.DATASET.read_bytes())


def claim(key, source, field="end_reason", value="transfer", **attrs):
    row = dict(id=key, source_id=source, locator="test-" + key, verified=True, stance="support",
               subject="tenure", subject_id=1845, field=field)
    if value is not None:
        row["value"] = value
    return {**row, **attrs}


def withdrawal(key, source, previous, **attrs):
    return claim(key, source, value=None, stance="withdraw", supersedes=previous, reason="test", **attrs)


def build(data, *claims):
    data["temporal"]["field_evidence"] = list(claims)
    validate(data)
    return TemporalIndex(data)


def appointment(index, day=END):
    row = next(r for r in index.officer(364, day)["tenures"] if r["id"] == 1845)
    assert row in index.position(row["position_uid"], day)["tenures"]
    assert row in index.organization(row["organization_id"], day)["tenures"]
    return row


def test_independent_sources_revision_counterevidence_and_withdrawal(data):
    idx = build(data, claim("one", 7), claim("two", 19),
                claim("opposed", 4, stance="refute"),
                withdrawal("cancel", 5, "opposed"),
                claim("where", 6, "destination", "test destination"))
    early = appointment(idx.at_publication("2024-05-17"))
    assert early["end_source_id"] == 117 and "end_reason" not in early
    assert "field_evidence" not in early
    supported = appointment(idx.at_publication("2024-06-27"))
    assert supported["end_reason"] == "transfer"
    assert "destination" not in supported
    assert len(supported["field_evidence"]["end_reason"]["history"]) == 2
    opposed = appointment(idx.at_publication("2024-07-18"))
    assert "end_reason" not in opposed
    assert opposed["field_evidence"]["end_reason"]["status"] == "disputed"
    recovered = appointment(idx.at_publication("2025-10-23"))
    assert recovered["end_reason"] == "transfer" and "destination" not in recovered
    assert appointment(idx)["destination"] == "test destination"
    audit = idx.at_publication("2025-10-23").evidence("tenure", 1845, END)
    assert {s["id"] for s in audit["sources"]} == {111, 117, 7, 19, 4, 5}
    assert audit["fields"]["destination"]["status"] == "unknown"
    assert audit["fields"]["end_reason"]["history"][2]["superseded"]
    assert "test destination" not in json.dumps(audit)
    assert not next(t for t in data["tenures"] if t["id"] == 1845)["end_reason"]


def test_revision_and_withdrawal_precede_status_and_counts(data):
    index = build(data, claim("replace", 4, "end_date", "2023-10-27", supersedes="base", reason="test"),
                  withdrawal("remove", 5, "replace", field="end_date"))
    day = "2023-10-25"
    for cutoff, status in [("2024-07-17", "ended"), ("2024-07-18", "active"), ("2025-10-23", "uncertain")]:
        view = index.at_publication(cutoff)
        rec = appointment(view, day)
        assert rec["status"] == status
        assert (1845 in view.organization(rec["organization_id"], day)["active_tenure_ids"]) == (status == "active")
        if status == "uncertain":
            assert rec["end_date"] is None and "end_source_id" not in rec
        else:
            assert rec["end_source_id"] == (117 if status == "ended" else 4)
    assert appointment(index, day)["status"] == "uncertain"


def test_correction_and_withdrawal_reach_legacy_views(data, monkeypatch):
    index = build(data, claim("correct", 4, "end_date", "2023-10-27", supersedes="base", reason="test"),
                  withdrawal("start", 5, "base", field="start_date", subject_id=18),
                  withdrawal("binding", 4, "base", field="officer_id", subject="mandate", subject_id="cc:20:2:4"))
    read = Path.read_text
    raw = json.dumps(data)
    monkeypatch.setattr(Path, "read_text", lambda p, *a, **kw: raw if p == central.DATASET else read(p, *a, **kw))
    service = central.CentralService()
    settings = Settings(data_mode="json", environment="test", redis_url=None)
    query = QueryService(JsonRepository(central.DATASET), CacheLayer(settings), settings)
    day = date(2023, 10, 25)
    assert 1845 in {r["tenure_id"] for r in service.institution("government:state_councillors", day)["leaders"]}
    assert 1845 in {r["tenure_id"] for r in query.officer_profile(364, day)["current"]}
    assert 18 not in {r["tenure_id"] for r in query.officer_profile(3, day)["current"]}
    snapshot, _ = query.snapshot(day, ["110000"])
    assert not snapshot["regions"][0]["teams"]["party"]["members"]
    assert index.evidence("tenure", 18, END)["fields"]["start_date"]["status"] == "withdrawn"
    term20 = lambda view: [m for m in view.officer(333, END)["memberships"] if m["term_id"] == TERM_ID]
    assert term20(index.at_publication("2024-07-17"))
    assert not term20(index.at_publication("2024-07-18"))
    assert index.committee(END)["counts"]["unresolved"] == 1
    assert (service.committee(333, day) or {}).get("term") != 20
    assert not any(r["officer_id"] == 333 for r in service.committee_members(day)["members"])


def test_unverified_lead_cannot_upgrade_or_change_a_field(data):
    index = build(data, claim("lead", 1, verified=False),
                  claim("end-lead", 1, "end_date", "2024-07-18", verified=False, subject_id=904))
    field = index.evidence("tenure", 1845, END)["fields"]["end_reason"]
    assert field["status"] == "unknown" and field["value"] is None
    assert "test-lead" not in json.dumps(index.at_publication(END).evidence("tenure", 1845, END))
    assert next(t for t in index.officer(67, END)["tenures"] if t["id"] == 904)["status"] == "active"


def test_resolve_candidate_then_withdraw_without_merging_people(disputed_data):
    data = disputed_data
    target = {"subject": "mandate", "subject_id": "cc:20:3:12"}
    idx = build(data, claim("link", 6, "officer_id", 825, **target))
    earlier = idx.at_publication("2026-10-28")
    assert earlier.committee(END)["counts"]["disputed"] == 1
    assert not earlier.officer(825, END)["memberships"]
    assert idx.committee(END)["counts"]["disputed"] == 0
    assert not idx.officer(836, END)["memberships"]
    assert idx.officer(825, END)["memberships"][0]["mandate_id"] == target["subject_id"]
    idx = build(data, claim("link", 5, "officer_id", 825, **target),
                withdrawal("undo", 6, "link", field="officer_id", **target))
    assert idx.at_publication("2026-10-28").committee(END)["counts"]["disputed"] == 0
    assert idx.committee(END)["counts"]["disputed"] == 1
    assert not idx.officer(825, END)["memberships"]


def test_only_verified_revision_can_change_start_and_recompute_timeline(data):
    index = build(data, claim("date", 4, "start_date", "2023-03-15", supersedes="base", reason="test"))
    day = "2023-03-13"
    assert appointment(index.at_publication("2024-07-17"), day)["status"] == "active"
    current = index.at_publication("2024-07-18")
    assert appointment(current, day)["status"] == "future"
    timeline = current.officer(364, day)["timeline"]
    row, = [r for r in timeline if r["kind"] == "tenure" and r["record_id"] == 1845]
    assert row["status"] == "future" and row["start_date"] == "2023-03-15"


@pytest.mark.parametrize("claims", [
    [claim("x", 1)], [claim("x", 2, locator=" ")], [claim("x", 999999)],
    [claim("x", 4, "title", "bad")], [claim("x", 4, subject_id=999999)],
    [claim("x", 4, "end_date", "2023-01-01", supersedes="base", reason="test")],
    [claim("x", 4, "start_date", "2017-01-01")],
    [claim("x", 4, "officer_id", 364, subject="mandate", subject_id="cc:20:2:4",
           supersedes="base", reason="test")],
    [claim("a", 4), withdrawal("b", 7, "a")],
    [claim("a", 4), withdrawal("b", 5, "a", field="destination")],
    [claim("a", 4), withdrawal("b", 5, "a"), withdrawal("c", 6, "a")],
    [claim("a", 4), claim("b", 4, locator="test-a")],
    [withdrawal("x", 4, "absent")],
])
def test_reject_invalid_evidence(data, claims):
    with pytest.raises(ValueError, match="invalid field evidence"):
        build(data, *claims)


def test_http_and_replay_agree_on_evidence_and_visibility():
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    url = "/api/v1/temporal/evidence/"
    params = {"as_of": END, "known_at": "2023-10-23"}
    payload = client.get(url + "tenure/1845", params=params).json()
    assert payload["fields"]["end_date"]["status"] == "unknown"
    assert payload == replay(central.DATASET, payload["dataset_version"], "tenure-evidence", END, "1845", "2023-10-23")
    assert client.get(url + "tenure/1845", params={**params, "known_at": "2023-03-11"}).status_code == 404
    assert client.get(url + "tenure/missing", params=params).status_code == 404
    response = client.get(url + "mandate/cc:20:2:49", params=params)
    assert response.json()["fields"]["officer_id"]["value"] is None
    assert client.get(url + "mandate/cc:20:2:49", params={**params, "dataset_version": "stale"}).status_code == 409
