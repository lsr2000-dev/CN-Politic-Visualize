from __future__ import annotations

import json
from datetime import date
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
CENTRAL = Path(__file__).resolve().parent.parent / "app" / "data" / "central.json"
DATASET = Path(__file__).resolve().parent.parent / "app" / "data" / "dataset.json"


def test_all_positions_have_stable_uid_and_no_overlaps() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    positions = data["positions"]
    assert all(position.get("position_uid") for position in positions)
    assert len({position["position_uid"] for position in positions}) == len(positions)
    by_uid = {position["id"]: position["position_uid"] for position in positions}
    spans: dict[tuple[int, str], list[tuple[date, date | None]]] = {}
    for tenure in data["tenures"]:
        start = date.fromisoformat(tenure["start_date"])
        end = date.fromisoformat(tenure["end_date"]) if tenure.get("end_date") else None
        spans.setdefault((tenure["officer_id"], by_uid[tenure["position_id"]]), []).append((start, end))
    for values in spans.values():
        values.sort()
        for previous, current in zip(values, values[1:]):
            assert previous[1] is not None and current[0] > previous[1]


def test_central_positions_use_stable_seat_keys() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    positions = [p for p in data["positions"] if p.get("seat_key", "").startswith("central:")]
    keys = [p["seat_key"] for p in positions]
    assert len(keys) == len(set(keys))
    assert all(":seat:" in key for key in keys)
    ids = {p["id"] for p in positions}
    tenures = [t for t in data["tenures"] if t["position_id"] in ids]
    tenure_keys = [(t["officer_id"], t["position_id"], t["start_date"]) for t in tenures]
    assert len(tenure_keys) == len(set(tenure_keys))


def test_central_data_has_no_overlapping_or_invalid_tenures() -> None:
    data = json.loads(CENTRAL.read_text(encoding="utf-8"))
    for institution in data["institutions"]:
        seen: dict[tuple[str, str], tuple[date, date | None]] = {}
        for leader in institution.get("leaders", []):
            start = date.fromisoformat(leader["start_date"])
            end = date.fromisoformat(leader["end_date"]) if leader.get("end_date") else None
            assert leader.get("officer_id"), (institution["id"], leader["name"])
            assert leader.get("seat_id"), (institution["id"], leader["name"])
            assert end is None or end >= start, (institution["id"], leader["name"])
            key = (leader["name"], leader["title"])
            previous = seen.get(key)
            assert previous is None or previous[1] is not None and start > previous[1], (
                institution["id"], leader["name"], leader["title"],
            )
            seen[key] = (start, end)


def test_central_overview_and_org() -> None:
    overview = client.get("/api/v1/central/overview", params={"date": "2026-10-29"})
    assert overview.status_code == 200
    body = overview.json()
    assert body["teams"]["party"]["label"] == "党中央"
    assert body["teams"]["government"]["count"] > 0
    assert body["coverage"]["required"] > 0
    assert body["coverage"]["filled"] <= body["coverage"]["required"]
    # 六套班子：党中央、全国人大、国家主席、国务院、中央军委、全国政协
    assert set(body["teams"]) >= {"party", "congress", "president", "government", "military", "cppcc"}
    # 党中央由中央委员会总书记领导
    assert body["teams"]["party"]["leader"]["name"] == "习近平"
    assert body["teams"]["party"]["leader"]["title"] == "总书记"
    assert body["teams"]["president"]["leader"]["name"] == "习近平"
    assert body["teams"]["president"]["leader"]["title"] == "主席"
    assert body["teams"]["military"]["leader"]["name"] == "习近平"
    # 军委从「其他」升为主班子后，其余组只剩两高/群团/纪委监委/议事协调
    assert len(body["other"]) == 4

    org = client.get("/api/v1/central/org", params={"team": "government", "date": "2026-10-29"})
    assert org.status_code == 200
    institutions = org.json()["institutions"]
    assert any(item["name"] == "外交部" for item in institutions)
    foreign = next(item for item in institutions if item["name"] == "外交部")
    assert foreign["leader"]["name"] == "王毅"
    assert foreign["leader"]["central_committee"]["label"].endswith("中央委员")


def test_central_committee_status_changes_by_date() -> None:
    active = client.get("/api/v1/central/committee", params={"name": "马兴瑞", "date": "2022-10-16"}).json()
    assert active["committee"]["status"] == "active"
    assert active["committee"]["label"].endswith("中央委员")

    expelled = client.get("/api/v1/central/committee", params={"name": "马兴瑞", "date": "2026-10-29"}).json()
    assert expelled["committee"]["status"] == "expelled"
    assert expelled["committee"]["status_label"] == "已开除"
    assert expelled["committee"]["label"].startswith("原")


def test_central_snapshot_returns_as_of_tree() -> None:
    snapshot = client.get(
        "/api/v1/central/snapshot",
        params={"team": "congress", "date": "2018-04-01"},
    )
    assert snapshot.status_code == 200
    assert snapshot.headers.get("X-Data-Version")
    body = snapshot.json()
    assert body["as_of"] == "2018-04-01"
    assert body["team"] == "congress"
    assert any(item["id"] == "congress:npc" for item in body["org"]["institutions"])


def test_central_rejects_before_congress() -> None:
    response = client.get("/api/v1/central/overview", params={"date": "2012-11-07"})
    assert response.status_code == 422


def test_directory_exposes_central_committee() -> None:
    rows = client.get(
        "/api/v1/directory", params={"date": "2026-10-29", "q": "尹力"}
    ).json()["items"]
    assert rows[0]["central_committee"]["label"] == "二十届中央委员"


def test_party_taxonomy_has_work_orgs_and_aliases() -> None:
    org = client.get(
        "/api/v1/central/org", params={"team": "party", "date": "2026-10-29"}
    ).json()
    by_id = {item["id"]: item for item in org["institutions"]}
    assert len([item for item in by_id.values() if item["institution_type"] != "group"
                and not item["institution_type"].endswith("_group")]) >= 40
    assert by_id["party:guangming"]["party_category"] == "affiliate"
    assert by_id["party:archives"]["party_category"] == "subordinate"
    assert "国务院台湾事务办公室" in by_id["party:taiwan"]["aliases"]
    assert by_id["party:taiwan"]["verification_status"] == "provisional"


def test_central_institution_history() -> None:
    detail = client.get(
        "/api/v1/central/institutions/government:foreign", params={"date": "2026-10-29"}
    )
    assert detail.status_code == 200
    body = detail.json()
    names = [item["name"] for item in body["history"]]
    assert "秦刚" in names
    assert "王毅" in names
    wang = next(item for item in body["leaders"] if item["name"] == "王毅")
    assert wang["birth_year"] == 1953
    assert wang["native_place"] == "北京市"
    assert any(seat["id"].startswith("government:foreign:seat:") for seat in body["seats"])
    assert any(seat["title"] == "外交部部长" for seat in body["seats"])


def test_central_lifecycle_and_team_coverage() -> None:
    overview = client.get("/api/v1/central/overview", params={"date": "2012-11-08"}).json()
    assert overview["team_coverage"]["government"]["start"] == "2012-11-08"
    assert overview["team_coverage"]["party"]["start"] == "2012-11-08"
    detail = client.get(
        "/api/v1/central/institutions/government:data", params={"date": "2012-11-08"}
    ).json()
    assert detail["status_at"] == "not_yet"
    assert detail["created_at"] == "2023-10-25"


def test_2018_legislature_and_cppcc_are_complete() -> None:
    for team in ("congress", "cppcc"):
        org = client.get(
            "/api/v1/central/org", params={"team": team, "date": "2018-04-01"}
        ).json()
        missing = [
            item["name"] for item in org["institutions"]
            if item["institution_type"] != "group"
            and not item["institution_type"].endswith("_group")
            and item.get("principal_required", True)
            and item.get("status_at") != "not_yet"
            and not item["leaders"]
        ]
        assert missing == [], (team, missing)


def test_party_and_legislature_history() -> None:
    standing = client.get(
        "/api/v1/central/institutions/party:politburo_standing", params={"date": "2018-04-01"}
    ).json()
    assert {item["name"] for item in standing["leaders"]} == {
        "习近平", "李克强", "栗战书", "汪洋", "王沪宁", "赵乐际", "韩正",
    }
    npc = client.get(
        "/api/v1/central/institutions/congress:standing_committee", params={"date": "2018-04-01"}
    ).json()
    assert npc["leader"]["name"] == "栗战书"
    assert npc["leader"]["title"] == "委员长"
    cppcc = client.get(
        "/api/v1/central/institutions/cppcc:standing_committee", params={"date": "2018-04-01"}
    ).json()
    assert cppcc["leader"]["name"] == "汪洋"
    politburo = client.get(
        "/api/v1/central/institutions/party:politburo", params={"date": "2018-04-01"}
    ).json()
    xuexiang = next(item for item in politburo["leaders"] if item["name"] == "丁薛祥")
    assert any(role["term"] == 19 for role in xuexiang["party_roles"])
    assert all(role["term"] != 20 for role in xuexiang["party_roles"])


def test_politburo_roles_and_primary_posts() -> None:
    org = client.get("/api/v1/central/org", params={"team": "party", "date": "2026-10-29"}).json()
    standing = next(i for i in org["institutions"] if i["id"] == "party:politburo_standing")
    leader = standing["leaders"][0]
    assert leader["name"] == "习近平"
    assert leader["party_roles"][0]["role"] == "politburo_standing"
    assert "总书记" in (leader["primary_post"] or "")


def test_state_council_every_principal_page_is_available() -> None:
    org = client.get("/api/v1/central/org", params={"team": "government", "date": "2026-10-29"}).json()
    institutions = [
        item for item in org["institutions"]
        if item["institution_type"] != "group"
        and not item["institution_type"].endswith("_group")
    ]
    assert len(institutions) >= 50
    for institution in institutions:
        detail = client.get(
            f"/api/v1/central/institutions/{institution['id']}",
            params={"date": "2026-10-29"},
        )
        assert detail.status_code == 200, institution["id"]
        if institution["leaders"]:
            assert detail.json()["history"], institution["id"]


def test_separate_party_secretary_seats() -> None:
    foreign = client.get(
        "/api/v1/central/institutions/government:foreign",
        params={"date": "2026-10-29"},
    ).json()
    assert [(item["name"], item["title"]) for item in foreign["leaders"]] == [
        ("王毅", "部长"),
        ("齐玉", "党委书记"),
    ]
    environment = client.get(
        "/api/v1/central/institutions/government:environment",
        params={"date": "2026-10-29"},
    ).json()
    assert [(item["name"], item["title"]) for item in environment["leaders"]] == [
        ("黄润秋", "部长"),
        ("孙金龙", "党组书记"),
    ]

def test_20th_central_committee_status_accounting() -> None:
    detail = client.get(
        "/api/v1/central/institutions/party:central_committee", params={"date": "2026-11-16"}
    ).json()
    stats = detail["committee_stats"]
    assert stats["elected_members"] == 205
    assert stats["current_members"] == 191
    assert stats["actual_members"] == 183
    assert stats["expelled_members"] == 36
    assert stats["resigned_members"] == 1
    assert stats["deceased_members"] == 1
    assert stats["review_pending_members"] == 0
    assert stats["unverified_exit_members"] == 0
    assert stats["under_investigation"] == 8
    assert len(detail["committee_members"]["members"]) == 229
    assert (
        stats["actual_members"]
        + stats["expelled_members"]
        + stats["resigned_members"]
        + stats["deceased_members"]
        + stats["unverified_exit_members"]
        + stats["under_investigation"]
        == stats["recorded_members"]
    )

def test_20th_body_baseline_snapshots() -> None:
    expected = {
        "2022-10-23": (205, 0, 0, 205, 0, 171, 0, 0, 171, 0, 171),
        "2024-07-18": (205, 3, 3, 205, 1, 171, 1, 3, 167, 0, 167),
        "2025-10-23": (205, 14, 14, 205, 1, 171, 5, 14, 152, 0, 152),
        "2026-10-29": (205, 38, 24, 191, 7, 171, 15, 24, 132, 5, 127),
    }
    for day, values in expected.items():
        detail = client.get(
            "/api/v1/central/institutions/party:central_committee", params={"date": day}
        ).json()
        stats = detail["committee_stats"]
        assert (
            stats["elected_members"],
            stats["departed_members"],
            stats["replacement_members"],
            stats["current_members"],
            stats["under_investigation"],
            stats["initial_alternates"],
            stats["departed_alternates"],
            stats["promoted_alternates"],
            stats["current_alternates"],
            stats["under_investigation_alternates"],
            stats["actual_alternates"],
        ) == values
        members = detail["committee_members"]["members"]
        alternates = detail["committee_alternates"]["members"]
        assert len(members) == {
            "2022-10-23": 205,
            "2024-07-18": 208,
            "2025-10-23": 219,
            "2026-10-29": 229,
        }[day]
        assert len(alternates) == 171
        # Unverified legacy profile fields are hidden rather than displayed as
        # facts. The two known unresolved profiles remain in that pending set.
        assert {292, 796} <= {item["officer_id"] for item in members + alternates
                              if not item["birth_year"] or not item["native_place"]}

    detail = client.get(
        "/api/v1/central/institutions/party:central_committee", params={"date": "2026-10-29"}
    ).json()
    rows = detail["committee_members"]["members"] + detail["committee_alternates"]["members"]
    ids = {row["officer_id"] for row in rows}
    assert 836 in ids and 825 not in ids
    assert len(ids) == 376


def test_committee_lookup_disambiguates_homonyms(monkeypatch) -> None:
    from app.services.central import central_service

    people = {i: {"id": i, "name": "同名测试"} for i in (836, 880)}
    monkeypatch.setattr(central_service, "_canonical_people", lambda: people)
    url = "/api/v1/central/committee"
    assert client.get(url, params={"name": "同名测试"}).status_code == 409
    assert client.get(url, params={"officer_id": 99999}).status_code == 404
    assert client.get(url, params={"officer_id": 825, "name": "同名测试"}).status_code == 422
    assert client.get(url).status_code == 422
    for oid, kind in [(836, "member"), (880, "alternate")]:
        body = client.get(url, params={"officer_id": oid, "date": "2026-10-29"}).json()
        assert body["officer_id"] == oid
        assert body["committee"]["type"] == kind


def test_central_indexes_use_registered_ids() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    ids = {str(person["id"]) for person in data["officers"]}
    for section in ("central_memberships", "central_party_roles"):
        assert data[section] and set(data[section]) <= ids
    url = "/api/v1/central/committee"
    by_id = client.get(url, params={"officer_id": 333}).json()
    by_name = client.get(url, params={"name": by_id["name"]}).json()
    assert by_id == by_name
    assert by_id["party_roles"] == data["central_party_roles"]["333"]


def test_institution_contract_endpoint() -> None:
    detail = client.get(
        "/api/v1/institutions/central/party:central_committee",
        params={"date": "2026-10-29"},
    ).json()
    assert detail["schema_version"] == 1
    assert detail["entity_type"] == "central"
    assert detail["name"] == "中国共产党中央委员会"
    assert detail["committee_stats"]["actual_members"] == 184
    assert any(
        section["key"] == "roster" and section["available"]
        for section in detail["sections"]
    )
    assert detail["children"]

    assert client.get(
        "/api/v1/institutions/not-a-type/party:central_committee"
    ).status_code == 422
    assert client.get(
        "/api/v1/institutions/province/party:central_committee"
    ).status_code == 404


def test_institution_sections_and_leader_ranks_come_from_backend() -> None:
    detail = client.get(
        "/api/v1/institutions/central/party:politburo",
        params={"date": "2026-10-29"},
    ).json()
    assert detail["leaders"]
    assert all(
        leader.get("rank_level") and leader.get("rank_label")
        for leader in detail["leaders"]
    )
    assert any(leader["rank_level"] == "vice_national_leader" for leader in detail["leaders"])
    assert {section["key"] for section in detail["sections"] if section["available"]} >= {
        "overview", "leaders", "history",
    }
    outside = client.get(
        "/api/v1/institutions/central/party:politburo",
        params={"date": "2012-11-08"},
    ).json()
    history = next(section for section in outside["sections"] if section["key"] == "history")
    assert history["available"] is False

def test_politburo_rank_is_vice_national() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    ranks = {
        org["id"]: org.get("institution_rank")
        for org in data["organizations"]
    }
    assert ranks["party:politburo"] == "vice_national_leader"
    assert ranks["party:politburo_standing"] == "national_leader"
    assert ranks["party:secretariat"] == "vice_national_leader"

def test_expelled_politburo_members_are_not_current() -> None:
    detail = client.get(
        "/api/v1/institutions/central/party:politburo",
        params={"date": "2026-10-29"},
    ).json()
    names = {leader["name"] for leader in detail["leaders"]}
    assert "何卫东" not in names
    assert "张又侠" not in names
    assert "马兴瑞" not in names
    assert "张升民" in names
    assert len(detail["leaders"]) == 22

def test_elected_politburo_members_keep_expelled_labels() -> None:
    org = client.get(
        "/api/v1/central/org",
        params={"team": "party", "date": "2026-10-29"},
    ).json()
    politburo = next(
        item for item in org["institutions"] if item["id"] == "party:politburo"
    )
    elected = {member["name"]: member for member in politburo["elected_members"]}
    assert len(elected) == 24
    for name in ["何卫东", "张又侠", "马兴瑞"]:
        assert elected[name]["member_status"] == "expelled"
        assert elected[name]["member_status_label"] == "已开除"
    assert "张升民" not in elected
    assert len(politburo["leaders"]) == 22

def test_politburo_membership_change_lines() -> None:
    org = client.get(
        "/api/v1/central/org",
        params={"team": "party", "date": "2026-10-29"},
    ).json()
    politburo = next(
        item for item in org["institutions"] if item["id"] == "party:politburo"
    )
    changes = politburo["membership_changes"]
    labels = [item["label"] for item in changes]
    assert labels == [
        "二十届四中全会除名",
        "二十届五中全会除名",
        "二十届五中全会增选",
    ]
    assert changes[0]["members"] == ["何卫东"]
    assert set(changes[1]["members"]) == {"张又侠", "马兴瑞"}
    assert changes[2]["members"] == ["张升民"]

def test_politburo_roster_contains_added_member() -> None:
    org = client.get(
        "/api/v1/central/org",
        params={"team": "party", "date": "2026-10-29"},
    ).json()
    politburo = next(
        item for item in org["institutions"] if item["id"] == "party:politburo"
    )
    roster = {member["name"]: member for member in politburo["roster_members"]}
    assert len(roster) == 25
    assert roster["张升民"]["member_status"] == "added"
    assert roster["张升民"]["member_status_label"] == "新增选"
    assert roster["张升民"]["tenure_status"] == "active"
    assert roster["张升民"]["tenure_status_label"] == "在任"
    assert "二十届中央军委委员" in {
        role["label"] for role in roster["张升民"]["party_roles"]
    }

def test_collegial_body_composition_display() -> None:
    org = client.get(
        "/api/v1/central/org",
        params={"team": "party", "date": "2026-10-29"},
    ).json()
    by_id = {item["id"]: item for item in org["institutions"]}
    assert by_id["party:politburo_standing"]["composition"]["display"] == "7"
    assert by_id["party:secretariat"]["composition"]["display"] == "7"
    assert by_id["party:politburo"]["composition"] == {
        "initial": 24,
        "removed": 3,
        "added": 1,
        "current": 22,
        "display": "22",
    }


def test_military_team_label_is_central_military_commission() -> None:
    overview = client.get("/api/v1/central/overview", params={"date": "2026-10-29"}).json()
    assert overview["teams"]["military"]["label"] == "中央军委"


def test_state_collegial_body_composition_display() -> None:
    by_id: dict[str, dict] = {}
    for team in ("government", "military", "congress", "cppcc"):
        org = client.get(
            "/api/v1/central/org", params={"team": team, "date": "2026-10-29"}
        ).json()
        for item in org["institutions"]:
            by_id[item["id"]] = item
    assert by_id["government:vice_premiers"]["composition"] == {
        "initial": 4, "removed": 0, "added": 0, "current": 4, "display": "4",
    }
    assert by_id["government:state_councillors"]["composition"] == {
        "initial": 5, "removed": 2, "added": 0, "current": 3, "display": "3",
    }
    assert by_id["other:military_vice"]["composition"] == {
        "initial": 2, "removed": 2, "added": 0, "current": 0, "display": "0",
    }
    assert by_id["other:military_members"]["composition"] == {
        "initial": 3, "removed": 2, "added": 0, "current": 1, "display": "1",
    }
    assert by_id["congress:vice_chairs"]["composition"] == {
        "initial": 14, "removed": 0, "added": 0, "current": 14, "display": "14",
    }
    assert by_id["cppcc:vice_chairs"]["composition"] == {
        "initial": 23, "removed": 0, "added": 0, "current": 23, "display": "23",
    }


def test_state_collegial_body_membership_changes() -> None:
    government = client.get(
        "/api/v1/central/org", params={"team": "government", "date": "2026-10-29"}
    ).json()
    councillors = next(
        item for item in government["institutions"]
        if item["id"] == "government:state_councillors"
    )
    changes = councillors["membership_changes"]
    assert [change["label"] for change in changes] == ["2023-10-23免职"]
    assert set(changes[0]["members"]) == {"李尚福", "秦刚"}

    military = client.get(
        "/api/v1/central/org", params={"team": "military", "date": "2026-10-29"}
    ).json()
    vice = next(
        item for item in military["institutions"] if item["id"] == "other:military_vice"
    )
    changes = vice["membership_changes"]
    assert [change["label"] for change in changes] == ["2025-10-22免职", "2026-10-28免职"]
    assert set(changes[0]["members"]) == {"何卫东"}
    assert set(changes[1]["members"]) == {"张又侠"}


def test_roster_evidence_is_scoped_and_time_sensitive() -> None:
    url = "/api/v1/central/institutions/party:central_committee"
    for day, promotions in [("2022-10-23", 0), ("2024-07-18", 3),
                            ("2025-10-22", 3), ("2025-10-23", 14), ("2026-10-29", 24)]:
        body = client.get(url, params={"date": day}).json()
        members = body["committee_members"]["members"]
        alternates = body["committee_alternates"]["members"]
        assert len(members) + len(alternates) == 376 + promotions
        assert all(row["evidence"] for row in members + alternates)
        assert all(ref["published_at"] <= day and ref["url"].startswith("https://")
                   for row in members + alternates for ref in row["evidence"])
        assert sum(ref["scope"] == "promotion" for row in alternates
                   for ref in row["evidence"]) == promotions
    review = next(row for row in members if row["officer_id"] == 836)
    assert not any(ref.get("review") for ref in review["evidence"])
    assert [(ref["source_id"], ref["ordinal"]) for ref in review["evidence"]] == [(3, 12), (5, 6)]
    alternate = next(row for row in alternates if row["officer_id"] == 836)
    assert [ref["source_id"] for ref in alternate["evidence"]] == [3, 1379, 5]
    assert not any(ref.get("review") for ref in alternate["evidence"])
    historical = client.get(url, params={"date": "2022-10-22"}).json()
    assert all(ref["source_id"] >= 21 for row in historical["committee_members"]["members"]
               for ref in row["evidence"])


def test_committee_decision_evidence_appears_on_confirmation_day() -> None:
    from collections import Counter

    url = "/api/v1/central/institutions/party:central_committee"
    for day, expected in [
        ("2024-07-17", 0), ("2024-07-18", 4),
        ("2025-10-22", 4), ("2025-10-23", 18),
        ("2026-10-28", 18), ("2026-10-29", 52),
    ]:
        body = client.get(url, params={"date": day}).json()
        rows = body["committee_members"]["members"] + body["committee_alternates"]["members"]
        decisions = [(row, ref) for row in rows for ref in row["evidence"]
                     if ref["scope"] in ("expelled", "resigned", "removed")]
        assert len(decisions) == expected
        assert all(row["status"] == ref["scope"] for row, ref in decisions)
    assert Counter(ref["scope"] for _, ref in decisions) == {
        "expelled": 50, "resigned": 1, "removed": 1,
    }
    assert {row["officer_id"]: ref["ordinal"] for row, ref in decisions
            if row["officer_id"] in (338, 202, 838)} == {338: 1, 202: 3, 838: 33}


def test_roster_reviews_require_published_evidence() -> None:
    def at(day):
        data = client.get("/api/v1/central/institutions/party:central_committee",
                          params={"date": day}).json()
        return {row["officer_id"]: row for section in ("committee_members", "committee_alternates")
                for row in data[section]["members"]}

    before = at("2024-06-26")[364]
    assert before["status"] == "review_pending"
    assert all(ref["scope"] != "review" for ref in before["evidence"])
    after = at("2024-06-27")[364]
    assert after["status"] == "under_investigation"
    assert after["evidence"][-1]["event_date"] == "2023-08-31"
    assert at("2024-11-28")[409]["status"] == "suspension"
    rows = at("2026-10-29")
    assert {oid for oid, r in rows.items() if r["status"] == "review_pending"} == set()
    assert {413, 419, 428, 438, 799} <= {oid for oid, r in rows.items()
                                        if r["status"] == "under_investigation"}
    assert rows[413]["evidence"][-1]["source_id"] == 1837
    assert rows[799]["evidence"][-1]["source_id"] == 1838
    assert rows[129]["status"] == "active"
    assert at("2026-11-13")[129]["status"] == "under_investigation"
    assert rows[202]["status"] == "expelled"
    assert [r["scope"] for r in rows[202]["evidence"]] == ["election", "review", "expelled"]


def test_historical_roster_documents_and_transitions() -> None:
    url = "/api/v1/central/institutions/party:central_committee"
    for day, initial, alternates, promotions in [
        ("2012-11-15", 205, 171, 0), ("2014-10-22", 205, 171, 0),
        ("2014-10-23", 205, 171, 3), ("2015-10-29", 205, 171, 6),
        ("2016-10-27", 205, 171, 8), ("2017-10-24", 205, 171, 19),
        ("2017-10-25", 204, 172, 0), ("2019-10-31", 204, 172, 2),
        ("2022-10-11", 204, 172, 2), ("2022-10-12", 204, 172, 5),
        ("2022-10-22", 204, 172, 5),
    ]:
        body = client.get(url, params={"date": day}).json()
        members = body["committee_members"]["members"]
        others = body["committee_alternates"]["members"]
        stats = body["committee_stats"]
        assert len(members) == initial + promotions
        assert len(others) == alternates
        assert stats["promoted_alternates"] == stats["replacement_members"] == promotions
        assert stats["current_members"] == initial + promotions - stats["departed_members"]
        assert len({row["roster_ref"] for row in members + others}) == 376
        for row in members + others:
            assert row["evidence"][0]["scope"] == "election"
            assert all(ref["published_at"] <= day for ref in row["evidence"])
            assert row["status"] != "term_ended"
    assert stats["current_alternates"] == 163
    assert stats["current_members"] == 204
    military = next(r for r in members if r["roster_ref"] == "23:11")
    civilian = next(r for r in members if r["roster_ref"] == "24:4")
    assert military["officer_id"] is None and civilian["officer_id"] == 106
    assert [s["source_id"] for s in civilian["evidence"]] == [24, 30]
    obit = next(r for r in others if r["roster_ref"] == "24:13")
    assert obit["status"] == "deceased" and obit["evidence"][-1]["event_date"] is None


def test_history_allows_last_day_and_hides_future_documents() -> None:
    url = "/api/v1/central/committee"
    for day, kind in [("2022-10-11", "alternate"), ("2022-10-12", "member"),
                      ("2022-10-22", "member")]:
        row = client.get(url, params={"officer_id": 106, "date": day}).json()["committee"]
        assert row["type"] == kind and row["status"] == "active"
    url = "/api/v1/central/institutions/party:central_committee"
    for day, count in [("2016-08-27", 2), ("2016-08-28", 2), ("2016-09-02", 3)]:
        rows = client.get(url, params={"date": day}).json()["committee_members"]["members"]
        member = next(row for row in rows if row["roster_ref"] == "22:5")
        assert len(member["evidence"]) == count
        assert member["status"] == ("active" if day == "2016-08-27" else "deceased")


def test_historical_notices_follow_publication_and_confirmation_dates() -> None:
    url = "/api/v1/central/institutions/party:central_committee"
    for day, status, count in [
        ("2021-10-01", "active", 1),
        ("2021-10-02", "under_investigation", 2),
        ("2022-03-31", "pending_confirmation", 3),
        ("2022-10-12", "expelled", 4),
    ]:
        data = client.get(url, params={"date": day}).json()
        row = next(r for r in data["committee_members"]["members"] if r["roster_ref"] == "23:195")
        assert row["status"] == status
        assert [e["scope"] for e in row["evidence"]] == [
            "election", "review", "discipline_notice", "expelled"
        ][:count]
        stats = data["committee_stats"]
        assert stats["actual_members"] == (
            stats["current_members"] - stats["under_investigation"] - stats["pending_confirmation_members"]
        )
        assert stats["actual_alternates"] == (
            stats["current_alternates"] - stats["under_investigation_alternates"]
            - stats["pending_confirmation_alternates"]
        )
    data = client.get(url, params={"date": "2016-12-29"}).json()
    row = next(r for r in data["committee_members"]["members"] if r["roster_ref"] == "21:26")
    assert [e["scope"] for e in row["evidence"]] == ["election", "judicial"]
    assert row["status"] == "active"


def test_president_team_contains_vice_president_with_verified_source() -> None:
    org = client.get(
        "/api/v1/central/org", params={"team": "president", "date": "2026-10-29"}
    ).json()
    assert [item["id"] for item in org["institutions"]] == [
        "president:state_president",
        "president:vice_president",
    ]
    vice = org["institutions"][1]
    assert vice["name"] == "国家副主席"
    assert vice["parent_id"] == "president:state_president"
    assert vice["group_type"] == "leadership"
    assert vice["institution_type"] == "state_leadership"
    assert vice["institution_rank"] == "vice_national_leader"
    assert vice["level"] == 2
    assert vice["sort_order"] == 46
    assert [(item["name"], item["title"]) for item in vice["leaders"]] == [("韩正", "副主席")]
    leader = vice["leaders"][0]
    assert leader["officer_id"] == 66
    assert leader["seat_id"] == "president:vice_president:seat:17f11c3e6c8a"
    assert leader["start_date"] == "2023-03-10" and leader["end_date"] is None
    assert leader["verified"] is True
    assert leader["source"]["id"] == 1662
    assert leader["source"]["url"] == "https://www.gov.cn/guoqing/2023-03/10/content_5745803.htm"
    assert "第三号" in leader["source"]["locator"] and "韩正" in leader["source"]["locator"]

    overview = client.get("/api/v1/central/overview", params={"date": "2026-10-29"}).json()
    assert overview["teams"]["president"]["count"] == 2
    assert overview["teams"]["president"]["leader"]["title"] == "主席"

    detail = client.get(
        "/api/v1/institutions/central/president:vice_president",
        params={"date": "2026-10-29"},
    ).json()
    assert [seat["title"] for seat in detail["seats"]] == ["国家副主席"]
    assert detail["leaders"][0]["full_title"] == "国家副主席"
    assert detail["leaders"][0]["source"]["locator"].startswith("公告第三号正文")


def test_vice_president_election_dates_and_future_history() -> None:
    expected = [
        ("2012-11-08", "习近平", "2008-03-15", "2013-03-13", 1659),
        ("2013-03-14", "李源潮", "2013-03-14", "2018-03-16", 1660),
        ("2018-03-17", "王岐山", "2018-03-17", "2023-03-09", 1661),
        ("2023-03-10", "韩正", "2023-03-10", None, 1662),
    ]
    url = "/api/v1/institutions/central/president:vice_president"
    for day, name, start, end, source_id in expected:
        detail = client.get(url, params={"date": day}).json()
        assert [(item["name"], item["start_date"], item["end_date"])
                for item in detail["leaders"]] == [(name, start, end)]
        assert len(detail["history"]) == 4
        current = next(item for item in detail["history"] if item["officer_id"] == 66)
        assert current["verified"] is True
        leader = next(item for item in detail["history"] if item["start_date"] == start)
        assert leader["source"]["id"] == source_id
        assert leader["source"]["locator"]

    before = client.get(url, params={"date": "2023-01-01"}).json()
    assert [(item["name"], item["tenure_status"], item["tenure_status_label"])
            for item in before["history"]] == [
        ("习近平", "ended", "已离任"),
        ("李源潮", "ended", "已离任"),
        ("王岐山", "active", "在任"),
        ("韩正", "future", "尚未到任"),
    ]

    data = json.loads(DATASET.read_text(encoding="utf-8"))
    seat = next(item for item in data["positions"]
                if item["position_uid"] == "central:president:vice_president:seat:17f11c3e6c8a")
    assert seat["organization_id"] == "president:vice_president"
    assert seat["title"] == "国家副主席"
    assert seat["rank_level"] == "vice_national_leader"
    assert seat["team_group"] == "central_principal"
    terms = sorted((item for item in data["tenures"] if item["position_id"] == seat["id"]),
                   key=lambda item: item["start_date"])
    assert [(item["officer_id"], item["start_date"], item["end_date"], item["source_id"])
            for item in terms] == [
        (333, "2008-03-15", "2013-03-13", 1659),
        (623, "2013-03-14", "2018-03-16", 1660),
        (518, "2018-03-17", "2023-03-09", 1661),
        (66, "2023-03-10", None, 1662),
    ]
    assert all(item["verified"] is True and item["source_locator"] for item in terms)
    assert [item.get("end_source_id") for item in terms] == [1660, 1661, 1662, None]


def test_state_president_history_uses_election_sources() -> None:
    detail = client.get(
        "/api/v1/institutions/central/president:state_president",
        params={"date": "2026-10-29"},
    ).json()
    assert [item["source"]["id"] for item in detail["history"]] == [
        1658, 1660, 1661, 1662,
    ]
    assert all(item["verified"] is True for item in detail["history"])
    assert [seat["title"] for seat in detail["seats"]] == ["国家主席"]
    assert client.get("/api/v1/meta/vocabulary").json()["institution_types"]["state_leadership"]["label"] == "国家主席机构"


def test_central_team_terms_use_each_systems_own_series() -> None:
    vocabulary = client.get("/api/v1/meta/vocabulary").json()
    assert vocabulary["central_team_terms"] == {
        "party": "party",
        "congress": "congress",
        "president": "congress",
        "government": "congress",
        "military": "party",
        "cppcc": "cppcc",
    }
    expected = {
        "party": [
            (18, "十八届", "2012-11-15", "2012-11-15", "2017-10-24"),
            (19, "十九届", "2017-10-25", "2017-10-25", "2022-10-22"),
            (20, "二十届", "2022-10-23", "2022-10-23", None),
        ],
        "congress": [
            (12, "十二届", "2013-03-05", "2013-03-17", "2018-03-04"),
            (13, "十三届", "2018-03-05", "2018-03-20", "2023-03-04"),
            (14, "十四届", "2023-03-05", "2023-03-13", None),
        ],
        "cppcc": [
            (12, "十二届", "2013-03-03", "2013-03-11", "2018-03-02"),
            (13, "十三届", "2018-03-03", "2018-03-16", "2023-03-03"),
            (14, "十四届", "2023-03-04", "2023-03-12", None),
        ],
    }
    for series, rows in expected.items():
        actual = vocabulary["central_term_series"][series]
        assert [
            (item["ordinal"], item["label"], item["start"], item["anchor"], item["end"])
            for item in actual
        ] == rows
        for item in actual:
            assert item["start"] <= item["anchor"]
            assert item["end"] is None or item["anchor"] <= item["end"]

    # The shared party term table must use the official first-plenum boundary.
    terms = {item["ordinal"]: item for item in vocabulary["terms"]}
    assert terms[19]["end"] == "2022-10-22"
    assert terms[20]["start"] == "2022-10-23"


def test_central_team_term_anchors_show_matching_institutions_and_leaders() -> None:
    expected = {
        "party": [
            ("2012-11-15", "十八届", "习近平"),
            ("2017-10-25", "十九届", "习近平"),
            ("2022-10-23", "二十届", "习近平"),
        ],
        "military": [
            ("2012-11-15", "十八届", "习近平"),
            ("2017-10-25", "十九届", "习近平"),
            ("2022-10-23", "二十届", "习近平"),
        ],
        "congress": [
            ("2013-03-17", "十二届", "张德江"),
            ("2018-03-20", "十三届", "栗战书"),
            ("2023-03-13", "十四届", "赵乐际"),
        ],
        "president": [
            ("2013-03-17", "十二届", "习近平"),
            ("2018-03-20", "十三届", "习近平"),
            ("2023-03-13", "十四届", "习近平"),
        ],
        "government": [
            ("2013-03-17", "十二届", "李克强"),
            ("2018-03-20", "十三届", "李克强"),
            ("2023-03-13", "十四届", "李强"),
        ],
        "cppcc": [
            ("2013-03-11", "十二届", "俞正声"),
            ("2018-03-16", "十三届", "汪洋"),
            ("2023-03-12", "十四届", "王沪宁"),
        ],
    }
    roots = {
        "party": "party:general_secretary",
        "military": "other:military",
        "congress": "congress:npc",
        "president": "president:state_president",
        "government": "government:state_council",
        "cppcc": "cppcc:committee",
    }
    for team, rows in expected.items():
        for day, label, leader_name in rows:
            overview = client.get("/api/v1/central/overview", params={"date": day}).json()
            org = client.get(
                "/api/v1/central/org", params={"team": team, "date": day}
            ).json()
            detail = client.get(
                f"/api/v1/central/institutions/{roots[team]}", params={"date": day}
            ).json()
            assert overview["teams"][team]["term"]["label"] == label
            assert overview["teams"][team]["term"]["anchor"] == day
            assert overview["teams"][team]["term_label"] == label
            assert overview["teams"][team]["leader"]["name"] == leader_name
            assert org["term"] == overview["teams"][team]["term"]
            assert org["term_label"] == label
            assert org["terms"] == overview["teams"][team]["terms"]
            assert detail["term"] == org["term"]
            assert detail["term_label"] == label
            assert any(item["leaders"] for item in org["institutions"])

    other = client.get(
        "/api/v1/central/org", params={"team": "other", "date": "2026-10-29"}
    ).json()
    assert other["term"] is None
    assert other["term_label"] is None
    assert other["terms"] == []


def test_historical_state_composition_uses_system_term_ordinal() -> None:
    cases = [
        ("government", "2013-03-17", "government:vice_premiers", 4),
        ("government", "2018-03-20", "government:vice_premiers", 4),
        ("government", "2023-03-13", "government:vice_premiers", 4),
        ("congress", "2018-03-20", "congress:vice_chairs", 14),
        ("cppcc", "2018-03-16", "cppcc:vice_chairs", 23),
        ("military", "2017-10-25", "other:military_vice", 2),
    ]
    for team, day, inst_id, initial in cases:
        org = client.get(
            "/api/v1/central/org", params={"team": team, "date": day}
        ).json()
        inst = next(item for item in org["institutions"] if item["id"] == inst_id)
        assert inst["composition"]["initial"] == initial
        assert inst["composition"]["current"] >= inst["composition"]["initial"]


def test_departure_line_follows_position_tenure_not_committee_status() -> None:
    def councillors(day: str) -> dict:
        org = client.get(
            "/api/v1/central/org", params={"team": "government", "date": day}
        ).json()
        return next(
            item for item in org["institutions"]
            if item["id"] == "government:state_councillors"
        )

    # 李尚福、秦刚的国务委员任期至 2023-10-23（含当日）。
    before = councillors("2023-10-23")
    rows = {row["name"]: row for row in before["roster_members"]}
    for name in ("李尚福", "秦刚"):
        assert rows[name]["tenure_status"] == "active"
        assert rows[name]["tenure_status_label"] == "在任"
    assert before["composition"] == {
        "initial": 5, "removed": 0, "added": 0, "current": 5, "display": "5",
    }
    assert before["membership_changes"] == []

    after = councillors("2023-10-24")
    rows = {row["name"]: row for row in after["roster_members"]}
    for name in ("李尚福", "秦刚"):
        assert rows[name]["tenure_status"] == "ended"
        assert rows[name]["tenure_status_label"] == "已离任"
    # 此时两人的中央委员身份记录还不是“已离任”类状态；
    # 划线只由机构岗位任期结束决定，不受委员身份状态影响。
    assert rows["李尚福"]["member_status"] == "review_pending"
    assert rows["秦刚"]["member_status"] == "active"
    assert after["composition"] == {
        "initial": 5, "removed": 2, "added": 0, "current": 3, "display": "3",
    }
    changes = after["membership_changes"]
    assert len(changes) == 1
    assert changes[0]["change_type"] == "removed"
    assert changes[0]["event"] == "2023-10-23"
    assert changes[0]["label"] == "2023-10-23免职"
    assert set(changes[0]["members"]) == {"李尚福", "秦刚"}


def test_active_officer_with_ended_committee_term_is_not_departed() -> None:
    # 2017-10-25 已进入十九届中央委员会，但十二届全国人大、国务院
    # 的部分领导岗位仍在任；不能因中央委员任期结束而给岗位划线。
    congress = client.get(
        "/api/v1/central/org", params={"team": "congress", "date": "2017-10-25"}
    ).json()
    vice_chairs = next(
        item for item in congress["institutions"]
        if item["id"] == "congress:vice_chairs"
    )
    row = next(
        row for row in vice_chairs["roster_members"] if row["name"] == "李建国"
    )
    assert row["member_status"] == "term_ended"
    assert row["tenure_status"] == "active"
    assert vice_chairs["composition"] == {
        "initial": 13, "removed": 0, "added": 0, "current": 13, "display": "13",
    }
    assert vice_chairs["membership_changes"] == []

    government = client.get(
        "/api/v1/central/org", params={"team": "government", "date": "2017-10-25"}
    ).json()
    vice_premiers = next(
        item for item in government["institutions"]
        if item["id"] == "government:vice_premiers"
    )
    row = next(
        row for row in vice_premiers["roster_members"] if row["name"] == "张高丽"
    )
    assert row["member_status"] == "term_ended"
    assert row["tenure_status"] == "active"
    assert vice_premiers["composition"]["removed"] == 0


def test_position_departure_counts_without_committee_departure_status() -> None:
    org = client.get(
        "/api/v1/central/org", params={"team": "party", "date": "2017-07-25"}
    ).json()
    politburo = next(
        item for item in org["institutions"] if item["id"] == "party:politburo"
    )
    row = next(
        row for row in politburo["roster_members"] if row["name"] == "孙政才"
    )
    assert row["member_status"] == "under_investigation"
    assert row["tenure_status"] == "ended"
    assert politburo["composition"] == {
        "initial": 25, "removed": 1, "added": 0, "current": 24, "display": "24",
    }
    changes = politburo["membership_changes"]
    assert len(changes) == 1
    assert changes[0]["change_type"] == "removed"
    assert changes[0]["members"] == ["孙政才"]


def test_initial_roster_includes_cross_term_tenures_without_false_additions() -> None:
    for team, day, inst_id, initial in [
        ("congress", "2018-03-20", "congress:vice_chairs", 14),
        ("cppcc", "2018-03-16", "cppcc:vice_chairs", 23),
        ("congress", "2022-10-23", "congress:vice_chairs", 14),
    ]:
        org = client.get(
            "/api/v1/central/org", params={"team": team, "date": day}
        ).json()
        inst = next(item for item in org["institutions"] if item["id"] == inst_id)
        assert inst["composition"] == {
            "initial": initial,
            "removed": 0,
            "added": 0,
            "current": initial,
            "display": str(initial),
        }, (day, inst_id)
        assert len(inst["elected_members"]) == len(inst["roster_members"]) == initial
        assert inst["membership_changes"] == []

    org = client.get(
        "/api/v1/central/org", params={"team": "cppcc", "date": "2022-10-23"}
    ).json()
    vice_chairs = next(
        item for item in org["institutions"] if item["id"] == "cppcc:vice_chairs"
    )
    assert vice_chairs["composition"] == {
        "initial": 23, "removed": 1, "added": 0, "current": 22, "display": "22",
    }
    assert [change["label"] for change in vice_chairs["membership_changes"]] == [
        "2020-02-12免职",
    ]


def test_state_leadership_term_switch_uses_first_appointment_day() -> None:
    cases = [
        ("government", "government:state_councillors", 5),
        ("government", "government:vice_premiers", 4),
        ("congress", "congress:vice_chairs", 14),
        ("cppcc", "cppcc:vice_chairs", 23),
    ]
    for team, inst_id, count in cases:
        org = client.get(
            "/api/v1/central/org", params={"team": team, "date": "2023-03-12"}
        ).json()
        inst = next(item for item in org["institutions"] if item["id"] == inst_id)
        assert inst["composition"] == {
            "initial": count,
            "removed": 0,
            "added": 0,
            "current": count,
            "display": str(count),
        }, inst_id
        assert len(inst["elected_members"]) == count
        assert all(
            row["tenure_status"] == "active" for row in inst["roster_members"]
        )
        assert inst["membership_changes"] == []


def test_collegial_baseline_at_coverage_start_is_consistent() -> None:
    party = client.get(
        "/api/v1/central/org", params={"team": "party", "date": "2012-11-08"}
    ).json()
    standing = next(
        item for item in party["institutions"]
        if item["id"] == "party:politburo_standing"
    )
    assert standing["composition"] == {
        "initial": 9, "removed": 0, "added": 0, "current": 9, "display": "9",
    }
    assert len(standing["elected_members"]) == len(standing["roster_members"]) == 9
    assert standing["membership_changes"] == []

    government = client.get(
        "/api/v1/central/org", params={"team": "government", "date": "2012-11-08"}
    ).json()
    state_councillors = next(
        item for item in government["institutions"]
        if item["id"] == "government:state_councillors"
    )
    assert state_councillors["composition"] == {
        "initial": 5, "removed": 0, "added": 0, "current": 5, "display": "5",
    }
    assert state_councillors["membership_changes"] == []

    military = client.get(
        "/api/v1/central/org", params={"team": "military", "date": "2012-11-08"}
    ).json()
    vice_chairs = next(
        item for item in military["institutions"]
        if item["id"] == "other:military_vice"
    )
    assert vice_chairs["composition"] == {
        "initial": 3, "removed": 0, "added": 0, "current": 3, "display": "3",
    }


def test_single_principal_uses_same_tenure_status_rule() -> None:
    # 2016 年尚未进入二十届时态窗口，详情历任仍需按查询日给出岗位状态。
    detail = client.get(
        "/api/v1/central/institutions/president:vice_president",
        params={"date": "2016-01-01"},
    ).json()
    status = {
        row["name"]: (row["tenure_status"], row["tenure_status_label"])
        for row in detail["history"]
    }
    assert status["习近平"] == ("ended", "已离任")
    assert status["李源潮"] == ("active", "在任")
    assert status["王岐山"] == ("future", "尚未到任")
    assert status["韩正"] == ("future", "尚未到任")
    assert [row["name"] for row in detail["leaders"]] == ["李源潮"]
    assert detail["leaders"][0]["tenure_status"] == "active"
    assert "composition" not in detail


def test_six_team_composition_roster_and_changes_share_one_tenure_rule() -> None:
    from datetime import date

    from app.services.central import central_service

    teams = {
        "party": [
            "party:politburo", "party:politburo_standing", "party:secretariat",
        ],
        "congress": ["congress:vice_chairs"],
        "government": [
            "government:vice_premiers", "government:state_councillors",
        ],
        "military": ["other:military_vice", "other:military_members"],
        "cppcc": ["cppcc:vice_chairs"],
    }
    days = [
        "2017-07-25", "2017-10-25", "2018-03-16", "2018-03-20", "2022-10-23",
        "2023-03-12", "2023-10-23", "2023-10-24", "2025-10-23", "2026-10-29",
    ]
    for day in days:
        stamp = date.fromisoformat(day)
        for inst_ids in teams.values():
            for inst_id in inst_ids:
                inst = central_service._decorate(
                    central_service.by_id[inst_id], stamp
                )
                elected = inst["elected_members"]
                roster = inst["roster_members"]
                current = inst["leaders"]
                initial_ids = {row["officer_id"] for row in elected}
                current_ids = {row["officer_id"] for row in current}
                assert len(initial_ids) == len(elected), (day, inst_id)
                for row in roster:
                    start = row["start_date"]
                    end = row.get("end_date")
                    expected = (
                        "future" if day < start
                        else "active" if not end or day <= end
                        else "ended"
                    )
                    assert row["tenure_status"] == expected, (
                        day, inst_id, row["name"],
                    )
                    assert row.get("tenure_status_label"), (day, inst_id, row["name"])
                comp = inst["composition"]
                assert comp == {
                    "initial": len(initial_ids),
                    "removed": len(initial_ids - current_ids),
                    "added": len(current_ids - initial_ids),
                    "current": len(current_ids),
                    "display": str(len(current_ids)),
                }, (day, inst_id)
                removed_ids = initial_ids - current_ids
                added_ids = current_ids - initial_ids
                changes = inst.get("membership_changes") or []
                removed_names = {
                    name for change in changes
                    if change["change_type"] == "removed"
                    for name in change["members"]
                }
                added_names = {
                    name for change in changes
                    if change["change_type"] == "added"
                    for name in change["members"]
                }
                assert removed_names == {
                    row["name"] for row in elected
                    if row["officer_id"] in removed_ids
                }, (day, inst_id)
                assert added_names == {
                    row["name"] for row in current
                    if row["officer_id"] in added_ids
                }, (day, inst_id)
                for row in current:
                    assert row["tenure_status"] == "active", (day, inst_id, row["name"])
        # 单一正职（principal 单席）：同一套岗位任期规则，包含无合议名单的
        # 国家主席系统，以及尚未进入二十届时态窗口的历史日期。
        for inst_id in ("president:state_president", "president:vice_president"):
            inst = central_service.by_id[inst_id]
            decorated = central_service._decorate(inst, stamp)
            assert not decorated.get("elected_members")
            assert all(
                row["tenure_status"] == "active"
                for row in decorated["leaders"]
            ), (day, inst_id)
            history = central_service._dataset_leaders(inst, history_as_of=stamp)
            for row in history:
                start = row["start_date"]
                end = row.get("end_date")
                expected = (
                    "future" if day < start
                    else "active" if not end or day <= end
                    else "ended"
                )
                assert row["tenure_status"] == expected, (
                    day, inst_id, row["name"],
                )


def test_military_commission_members_use_official_removal_dates() -> None:
    org = client.get(
        "/api/v1/central/org", params={"team": "military", "date": "2026-12-24"}
    ).json()
    by_id = {item["id"]: item for item in org["institutions"]}
    members = by_id["other:military_members"]
    assert members["composition"] == {
        "initial": 3, "removed": 2, "added": 0, "current": 1, "display": "1",
    }
    roster = {row["name"]: row for row in members["roster_members"]}
    assert roster["张升民"]["tenure_status"] == "active"
    assert roster["张升民"]["end_date"] is None
    assert roster["刘振立"]["tenure_status"] == "ended"
    assert roster["刘振立"]["end_date"] == "2026-08-27"
    assert roster["苗华"]["tenure_status"] == "ended"
    assert roster["苗华"]["end_date"] == "2025-06-26"
    changes = members["membership_changes"]
    removed = {
        change["label"]: set(change["members"])
        for change in changes if change["change_type"] == "removed"
    }
    assert removed["2025-06-26免职"] == {"苗华"}
    assert removed["2026-08-27免职"] == {"刘振立"}
    assert not any(change["change_type"] == "added" for change in changes)

    joint_detail = client.get(
        "/api/v1/central/institutions/other:military_joint",
        params={"date": "2026-12-24"},
    ).json()
    assert [row["name"] for row in joint_detail["leaders"]] == []
    history = {
        row["name"]: row for row in joint_detail["history"]
        if row["title"] == "参谋长"
    }
    assert history["刘振立"]["end_date"] == "2026-08-27"
    assert history["刘振立"]["tenure_status"] == "ended"

    political_detail = client.get(
        "/api/v1/central/institutions/other:military_political",
        params={"date": "2026-12-24"},
    ).json()
    assert [row["name"] for row in political_detail["leaders"]] == ["张升民"]
    old_director = next(
        row for row in political_detail["history"]
        if row["name"] == "苗华" and row["title"] == "主任"
    )
    assert old_director["end_date"] == "2024-11-28"
    assert old_director["end_source"]["id"] == 20

    data = json.loads(DATASET.read_text(encoding="utf-8"))
    tenures = {row["id"]: row for row in data["tenures"]}
    assert tenures[1235]["end_date"] == "2026-08-27"
    assert tenures[1235]["end_source_id"] == 1721
    assert tenures[1236]["end_date"] == "2025-06-26"
    assert tenures[1236]["end_source_id"] == 1720
    assert tenures[1239]["end_date"] == "2026-08-27"
    assert tenures[1239]["end_source_id"] == 1721


def test_no_expelled_or_removed_officer_keeps_an_open_tenure_in_six_teams() -> None:
    from datetime import date

    from app.services.central import central_service

    day = date(2026, 12, 24)
    open_tenures = []
    for team in ("party", "congress", "president", "government", "military", "cppcc"):
        org = central_service.org(team, day)
        for institution in org["institutions"]:
            for leader in institution["leaders"]:
                if leader.get("end_date"):
                    continue
                committee = central_service.committee(leader["officer_id"], day)
                status = committee.get("status") if committee else None
                if status in {"expelled", "removed", "resigned", "deceased"}:
                    open_tenures.append((
                        institution["id"], leader["name"], leader["title"], status,
                    ))
    assert open_tenures == []
