"""第十四届全国政协组织建制：分类、层级、数量与公开预算口径。"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app

CENTRAL = Path(__file__).resolve().parent.parent / "app" / "data" / "central.json"
client = TestClient(app)

VICE_CHAIRS = {
    "石泰峰", "胡春华", "沈跃跃", "王勇", "周强", "帕巴拉·格列朗杰",
    "何厚铧", "梁振英", "巴特尔", "苏辉", "邵鸿", "高云龙", "陈武",
    "穆虹", "咸辉", "王东峰", "姜信治", "蒋作君", "何报翔", "王光谦",
    "秦博勇", "朱永新", "杨震",
}
COMMITTEES = {
    "cppcc:proposal": ("全国政协提案委员会", "刘家义"),
    "cppcc:economy": ("全国政协经济委员会", "王国生"),
    "cppcc:agriculture": ("全国政协农业和农村委员会", "王建军"),
    "cppcc:population": ("全国政协人口资源环境委员会", "车俊"),
    "cppcc:education": ("全国政协教科卫体委员会", "陈宝生"),
    "cppcc:law": ("全国政协社会和法制委员会", "徐令义"),
    "cppcc:ethnic": ("全国政协民族和宗教委员会", "张裔炯"),
    "cppcc:hkmo": ("全国政协港澳台侨委员会", "刘赐贵"),
    "cppcc:foreign": ("全国政协外事委员会", "何平"),
    "cppcc:culture": ("全国政协文化文史和学习委员会", "吴英杰"),
}
OFFICE_GENERAL = {
    "cppcc:office_research", "cppcc:office_secretariat", "cppcc:office_liaison",
    "cppcc:office_press", "cppcc:office_foreign", "cppcc:office_personnel",
    "cppcc:office_administration",
}
OFFICE_COMMITTEE = {
    "cppcc:office_proposal", "cppcc:office_economy", "cppcc:office_agriculture",
    "cppcc:office_population", "cppcc:office_education", "cppcc:office_law",
    "cppcc:office_ethnic", "cppcc:office_hkmo", "cppcc:office_foreign_committee",
    "cppcc:office_culture",
}
PUBLIC_INSTITUTIONS = {
    "人民政协报社", "全国政协礼堂", "全国政协干部培训中心（全国政协北戴河管理局）",
    "全国政协办公厅信息中心", "中国政协杂志社", "全国政协机关服务中心",
    "中国政协文史馆", "《教育与职业》杂志社", "《黄埔》杂志社",
}


def central_data() -> dict:
    return json.loads(CENTRAL.read_text(encoding="utf-8"))


def cppcc_items(data: dict) -> list[dict]:
    return [item for item in data["institutions"] if item["team"] == "cppcc"]


def test_cppcc_counts_and_budget_taxonomy() -> None:
    data = central_data()
    note = data["team_notes"]["cppcc"]
    assert note["counts"] == {
        "leadership": 2,
        "deliberative": 1,
        "committees": 10,
        "general_office": 1,
        "public_institutions": 9,
        "enterprises": 1,
        "standing_total": 24,
        "budget_other_groups": 3,
        "nodes_total": 31,
        "groups_total": 2,
        "hidden_nodes": 38,
        "hidden_group_nodes": 2,
    }
    assert note["full_counts"] == {
        "leadership": 2,
        "deliberative": 3,
        "committees": 10,
        "general_office": 1,
        "office_internal": 19,
        "office_general": 7,
        "office_committee_offices": 10,
        "office_party_service": 2,
        "public_institutions": 9,
        "enterprises": 1,
        "standing_total": 45,
        "budget_other_groups": 3,
        "party_organizations": 13,
        "temporary": 4,
        "nodes_total": 69,
        "party_organizations_with_office_committee": 14,
    }
    assert data["teams"]["cppcc"]["count"] == 24
    assert "2023" in note["scope_note"] and "2024" in note["scope_note"]
    assert "待核" in note["scope_note"] and "不是完整" in note["scope_note"]
    assert "不是国家权力机关" in note["nature"]
    assert "预算管理关系不等于组织领导关系" in note["budget_note"]
    content = " ".join(note["gaps"])
    assert "299" in content and "282" in content and "2026-06-24" in content


def test_leadership_under_standing_committee_and_chair_meeting() -> None:
    data = central_data()
    by_id = {item["id"]: item for item in data["institutions"]}
    root = by_id["cppcc:committee"]
    assert root["leaders"] == []
    assert by_id["cppcc:standing_committee"]["parent_id"] == "cppcc:committee"
    assert by_id["cppcc:vice_chairs"]["parent_id"] == "cppcc:standing_committee"
    assert by_id["cppcc:secretary"]["parent_id"] == "cppcc:standing_committee"
    assert by_id["cppcc:standing_committee_members"]["parent_id"] == "cppcc:standing_committee"

    org = client.get("/api/v1/central/org", params={"team": "cppcc", "date": "2026-10-29"}).json()
    inst = {item["id"]: item for item in org["institutions"]}
    assert inst["cppcc:standing_committee"]["leader"]["name"] == "王沪宁"
    assert inst["cppcc:standing_committee"]["leader"]["title"] == "主席"
    vice = inst["cppcc:vice_chairs"]
    assert len(vice["leaders"]) == 23
    assert {leader["name"] for leader in vice["leaders"]} == VICE_CHAIRS
    assert inst["cppcc:secretary"]["leader"]["name"] == "王东峰"

    chair_meeting = inst["cppcc:chair_meeting"]
    assert chair_meeting["parent_id"] == "cppcc:standing_committee"
    assert len(chair_meeting["leaders"]) == 24
    assert {leader["name"] for leader in chair_meeting["leaders"]} == VICE_CHAIRS | {"王沪宁"}
    assert next(leader for leader in chair_meeting["leaders"] if leader["name"] == "王沪宁")["title"] == "主席"
    assert "cppcc:chair_office_meeting" not in inst
    assert "cppcc:secretary_meeting" not in inst
    assert by_id["cppcc:chair_office_meeting"]["parent_id"] == "cppcc:chair_meeting"
    assert by_id["cppcc:secretary_meeting"]["parent_id"] == "cppcc:chair_meeting"
    assert by_id["cppcc:chair_office_meeting"]["hidden"] is True
    assert by_id["cppcc:secretary_meeting"]["hidden"] is True
    assert by_id["cppcc:secretary_meeting"]["leader"]["name"] == "王东峰"
    assert inst["cppcc:plenary"]["counted"] is False
    assert inst["cppcc:standing_committee_members"]["counted"] is False
    assert "299" in inst["cppcc:standing_committee_members"]["data_note"]
    assert "282" in inst["cppcc:standing_committee_members"]["data_note"]


def test_ten_committees_all_in_committee_group_and_directors_are_chairs() -> None:
    data = central_data()
    by_id = {item["id"]: item for item in data["institutions"]}
    assert by_id["cppcc:committees"]["parent_id"] == "cppcc:standing_committee"
    committee_nodes = [
        item for item in cppcc_items(data) if item["institution_type"] == "cppcc_committee"
    ]
    assert {item["id"] for item in committee_nodes} == set(COMMITTEES)
    assert all(item["parent_id"] == "cppcc:committees" for item in committee_nodes)
    assert all(item["group_type"] == "cppcc_committee" for item in committee_nodes)
    assert sorted(item["sort_order"] for item in committee_nodes) == list(range(121, 131))
    for inst_id, (name, director) in COMMITTEES.items():
        item = by_id[inst_id]
        assert item["name"] == name
        assert item["leaders"]
        assert all(leader["title"] == "主任" for leader in item["leaders"])
        assert all("主任委员" not in leader["title"] for leader in item["leaders"])
        assert any(leader["name"] == director for leader in item["leaders"])

    # 2023-03-13 常委会第一次会议决定设置；10个委员会主任均自该日到任。
    org = client.get("/api/v1/central/org", params={"team": "cppcc", "date": "2023-03-13"}).json()
    inst = {item["id"]: item for item in org["institutions"]}
    for inst_id in COMMITTEES:
        leaders = inst[inst_id]["leaders"]
        assert any(leader["name"] == COMMITTEES[inst_id][1] and leader["start_date"] == "2023-03-13"
                   for leader in leaders), inst_id

    # 吴英杰于2024-07-25被免去主任职务，当前不应显示为在任主任。
    current = client.get("/api/v1/central/org", params={"team": "cppcc", "date": "2026-10-29"}).json()
    culture = next(item for item in current["institutions"] if item["id"] == "cppcc:culture")
    assert "吴英杰" not in {leader["name"] for leader in culture["leaders"]}
    assert "主任继任人选" in culture["pending_fields"]


def test_general_office_internal_19_are_7_plus_10_plus_2() -> None:
    data = central_data()
    by_id = {item["id"]: item for item in data["institutions"]}
    office_children = [item for item in cppcc_items(data) if item["parent_id"] == "cppcc:general_office"]
    assert len(office_children) == 19
    assert {item["id"] for item in office_children if item["group_type"] == "cppcc_office_general"} == OFFICE_GENERAL
    assert {item["id"] for item in office_children if item["group_type"] == "cppcc_office_committee_service"} == OFFICE_COMMITTEE
    assert {item["id"] for item in office_children if item["group_type"] == "cppcc_office_party_service"} == {
        "cppcc:office_party_committee", "cppcc:office_retirees",
    }
    assert len(OFFICE_GENERAL) == 7 and len(OFFICE_COMMITTEE) == 10
    for item in office_children:
        assert item["counted"] is True
        assert item["hidden"] is True
        if item["id"] in OFFICE_COMMITTEE:
            assert item["name"].endswith("委员会办公室")
    committee_offices = {item["name"] for item in office_children if item["id"] in OFFICE_COMMITTEE}
    assert len(committee_offices) == 10
    assert not committee_offices & {name for name, _ in COMMITTEES.values()}
    assert by_id["cppcc:office_party_committee"]["party_organization"] is True
    assert by_id["cppcc:office_party_committee"]["counted"] is True
    assert by_id["cppcc:general_office"]["parent_id"] == "cppcc:committee"
    assert by_id["cppcc:general_office"]["hidden"] is False


def test_affiliates_enterprise_and_budget_related_groups_are_distinct() -> None:
    data = central_data()
    items = cppcc_items(data)
    public = [item for item in items if item["group_type"] == "cppcc_public_institution"]
    enterprise = [item for item in items if item["group_type"] == "cppcc_enterprise"]
    other = [item for item in items if item["group_type"] == "cppcc_budget_other"]
    assert len(public) == 9 and {item["name"] for item in public} == PUBLIC_INSTITUTIONS
    assert [(item["name"], item["counted"]) for item in enterprise] == [
        ("中国文史出版社有限公司", True),
    ]
    assert {item["name"] for item in other} == {
        "中华职业教育社", "黄埔军校同学会", "欧美同学会（中国留学人员联谊会）",
    }
    assert all(item["counted"] is False for item in other)
    assert all("非内部机关" in item["nature"] for item in other)
    assert all("不是全国政协内部机关" in item["data_note"] for item in other)
    assert all(item["parent_id"] == "cppcc:affiliates" for item in public + enterprise + other)
    assert all(item["counted"] is True for item in public + enterprise)


def test_party_organizations_are_separate_and_not_in_standing_count() -> None:
    data = central_data()
    items = cppcc_items(data)
    party = [item for item in items if item["group_type"] == "cppcc_party_organization"]
    assert len(party) == 13
    assert all(item["counted"] is False for item in party)
    assert all(item["hidden"] is True for item in party)
    assert all(item["party_organization"] is True for item in party)
    assert {item["name"] for item in party} >= {
        "中共全国政协党组", "中共全国政协机关党组", "全国政协机关各基层党组织",
    }
    assert sum(1 for item in party if "分党组" in item["name"]) == 10
    assert all(item["parent_id"] == "cppcc:party_organizations" for item in party)
    assert next(item for item in items if item["id"] == "cppcc:party_organizations")["hidden"] is True
    office_party = next(item for item in items if item["id"] == "cppcc:office_party_committee")
    assert office_party["party_organization"] is True
    assert office_party["group_type"] == "cppcc_office_party_service"


def test_temporary_meeting_bodies_are_separate_and_excluded_from_count() -> None:
    data = central_data()
    items = cppcc_items(data)
    temporary = [item for item in items if item["group_type"] == "cppcc_temporary"]
    assert len(temporary) == 4
    assert {item["name"] for item in temporary} == {
        "全国政协十四届一次会议主席团",
        "全国政协十四届一次会议主席团常务主席会议",
        "全国政协十四届一次会议秘书处",
        "全国政协十四届一次会议提案审查委员会",
    }
    assert all(item["counted"] is False and item["temporary"] is True for item in temporary)
    assert all(item["hidden"] is True for item in temporary)
    assert all(item["valid_from"] == "2023-03-03" and item["valid_to"] == "2023-03-11"
               for item in temporary)
    assert all(item["parent_id"] == "cppcc:temporary_organizations" for item in temporary)
    assert next(item for item in items if item["id"] == "cppcc:temporary_organizations")["hidden"] is True


def test_relations_not_subordinate_are_absent_and_explained() -> None:
    data = central_data()
    note = data["team_notes"]["cppcc"]
    names = " ".join(excluded["name"] for excluded in note["excluded"])
    for phrase in ("界别", "各民主党派中央", "全国工商联", "地方各级政协", "驻全国政协机关纪检监察组"):
        assert phrase in names
    assert all("指导关系" in excluded["reason"] for excluded in note["excluded"]
               if "地方各级政协" in excluded["name"])
    for item in cppcc_items(data):
        assert "纪检监察组" not in item["name"]
        assert "界别" not in item["name"]
        assert "民主党派" not in item["name"]
        assert "工商联" not in item["name"]
        assert "地方政协" not in item["name"]


def test_cppcc_scope_is_exposed_by_api_and_sources_are_verified() -> None:
    org = client.get("/api/v1/central/org", params={"team": "cppcc", "date": "2026-10-29"}).json()
    scope = org["scope"]
    assert scope["counts"]["standing_total"] == 24
    assert scope["counts"]["nodes_total"] == 31
    assert scope["full_counts"]["standing_total"] == 45
    assert scope["full_counts"]["nodes_total"] == 69
    assert len(scope["sources"]) >= 10
    source_ids = {source["id"] for source in scope["sources"]}
    assert {175, 1381, 1801, 1802, 1803, 1804, 1805, 1806, 1812, 1815} <= source_ids
    visible_ids = {item["id"] for item in org["institutions"]}
    assert "cppcc:chair_office_meeting" not in visible_ids
    assert "cppcc:secretary_meeting" not in visible_ids
    assert "cppcc:office_research" not in visible_ids
    assert "cppcc:office_party_committee" not in visible_ids
    assert "cppcc:party_group" not in visible_ids
    assert "cppcc:temporary_presidium" not in visible_ids
    for item in org["institutions"]:
        assert item.get("hidden") is not True
        if item["institution_type"] != "group":
            assert item["source_ids"], item["id"]
            assert set(item["source_ids"]) <= source_ids, item["id"]
            assert item["nature"]
    overview = client.get("/api/v1/central/overview", params={"date": "2026-10-29"}).json()
    assert overview["teams"]["cppcc"]["count"] == 24
    assert overview["teams"]["cppcc"]["leader"]["name"] == "王沪宁"
    vocabulary = client.get("/api/v1/meta/vocabulary").json()
    for key in ("cppcc_leadership", "cppcc_deliberative", "cppcc_office_general",
                "cppcc_office_committee_service", "cppcc_party_organization", "cppcc_temporary"):
        assert key in vocabulary["group_labels"]
    assert "cppcc_members" in vocabulary["institution_types"]
