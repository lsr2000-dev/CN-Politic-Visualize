"""第十四届全国人民代表大会（2023—2028）组织建制回归测试。"""
from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app

client = TestClient(create_app(Settings(data_mode="json", redis_url=None, environment="test")))
CENTRAL = Path(__file__).resolve().parent.parent / "app" / "data" / "central.json"
DATASET = Path(__file__).resolve().parent.parent / "app" / "data" / "dataset.json"

SPECIAL_COMMITTEES = {
    "congress:ethnic", "congress:law", "congress:supervision_judicial",
    "congress:finance", "congress:education", "congress:foreign",
    "congress:overseas", "congress:environment", "congress:agriculture",
    "congress:social",
}
WORKING_BODIES = {
    "congress:legislative", "congress:budget", "congress:representative_affairs",
    "congress:hk_basic_law", "congress:macau_basic_law",
}
TEMPORARY = {
    "congress:presidium", "congress:presidium_chairs",
    "congress:session_secretariat", "congress:special_investigation",
}
HIDDEN = {"congress:chairpersons_meeting", "congress:temporary_bodies", *TEMPORARY}


def _org(day: str = "2026-10-29") -> dict:
    body = client.get("/api/v1/central/org", params={"team": "congress", "date": day})
    assert body.status_code == 200
    return body.json()


def _central_congress() -> dict[str, dict]:
    central = json.loads(CENTRAL.read_text(encoding="utf-8"))
    return {
        item["id"]: item for item in central["institutions"] if item["team"] == "congress"
    }


def test_congress_14th_term_organs_and_counts() -> None:
    org = _org()
    by_id = {item["id"]: item for item in org["institutions"]}

    assert by_id["congress:npc"]["parent_id"] is None
    assert by_id["congress:npc"]["institution_type"] == "npc_authority"
    assert by_id["congress:npc"]["leaders"] == []

    standing = by_id["congress:standing_committee"]
    assert standing["parent_id"] == "congress:npc"
    assert standing["institution_type"] == "npc_standing_committee"
    assert standing["nature"] == "常设机关"
    assert [(l["name"], l["title"]) for l in standing["leaders"]] == [("赵乐际", "委员长")]

    assert by_id["congress:vice_chairs"]["parent_id"] == "congress:standing_committee"
    assert by_id["congress:secretary"]["parent_id"] == "congress:standing_committee"

    # 10 个专门委员会全部在同一分组、同一父级，无工作机构混入。
    assert by_id["congress:committees"]["parent_id"] == "congress:npc"
    committees = [
        item for item in org["institutions"]
        if item["parent_id"] == "congress:committees"
    ]
    assert {item["id"] for item in committees} == SPECIAL_COMMITTEES
    assert len(committees) == 10
    for item in committees:
        assert item["institution_type"] == "npc_committee"
        assert item["group_type"] == "npc_committee"
        assert item["nature"] == "专门委员会"
        assert len(item["leaders"]) == 1
        assert item["leaders"][0]["title"] == "主任委员"

    # 常委会专门机构、办事机构、工作机构与常设机关的关系。
    credentials = by_id["congress:credentials_review"]
    assert credentials["parent_id"] == "congress:standing_committee"
    assert credentials["institution_type"] == "npc_credentials_committee"
    assert credentials["nature"] == "专门机构"
    assert credentials["leaders"][0]["name"] == "杨晓超"
    assert credentials["leaders"][0]["title"] == "主任委员"
    assert "不是10个专门委员会之一" in credentials["data_note"]

    office = by_id["congress:general_office"]
    assert office["parent_id"] == "congress:standing_committee"
    assert office["institution_type"] == "npc_general_office"
    assert office["nature"] == "办事机构"
    assert office["leaders"][0]["name"] == "刘奇"
    # 办公厅本身保留；本批数据未收录其下属机关。
    assert office.get("hidden") is not True

    assert by_id["congress:working_bodies"]["parent_id"] == "congress:standing_committee"
    working = [
        item for item in org["institutions"]
        if item["parent_id"] == "congress:working_bodies"
    ]
    assert {item["id"] for item in working} == WORKING_BODIES
    assert len(working) == 5
    for item in working:
        assert item["institution_type"] == "npc_working_body"
        assert item["group_type"] == "npc_working"
        assert item["nature"] == "工作机构"
        assert item["leaders"]
        assert {leader["title"] for leader in item["leaders"]} <= {"主任"}

    # 议事机构、临时机构不显示在页面接口中，但数据仍保留并标记 hidden。
    assert HIDDEN.isdisjoint(by_id)
    raw = _central_congress()
    assert all(raw[item_id].get("hidden") is True for item_id in HIDDEN)
    assert raw["congress:chairpersons_meeting"]["nature"] == "议事机构"
    assert "不能代替常委会全体会议行使法定职权" in raw["congress:chairpersons_meeting"]["data_note"]
    for item_id in TEMPORARY:
        assert raw[item_id]["temporary"] is True
        assert raw[item_id]["counted"] is False
        assert raw[item_id]["is_permanent"] is False
        assert "非常设" in raw[item_id]["nature"]
    assert raw["congress:temporary_bodies"]["institution_type"] == "group"

    counts = org["scope"]["counts"]
    assert counts == {
        "authority": 1,
        "standing_committee": 1,
        "leadership_positions": 2,
        "special_committees": 10,
        "credentials_review": 1,
        "general_office": 1,
        "working_bodies": 5,
        "standing_total": 21,
        "nodes_total": 21,
        "groups_total": 2,
        "hidden_nodes": 5,
        "hidden_group_nodes": 1,
    }
    assert org["scope"]["full_counts"] == {
        "authority": 1,
        "standing_committee": 1,
        "leadership_positions": 2,
        "chairpersons_meeting": 1,
        "special_committees": 10,
        "credentials_review": 1,
        "general_office": 1,
        "working_bodies": 5,
        "standing_total": 22,
        "temporary": 4,
        "nodes_total": 26,
    }
    assert "npc_meeting" not in org["scope"]["group_notes"]
    assert "npc_temporary" not in org["scope"]["group_notes"]
    assert org["scope"]["group_notes"]["npc_committee"].startswith("10个专门委员会")
    assert org["scope"]["group_notes"]["npc_working"].startswith("全国人大常委会的5个工作机构")
    assert {source["id"] for source in org["scope"]["sources"]} == {
        1722, 1723, 1724, 1725, 1726, 1727, 1728, 1729, 1730, 1731, 1732,
    }


def test_congress_overview_leader_and_count_use_standing_committee() -> None:
    overview = client.get("/api/v1/central/overview", params={"date": "2026-10-29"}).json()
    congress = overview["teams"]["congress"]
    assert congress["leader"]["name"] == "赵乐际"
    assert congress["leader"]["title"] == "委员长"
    assert congress["count"] == 21
    assert overview["teams"]["congress"]["term"]["label"] == "十四届"


def test_congress_leaders_use_official_sources_and_correct_titles() -> None:
    org = _org()
    by_id = {item["id"]: item for item in org["institutions"]}
    expected = {
        "congress:standing_committee": ("赵乐际", "委员长", "2023-03-10"),
        "congress:law": ("信春鹰", "主任委员", "2023-03-05"),
        "congress:finance": ("钟山", "主任委员", "2023-03-05"),
        "congress:supervision_judicial": ("杨晓超", "主任委员", "2023-03-12"),
        "congress:foreign": ("娄勤俭", "主任委员", "2023-03-12"),
        "congress:agriculture": ("杜家毫", "主任委员", "2023-03-12"),
        "congress:credentials_review": ("杨晓超", "主任委员", "2023-04-26"),
        "congress:representative_affairs": ("郭振华", "主任", "2023-06-28"),
        "congress:hk_basic_law": ("沈春耀", "主任", "2023-06-28"),
        "congress:budget": ("许宏才", "主任", "2023-09-01"),
        "congress:macau_basic_law": ("沈春耀", "主任", "2024-12-25"),
    }
    for inst_id, (name, title, start) in expected.items():
        leader = by_id[inst_id]["leaders"][0]
        assert (leader["name"], leader["title"], leader["start_date"]) == (name, title, start), inst_id
        assert leader["verified"] is True, inst_id
        source = leader["source"]
        assert source["url"].startswith("https://"), inst_id
        assert source["source_type"] in {"official", "official_media"}, inst_id

    # 史耀斌 -> 许宏才 的更替有明确日期与官方依据。
    history = client.get(
        "/api/v1/central/institutions/congress:budget", params={"date": "2026-10-29"}
    ).json()["history"]
    shi = next(item for item in history if item["officer_id"] == 687)
    assert shi["end_date"] == "2023-08-31"
    assert shi["end_source"]["id"] == 1729

    # 全国人大各专门委员会主任委员的姓名与官方名单一致。
    assert {by_id[i]["leaders"][0]["name"] for i in SPECIAL_COMMITTEES} == {
        "巴音朝鲁", "信春鹰", "杨晓超", "钟山", "雒树刚",
        "娄勤俭", "于伟国", "鹿心社", "杜家毫", "杨振武",
    }


def test_congress_chair_seat_id_and_tenure_history_are_preserved() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    position = next(
        p for p in data["positions"]
        if p.get("code") == "congress:npc:seat:9506ad716e4d"
    )
    # 岗位从全国人大改隶常委会，但已发布的 position_uid 保持不变。
    assert position["position_uid"] == "central:congress:npc:seat:9506ad716e4d"
    assert position["organization_id"] == "congress:standing_committee"
    assert position["org_name"] == "全国人民代表大会常务委员会"
    assert position["title"] == "全国人民代表大会常务委员会委员长"
    tenures = [t for t in data["tenures"] if t["position_id"] == position["id"]]
    assert any(t["officer_id"] == 162 for t in tenures)  # 张德江，十二届
    assert any(t["officer_id"] == 313 for t in tenures)  # 栗战书，十三届
    assert any(t["officer_id"] == 194 for t in tenures)  # 赵乐际，十四届
    assert max(t["start_date"] for t in tenures) == "2023-03-10"

    detail = client.get(
        "/api/v1/central/institutions/congress:standing_committee",
        params={"date": "2026-10-29"},
    ).json()
    assert "栗战书" in {item["name"] for item in detail["history"]}
    assert detail["leader"]["name"] == "赵乐际"

    root = client.get(
        "/api/v1/central/institutions/congress:npc", params={"date": "2018-04-01"}
    ).json()
    assert root["leaders"] == []
    assert root["leader"] is None


def test_congress_hidden_nodes_are_preserved_but_not_displayed() -> None:
    org = _org()
    by_id = {item["id"]: item for item in org["institutions"]}
    assert HIDDEN.isdisjoint(by_id)
    assert all(item.get("hidden") is not True for item in org["institutions"])

    raw = _central_congress()
    hidden = {item_id for item_id, item in raw.items() if item.get("hidden")}
    assert hidden == HIDDEN
    assert raw["congress:chairpersons_meeting"]["institution_type"] == "npc_chairpersons_meeting"
    assert raw["congress:chairpersons_meeting"]["counted"] is True
    temporary = [item for item in raw.values() if item.get("temporary")]
    assert {item["id"] for item in temporary} == TEMPORARY
    assert all(item["group_type"] == "npc_temporary" for item in temporary)
    assert all(not item.get("principal_required") for item in temporary)
    assert all(not item["leaders"] for item in temporary)
    assert all(item.get("pending_fields") for item in temporary)
    assert raw["congress:temporary_bodies"]["hidden"] is True

    overview = client.get("/api/v1/central/overview", params={"date": "2026-10-29"}).json()
    # 隐藏节点既不进入 team count，也不进入正职覆盖率要求。
    assert overview["teams"]["congress"]["count"] == 21
    assert overview["coverage"]["missing"] == 32

    # 直接读取单个机构仍可追溯被隐藏节点的数据。
    detail = client.get(
        "/api/v1/central/institutions/congress:chairpersons_meeting",
        params={"date": "2026-10-29"},
    )
    assert detail.status_code == 200
    assert detail.json()["hidden"] is True
    assert detail.json()["leaders"] == []


def test_congress_institutions_carry_nature_and_official_basis() -> None:
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    sources = {source["id"]: source for source in data["sources"]}
    central = json.loads(CENTRAL.read_text(encoding="utf-8"))
    congress = [item for item in central["institutions"] if item["team"] == "congress"]
    real = [
        item for item in congress
        if item["institution_type"] != "group" and not item["institution_type"].endswith("_group")
    ]
    assert len(real) == 26
    assert sum(1 for item in real if item.get("hidden")) == 5
    assert sum(1 for item in real if not item.get("hidden")) == 21
    for item in real:
        assert item["nature"], item["id"]
        assert item["source_ids"], item["id"]
        assert item["verification_status"] in {"verified", "provisional"}, item["id"]
        if item["verification_status"] == "verified":
            assert item["source_id"] in sources, item["id"]
            assert sources[item["source_id"]]["url"].startswith("https://"), item["id"]
    for item in real:
        if item["group_type"] == "npc_temporary":
            continue
        assert item["verification_status"] == "verified", item["id"]

    # 全国人大内部机构不得把其他国家机关或地方人大混入树中。
    forbidden = {
        "president:state_president", "government:state_council", "other:military",
        "other:supervision", "other:courts", "other:procuratorate",
    }
    assert not forbidden & {item["id"] for item in congress}
    assert all(not item["id"].startswith("province:") for item in congress)
