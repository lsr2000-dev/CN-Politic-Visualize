"""Term-20 cross-checks use stable IDs and independently loaded readers."""
from datetime import date
import json
from pathlib import Path

import pytest

from app.core.cache import CacheLayer
from app.core.config import Settings
from app.repositories.json_repo import JsonRepository
from app.services import central
from app.services.query import QueryService
from app.temporal.identities import is_identity_tenure
from app.temporal.membership import START, END
from app.temporal.model import validate


def readers(path):
    settings = Settings(data_mode="json", environment="test", redis_url=None)
    service = central.CentralService()
    query = QueryService(JsonRepository(path), CacheLayer(settings), settings)
    return service, service.temporal(), query


@pytest.fixture(scope="module")
def production():
    return readers(central.DATASET)


@pytest.mark.parametrize("stamp", [START, "2022-12-02", "2023-03-12", "2023-10-25", "2024-07-18", END])
def test_same_active_tenure_ids_for_person_seat_organization_and_map(production, stamp):
    service, index, query = production
    day = date.fromisoformat(stamp)
    expected = set()
    regional = set()
    for oid in index.lives:
        active = set(index.organization(oid, stamp)["active_tenure_ids"])
        expected.update(active)
        if oid in service.by_id:
            result = service.institution(oid, day)
            assert {row["tenure_id"] for row in result["leaders"]} == active, oid
            assert {r["tenure_id"] for s in result["seats"] for r in s["leaders"]} == active, oid
        else:
            regional.update(active)
    snapshot, _ = query.snapshot(day)
    members = [r for region in snapshot["regions"] for team in region["teams"].values()
               for r in team["members"]]
    assert len(members) == len(regional)
    assert all(r["status"] == "active" and r["is_incumbent"] for r in members)
    assert {r["tenure_id"] for r in members} == regional
    for member in members:
        seat, _ = query.seat_history(member["region_code"], member["seat_key"], day)
        assert member["tenure_id"] in {r["tenure_id"] for r in seat["spans"] if r["is_current"]}
    people = set()
    for oid in index.by_person:
        current = {r["tenure_id"] for r in query.officer_profile(oid, day)["current"]}
        assert current == {r["id"] for r in index.officer(oid, stamp)["tenures"]
                           if r["status"] == "active" and not is_identity_tenure(r)}, oid
        people.update(current)
    identity_tenure_ids = {t["id"] for rows in index.by_post.values() for t in rows
                           if is_identity_tenure(t, index)}
    assert people == expected - identity_tenure_ids


def test_all_career_spans_retain_source_tenure_ids(production):
    _, index, query = production
    ids = []
    for oid in index.by_person:
        career, _ = query.career(oid, date.fromisoformat(START), date.fromisoformat(END))
        ids.extend(span["tenure_id"] for lane in career["lanes"] for span in lane["spans"])
    assert sorted(ids) == sorted(t["id"] for rows in index.by_post.values() for t in rows
                                 if not is_identity_tenure(t, index))


def test_month_boundary_before_organization_and_future_events(production):
    service, index, query = production
    for day, status in [("2022-12-01", "active"), ("2022-12-02", "uncertain"), ("2023-01-01", "left")]:
        tenure = next(t for t in query.repo.tenures_for_officer(295) if t.id == 41)
        record = query._member(tenure, date.fromisoformat(day))
        assert record["status"] == status
        assert record["is_incumbent"] == (status == "active")
        assert record["end_date"] == "2022-12-31"
    detail = service.institution("government:data", date.fromisoformat(START))
    assert not detail["leaders"] and detail["status_at"] == "not_yet"
    assert next(r for r in detail["history"] if r["tenure_id"] == 1492)["tenure_status"] == "future"
    mid = service.institution("government:data", date.fromisoformat("2023-08-01"))
    assert not mid["leaders"] and mid["status_at"] == "not_yet"
    assert next(r for r in mid["history"] if r["tenure_id"] == 1492)["tenure_status"] == "uncertain"
    for day in ("2025-04-11", "2025-04-12"):
        profile = query.officer_profile(34, date.fromisoformat(day))
        assert all(r["event_date"] <= day for r in profile["events"])
        assert (profile["status"] == "under_investigation") == (day == "2025-04-12")


def test_transfer_shares_one_tenure_with_legacy_views(monkeypatch):
    a, b = "party:general_secretary", "party:secretariat"
    data = json.loads(central.DATASET.read_bytes())
    model = data["temporal"]
    model["position_changes"] = [
        dict(id="test:move", effective_on="2024-03-01", position_id=140, source_id=1,
             fields={"organization_id": b, "title": "测试岗位"}),
        dict(id="test:rename", effective_on="2024-03-01", position_id=1, source_id=1,
             fields={"title": "测试省级岗位"}),
        dict(id="test:regional", effective_on="2024-04-01", position_id=1, source_id=1,
             fields={"organization_id": "province:120000:party"})]
    model["organization_changes"] = [
        dict(id="test:org", effective_on="2024-03-01", organization_id=b,
             source_id=1, fields={"name": "测试机构"})]
    validate(data)
    original = Path.read_text
    payload = json.dumps(data)
    monkeypatch.setattr(Path, "read_text", lambda path, *args, **kwargs:
                        payload if path == central.DATASET else original(path, *args, **kwargs))
    service, _, query = readers(central.DATASET)
    for stamp, owner in [("2024-02-29", a), ("2024-03-01", b)]:
        day = date.fromisoformat(stamp)
        for oid in (a, b):
            detail = service.institution(oid, day)
            assert (644 in {r["tenure_id"] for r in detail["leaders"]}) == (oid == owner)
            history = [r for r in detail["history"] if r["tenure_id"] == 644]
            assert len(history) == 1 and (history[0]["tenure_status"] == "active") == (oid == owner)
        badge = next(t for t in query.officer_profile(333, day)["current"] if t["tenure_id"] == 644)
        assert (badge["title"] == "测试岗位") == (owner == b)
        region, _ = query.snapshot(day, ["110000"])
        title = region["regions"][0]["teams"]["party"]["members"][0]["title"]
        assert (title == "测试省级岗位") == (owner == b)
    assert detail["name"] == "测试机构"
    for day, code in [(date(2024, 2, 29), "110000"), (date(2024, 4, 1), "120000")]:
        for region in ("110000", "120000"):
            snapshot, _ = query.snapshot(day, [region])
            members = snapshot["regions"][0]["teams"]["party"]["members"]
            assert (18 in {r["tenure_id"] for r in members}) == (region == code)
            seat, _ = query.seat_history(region, "party_secretary", day)
            record, = [r for r in seat["spans"] if r["tenure_id"] == 18]
            assert record["is_current"] == (region == code)
            assert (record["title"] == "测试省级岗位") == (day.month == 4 or region == "120000")
