"""The military team is grouped like the State Council team, not one flat list."""
from __future__ import annotations

import json
from collections import Counter

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.services.central import DATASET


def test_military_institutions_have_display_sections_without_changing_team_key():
    data = json.loads(DATASET.read_bytes())
    military = [row for row in data["organizations"]
                if row["team"] == "other" and row["group_type"] == "military"]
    assert len(military) == 53
    assert all(row["section"] and row["section_order"] for row in military)
    assert {row["group_type"] for row in military} == {"military"}
    counts = Counter(row["section"] for row in military
                     if not row["institution_type"].endswith("_group"))
    assert counts == {
        "military_leadership": 3, "military_ministries": 10,
        "military_direct_agencies": 5, "military_joint_command": 1,
        "military_theaters": 5, "military_services": 9,
        "military_armed_police": 1, "military_academies": 3,
        "military_headquarters": 4, "military_regions": 7, "military_arms": 1,
    }


def test_military_team_api_groups_active_and_retired_organs_for_current_date():
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    response = client.get("/api/v1/central/org", params={"team": "military", "date": "2026-12-24"})
    assert response.status_code == 200
    rows = response.json()["institutions"]
    items = [row for row in rows if not row["institution_type"].endswith("_group")]
    assert len(items) == 49
    counts = Counter(
        "military_abolished" if row["status_at"] == "abolished" else row["section"]
        for row in items
    )
    assert counts == {
        "military_leadership": 3, "military_ministries": 10,
        "military_direct_agencies": 5, "military_joint_command": 1,
        "military_theaters": 5, "military_services": 8,
        "military_armed_police": 1, "military_academies": 3,
        "military_abolished": 13,
    }
    by_id = {row["id"]: row for row in rows}
    assert by_id["other:military_office"]["section"] == "military_ministries"
    assert by_id["other:military_planning"]["section"] == "military_direct_agencies"
    assert by_id["other:military_joint_command"]["section"] == "military_joint_command"
    assert by_id["other:theater_east"]["section"] == "military_theaters"
    assert by_id["other:army"]["section"] == "military_services"
    assert by_id["other:armed_police"]["section"] == "military_armed_police"
    assert by_id["other:academy_science"]["section"] == "military_academies"
    assert by_id["other:general_staff"]["status_at"] == "abolished"
    assert by_id["other:general_staff"]["section"] == "military_headquarters"
    # Ranks are military grades, not the civilian "正部级" fallback.
    assert by_id["other:military_joint"]["institution_rank"] == "theater_principal"
    assert by_id["other:military_office"]["institution_rank"] == "theater_deputy"
    assert by_id["other:military_planning"]["institution_rank"] == "corps_principal"
    assert by_id["other:space"]["institution_rank"] == "theater_deputy"
    assert by_id["other:academy_technology"]["institution_rank"] == "corps_principal"

    vocabulary = client.get("/api/v1/meta/vocabulary").json()
    labels = vocabulary["group_labels"]
    assert labels["military_leadership"] == "军委领导"
    assert labels["military_ministries"] == "军委机关部委"
    assert labels["military_direct_agencies"] == "军委直属机构"
    assert labels["military_joint_command"] == "军委联指中心"
    assert labels["military_theaters"] == "五大战区"
    assert labels["military_services"] == "军兵种"
    assert labels["military_armed_police"] == "武警部队"
    assert labels["military_academies"] == "军委直属单位"
    assert labels["military_abolished"] == "已撤销机构"
    assert vocabulary["ranks"]["theater_deputy"] == "副战区级"
    assert vocabulary["ranks"]["corps_principal"] == "正军级"


def test_section_is_stable_under_the_institution_lifetime():
    client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
    response = client.get("/api/v1/central/org", params={"team": "military", "date": "2015-12-31"})
    by_id = {row["id"]: row for row in response.json()["institutions"]}
    # These are future "abolished" in 2026, but their own section is based on
    # institutional type.  The UI only moves them to 已撤销机构 when status_at
    # is actually abolished on the selected date.
    assert by_id["other:general_staff"]["section"] == "military_headquarters"
    assert by_id["other:general_staff"]["status_at"] == "active"
    assert by_id["other:mr_shenyang"]["section"] == "military_regions"
    assert by_id["other:second_artillery"]["section"] == "military_arms"
    assert by_id["other:strategic_support"]["section"] == "military_services"
    assert by_id["other:strategic_support"]["status_at"] == "active"
