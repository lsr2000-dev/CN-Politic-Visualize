"""Organization views must retain original IDs and dates, even between transfers."""
import json

from fastapi.testclient import TestClient
import pytest

from app.main import app
from app.services.central import DATASET
from app.services.organization_history import duration, organization_history
from app.temporal.membership import START, END
from app.temporal.model import validate
from app.temporal.query import TemporalIndex


@pytest.fixture
def data():
    return json.loads(DATASET.read_bytes())


def test_all_organizations_reconcile_by_tenure(data):
    idx = TemporalIndex(data)
    for day in (START, "2023-09-21", END):
        seen = []
        for oid in idx.lives:
            view = organization_history(idx, oid, day)
            current = []
            for post in view["positions"]:
                assert post["position_uid"] in idx.by_uid
                for t in post["tenures"]:
                    assert t["seat_id"] == post["seat_id"]
                    seen.append((oid, t["tenure_id"]))
                    if t["status"] == "active":
                        current.append(t["tenure_id"])
                    if t["start_date"] > day:
                        assert t["status"] == "future" and t["duration"] == [0, 0]
            assert set(current) == set(view["active_tenure_ids"])
        assert len(seen) == len(set(seen))
        # One canonical tenure may be exposed under an explicitly registered
        # display-alias organisation, but still occupies only one canonical row.
        assert {tid for _, tid in seen} == {t["id"] for rows in idx.by_person.values() for t in rows}


def test_appointment_before_inauguration_is_not_backdated(data):
    idx = TemporalIndex(data)
    early = organization_history(idx, "government:data", "2023-08-01")
    assert early["status"] == "future" and early["active_tenure_ids"] == []
    row, = early["positions"][0]["tenures"]
    assert row["tenure_id"] == 1492 and row["status"] == "uncertain"
    assert "before_organization" in row["issues"]
    assert early["events"][0]["date"] == "2023-07-28"
    assert not organization_history(idx.at_publication("2023-08-01"), "government:data", END)["events"]
    late = organization_history(idx, "government:data", "2023-10-25")
    assert late["active_tenure_ids"] == [1492]
    assert {event["kind"] for event in late["events"]} == {"created_at", "inauguration", "appointment_notice"}
    assert {181, 182} <= {source["id"] for source in late["sources"]}


def test_first_last_and_future_day_never_rewrite_dates(data):
    idx = TemporalIndex(data)
    for day, expected, status in [
        ("2023-03-11", 0, "future"), ("2023-03-12", 1, "active"),
        ("2023-07-24", 135, "active"), ("2023-07-25", 135, "ended"),
    ]:
        history = organization_history(idx, "government:foreign", day)
        row, = [t for p in history["positions"] for t in p["tenures"] if t["start_date"] == "2023-03-12"]
        assert row["duration"] == [expected, expected] and row["status"] == status
        assert row["end_date"] == "2023-07-24"
    month = dict(start_date="2024-02-01", start_precision="month", end_date="2024-02-29")
    assert duration(month, END) == [1, 29]
    assert duration(dict(start_date=START, end_state="unknown"), END) is None


def test_lifecycle_succession_and_return_preserve_one_tenure(data):
    a, b = "party:general_secretary", "party:secretariat"
    model = data["temporal"]
    model["organization_changes"] = [
        dict(id="rename", effective_on="2023-06-01", source_id=1, organization_id=a,
             fields={"name": "测试更名", "aliases": ["测试别名"]}),
        dict(id="close", kind="abolish", effective_on="2024-03-01", source_id=1, organization_id=a),
        dict(id="restore", kind="restore", effective_on="2024-06-01", source_id=1, organization_id=a),
    ]
    model["position_changes"] = [
        dict(id="move", position_id=140, effective_on="2024-03-01", source_id=1,
             fields={"organization_id": b, "title": "测试转隶"}),
        dict(id="return", position_id=140, effective_on="2024-06-01", source_id=1,
             fields={"organization_id": a}),
    ]
    model["successions"] = [dict(id="transfer", kind="transfer", source_id=1,
                                 from_org=a, to_org=b, scope="隔离示例", effective_on="2024-03-01")]
    validate(data)
    idx = TemporalIndex(data)
    before = organization_history(idx, a, "2024-02-29")
    assert before["name"] == "测试更名" and len(before["events"]) == 1
    assert before["versions"][1]["end_date"] == "2024-02-29"
    former = organization_history(idx, a, "2024-03-01")
    assert former["status"] == "ended" and former["active_tenure_ids"] == []
    assert former["positions"][0]["tenures"][0]["other_organization"]
    assert former["events"][-1]["outbound"] and former["events"][-1]["related_id"] == b
    moved = organization_history(idx, b, "2024-03-01")
    assert not moved["events"][-1]["outbound"] and moved["events"][-1]["related_name"] == "测试更名"
    assert 644 in moved["active_tenure_ids"]
    returned = organization_history(idx, a, "2024-06-01")
    assert returned["status"] == "active" and returned["active_tenure_ids"] == [644]
    post, = returned["positions"]
    assert len(post["versions"]) == 2 and len(post["tenures"]) == 1
    assert post["changes"][0]["owner_name"] == moved["name"]
    assert post["position_uid"] == before["positions"][0]["position_uid"]


def test_region_directory_and_version_guard():
    client = TestClient(app)
    prefix = "/api/v1/temporal"
    directory = client.get(prefix + "/regions/110000/organizations", params={"as_of": END}).json()
    assert len({org["id"] for org in directory["organizations"]}) == 4
    path = prefix + "/organizations/" + directory["organizations"][0]["id"] + "/history"
    params = {"as_of": END, "dataset_version": directory["dataset_version"]}
    assert client.get(path, params=params).json()["verification_status"] == "provisional"
    assert client.get(path, params={**params, "dataset_version": "stale"}).status_code == 409
    assert client.get(path, params={"as_of": "2015-11-23"}).status_code == 422
    assert client.get(prefix + "/organizations/absent/history", params=params).status_code == 404
