"""Regression coverage for the 2026-12-24 functional-correctness review."""
from __future__ import annotations

import json
from copy import deepcopy

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET, CentralService
from app.temporal.membership import END
from app.temporal.query import TemporalIndex


def build_client() -> TestClient:
    return TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))


client = build_client()


def test_corrected_official_birth_years_are_visible_with_evidence():
    expected = {516: (1942, 9, 1667), 581: (1961, 7, 1668), 207: (1950, 8, 1669),
                618: (1954, 5, 1670), 255: (1962, 6, 1671), 472: (1964, 11, 1672)}
    for oid, (year, month, source_id) in expected.items():
        officer = client.get(f"/api/v1/officers/{oid}").json()["officer"]
        assert (officer["birth_year"], officer["birth_month"], officer["birth_year_verified"]) == (year, month, True)
        ref, = [r for r in officer["profile_evidence"] if "birth_year" in r["fields"]]
        assert ref["source_id"] == source_id and ref["locator"]
        assert ref["source"]["url"].startswith("https://")

    profile = client.get("/api/v1/officers/516", params={"date": END}).json()
    assert profile["status"] == "left"
    assert profile["officer"]["birth_year"] == 1942
    directory = client.get("/api/v1/directory", params={"q": "温家宝", "date": END}).json()["items"]
    assert directory[0]["birth_year"] == 1942 and directory[0]["source_count"] > 0


def test_unsupported_legacy_birth_year_is_not_exposed_as_fact():
    # An unresolved traditional-glyph duplicate has never had assessment evidence.
    response = client.get("/api/v1/officers/825")
    assert response.status_code == 200
    officer = response.json()["officer"]
    assert officer["birth_year"] is None
    assert officer["birth_year_verified"] is False
    row = next(item for item in client.get("/api/v1/directory", params={"q": "王庭凯", "date": END}).json()["items"]
               if item["officer_id"] == 825)
    assert row["birth_year"] is None and row["birth_year_verified"] is False

    quality = client.get("/api/v1/quality").json()
    flagged = {row["key"] for row in quality["rows"]
               if row["group"] == "people" and "出生年待核验" in row["issues"]}
    assert len(flagged) > 100 and {"825", "292", "796"} <= flagged


def test_alias_views_expose_same_tenure_without_counting_twice():
    central = CentralService()
    for oid, name, tid in (
        ("government:state_office", "吴政隆", 941),
        ("other:cyber_office", "庄荣文", 826),
    ):
        detail = central.institution(oid, __import__("datetime").date(2026, 12, 24))
        assert detail["verification_status"] == "provisional"
        assert detail["leader"]["name"] == name and detail["leader"]["tenure_id"] == tid
        assert tid in {x["tenure_id"] for x in detail["history"]}

    state_office = client.get("/api/v1/temporal/organizations/government:state_office",
                              params={"as_of": END}).json()
    assert state_office["active_tenure_ids"] == [941]
    assert any("government:secretary" in uid for uid in state_office["active_positions"])
    graph = client.get("/api/v1/temporal/organization-graph", params={"as_of": END}).json()
    node = next(row for row in graph["nodes"] if row["id"] == "government:state_office")
    assert [row["tenure_id"] for row in node["assignments"]] == [941]
    overview = client.get("/api/v1/central/overview", params={"date": END}).json()
    # The two mapping gaps are closed. Yu's customs tenure now correctly ends
    # with his confirmed death, so his former post is a real recorded gap.
    # Disciplinary departures from 2025-10/2026-10 are also closed without
    # inventing successors, leaving those posts explicitly missing.
    assert overview["coverage"]["missing"] == 33


def test_official_obituary_resolves_yu_jianhua_death_across_entry_points():
    directory = client.get("/api/v1/directory", params={"q": "俞建华", "date": END}).json()["items"][0]
    assert directory["status"] == "deceased" and directory["status_label"] == "病逝"
    assert directory["central_committee"]["status"] == "deceased"
    assert directory["current_title"] == "海关总署署长" and directory["end_date"] == "2024-12-10"
    assert directory["source_count"] >= 1
    legacy = client.get("/api/v1/central/committee",
                        params={"officer_id": 383, "date": "2024-12-10"}).json()["committee"]
    assert legacy["status"] == "deceased" and legacy["status_label"] == "已故"
    assert "该官员已故" in legacy["status_note"]
    temporal = client.get("/api/v1/temporal/officers/383", params={"as_of": END}).json()
    mandate = temporal["memberships"][0]
    assert mandate["status"] == "deceased" and mandate["periods"][-1]["end_date"] == "2024-12-09"
    assert mandate["actions"][-1]["effective_on"] == "2024-12-10"
    assert mandate["actions"][-1]["evidence"]["source_id"] == 1673
    assert "issues" not in mandate and "claimed_status" not in mandate
    tenure = next(t for t in temporal["tenures"] if t["id"] == 1069)
    assert tenure["end_date"] == "2024-12-10" and tenure["end_source_id"] == 1673
    dossier = client.get("/api/v1/temporal/officers/383/dossier", params={"as_of": END}).json()
    membership = next(band for band in dossier["identity_bands"] if band["kind"] == "membership")
    assert any(ref.get("source_id") == 1673 and ref.get("locator") for ref in membership["refs"])
    assert any(source["id"] == 1673 for source in dossier["sources"])
    assert client.get("/api/v1/officers/383", params={"date": END}).json()["officer"]["is_deceased"] is True
    assert {e["event_type"] for e in client.get("/api/v1/officers/383", params={"date": END}).json()["events"]} == {"deceased"}
    stats = client.get("/api/v1/central/institutions/party:central_committee",
                       params={"date": "2026-11-16"}).json()["committee_stats"]
    assert stats["deceased_members"] == 1 and stats["unverified_exit_members"] == 0
    before = client.get("/api/v1/temporal/committee", params={"as_of": "2024-12-09"}).json()["counts"]
    after = client.get("/api/v1/temporal/committee", params={"as_of": "2024-12-10"}).json()["counts"]
    assert before["member"] - after["member"] == 1


def test_unverified_exit_still_cannot_become_a_definitive_death():
    # Generic guard: remove the official evidence in an isolated copy. The
    # resulting unevidenced assertion must remain explicitly pending.
    data = deepcopy(json.loads(DATASET.read_bytes()))
    mandate = next(m for m in data["temporal"]["mandates"] if m["id"] == "cc:20:2:156")
    leave = next(action for action in mandate["actions"] if action["kind"] == "leave")
    leave.pop("evidence")
    leave["verification"] = "unverified"
    leave["effective_on"] = "2024-12-11"
    row, = TemporalIndex(data).officer(383, END)["memberships"]
    assert row["status"] == "review_pending" and row["claimed_status"] == "deceased"
    assert row["issues"] == ["missing_exit_evidence"]


def test_directory_last_role_is_the_one_that_ended_last():
    qin = client.get("/api/v1/directory", params={"q": "秦刚", "date": END}).json()["items"][0]
    assert qin["current_title"] == "国务委员"
    assert qin["end_date"] == "2023-10-23"
    wrong = []
    tenures_by_officer: dict[int, list[dict]] = {}
    for tenure in json.loads(DATASET.read_bytes())["tenures"]:
        tenures_by_officer.setdefault(tenure["officer_id"], []).append(tenure)
    page = 1
    while True:
        body = client.get("/api/v1/directory", params={"page": page, "page_size": 200, "date": END}).json()
        for item in body["items"]:
            if item["status"] in {"active", "review_pending"} or not item["end_date"]:
                continue
            tenures = [t for t in tenures_by_officer[item["officer_id"]] if t.get("end_date")]
            if tenures and item["end_date"] != max(t["end_date"] for t in tenures):
                wrong.append(item["officer_id"])
        if page * 200 >= body["total"]:
            break
        page += 1
    assert not wrong


def test_verified_claims_have_a_source_and_repaired_links_are_reachable_candidates():
    data = json.loads(DATASET.read_bytes())
    for org in data["organizations"]:
        if org.get("verification_status") == "verified":
            assert org.get("source_id") or org.get("creation_source_id")
    assert next(org for org in data["organizations"]
                if org["id"] == "government:state_office")["verification_status"] == "provisional"
    sources = {source["id"]: source for source in data["sources"]}
    assert "602b1dd1f6854968b1bcd89d9cd287f7" in sources[1532]["url"]
    assert sources[1532]["url"].startswith("https://")
    assert sources[1664]["url"].startswith("http://www.mod.gov.cn/")
    assert next(o for o in data["officers"] if o["id"] == 1098)["native_place"] == "吉林省怀德县"


def test_search_reports_total_and_matches_traditional_variant_as_candidate():
    result = client.get("/api/v1/officers", params={"q": "李", "limit": 12})
    assert result.status_code == 200 and len(result.json()) == 12
    assert result.headers["x-total-count"] == "85"
    result = client.get("/api/v1/officers", params={"q": "王庭凯", "limit": 12})
    assert result.headers["x-total-count"] == "2"
    assert {row["id"] for row in result.json()} == {825, 836}
    assert any("王庭凯" in row.get("aliases", []) for row in result.json())


def test_plenum_date_and_resume_coverage_are_not_data_cutoff():
    meta = client.get("/api/v1/meta").json()
    assert meta["dataset"]["coverage_end"] == END
    assert meta["dataset"]["plenum_date"] == "2026-10-29"
    assert client.get("/api/v1/coverage").json()["plenum_date"] == "2026-10-29"
    dossier = client.get("/api/v1/temporal/officers/516/dossier", params={"as_of": END}).json()
    assert dossier["resume_coverage"] == {"covered_officers": 63, "total_officers": 1150}
    assert dossier["rows"] == []
