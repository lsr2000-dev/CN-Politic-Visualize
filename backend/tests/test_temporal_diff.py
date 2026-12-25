"""Two-point diff endpoint regression tests for term-20 item 13."""
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET


def client():
    return TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))


def test_third_plenum_diff_reports_committee_changes_with_stable_ids():
    api = client()
    response = api.get("/api/v1/temporal/diff",
                       params={"before": "2024-07-17", "after": "2024-07-18"})
    assert response.status_code == 200
    report = response.json()
    assert report["before"] == "2024-07-17" and report["after"] == "2024-07-18"
    assert report["summary"]["committee"]["events"] == 7
    assert report["summary"]["committee"]["by_kind"] == {"leave": 4, "promote": 3}
    assert report["committee"]["groups_before"]["current"] == {"member": 205, "alternate": 171}
    assert report["committee"]["groups_after"]["current"] == {"member": 205, "alternate": 167}
    assert all(event["mandate_id"].startswith("cc:20:") for event in report["committee"]["events"])
    assert all(event["officer_id"] for event in report["committee"]["events"])
    assert all("name" in event for event in report["committee"]["events"])


def test_diff_aligns_tenures_and_regions_by_stable_ids():
    api = client()
    report = api.get("/api/v1/temporal/diff",
                     params={"before": "2023-03-11", "after": "2023-03-13"}).json()
    assert report["summary"]["tenures"]["by_kind"] == {"appointed": 151, "departed": 90}
    assert report["summary"]["tenures"]["pending"] == 100
    assert all(isinstance(row["tenure_id"], int) for row in report["tenures"]["changes"])
    assert {row["officer_name"] for row in report["tenures"]["changes"]} >= {"刘鹤"}
    assert report["committee"]["events"] == []

    october = api.get("/api/v1/temporal/diff",
                      params={"before": "2022-10-22", "after": "2022-10-24"}).json()
    assert october["summary"]["regions"]["changed_regions"] >= 1
    for change in october["regions"]["changes"]:
        assert change["region_code"] and change["team"] in ("party", "congress", "government", "cppcc")
        assert all("officer_id" in member for member in change["before"] + change["after"])
    assert october["summary"]["relations"]["added"] >= 1
    assert all(edge["id"].startswith("rel:") for edge in october["relations"]["added"])


def test_diff_rejects_invalid_or_out_of_coverage_ranges_and_versions():
    api = client()
    assert api.get("/api/v1/temporal/diff",
                   params={"before": "2024-07-18", "after": "2024-07-18"}).status_code == 422
    assert api.get("/api/v1/temporal/diff",
                   params={"before": "2012-11-08", "after": "2012-11-20"}).status_code == 422
    assert api.get("/api/v1/temporal/diff",
                   params={"before": "2024-07-17", "after": "2024-07-18",
                           "dataset_version": "stale"}).status_code == 409
    before = DATASET.read_bytes()
    api.get("/api/v1/temporal/diff", params={"before": "2024-07-17", "after": "2024-07-18"})
    assert DATASET.read_bytes() == before
    assert api.post("/api/v1/temporal/diff",
                    params={"before": "2024-07-17", "after": "2024-07-18"}).status_code == 405
