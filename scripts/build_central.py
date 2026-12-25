from copy import deepcopy
from datetime import date, timedelta
import hashlib
import json
import sys
from pathlib import Path
from urllib.parse import urlsplit

if __package__:
    from .atomic_json import write_bytes_atomic, write_json_atomic
else:
    from atomic_json import write_bytes_atomic, write_json_atomic

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from central_seed import INSTITUTIONS, MEMBERS, TERMS, TERM_COMPOSITION, PARTY_ROLES, PRIMARY_POSTS  # noqa: E402

from central_seed import COMMITTEE_NOTICES, COMMITTEE_DECISIONS, COMMITTEE_REVIEW, COMMITTEE_SOURCE_ORDER, COMMITTEE_SOURCES  # noqa: E402

from provincial_seed import PROVINCES  # noqa: E402
from central_seed import (  # noqa: E402
    TERM20_SOURCES, TERM20_DOCUMENTS, term20_relations,
    TERM20_SEAT_ALIASES, TERM20_FACTS,
    HISTORICAL_CHANGES, HISTORICAL_DEATHS, HISTORICAL_NOTICES, HISTORICAL_ROSTERS, HISTORICAL_SOURCES,
    historical_lists, historical_committee_facts,
    PROFILE_SOURCES, PLURAL_SEATS,
    REVIEWED_SOURCES, REVIEWED_LEADERS, REVIEWED_TENURES,
    COUNCIL_APPOINTMENTS, COUNCIL_OFFICERS, APPOINTMENT_SOURCES, COUNCIL_PROFILES,
    REFORM_SOURCE, REFORM_MINISTRIES, COUNCIL_CORRECTIONS, HISTORICAL_TITLES, ROSTER_PROFILE_LINKS,
)
from central_seed import (  # noqa: E402
    CPPCC_SOURCES, CPPCC_TEAM_NOTE, CPPCC_SCOPE_SOURCE_IDS,
    CPPCC_ALIASES, CPPCC_PRINCIPAL_REQUIRED, CPPCC_TEMPORARY_IDS,
    CPPCC_VALID_FROM, cppcc_meta,
)
from central_seed import (  # noqa: E402
    NPC_SOURCE_EXTRA, NPC_TEAM_NOTE, NPC_SCOPE_SOURCE_IDS,
    NPC_PRINCIPAL_REQUIRED, NPC_TEMPORARY_IDS, NPC_DESCRIPTIONS, npc_meta,
)

ROSTER_PATH = ROOT / "scripts" / "central_committee_roster.json"
DATASET = json.loads((ROOT / "backend/app/data/dataset.json").read_text(encoding="utf-8"))
OFFICERS = {o["id"]: o for o in DATASET["officers"]}
for person in COUNCIL_OFFICERS:
    existing = OFFICERS.setdefault(person["id"], person)
    if any(existing.get(k) != person.get(k) for k in ("slug", "name")):
        raise ValueError(f"Conflicting officer {person['id']}")
    if existing.get("birth_year") not in (None, person.get("birth_year")):
        raise ValueError(f"Conflicting officer {person['id']}")

# Source file group labels are retained for the collection tools only.
ROSTER: dict[int, list[dict]] = {}
for records in json.loads(ROSTER_PATH.read_text(encoding="utf-8")).values():
    for raw in records:
        record = raw.copy()
        officer_id = record.pop("officer_id", None)
        if type(officer_id) is not int or officer_id not in OFFICERS:
            raise ValueError(f"Unresolved roster officer_id: {officer_id!r} ({record})")
        ROSTER.setdefault(officer_id, []).append(record)

for officer_id, records in ROSTER.items():
    target = MEMBERS.setdefault(officer_id, [])
    if len({(r["term"], r["type"]) for r in records}) != len(records):
        raise ValueError(f"Duplicate term and membership type for officer_id {officer_id}")
    for record in records:
        # 二十届仍在任期内；只有明确被开除/辞职的才保留终止日期。
        if record.get("term") == 20 and record.get("status") != "expelled":
            record["end"] = None
        if not any(r["term"] == record["term"] and r["type"] == record["type"] for r in target):
            target.append(record)

for _records in MEMBERS.values():
    for _record in _records:
        if _record.get("term") == 20 and _record.get("start", "") < "2022-10-23":
            _record["start"] = "2022-10-23"
        if _record.get("status") != "term_ended":
            continue
        _term = next((t for t in TERMS if t["ordinal"] == _record.get("term")), None)
        if _term and _record.get("end") and _record["end"] < _term["end"]:
            _record["end"] = _term["end"]

# The 20th roster is the authoritative 205-member list.  A few legacy seed
# entries predate the complete roster; drop them so the historical count does
# not exceed the elected membership.
_official_20 = {
    _officer_id for _officer_id, _records in ROSTER.items()
    if any(r.get("term") == 20 and r.get("type") == "member" for r in _records)
}
for _officer_id in list(MEMBERS):
    MEMBERS[_officer_id] = [
        r for r in MEMBERS[_officer_id]
        if not (r.get("term") == 20 and r.get("type") == "member" and _officer_id not in _official_20)
    ]

# 20th Central Committee status transitions relevant to plenum attendance.
# A person under investigation is not eligible to attend; expulsion is only
# effective from its formal date.
MEMBER_STATUS_OVERRIDES = {
    # 2024-07-18, Third Plenum confirmation
    364: {"status": "expelled", "end": "2024-07-18", "status_date": "2024-07-18", "review_date": "2023-08-31"},  # 李尚福
    802: {"status": "expelled", "end": "2024-07-18", "status_date": "2024-07-18"},  # 李玉超
    # 2025-10-23, Fourth Plenum confirmation
    338: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 何卫东
    409: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23", "review_date": "2024-11-28"},  # 苗华
    202: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23", "review_date": "2024-05-18"},  # 唐仁健
    34: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 金湘军
    466: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 王春宁
    807: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 何宏军
    416: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 王秀斌
    414: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 林向阳
    424: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 秦树桐
    426: {"status": "expelled", "end": "2025-10-23", "status_date": "2025-10-23"},  # 袁华智
    # 2026-10-29, Fifth Plenum confirmation
    339: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 张又侠
    142: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 马兴瑞
    408: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 刘振立
    156: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 蓝天立
    368: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 金壮龙
    41: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29", "review_date": "2025-08-22"},  # 王莉霞
    557: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 易会满
    412: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 张林
    467: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 张红兵
    457: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 王鹏
    38: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29", "review_date": "2026-01-29"},  # 孙绍骋
    380: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29", "review_date": "2026-01-31"},  # 王祥喜
    292: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 李伟
    459: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 王仁华
    423: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 李桥铭
    343: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 刘建超
    816: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 雷凡培
    418: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 汪海江
    460: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 赵晓哲
    458: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 刘发庆
    803: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 杨诚
    411: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 钟绍军
    415: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 刘青松
    812: {"status": "expelled", "end": "2026-10-29", "status_date": "2026-10-29"},  # 黄铭
    363: {"status": "resigned", "end": "2024-07-18", "status_date": "2024-07-18"},  # 秦刚
    383: {
        "status": "deceased", "end": "2024-12-10", "status_date": "2024-12-10",
        "evidence": [{
            "source_id": 1673, "scope": "deceased", "event_date": "2024-12-10",
            "locator": "正文第一段：2024年12月10日……俞建华同志因突发疾病经抢救无效，不幸离世",
        }],
    },  # 俞建华
    # Under investigation / removed from office, not yet expelled
    165: {"status": "under_investigation", "end": None, "status_date": "2026-03-20", "review_date": "2026-03-20"},  # 胡衡华
    113: {"status": "under_investigation", "end": None, "status_date": "2026-08-27", "review_date": "2026-08-27"},  # 叶建春
    88: {"status": "under_investigation", "end": None, "status_date": "2026-02-10", "review_date": "2026-02-10"},  # 易炼红
    413: {"status": "under_investigation", "end": None, "status_date": "2026-06-26", "review_date": "2026-06-26"},  # 许学强
    419: {"status": "under_investigation", "end": None, "status_date": "2026-06-26", "review_date": "2026-06-26"},  # 李凤彪
    428: {"status": "under_investigation", "end": None, "status_date": "2026-06-26", "review_date": "2026-06-26"},  # 郭普校
    799: {"status": "under_investigation", "end": None, "status_date": "2026-08-28", "review_date": "2026-08-28"},  # 巨乾生
    129: {"status": "under_investigation", "end": None, "status_date": "2026-11-13", "review_date": "2026-11-13"},  # 王忠林
}
for _officer_id, _override in MEMBER_STATUS_OVERRIDES.items():
    for _record in MEMBERS.get(_officer_id, []):
        if _record.get("term") == 20 and _record.get("type") == "member":
            _record.update({k: v for k, v in _override.items() if k != "evidence"})

# 2026年6月/8月全国人大常委会公报：代表资格审查报告载明“涉嫌严重违纪违法”。
MEMBER_REVIEW_EVIDENCE = {
    413: (1837, "2026-06-26", "第二十三次会议：许学强涉嫌严重违纪违法，被罢免代表职务"),
    419: (1837, "2026-06-26", "第二十三次会议：李凤彪涉嫌严重违纪违法，被罢免代表职务"),
    428: (1837, "2026-06-26", "第二十三次会议：郭普校涉嫌严重违纪违法，被罢免代表职务"),
    438: (1837, "2026-06-26", "第二十三次会议：王抗平涉嫌严重违纪违法，被罢免代表职务"),
    799: (1838, "2026-08-28", "第二十四次会议：巨乾生涉嫌严重违纪违法，被罢免代表职务"),
}

def historical_rosters() -> dict:
    # The legacy collection contains incomplete and conflicting historical rows.
    # Rebuild those terms from the explicitly reconciled seed, never a name join.
    for oid in list(MEMBERS):
        MEMBERS[oid] = [row for row in MEMBERS[oid] if row["term"] not in (18, 19)]
        if not MEMBERS[oid]:
            del MEMBERS[oid]
    periods = {term["ordinal"]: term for term in TERMS}
    dates = {source["id"]: source["published_at"] for source in HISTORICAL_SOURCES}
    entries = {}
    unlinked = {}
    for source_id, term, kind, ids in historical_lists():
        for ordinal, ref in enumerate(ids, 1):
            locator = f"{source_id}:{ordinal}"
            if isinstance(ref, int):
                if ref not in OFFICERS:
                    raise ValueError(f"Invalid roster binding {locator}: {ref}")
                rows = MEMBERS.setdefault(ref, [])
            else:
                rows = unlinked[locator] = []
            row = {
                "term": term, "type": kind, "start": periods[term]["start"],
                "end": periods[term]["end"], "status": "term_ended",
                "roster_ref": locator,
                "evidence": [{"source_id": source_id, "ordinal": ordinal, "scope": "election"}],
            }
            if isinstance(ref, str):
                row["source_name"] = ref
            if (source_id, ordinal) == (24, 4):
                row["source_name"] = "王宁（福建）"
            rows.append(row)
            entries[source_id, ordinal] = (rows, row)

    for source in PROFILE_SOURCES:
        for sid, ordinal in source["refs"]:
            if HISTORICAL_ROSTERS[sid][ordinal - 1] != source["officer_id"]:
                raise ValueError(f"Profile mismatch at {sid}:{ordinal}")
            entries[sid, ordinal][1]["evidence"].append({"scope": "profile", "source_id": source["id"]})

    def finish(row, status, day, evidence):
        if row["status"] != "term_ended" or not row["start"] < day <= row["end"]:
            raise ValueError(f"Conflicting transition {row['roster_ref']} on {day}")
        row.update(status=status, status_date=day,
                   end=(date.fromisoformat(day) - timedelta(days=1)).isoformat())
        row["evidence"].append(evidence)

    for source_id, changes in HISTORICAL_CHANGES.items():
        day = dates[source_id]
        for scope, refs in changes.items():
            for ordinal, ref in enumerate(refs, 1):
                rows, row = entries[ref]
                evidence = {"source_id": source_id, "ordinal": ordinal, "scope": scope}
                if scope == "promotion":
                    if row["type"] != "alternate":
                        raise ValueError(f"Not an alternate: {ref}")
                    promoted = {**row, "start": day, "type": "member", "replacement": True,
                                "evidence": [*row["evidence"], evidence]}
                    finish(row, "promoted", day, evidence)
                    rows.append(promoted)
                    entries[ref] = (rows, promoted)
                else:
                    finish(row, scope, day, evidence)
    for notice in HISTORICAL_NOTICES:
        scope, day = notice["scope"], notice["published_at"]
        for ref in notice["refs"]:
            _, row = entries[ref]
            if (row["status"] not in {"expelled", "removed", "probation"}
                    or not row["start"] <= day < row["status_date"]
                    or any(e["scope"] == scope for e in row["evidence"])):
                raise ValueError(f"Invalid notice {notice['id']} for {ref}")
            evidence = {"source_id": notice["id"], "scope": scope}
            if scope == "review":
                row["review_date"] = evidence["event_date"] = day
            row["evidence"].insert(-1, evidence)
    for source_id, initial, ordinal, day in HISTORICAL_DEATHS:
        _, row = entries[initial, ordinal]
        evidence = {"source_id": source_id, "scope": "deceased", "event_date": day}
        if day is None:
            row.update(status="deceased", status_date=dates[source_id], end=None,
                       status_date_basis="publication")
            row["evidence"].append(evidence)
        else:
            finish(row, "deceased", day, evidence)
    for rows in MEMBERS.values():
        rows.sort(key=lambda r: r["start"])
    return unlinked


UNLINKED = historical_rosters()

CENTRAL_START = "2022-10-23"
COVERAGE_START = "2012-11-08"
HISTORICAL_LEADERS = {
    "government:state_council": [
        (516, "总理", "2012-11-08", "2013-03-14", "principal"),  # 温家宝
        (509, "总理", "2013-03-15", "2023-03-11", "principal"),  # 李克强
    ],
    "president:state_president": [
        (700, "主席", "2003-03-15", "2013-03-13", "principal"),  # 胡锦涛
        (333, "主席", "2013-03-14", "2018-03-16", "principal"),  # 习近平
        (333, "主席", "2018-03-17", "2023-03-09", "principal"),  # 习近平
    ],
    "president:vice_president": [
        (333, "副主席", "2008-03-15", "2013-03-13", "principal"),  # 习近平
        (623, "副主席", "2013-03-14", "2018-03-16", "principal"),  # 李源潮
        (518, "副主席", "2018-03-17", "2023-03-09", "principal"),  # 王岐山
    ],
    "government:vice_premiers": [
        (509, "副总理", "2012-11-08", "2013-03-14", "member"),  # 李克强
        (517, "副总理", "2012-11-08", "2013-03-14", "member"),  # 回良玉
        (162, "副总理", "2012-11-08", "2013-03-14", "member"),  # 张德江
        (518, "副总理", "2012-11-08", "2013-03-14", "member"),  # 王岐山
        (7, "副总理", "2013-03-15", "2018-03-18", "member"),  # 张高丽
        (519, "副总理", "2013-03-15", "2018-03-18", "member"),  # 刘延东
        (139, "副总理", "2013-03-15", "2018-03-18", "member"),  # 汪洋
        (520, "副总理", "2013-03-15", "2018-03-18", "member"),  # 马凯
        (66, "副总理", "2018-03-19", "2023-03-11", "member"),  # 韩正
        (8, "副总理", "2018-03-19", "2023-03-11", "member"),  # 孙春兰
        (35, "副总理", "2018-03-19", "2023-03-11", "member"),  # 胡春华
        (510, "副总理", "2018-03-19", "2023-03-11", "member"),  # 刘鹤
    ],
    "government:state_councillors": [
        (519, "国务委员", "2012-11-08", "2013-03-14", "member"),  # 刘延东
        (521, "国务委员", "2012-11-08", "2013-03-14", "member"),  # 梁光烈
        (520, "国务委员", "2012-11-08", "2013-03-14", "member"),  # 马凯
        (522, "国务委员", "2012-11-08", "2013-03-14", "member"),  # 孟建柱
        (523, "国务委员", "2012-11-08", "2013-03-14", "member"),  # 戴秉国
        (524, "国务委员", "2013-03-15", "2018-03-18", "member"),  # 杨晶
        (525, "国务委员", "2013-03-15", "2018-03-18", "member"),  # 常万全
        (526, "国务委员", "2013-03-15", "2018-03-18", "member"),  # 杨洁篪
        (151, "国务委员", "2013-03-15", "2018-03-18", "member"),  # 郭声琨
        (395, "国务委员", "2013-03-15", "2023-03-11", "member"),  # 王勇
        (511, "国务委员", "2018-03-19", "2023-03-11", "member"),  # 魏凤和
        (336, "国务委员", "2018-03-19", "2023-03-11", "member"),  # 王毅
        (352, "国务委员", "2018-03-19", "2023-03-11", "member"),  # 肖捷
        (18, "国务委员", "2018-03-19", "2023-03-11", "member"),  # 赵克志
    ],
    "government:secretary": [
        (520, "秘书长", "2012-11-08", "2013-03-14", "principal"),  # 马凯
        (524, "秘书长", "2013-03-15", "2018-03-18", "principal"),  # 杨晶
        (352, "秘书长", "2018-03-19", "2023-03-11", "principal"),  # 肖捷
    ],
    "government:state_office": [
        (520, "秘书长", "2012-11-08", "2013-03-14", "principal"),  # 马凯
        (524, "秘书长", "2013-03-15", "2018-03-18", "principal"),  # 杨晶
        (352, "秘书长", "2018-03-19", "2023-03-11", "principal"),  # 肖捷
    ],
    "government:defense": [(511, "部长", CENTRAL_START, "2023-03-11", "minister")],  # 魏凤和
    "government:ndrc": [(221, "主任", CENTRAL_START, "2023-03-11", "principal")],  # 何立峰
    "government:science": [(512, "部长", CENTRAL_START, "2023-03-11", "principal")],  # 王志刚
    "government:civil": [(30, "部长", CENTRAL_START, "2023-03-11", "principal")],  # 唐登杰
    "government:justice": [(47, "部长", CENTRAL_START, "2023-03-11", "principal")],  # 唐一军
    "government:finance": [(513, "部长", CENTRAL_START, "2023-03-11", "principal")],  # 刘昆
    "government:agriculture": [(202, "部长", CENTRAL_START, "2023-03-11", "principal")],  # 唐仁健
    "government:culture": [(196, "部长", CENTRAL_START, "2023-03-11", "principal")],  # 胡和平
    "government:health": [(514, "主任", CENTRAL_START, "2023-03-11", "principal")],  # 马晓伟
    "government:pboc": [(515, "行长", CENTRAL_START, "2023-03-11", "principal")],  # 易纲
    # 第十四届全国人大新增/单独成节点的常委会机构的历史任职。
    # 只补有公开名单可核的主任委员/主任/秘书长，不补造委员名单。
    "congress:general_office": [
        (475, "秘书长", "2013-03-14", "2018-03-17", "principal"),  # 王晨
        (449, "秘书长", "2018-03-18", "2023-03-09", "principal"),  # 杨振武
    ],
    "congress:credentials_review": [
        (1151, "主任委员", "2013-04-25", "2018-04-26", "principal"),  # 马馼
        (447, "主任委员", "2018-04-27", "2023-04-25", "principal"),  # 吴玉良
    ],
    "congress:hk_basic_law": [
        (653, "主任", "2013-03-19", "2018-03-20", "principal"),  # 李飞
        (451, "主任", "2018-03-21", "2023-06-27", "principal"),  # 沈春耀
    ],
    "congress:macau_basic_law": [
        (653, "主任", "2013-03-19", "2018-03-20", "principal"),  # 李飞
        (451, "主任", "2018-03-21", "2024-12-24", "principal"),  # 沈春耀
    ],
}
LEGACY_DEPARTMENTS = {
    "2012-11-08": ("2013-03-14", {
        "government:foreign": (526, "部长"),  # 杨洁篪
        "government:defense": (521, "部长"),  # 梁光烈
        "government:ndrc": (527, "主任"),  # 张平
        "government:education": (529, "部长"),  # 袁贵仁
        "government:science": (406, "部长"),  # 万钢
        "government:industry": (530, "部长"),  # 苗圩
        "government:ethnic": (524, "主任"),  # 杨晶
        "government:public_security": (522, "部长"),  # 孟建柱
        "government:state_security": (531, "部长"),  # 耿惠昌
        "government:civil": (532, "部长"),  # 李立国
        "government:justice": (534, "部长"),  # 吴爱英
        "government:finance": (536, "部长"),  # 谢旭人
        "government:hrss": (538, "部长"),  # 尹蔚民
        "government:natural_resources": (528, "部长"),  # 徐绍史
        "government:environment": (540, "部长"),  # 周生贤
        "government:housing": (541, "部长"),  # 姜伟新
        "government:transport": (542, "部长"),  # 杨传堂
        "government:water": (543, "部长"),  # 陈雷
        "government:agriculture": (545, "部长"),  # 韩长赋
        "government:commerce": (546, "部长"),  # 陈德铭
        "government:culture": (548, "部长"),  # 蔡武
        "government:health": (474, "部长"),  # 陈竺
        "government:pboc": (550, "行长"),  # 周小川
        "government:audit": (115, "审计长"),  # 刘家义
    }),
    "2013-03-15": ("2018-03-18", {
        "government:foreign": (336, "部长"),  # 王毅
        "government:defense": (525, "部长"),  # 常万全
        "government:ndrc": (528, "主任"),  # 徐绍史
        "government:education": (529, "部长"),  # 袁贵仁
        "government:science": (406, "部长"),  # 万钢
        "government:industry": (530, "部长"),  # 苗圩
        "government:ethnic": (210, "主任"),  # 王正伟
        "government:public_security": (151, "部长"),  # 郭声琨
        "government:state_security": (531, "部长"),  # 耿惠昌
        "government:civil": (532, "部长"),  # 李立国
        "government:justice": (534, "部长"),  # 吴爱英
        "government:finance": (537, "部长"),  # 楼继伟
        "government:hrss": (538, "部长"),  # 尹蔚民
        "government:natural_resources": (117, "部长"),  # 姜大明
        "government:environment": (540, "部长"),  # 周生贤
        "government:housing": (541, "部长"),  # 姜伟新
        "government:transport": (542, "部长"),  # 杨传堂
        "government:water": (543, "部长"),  # 陈雷
        "government:agriculture": (545, "部长"),  # 韩长赋
        "government:commerce": (547, "部长"),  # 高虎城
        "government:culture": (548, "部长"),  # 蔡武
        "government:health": (98, "主任"),  # 李斌
        "government:pboc": (550, "行长"),  # 周小川
        "government:audit": (115, "审计长"),  # 刘家义
    }),
    "2018-03-19": ("2022-10-22", {
        "government:foreign": (336, "部长"),  # 王毅
        "government:defense": (511, "部长"),  # 魏凤和
        "government:ndrc": (221, "主任"),  # 何立峰
        "government:education": (452, "部长"),  # 陈宝生
        "government:science": (512, "部长"),  # 王志刚
        "government:industry": (530, "部长"),  # 苗圩
        "government:ethnic": (39, "主任"),  # 巴特尔
        "government:public_security": (18, "部长"),  # 赵克志
        "government:state_security": (340, "部长"),  # 陈文清
        "government:civil": (533, "部长"),  # 黄树贤
        "government:justice": (535, "部长"),  # 傅政华
        "government:finance": (513, "部长"),  # 刘昆
        "government:hrss": (539, "部长"),  # 张纪南
        "government:natural_resources": (61, "部长"),  # 陆昊
        "government:environment": (116, "部长"),  # 李干杰
        "government:housing": (126, "部长"),  # 王蒙徽
        "government:transport": (32, "部长"),  # 李小鹏
        "government:water": (544, "部长"),  # 鄂竟平
        "government:agriculture": (545, "部长"),  # 韩长赋
        "government:commerce": (361, "部长"),  # 钟山
        "government:culture": (448, "部长"),  # 雒树刚
        "government:health": (514, "主任"),  # 马晓伟
        "government:veterans": (38, "部长"),  # 孙绍骋
        "government:emergency": (549, "部长"),  # 王玉普
        "government:pboc": (515, "行长"),  # 易纲
        "government:audit": (551, "审计长"),  # 胡泽君
    }),
}
for legacy_start, (legacy_end, members) in LEGACY_DEPARTMENTS.items():
    for legacy_id, (legacy_name, legacy_title) in members.items():
        seat_type = "principal"
        if legacy_title in {"部长", "主任", "行长", "审计长"}:
            seat_type = "principal"
        HISTORICAL_LEADERS.setdefault(legacy_id, []).append(
            (legacy_name, legacy_title, legacy_start, legacy_end, seat_type)
        )

LEGACY_AGENCIES = {
    "government:customs": [
        (552, "署长", "2012-11-08", "2018-03-18"),  # 于广洲
        (19, "署长", "2018-03-19", "2021-02-28"),  # 倪岳峰
    ],
    "government:tax": [
        (352, "局长", "2012-11-08", "2013-03-14"),  # 肖捷
        (553, "局长", "2013-03-15", "2021-12-31"),  # 王军
    ],
    "government:market": [(554, "局长", "2018-03-19", "2021-07-31")],  # 张茅
    "government:securities": [
        (118, "主席", "2012-11-08", "2013-03-18"),  # 郭树清
        (555, "主席", "2013-03-19", "2016-02-19"),  # 肖钢
        (556, "主席", "2016-02-20", "2019-01-25"),  # 刘士余
        (557, "主席", "2019-01-26", "2023-03-11"),  # 易会满
    ],
    "government:media": [
        (558, "局长", "2012-11-08", "2016-09-30"),  # 蔡赴朝
        (559, "局长", "2016-10-01", "2023-03-11"),  # 聂辰席
    ],
    "government:sports": [
        (560, "局长", "2012-11-08", "2016-10-31"),  # 刘鹏
        (561, "局长", "2016-11-01", "2022-07-31"),  # 苟仲文
    ],
    "government:petition": [
        (95, "局长", "2012-11-08", "2013-03-31"),  # 王学军
        (562, "局长", "2013-04-01", "2020-04-30"),  # 舒晓琴
        (442, "局长", "2020-05-01", "2023-03-11"),  # 李文章
    ],
    "government:statistics": [
        (569, "局长", "2012-11-08", "2016-01-31"),  # 马建堂
        (570, "局长", "2016-02-01", "2022-03-31"),  # 宁吉喆
    ],
    "government:ip": [
        (571, "局长", "2012-11-08", "2013-12-31"),  # 田力普
        (484, "局长", "2014-01-01", "2023-03-11"),  # 申长雨
    ],
    "government:cooperation": [
        (572, "署长", "2018-04-01", "2021-10-31"),  # 王晓涛
        (485, "署长", "2021-11-01", "2023-03-11"),  # 罗照辉
    ],
    "government:health_insurance": [
        (384, "局长", "2018-05-31", "2023-03-11"),  # 胡静林
    ],
    "government:affairs": [
        (573, "局长", "2012-11-08", "2015-12-31"),  # 焦焕成
        (574, "局长", "2016-01-01", "2022-06-30"),  # 李宝荣
        (488, "局长", "2022-07-01", "2023-03-11"),  # 王永红
    ],
    "government:hkmo": [
        (563, "主任", "2012-11-08", "2017-09-30"),  # 王光亚
        (564, "主任", "2017-10-01", "2020-01-31"),  # 张晓明
        (85, "主任", "2020-02-01", "2023-03-11"),  # 夏宝龙
    ],
    "government:taiwan": [
        (336, "主任", "2012-11-08", "2013-03-16"),  # 王毅
        (565, "主任", "2013-03-16", "2018-03-18"),  # 张志军
        (566, "主任", "2018-03-19", "2022-06-30"),  # 刘结一
        (345, "主任", "2022-07-01", "2023-03-11"),  # 宋涛
    ],
    "government:news": [
        (475, "主任", "2012-11-08", "2013-04-30"),  # 王晨
        (567, "主任", "2013-05-01", "2015-01-31"),  # 蔡名照
        (568, "主任", "2015-02-01", "2018-03-31"),  # 蒋建国
        (179, "主任", "2018-04-01", "2022-06-30"),  # 徐麟
        (377, "主任", "2022-07-01", "2023-03-11"),  # 孙业礼
    ],
    "government:research": [
        (122, "主任", "2012-11-08", "2013-03-31"),  # 谢伏瞻
        (570, "主任", "2013-04-01", "2015-04-30"),  # 宁吉喆
        (389, "主任", "2015-05-01", "2023-03-11"),  # 黄守宏
    ],
}
for agency_id, records in LEGACY_AGENCIES.items():
    for agency_name, agency_title, agency_start, agency_end in records:
        HISTORICAL_LEADERS.setdefault(agency_id, []).append(
            (agency_name, agency_title, agency_start, agency_end, "principal")
        )

LEGACY_ADMIN_BUREAUS = {
    "government:food_reserve": [
        (575, "局长", "2012-11-08", "2013-03-31"),  # 聂振邦
        (576, "局长", "2013-04-01", "2018-03-31"),  # 任正晓
        (577, "局长", "2018-04-01", "2022-06-30"),  # 张务锋
        (578, "局长", "2022-07-01", "2023-03-11"),  # 丛亮
    ],
    "government:energy": [
        (579, "局长", "2012-11-08", "2015-01-31"),  # 吴新雄
        (215, "局长", "2015-02-01", "2019-12-31"),  # 努尔·白克力
        (580, "局长", "2020-01-01", "2024-11-30"),  # 章建华
        (499, "局长", "2024-12-01", "2023-03-11"),  # 王宏志
    ],
    "government:defense_science": [
        (134, "局长", "2012-11-08", "2016-08-31"),  # 许达哲
        (30, "局长", "2016-09-01", "2017-06-30"),  # 唐登杰
        (581, "局长", "2018-04-01", "2023-03-11"),  # 张克俭
    ],
    "government:tobacco": [
        (582, "局长", "2012-11-08", "2018-07-31"),  # 凌成兴
        (501, "局长", "2018-08-01", "2023-03-11"),  # 张建民
    ],
    "government:immigration": [
        (491, "局长", "2018-04-01", "2023-03-11"),  # 许甘露
    ],
    "government:forestry": [
        (583, "局长", "2012-11-08", "2015-06-30"),  # 赵树丛
        (584, "局长", "2015-07-01", "2021-05-31"),  # 张建龙
        (127, "局长", "2021-06-01", "2023-03-11"),  # 关志鸥
    ],
    "government:railway": [
        (585, "局长", "2013-03-19", "2016-10-31"),  # 陆东福
        (586, "局长", "2016-11-01", "2021-12-31"),  # 杨宇栋
        (587, "局长", "2022-01-01", "2023-03-11"),  # 刘振芳
        (890, "局长", "2022-10-24", "2025-07-02"),  # 费东斌
    ],
    "government:civil_aviation": [
        (588, "局长", "2012-11-08", "2016-01-31"),  # 李家祥
        (589, "局长", "2016-02-01", "2022-06-30"),  # 冯正霖
        (492, "局长", "2022-07-01", "2023-03-11"),  # 宋志勇
    ],
    "government:post": [
        (590, "局长", "2012-11-08", "2022-06-30"),  # 马军胜
        (493, "局长", "2022-07-01", "2023-03-11"),  # 赵冲久
    ],
    "government:cultural_heritage": [
        (591, "局长", "2012-11-08", "2015-10-31"),  # 励小捷
        (592, "局长", "2015-11-01", "2021-09-30"),  # 刘玉珠
        (494, "局长", "2021-10-01", "2023-03-11"),  # 李群
    ],
    "government:tcm": [
        (593, "局长", "2012-11-08", "2018-03-31"),  # 王国强
        (594, "局长", "2018-04-01", "2023-03-11"),  # 于文明
        (495, "局长", "2023-03-12", "2023-03-11"),  # 余艳红
    ],
    "government:disease_control": [
        (595, "局长", "2021-05-13", "2024-09-30"),  # 王贺胜
        (504, "局长", "2024-10-01", "2023-03-11"),  # 沈洪兵
    ],
    "government:fire_rescue": [
        (596, "局长", "2018-11-09", "2024-01-31"),  # 琼色
        (505, "局长", "2024-02-01", "2023-03-11"),  # 周天
    ],
    "government:forex": [
        (515, "局长", "2012-11-08", "2016-01-31"),  # 易纲
        (381, "局长", "2016-02-01", "2023-03-11"),  # 潘功胜
        (497, "局长", "2023-03-12", "2023-03-11"),  # 朱鹤新
    ],
    "government:drug_regulation": [
        (3, "局长", "2012-11-08", "2015-03-31"),  # 尹力
        (597, "局长", "2015-04-01", "2018-03-31"),  # 毕井泉
        (598, "局长", "2018-04-01", "2021-05-31"),  # 焦红
        (498, "局长", "2021-06-01", "2023-03-11"),  # 李利
    ],
}
for bureau_id, records in LEGACY_ADMIN_BUREAUS.items():
    for bureau_name, bureau_title, bureau_start, bureau_end in records:
        HISTORICAL_LEADERS.setdefault(bureau_id, []).append(
            (bureau_name, bureau_title, bureau_start, bureau_end, "principal")
        )

LEGACY_INSTITUTIONS = {
    "government:xinhua": [
        (600, "社长", "2012-11-08", "2014-12-31"),  # 李从军
        (567, "社长", "2015-01-01", "2015-01-31"),  # 蔡名照
        (476, "社长", "2015-02-01", "2022-06-30"),  # 何平
        (390, "社长", "2022-07-01", "2023-03-11"),  # 傅华
    ],
    "government:cass": [
        (619, "院长", "2012-11-08", "2012-12-31"),  # 陈奎元
        (601, "院长", "2013-01-01", "2018-03-31"),  # 王伟光
        (122, "院长", "2018-04-01", "2022-06-30"),  # 谢伏瞻
        (391, "院长", "2022-07-01", "2023-03-11"),  # 高翔
    ],
    "government:cas": [
        (602, "院长", "2012-11-08", "2020-12-01"),  # 白春礼
        (392, "院长", "2020-12-01", "2023-03-11"),  # 侯建国
    ],
    "government:engineering": [
        (605, "院长", "2012-11-08", "2018-05-31"),  # 周济
        (444, "院长", "2018-06-01", "2023-03-11"),  # 李晓红
    ],
    "government:development_center": [
        (968, "主任", "2012-11-08", "2019-05-17"),  # 李伟，5月18日免职
        (61, "主任", "2022-07-01", "2023-03-11"),  # 陆昊
    ],
    "government:meteorology": [
        (606, "局长", "2012-11-08", "2016-12-31"),  # 郑国光
        (607, "局长", "2017-01-01", "2021-06-30"),  # 刘雅鸣
        (286, "局长", "2021-07-01", "2022-06-30"),  # 庄国泰
        (445, "局长", "2022-07-01", "2023-03-11"),  # 陈振林
    ],
    "government:academy": [
        (520, "院长", "2012-11-08", "2013-03-31"),  # 马凯
        (608, "院长", "2013-04-01", "2022-06-30"),  # 何毅亭
        (446, "院长", "2022-07-01", "2023-03-11"),  # 谢春涛
    ],
    "government:sasac": [
        (395, "主任", "2012-11-08", "2013-03-16"),  # 王勇
        (603, "主任", "2013-03-17", "2013-09-01"),  # 蒋洁敏
        (207, "主任", "2013-03-16", "2016-02-29"),  # 张毅
        (604, "主任", "2016-03-01", "2021-11-30"),  # 肖亚庆
        (45, "主任", "2021-12-01", "2023-03-11"),  # 郝鹏
    ],
    "government:supply_marketing": [
        (617, "理事会主任", "2012-11-08", "2015-06-30"),  # 李成玉
        (618, "理事会主任", "2015-07-01", "2019-11-30"),  # 王侠
        (440, "理事会主任", "2019-12-01", "2021-07-31"),  # 喻红秋
        (64, "理事会主任", "2021-08-01", "2023-03-11"),  # 梁惠玲
    ],
    "government:hk_liaison": [
        (152, "主任", "2012-11-08", "2012-12-31"),  # 彭清华
        (564, "主任", "2013-01-01", "2017-09-30"),  # 张晓明
        (612, "主任", "2017-10-01", "2020-01-31"),  # 王志民
        (27, "主任", "2020-02-01", "2023-01-31"),  # 骆惠宁
        (613, "主任", "2023-02-01", "2023-03-11"),  # 郑雁雄
    ],
    "government:macau_liaison": [
        (614, "主任", "2012-11-08", "2014-01-31"),  # 白志健
        (615, "主任", "2014-02-01", "2016-07-31"),  # 李刚
        (612, "主任", "2016-08-01", "2018-03-31"),  # 王志民
        (616, "主任", "2018-04-01", "2022-06-30"),  # 傅自应
        (507, "主任", "2022-07-01", "2023-03-11"),  # 郑新聪
    ],
    "government:hk_security": [
        (613, "署长", "2020-07-08", "2023-03-11"),  # 郑雁雄
    ],
    "government:counsellors": [
        (609, "主任", "2012-11-08", "2015-06-30"),  # 陈进玉
        (610, "主任", "2015-07-01", "2023-03-11"),  # 王仲伟
    ],
    "government:mine_safety": [
        (611, "局长", "2012-11-08", "2018-03-31"),  # 付建华
        (496, "局长", "2018-04-01", "2023-03-11"),  # 黄锦生
    ],
    "government:veterans": [
        (38, "部长", "2018-04-16", "2022-06-30"),  # 孙绍骋
        (379, "部长", "2022-07-01", "2023-03-11"),  # 裴金佳
    ],
    "government:emergency": [
        (549, "部长", "2018-04-16", "2020-12-31"),  # 王玉普
        (599, "部长", "2021-01-01", "2022-07-31"),  # 黄明
        (380, "部长", "2022-08-01", "2023-03-11"),  # 王祥喜
    ],
}
for inst_id, records in LEGACY_INSTITUTIONS.items():
    for inst_name, inst_title, inst_start, inst_end in records:
        HISTORICAL_LEADERS.setdefault(inst_id, []).append(
            (inst_name, inst_title, inst_start, inst_end, "principal")
        )

# 2022-10-23 至 2023-03-11 的连续任职，避免换届前出现空档。
CONTINUITY_2022 = {
    "government:education": (366, "部长"),  # 怀进鹏
    "government:industry": (368, "部长"),  # 金壮龙
    "government:ethnic": (369, "主任"),  # 潘岳
    "government:public_security": (342, "部长"),  # 王小洪
    "government:state_security": (370, "部长"),  # 陈一新
    "government:hrss": (373, "部长"),  # 王晓萍
    "government:natural_resources": (374, "部长"),  # 王广华
    "government:housing": (376, "部长"),  # 倪虹
    "government:transport": (32, "部长"),  # 李小鹏
    "government:water": (99, "部长"),  # 李国英
    "government:commerce": (62, "部长"),  # 王文涛
    "government:audit": (382, "审计长"),  # 侯凯
    "government:customs": (383, "署长"),  # 俞建华
    "government:tax": (384, "局长"),  # 胡静林
    "government:market": (20, "局长"),  # 罗文
    "government:sports": (388, "局长"),  # 高志丹
}
for inst_id, (person, title) in CONTINUITY_2022.items():
    HISTORICAL_LEADERS.setdefault(inst_id, []).append(
        (person, title, "2022-10-23", "2023-03-11", "principal")
    )

INSTITUTION_CREATED = {
    "government:market": "2018-04-10",
    "government:cooperation": "2018-04-18",
    "government:health_insurance": "2018-05-31",
    **{key: REFORM_SOURCE["published_at"] for key in REFORM_MINISTRIES},
    "government:immigration": "2018-04-02",
    "government:railway": "2013-03-19",
    "government:fire_rescue": "2018-11-09",
    "government:disease_control": "2021-05-13",
    "government:data": "2023-10-25",
    "government:financial_regulator": "2023-05-18",
    "government:hk_security": "2020-07-08",
    "party:social_work": "2023-03-16",
    "party:media_group": "2018-03-21",
    "party:cyberspace": "2014-02-27",
    "party:history": "2018-03-21",
    "party:state_org": "2018-03-21",
    "cppcc:agriculture": "2018-03-16",
    **{key: "2023-03-03" for key in CPPCC_TEMPORARY_IDS},
    "congress:representative_affairs": "2023-06-28",
    "other:education_lead": "2018-03-01",
    "other:rural_lead": "2018-03-01",
    "other:taiwan_lead": "2018-03-01",
    "other:hk_lead": "2018-03-01",
    "other:propaganda_lead": "2018-03-01",
    # 2015 年深化国防和军队改革：无独立 establish 变更的机构，用观察窗口起点
    # 避免误回填到改革前。有 establish 变更的机构由 organization_changes 驱动。
    "other:joint_support": "2016-09-13",
    "other:cyber_force": "2024-04-19",
    "other:space": "2024-04-19",
    "other:information": "2024-04-19",
}
TEAM_DEFAULT_START = {
    "government": "2012-11-08",
    "party": "2012-11-08",
    "congress": "2012-11-08",
    "president": "2012-11-08",
    "military": "2012-11-08",
    "cppcc": "2012-11-08",
    "other": "2012-11-08",
}
# Rendering sections for the military team.  ``group_type`` stays "military"
# because it is also the membership/ownership key used by CentralService.
# These values turn the otherwise flat 军委 list into the same categorized
# view as the State Council team without changing that coarse team identity.
MILITARY_SECTIONS = {
    "military_leadership": "military_leadership",
    "military_agency_group": "military_ministries",
    "military_agency": "military_ministries",
    "military_command_center": "military_joint_command",
    "theater_group": "military_theaters",
    "theater": "military_theaters",
    "service_group": "military_services",
    "service": "military_services",
    "armed_police": "military_armed_police",
    "academy_group": "military_academies",
    "academy": "military_academies",
    "military_headquarters": "military_headquarters",
    "military_region": "military_regions",
    "military_arm": "military_arms",
}
MILITARY_SECTION_OVERRIDES = {
    "other:military_planning": "military_direct_agencies",
    "other:military_reform": "military_direct_agencies",
    "other:military_cooperation": "military_direct_agencies",
    "other:military_audit": "military_direct_agencies",
    "other:military_affairs": "military_direct_agencies",
    "other:military_joint_command": "military_joint_command",
}
MILITARY_SECTION_ORDER = {
    "military_leadership": 10,
    "military_ministries": 20,
    "military_direct_agencies": 30,
    "military_joint_command": 40,
    "military_theaters": 50,
    "military_services": 60,
    "military_academies": 70,
    "military_armed_police": 80,
    "military_headquarters": 90,
    "military_regions": 100,
    "military_arms": 110,
}
INSTITUTION_VALID_TO: dict[str, str] = {}
INSTITUTION_STATUS: dict[str, str] = {}
for _temporary_id in CPPCC_TEMPORARY_IDS:
    INSTITUTION_VALID_TO[_temporary_id] = "2023-03-11"
PARTY_CATEGORY: dict[str, str] = {}
for inst_id in (
    "party:central_committee", "party:general_secretary", "party:politburo_standing", "party:politburo",
    "party:secretariat", "party:discipline",
):
    PARTY_CATEGORY[inst_id] = "leadership"
for inst_id in (
    "party:general_office",
):
    PARTY_CATEGORY[inst_id] = "office"
for inst_id in (
    "party:organization", "party:propaganda", "party:united_front",
    "party:international", "party:social_work", "party:political_legal",
):
    PARTY_CATEGORY[inst_id] = "functional"
for inst_id in (
    "party:policy_research", "party:cyberspace", "party:taiwan", "party:financial",
    "party:institution", "party:hongkong", "party:air_traffic", "other:reform_office",
    "other:foreign_office", "other:security_office", "other:military_civil_office", "other:finance_office",
):
    PARTY_CATEGORY[inst_id] = "affairs"
for inst_id in ("party:state_org", "party:hk_work", "party:macau_work"):
    PARTY_CATEGORY[inst_id] = "outpost"
for inst_id in (
    "party:school", "party:history", "party:people_daily", "party:qiushi",
    "party:media_group", "party:guangming", "party:chinadaily", "party:cipg",
    "party:economic_daily", "party:pu_dong", "party:jinggangshan",
    "party:yanan", "party:socialist_college",
):
    PARTY_CATEGORY[inst_id] = "affiliate"
for inst_id in ("party:zhi_office", "party:archives", "party:secrecy", "party:cipher"):
    PARTY_CATEGORY[inst_id] = "subordinate"
PARTY_ALIASES = {
    "party:taiwan": ["国务院台湾事务办公室"],
    "party:hongkong": ["国务院港澳事务办公室"],
    "party:cyberspace": ["国家互联网信息办公室"],
    "party:school": ["国家行政学院"],
    "party:history": ["中共中央编译局"],
    "party:archives": ["国家档案局"],
    "party:secrecy": ["国家保密局"],
    "party:cipher": ["国家密码管理局"],
    "party:financial": ["中央金融工作委员会"],
    "party:hk_work": ["中央人民政府驻香港特别行政区联络办公室"],
    "party:macau_work": ["中央人民政府驻澳门特别行政区联络办公室"],
}
PARTY_VERIFICATION = {inst_id: "provisional" for inst_id in PARTY_CATEGORY}

POLITICAL_HISTORY = {
    "party:central_committee": {},
    "party:general_secretary": {
        700: [("2007-10-22", "2012-11-14")],  # 胡锦涛
        333: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22"), ("2022-10-23", None)],  # 习近平
    },
    "party:politburo_standing": {
        700: [("2012-11-08", "2012-11-14")],  # 胡锦涛
        701: [("2012-11-08", "2012-11-14")],  # 吴邦国
        516: [("2012-11-08", "2012-11-14")],  # 温家宝
        702: [("2012-11-08", "2012-11-14")],  # 贾庆林
        703: [("2012-11-08", "2012-11-14")],  # 李长春
        333: [("2012-11-08", "2012-11-14"), ("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 习近平
        509: [("2012-11-08", "2012-11-14"), ("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 李克强
        704: [("2012-11-08", "2012-11-14")],  # 贺国强
        705: [("2012-11-08", "2012-11-14")],  # 周永康
        162: [("2012-11-15", "2017-10-24")],  # 张德江
        65: [("2012-11-15", "2017-10-24")],  # 俞正声
        620: [("2012-11-15", "2017-10-24")],  # 刘云山
        518: [("2012-11-15", "2017-10-24")],  # 王岐山
        7: [("2012-11-15", "2017-10-24")],  # 张高丽
        313: [("2017-10-25", "2022-10-22")],  # 栗战书
        139: [("2017-10-25", "2022-10-22")],  # 汪洋
        334: [("2017-10-25", "2022-10-22")],  # 王沪宁
        194: [("2017-10-25", "2022-10-22")],  # 赵乐际
        66: [("2017-10-25", "2022-10-22")],  # 韩正
    },
    "party:politburo": {
        333: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 习近平
        65: [("2012-11-15", "2017-10-24")],  # 俞正声
        520: [("2012-11-15", "2017-10-24")],  # 马凯
        518: [("2012-11-15", "2017-10-24")],  # 王岐山
        334: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 王沪宁
        620: [("2012-11-15", "2017-10-24")],  # 刘云山
        519: [("2012-11-15", "2017-10-24")],  # 刘延东
        172: [("2012-11-15", "2017-10-24")],  # 刘奇葆
        621: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 许其亮
        8: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 孙春兰
        51: [("2012-11-15", "2017-07-24")],  # 孙政才
        509: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 李克强
        622: [("2012-11-15", "2017-10-24")],  # 李建国
        623: [("2012-11-15", "2017-10-24")],  # 李源潮
        139: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 汪洋
        214: [("2012-11-15", "2017-10-24")],  # 张春贤
        7: [("2012-11-15", "2017-10-24")],  # 张高丽
        162: [("2012-11-15", "2017-10-24")],  # 张德江
        624: [("2012-11-15", "2017-10-24")],  # 范长龙
        522: [("2012-11-15", "2017-10-24")],  # 孟建柱
        194: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 赵乐际
        35: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 胡春华
        313: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 栗战书
        1: [("2012-11-15", "2017-10-24")],  # 郭金龙
        66: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 韩正
        335: [("2017-10-25", "2022-10-22")],  # 丁薛祥
        475: [("2017-10-25", "2022-10-22")],  # 王晨
        510: [("2017-10-25", "2022-10-22")],  # 刘鹤
        43: [("2017-10-25", "2022-10-22")],  # 李希
        67: [("2017-10-25", "2022-10-22")],  # 李强
        10: [("2017-10-25", "2022-10-22")],  # 李鸿忠
        526: [("2017-10-25", "2022-10-22")],  # 杨洁篪
        626: [("2017-10-25", "2022-10-22")],  # 杨晓渡
        339: [("2017-10-25", "2022-10-22")],  # 张又侠
        347: [("2017-10-25", "2022-10-22")],  # 陈希
        187: [("2017-10-25", "2022-10-22")],  # 陈全国
        11: [("2017-10-25", "2022-10-22")],  # 陈敏尔
        151: [("2017-10-25", "2022-10-22")],  # 郭声琨
        140: [("2017-10-25", "2022-10-22")],  # 黄坤明
        2: [("2017-10-25", "2022-10-22")],  # 蔡奇
    },
    "party:secretariat": {
        333: [("2007-10-22", "2012-11-14")],  # 习近平
        620: [("2007-10-22", "2012-11-14"), ("2012-11-15", "2017-10-24")],  # 刘云山
        623: [("2007-10-22", "2012-11-14")],  # 李源潮
        712: [("2007-10-22", "2012-11-14")],  # 何勇
        647: [("2007-10-22", "2012-11-14")],  # 令计划
        334: [("2007-10-22", "2012-11-14"), ("2017-10-25", "2022-10-22")],  # 王沪宁
        172: [("2012-11-15", "2017-10-24")],  # 刘奇葆
        194: [("2012-11-15", "2017-10-24")],  # 赵乐际
        313: [("2012-11-15", "2017-10-24")],  # 栗战书
        625: [("2012-11-15", "2017-10-24")],  # 杜青林
        84: [("2012-11-15", "2017-10-24")],  # 赵洪祝
        524: [("2012-11-15", "2017-10-24")],  # 杨晶
        335: [("2017-10-25", "2022-10-22")],  # 丁薛祥
        626: [("2017-10-25", "2022-10-22")],  # 杨晓渡
        347: [("2017-10-25", "2022-10-22")],  # 陈希
        151: [("2017-10-25", "2022-10-22")],  # 郭声琨
        140: [("2017-10-25", "2022-10-22")],  # 黄坤明
        102: [("2017-10-25", "2022-10-22")],  # 尤权
    },
    "party:discipline": {
        704: [("2007-10-22", "2012-11-14")],  # 贺国强
        518: [("2012-11-15", "2017-10-24")],  # 王岐山
        194: [("2017-10-25", "2022-10-22")],  # 赵乐际
    },
    "congress:standing_committee": {
        162: [("2013-03-14", "2018-03-17")],  # 张德江
        313: [("2018-03-18", "2023-03-09")],  # 栗战书
    },
    "congress:vice_chairs": {
        622: [("2013-03-14", "2018-03-17")],  # 李建国
        627: [("2013-03-14", "2018-03-17")],  # 王胜俊
        628: [("2013-03-14", "2018-03-17")],  # 陈昌智
        629: [("2013-03-14", "2018-03-17")],  # 严隽琪
        475: [("2013-03-14", "2023-03-09")],  # 王晨
        394: [("2013-03-14", "2023-03-09")],  # 沈跃跃
        59: [("2013-03-14", "2023-03-09")],  # 吉炳轩
        527: [("2013-03-14", "2018-03-17")],  # 张平
        330: [("2013-03-14", "2018-03-17")],  # 向巴平措
        244: [("2013-03-14", "2023-03-09")],  # 艾力更·依明巴海
        630: [("2013-03-14", "2023-03-09")],  # 万鄂湘
        631: [("2013-03-14", "2018-03-17")],  # 张宝文
        474: [("2013-03-14", "2023-03-09")],  # 陈竺
        632: [("2018-03-18", "2023-03-09")],  # 曹建明
        214: [("2018-03-18", "2023-03-09")],  # 张春贤
        173: [("2018-03-18", "2023-03-09")],  # 王东明
        190: [("2018-03-18", "2023-03-09")],  # 白玛赤林
        354: [("2018-03-18", "2023-03-09")],  # 丁仲礼
        355: [("2018-03-18", "2023-03-09")],  # 郝明金
        356: [("2018-03-18", "2023-03-09")],  # 蔡达峰
        358: [("2018-03-18", "2023-03-09")],  # 武维华
    },
    "congress:secretary": {
        475: [("2013-03-14", "2018-03-17")],  # 王晨
        449: [("2018-03-18", "2023-03-09")],  # 杨振武
    },
    "cppcc:standing_committee": {
        65: [("2013-03-11", "2018-03-15")],  # 俞正声
        139: [("2018-03-16", "2023-03-10")],  # 汪洋
    },
    "cppcc:vice_chairs": {
        625: [("2013-03-11", "2018-03-15")],  # 杜青林
        633: [("2013-03-11", "2018-03-15")],  # 韩启德
        283: [("2013-03-11", "2023-03-10")],  # 帕巴拉·格列朗杰
        634: [("2013-03-11", "2023-03-10")],  # 董建华
        406: [("2013-03-11", "2023-03-10")],  # 万钢
        635: [("2013-03-11", "2018-03-15")],  # 林文漪
        636: [("2013-03-11", "2018-03-15")],  # 罗富和
        396: [("2013-03-11", "2023-03-10")],  # 何厚铧
        16: [("2013-03-11", "2023-03-10")],  # 张庆黎
        637: [("2013-03-11", "2018-03-15")],  # 李海峰
        638: [("2013-03-11", "2018-03-15")],  # 陈元
        120: [("2013-03-11", "2023-03-10")],  # 卢展工
        550: [("2013-03-11", "2018-03-15")],  # 周小川
        479: [("2013-03-11", "2018-03-15")],  # 王家瑞
        210: [("2013-03-11", "2023-03-10")],  # 王正伟
        154: [("2013-03-11", "2023-03-10")],  # 马飚
        639: [("2013-03-11", "2018-03-15")],  # 齐续春
        640: [("2013-03-11", "2018-03-15")],  # 陈晓光
        641: [("2013-03-11", "2018-03-15")],  # 马培华
        642: [("2013-03-11", "2018-03-15")],  # 刘晓峰
        643: [("2013-03-11", "2018-03-15")],  # 王钦敏
        172: [("2018-03-16", "2023-03-10")],  # 刘奇葆
        397: [("2018-03-16", "2023-03-10")],  # 梁振英
        85: [("2018-03-16", "2020-02-12")],  # 夏宝龙
        542: [("2018-03-16", "2023-03-10")],  # 杨传堂
        98: [("2018-03-16", "2023-03-10")],  # 李斌
        39: [("2018-03-16", "2023-03-10")],  # 巴特尔
        644: [("2018-03-16", "2023-03-10")],  # 汪永清
        221: [("2018-03-16", "2023-03-10")],  # 何立峰
        398: [("2018-03-16", "2023-03-10")],  # 苏辉
        353: [("2018-03-16", "2023-03-10")],  # 郑建邦
        645: [("2018-03-16", "2023-03-10")],  # 辜胜阻
        646: [("2018-03-16", "2023-03-10")],  # 刘新成
        357: [("2018-03-16", "2023-03-10")],  # 何维
        399: [("2018-03-16", "2023-03-10")],  # 邵鸿
        400: [("2018-03-16", "2023-03-10")],  # 高云龙
    },
    "cppcc:secretary": {
        16: [("2013-03-11", "2018-03-15")],  # 张庆黎
        85: [("2018-03-16", "2020-02-12")],  # 夏宝龙
        98: [("2020-02-13", "2023-03-10")],  # 李斌
    },
    "party:general_office": {
        313: [("2012-11-15", "2017-10-24")],  # 栗战书
        335: [("2017-10-25", "2023-03-11")],  # 丁薛祥
    },
    "party:organization": {
        194: [("2012-11-15", "2017-10-24")],  # 赵乐际
        347: [("2017-10-25", "2023-03-11")],  # 陈希
    },
    "party:propaganda": {
        172: [("2012-11-15", "2017-10-24")],  # 刘奇葆
        140: [("2017-10-25", "2022-10-22")],  # 黄坤明
        337: [("2022-10-23", "2023-03-11")],  # 李书磊
    },
    "party:united_front": {
        647: [("2012-11-15", "2014-12-31")],  # 令计划
        8: [("2015-01-01", "2017-10-24")],  # 孙春兰
        102: [("2017-10-25", "2022-10-22")],  # 尤权
        37: [("2022-10-23", "2023-03-11")],  # 石泰峰
    },
    "party:political_legal": {
        522: [("2012-11-15", "2017-10-24")],  # 孟建柱
        151: [("2017-10-25", "2022-10-22")],  # 郭声琨
        340: [("2022-10-23", "2023-03-11")],  # 陈文清
    },
    "party:international": {
        479: [("2012-11-15", "2015-11-30")],  # 王家瑞
        345: [("2015-12-01", "2022-10-22")],  # 宋涛
        343: [("2022-10-23", "2023-03-11")],  # 刘建超
    },
    "party:cyberspace": {
        179: [("2016-06-01", "2022-10-22")],  # 徐麟
        344: [("2022-10-23", "2023-03-11")],  # 庄荣文
    },
    "party:taiwan": {
        336: [("2012-11-15", "2013-03-16")],  # 王毅
        565: [("2013-03-17", "2018-03-18")],  # 张志军
        566: [("2018-03-19", "2022-10-22")],  # 刘结一
        345: [("2022-10-23", "2023-03-11")],  # 宋涛
    },    "party:hongkong": {
        563: [("2012-11-15", "2017-09-30")],  # 王光亚
        564: [("2017-10-01", "2020-01-31")],  # 张晓明
        85: [("2020-02-01", "2023-03-11")],  # 夏宝龙
    },
    "party:financial": {
        510: [("2013-03-01", "2023-03-11")],  # 刘鹤
    },
    "party:institution": {
        539: [("2013-03-01", "2018-03-31")],  # 张纪南
        104: [("2018-04-01", "2022-10-22")],  # 周祖翼
        346: [("2022-10-23", "2023-03-11")],  # 李小新
    },
    "party:policy_research": {
        334: [("2012-11-15", "2020-10-31")],  # 王沪宁
        456: [("2020-11-01", "2023-03-11")],  # 江金权
    },
    "party:people_daily": {
        648: [("2012-11-15", "2014-04-30")],  # 张研农
        449: [("2014-05-01", "2018-04-30")],  # 杨振武
        649: [("2018-05-01", "2021-06-30")],  # 李宝善
        350: [("2021-07-01", "2023-03-11")],  # 庹震
    },
    "party:media_group": {
        471: [("2018-03-21", "2023-03-11")],  # 慎海雄
    },
    "party:school": {
        620: [("2012-11-15", "2017-10-24")],  # 刘云山
        347: [("2017-10-25", "2023-03-11")],  # 陈希
    },
    "party:state_org": {
        335: [("2018-03-21", "2023-03-11")],  # 丁薛祥
    },
    "party:financial": {
        510: [("2012-11-15", "2023-03-11")],  # 刘鹤
    },
    "party:institution": {
        539: [("2012-11-15", "2018-03-31")],  # 张纪南
        104: [("2018-04-01", "2022-10-22")],  # 周祖翼
        346: [("2022-10-23", "2023-03-11")],  # 李小新
    },
    "party:history": {
        666: [("2018-03-21", "2019-01-31")],  # 冷溶
        348: [("2019-02-01", "2023-03-11")],  # 曲青山
    },
    "party:qiushi": {
        667: [("2012-11-15", "2014-06-30")],  # 李捷
        668: [("2014-07-01", "2018-03-31")],  # 夏伟东
        351: [("2018-04-01", "2023-03-11")],  # 陈扬勇
    },
    "other:courts": {
        131: [("2013-03-15", "2023-03-11")],  # 周强
    },
    "other:procuratorate": {
        632: [("2013-03-15", "2018-03-17")],  # 曹建明
        403: [("2018-03-18", "2023-03-11")],  # 张军
    },
    "other:military": {
        700: [("2007-10-22", "2012-11-14")],  # 胡锦涛
        333: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 习近平
    },
    "other:military_vice": {
        710: [("2007-10-22", "2012-11-14")],  # 郭伯雄
        709: [("2007-10-22", "2012-11-14")],  # 徐才厚
        333: [("2010-10-18", "2012-11-14")],  # 习近平
        624: [("2012-11-15", "2017-10-24")],  # 范长龙
        621: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 许其亮
        339: [("2017-10-25", "2022-10-22")],  # 张又侠
    },
    "other:ccdi": {
        518: [("2012-11-15", "2017-10-24")],  # 王岐山
        194: [("2017-10-25", "2022-10-22")],  # 赵乐际
    },
    "other:supervision": {
        626: [("2018-03-18", "2023-03-11")],  # 杨晓渡
    },
    "other:union": {
        622: [("2013-03-01", "2018-03-31")],  # 李建国
        173: [("2018-04-01", "2023-03-11")],  # 王东明
    },
    "other:youth": {
        650: [("2013-03-01", "2017-09-30")],  # 秦宜智
        651: [("2018-06-01", "2023-03-11")],  # 贺军科
    },
    "other:women": {
        394: [("2013-10-01", "2023-03-11")],  # 沈跃跃
    },
    "other:literature": {
        359: [("2016-12-01", "2023-03-11")],  # 铁凝
    },
    "other:writers": {
        359: [("2006-11-01", "2021-12-31")],  # 铁凝
    },
    "other:science": {
        406: [("2016-06-01", "2023-03-11")],  # 万钢
    },
    "other:reform": {
        333: [("2013-12-30", "2022-10-22")],  # 习近平
    },
    "other:finance": {
        333: [("2013-12-30", "2022-10-22")],  # 习近平
    },
    "other:foreign": {
        333: [("2013-12-30", "2022-10-22")],  # 习近平
    },
    "other:law": {
        333: [("2013-12-30", "2022-10-22")],  # 习近平
    },
    "other:security": {
        333: [("2013-11-12", "2022-10-22")],  # 习近平
    },
    "other:cyber": {
        333: [("2014-02-27", "2022-10-22")],  # 习近平
    },
    "other:military_civil": {
        333: [("2017-01-22", "2022-10-22")],  # 习近平
    },
    "other:audit": {
        333: [("2018-05-23", "2022-10-22")],  # 习近平
    },
    "other:nsc": {
        626: [("2018-03-18", "2023-03-11")],  # 杨晓渡
    },
    "other:supervision_office": {
        698: [("2022-10-23", "2023-03-11")],  # 李欣然
    },
    "other:supervision_org": {
        699: [("2022-10-23", "2023-03-11")],  # 赵世勇
    },
    "other:education_office": {
        452: [("2018-03-01", "2023-03-11")],  # 陈宝生
    },
    "other:rural_office": {
        202: [("2018-03-01", "2023-03-11")],  # 唐仁健
    },
    "other:writers": {
        359: [("2006-11-01", "2021-12-31")],  # 铁凝
        405: [("2022-01-01", "2023-03-11")],  # 张宏森
    },
    "other:qiaolian": {
        669: [("2013-12-01", "2018-08-31")],  # 林军
        407: [("2018-09-01", "2023-03-11")],  # 万立骏
    },
    "other:disability": {
        670: [("2013-09-01", "2023-03-11")],  # 张海迪
    },
    "other:ccpit": {
        671: [("2013-12-01", "2018-12-31")],  # 姜增伟
        672: [("2019-01-01", "2022-06-30")],  # 高燕
        473: [("2022-07-01", "2023-03-11")],  # 任鸿斌
    },
    "other:redcross": {
        673: [("2013-06-01", "2015-05-31")],  # 华建敏
        474: [("2015-06-01", "2020-05-31")],  # 陈竺
        357: [("2020-06-01", "2023-03-11")],  # 何维
    },
    "other:law_society": {
        674: [("2013-11-01", "2019-03-31")],  # 王乐泉
        475: [("2019-04-01", "2023-03-11")],  # 王晨
    },
    "other:journalists": {
        648: [("2016-11-01", "2021-12-31")],  # 张研农
        476: [("2022-01-01", "2023-03-11")],  # 何平
    },
    "other:friendship": {
        675: [("2013-05-01", "2020-04-30")],  # 李小林
        454: [("2020-05-01", "2023-03-11")],  # 林松添
    },
    "other:military_members": {
        521: [("2007-10-22", "2012-11-14")],  # 梁光烈
        713: [("2007-10-22", "2012-11-14")],  # 陈炳德
        714: [("2007-10-22", "2012-11-14")],  # 李继耐
        715: [("2007-10-22", "2012-11-14")],  # 廖锡龙
        525: [("2007-10-22", "2012-11-14"), ("2012-11-15", "2017-10-24")],  # 常万全
        716: [("2007-10-22", "2012-11-14")],  # 靖志远
        717: [("2007-10-22", "2012-11-14"), ("2012-11-15", "2017-10-24")],  # 吴胜利
        718: [("2012-11-15", "2017-10-24")],  # 房峰辉
        719: [("2012-11-15", "2017-10-24")],  # 张阳
        720: [("2012-11-15", "2017-10-24")],  # 赵克石
        339: [("2012-11-15", "2017-10-24")],  # 张又侠
        721: [("2012-11-15", "2017-10-24")],  # 马晓天
        511: [("2012-11-15", "2017-10-24"), ("2017-10-25", "2022-10-22")],  # 魏凤和
        676: [("2017-10-25", "2022-10-22")],  # 李作成
        409: [("2017-10-25", "2022-10-22")],  # 苗华
        410: [("2017-10-25", "2022-10-22")],  # 张升民
    },
    "other:theater_east": {
        677: [("2017-10-25", "2019-12-31")],  # 刘粤军
        338: [("2020-01-01", "2022-10-22")],  # 何卫东
    },
    "other:theater_south": {
        678: [("2017-10-25", "2021-06-30")],  # 袁誉柏
        416: [("2021-07-01", "2022-10-22")],  # 王秀斌
    },
    "other:theater_west": {
        679: [("2017-10-25", "2021-06-30")],  # 赵宗岐
        680: [("2021-07-01", "2022-10-22")],  # 徐起零
    },
    "other:theater_north": {
        423: [("2017-10-25", "2022-10-22")],  # 李桥铭
    },
    "other:theater_center": {
        681: [("2017-10-25", "2021-06-30")],  # 乙晓光
        423: [("2021-07-01", "2022-10-22")],  # 李桥铭
    },
    "other:army": {
        682: [("2017-10-25", "2021-06-30")],  # 韩卫国
    },
    "other:navy": {
        683: [("2017-10-25", "2021-06-30")],  # 沈金龙
    },
    "other:airforce": {
        684: [("2017-10-25", "2021-06-30")],  # 丁来杭
    },
    "other:rocket": {
        685: [("2017-10-25", "2022-10-22")],  # 周亚宁
    },
    "other:space": {
        686: [("2017-10-25", "2022-10-22")],  # 高津
    },
    "other:education_lead": {
        333: [("2018-03-01", "2022-10-22")],  # 习近平
    },
    "other:rural_lead": {
        333: [("2018-03-01", "2022-10-22")],  # 习近平
    },
    "other:taiwan_lead": {
        333: [("2018-03-01", "2022-10-22")],  # 习近平
    },
    "other:hk_lead": {
        333: [("2018-03-01", "2022-10-22")],  # 习近平
    },
    "other:propaganda_lead": {
        333: [("2018-03-01", "2022-10-22")],  # 习近平
    },
    "congress:law": {
        652: [("2013-03-16", "2018-03-18")],  # 乔晓阳
        653: [("2018-03-19", "2023-03-04")],  # 李飞
    },
    "congress:finance": {
        654: [("2013-03-16", "2018-03-18")],  # 廖晓军
        528: [("2018-03-19", "2023-03-04")],  # 徐绍史
    },
    "congress:foreign": {
        655: [("2013-03-16", "2018-03-18")],  # 傅莹
        656: [("2018-03-19", "2023-03-11")],  # 张业遂
    },
    "congress:ethnic": {
        659: [("2013-03-16", "2018-03-18")],  # 李景田
        602: [("2018-03-19", "2023-03-11")],  # 白春礼
    },
    "congress:supervision_judicial": {
        627: [("2013-03-16", "2018-03-18")],  # 王胜俊
        447: [("2018-03-19", "2023-03-11")],  # 吴玉良
    },
    "congress:education": {
        660: [("2013-03-16", "2018-03-18")],  # 柳斌杰
        83: [("2018-03-19", "2023-03-11")],  # 李学勇
    },
    "congress:overseas": {
        614: [("2013-03-16", "2018-03-18")],  # 白志健
        563: [("2018-03-19", "2023-03-11")],  # 王光亚
    },
    "congress:environment": {
        661: [("2013-03-16", "2018-03-18")],  # 陆浩
        547: [("2018-03-19", "2023-03-11")],  # 高虎城
    },
    "congress:agriculture": {
        662: [("2013-03-16", "2018-03-18")],  # 陈建国
        663: [("2018-03-19", "2023-03-11")],  # 陈锡文
    },
    "congress:social": {
        608: [("2018-03-19", "2023-03-11")],  # 何毅亭
    },
    "cppcc:proposal": {
        657: [("2018-03-16", "2023-03-10")],  # 李智勇
    },
    "cppcc:economy": {
        658: [("2018-03-16", "2023-03-10")],  # 尚福林
    },
    "cppcc:agriculture": {
        79: [("2018-03-16", "2023-03-10")],  # 罗志军
    },
    "cppcc:population": {
        968: [("2018-03-16", "2023-03-12")],  # 李伟，继任决定前一天
    },
    "cppcc:education": {
        529: [("2018-03-16", "2023-03-10")],  # 袁贵仁
    },
    "cppcc:law": {
        664: [("2018-03-16", "2023-03-10")],  # 沈德咏
    },
    "cppcc:ethnic": {
        601: [("2018-03-16", "2023-03-10")],  # 王伟光
    },
    "cppcc:hkmo": {
        141: [("2018-03-16", "2023-03-10")],  # 朱小丹
    },
    "cppcc:foreign": {
        537: [("2018-03-16", "2023-03-10")],  # 楼继伟
    },
    "cppcc:culture": {
        665: [("2018-03-16", "2023-03-10")],  # 宋大涵
    },
    "congress:budget": {
        654: [("2013-03-16", "2018-03-18")],  # 廖晓军
        687: [("2018-03-19", "2023-08-31")],  # 史耀斌
    },
    "congress:legislative": {
        652: [("2013-03-16", "2018-03-18")],  # 乔晓阳
        451: [("2018-03-19", "2023-03-11")],  # 沈春耀
    },
}
POLITBUREAU_17 = [
    700, 701, 516, 702, 703,  # 胡锦涛、吴邦国、温家宝、贾庆林、李长春
    333, 509, 704, 705,  # 习近平、李克强、贺国强、周永康
    706, 674, 707, 518, 517, 708, 620,  # 王刚、王乐泉、王兆国、王岐山、回良玉、刘淇、刘云山
    519, 623, 139, 7, 162, 65,  # 刘延东、李源潮、汪洋、张高丽、张德江、俞正声
    709, 710, 711,  # 徐才厚、郭伯雄、薄熙来
]
for _officer_id in POLITBUREAU_17:
    _periods = POLITICAL_HISTORY["party:politburo"].setdefault(_officer_id, [])
    _period = ("2007-10-22", "2012-11-14")
    if _period not in _periods:
        _periods.insert(0, _period)
CPPCC12 = {
    "cppcc:proposal": {688: [("2013-03-13", "2018-03-15")]},  # 孙淦
    "cppcc:economy": {689: [("2013-03-13", "2018-03-15")]},  # 周伯华
    "cppcc:population": {690: [("2013-03-13", "2018-03-15")]},  # 贾治邦
    "cppcc:education": {691: [("2013-03-13", "2018-03-15")]},  # 张玉台
    "cppcc:law": {692: [("2013-03-13", "2018-03-15")]},  # 孟学农
    "cppcc:ethnic": {693: [("2013-03-13", "2018-03-15")]},  # 朱维群
    "cppcc:hkmo": {
        694: [("2013-03-13", "2016-08-31")],  # 杨崇汇
        695: [("2016-09-01", "2017-03-31")],  # 孙怀山
    },
    "cppcc:foreign": {696: [("2013-03-13", "2018-03-15")]},  # 潘云鹤
    "cppcc:culture": {697: [("2013-03-13", "2018-03-15")]},  # 王太华
}
for inst_id, people in CPPCC12.items():
    for person, periods in people.items():
        for start, end in periods:
            HISTORICAL_LEADERS.setdefault(inst_id, []).append(
                (person, "主任", start, end, "principal")
            )

PARTY_ROLE_PERIODS: dict[int, list[dict]] = {}
for inst_id, people in POLITICAL_HISTORY.items():
    role = {
        "party:politburo_standing": "politburo_standing",
        "party:politburo": "politburo_member",
        "party:secretariat": "secretariat_member",
        "other:military": "military_chair",
        "other:military_vice": "military_vice_chair",
        "other:military_members": "military_member",
    }.get(inst_id)
    if not role:
        continue
    for person, periods in people.items():
        for start, end in periods:
            term = 17 if start < "2012-11-15" else (18 if start < "2017-10-25" else 19)
            PARTY_ROLE_PERIODS.setdefault(person, []).append({
                "role": role,
                "term": term,
                "term_label": {17: "十七届", 18: "十八届", 19: "十九届"}[term],
                "start_date": start,
                "end_date": end,
            })

for inst_id, people in POLITICAL_HISTORY.items():
    for person, periods in people.items():
        title = {
            "party:general_secretary": "总书记",
            "party:central_committee": "中央委员会总书记",
            "party:politburo_standing": "政治局常委",
            "party:politburo": "政治局委员",
            "party:secretariat": "书记处书记",
            "party:discipline": "书记",
            "congress:standing_committee": "委员长",
            "congress:vice_chairs": "副委员长",
            "congress:secretary": "秘书长",
            "cppcc:standing_committee": "主席",
            "cppcc:vice_chairs": "副主席",
            "cppcc:secretary": "秘书长",
            "party:general_office": "主任",
            "party:organization": "部长",
            "party:propaganda": "部长",
            "party:united_front": "部长",
            "party:political_legal": "书记",
            "party:international": "部长",
            "party:cyberspace": "主任",
            "party:taiwan": "主任",
            "party:hongkong": "主任",
            "party:financial": "主任",
            "party:institution": "主任",
            "party:policy_research": "主任",
            "party:people_daily": "社长",
            "party:media_group": "台长",
            "party:school": "校长",
            "party:state_org": "书记",
            "party:taiwan": "主任",
            "party:financial": "主任",
            "party:institution": "主任",
            "party:history": "院长",
            "party:qiushi": "社长",
            "other:courts": "院长",
            "other:procuratorate": "检察长",
            "other:military": "主席",
            "other:military_vice": "副主席",
            "other:ccdi": "书记",
            "other:supervision": "国家监委主任",
            "other:union": "主席",
            "other:youth": "第一书记",
            "other:women": "主席",
            "other:literature": "主席",
            "other:writers": "主席",
            "other:science": "主席",
            "other:reform": "主任",
            "other:finance": "主任",
            "other:foreign": "主任",
            "other:law": "主任",
            "other:security": "主席",
            "other:cyber": "主任",
            "other:military_civil": "主任",
            "other:audit": "主任",
            "other:nsc": "主任",
            "other:supervision_office": "主任",
            "other:supervision_org": "部长",
            "other:education_office": "主任",
            "other:rural_office": "主任",
            "other:writers": "主席",
            "other:qiaolian": "主席",
            "other:disability": "主席",
            "other:ccpit": "会长",
            "other:redcross": "会长",
            "other:law_society": "会长",
            "other:journalists": "主席",
            "other:friendship": "会长",
            "other:military_members": "委员",
            "other:theater_east": "司令员",
            "other:theater_south": "司令员",
            "other:theater_west": "司令员",
            "other:theater_north": "司令员",
            "other:theater_center": "司令员",
            "other:army": "司令员",
            "other:navy": "司令员",
            "other:airforce": "司令员",
            "other:rocket": "司令员",
            "other:space": "司令员",
            "other:education_lead": "组长",
            "other:rural_lead": "组长",
            "other:taiwan_lead": "组长",
            "other:hk_lead": "组长",
            "other:propaganda_lead": "组长",
            "congress:law": "主任委员",
            "congress:finance": "主任委员",
            "congress:foreign": "主任委员",
            "congress:ethnic": "主任委员",
            "congress:supervision_judicial": "主任委员",
            "congress:education": "主任委员",
            "congress:overseas": "主任委员",
            "congress:environment": "主任委员",
            "congress:agriculture": "主任委员",
            "congress:social": "主任委员",
            "cppcc:proposal": "主任",
            "cppcc:economy": "主任",
            "cppcc:agriculture": "主任",
            "cppcc:population": "主任",
            "cppcc:education": "主任",
            "cppcc:law": "主任",
            "cppcc:ethnic": "主任",
            "cppcc:hkmo": "主任",
            "cppcc:foreign": "主任",
            "cppcc:culture": "主任",
            "congress:budget": "主任",
            "congress:legislative": "主任",
        }[inst_id]
        for start, end in periods:
            HISTORICAL_LEADERS.setdefault(inst_id, []).append(
                (person, title, start, end, "principal")
            )

LEADER_META = {    ("government:secretary", 81): {  # 吴政隆
        "rank_override": "vice_national_leader",
        "concurrent_titles": ["国务委员"],
    },
    ("government:state_councillors", 81): {  # 吴政隆
        "concurrent_titles": ["国务院秘书长"],
    },
}
ROLE_LABELS = {
    "politburo_standing": "中央政治局常委",
    "politburo_member": "中央政治局委员",
    "secretariat_member": "中央书记处书记",
    "discipline_secretary": "中央纪委书记",
    "military_chair": "中央军委主席",
    "military_vice_chair": "中央军委副主席",
    "military_member": "中央军委委员",
}


def seat_id_for(inst_id: str, title: str) -> str:
    # 委员长责任从全国人民代表大会迁至其常设机关全国人大常委会。
    # 沿用原 seat_id，避免破坏已发布的 position_uid 与任期 ID。
    if inst_id == "congress:standing_committee" and title == "委员长":
        inst_id = "congress:npc"
    digest = hashlib.sha1(f"{inst_id}|{title}".encode("utf-8")).hexdigest()[:12]
    return f"{inst_id}:seat:{digest}"


def party_roles(officer_id: int, day: str) -> list[dict]:
    out = []
    for period in PARTY_ROLE_PERIODS.get(officer_id, []):
        if period["start_date"] <= day <= period["end_date"]:
            role = period["role"]
            out.append({
                "term": period["term"], "term_label": period["term_label"],
                "role": role, "label": f"{period['term_label']}{ROLE_LABELS[role]}",
                "status": "active",
            })
    if day < "2022-10-23":
        return out
    for role in PARTY_ROLES.get(officer_id, []):
        if officer_id == 410 and role == "politburo_member" and day < "2026-10-29":  # 张升民
            continue
        status = "active"
        transition = MEMBER_STATUS_OVERRIDES.get(officer_id)
        if transition and day >= transition.get("status_date", "9999-12-31"):
            status = transition.get("status", "active")
        if any(item["term"] == 20 and item["role"] == role for item in out):
            continue
        out.append({"term": 20, "term_label": "二十届", "role": role, "label": f"二十届{ROLE_LABELS[role]}", "status": status})
    return out


def label_for(term: dict, kind: str) -> str:
    return f"{term['label']}中央{'候补委员' if kind == 'alternate' else '委员'}"


def committee_at(officer_id: int, day: str) -> dict | None:
    records = MEMBERS.get(officer_id) or []
    if not records:
        return None
    dated = []
    for rec in records:
        start = rec.get("start") or ""
        end = rec.get("end")
        if start and start <= day and (not end or day <= end):
            dated.append(rec)
    if dated:
        rec = sorted(dated, key=lambda r: r["term"])[-1]
        term = next(t for t in TERMS if t["ordinal"] == rec["term"])
        return {
            "term": rec["term"],
            "term_label": term["label"],
            "type": rec["type"],
            "status": "active",
            "label": label_for(term, rec["type"]),
            "status_label": "在任",
        }
    ended = [r for r in records if r.get("end") and r["end"] < day]
    if not ended:
        return None
    rec = sorted(ended, key=lambda r: (r["term"], r["end"]))[-1]
    term = next(t for t in TERMS if t["ordinal"] == rec["term"])
    status = rec.get("status", "term_ended")
    status_label = {
        "expelled": "已开除",
        "retired": "已退休",
        "deceased": "已故",
        "term_ended": "任期结束",
        "resigned": "已辞职",
    }.get(status, "已离任")
    return {
        "term": rec["term"],
        "term_label": term["label"],
        "type": rec["type"],
        "status": status,
        "label": "原" + label_for(term, rec["type"]),
        "status_label": status_label,
    }


def documented_memberships() -> dict:
    memberships = deepcopy(MEMBERS)
    sources = {source["id"]: source for source in COMMITTEE_SOURCES}
    for source_id, ids in COMMITTEE_SOURCE_ORDER.items():
        published = sources[source_id]["published_at"]
        if len(set(ids)) != len(ids):
            raise ValueError(f"Duplicate officer in source {source_id}")
        for ordinal, oid in enumerate(ids, 1):
            kind = "alternate" if source_id == 3 else "member"
            row = next(r for r in memberships[oid] if r["term"] == 20 and r["type"] == kind)
            promotion = source_id >= 4
            if bool(row.get("replacement")) != promotion or (promotion and row["start"] != published):
                raise ValueError(f"Source {source_id} conflicts with membership {oid}")
            ref = {"source_id": source_id, "ordinal": ordinal,
                   "scope": "promotion" if promotion else "election"}
            note = COMMITTEE_REVIEW.get((source_id, oid))
            row.setdefault("evidence", []).append({**ref, "review": note} if note else ref)
            if profile_id := ROSTER_PROFILE_LINKS.get((source_id, oid)):
                row["evidence"].append({"scope": "profile", "source_id": profile_id})
            if promotion:
                alternate = next(r for r in memberships[oid]
                                 if r["term"] == 20 and r["type"] == "alternate")
                if alternate.get("status") != "promoted" or alternate.get("status_date") != published:
                    raise ValueError(f"Source {source_id} conflicts with promotion {oid}")
                alternate.setdefault("evidence", []).append(ref)
    for source_id, decisions in COMMITTEE_DECISIONS.items():
        for status, ids in decisions.items():
            for ordinal, oid in enumerate(ids, 1):
                rows = [r for r in memberships[oid] if r["term"] == 20 and r["status"] == status]
                if len(rows) != 1 or rows[0].get("status_date") != sources[source_id]["published_at"]:
                    raise ValueError(f"Decision {source_id} conflicts with officer {oid}")
                rows[0].setdefault("evidence", []).append({
                    "source_id": source_id, "scope": status, "ordinal": ordinal,
                })
    for notice in COMMITTEE_NOTICES:
        oid = notice["officer_id"]
        rows = [r for r in memberships[oid] if r["term"] == 20 and r.get("review_date")]
        event_date = "2023-08-31" if notice["id"] == 19 else notice["published_at"]
        if len(rows) != 1 or rows[0]["review_date"] != event_date or OFFICERS[oid]["name"] not in notice["title"]:
            raise ValueError(f"Review notice conflicts with officer {oid}")
        rows[0].setdefault("evidence", []).append({
            "source_id": notice["id"], "scope": notice["scope"], "event_date": event_date,
        })
    for officer_id, override in MEMBER_STATUS_OVERRIDES.items():
        for row in memberships.get(officer_id, []):
            if row.get("term") == 20 and override.get("evidence"):
                row.setdefault("evidence", []).extend(override["evidence"])
    for officer_id, (source_id, event_date, locator) in MEMBER_REVIEW_EVIDENCE.items():
        rows = [r for r in memberships.get(officer_id, [])
                if r.get("term") == 20 and r.get("review_date") == event_date]
        if len(rows) != 1:
            raise ValueError(f"Review evidence conflicts with membership {officer_id}")
        rows[0].setdefault("evidence", []).append({
            "source_id": source_id, "scope": "review", "event_date": event_date,
            "locator": locator,
        })
    return memberships


def council_records(inst_id, records):
    """Replace only designated seats, retaining e.g. a ministry's party secretary."""
    days = {source["id"]: source["event_date"] for source in APPOINTMENT_SOURCES}
    days.update({1: COVERAGE_START, 33: "2020-12-08"})
    pending = {k for k in COUNCIL_APPOINTMENTS if k.startswith(inst_id + ":seat:")}
    for record in records:
        seat = seat_id_for(inst_id, record[1])
        if seat not in COUNCIL_APPOINTMENTS:
            yield (*record, {})
        elif seat in pending:
            pending.remove(seat)
            for oid, source, successor, concurrent in COUNCIL_APPOINTMENTS[seat]:
                end = None
                if successor:
                    # The change is effective on the decision date. Death includes that day.
                    end = (date.fromisoformat(days[successor]) - timedelta(days=int(successor != 33))).isoformat()
                    if days[source] > end:
                        raise ValueError(f"Reversed dates for {seat} / {oid}")
                yield (oid, record[1], days[source], end, record[4], {
                    "source_id": source, "end_source_id": successor, "is_concurrent": concurrent,
                    "historical_title": HISTORICAL_TITLES.get((seat, source)),
                })
    if pending:
        raise ValueError(f"Missing published seat {pending}")


def registered_sources():
    """Keep supplementary citations in the same ID space as the original registry."""
    existing = [s for s in DATASET["sources"] if "term20_registry_id" not in s]
    ids = {s["id"] for s in existing}
    urls = {s.get("url") for s in existing}
    columns = ("publisher", "title", "url", "published_at", "retrieved_at", "source_type")
    for entry in TERM20_FACTS.get("source_entries", []):
        sid, url = entry["source_id"], entry["url"]
        if (type(sid) is not int or not 0 < sid <= 2**31 - 1 or sid in ids
                or not all(isinstance(entry.get(k), str) and entry[k].strip() for k in columns)
                or "locator" in entry):
            raise ValueError("信源编号重复或登记字段不完整，请将原文位置写入引用记录")
        address = urlsplit(url)
        if (not url.startswith("https://") or not address.hostname or address.username is not None
                or url in urls or any(c.isspace() for c in url)):
            raise ValueError("信源需要未重复的 HTTPS 原文链接")
        verified = entry.get("verified", False)
        if (type(verified) is not bool or entry["source_type"] not in {"official", "official_media", "unverified"}
                or (verified and (entry["source_type"] == "unverified"
                                  or "wikipedia.org" in address.hostname))):
            raise ValueError("已核验信源须为官方或官方媒体原文")
        published, retrieved = entry["published_at"], entry["retrieved_at"]
        if (any(date.fromisoformat(d).isoformat() != d for d in (published, retrieved))
                or published > retrieved):
            raise ValueError("请检查发布日期和查阅日期")
        ids.add(sid)
        urls.add(url)
        yield {"id": sid, **{k: entry[k] for k in columns}, "term20_registry_id": entry["id"],
               "confidence": "verified" if verified else "provisional"}


def build() -> dict:
    new_after_2023 = {"government:data", "government:financial_regulator"}
    team_meta = {
        "party": {"label": "党中央", "short": "党中央", "color": "#c8492f"},
        "congress": {"label": "全国人大", "short": "人大", "color": "#4d7ea8"},
        "president": {"label": "国家主席", "short": "国家主席", "color": "#b8553f"},
        "government": {"label": "国务院", "short": "国务院", "color": "#b08a4a"},
        "military": {"label": "中央军委", "short": "军委", "color": "#8d7bb0"},
        "cppcc": {"label": "全国政协", "short": "政协", "color": "#5c8a76"},
        "other": {"label": "其他中央机构", "short": "其他", "color": "#8d7bb0"},
    }
    institutions = []
    for (inst_id, parent, team, group, kind, name, short, rank, level, sort, leaders) in INSTITUTIONS:
        historical = HISTORICAL_LEADERS.get(inst_id, [])
        if (
            not historical
            and team == "government"
            and leaders
            and leaders[0][2] == "2023-03-12"
            and inst_id not in new_after_2023
        ):
            historical = [
                (person, title, CENTRAL_START, "2023-03-11", seat_type)
                for (person, title, _start, _end, seat_type) in leaders
            ]
        resolved = []
        for person, title, start, end, seat_type, evidence in council_records(inst_id, historical + leaders):
            meta = LEADER_META.get((inst_id, person), {})
            resolved.append({
                "name": OFFICERS[person]["name"],
                **evidence,
                "title": title,
                "seat_id": seat_id_for(inst_id, title),
                "is_plural": seat_id_for(inst_id, title) in PLURAL_SEATS,
                "start_date": start,
                "end_date": end,
                "seat_type": seat_type,
                "central_committee": committee_at(person, "2023-03-11"),
                "party_roles": party_roles(person, start),
                "primary_post": PRIMARY_POSTS.get(person),
                "officer_id": person,
                "rank_override": meta.get("rank_override"),
                "concurrent_titles": meta.get("concurrent_titles", []),
                # Field-level review corrections must win over the seed tuple,
                # including end_date and end_source_id.
                **REVIEWED_LEADERS.get((inst_id, person, start), {}),
            })
        required = (
            inst_id not in {"party:central_committee", "other:military_joint_command"}
            and not (inst_id.startswith("other:supervision_") and inst_id not in {"other:supervision"})
        )
        if team == "cppcc":
            # Coverage asks for a principal only where this batch actually
            # collects one; support units keep an explicit pending note instead
            # of turning the whole team red for uncollected office directors.
            required = (
                inst_id in CPPCC_PRINCIPAL_REQUIRED
                and not cppcc_meta(inst_id, group, kind).get("hidden")
            )
        if team == "congress":
            # 全国人民代表大会本身没有单一正职；委员长会议是合议机构，
            # 临时机构不进入正职覆盖率。只对确有负责人的常设节点计 coverage。
            required = inst_id in NPC_PRINCIPAL_REQUIRED
        clean = [
            item for item in resolved
            if not (item["end_date"] and item["start_date"] > item["end_date"])
        ]
        normalized = []
        seen_tenures = {}
        for item in clean:
            key = (item["officer_id"], item["seat_id"])
            previous = seen_tenures.get(key)
            if previous is not None:
                if previous["end_date"] is None:
                    continue
                if item["start_date"] <= previous["end_date"]:
                    if item["end_date"] is None or item["end_date"] > previous["end_date"]:
                        previous["end_date"] = item["end_date"]
                    continue
            normalized.append(item)
            seen_tenures[key] = item
        resolved = normalized
        section = None
        if team == "other" and group == "military":
            section = MILITARY_SECTION_OVERRIDES.get(inst_id, MILITARY_SECTIONS[kind])
        institutions.append({
            "id": inst_id,
            "parent_id": parent,
            "team": team,
            "group_type": group,
            "institution_type": kind,
            "name": name,
            "short_name": short,
            "institution_rank": rank,
            "level": level,
            "sort_order": sort,
            **({"section": section,
                "section_order": MILITARY_SECTION_ORDER[section]}
               if team == "other" and group == "military" else {}),
            "created_at": INSTITUTION_CREATED.get(inst_id),
            **({"creation_source_id": REFORM_SOURCE["id"], "inaugurated_at": "2018-04-16"}
               if inst_id in REFORM_MINISTRIES else {}),
            "valid_from": CPPCC_VALID_FROM.get(
                inst_id,
                INSTITUTION_CREATED.get(inst_id, TEAM_DEFAULT_START.get(team, COVERAGE_START)),
            ),
            "valid_to": INSTITUTION_VALID_TO.get(inst_id),
            "status": INSTITUTION_STATUS.get(inst_id, "active"),
            "party_category": PARTY_CATEGORY.get(inst_id),
            "aliases": (CPPCC_ALIASES.get(inst_id, []) if team == "cppcc"
                        else PARTY_ALIASES.get(inst_id, [])),
            # Not having a field-specific source is not verification. Only an
            # explicitly reviewed institution keeps the stronger label.
            "verification_status": PARTY_VERIFICATION.get(inst_id, "provisional"),
            "leaders": resolved,
            "leader": resolved[0] if resolved else None,
            "principal_required": required,
            **(cppcc_meta(inst_id, group, kind) if team == "cppcc" else {}),
            **(npc_meta(inst_id, group, kind) if team == "congress" else {}),
            **({"description": NPC_DESCRIPTIONS[inst_id]}
               if team == "congress" and inst_id in NPC_DESCRIPTIONS else {}),
        })
    cppcc_items = [item for item in institutions if item["team"] == "cppcc"]
    cppcc_real = [
        item for item in cppcc_items
        if item["institution_type"] != "group" and not item["institution_type"].endswith("_group")
    ]

    def cppcc_group_count(group_key: str) -> int:
        return sum(1 for item in cppcc_items if item["group_type"] == group_key)

    visible_cppcc = [item for item in cppcc_items if not item.get("hidden")]
    visible_cppcc_real = [item for item in cppcc_real if not item.get("hidden")]
    hidden_cppcc = [item for item in cppcc_items if item.get("hidden")]
    hidden_cppcc_real = [
        item for item in hidden_cppcc
        if item["institution_type"] != "group" and not item["institution_type"].endswith("_group")
    ]
    cppcc_full_counts = {
        "leadership": sum(
            1 for item in cppcc_items
            if item.get("counted") and item["group_type"] == "cppcc_leadership"
        ),
        "deliberative": sum(
            1 for item in cppcc_items
            if item.get("counted") and item["group_type"] == "cppcc_deliberative"
        ),
        "committees": cppcc_group_count("cppcc_committee"),
        "general_office": sum(
            1 for item in cppcc_items
            if item.get("counted") and item["group_type"] == "cppcc_general_office"
        ),
        "office_internal": sum(
            1 for item in cppcc_items
            if item.get("counted") and item["group_type"] in {
                "cppcc_office_general", "cppcc_office_committee_service",
                "cppcc_office_party_service",
            }
        ),
        "office_general": cppcc_group_count("cppcc_office_general"),
        "office_committee_offices": cppcc_group_count("cppcc_office_committee_service"),
        "office_party_service": cppcc_group_count("cppcc_office_party_service"),
        "public_institutions": cppcc_group_count("cppcc_public_institution"),
        "enterprises": cppcc_group_count("cppcc_enterprise"),
        "standing_total": sum(1 for item in cppcc_real if item.get("counted")),
        "budget_other_groups": cppcc_group_count("cppcc_budget_other"),
        "party_organizations": cppcc_group_count("cppcc_party_organization"),
        "temporary": cppcc_group_count("cppcc_temporary"),
        "nodes_total": len(cppcc_real),
    }
    cppcc_full_counts["party_organizations_with_office_committee"] = (
        cppcc_full_counts["party_organizations"]
        + sum(1 for item in cppcc_items if item.get("party_organization")
              and item["group_type"] != "cppcc_party_organization")
    )
    cppcc_counts = {
        "leadership": sum(
            1 for item in visible_cppcc
            if item.get("counted") and item["group_type"] == "cppcc_leadership"
        ),
        "deliberative": sum(
            1 for item in visible_cppcc
            if item.get("counted") and item["group_type"] == "cppcc_deliberative"
        ),
        "committees": sum(1 for item in visible_cppcc if item["group_type"] == "cppcc_committee"),
        "general_office": sum(
            1 for item in visible_cppcc
            if item.get("counted") and item["group_type"] == "cppcc_general_office"
        ),
        "public_institutions": sum(
            1 for item in visible_cppcc if item["group_type"] == "cppcc_public_institution"
        ),
        "enterprises": sum(
            1 for item in visible_cppcc if item["group_type"] == "cppcc_enterprise"
        ),
        "standing_total": sum(1 for item in visible_cppcc_real if item.get("counted")),
        "budget_other_groups": sum(
            1 for item in visible_cppcc if item["group_type"] == "cppcc_budget_other"
        ),
        "nodes_total": len(visible_cppcc_real),
        "groups_total": sum(1 for item in visible_cppcc if item["institution_type"] == "group"),
        "hidden_nodes": len(hidden_cppcc_real),
        "hidden_group_nodes": sum(
            1 for item in hidden_cppcc if item["institution_type"] == "group"
        ),
    }
    team_note = deepcopy(CPPCC_TEAM_NOTE)
    team_note["counts"] = cppcc_counts
    team_note["full_counts"] = cppcc_full_counts
    source_lookup = {source["id"]: source for source in DATASET["sources"]}
    source_lookup.update({source["id"]: source for source in CPPCC_SOURCES})
    team_note["sources"] = [
        {key: source_lookup[source_id].get(key)
         for key in ("id", "publisher", "title", "url", "published_at", "source_type")}
        for source_id in CPPCC_SCOPE_SOURCE_IDS if source_id in source_lookup
    ]
    team_notes = {"cppcc": team_note}

    npc_items = [item for item in institutions if item["team"] == "congress"]
    npc_real = [
        item for item in npc_items
        if item["institution_type"] != "group" and not item["institution_type"].endswith("_group")
    ]
    visible_npc = [item for item in npc_items if not item.get("hidden")]
    visible_npc_real = [item for item in npc_real if not item.get("hidden")]
    hidden_npc = [item for item in npc_items if item.get("hidden")]
    hidden_npc_real = [
        item for item in hidden_npc
        if item["institution_type"] != "group" and not item["institution_type"].endswith("_group")
    ]

    def npc_real_group_count(group_key: str, items: list[dict] | None = None) -> int:
        return sum(1 for item in (npc_real if items is None else items)
                   if item["group_type"] == group_key)

    npc_full_counts = {
        "authority": sum(1 for item in npc_real if item["group_type"] == "npc_authority"),
        "standing_committee": sum(1 for item in npc_real if item["group_type"] == "npc_standing"),
        "leadership_positions": npc_real_group_count("npc_leadership"),
        "chairpersons_meeting": npc_real_group_count("npc_meeting"),
        "special_committees": npc_real_group_count("npc_committee"),
        "credentials_review": npc_real_group_count("npc_special"),
        "general_office": npc_real_group_count("npc_office"),
        "working_bodies": npc_real_group_count("npc_working"),
        "standing_total": sum(1 for item in npc_real if item.get("counted")),
        "temporary": npc_real_group_count("npc_temporary"),
        "nodes_total": len(npc_real),
    }
    npc_counts = {
        "authority": sum(
            1 for item in visible_npc_real if item["group_type"] == "npc_authority"
        ),
        "standing_committee": sum(
            1 for item in visible_npc_real if item["group_type"] == "npc_standing"
        ),
        "leadership_positions": npc_real_group_count("npc_leadership", visible_npc_real),
        "special_committees": npc_real_group_count("npc_committee", visible_npc_real),
        "credentials_review": npc_real_group_count("npc_special", visible_npc_real),
        "general_office": npc_real_group_count("npc_office", visible_npc_real),
        "working_bodies": npc_real_group_count("npc_working", visible_npc_real),
        "standing_total": sum(1 for item in visible_npc_real if item.get("counted")),
        "nodes_total": len(visible_npc_real),
        "groups_total": sum(1 for item in visible_npc if item["institution_type"] == "group"),
        "hidden_nodes": len(hidden_npc_real),
        "hidden_group_nodes": sum(
            1 for item in hidden_npc if item["institution_type"] == "group"
        ),
    }
    npc_team_note = deepcopy(NPC_TEAM_NOTE)
    npc_team_note["counts"] = npc_counts
    npc_team_note["full_counts"] = npc_full_counts
    source_lookup.update({source["id"]: source for source in REVIEWED_SOURCES})
    npc_team_note["sources"] = [
        {key: source_lookup[source_id].get(key)
         for key in ("id", "publisher", "title", "url", "published_at", "source_type")}
        for source_id in NPC_SCOPE_SOURCE_IDS if source_id in source_lookup
    ]
    team_notes["congress"] = npc_team_note

    team_items = {}
    for team, meta in team_meta.items():
        items = [i for i in institutions if i["team"] == team]
        actual = [i for i in items if i["institution_type"] not in {"group"} and not i["institution_type"].endswith("_group")]
        if team == "cppcc":
            count = sum(
                1 for i in actual
                if not i.get("hidden") and i.get("counted", True)
            )
        elif team == "congress":
            count = sum(
                1 for i in actual
                if not i.get("hidden") and i.get("counted", True)
            )
        else:
            count = len(actual)
        team_items[team] = {**meta, "count": count, "institutions": items}
    return {
        "as_of": "2023-03-11",
        "coverage_start": COVERAGE_START,
        "team_coverage": {
            "government": {"start": "2012-11-08", "end": "2026-12-24", "status": "partial"},
            "party": {"start": "2012-11-08", "end": "2026-12-24", "status": "partial"},
            "congress": {"start": "2012-11-08", "end": "2026-12-24", "status": "partial"},
            "president": {"start": "2012-11-08", "end": "2026-12-24", "status": "partial"},
            "military": {"start": "2012-11-08", "end": "2026-12-24", "status": "partial"},
            "cppcc": {"start": "2012-11-08", "end": "2026-12-24", "status": "partial"},
            "other": {"start": "2012-11-08", "end": "2026-12-24", "status": "partial"},
        },
        "terms": TERMS,
        "term_composition": TERM_COMPOSITION,
        "team_notes": team_notes,
        "term20_seat_aliases": TERM20_SEAT_ALIASES,
        "term20_sources": [*TERM20_SOURCES, *registered_sources()],
        "term20_facts": {**{k: v for k, v in TERM20_FACTS.items()
                            if k != "source_entries" and (v or k not in {
                                "position_changes", "committee_terms", "committee_actions", "field_evidence"})},
            "committee_terms": [*historical_committee_facts()[0], *TERM20_FACTS.get("committee_terms", [])],
            "committee_actions": [*historical_committee_facts()[1], *TERM20_FACTS.get("committee_actions", [])],
            "documents": TERM20_DOCUMENTS, "organization_relations": [
            *term20_relations(institutions, PROVINCES), *TERM20_FACTS["organization_relations"]
        ]},
        "teams": team_items,
        "institutions": institutions,
        "memberships": documented_memberships(),
        "unlinked_roster": UNLINKED,
        "additional_officers": COUNCIL_OFFICERS,
        "officer_corrections": COUNCIL_CORRECTIONS,
        "reviewed_tenures": REVIEWED_TENURES,
        "appointment_sources": [
            {**s, "retrieved_at": "2026-12-23"} for s in REVIEWED_SOURCES
        ] + [
            {**s, "retrieved_at": s.get("retrieved_at", "2026-12-19")} for s in [
                *CPPCC_SOURCES, *COUNCIL_PROFILES, REFORM_SOURCE,
                *({**a, "confidence": "verified", "source_type": (
                    "official_media" if a["publisher"] in ("新华网", "人民网", "人民日报") else "official"
                )} for a in APPOINTMENT_SOURCES),
            ]
        ],
        "committee_sources": [
            {**source, "source_type": "official_media" if source["publisher"] in ("新华网", "人民网", "华龙网", "中国网", "人民日报海外版", "中国经济网", "中国军网（青岛新闻网转载）") else "official",
             "retrieved_at": source.get("retrieved_at", "2026-12-19"), "confidence": "verified"}
            for source in COMMITTEE_SOURCES + HISTORICAL_SOURCES + [
                {k: v for k, v in notice.items() if k not in ("scope", "officer_id", "refs")}
                for notice in COMMITTEE_NOTICES + HISTORICAL_NOTICES + PROFILE_SOURCES
            ]
        ],
        "party_roles": {
            oid: party_roles(oid, "2026-10-29") for oid in PARTY_ROLES
        },
    }


def sql_value(value) -> str:
    if value is None:
        return "NULL"
    if isinstance(value, int):
        return str(value)
    return "'" + str(value).replace("'", "''") + "'"


def write_sql(data: dict) -> None:
    lines = [
        "-- 中央机构第一批：2022-10-23 至 2026-10-29",
        "-- 由 scripts/build_central.py 生成；JSON 演示数据同步落库。",
        "CREATE TABLE IF NOT EXISTS polvis.central_institutions (",
        "  id text PRIMARY KEY, parent_id text, team text NOT NULL,",
        "  group_type text NOT NULL, institution_type text NOT NULL,",
        "  name text NOT NULL, short_name text, institution_rank text,",
        "  level integer, sort_order integer",
        ");",
        "CREATE TABLE IF NOT EXISTS polvis.central_committee_terms (",
        "  ordinal integer PRIMARY KEY, label text, start_date date, end_date date",
        ");",
        "CREATE TABLE IF NOT EXISTS polvis.central_committee_memberships (",
        "  id bigserial PRIMARY KEY, officer_id bigint NOT NULL, officer_name text NOT NULL, term integer NOT NULL,",
        "  member_type text NOT NULL, start_date date, end_date date,",
        "  status text, status_date date,",
        "  UNIQUE (officer_id, term, member_type)",
        ");",
        "DELETE FROM polvis.central_institutions;",
        "DELETE FROM polvis.central_committee_terms;",
        "DELETE FROM polvis.central_committee_memberships;",
    ]
    for term in data["terms"]:
        lines.append(
            "INSERT INTO polvis.central_committee_terms (ordinal,label,start_date,end_date) VALUES ("
            + ",".join(sql_value(term[k]) for k in ("ordinal", "label", "start", "end")) + ");"
        )
    for inst in data["institutions"]:
        lines.append(
            "INSERT INTO polvis.central_institutions (id,parent_id,team,group_type,institution_type,name,short_name,institution_rank,level,sort_order) VALUES ("
            + ",".join(sql_value(inst.get(k)) for k in (
                "id", "parent_id", "team", "group_type", "institution_type",
                "name", "short_name", "institution_rank", "level", "sort_order",
            )) + ");"
        )
    seen = set()
    for officer_id, records in data["memberships"].items():
        for rec in records:
            key = (officer_id, rec["term"], rec["type"])
            if key in seen:
                continue
            seen.add(key)
            status_date = rec.get("end") if rec.get("status") != "active" else None
            lines.append(
                "INSERT INTO polvis.central_committee_memberships (officer_id,officer_name,term,member_type,start_date,end_date,status,status_date) VALUES ("
                + ",".join(sql_value(v) for v in (
                    officer_id, OFFICERS[officer_id]["name"], rec["term"], rec["type"], rec.get("start"),
                    rec.get("end"), rec.get("status"), status_date,
                )) + ");"
            )
    write_bytes_atomic(
        ROOT / "infra" / "initdb" / "04_central.sql",
        ("\n".join(lines) + "\n").encode("utf-8"),
    )


if __name__ == "__main__":
    data = build()
    target = ROOT / "backend" / "app" / "data" / "central.json"
    write_json_atomic(target, data)
    write_sql(data)
    print("wrote", target, "institutions", len(data["institutions"]))
