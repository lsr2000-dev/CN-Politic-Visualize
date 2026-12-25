from datetime import date, timedelta
import json

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET
from app.services.quality import quality_report

client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))


def institution(key, day):
    response = client.get(f"/api/v1/central/institutions/government:{key}", params={"date": day})
    assert response.status_code == 200
    return response.json()


def test_council_reappointments_keep_distinct_evidence():
    council = institution("state_councillors", "2023-03-12")
    assert {r["officer_id"] for r in council["leaders"]} == {364, 342, 81, 178, 363}
    assert {r["officer_id"] for r in institution("state_councillors", "2023-10-24")["leaders"]} == {342, 81, 178}
    terms = [r for r in council["history"] if r["officer_id"] == 395]
    assert [r["source"]["id"] for r in terms] == [109, 110]
    assert len({r["tenure_id"] for r in terms}) == 2
    assert terms[0]["start_date"] == "2013-03-16"
    assert terms[0]["end_date"] == "2018-03-18"
    assert not institution("secretary", "2018-02-24")["leaders"]
    assert institution("secretary", "2018-03-19")["leaders"][0]["is_concurrent"]
    assert institution("agriculture", "2015-01-01")["leaders"][0]["full_title"] == "农业部部长"


def test_handover_and_vacancy_days():
    for key, day, ids in [
        ("emergency", "2020-12-08", [549]), ("emergency", "2020-12-09", []),
        ("emergency", "2021-04-29", [599]), ("emergency", "2022-09-02", [380]),
        ("emergency", "2026-02-26", []), ("emergency", "2026-04-30", [957]),
        ("veterans", "2022-06-23", [38]), ("veterans", "2022-06-24", [379]),
        ("civil", "2026-08-28", [959]), ("agriculture", "2026-04-30", [958]),
        ("pboc", "2023-07-24", [515]), ("pboc", "2023-07-25", [381]),
        ("defense", "2023-10-24", []), ("defense", "2023-12-29", [365]),
        ("housing", "2022-05-01", []),
    ]:
        current = institution(key, day)["leaders"]
        assert [r["officer_id"] for r in current] == ids, (key, day)
    assert institution("emergency", "2026-04-30")["leaders"][0]["native_place"] is None


def test_appointment_dates_and_quality_reverse_references():
    data = json.loads(DATASET.read_text(encoding="utf8"))
    sources = {r["id"]: r for r in data["sources"]}
    report = quality_report(data)
    checked = [t for t in data["tenures"] if t["verified"]]
    assert len(checked) == report["verified_tenures"] >= 164
    refs = {int(r["key"]): r["sources"] for r in report["rows"] if r["group"] == "tenures"}
    for t in checked:
        appointment = sources[t["source_id"]]
        assert appointment["event_date"] == t["start_date"]
        assert appointment["id"] in refs[t["id"]]
        if t["end_date"]:
            end = sources[t["end_source_id"]]
            assert end["id"] in refs[t["id"]]
            if end["id"] == 33:
                assert t["end_date"] == "2020-12-08"
            else:
                assert date.fromisoformat(t["end_date"]) + timedelta(days=1) == date.fromisoformat(end["event_date"])
    career = client.get("/api/v1/officers/515/career", params={"to": "2026-10-29"}).json()
    terms = [s for lane in career["lanes"] for s in lane["spans"] if s["source"]["id"] in (110, 111)]
    assert sorted((t["source"]["id"], t["end_source"]["id"]) for t in terms) == [(110, 111), (111, 119)]


def test_ministerial_changes_and_namesakes():
    for key, day, oid in [
        ("education", "2016-07-02", 452), ("education", "2021-08-20", 366),
        ("science", "2023-10-24", 367), ("industry", "2025-04-30", 49),
        ("ethnic", "2025-09-12", 879), ("audit", "2020-06-30", 382),
        ("justice", "2017-02-24", 403), ("hrss", "2022-12-30", 373),
        ("transport", "2024-11-08", 960), ("culture", "2023-12-29", 377),
        ("health", "2024-06-28", 378), ("environment", "2020-04-29", 375),
        ("natural_resources", "2024-12-25", 127),
    ]:
        rows = institution(key, day)["leaders"]
        assert any(r["officer_id"] == oid and r["verified"] for r in rows), (key, day)
    assert not institution("natural_resources", "2026-06-26")["leaders"]
    assert not institution("industry", "2026-11-06")["leaders"]
    data = json.loads(DATASET.read_bytes())
    officers = {r["id"]: r for r in data["officers"]}
    assert officers[232]["birth_year"] == 1958 and officers[960]["birth_year"] == 1965
    from app.temporal.membership import legacy_memberships
    memberships = legacy_memberships(data)
    assert "232" not in memberships
    assert memberships["960"][0]["evidence"][0]["ordinal"] == 49
    assert all(t["region_code"] for t in data["tenures"] if t["officer_id"] == 232)
