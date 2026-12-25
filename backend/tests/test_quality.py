import json
from collections import Counter

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET
from app.services.quality import quality_report


def test_read_only_report_counts_original_places_and_preserves_source_links():
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    before = DATASET.read_bytes()
    response = client.get("/api/v1/quality")
    assert response.status_code == 200
    report = response.json()
    assert DATASET.read_bytes() == before
    assert client.post("/api/v1/quality").status_code == 405
    dataset = json.loads(before)
    rows = report["rows"]
    assert len({(r["group"], r["key"]) for r in rows}) == len(rows)
    initial = [r for r in rows if r.get("initial")]
    assert len(initial) == 1128
    for term in report["terms"]:
        places = [r for r in initial if r["term"] == term["term"]]
        assert len(places) == term["total"] == term["documented"]
        assert sum(r["officer_id"] is not None for r in places) == term["linked"]
    assert sum(r["officer_id"] is None for r in initial) == len(dataset["central_unlinked_roster"])
    ids = {s["id"] for s in report["sources"]}
    assert all(set(r["sources"]) <= ids for r in rows)
    assert all(s["url"].startswith("https://") if s["official"] else s["url"] is None
               for s in report["sources"])
    assert next(r for r in initial if r["key"] == "22:144")["officer_id"] == 335
    assert {r["key"] for r in initial if 104 in r["sources"]} == {"22:80", "24:153"}
    assert all(dataset["meta"]["counts"][key] == len(dataset[key])
               for key in ("positions", "tenures", "officers"))


def test_quality_endpoint_supports_filtered_pagination_without_changing_full_report():
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    full = client.get("/api/v1/quality").json()
    rows = full["rows"]
    first = client.get("/api/v1/quality", params={"page": 1, "page_size": 25, "group": "tenures"}).json()
    expected = [row for row in rows if row["group"] == "tenures"]
    assert first["rows"] == expected[:25]
    assert first["total"] == len(expected) == first["counts"]["tenures"]
    assert first["missing"] == sum(1 for row in rows if row.get("initial") and row["officer_id"] is None)
    second = client.get("/api/v1/quality", params={"page": 2, "page_size": 25, "group": "tenures"}).json()
    assert second["rows"] == expected[25:50] and second["page"] == 2

    params = {"page": 1, "page_size": 200, "group": "tenures", "region": "中央机构",
              "issue": "unverified", "search": "待核"}
    filtered = client.get("/api/v1/quality", params=params).json()
    expected_filtered = [
        row for row in expected
        if row["region"] == "中央机构" and row["verified"] is False
        and "待核" in " ".join([row["title"], row["detail"], row["key"],
                                str(row.get("position_uid") or ""),
                                "" if row["officer_id"] is None else str(row["officer_id"]),
                                *row["issues"]])
    ]
    assert filtered["total"] == len(expected_filtered)
    assert filtered["rows"] == expected_filtered[:200]
    assert filtered["issues"] == sorted({label for row in expected
                                         if row["region"] == "中央机构" for label in row["issues"]})
    assert filtered["regions"] == sorted({row["region"] for row in expected if row.get("region")})

    source = next(row["sources"][0] for row in rows if row["sources"])
    by_source = client.get("/api/v1/quality", params={"page": 1, "page_size": 30, "source": source}).json()
    expected_source = [row for row in rows if source in row["sources"]]
    assert by_source["rows"] == expected_source[:30]
    assert by_source["total"] == len(expected_source)
    assert client.get("/api/v1/quality", params={"page": 0}).status_code == 422
    assert client.get("/api/v1/quality", params={"page_size": 201}).status_code == 422


def test_audit_distinguishes_handover_conflict_gap_and_plural_seats():
    data = json.loads(DATASET.read_bytes())
    t = data["tenures"][0]
    periods = [
        (1, "2018-01-01", "2018-01-10"), (2, "2018-01-10", "2018-02-01"),
        (3, "2018-01-12", "2018-01-14"), (4, "2018-02-04", None),
        (4, "2018-02-05", None), (5, "2018-05-01", "2017-01-01"),
    ]
    data["tenures"] = [
        dict(t, id=i, officer_id=oid, start_date=start, end_date=end, verified=True)
        for i, (oid, start, end) in enumerate(periods)
    ]
    def audit():
        report = quality_report(data)
        assert report["verified_tenures"] == 0  # An unchecked source cannot verify a tenure.
        return Counter(issue for r in report["rows"] if r["group"] == "tenures" for issue in r["issues"])

    counts = audit()
    assert counts["同日交接待核"] == counts["单人岗位交叠待核"] == 2
    assert counts["同人任期重叠"] == 2
    assert counts["前序记录有间隔"] == counts["日期倒置"] == 1
    next(p for p in data["positions"] if p["id"] == t["position_id"])["is_singular"] = False
    counts = audit()
    assert counts["同日交接待核"] == counts["单人岗位交叠待核"] == 0
    assert counts["同人任期重叠"] == 2


def test_plural_flags_and_profile_publication_boundary():
    data = json.loads(DATASET.read_bytes())
    seat = next(p for p in data["positions"] if p["position_uid"] == "central:party:politburo:seat:d817824497fb")
    assert not seat["is_singular"]
    tenures = [t for t in data["tenures"] if t["position_id"] == seat["id"]]
    assert tenures and all(t["is_plural"] for t in tenures)
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    for day, expected in [("2014-10-23", [22, 25]), ("2014-10-24", [22, 25, 103])]:
        body = client.get("/api/v1/central/institutions/party:central_committee", params={"date": day}).json()
        row = next(r for r in body["committee_members"]["members"] if r["roster_ref"] == "22:1")
        assert row["officer_id"] == 569
        assert [r["source_id"] for r in row["evidence"]] == expected
