"""Incumbent provincial government heads removed and replaced by acting heads."""
from __future__ import annotations

import json
from datetime import date, timedelta

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET


CHAINS = {
    "350000": ("苏树林", "于伟国", "2015-11-04", "2015-11-26", "2016-01-15"),
    "510000": ("魏宏", "尹力", "2016-01-22", "2016-01-22", "2016-01-29"),
    "120000": ("黄兴国", "王东峰", "2016-09-14", "2016-09-14", "2016-11-06"),
    "140000": ("金湘军", "卢东亮", "2025-04-24", "2025-06-03", "2025-06-16"),
    "450000": ("蓝天立", "韦韬", "2025-05-30", "2025-07-03", "2025-07-18"),
    "150000": ("王莉霞", "包钢", "2025-09-05", "2025-10-13", "2025-10-18"),
    "500000": ("胡衡华", "陈新武", "2026-05-28", "2026-07-31", "2026-08-19"),
    "360000": ("叶建春", "陈永奇", "2026-09-24", "2026-11-11", None),
}


def build_client() -> TestClient:
    return TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))


def test_dataset_marks_acting_government_titles_and_splits_election_stage():
    data = json.loads(DATASET.read_bytes())
    people = {row["id"]: row for row in data["officers"]}
    sources = {row["id"]: row for row in data["sources"]}
    tenures = {row["id"]: row for row in data["tenures"]}
    by_officer = {}
    for row in data["tenures"]:
        by_officer.setdefault(row["officer_id"], []).append(row)
    acting = {row["region_code"]: row for row in data["tenures"]
              if row.get("is_acting") and row["region_code"] in CHAINS}
    assert len(acting) == 8
    assert data["meta"]["counts"] == {
        "regions": 32, "officers": 1150, "positions": 372,
        "tenures": 1645, "events": 42,
    }
    assert len(data["sources"]) == 952
    for code, (old, new, _, act_day, election_day) in CHAINS.items():
        row = acting[code]
        assert people[row["officer_id"]]["name"] == new
        assert row["title"].startswith("代")
        assert row["title"] in {"代福建省长", "代四川省长", "代天津市长", "代山西省长",
                                "代广西壮族自治区主席", "代内蒙古自治区主席",
                                "代重庆市长", "代江西省长"}
        assert row["is_acting"] is True and row["is_concurrent"] is False
        assert row["start_date"] == act_day and row["start_precision"] == "day"
        assert row["verified"] is True
        assert sources[row["source_id"]]["confidence"] == "verified"
        assert sources[row["source_id"]]["event_date"] == row["start_date"]
        if election_day is None:
            assert row["id"] == 247 and row["end_date"] is None and row.get("end_source_id") is None
            continue
        assert row["end_date"] < election_day and row["end_source_id"] in sources
        elected = [t for t in by_officer[row["officer_id"]]
                   if t["position_id"] == row["position_id"] and not t.get("is_acting")
                   and t["start_date"] == election_day]
        assert len(elected) == 1
        assert elected[0]["title"] == row["title"].removeprefix("代")
        assert elected[0]["source_id"] in sources
        assert sources[elected[0]["source_id"]]["event_date"] == election_day
        assert people[elected[0]["officer_id"]]["name"] == new
        previous = max((t for t in data["tenures"] if t["officer_id"] != row["officer_id"]
                        and t["position_id"] == row["position_id"] and t["end_date"]
                        and t["end_date"] >= "2012-11-08"
                        and t["start_date"] <= row["start_date"]),
                       key=lambda t: t["end_date"])
        assert people[previous["officer_id"]]["name"] == old
        assert previous["end_date"] < row["start_date"]

    # The three placeholder-dated rows were replaced by the real notice dates.
    events = {people[e["officer_id"]]["name"]: e for e in data["events"]
              if e["event_type"] == "under_investigation" and e.get("verified")}
    for name, day in {
        "苏树林": "2015-10-07", "魏宏": "2016-01-15", "黄兴国": "2016-09-10",
        "金湘军": "2025-04-12", "蓝天立": "2025-05-16", "王莉霞": "2025-08-22",
        "胡衡华": "2026-03-20", "叶建春": "2026-08-27",
    }.items():
        event = events[name]
        assert event["event_date"] == day and event["source_id"] in sources
        assert event["verified"] is True

    # Huang was already acting party secretary before the inquiry; the party
    # change is distinct from the government handover.
    huang_party = tenures[32]
    assert huang_party["title"] == "代理天津市委书记"
    assert huang_party["is_acting"] is True and huang_party["is_concurrent"] is True
    assert (huang_party["start_date"], huang_party["end_date"]) == ("2014-12-30", "2016-09-12")
    assert tenures[33]["start_date"] == "2016-09-13"
    assert tenures[31]["end_date"] == "2014-12-29"


@pytest.mark.parametrize("code", sorted(CHAINS))
def test_region_api_switches_acting_and_elected_titles(code: str):
    old, new, vacant_from, act_day, election_day = CHAINS[code]
    client = build_client()

    def government(day: str):
        response = client.get(f"/api/v1/regions/{code}/leaders", params={"date": day})
        assert response.status_code == 200
        return response.json()["region"]["headline"]["government"]

    last_day = (date.fromisoformat(vacant_from) - timedelta(days=1)).isoformat()
    before = government(last_day)
    assert before["officer"]["name"] == old and before["is_acting"] is False
    first_excluded = government(vacant_from)
    if vacant_from == act_day:
        # Resignation and the acting decision happened at the same sitting.
        assert first_excluded["officer"]["name"] == new and first_excluded["is_acting"] is True
    else:
        assert first_excluded is None

    acting = government(act_day)
    assert acting["officer"]["name"] == new
    assert acting["title"].startswith("代") and acting["is_acting"] is True
    assert acting["start_date"] == act_day
    if election_day is not None:
        assert government(election_day)["officer"]["name"] == new
        elected = government(election_day)
        assert elected["title"] == acting["title"].removeprefix("代")
        assert elected["is_acting"] is False and elected["start_date"] == election_day

def test_end_of_jin_tenure_is_resignation_not_investigation_day():
    client = build_client()
    before = client.get("/api/v1/regions/140000/leaders", params={"date": "2025-04-23"}).json()["region"]
    assert before["headline"]["government"]["officer"]["name"] == "金湘军"
    assert before["headline"]["government"]["end_date"] == "2025-04-23"
    after = client.get("/api/v1/regions/140000/leaders", params={"date": "2025-04-24"}).json()["region"]
    assert after["headline"]["government"] is None

    profile = client.get("/api/v1/officers/34", params={"date": "2025-04-24"}).json()
    assert profile["status"] == "under_investigation"
    assert profile["events"][-1]["event_date"] == "2025-04-12"


def test_tianjin_party_secretary_acting_badge_and_handover():
    client = build_client()
    acting = client.get("/api/v1/regions/120000/leaders", params={"date": "2015-06-01"}).json()["region"]
    party = acting["headline"]["party"]
    assert party["officer"]["name"] == "黄兴国"
    assert party["title"] == "代理天津市委书记"
    assert party["is_acting"] is True and party["is_concurrent"] is True
    later = client.get("/api/v1/regions/120000/leaders", params={"date": "2016-09-13"}).json()["region"]
    assert later["headline"]["party"]["officer"]["name"] == "李鸿忠"
    assert later["headline"]["party"]["is_acting"] is False
