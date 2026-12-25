"""Materialize the eight provincial government acting chains since late 2015.

Each completed chain has three factual stages:

1. the incumbent's substantive tenure ends when the legislature accepts the
   resignation or the transfer decision takes effect;
2. a new person holds the same substantive-rank seat as ``is_acting=true``
   with an explicit "代..." title from the legislature's decision;
3. after election by the provincial people's congress, that person starts a
   substantive tenure with ``is_acting=false``.

The eighth chain (Jiangxi) is still at stage 2 at the coverage cutoff.
Existing tenure IDs are kept: the published record becomes the substantive
stage and a new ID is appended for the earlier acting stage.  The script is
idempotent and uses atomic publication.  Run the canonical central importer
afterwards to restore its generated tenure ordering.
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
    sid: int, source_type: str, publisher: str, title: str, url: str,
    published_at: str, event_date: str | None = None,
) -> dict:
    row = {
        "id": sid, "source_type": source_type, "confidence": "verified",
        "publisher": publisher, "title": title, "url": url,
        "published_at": published_at, "retrieved_at": RETRIEVED,
    }
    if event_date is not None:
        row["event_date"] = event_date
    return row


# IDs 1693–1718 were free when this migration was written.  Investigation
# sources #10, #11, #12, #54 and #56 already existed and are reused.
SOURCE_ROWS = [
    _source(
        1693, "official", "中央纪委监察部网站",
        "吴玉良：四川省省长魏宏涉嫌严重违纪正在反省思过",
        "https://www.ccdi.gov.cn/yaowen/201601/t20160115_139886.html",
        "2016-01-15",
    ),
    _source(
        1694, "official", "中央纪委国家监委网站",
        "山西省委副书记、省长金湘军接受中央纪委国家监委纪律审查和监察调查",
        "https://www.ccdi.gov.cn/scdcn/zggb/zjsc/202504/t20250412_416626.html",
        "2025-04-12",
    ),
    _source(
        1695, "official", "中央纪委国家监委网站",
        "广西壮族自治区党委副书记、自治区政府主席蓝天立接受中央纪委国家监委纪律审查和监察调查",
        "https://m.ccdi.gov.cn/content/3a/4a/121569.html",
        "2025-05-16",
    ),
    _source(
        1696, "official_media", "人民政协网",
        "于伟国代理福建省长职务 五中全会后省部高官密集调整",
        "https://www.rmzxw.com.cn/c/2015-11-27/635177.shtml",
        "2015-11-27", "2015-11-26",
    ),
    _source(
        1697, "official", "四川省人民政府",
        "尹力任四川省副省长、代理省长",
        "https://www.sc.gov.cn/10462/10464/10797/2016/1/22/10366077.shtml",
        "2016-01-22", "2016-01-22",
    ),
    _source(
        1698, "official_media", "人民网",
        "王东峰任天津市代市长",
        "https://renshi.people.com.cn/n1/2016/0914/c139617-28717036.html",
        "2016-09-14", "2016-09-14",
    ),
    _source(
        1699, "official", "中国政府网",
        "卢东亮任山西省代省长",
        "https://www.gov.cn/lianbo/difang/202506/content_7026340.htm",
        "2025-06-03", "2025-06-03",
    ),
    _source(
        1700, "official", "广西壮族自治区人民政府",
        "自治区十四届人大常委会第十七次会议闭幕 决定任命韦韬为自治区副主席、代理自治区主席",
        "https://www.gxzf.gov.cn/html/szyw/t21580588.shtml",
        "2025-07-04", "2025-07-03",
    ),
    _source(
        1701, "official", "内蒙古自治区人民政府",
        "包钢代理内蒙古自治区人民政府主席",
        "https://www.nmg.gov.cn/zwgk/ldhd/bgn/202510/t20251013_2801833.html",
        "2025-10-13", "2025-10-13",
    ),
    _source(
        1702, "official_media", "新京报",
        "陈新武任重庆市代市长",
        "https://m.bjnews.com.cn/detail/1785494409129634.html",
        "2026-07-31", "2026-07-31",
    ),
    _source(
        1703, "official", "江西省人民政府",
        "省十四届人大常委会第二十六次会议举行 决定任命陈永奇为省人民政府副省长、代理省长",
        "https://jiangxi.gov.cn/jxsrmzf/cyqhdbd/pc/content/2120732114115166208/content_2120732114115166208.html",
        "2026-11-12", "2026-11-11",
    ),
    _source(
        1704, "official_media", "人民网",
        "福建省十二届人大常委会第十八次会议举行 尤权主持",
        "https://cpc.people.com.cn/n/2015/1104/c117005-27776570.html",
        "2015-11-04", "2015-11-04",
    ),
    _source(
        1705, "official", "山西省人民政府",
        "省十四届人大常委会举行第二十次会议",
        "https://www.shanxi.gov.cn/ywdt/sxyw/202504/t20250424_9819395.shtml",
        "2025-04-24", "2025-04-24",
    ),
    _source(
        1706, "official_media", "新华网广西频道",
        "蓝天立因涉嫌严重违纪违法辞去广西壮族自治区主席职务",
        "https://www.gx.news.cn/20250530/1cfda4ba1f0b47fbae2f0ceda63464e1/c.html",
        "2025-05-30", "2025-05-30",
    ),
    _source(
        1707, "official", "内蒙古人大",
        "内蒙古自治区人民代表大会常务委员会关于接受王莉霞因涉嫌严重违纪违法辞去内蒙古自治区人民政府主席职务的决定",
        "https://www.nmgrd.gov.cn/zyfbx/jyjdx/202509/t20250904_444111.html",
        "2025-09-04", "2025-09-05",
    ),
    _source(
        1708, "official", "重庆人大",
        "重庆市人民代表大会常务委员会关于接受胡衡华辞职的决定",
        "https://www.cqrd.gov.cn/web/article/1509491377876463616/web/content_1509491377876463616.html",
        "2026-05-28", "2026-05-28",
    ),
    _source(
        1709, "official_media", "江西人大新闻网",
        "江西省人民代表大会常务委员会关于接受叶建春辞去江西省人民政府省长职务的请求的决定",
        "https://jxrd.jxnews.com.cn/system/2026/11/11/031287612.shtml",
        "2026-09-23", "2026-09-24",
    ),
    _source(
        1710, "official", "福建人大网",
        "福建省第十二届人民代表大会第四次会议公告",
        "https://fjrd.gov.cn/ct/66-110498",
        "2016-04-14", "2016-01-15",
    ),
    _source(
        1711, "official", "四川省人民政府",
        "尹力当选为四川省人民政府省长",
        "https://www.sc.gov.cn/10462/10605/13622/13624/2016/1/30/10367069.shtml",
        "2016-01-30", "2016-01-29",
    ),
    _source(
        1712, "official_media", "人民网",
        "王东峰当选天津市市长（图/简历）",
        "https://politics.people.com.cn/n1/2016/1106/c1001-28838839.html",
        "2016-11-06", "2016-11-06",
    ),
    _source(
        1713, "official", "山西日报（山西省人民政府网）",
        "卢东亮当选山西省省长",
        "https://sxszfzgzb.shanxi.gov.cn/ywdt/gbzx/snyw/202506/t20250616_9874793.shtml",
        "2025-06-16", "2025-06-16",
    ),
    _source(
        1714, "official_media", "人民网",
        "韦韬当选广西壮族自治区主席",
        "https://politics.people.com.cn/n1/2025/0718/c1001-40524991.html",
        "2025-07-18", "2025-07-18",
    ),
    _source(
        1715, "official", "内蒙古自治区人民政府",
        "内蒙古自治区十四届人大四次会议召开 王伟中当选自治区人大常委会主任 包钢当选自治区人民政府主席",
        "https://www.nmg.gov.cn/zwgk/ldhd/dq/202510/t20251020_2804616.html",
        "2025-10-20", "2025-10-18",
    ),
    _source(
        1716, "official_media", "光明网",
        "陈新武当选重庆市市长",
        "https://m.gmw.cn/toutiao/2026-08/19/content_38951766.htm",
        "2026-08-19", "2026-08-19",
    ),
    _source(
        1717, "official_media", "人民网",
        "孙春兰不再兼任天津市委书记 黄兴国代理书记职务",
        "https://politics.people.com.cn/n/2014/1230/c70731-26302587.html",
        "2014-12-30", "2014-12-30",
    ),
    _source(
        1718, "official_media", "人民网",
        "天津市委主要负责同志职务调整 李鸿忠任天津市委书记",
        "https://politics.people.com.cn/n/2016/0913/c1001-28712958.html",
        "2016-09-13", "2016-09-13",
    ),
]


def _investigation(
    role: str, system: str, authority: str, measure: str, wording: str,
    remarks: str,
) -> dict:
    return {
        "role_at_announcement": role,
        "system": system,
        "level": "中管干部",
        "authority": authority,
        "measure": measure,
        "wording": wording,
        "active_surrender_announced": False,
        "remarks": remarks,
    }


def _set_event(
    events: dict[int, dict], eid: int, officer_id: int, name: str, date: str,
    title: str, description: str, source_id: int, sources: dict[int, dict],
    locator: str, investigation: dict,
) -> None:
    event = {
        "id": eid, "officer_id": officer_id, "event_type": "under_investigation",
        "event_date": date, "title": title, "description": description,
        "source_url": sources[source_id]["url"],
        "source_title": sources[source_id]["title"], "verified": True,
        "source_id": source_id, "source_locator": locator,
        "investigation": _investigation(**investigation),
    }
    existing = events.get(eid)
    if existing is not None:
        # These three legacy rows carried placeholder dates and weak sources.
        if existing["officer_id"] != officer_id:
            raise ValueError(f"Event #{eid} belongs to another officer")
    events[eid] = event


def apply(data: dict) -> dict:
    sources = {row["id"]: row for row in data["sources"]}
    for row in SOURCE_ROWS:
        existing = sources.get(row["id"])
        if existing is not None and existing != row:
            # A previous run stored a handful of these over plain HTTP.  Keep
            # the official rows eligible as verified evidence after upgrading
            # the transport only; every other field must match exactly.
            upgraded = {**existing, "url": existing.get("url", "").replace("http://", "https://", 1)}
            if upgraded != row:
                raise ValueError(f"Conflicting source #{row['id']}")
        if existing is None and any(s.get("url") == row["url"] for s in sources.values()):
            raise ValueError(f"Duplicate source URL: {row['url']}")
        sources[row["id"]] = row

    people = {row["id"]: row for row in data["officers"]}
    expected = {
        105: "苏树林", 176: "魏宏", 9: "黄兴国", 34: "金湘军",
        156: "蓝天立", 41: "王莉霞", 165: "胡衡华", 113: "叶建春",
        103: "于伟国", 3: "尹力", 12: "王东峰", 250: "卢东亮",
        272: "韦韬", 252: "包钢", 275: "陈新武", 265: "陈永奇",
        8: "孙春兰", 10: "李鸿忠", 13: "张国清",
    }
    for oid, name in expected.items():
        if people[oid]["name"] != name:
            raise ValueError(f"Unexpected officer #{oid}")

    tenures = {row["id"]: row for row in data["tenures"]}

    def end_substantive(tid: int, officer_id: int, end: str, source_id: int, locator: str) -> None:
        row = tenures[tid]
        if row["officer_id"] != officer_id:
            raise ValueError(f"Unexpected owner of tenure #{tid}")
        row.update(end_date=end, end_precision="day", end_source_id=source_id,
                   end_source_locator=locator)

    def make_acting(
        tid: int, officer_id: int, position_id: int, region_code: str, title: str,
        start: str, end: str | None, source_id: int, end_source_id: int | None,
        locator: str, note: str,
    ) -> None:
        row = {
            "officer_id": officer_id, "position_id": position_id,
            "region_code": region_code, "category": "government",
            "title": title, "start_date": start, "end_date": end,
            "start_precision": "day", "end_precision": "day" if end else None,
            "is_acting": True, "is_concurrent": False, "is_plural": False,
            "rank_level": "provincial_principal", "end_reason": None,
            "end_reason_detail": None,
            "appointment_basis": "本级人大常委会决定任命副职并决定代理政府正职",
            "verified": True, "notes": note, "id": tid,
            "source_id": source_id, "source_locator": locator,
        }
        if end_source_id is not None:
            row.update(end_source_id=end_source_id,
                       end_source_locator="本级人民代表大会选举产生新的政府正职，结束代理。")
        existing = tenures.get(tid)
        if existing is not None and existing != row:
            raise ValueError(f"Conflicting acting tenure #{tid}")
        if existing is None:
            tenures[tid] = row

    # -- original substantive tenures: end on resignation, not on the date the
    #    investigation was announced -----------------------------------------
    end_substantive(223, 105, "2015-11-03", 1704,
                    "会议决定接受苏树林辞去福建省人民政府省长职务的请求。")
    end_substantive(401, 176, "2016-01-21", 1697,
                    "会议决定接受魏宏辞去四川省人民政府省长职务；同日决定尹力为代理省长。")
    end_substantive(35, 9, "2016-09-13", 1698,
                    "决定接受黄兴国辞去天津市市长职务；同日决定王东峰为代理市长。")
    end_substantive(561, 34, "2025-04-23", 1705,
                    "会议表决通过关于金湘军因涉嫌严重违纪违法辞去山西省人民政府省长职务的决定。")
    end_substantive(357, 156, "2025-05-29", 1706,
                    "会议决定接受蓝天立因涉嫌严重违纪违法辞去广西壮族自治区主席职务。")
    end_substantive(74, 41, "2025-09-04", 1707,
                    "会议决定接受王莉霞因涉嫌严重违纪违法辞去内蒙古自治区人民政府主席职务。")
    end_substantive(388, 165, "2026-05-27", 1708,
                    "会议决定接受胡衡华辞去重庆市人民政府市长职务。")
    end_substantive(246, 113, "2026-09-23", 1709,
                    "会议决定接受叶建春辞去江西省人民政府省长职务的请求。")

    # -- acting stages. IDs 3722–3728 are new; Chen Yongqi's provisional
    #    substantive row #247 is converted in place because no election has
    #    happened yet. -------------------------------------------------------
    make_acting(3722, 103, 32, "350000", "代福建省长", "2015-11-26", "2016-01-14",
                1696, 1710, "导语：于伟国出任福建副省长并代理省长职务。",
                "苏树林被查后补位；2016-01-15经省人代会补选为省长。")
    make_acting(3723, 3, 56, "510000", "代四川省长", "2016-01-22", "2016-01-28",
                1697, 1711, "会议决定任命尹力为副省长，并决定为代理省长。",
                "魏宏被查后补位；2016-01-29经省人代会选举为省长。")
    make_acting(3724, 12, 4, "120000", "代天津市长", "2016-09-14", "2016-11-05",
                1698, 1712, "决定任命王东峰为天津市副市长，并通过其为代理市长的决定。",
                "黄兴国被查后补位；2016-11-06经市人代会选举为市长。")
    make_acting(3725, 250, 8, "140000", "代山西省长", "2025-06-03", "2025-06-15",
                1699, 1713, "决定：卢东亮任山西省人民政府代省长。",
                "金湘军被查后补位；2025-06-16经省人代会选举为省长。")
    make_acting(3726, 272, 48, "450000", "代广西壮族自治区主席", "2025-07-03", "2025-07-17",
                1700, 1714, "决定任命韦韬为自治区副主席、代理自治区主席。",
                "蓝天立被查后补位；2025-07-18经自治区人代会选举为主席。")
    make_acting(3727, 252, 10, "150000", "代内蒙古自治区主席", "2025-10-13", "2025-10-17",
                1701, 1715, "决定任命包钢为自治区人民政府副主席，决定其代理自治区人民政府主席。",
                "王莉霞被查后补位；2025-10-18经自治区人代会选举为主席。")
    make_acting(3728, 275, 52, "500000", "代重庆市长", "2026-07-31", "2026-08-18",
                1702, 1716, "决定任命陈新武为重庆市人民政府副市长、代理市长。",
                "胡衡华被查后补位；2026-08-19经市人代会选举为市长。")

    # Chen Yongqi is still acting at the cutoff.
    chen_yq = tenures[247]
    if (chen_yq["officer_id"], chen_yq["position_id"]) != (265, 34):
        raise ValueError("Unexpected Chen Yongqi provisional tenure")
    chen_yq.update(
        title="代江西省长", start_date="2026-11-11", end_date=None,
        start_precision="day", end_precision=None, is_acting=True,
        is_concurrent=False, verified=True, previous_source_id=1,
        source_id=1703,
        source_locator="会议经表决，决定任命陈永奇为江西省人民政府副省长，决定陈永奇代理江西省人民政府省长职务。",
        appointment_basis="江西省第十四届人大常委会第二十六次会议决定任命副省长、代理省长",
        notes="叶建春被查后补位；截至2026-12-24尚未经省人代会选举，仍为代省长。",
    )

    # -- existing substantive records become the post-election stage ----------
    substantive = [
        (224, 103, "2016-01-15", 1710, "补选于伟国为福建省人民政府省长。"),
        (402, 3, "2016-01-29", 1711, "选举尹力为四川省人民政府省长。"),
        (36, 12, "2016-11-06", 1712, "王东峰当选天津市市长。"),
        (562, 250, "2025-06-16", 1713, "卢东亮当选山西省省长。"),
        (358, 272, "2025-07-18", 1714, "韦韬当选广西壮族自治区主席。"),
        (75, 252, "2025-10-18", 1715, "包钢当选内蒙古自治区人民政府主席。"),
        (389, 275, "2026-08-19", 1716, "陈新武当选重庆市市长。"),
    ]
    for tid, oid, start, sid, locator in substantive:
        row = tenures[tid]
        if row["officer_id"] != oid:
            raise ValueError(f"Unexpected owner of substantive tenure #{tid}")
        row.update(start_date=start, start_precision="day", source_id=sid,
                   previous_source_id=1, source_locator=locator)

    # Huang Xingguo's party role was already "代理书记" before the inquiry.
    sun = tenures[31]
    if sun["officer_id"] != 8:
        raise ValueError("Unexpected Sun Chunlan tenure")
    sun.update(end_date="2014-12-29", end_precision="day", end_source_id=1717,
               end_source_locator="中共中央决定：黄兴国同志代理天津市委书记职务。")
    huang_party = tenures[32]
    if huang_party["officer_id"] != 9 or huang_party["position_id"] != 3:
        raise ValueError("Unexpected Huang Xingguo party tenure")
    huang_party.update(
        title="代理天津市委书记", start_date="2014-12-30", end_date="2016-09-12",
        start_precision="day", end_precision="day", is_acting=True,
        is_concurrent=True, verified=True, previous_source_id=1,
        source_id=1717, source_locator="中共中央决定：黄兴国同志代理天津市委书记职务。",
        end_source_id=1718, end_source_locator="中央决定李鸿忠任天津市委书记，黄兴国不再代理天津市委书记。",
        notes="兼任天津市市长；2016-09-10被查后于09-13不再代理市委书记。",
    )
    li = tenures[33]
    if li["officer_id"] != 10:
        raise ValueError("Unexpected Li Hongzhong tenure")
    li.update(start_date="2016-09-13", start_precision="day", source_id=1718,
              previous_source_id=1, source_locator="中央决定李鸿忠同志任天津市委委员、常委、书记。")

    # -- investigation events: correct three placeholder-dated rows and add the
    #    five missing incumbent-principal notices ----------------------------
    events = {row["id"]: row for row in data["events"]}
    _set_event(
        events, 5, 165, "胡衡华", "2026-03-20", "接受纪律审查和监察调查",
        "重庆市委副书记、市长胡衡华涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        11, sources, "正文首段（全文一段）",
        dict(role="重庆市委副书记、市长", system="地方", authority="中央纪委国家监委",
             measure="纪律审查和监察调查", wording="涉嫌严重违纪违法",
             remarks="任上被查；2026-05-27辞去市长，2026-07-31陈新武任代市长。"),
    )
    _set_event(
        events, 6, 113, "叶建春", "2026-08-27", "接受纪律审查和监察调查",
        "江西省委副书记、省长叶建春涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        12, sources, "正文首段（全文一段）",
        dict(role="江西省委副书记、省长", system="地方", authority="中央纪委国家监委",
             measure="纪律审查和监察调查", wording="涉嫌严重违纪违法",
             remarks="任上被查；2026-09-23辞去省长，2026-11-11陈永奇任代省长。"),
    )
    _set_event(
        events, 7, 34, "金湘军", "2025-04-12", "接受纪律审查和监察调查",
        "山西省委副书记、省长金湘军涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        1694, sources, "正文首段（全文一段）",
        dict(role="山西省委副书记、省长", system="地方", authority="中央纪委国家监委",
             measure="纪律审查和监察调查", wording="涉嫌严重违纪违法",
             remarks="任上被查；2025-04-23辞去省长，2025-06-03卢东亮任代省长。"),
    )
    _set_event(
        events, 38, 105, "苏树林", "2015-10-07", "接受组织调查",
        "福建省委副书记、省长苏树林涉嫌严重违纪，目前正接受组织调查。",
        56, sources, "正文首段（全文一段）",
        dict(role="福建省委副书记、省长", system="地方", authority="中央纪委",
             measure="组织调查", wording="涉嫌严重违纪",
             remarks="任上被查；2015-11-03辞去省长，2015-11-26于伟国任代省长。"),
    )
    _set_event(
        events, 39, 176, "魏宏", "2016-01-15", "涉嫌严重违纪，正在反省思过",
        "中央纪委副书记吴玉良在国新办新闻发布会上表示：魏宏同志涉嫌严重违纪，正在反省思过，下一步将根据违纪的情况作出相应的处理。",
        1693, sources, "发布会答记者问：我开诚布公地说，魏宏同志涉嫌严重违纪，正在反省思过……",
        dict(role="四川省委副书记、省长", system="地方", authority="中央纪委",
             measure="纪律审查（2016-02-04通报立案审查）", wording="涉嫌严重违纪",
             remarks="2016-01-22辞去省长，同日尹力任代省长；2016-02-04中央纪委通报立案审查。"),
    )
    _set_event(
        events, 40, 9, "黄兴国", "2016-09-10", "接受组织调查",
        "天津市委代理书记、市长黄兴国涉嫌严重违纪，目前正接受组织调查。",
        54, sources, "正文首段（全文一段）",
        dict(role="天津市委代理书记、市长", system="地方", authority="中央纪委",
             measure="组织调查", wording="涉嫌严重违纪",
             remarks="2014-12-30起代理天津市委书记，被查后于2016-09-13不再代理；09-14辞去市长，王东峰任代市长。"),
    )
    _set_event(
        events, 41, 156, "蓝天立", "2025-05-16", "接受纪律审查和监察调查",
        "广西壮族自治区党委副书记、自治区政府主席蓝天立涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        1695, sources, "正文首段（全文一段）",
        dict(role="广西壮族自治区党委副书记、自治区政府主席", system="地方",
             authority="中央纪委国家监委", measure="纪律审查和监察调查",
             wording="涉嫌严重违纪违法",
             remarks="任上被查；2025-05-29辞去主席，2025-07-03韦韬任自治区代主席。"),
    )
    _set_event(
        events, 42, 41, "王莉霞", "2025-08-22", "接受纪律审查和监察调查",
        "内蒙古自治区党委副书记、自治区政府主席王莉霞涉嫌严重违纪违法，目前正接受中央纪委国家监委纪律审查和监察调查。",
        10, sources, "正文首段（全文一段）",
        dict(role="内蒙古自治区党委副书记、自治区政府主席", system="地方",
             authority="中央纪委国家监委", measure="纪律审查和监察调查",
             wording="涉嫌严重违纪违法",
             remarks="任上被查；2025-09-04辞去主席，2025-10-13包钢任自治区代主席。"),
    )

    data["sources"] = sorted(sources.values(), key=lambda row: row["id"])
    data["tenures"] = list(tenures.values())
    data["events"] = [events[key] for key in sorted(events)]
    data["meta"]["counts"]["tenures"] = len(data["tenures"])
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
            raise ValueError("Dataset changed during update")
        write_json_atomic(DATA, data)
        print(
            f"wrote acting-government chains; tenures={len(data['tenures'])}, "
            f"events={len(data['events'])}, sources={len(data['sources'])}"
        )
    else:
        print("dry run: eight chains are represented and file was not changed")


if __name__ == "__main__":
    main()
