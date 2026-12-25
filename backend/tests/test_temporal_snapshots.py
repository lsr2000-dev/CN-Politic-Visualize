"""Pinning, date precision and publication boundaries in the actual term-20 package."""
from copy import deepcopy
import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient
import pytest

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET
from app.temporal.membership import END, START
from app.temporal.query import TemporalIndex
from app.temporal.time_rules import bounds, overlap, state

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
try:
    from scripts.replay_term20 import replay
finally:
    sys.path.pop(0)

client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
BASE = "/api/v1/temporal/"


@pytest.fixture(scope="module")
def idx():
    return TemporalIndex(json.loads(DATASET.read_bytes()))


def test_closed_and_unresolved_bounds():
    assert bounds("2024-02-01", "month") == ("2024-02-01", "2024-02-29")
    assert bounds("2023-02-14", "month") == ("2023-02-01", "2023-02-28")
    year = dict(start_date="2023-02-01", start_precision="year", end_date="2024-02-29", end_precision="month")
    assert state(year, "2022-12-31") == "future"
    assert state(year, "2023-11-01") == "uncertain"
    assert state(year, "2023-12-31") == state(year, "2024-02-01") == "active"
    assert state(year, "2024-02-02") == "uncertain"
    assert state(year, "2024-03-01") == "ended"
    assert state({"end_date": START}, START) == "uncertain"
    assert state({"end_date": START}, END) == "ended"
    assert state({"start_date": START, "end_state": "unknown"}, END) == "uncertain"
    assert state({"start_date": START, "end_state": "open"}, END) == "active"
    assert overlap({"start_date": END}) and overlap({"end_date": START})
    assert not overlap({"end_date": "2022-10-22"})
    for row in [dict(start_date=END, end_date=START), dict(start_date="2023-02-29"),
                dict(start_date=START, end_state="bounded"), dict(end_date=END, end_state="open")]:
        with pytest.raises(ValueError):
            state(row, END)


@pytest.mark.parametrize("path", [
    "officers/364", "positions/110000:party_secretary", "organizations/government:data",
    "organizations/government:data/relations", "committee",
])
def test_pin_across_http_queries(idx, path):
    params = {"as_of": END, "known_at": "2023-06-01", "dataset_version": idx.version}
    response = client.get(BASE + path, params=params)
    assert response.status_code == 200
    payload = response.json()
    assert all(payload[k] == v for k, v in params.items())
    assert payload["basis"] == "published_evidence"
    mismatch = client.get(BASE + path, params={**params, "dataset_version": "old"})
    assert mismatch.status_code == 409
    assert mismatch.json()["detail"]["current"] == idx.version
    assert client.get(BASE + path, params={**params, "known_at": "invalid"}).status_code == 422


def test_later_exit_is_hidden_before_deriving_status(idx):
    def appointment(cutoff):
        view = idx.at_publication(cutoff)
        t = next(t for t in view.officer(364, "2023-10-24")["tenures"] if t["id"] == 1845)
        assert t in view.position(t["position_uid"], "2023-10-24")["tenures"]
        assert t in view.organization(t["organization_id"], "2023-10-24")["tenures"]
        return t
    early = appointment("2023-10-23")
    assert early["end_date"] is None and early["status"] == "active"
    assert "end_source_id" not in early and "end_reason" not in early
    late = appointment("2023-10-24")
    assert late["end_date"] == "2023-10-23" and late["status"] == "ended"
    assert late["end_source_id"] == 117
    assert appointment(None)["end_date"] == late["end_date"]
    assert idx.known_at is None


def test_evidence_dates_do_not_leak_later_roles_profiles_or_reviews(idx):
    before = idx.at_publication("2022-10-21").committee(END)
    assert before["mandates"] == [] and before["counts"]["member"] == 0
    early = idx.at_publication("2022-10-22")
    result = early.committee(END)
    assert (result["counts"]["member"], result["counts"]["alternate"]) == (205, 171)
    entry = next(m for m in result["mandates"] if m["mandate_id"] == "cc:20:2:49")
    assert entry["officer_id"] is None and "profile_evidence" not in entry
    assert not early.officer(960, END)["memberships"]
    assert idx.at_publication("2025-03-05").officer(960, END)["memberships"]
    assert not any("binding_conflict" in r or "candidate_officer_id" in r for r in result["mandates"])
    assert not idx.at_publication("2024-03-28").officer(836, END)["memberships"]
    assert idx.at_publication("2024-03-29").officer(836, END)["memberships"][0]["role"] == "alternate"
    assert idx.at_publication("2025-10-23").committee(END)["counts"]["disputed"] == 0
    assert idx.at_publication("2025-10-23").officer(836, END)["memberships"][0]["role"] == "member"
    for cutoff, status in [("2024-06-26", "active"), ("2024-06-27", "under_investigation")]:
        view = idx.at_publication(cutoff)
        rec, = [m for m in view.officer(364, "2023-09-01")["memberships"] if m["term_id"] == "cc:20"]
        assert rec["status"] == status
    # The official obituary is dated 2024-12-11 and records death on 12-10.
    # Before publication the member is still counted; from publication onward
    # the reviewed evidence supports the dated departure.
    early = idx.at_publication("2024-12-10").officer(383, END)["memberships"]
    assert early[0]["role"] == "member" and early[0]["periods"][-1]["end_date"] is None
    rec, = idx.at_publication("2024-12-11").officer(383, END)["memberships"]
    assert rec["role"] is None and rec["periods"][-1]["end_date"] == "2024-12-09"
    assert rec["status"] == "deceased" and rec["actions"][-1]["evidence"]["source_id"] == 1673


def test_public_cutoff_filters_secondary_sources_even_after_exit(idx):
    for cutoff in (START, "2023-03-12", "2024-07-18", END):
        view = idx.at_publication(cutoff)
        for group in view.by_person.values():
            for row in group:
                assert all(v in view.sources for k, v in row.items() if k.endswith("source_id") and v is not None)
    original = next(t for t in idx.officer(67, END)["tenures"] if t["id"] == 904)
    assert original["previous_source_id"] == 1
    assert "previous_source_id" not in next(t for t in view.officer(67, END)["tenures"] if t["id"] == 904)


def test_secondary_source_appears_only_on_its_own_publication_date():
    data = json.loads(DATASET.read_bytes())
    next(r for r in data["tenures"] if r["id"] == 1845)["previous_source_id"] = 4
    index = TemporalIndex(data)
    for cutoff in ("2024-07-17", "2024-07-18"):
        view = index.at_publication(cutoff)
        person = view.officer(364, END)["tenures"]
        record = next(r for r in person if r["id"] == 1845)
        assert record["end_source_id"] == 117
        assert record.get("previous_source_id") == (4 if cutoff == "2024-07-18" else None)
        assert record in view.position(record["position_uid"], END)["tenures"]
        assert record in view.organization(record["organization_id"], END)["tenures"]


def test_publication_day_is_distinct_from_observation_and_import(idx):
    early = idx.at_publication("2023-08-01").organization("government:data", "2023-08-01")
    assert not early["documents"] and early["status"] == "uncertain" and not early["changes"]
    doc, = idx.at_publication("2023-08-02").organization("government:data", "2023-08-01")["documents"]
    assert doc["observed_on"] == "2023-07-28"
    assert doc["tenure_id"] == 1492 and doc["officer_id"] == 490
    assert "retrieved_at" not in doc["source"]
    assert not idx.at_publication("2023-03-19").relations("government:energy", END)["relations"]
    edge, = idx.at_publication("2023-03-20").relations("government:energy", END)["relations"]
    assert edge["source_id"] == 173
    assert not idx.at_publication(END).position("110000:party_secretary", END)["tenures"]


def test_cutoff_never_restores_earlier_terms_or_anticipates_inauguration(idx):
    eligible = {t["id"] for rows in idx.by_post.values() for t in rows}
    for cutoff in ("2013-05-02", "2017-10-25", START, "2023-07-28", END):
        view = idx.at_publication(cutoff)
        assert view.by_post.keys() <= idx.by_post.keys()
        assert {t["id"] for rows in view.by_person.values() for t in rows} <= eligible
    assert not idx.at_publication("2023-10-24").relations("government:data", END)["relations"]
    assert idx.at_publication("2023-10-25").relations("government:data", END)["relations"]


def test_replay_corresponds_to_content_not_filename(idx):
    assert replay(DATASET, idx.version, "committee", END, known_at=START) == idx.at_publication(START).committee(END)
    assert replay(DATASET, idx.version, "officer", END, "364") == idx.officer(364, END)
    changed = deepcopy(json.loads(DATASET.read_bytes()))
    changed["meta"]["id"] = "other-version"
    with pytest.raises(ValueError, match="dataset_version_mismatch"):
        replay(DATASET, TemporalIndex(changed).version, "committee", END)
    with pytest.raises(ValueError, match="coverage"):
        replay(DATASET, idx.version, "committee", "2022-10-22")
