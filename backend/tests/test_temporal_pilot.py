"""Production data invariants and isolated counterexamples for the term 20 release."""
from collections import Counter
from datetime import date, timedelta
import json
from pathlib import Path
from unittest.mock import Mock

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services import central
from app.temporal.membership import END, ORG_START, START, legacy_memberships, segments
from app.temporal.model import legacy_snapshot, migrate, state, validate
from app.temporal.query import TemporalIndex

client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
PREFIX = "/api/v1/temporal/"


@pytest.fixture
def data():
    return json.loads(central.DATASET.read_bytes())


def test_only_twentieth_term_migrated_and_round_trip_is_repeatable(data):
    validate(data)
    assert not any(r["term"] == 20 for rows in data["central_memberships"].values() for r in rows)
    legacy = legacy_snapshot(data)
    for oid, rows in data["central_memberships"].items():
        assert [r for r in legacy["central_memberships"][oid] if r["term"] != 20] == rows
    assert legacy["central_memberships"]["129"][0]["review_date"] == "2026-11-13"
    model = data["temporal"]
    assert "2026-11-13" in json.dumps(model)
    links = {r["position_id"]: r["organization_id"] for r in model["position_versions"] if r["region_code"]}
    migrate(legacy, {k: model[k] for k in ("organization_changes", "organization_relations",
                                           "successions", "resume_entries", "documents",
                                           "committee_terms", "committee_actions")}, links)
    assert legacy == data


def test_rollback_in_an_isolated_snapshot(data, monkeypatch):
    path = Mock(spec=Path)
    path.read_text.return_value = json.dumps(legacy_snapshot(data))
    path.stat.return_value.st_mtime_ns = 1
    monkeypatch.setattr(central, "DATASET", path)
    service = central.CentralService()
    assert service.temporal() is None
    assert service.memberships == {int(k): rows for k, rows in legacy_memberships(data).items()}
    assert service.committee_stats(date.fromisoformat(END))["current_members"] == 191


def test_each_action_boundary_and_disputed_promotion(disputed_data):
    data = disputed_data
    idx = TemporalIndex(data)
    assert idx.committee(START)["counts"] == dict(member=205, alternate=171, departed=0, disputed=1)
    assert idx.committee(END)["counts"] == dict(member=191, alternate=132, departed=53, disputed=1)
    history = data["temporal"]["mandates"]
    assert len(history) == 376
    for m in history:
        if len(m["actions"]) == 1:
            continue
        action = m["actions"][-1]
        day = action["effective_on"]
        prior = (date.fromisoformat(day) - timedelta(days=1)).isoformat()
        periods = list(segments(m))
        assert [r["role"] for r in periods if state(r, prior) == "active"] == [m["actions"][0]["role"]]
        assert [r["role"] for r in periods if state(r, day) == "active"] == (
            ["member"] if action["kind"] == "promote" else [])
    conflict, = [m for m in idx.committee(END)["mandates"] if m["binding"] == "disputed"]
    assert conflict["officer_id"] is None
    assert (conflict["binding_conflict"]["before"], conflict["binding_conflict"]["after"]) == (836, 825)
    assert [p["role"] for p in conflict["periods"]] == ["alternate", "member"]
    assert not idx.officer(825, END)["memberships"] and not idx.officer(836, END)["memberships"]
    assert idx.officer(129, END)["memberships"][0]["status"] == "under_investigation"


def test_person_and_post_queries_share_exactly_the_same_tenures(data):
    idx = TemporalIndex(data)
    by_person = [t for oid in idx.people for t in idx.officer(oid, END)["tenures"]]
    by_post = [t for uid in idx.by_uid for t in idx.position(uid, END)["tenures"]]
    expected = [t for t in data["tenures"] if t["start_date"] <= END and (t["end_date"] or END) >= START]
    assert Counter(r["tenure_id"] for r in by_person) == Counter(t["id"] for t in expected)
    assert sorted(by_person, key=lambda r: r["id"]) == sorted(by_post, key=lambda r: r["id"])
    assert len(by_post) == 807
    assert sum(r["start_date"] < START for r in by_post) == 299
    assert [t["end_date"] for t in by_post if t["id"] == 2728] == ["2026-11-05"]
    assert {r["id"] for r in by_post if "before_organization" in r["issues"]} == {
        1276, 1277, 1279, 1280, 1492}
    assert not any("missing_organization" in r["issues"] for r in by_post)
    assert len({r["position_uid"] for r in by_post if "provisional_organization" in r["issues"]}) == 124


def test_provincial_registry_is_bounded_and_not_mixed_into_central_navigation(data):
    idx = TemporalIndex(data)
    province = {o["id"]: o for o in data["organizations"] if o.get("scope") == "province"}
    assert len(province) == 124
    assert not set(province).intersection(central.central_service.by_id)
    assert not any(p.get("organization_id") for p in data["positions"] if p["region_code"])
    assert idx.versions[105]["organization_id"] == "province:340000:congress"
    assert idx.versions[30]["organization_id"] == "province:340000:cppcc"
    for oid, org in province.items():
        detail = idx.organization(oid, START)
        assert detail["valid_from"] is None and detail["verification_status"] == "provisional"
        uid, = detail["positions"]
        assert idx.position(uid, END)["tenures"] == idx.organization(oid, END)["tenures"]
        assert not idx.relations(oid, END)["navigation"]
    idx.versions[30]["organization_id"] = idx.versions[105]["organization_id"]
    with pytest.raises(ValueError, match="provincial assignment"):
        validate(data)


def test_uncertain_end_dates():
    assert state(dict(start_date=START, end_date=START), START) == "active"
    month = dict(start_date=START, end_date="2024-02-29", end_precision="month")
    assert state(month, "2024-02-01") == "active"
    assert state(month, "2024-02-02") == "uncertain"
    assert state(month, "2024-03-01") == "ended"


def test_no_authority_inferred_from_directory_and_no_pre_creation_incumbents(data):
    idx = TemporalIndex(data)
    oid = "government:data"
    detail = idx.organization(oid, "2023-10-24")
    assert detail["status"] == "future" and not detail["active_tenure_ids"]
    assert not idx.relations(oid, "2023-10-24")["navigation"]
    detail = idx.organization(oid, "2023-10-25")
    assert detail["status"] == "active" and detail["changes"][0]["kind"] == "created_at"
    assert idx.relations(oid, END)["navigation"]
    assert not idx.relations(oid, "2023-10-24")["relations"]
    edge, = idx.relations(oid, "2023-10-25")["relations"]
    assert edge["from_org"] == "government:ndrc" and edge["source_id"] == 173
    assert edge["start_basis"] == "organization_window"


def test_authority_does_not_follow_directory_and_has_bidirectional_evidence(data):
    idx = TemporalIndex(data)
    edges = data["temporal"]["organization_relations"]
    assert Counter(r["kind"] for r in edges) == {
        "administrative_parent": 67, "leadership": 101, "supervision": 31, "guidance": 31,
    }
    assert not any(r["from_org"] == "party:central_committee" and r["to_org"] == "other:military"
                   for r in edges)
    for r in edges:
        for side in ("from_org", "to_org"):
            result = idx.relations(r[side], r["start_date"])
            assert r in result["relations"] and r["locator"]
            assert any(s["id"] == r["source_id"] and s["url"].startswith(("https://", "http://"))
                       for s in result["sources"])
    assert not idx.relations("government:energy", "2023-03-15")["relations"]
    assert not idx.relations("province:110000:cppcc", "2023-03-10")["relations"]
    assert idx.relations("province:110000:cppcc", "2023-03-11")["relations"][0]["kind"] == "guidance"
    assert {r["kind"] for r in idx.relations("province:110000:government", START)["relations"]} == {
        "leadership", "supervision"}
    assert not idx.relations("government:admin_bureaus", END)["relations"]


def test_fictional_parallel_edges_revision_and_education(data):
    model = data["temporal"]
    a, b = "party:central_committee", "party:politburo"
    edge = dict(id="a", from_org=a, to_org=b, kind="administrative_parent", scope="test",
                start_date=START, end_date="2024-02-29", source_id=1)
    model["organization_relations"] = [
        edge, dict(edge, id="b", from_org=b, to_org=a, start_date="2024-03-01", end_date=None),
        dict(edge, id="c", kind="guidance", end_date=None),
        dict(edge, id="d", kind="leadership", end_date=None),
    ]
    model["organization_changes"].append(dict(id="revision", organization_id=b, fields={"name": "测试"},
                                              effective_on="2024-03-01", source_id=1))
    model["resume_entries"].append(dict(id="study", officer_id=333, kind="education", reported_text="测试",
                                        start_date=START, end_date="2024-02-29", source_id=1))
    model["successions"].append(dict(id="transfer", from_org=a, to_org=b, scope="test",
                                      effective_on="2024-03-01", source_id=1))
    validate(data)
    idx = TemporalIndex(data)
    assert idx.organization(b, START)["organization"]["name"] != "测试"
    assert idx.organization(b, END)["organization"]["name"] == "测试"
    assert not idx.organization(b, START)["successions"]
    assert len(idx.organization(b, END)["successions"]) == 1
    assert idx.officer(333, END)["resume_entries"][0]["status"] == "ended"
    assert {e["id"] for e in idx.relations(b, END)["relations"]} == {"b", "c", "d"}
    edge["end_date"] = "2024-03-01"
    with pytest.raises(ValueError, match="cycle"):
        validate(data)


def test_rejects_stale_mapping_invalid_actions_and_unknown_sources(data):
    model = data["temporal"]
    row = model["position_versions"][0]
    original = row["seat_id"]
    row["seat_id"] = "another"
    with pytest.raises(ValueError, match="stale temporal"):
        validate(data)
    row["seat_id"] = original
    m = next(m for m in model["mandates"] if m["actions"][-1]["kind"] == "promote")
    action = m["actions"][-1]
    action["role"] = "alternate"
    with pytest.raises(ValueError, match="invalid promotion"):
        validate(data)
    action["role"] = "member"
    action["evidence"]["source_id"] = 999999
    with pytest.raises(ValueError, match="missing committee source"):
        validate(data)


def test_supporting_documents_do_not_infer_dates_or_disciplinary_actions(data):
    idx = TemporalIndex(data)
    early = idx.organization("government:data", "2023-08-02")
    assert early["status"] == "future" and not early["active_tenure_ids"]
    assert [r["kind"] for r in early["documents"]] == ["appointment_notice"]
    assert {r["kind"] for r in idx.organization("government:data", END)["documents"]} == {
        "appointment_notice", "inauguration"}
    assert not idx.committee("2026-06-25")["related_npc_notices"]
    report = idx.committee(END)
    candidates = {mid for notice in report["related_npc_notices"] for mid in notice["candidate_mandates"]}
    assert len(candidates) == 5
    for r in report["mandates"]:
        if r["mandate_id"] in candidates:
            assert r["status"] == "under_investigation"
            assert {ref["source_id"] for ref in r["review"]["evidence"]} <= {1837, 1838}
            assert r["role"] in {"member", "alternate"}


def test_five_http_queries_and_strict_window():
    term_routes = ("committee", "officers/333")
    org_routes = ("positions/110000:party_secretary",
                  "organizations/party:central_committee",
                  "organizations/party:central_committee/relations")
    for route in (*term_routes, *org_routes):
        for day in (START, END):
            response = client.get(PREFIX + route, params={"as_of": day})
            assert response.status_code == 200, response.text[:200]
            assert response.json()["scope"]["term_id"] == "cc:20"
    # Term endpoint defaults to cc:20 and stays inside its term window; officer
    # queries cover cc:18 through cc:20 while still rejecting dates outside it.
    assert client.get(PREFIX + "committee", params={"as_of": "2022-10-22"}).status_code == 422
    assert client.get(PREFIX + "officers/333", params={"as_of": "2022-10-22"}).status_code == 200
    assert client.get(PREFIX + "officers/333", params={"as_of": "2012-11-15"}).status_code == 200
    for route in term_routes:
        for day in ("2012-11-14", "2026-12-25"):
            assert client.get(PREFIX + route, params={"as_of": day}).status_code == 422
    assert client.get(PREFIX + "committee", params={"as_of": "2013-11-12", "term_id": "cc:18"}).status_code == 200
    assert client.get(PREFIX + "committee", params={"as_of": "2018-02-28", "term_id": "cc:19"}).status_code == 200
    assert client.get(PREFIX + "committee", params={"as_of": "2023-03-16", "term_id": "cc:18"}).status_code == 422
    # Organization facts extend back to the 2015 military reform decision.
    for route in org_routes:
        assert client.get(PREFIX + route, params={"as_of": "2015-11-23"}).status_code == 422
        assert client.get(PREFIX + route, params={"as_of": ORG_START}).status_code == 200
        assert client.get(PREFIX + route, params={"as_of": "2026-12-25"}).status_code == 422
    assert client.get(PREFIX + "committee").status_code == 422
    assert client.get(PREFIX + "officers/99999", params={"as_of": START}).status_code == 404
    assert client.get(PREFIX + "organizations/government:agencies", params={"as_of": END}).status_code == 404
