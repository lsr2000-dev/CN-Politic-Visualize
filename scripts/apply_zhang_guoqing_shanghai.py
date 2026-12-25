"""Record Zhang Guoqing's concurrent Shanghai party secretary appointment.

The 2026-12-07 decision also ends Chen Jining's tenure in that seat.  Chen's
tenure ends inclusively on 2026-12-06, the day before the announced change.
The migration is idempotent and uses the project's atomic JSON writer.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from atomic_json import write_json_atomic

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "backend/app/data/dataset.json"

SOURCE = {
    "id": 1692,
    "event_date": "2026-12-07",
    "published_at": "2026-12-07",
    "publisher": "中国政府网",
    "title": "上海市委主要负责同志职务调整",
    "url": "https://www.gov.cn/yaowen/liebiao/202612/content_7088098.htm",
    "confidence": "verified",
    "source_type": "official",
    "retrieved_at": "2026-12-24",
}

LOCATOR = "正文：日前，中共中央决定：张国清同志兼任上海市委委员、常委、书记。"


def apply(data: dict) -> dict:
    sources = {row["id"]: row for row in data["sources"]}
    existing_source = sources.get(SOURCE["id"])
    if existing_source is not None and existing_source != SOURCE:
        raise ValueError(f"Conflicting source #{SOURCE['id']}")
    if existing_source is None and any(row.get("url") == SOURCE["url"] for row in sources.values()):
        raise ValueError("Appointment source URL is already registered under another ID")
    sources[SOURCE["id"]] = SOURCE

    people = {row["id"]: row for row in data["officers"]}
    if people[13]["name"] != "张国清" or people[5]["name"] != "陈吉宁":
        raise ValueError("Unexpected officer identity")
    position = next((row for row in data["positions"] if row["id"] == 18), None)
    if (position is None or position["position_uid"] != "310000:party_secretary"
            or position["title"] != "上海市委书记"):
        raise ValueError("Unexpected Shanghai party secretary position")

    tenures = {row["id"]: row for row in data["tenures"]}
    chen = next((row for row in tenures.values()
                 if row["officer_id"] == 5 and row["position_id"] == 18), None)
    if chen is None or chen["id"] != 141:
        raise ValueError("Unexpected Chen Jining Shanghai tenure")
    if chen.get("end_date") not in (None, "2026-12-06"):
        raise ValueError("Chen Jining tenure already has a different end date")
    chen.update(
        end_date="2026-12-06",
        end_precision="day",
        end_source_id=SOURCE["id"],
        end_source_locator=LOCATOR,
    )

    zhang = {
        "officer_id": 13,
        "position_id": 18,
        "region_code": "310000",
        "category": "party",
        "title": "上海市委书记",
        "start_date": "2026-12-07",
        "end_date": None,
        "start_precision": "day",
        "end_precision": None,
        "is_acting": False,
        "is_concurrent": True,
        "is_plural": False,
        "rank_level": "provincial_principal",
        "end_reason": None,
        "end_reason_detail": None,
        "appointment_basis": "中共中央决定兼任上海市委委员、常委、书记",
        "verified": True,
        "notes": "兼任；新华社2026-12-07发布中央决定，张国清时任中央政治局委员、国务院副总理",
        "id": 3721,
        "source_id": SOURCE["id"],
        "source_locator": LOCATOR,
    }
    existing = tenures.get(zhang["id"])
    if existing is not None and existing != zhang:
        raise ValueError(f"Conflicting tenure #{zhang['id']}")
    if existing is None and any(row["officer_id"] == 13 and row["position_id"] == 18
                                for row in tenures.values()):
        raise ValueError("Zhang Guoqing already has a Shanghai party secretary tenure")
    if existing is None and max(tenures) >= zhang["id"]:
        raise ValueError(f"Tenure ID #{zhang['id']} is no longer free")
    tenures[zhang["id"]] = zhang

    data["sources"] = sorted(sources.values(), key=lambda row: row["id"])
    # Preserve the importer's established tenure order; a new row is appended.
    if existing is None:
        data["tenures"].append(zhang)
    data["meta"]["counts"]["tenures"] = len(data["tenures"])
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
        print(f"wrote Zhang Guoqing's concurrent Shanghai tenure; tenures={len(data['tenures'])}")
    else:
        print("dry run: appointment is represented and file was not changed")


if __name__ == "__main__":
    main()
