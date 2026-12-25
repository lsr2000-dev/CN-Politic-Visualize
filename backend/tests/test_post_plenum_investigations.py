"""The 11 first-time central-cadre investigation notices after the 2026 plenum."""
from __future__ import annotations

import json
from collections import Counter

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET


EXPECTED = [
    ("2026-10-31", "傅成玉", 1135),
    ("2026-11-06", "余艳红", 495),
    ("2026-11-13", "王忠林", 129),
    ("2026-11-22", "谢军", 1136),
    ("2026-11-24", "陈吉宁", 5),
    ("2026-12-02", "沈晓明", 135),
    ("2026-12-06", "孟庆丰", 1137),
    ("2026-12-12", "卢小青", 1138),
    ("2026-12-16", "邱江", 1139),
    ("2026-12-20", "胡冰", 1140),
    ("2026-12-24", "鸟成云", 1141),
]


def test_dataset_contains_only_first_time_notices_in_window():
    data = json.loads(DATASET.read_bytes())
    people = {person["id"]: person for person in data["officers"]}
    sources = {source["id"]: source for source in data["sources"]}
    records = [
        event for event in data["events"]
        if event["event_date"] >= "2026-10-30" and event.get("investigation")
    ]
    assert [(r["event_date"], people[r["officer_id"]]["name"], r["officer_id"]) for r in records] == EXPECTED
    assert [r["id"] for r in records] == list(range(27, 38))
    assert all(r["event_type"] == "under_investigation" and r["verified"] is True for r in records)
    assert all(r["source_id"] in sources and r["source_url"] == sources[r["source_id"]]["url"] for r in records)
    assert all(sources[r["source_id"]]["confidence"] == "verified" for r in records)
    assert all(r["source_title"] == sources[r["source_id"]]["title"] for r in records)
    assert all(r["source_locator"] and r["investigation"]["role_at_announcement"] for r in records)
    assert [people[r["officer_id"]]["name"] for r in records
            if r["investigation"]["active_surrender_announced"]] == ["余艳红"]
    assert records[4]["investigation"]["measure"] == "审查调查"
    assert records[4]["investigation"]["level"] == "党和国家领导人"
    assert records[1]["investigation"]["wording"] == "涉嫌严重违纪违法，主动投案"
    assert Counter(r["investigation"]["system"] for r in records) == {
        "地方": 4, "全国人大": 2, "中央和国家机关": 3, "中央企业": 2,
    }
    assert all(r["investigation"]["authority"] == "中央纪委国家监委" for r in records)


def test_new_profiles_are_sourced_and_resolvable():
    data = json.loads(DATASET.read_bytes())
    people = {person["id"]: person for person in data["officers"]}
    for _, name, oid in EXPECTED:
        if name in {"傅成玉", "谢军", "孟庆丰", "卢小青", "邱江", "胡冰", "鸟成云"}:
            person = people[oid]
            assert person["name"] == name
            assert person["birth_year_verified"] is True
            assert person["native_place_verified"] is True
            assert person["profile_evidence"]


def test_profile_api_exposes_investigation_and_surrender():
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    before = client.get("/api/v1/officers/1135", params={"date": "2026-10-30"}).json()
    assert before["status"] != "under_investigation"
    assert before["events"] == []

    body = client.get("/api/v1/officers/1135", params={"date": "2026-12-24"}).json()
    assert body["status"] == "under_investigation"
    assert body["officer"]["name"] == "傅成玉"
    event = body["events"][0]
    assert event["event_date"] == "2026-10-31"
    assert event["verified"] is True
    assert event["source_id"] == 1674
    assert event["investigation"]["system"] == "中央企业"
    assert event["investigation"]["active_surrender_announced"] is False

    yu = client.get("/api/v1/officers/495", params={"date": "2026-11-06"}).json()
    assert yu["status"] == "under_investigation"
    assert yu["events"][-1]["investigation"]["active_surrender_announced"] is True
    assert "主动投案" in yu["events"][-1]["description"]

    chen = client.get("/api/v1/officers/5", params={"date": "2026-11-23"}).json()
    assert chen["status"] != "under_investigation"
    chen = client.get("/api/v1/officers/5", params={"date": "2026-11-24"}).json()
    assert chen["status"] == "under_investigation"
    assert chen["events"][-1]["investigation"]["measure"] == "审查调查"
