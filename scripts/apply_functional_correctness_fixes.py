"""Apply reviewed field corrections and evidence for functional-correctness findings.

Run with ``--apply`` to write the single runtime master data file atomically.
Without it, verifies that the corrections are already present.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from atomic_json import write_json_atomic

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "backend/app/data/dataset.json"

# Official profiles checked on 2026-12-24.  These replace demonstrably wrong
# legacy birth years; only the fields explicitly listed are asserted here.
SOURCE_ROWS = [
    {
        "id": 1667, "source_type": "official", "confidence": "verified",
        "publisher": "中国政府网", "title": "温家宝", "url": "https://www.gov.cn/gjjg/2008-03/16/content_784746.htm",
        "published_at": "2008-03-16", "retrieved_at": "2026-12-24",
    },
    {
        "id": 1668, "source_type": "official_media", "confidence": "verified",
        "publisher": "人民网", "title": "张克俭任工业和信息化部副部长等职务（图/简历）",
        "url": "https://renshi.people.com.cn/n1/2018/0524/c139617-30012413.html",
        "published_at": "2018-05-24", "retrieved_at": "2026-12-24",
    },
    {
        "id": 1669, "source_type": "official_media", "confidence": "verified",
        "publisher": "人民网", "title": "张毅任国务院国资委主任、党委书记（图/简历）",
        "url": "https://renshi.people.com.cn/n/2013/1225/c139617-23938747-2.html",
        "published_at": "2013-12-25", "retrieved_at": "2026-12-24",
    },
    {
        "id": 1670, "source_type": "official_media", "confidence": "verified",
        "publisher": "人民网", "title": "王侠任中华全国供销合作总社理事会主任（图/简历）",
        "url": "https://politics.people.com.cn/n/2013/0325/c41223-20908363.html",
        "published_at": "2013-03-25", "retrieved_at": "2026-12-24",
    },
    {
        "id": 1671, "source_type": "official", "confidence": "verified",
        "publisher": "辽宁省人民政府", "title": "周波同志简历",
        "url": "https://www.ln.gov.cn/web/qmzx/2023lnlh/hydt/93018F492D58472298C31C9C369C6B1C/index.shtml",
        "published_at": "2023-01-16", "retrieved_at": "2026-12-24",
    },
    {
        "id": 1672, "source_type": "official", "confidence": "verified",
        "publisher": "中国残疾人联合会", "title": "程凯",
        "url": "https://www.cdpf.org.cn/zzjg/ldjj/dbjzxt/index_mobile.htm",
        "retrieved_at": "2026-12-24",
    },
    {
        "id": 1673, "source_type": "official", "confidence": "verified",
        "publisher": "海关总署", "title": "讣告",
        "url": "https://www.customs.gov.cn/customs/2024-12/11/article_2025121223354549622.html",
        "published_at": "2024-12-11", "retrieved_at": "2026-12-24",
    },
]

PROFILE_CORRECTIONS = {
    516: {
        "name": "温家宝", "source_id": 1667, "locator": "首段（1942年9月生，天津市人）",
        "updates": {"birth_year": 1942, "birth_month": 9},
    },
    581: {
        "name": "张克俭", "source_id": 1668, "locator": "张克俭同志简历（1961年7月生，江苏昆山人）",
        "updates": {"birth_year": 1961, "birth_month": 7},
    },
    207: {
        "name": "张毅", "source_id": 1669, "locator": "张毅同志简历（1950年8月出生于黑龙江北安）",
        "updates": {"birth_year": 1950, "birth_month": 8},
    },
    618: {
        "name": "王侠", "source_id": 1670, "locator": "王侠简历（1954年5月出生）",
        "updates": {"birth_year": 1954, "birth_month": 5},
    },
    255: {
        "name": "周波", "source_id": 1671, "locator": "周波同志简历（1962年6月生）",
        "updates": {"birth_year": 1962, "birth_month": 6},
    },
    472: {
        "name": "程凯", "source_id": 1672, "locator": "中国残联第八届主席团主席 程凯（1964年11月出生）",
        "updates": {"birth_year": 1964, "birth_month": 11},
    },
}

UPDATED_SOURCES = {
    1532: {
        "publisher": "中国医学科学院北京协和医学院",
        "title": "赵玉沛－协和医院－中国医学科学院北京协和医学院",
        "url": "https://cams.ac.cn/rcjs/szdw/zpcpjs/js/xhyy/602b1dd1f6854968b1bcd89d9cd287f7.htm",
        "retrieved_at": "2026-12-24",
        "source_type": "official", "confidence": "verified",
    },
    1664: {
        "url": "http://www.mod.gov.cn/gfbw/xwfyr/rdjj/4846890_4.html",
        "retrieved_at": "2026-12-24",
        "source_type": "official", "confidence": "verified",
    },
}


def _ensure_source(sources: dict[int, dict], row: dict) -> None:
    existing = sources.get(row["id"])
    if existing is not None and existing != row:
        raise ValueError(f"Conflicting source #{row['id']}")
    if existing is None:
        if any(s.get("url") == row.get("url") for s in sources.values()):
            raise ValueError(f"Duplicate source URL {row.get('url')}")
        sources[row["id"]] = row


def _with_evidence(person: dict, source_id: int, locator: str, fields: list[str]) -> None:
    refs = list(person.get("profile_evidence") or [])
    already = next((r for r in refs if r.get("source_id") == source_id and r.get("locator") == locator), None)
    if already is not None:
        if set(already.get("fields", [])) != set(fields):
            raise ValueError(f"Conflicting evidence #{person['id']} source {source_id}")
        return
    refs.append({"source_id": source_id, "locator": locator, "fields": fields})
    person["profile_evidence"] = refs


def apply(data: dict) -> dict:
    sources = {s["id"]: s for s in data["sources"]}
    people = {o["id"]: o for o in data["officers"]}
    for row in SOURCE_ROWS:
        _ensure_source(sources, row)
    for sid, patch in UPDATED_SOURCES.items():
        source = sources[sid]
        source.update(patch)
    for oid, correction in PROFILE_CORRECTIONS.items():
        person = people[oid]
        if person["name"] != correction["name"]:
            raise ValueError(f"Unexpected officer #{oid}")
        person.update(correction["updates"])
        person["profile_source_id"] = correction["source_id"]
        person["birth_year_verified"] = True
        _with_evidence(person, correction["source_id"], correction["locator"],
                       ["birth_year", "birth_month"])
    # The current CAMS page and the record it replaces state Jilin Huaide,
    # not the later administrative seat Changchun.
    zhao = people[1098]
    if zhao["name"] != "赵玉沛":
        raise ValueError("Unexpected officer #1098")
    zhao["native_place"] = "吉林省怀德县"
    zhao["native_place_verified"] = True
    _with_evidence(zhao, 1532, "个人简介（1954年生，籍贯吉林怀德）", ["birth_year", "native_place"])
    # Traditional/simplified glyph variation is a search alias only; keep both IDs.
    people[825]["aliases"] = ["王庭凯"]
    # Confirmed by the General Administration of Customs obituary supplied by
    # the reader: Yu Jianhua died on 2024-12-10.  The official notice is dated
    # 2024-12-11.  Keep the reported death (audit) and now verify its effect:
    # his committee mandate and his customs tenure both end at that fact.
    yu = people[383]
    if yu["name"] != "俞建华":
        raise ValueError("Unexpected officer #383")
    yu["is_deceased"] = True
    mandate = next(m for m in data["temporal"]["mandates"] if m["id"] == "cc:20:2:156")
    leave = next(action for action in mandate["actions"] if action["kind"] == "leave")
    leave.update(
        effective_on="2024-12-10", reason="deceased",
        evidence={
            "source_id": 1673, "scope": "deceased", "event_date": "2024-12-10",
            "locator": "正文第一段：2024年12月10日……俞建华同志因突发疾病经抢救无效，不幸离世",
        },
    )
    leave.pop("verification", None)
    customs_tenure = next(t for t in data["tenures"] if t["id"] == 1069)
    if customs_tenure["officer_id"] != 383 or customs_tenure["title"] != "海关总署署长":
        raise ValueError("Unexpected tenure #1069")
    customs_tenure.update(
        end_date="2024-12-10", end_precision="day", end_source_id=1673,
        end_reason=None,
        end_source_locator="正文第一段：2024年12月10日……俞建华同志因突发疾病经抢救无效，不幸离世",
    )
    death_event = next((event for event in data["events"]
                        if event["officer_id"] == 383 and event["event_type"] == "deceased"), None)
    if death_event is None:
        death_event = {"id": max(event["id"] for event in data["events"]) + 1, "officer_id": 383,
                       "event_type": "deceased", "event_date": "2024-12-10"}
        data["events"].append(death_event)
    death_event.update(
        title="逝世",
        description="2024年12月10日，中共海关总署党委书记、署长俞建华因突发疾病经抢救无效逝世，享年63岁。",
        source_url=sources[1673]["url"], source_title="海关总署：讣告", verified=True,
    )

    official = {
        sid for sid, source in sources.items()
        if source.get("confidence") == "verified"
        and source.get("source_type") in {"official", "official_media"}
    }
    for person in people.values():
        fields = {
            field for ref in (person.get("profile_evidence") or [])
            for field in ref.get("fields", [])
            if ref.get("source_id") in official
        }
        person["birth_year_verified"] = "birth_year" in fields
    aliases = data.get("temporal", {}).get("position_view_aliases")
    if aliases is not None:
        data["position_view_aliases"] = aliases
    data["sources"] = list(sources.values())
    return data


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    original = DATA.read_bytes()
    data = apply(json.loads(original))
    if args.apply:
        if original != DATA.read_bytes():
            raise ValueError("Dataset changed during correction")
        write_json_atomic(DATA, data)
    elif data != json.loads(original):
        raise SystemExit("Corrections are not applied. Review and rerun with --apply.")
    print("Functional-correctness field corrections checked")


if __name__ == "__main__":
    main()
