"""Regression coverage for the person drawer, including unpublished and disputed records."""
import json

from fastapi.testclient import TestClient

from app.main import app
from app.services.central import DATASET
from app.services.dossier import dossier
from app.temporal.identities import is_identity_tenure
from app.temporal.membership import START, END
from app.temporal.model import validate
from app.temporal.query import TemporalIndex


def test_all_dossiers_keep_distinct_tenures_and_source_ids():
    index = TemporalIndex(json.loads(DATASET.read_bytes()))
    expected = {t["id"] for rows in index.by_person.values() for t in rows
                if not is_identity_tenure(t, index)}
    for day in (START, END):
        ids = []
        for oid in index.people:
            view = dossier(index, oid, day)
            sources = {s["id"] for s in view["sources"]}
            assert view["officer_id"] == oid and view["dataset_version"] == index.version
            for row in view["rows"] + view["alerts"] + view["identity_bands"]:
                assert all(ref["source_id"] in sources for ref in row["refs"] if "source_id" in ref)
            for row in view["rows"]:
                assert row["kind"] not in ("identity", "membership")
                if row["kind"] == "tenure":
                    ids.append(row["record_id"])
                    assert row["position_uid"] in index.by_uid and row["seat_id"]
            for band in view["identity_bands"]:
                assert band["kind"] in ("identity", "membership")
                assert band["bounds"][0] is not None
        assert len(ids) == len(set(ids)) and set(ids) == expected


def test_dispute_is_not_a_role_and_cannot_appear_before_the_transition(disputed_data, monkeypatch):
    from app.services.central import central_service
    index = TemporalIndex(disputed_data)
    monkeypatch.setattr(central_service, "temporal", lambda: index)
    client = TestClient(app)
    for oid in (825, 836):
        path = f"/api/v1/temporal/officers/{oid}/dossier"
        view = client.get(path, params={"as_of": END}).json()
        assert not view["central_mandate_linked"]
        assert not any(r["kind"] == "membership" for r in view["rows"])
        assert view["alerts"][0]["candidate_ids"] == [825, 836]
        assert {r["source_id"] for r in view["alerts"][0]["refs"]} == {3, 5}
        assert not client.get(path, params={"as_of": "2025-10-22"}).json()["alerts"]
        assert not client.get(path, params={"as_of": END, "known_at": "2025-10-22"}).json()["alerts"]
        assert client.get(path, params={"as_of": END, "dataset_version": "stale"}).status_code == 409
        # cc:18/cc:19 are now readable through the unified temporal window.
        assert client.get(path, params={"as_of": "2022-10-22"}).status_code == 200
        assert client.get(path, params={"as_of": "2012-11-14"}).status_code == 422


def test_resume_originals_and_unmapped_excerpts_do_not_duplicate_appointments():
    data = json.loads(DATASET.read_bytes())
    base = dict(officer_id=364, source_id=1, start_date="2023-03-12", end_date="2023-10-23",
                reported_text="测试经历，另有未定位经历")
    data["temporal"]["resume_entries"] = [
        dict(base, id="full", kind="work", mapping="full", tenure_ids=[1845, 952]),
        dict(base, id="part", kind="work", mapping="partial", tenure_ids=[1845], unmapped_text="未定位经历"),
        dict(base, id="school", kind="education", school="测试学校", in_service=True, start_precision="month"),
        dict(base, id="rank", kind="personal_rank", rank_code="ministerial", rank_system="test"),
        dict(base, id="unknown", kind="training", end_date=None, end_state="unknown"),
    ]
    validate(data, json.loads(DATASET.with_name("vocabulary.json").read_bytes())["ranks"])
    index = TemporalIndex(data)
    rows = dossier(index, 364, "2023-03-16")["rows"]
    resume = {r["record_id"]: r for r in rows if r["kind"] == "resume"}
    assert set(resume) == {"part", "school", "rank", "unknown"}
    assert resume["part"]["title"] == "未定位经历"
    assert resume["school"]["bounds"][:2] == ["2023-03-01", "2023-03-31"]
    assert resume["school"]["detail"]["in_service"] and resume["rank"]["rank"]
    assert resume["unknown"]["end_state"] == "unknown"
    row, = [r for r in rows if r["kind"] == "tenure" and r["record_id"] == 1845]
    assert [e["id"] for e in row["excerpts"]] == ["full", "part"]
    published = dossier(index.at_publication("2023-03-12"), 364, END)
    shown = next(r for r in published["rows"] if r["record_id"] == 1845)
    assert not shown["end_date"] and not shown["excerpts"]
    assert not any(s["id"] in (1, 117) for s in published["sources"])


def test_withdrawn_start_is_only_an_audit_record():
    data = json.loads(DATASET.read_bytes())
    data["temporal"]["field_evidence"] = [
        dict(id="withdraw", subject="tenure", subject_id=1845, field="start_date", source_id=5,
             verified=True, locator="test", stance="withdraw", supersedes="base", reason="test"),
    ]
    validate(data)
    result = dossier(TemporalIndex(data), 364, END)
    assert not any(row["record_id"] == 1845 for row in result["rows"])
    field = next(a for a in result["alerts"] if a["record_id"] == 1845)["fields"]["start_date"]
    assert field["status"] == "withdrawn" and field["history"][0]["superseded"]
    assert {5, 111} <= {s["id"] for s in result["sources"]}
