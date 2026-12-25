"""Write the post-plenum 2026 central-cadre investigation notices into the master data.

The notices and their source pages are frozen in this migration so a rerun is
idempotent.  Only the runtime master ``dataset.json`` is changed, through the
project's atomic writer.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from atomic_json import write_json_atomic

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "backend/app/data/dataset.json"
RETRIEVED = "2026-12-24"


def _source(
    sid: int, source_type: str, publisher: str, title: str, url: str, published_at: str
) -> dict:
    return {
        "id": sid,
        "source_type": source_type,
        "confidence": "verified",
        "publisher": publisher,
        "title": title,
        "url": url,
        "published_at": published_at,
        "retrieved_at": RETRIEVED,
    }


# Ten new announcement sources, then seven official-media biography sources
# for the officers who did not yet have a profile.  Wang Zhonglin's notice was
# already registered as source #13, so that ID is reused instead of duplicated;
# #1676 is intentionally left unused.
SOURCE_ROWS = [
    _source(
        1674, "official", "中央纪委国家监委网站",
        "原中国石油化工集团公司党组书记、董事长傅成玉接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/scdcn/zggb/zjsc/202611/t20261101_519869.html",
        "2026-10-31",
    ),
    _source(
        1675, "official", "中央纪委国家监委网站",
        "国家卫生健康委员会原党组成员，国家中医药管理局原党组书记、局长余艳红接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/toutiaon/202611/t20261106_520941.html",
        "2026-11-06",
    ),
    _source(
        1677, "official", "中央纪委国家监委网站",
        "中国石油天然气集团有限公司党组成员、副总经理谢军接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/scdcn/zggb/zjsc/202611/t20261122_523658.html",
        "2026-11-22",
    ),
    _source(
        1678, "official_media", "人民网",
        "陈吉宁涉嫌严重违纪违法正接受中央纪委国家监委审查调查",
        "http://politics.people.com.cn/n1/2026/1124/c1001-40839808.html",
        "2026-11-24",
    ),
    _source(
        1679, "official", "中央纪委国家监委网站",
        "十四届全国人大社会建设委员会副主任委员沈晓明接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/scdcn/zggb/zjsc/202612/t20261202_525675.html",
        "2026-12-02",
    ),
    _source(
        1680, "official", "中央纪委国家监委网站",
        "公安部原党委委员、副部长孟庆丰接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/toutiaon/202612/t20261206_526182.html",
        "2026-12-06",
    ),
    _source(
        1681, "official", "中央纪委国家监委网站",
        "江西省委原常委、宣传部原部长卢小青接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/toutiaon/202612/t20261212_527307_m.html",
        "2026-12-12",
    ),
    _source(
        1682, "official", "中央纪委国家监委网站",
        "吉林省委常委、统战部部长邱江接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/toutiaon/202612/t20261216_527935.html",
        "2026-12-16",
    ),
    _source(
        1683, "official", "中央纪委国家监委网站",
        "国家文物局原党组成员、副局长胡冰接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/scdcn/zggb/zjsc/202612/t20261220_528581.html",
        "2026-12-20",
    ),
    _source(
        1684, "official", "中央纪委国家监委网站",
        "青海省人大常委会原党组成员、副主任鸟成云接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/toutiaon/202612/t20261224_529489_m.html",
        "2026-12-24",
    ),
    _source(
        1685, "official_media", "澎湃新闻",
        "原中国石油化工集团公司党组书记、董事长傅成玉被查",
        "https://www.thepaper.cn/newsDetail_forward_34377447",
        "2026-10-31",
    ),
    _source(
        1686, "official_media", "南方都市报",
        "中纪委周末打“虎”：中石油副总经理谢军任上被查",
        "https://m.mp.oeeee.com/n/video/BAAFRD0000202611221706952",
        "2026-11-22",
    ),
    _source(
        1687, "official_media", "人民网",
        "孟庆丰任公安部副部长（图/简历）",
        "https://renshi.people.com.cn/n/2015/0629/c139617-27221465.html",
        "2015-06-29",
    ),
    _source(
        1688, "official_media", "央视新闻客户端（海南日报网转载）",
        "周末打虎！卢小青被查（附简历）",
        "https://newscdn.hndnews.com/hb/html/mobile/767089.html",
        "2026-12-12",
    ),
    _source(
        1689, "official_media", "七一网",
        "邱江，跨省履新",
        "https://www.12371.gov.cn/web/article/1438700270664744960/web/content_1438700270664744960.html",
        "2025-07-26",
    ),
    _source(
        1690, "official_media", "中国青年报",
        "国家文物局原副局长胡冰被查",
        "https://wap.cyol.com/commonDetail/1547867",
        "2026-12-20",
    ),
    _source(
        1691, "official_media", "新华网",
        "于丛乐兼任青海省委秘书长 鸟成云任海东市委书记",
        "https://www.news.cn/politics/2017-08/12/c_1121471402_2.htm",
        "2017-08-12",
    ),
]


# Profiles needed because seven of the eleven officers are new to the project.
# Core biographical fields are backed by a profile_evidence locator; fields not
# stated by that source are intentionally omitted instead of inferred.
NEW_OFFICERS = [
    {
        "id": 1135, "slug": "p1135", "name": "傅成玉",
        "birth_year": 1951, "birth_month": 6,
        "native_place": "黑龙江省讷河市",
        "profile_source_id": 1685, "native_place_source_id": 1685,
        "birth_year_verified": True, "native_place_verified": True,
        "is_deceased": False,
        "profile_evidence": [{
            "source_id": 1685,
            "locator": "正文：公开资料显示，1951年6月，傅成玉出生于黑龙江省齐齐哈尔市讷河县。",
            "fields": ["birth_year", "birth_month", "native_place"],
        }],
    },
    {
        "id": 1136, "slug": "p1136", "name": "谢军",
        "birth_year": 1968, "native_place": "四川省巴中市",
        "profile_source_id": 1686, "native_place_source_id": 1686,
        "birth_year_verified": True, "native_place_verified": True,
        "is_deceased": False,
        "profile_evidence": [{
            "source_id": 1686,
            "locator": "正文：58岁的谢军，1968年出生，四川巴中人。",
            "fields": ["birth_year", "native_place"],
        }],
    },
    {
        "id": 1137, "slug": "p1137", "name": "孟庆丰",
        "gender": "M", "ethnicity": "汉族",
        "birth_year": 1957, "birth_month": 6,
        "native_place": "山东省沂南县",
        "profile_source_id": 1687, "native_place_source_id": 1687,
        "birth_year_verified": True, "native_place_verified": True,
        "is_deceased": False,
        "profile_evidence": [{
            "source_id": 1687,
            "locator": "“孟庆丰同志简历”：男，汉族，1957年6月生，山东沂南人。",
            "fields": ["gender", "ethnicity", "birth_year", "birth_month", "native_place"],
        }],
    },
    {
        "id": 1138, "slug": "p1138", "name": "卢小青",
        "gender": "F", "ethnicity": "汉族",
        "birth_year": 1968, "birth_month": 9,
        "native_place": "浙江省东阳市",
        "profile_source_id": 1688, "native_place_source_id": 1688,
        "birth_year_verified": True, "native_place_verified": True,
        "is_deceased": False,
        "profile_evidence": [{
            "source_id": 1688,
            "locator": "简历段：卢小青，女，汉族，1968年9月出生，浙江东阳人。",
            "fields": ["gender", "ethnicity", "birth_year", "birth_month", "native_place"],
        }],
    },
    {
        "id": 1139, "slug": "p1139", "name": "邱江",
        "gender": "M", "ethnicity": "仡佬族",
        "birth_year": 1972, "birth_month": 8,
        "native_place": "贵州省务川仡佬族苗族自治县",
        "profile_source_id": 1689, "native_place_source_id": 1689,
        "birth_year_verified": True, "native_place_verified": True,
        "is_deceased": False,
        "profile_evidence": [{
            "source_id": 1689,
            "locator": "公开资料段：邱江，男，仡佬族，1972年8月生，贵州务川人。",
            "fields": ["gender", "ethnicity", "birth_year", "birth_month", "native_place"],
        }],
    },
    {
        "id": 1140, "slug": "p1140", "name": "胡冰",
        "gender": "M", "ethnicity": "汉族",
        "birth_year": 1962, "birth_month": 1,
        "native_place": "山西省永济市",
        "profile_source_id": 1690, "native_place_source_id": 1690,
        "birth_year_verified": True, "native_place_verified": True,
        "is_deceased": False,
        "profile_evidence": [{
            "source_id": 1690,
            "locator": "公开资料：胡冰，男，汉族，1962年1月出生，籍贯山西永济。",
            "fields": ["gender", "ethnicity", "birth_year", "birth_month", "native_place"],
        }],
    },
    {
        "id": 1141, "slug": "p1141", "name": "鸟成云",
        "gender": "M", "ethnicity": "回族",
        "birth_year": 1963, "birth_month": 11,
        "native_place": "青海省湟中县",
        "profile_source_id": 1691, "native_place_source_id": 1691,
        "birth_year_verified": True, "native_place_verified": True,
        "is_deceased": False,
        "profile_evidence": [{
            "source_id": 1691,
            "locator": "“鸟成云简历”：男，回族，1963年11月出生，青海湟中人。",
            "fields": ["gender", "ethnicity", "birth_year", "birth_month", "native_place"],
        }],
    },
]


def _investigation(
    event_id: int,
    officer_id: int,
    name: str,
    source_id: int,
    event_date: str,
    title: str,
    description: str,
    role: str,
    system: str,
    level: str,
    measure: str,
    wording: str,
    active_surrender: bool,
    remarks: str,
    locator: str,
) -> dict:
    return {
        "id": event_id,
        "officer_id": officer_id,
        "name": name,
        "source_id": source_id,
        "event_date": event_date,
        "title": title,
        "description": description,
        "role_at_announcement": role,
        "system": system,
        "level": level,
        "measure": measure,
        "wording": wording,
        "active_surrender_announced": active_surrender,
        "remarks": remarks,
        "source_locator": locator,
    }


INVESTIGATIONS = [
    _investigation(
        27, 1135, "傅成玉", 1674, "2026-10-31",
        "接受纪律审查和监察调查",
        "原中国石油化工集团公司党组书记、董事长傅成玉涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "原中国石油化工集团公司党组书记、董事长", "中央企业", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "全会闭幕后窗口首例；官方标题带“原”。", "正文首段（全文一段）",
    ),
    _investigation(
        28, 495, "余艳红", 1675, "2026-11-06",
        "主动投案，接受纪律审查和监察调查",
        "国家卫生健康委员会原党组成员，国家中医药管理局原党组书记、局长余艳红涉嫌严重违纪违法，主动投案，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "国家卫生健康委员会原党组成员，国家中医药管理局原党组书记、局长",
        "中央和国家机关", "中管干部", "纪律审查和监察调查",
        "涉嫌严重违纪违法，主动投案", True,
        "唯一明确写明“主动投案”；官方标题带“原”。", "正文首段（全文一段）",
    ),
    _investigation(
        29, 129, "王忠林", 13, "2026-11-13",
        "接受纪律审查和监察调查",
        "十四届全国人大环境与资源保护委员会副主任委员王忠林涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "十四届全国人大环境与资源保护委员会副主任委员", "全国人大", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "通报时职务为全国人大专门委员会副主任委员，不按旧任地方职务归类。", "正文首段（全文一段）",
    ),
    _investigation(
        30, 1136, "谢军", 1677, "2026-11-22",
        "接受纪律审查和监察调查",
        "中国石油天然气集团有限公司党组成员、副总经理谢军涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "中国石油天然气集团有限公司党组成员、副总经理", "中央企业", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "官方标题未带“原”。", "正文首段（全文一段）",
    ),
    _investigation(
        31, 5, "陈吉宁", 1678, "2026-11-24",
        "接受中央纪委国家监委审查调查",
        "中央政治局委员、上海市委书记陈吉宁涉嫌严重违纪违法，目前正接受中央纪委国家监委审查调查。",
        "中央政治局委员、上海市委书记", "地方", "党和国家领导人",
        "审查调查", "涉嫌严重违纪违法", False,
        "任上被查；二十届中央政治局委员，层级高于通常省部级中管干部；官方原文用“审查调查”。",
        "新华社稿首段（全文一段）",
    ),
    _investigation(
        32, 135, "沈晓明", 1679, "2026-12-02",
        "接受纪律审查和监察调查",
        "十四届全国人大社会建设委员会副主任委员沈晓明涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "十四届全国人大社会建设委员会副主任委员", "全国人大", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "通报时职务为全国人大专门委员会副主任委员，不按旧任地方职务归类。", "正文首段（全文一段）",
    ),
    _investigation(
        33, 1137, "孟庆丰", 1680, "2026-12-06",
        "接受纪律审查和监察调查",
        "公安部原党委委员、副部长孟庆丰涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "公安部原党委委员、副部长", "中央和国家机关", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "官方标题带“原”。", "正文首段（全文一段）",
    ),
    _investigation(
        34, 1138, "卢小青", 1681, "2026-12-12",
        "接受纪律审查和监察调查",
        "江西省委原常委、宣传部原部长卢小青涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "江西省委原常委、宣传部原部长", "地方", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "官方标题带“原”。", "正文首段（全文一段）",
    ),
    _investigation(
        35, 1139, "邱江", 1682, "2026-12-16",
        "接受纪律审查和监察调查",
        "吉林省委常委、统战部部长邱江涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "吉林省委常委、统战部部长", "地方", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "任上被查；官方标题未带“原”。", "正文首段（全文一段）",
    ),
    _investigation(
        36, 1140, "胡冰", 1683, "2026-12-20",
        "接受纪律审查和监察调查",
        "国家文物局原党组成员、副局长胡冰涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "国家文物局原党组成员、副局长", "中央和国家机关", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "官方标题带“原”。", "正文首段（全文一段）",
    ),
    _investigation(
        37, 1141, "鸟成云", 1684, "2026-12-24",
        "接受纪律审查和监察调查",
        "青海省人大常委会原党组成员、副主任鸟成云涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        "青海省人大常委会原党组成员、副主任", "地方", "中管干部",
        "纪律审查和监察调查", "涉嫌严重违纪违法", False,
        "截至检索时窗口内最后一条；官方标题带“原”。", "正文首段（全文一段）",
    ),
]


def apply(data: dict) -> dict:
    sources = {row["id"]: row for row in data["sources"]}
    officers = {row["id"]: row for row in data["officers"]}
    by_slug = {row["slug"]: row for row in data["officers"]}
    by_name = {}
    for row in data["officers"]:
        by_name.setdefault(row["name"], []).append(row["id"])

    for row in SOURCE_ROWS:
        existing = sources.get(row["id"])
        if existing is not None and existing != row:
            raise ValueError(f"Conflicting source #{row['id']}")
        if existing is None and any(s.get("url") == row["url"] for s in sources.values()):
            raise ValueError(f"Duplicate source URL: {row['url']}")
        sources[row["id"]] = row

    # New records must not reuse an existing numeric or string identity, and a
    # same-name person already in the data requires a reviewed decision rather
    # than an automatic merge.
    for row in NEW_OFFICERS:
        existing = officers.get(row["id"])
        if existing is not None:
            if existing != row:
                raise ValueError(f"Conflicting officer #{row['id']}")
            continue
        if row["slug"] in by_slug:
            raise ValueError(f"Officer slug already exists: {row['slug']}")
        if row["name"] in by_name:
            raise ValueError(f"Same-name officer needs review: {row['name']} {by_name[row['name']]}")
        officers[row["id"]] = row
        by_slug[row["slug"]] = row
        by_name[row["name"]] = [row["id"]]

    events = {row["id"]: row for row in data["events"]}
    for record in INVESTIGATIONS:
        officer = officers.get(record["officer_id"])
        if officer is None or officer["name"] != record["name"]:
            raise ValueError(f"Investigation #{record['id']} officer mismatch")
        if record["source_id"] not in sources:
            raise ValueError(f"Investigation #{record['id']} source missing")
        event = {
            "id": record["id"],
            "officer_id": record["officer_id"],
            "event_type": "under_investigation",
            "event_date": record["event_date"],
            "title": record["title"],
            "description": record["description"],
            "source_url": sources[record["source_id"]]["url"],
            "source_title": sources[record["source_id"]]["title"],
            "verified": True,
            "source_id": record["source_id"],
            "source_locator": record["source_locator"],
            "investigation": {
                "role_at_announcement": record["role_at_announcement"],
                "system": record["system"],
                "level": record["level"],
                "authority": "中央纪委国家监委",
                "measure": record["measure"],
                "wording": record["wording"],
                "active_surrender_announced": record["active_surrender_announced"],
                "remarks": record["remarks"],
            },
        }
        existing = events.get(event["id"])
        if existing is not None and existing != event:
            raise ValueError(f"Conflicting event #{event['id']}")
        events[event["id"]] = event

    # Keep published arrays in their established ID order.
    data["sources"] = sorted(sources.values(), key=lambda row: row["id"])
    data["officers"] = [officers[key] for key in sorted(officers)]
    data["events"] = [events[key] for key in sorted(events)]
    data["meta"]["counts"]["officers"] = len(data["officers"])
    data["meta"]["counts"]["events"] = len(data["events"])
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    original = DATA.read_bytes()
    data = apply(json.loads(original))
    if args.apply:
        if original != DATA.read_bytes():
            raise ValueError("Dataset changed during import")
        write_json_atomic(DATA, data)
        print(
            f"wrote {len(NEW_OFFICERS)} officers, {len(INVESTIGATIONS)} investigations; "
            f"officers={len(data['officers'])}, events={len(data['events'])}, sources={len(data['sources'])}"
        )
    else:
        print(
            f"dry run: idempotent check passed for {len(NEW_OFFICERS)} officers, "
            f"{len(INVESTIGATIONS)} investigations, {len(SOURCE_ROWS)} new sources; file unchanged"
        )


if __name__ == "__main__":
    main()
