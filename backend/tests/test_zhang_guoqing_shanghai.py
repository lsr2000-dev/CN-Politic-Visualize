"""Zhang Guoqing's concurrent Shanghai appointment follows Chen's investigation."""
from __future__ import annotations

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def build_client() -> TestClient:
    return TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))


def test_master_data_contains_official_succession_and_evidence():
    import json

    from app.services.central import DATASET

    data = json.loads(DATASET.read_bytes())
    source = next(row for row in data["sources"] if row["id"] == 1692)
    assert source["url"] == "https://www.gov.cn/yaowen/liebiao/202612/content_7088098.htm"
    assert source["published_at"] == source["event_date"] == "2026-12-07"
    assert source["source_type"] == "official" and source["confidence"] == "verified"

    tenures = {row["id"]: row for row in data["tenures"]}
    chen, zhang = tenures[141], tenures[3721]
    assert (chen["officer_id"], chen["position_id"]) == (5, 18)
    assert chen["start_date"] == "2022-10-01"
    assert chen["end_date"] == "2026-12-06" and chen["end_precision"] == "day"
    assert chen["end_source_id"] == 1692 and chen["end_source_locator"]
    assert (zhang["officer_id"], zhang["position_id"]) == (13, 18)
    assert zhang["title"] == "上海市委书记"
    assert zhang["start_date"] == "2026-12-07" and zhang["end_date"] is None
    assert zhang["is_concurrent"] is True and zhang["is_acting"] is False
    assert zhang["verified"] is True and zhang["source_id"] == 1692
    assert "张国清同志兼任上海市委委员、常委、书记" in zhang["source_locator"]
    assert data["meta"]["counts"]["tenures"] == len(data["tenures"]) == 1645


def test_map_changes_handover_only_after_investigation_window():
    client = build_client()

    def shanghai(day: str) -> dict:
        response = client.get("/api/v1/regions/310000/leaders", params={"date": day})
        assert response.status_code == 200
        return response.json()["region"]

    for day in ("2026-11-24", "2026-12-06"):
        region = shanghai(day)
        lead = region["headline"]["party"]
        assert lead["officer"]["name"] == "陈吉宁"
        assert lead["is_concurrent"] is False

    # Chen remains in office while under investigation; the replacement is the
    # distinct 2026-12-07 decision.  Both people must never share the seat.
    for day in ("2026-12-07", "2026-12-24"):
        region = shanghai(day)
        lead = region["headline"]["party"]
        assert lead["officer"]["name"] == "张国清"
        assert lead["title"] == "上海市委书记"
        assert lead["is_concurrent"] is True
        assert lead["start_date"] == "2026-12-07" and lead["end_date"] is None
        assert lead["is_incumbent"] is True
        assert region["metrics"]["party_count"] == 4

    profile = client.get("/api/v1/officers/13", params={"date": "2026-12-24"}).json()
    current = {row["title"]: row for row in profile["current"]}
    assert current["上海市委书记"]["is_concurrent"] is True
    assert profile["status"] == "active"

    timeline = client.get("/api/v1/regions/310000/timeline",
                          params={"from": "2026-12-01", "to": "2026-12-24"}).json()
    party = next(lane for lane in timeline["lanes"] if lane["key"] == "party_secretary")
    names = {span["officer"]["name"] for span in party["spans"]}
    assert {"陈吉宁", "张国清"} <= names
    zhang_span = next(span for span in party["spans"] if span["officer"]["name"] == "张国清")
    assert zhang_span["is_concurrent"] is True
