"""Every recorded acting tenure must remain visible during its active range."""
from __future__ import annotations

import json
import re
from datetime import date, timedelta

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.repositories.json_repo import JsonRepository
from app.services.central import DATASET


def build_client() -> TestClient:
    return TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))


def test_acting_titles_and_flags_are_consistent():
    data = json.loads(DATASET.read_bytes())
    acting_titles = re.compile(r"^代(?!表)")
    for tenure in data["tenures"]:
        title = tenure.get("title", "")
        if title.startswith("代理") or acting_titles.match(title):
            assert tenure.get("is_acting") is True, tenure["id"]
        if tenure.get("is_acting"):
            assert title.startswith("代") and not title.startswith("代表"), tenure["id"]
            assert tenure.get("region_code") and tenure.get("category") in {
                "party", "government", "congress", "cppcc",
            }
    assert len([row for row in data["tenures"] if row.get("is_acting")]) == 11


def test_every_acting_tenure_stays_visible_every_day_of_its_range():
    data = json.loads(DATASET.read_bytes())
    repo = JsonRepository(DATASET)
    end_of_coverage = date.fromisoformat(data["meta"]["coverage_end"])
    for raw in data["tenures"]:
        if not raw.get("is_acting"):
            continue
        start = date.fromisoformat(raw["start_date"])
        end = date.fromisoformat(raw["end_date"]) if raw.get("end_date") else end_of_coverage
        day = start
        while day <= end:
            active = repo.tenures_at(day, [raw["region_code"]], [raw["category"]])
            found = [item for item in active if item.id == raw["id"]]
            assert len(found) == 1, (raw["id"], day.isoformat())
            assert found[0].is_acting and found[0].title.startswith("代"), (raw["id"], day.isoformat())
            day += timedelta(days=1)


def test_region_api_shows_acting_badge_at_boundaries():
    client = build_client()
    data = json.loads(DATASET.read_bytes())
    end_of_coverage = data["meta"]["coverage_end"]
    for raw in data["tenures"]:
        if not raw.get("is_acting"):
            continue
        code, category = raw["region_code"], raw["category"]
        start = raw["start_date"]
        end = raw.get("end_date") or end_of_coverage

        def members(day: str):
            region = client.get(f"/api/v1/regions/{code}/leaders", params={"date": day}).json()["region"]
            return region, region["teams"][category]["members"]

        region, rows = members(start)
        match = next(row for row in rows if row["tenure_id"] == raw["id"])
        assert match["is_acting"] is True and match["title"].startswith("代")
        assert region["headline"][category]["tenure_id"] == raw["id"]
        _, rows = members(end)
        assert next(row for row in rows if row["tenure_id"] == raw["id"])["is_acting"] is True
        after = (date.fromisoformat(end) + timedelta(days=1)).isoformat()
        if after <= end_of_coverage:
            _, rows = members(after)
            assert raw["id"] not in {row["tenure_id"] for row in rows}


def test_jiangxi_government_shows_vacancy_before_acting_appointment():
    client = build_client()

    def jiangxi(day: str) -> dict:
        response = client.get("/api/v1/regions/360000/leaders", params={"date": day})
        assert response.status_code == 200
        return response.json()["region"]

    vacant = jiangxi("2026-10-29")
    assert vacant["headline"]["government"] is None
    assert vacant["teams"]["government"]["members"] == []
    assert vacant["teams"]["government"]["vacant"] is True

    # 陈永奇于 2026-10-24 任省政府党组书记，2026-11-11 经省人大常委会决定
    # 才代理省长；系统不把党组书记提前当作代省长。
    before = jiangxi("2026-11-10")
    assert before["headline"]["government"] is None
    assert before["teams"]["government"]["vacant"] is True

    acting = jiangxi("2026-11-11")
    head = acting["headline"]["government"]
    assert head["officer"]["name"] == "陈永奇" and head["is_acting"] is True
    assert head["title"] == "代江西省长"
    assert acting["teams"]["government"]["vacant"] is False
