"""Build the read-only party meeting reference dataset.

Reads the maintained reference files under docs/reference/党代会与中央全会/ and
writes frontend/public/data/party-meetings.json for the independent homepage
reference dialog. The dataset covers party congresses, central plenums, the
national representative conference, Politburo and Standing Committee meetings,
Cultural Revolution group meetings and central work conferences. This does not
touch dataset.json, central.json, the runtime API or the main timeline.

Run: python scripts/build_party_meetings.py
"""
from __future__ import annotations

import csv
import io
import json
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
from atomic_json import write_json_atomic  # noqa: E402

REFERENCE = ROOT / "docs" / "reference" / "党代会与中央全会"
CSV_8_11 = REFERENCE / "中共八大至十一届七中全会会议总表.csv"
JSON_12_17 = REFERENCE / "中共十二大至十八大前会议资料汇编_1982-2012.json"
MD_18_20 = REFERENCE / "十八大至二十届五中全会会议资料汇编_2012-2026.md"
JSON_CONFERENCES = REFERENCE / "中共八大以后全国代表会议资料.json"
MD_STANDING = REFERENCE / "中共八大以来重要政治局常委会议与常委扩大会议资料.md"
MD_WORK_CONFERENCES = REFERENCE / "中共八大以来重要中央工作会议资料.md"
MD_POLITBURO = REFERENCE / "中共八大以来重要政治局会议与政治局扩大会议资料.md"
OUTPUT = ROOT / "frontend" / "public" / "data" / "party-meetings.json"
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")

KIND_ORDER = {
    "congress": 0,
    "conference": 1,
    "plenum": 2,
    "politburo": 3,
    "standing_committee": 4,
    "cr_group": 5,
    "work_conference": 6,
}

TERM_STARTS = [
    ("1956-09-28", 8),
    ("1969-04-28", 9),
    ("1973-08-30", 10),
    ("1977-08-19", 11),
    ("1982-09-13", 12),
    ("1987-11-02", 13),
    ("1992-10-19", 14),
    ("1997-09-19", 15),
    ("2002-11-15", 16),
    ("2007-10-22", 17),
    ("2012-11-15", 18),
    ("2017-10-25", 19),
    ("2022-10-23", 20),
]

# 两次以上非连续日期的会议按单次记录拆分，保证日期范围和届次归属准确。
STANDING_SPECIAL_SPLITS = {
    2: [
        ("1961-03-05", "政治局常委扩大会议（广州）", "讨论人民公社体制和《农村人民公社工作条例（草案）》"),
        ("1961-03-14", "政治局常委扩大会议（广州）", "部署修改《农村人民公社工作条例（草案）》"),
        ("1961-03-21", "政治局常委会会议（广州）", "讨论《农村人民公社工作条例（草案）》第三稿，为广州中央工作会议通过“农业六十条”作准备"),
    ],
    22: [
        ("2002-02-04", "政治局常委会会议", "专门听取困难群众生产和生活情况汇报；江泽民强调深怀爱民之心、恪守为民之责"),
        ("2002-12-12", "政治局常委会会议", "再次研究进一步解决困难群众生产生活问题"),
    ],
}

POLITBURO_SPECIAL_SPLITS = {
    13: [
        ("1981-05-19", "政治局扩大会议", "讨论《关于建国以来党的若干历史问题的决议》稿"),
        ("1981-06-13", "政治局扩大会议", "原则通过《关于建国以来党的若干历史问题的决议》草案，提交十一届六中全会审议"),
    ],
    14: [
        ("1982-01-11", "政治局会议", "讨论中央机构精简问题；邓小平作《精简机构是一场革命》讲话"),
        ("1982-01-13", "政治局会议", "讨论中央机构精简问题；会议提出干部“四化”问题"),
    ],
}

WORK_SHORT = {
    1: "中央工作会议（南宁会议）",
    2: "中央工作会议（成都会议）",
    3: "中央工作会议（第一次郑州会议）",
    4: "中央工作会议（庐山）",
    5: "中央工作会议（北戴河）",
    6: "中央工作会议（北京）",
    7: "中央工作会议（广州）",
    8: "中央工作会议（北京）",
    9: "中央工作会议（庐山）",
    10: "中央工作会议（为七千人大会作准备）",
    11: "扩大的中央工作会议（七千人大会）",
    12: "中央工作会议（五月会议）",
    13: "中央工作会议（北戴河）",
    14: "中央工作会议",
    15: "中央工作会议",
    16: "中央工作会议",
    17: "全国工作会议（一作中央工作会议）",
    18: "中央工作会议",
    19: "中央工作会议",
    20: "中央工作会议",
    21: "中央工作会议",
    22: "中央工作会议",
    23: "中央工作会议",
    24: "中央工作会议",
    25: "中央工作会议",
    26: "中央工作会议",
    27: "中央工作会议（中央政治局召集）",
    28: "中央工作会议",
    29: "中央工作会议",
}


def cn_to_int(text: str) -> int:
    digits = {"一": 1, "二": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}
    if text == "十":
        return 10
    if text.startswith("十"):
        return 10 + digits[text[1:]]
    if "十" in text:
        left, right = text.split("十", 1)
        return digits[left] * 10 + (digits.get(right, 0) if right else 0)
    return digits[text]


def parse_range(text: str) -> tuple[str, str]:
    parts = [part.strip() for part in re.split(r"\s*至\s*", text.strip()) if part.strip()]
    start = date.fromisoformat(parts[0])
    if len(parts) == 1:
        return start.isoformat(), start.isoformat()
    end_text = parts[1]
    if DATE.match(end_text):
        end = date.fromisoformat(end_text)
    else:
        month, day = (int(part) for part in end_text.split("-"))
        end = date(start.year, month, day)
        if end < start:
            end = date(start.year + 1, month, day)
    return start.isoformat(), end.isoformat()


def split_csv_sources(text: str) -> list[dict]:
    return [{"title": part.strip()} for part in re.split(r"[；;]", text or "") if part.strip()]


def parse_csv_8_11() -> list[dict]:
    rows = list(csv.reader(io.StringIO(CSV_8_11.read_text(encoding="utf-8-sig"))))
    header = rows[0]
    expected = ["会议", "时间", "主题／中心内容", "决议／文件", "人事变动", "来源"]
    if header != expected:
        raise ValueError(f"Unexpected CSV header: {header}")
    meetings = []
    for row in rows[1:]:
        if len(row) != 6:
            raise ValueError(f"Unexpected CSV row: {row!r}")
        raw_name, time_text, theme, documents, personnel, source_text = [cell.strip() for cell in row]
        base = raw_name.split("（", 1)[0]
        if "届" in base and "中全会" in base:
            match = re.match(r"^(.+?)届(.+?)中全会$", base)
            if not match:
                raise ValueError(f"Cannot parse plenum name: {raw_name}")
            term, session = cn_to_int(match.group(1)), cn_to_int(match.group(2))
            kind = "plenum"
        elif base.endswith("大二次会议"):
            term, session, kind = cn_to_int(base[: -len("大二次会议")]), 2, "congress"
        elif base.startswith("中共") and base.endswith("大"):
            term, session, kind = cn_to_int(base[2:-1]), 1, "congress"
        else:
            raise ValueError(f"Cannot parse congress name: {raw_name}")

        location_match = re.search(r"[（(]([^）)]+)[）)]\s*$", time_text)
        location = location_match.group(1).strip() if location_match else ""
        date_text = time_text[: location_match.start()].strip() if location_match else time_text
        start, end = parse_range(date_text)
        meeting_id = f"congress-{term:02d}-{session}" if kind == "congress" else f"plenum-{term:02d}-{session:02d}"
        meetings.append({
            "id": meeting_id,
            "kind": kind,
            "term": term,
            "session": session,
            "name": raw_name,
            "short": base,
            "start": start,
            "end": end,
            "location": location,
            "theme": theme,
            "documents": documents,
            "personnel": personnel,
            "sources": split_csv_sources(source_text),
        })
    if len(meetings) != 29:
        raise ValueError(f"Expected 29 meetings from 8th-11th reference, got {len(meetings)}")
    return meetings


def parse_json_12_17() -> list[dict]:
    data = json.loads(JSON_12_17.read_text(encoding="utf-8"))
    source_map = data.get("sources", {})
    meetings = []
    for item in data["meetings"]:
        kind = item["kind"]
        if kind == "congress":
            match = re.match(r"^C(\d+)$", item["id"])
            if not match:
                raise ValueError(f"Cannot parse congress id: {item['id']}")
            term, session = int(match.group(1)), 1
        else:
            match = re.match(r"^P(\d{2})(\d{2})$", item["id"])
            term = item.get("term") or (int(match.group(1)) if match else None)
            session = item.get("session") or (int(match.group(2)) if match else None)
            if not term or not session:
                raise ValueError(f"Cannot parse plenum id: {item['id']}")
        sources = []
        for source_id in item.get("sources", []):
            source = source_map.get(source_id)
            if source:
                sources.append({"id": source_id, **source})
            else:
                sources.append({"id": source_id, "title": source_id})
        detail = {
            "theme": item.get("theme_detail", ""),
            "documents": item.get("docs_detail", ""),
            "personnel": item.get("personnel_detail", ""),
        }
        meeting_id = f"congress-{term:02d}-{session}" if kind == "congress" else f"plenum-{term:02d}-{session:02d}"
        meetings.append({
            "id": meeting_id,
            "kind": kind,
            "term": term,
            "session": session,
            "name": item["name"],
            "short": item.get("short", item["name"]),
            "start": item["start"],
            "end": item["end"],
            "location": item.get("location", ""),
            "theme": item.get("theme_short", ""),
            "documents": item.get("docs_short", ""),
            "personnel": item.get("personnel_short", ""),
            "detail": detail,
            "sources": sources,
        })
    if len(meetings) != 50:
        raise ValueError(f"Expected 50 meetings from 12th-17th reference, got {len(meetings)}")
    return meetings


def parse_conferences() -> list[dict]:
    data = json.loads(JSON_CONFERENCES.read_text(encoding="utf-8"))
    meetings = []
    for item in data.get("meetings", []):
        if item.get("kind") != "conference":
            raise ValueError(f"Unexpected conference kind: {item.get('id')}")
        meeting = {
            "id": item["id"],
            "kind": "conference",
            "term": int(item["term"]),
            "session": item.get("session"),
            "name": item["name"],
            "short": item["short"],
            "start": item["start"],
            "end": item["end"],
            "location": item.get("location", ""),
            "theme": item.get("theme", ""),
            "documents": item.get("documents", ""),
            "personnel": item.get("personnel", ""),
            "sources": item.get("sources", []),
        }
        if item.get("detail"):
            meeting["detail"] = item["detail"]
        meetings.append(meeting)
    if len(meetings) != 1 or meetings[0]["id"] != "conference-12-1":
        raise ValueError(f"Expected one 1985 national representative conference, got {len(meetings)}")
    return meetings


def parse_md_sources(text: str) -> dict[str, dict]:
    lines = text.splitlines()
    sources: dict[str, dict] = {}
    for index, line in enumerate(lines):
        match = re.search(r'<a id="src-(S\d+)"></a>', line)
        if not match:
            continue
        source_id = match.group(1)
        details = ""
        for candidate in lines[index + 1 : index + 4]:
            if candidate.strip():
                details = candidate.strip()
                break
        title_match = re.search(r"\*\*(.+?)\*\*", details)
        url_match = re.search(r"https?://[^\s)>]+", details)
        sources[source_id] = {
            "id": source_id,
            "title": title_match.group(1) if title_match else details or source_id,
            **({"url": url_match.group(0)} if url_match else {}),
        }
    return sources


def parse_md_18_20() -> tuple[list[dict], list[dict]]:
    text = MD_18_20.read_text(encoding="utf-8")
    source_map = parse_md_sources(text)
    meetings = []
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 8 or not cells[0].isdigit():
            continue
        _, short, time_text, location, theme, documents, personnel, source_cell = cells
        if "届" in short and "中全会" in short:
            match = re.match(r"^(.+?)届(.+?)中全会$", short)
            if not match:
                raise ValueError(f"Cannot parse plenum name: {short}")
            term, session = cn_to_int(match.group(1)), cn_to_int(match.group(2))
            kind = "plenum"
        elif short.startswith("中共") and short.endswith("大"):
            term, session = cn_to_int(short[2:-1]), 1
            kind = "congress"
        else:
            raise ValueError(f"Cannot parse meeting name: {short}")
        start, end = parse_range(time_text)
        source_ids = re.findall(r"\[(S\d+)\]\(#src-", source_cell)
        sources = [source_map.get(source_id, {"id": source_id, "title": source_id}) for source_id in source_ids]
        meeting_id = f"congress-{term:02d}-{session}" if kind == "congress" else f"plenum-{term:02d}-{session:02d}"
        meetings.append({
            "id": meeting_id,
            "kind": kind,
            "term": term,
            "session": session,
            "name": short,
            "short": short,
            "start": start,
            "end": end,
            "location": location,
            "theme": theme,
            "documents": documents,
            "personnel": personnel,
            "sources": sources,
        })
    if len(meetings) != 22:
        raise ValueError(f"Expected 22 meetings from 18th-20th reference, got {len(meetings)}")
    excluded = []
    for note in json.loads(JSON_12_17.read_text(encoding="utf-8")).get("excluded_but_noted", []):
        excluded.append({
            "name": note.get("name", ""),
            "start": note.get("start", ""),
            "end": note.get("end", ""),
            "reason": note.get("reason", ""),
        })
    return meetings, excluded


def term_for_date(value: str) -> int:
    target = date.fromisoformat(value)
    term = 8
    for start_text, candidate in TERM_STARTS:
        if target >= date.fromisoformat(start_text):
            term = candidate
        else:
            break
    return term


def parse_reference_dates(text: str) -> tuple[str, str]:
    raw = re.split(r"[（(]", text, 1)[0].strip()
    dates = re.findall(r"\d{4}-\d{2}-\d{2}", raw)
    if not dates:
        raise ValueError(f"Cannot parse reference dates: {text}")
    start, end = min(dates), max(dates)
    if start > end:
        raise ValueError(f"Start after end in reference dates: {text}")
    return start, end


def parse_reference_sources(text: str) -> dict[str, dict]:
    sources: dict[str, dict] = {}
    for line in text.splitlines():
        match = re.match(r"^- \*\*\[(S\d+)\]\*\* (.+)$", line.strip())
        if not match:
            continue
        source_id, rest = match.group(1), match.group(2).strip()
        link = re.search(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", rest)
        if link:
            sources[source_id] = {
                "id": source_id,
                "title": link.group(1).strip(),
                "url": link.group(2).strip(),
            }
        else:
            sources[source_id] = {
                "id": source_id,
                "title": rest.rstrip("。"),
            }
    return sources


def sources_from_cell(cell: str, source_map: dict[str, dict]) -> list[dict]:
    source_ids = list(dict.fromkeys(re.findall(r"\[(S\d+)\]", cell)))
    return [dict(source_map.get(source_id, {"id": source_id, "title": source_id})) for source_id in source_ids]


def next_meeting_id(prefix: str, start: str, used: set[str]) -> str:
    base = f"{prefix}-{start.replace('-', '')}"
    candidate = base
    index = 2
    while candidate in used:
        candidate = f"{base}-{index}"
        index += 1
    used.add(candidate)
    return candidate


def parse_standing_reference() -> list[dict]:
    text = MD_STANDING.read_text(encoding="utf-8")
    source_map = parse_reference_sources(text)
    meetings: list[dict] = []
    used_ids: set[str] = set()

    def add_meeting(
        kind: str,
        start: str,
        end: str,
        name: str,
        short: str,
        location: str,
        content: str,
        source_cell: str,
    ) -> None:
        meetings.append({
            "id": next_meeting_id("standing" if kind == "standing_committee" else "cr-group", start, used_ids),
            "kind": kind,
            "term": term_for_date(start),
            "session": None,
            "name": name,
            "short": short,
            "start": start,
            "end": end,
            "location": location,
            "theme": content,
            "documents": "",
            "personnel": "",
            "sources": sources_from_cell(source_cell, source_map),
        })

    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 6:
            continue
        number, time_text, form, location, content, source_cell = cells
        if number.isdigit():
            row = int(number)
            if row in STANDING_SPECIAL_SPLITS:
                for start, short, split_content in STANDING_SPECIAL_SPLITS[row]:
                    add_meeting("standing_committee", start, start, short, short, location, split_content, source_cell)
                continue
            start, end = parse_reference_dates(time_text)
            alias = re.match(r"^即“([^”]+)”", content)
            short = f"{form}（{alias.group(1)}）" if alias and "（" not in form else form
            add_meeting("standing_committee", start, end, short, short, location, content, source_cell)
        elif re.fullmatch(r"B\d+", number):
            start, end = parse_reference_dates(time_text)
            short = "中央文革碰头会"
            add_meeting("cr_group", start, end, form, short, location, content, source_cell)

    standing = [item for item in meetings if item["kind"] == "standing_committee"]
    cr_groups = [item for item in meetings if item["kind"] == "cr_group"]
    if len(standing) != 67 or len(cr_groups) != 6:
        raise ValueError(f"Unexpected standing-committee reference counts: standing={len(standing)}, cr_group={len(cr_groups)}")
    return meetings


def parse_politburo_reference() -> list[dict]:
    text = MD_POLITBURO.read_text(encoding="utf-8")
    source_map = parse_reference_sources(text)
    meetings: list[dict] = []
    used_ids: set[str] = set()

    def add_meeting(start: str, end: str, form: str, location: str, content: str, source_cell: str) -> None:
        meetings.append({
            "id": next_meeting_id("politburo", start, used_ids),
            "kind": "politburo",
            "term": term_for_date(start),
            "session": None,
            "name": form,
            "short": form,
            "start": start,
            "end": end,
            "location": location,
            "theme": content,
            "documents": "",
            "personnel": "",
            "sources": sources_from_cell(source_cell, source_map),
        })

    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 6 or not cells[0].isdigit():
            continue
        row = int(cells[0])
        _, time_text, form, location, content, source_cell = cells
        if row in POLITBURO_SPECIAL_SPLITS:
            for start, split_form, split_content in POLITBURO_SPECIAL_SPLITS[row]:
                add_meeting(start, start, split_form, location, split_content, source_cell)
            continue
        start, end = parse_reference_dates(time_text)
        add_meeting(start, end, form, location, content, source_cell)

    if len(meetings) != 56:
        raise ValueError(f"Expected 56 politburo meeting records, got {len(meetings)}")
    return meetings


def parse_work_conference_reference() -> list[dict]:
    text = MD_WORK_CONFERENCES.read_text(encoding="utf-8")
    source_map = parse_reference_sources(text)
    meetings: list[dict] = []
    used_ids: set[str] = set()
    for line in text.splitlines():
        if not line.startswith("| "):
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if len(cells) != 6 or not cells[0].isdigit():
            continue
        number = int(cells[0])
        _, time_text, full_name, location, content, source_cell = cells
        if number not in WORK_SHORT:
            raise ValueError(f"Missing short name for work conference row {number}")
        start, end = parse_reference_dates(time_text)
        short = WORK_SHORT[number]
        meetings.append({
            "id": next_meeting_id("work-conference", start, used_ids),
            "kind": "work_conference",
            "term": term_for_date(start),
            "session": None,
            "name": full_name,
            "short": short,
            "start": start,
            "end": end,
            "location": location,
            "theme": content,
            "documents": "",
            "personnel": "",
            "sources": sources_from_cell(source_cell, source_map),
        })
    if len(meetings) != 29:
        raise ValueError(f"Expected 29 work conferences, got {len(meetings)}")
    return meetings


def build() -> dict:
    conferences = parse_conferences()
    meetings = parse_csv_8_11() + parse_json_12_17() + conferences
    eighteenth, excluded = parse_md_18_20()
    meetings += eighteenth
    meetings += parse_politburo_reference()
    meetings += parse_standing_reference()
    meetings += parse_work_conference_reference()
    meetings.sort(key=lambda item: (
        item["start"],
        KIND_ORDER.get(item["kind"], 9),
        item["term"],
        item["session"] or 0,
    ))
    included_conferences = {(item["start"], item["end"]) for item in conferences}
    excluded = [
        note for note in excluded
        if (note.get("start"), note.get("end")) not in included_conferences
    ]

    ids = [item["id"] for item in meetings]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate meeting IDs")
    allowed_kinds = set(KIND_ORDER)
    for item in meetings:
        if not DATE.match(item["start"]) or not DATE.match(item["end"]):
            raise ValueError(f"Bad date: {item['id']}")
        if item["start"] > item["end"]:
            raise ValueError(f"Start after end: {item['id']}")
        if item["kind"] not in allowed_kinds:
            raise ValueError(f"Bad kind: {item['id']}")
        if not item["term"] or not item["short"]:
            raise ValueError(f"Missing term/short: {item['id']}")
    for previous, current in zip(meetings, meetings[1:]):
        if previous["start"] > current["start"]:
            raise ValueError(f"Meetings out of order: {previous['id']} / {current['id']}")
    core = [item for item in meetings if item["kind"] in {"congress", "plenum", "conference"}]
    for previous, current in zip(core, core[1:]):
        if previous["end"] > current["start"]:
            raise ValueError(f"Overlapping core meetings: {previous['id']} / {current['id']}")
    for kind in KIND_ORDER:
        same_kind = [item for item in meetings if item["kind"] == kind]
        for previous, current in zip(same_kind, same_kind[1:]):
            if previous["end"] > current["start"]:
                raise ValueError(f"Overlapping {kind} meetings: {previous['id']} / {current['id']}")
    terms = sorted({item["term"] for item in meetings})
    if terms != list(range(8, 21)):
        raise ValueError(f"Non-contiguous terms: {terms}")
    counts = {
        "total": len(meetings),
        "congresses": sum(1 for item in meetings if item["kind"] == "congress"),
        "plenums": sum(1 for item in meetings if item["kind"] == "plenum"),
        "conferences": sum(1 for item in meetings if item["kind"] == "conference"),
        "politburo_meetings": sum(1 for item in meetings if item["kind"] == "politburo"),
        "standing_committees": sum(1 for item in meetings if item["kind"] == "standing_committee"),
        "cr_groups": sum(1 for item in meetings if item["kind"] == "cr_group"),
        "work_conferences": sum(1 for item in meetings if item["kind"] == "work_conference"),
    }
    expected_counts = {
        "total": 260,
        "congresses": 14,
        "plenums": 87,
        "conferences": 1,
        "politburo_meetings": 56,
        "standing_committees": 67,
        "cr_groups": 6,
        "work_conferences": 29,
    }
    if counts != expected_counts:
        raise ValueError(f"Unexpected meeting counts: {counts}")

    return {
        "title": "中共八大以来重要会议资料",
        "scope": f"{meetings[0]['start']} 至 {meetings[-1]['end']}",
        "counts": counts,
        "terms": terms,
        "excluded_notes": excluded,
        "source_files": [
            "docs/reference/党代会与中央全会/中共八大至十一届七中全会会议总表.csv",
            "docs/reference/党代会与中央全会/中共十二大至十八大前会议资料汇编_1982-2012.json",
            "docs/reference/党代会与中央全会/中共八大以后全国代表会议资料.json",
            "docs/reference/党代会与中央全会/十八大至二十届五中全会会议资料汇编_2012-2026.md",
            "docs/reference/党代会与中央全会/中共八大以来重要政治局会议与政治局扩大会议资料.md",
            "docs/reference/党代会与中央全会/中共八大以来重要政治局常委会议与常委扩大会议资料.md",
            "docs/reference/党代会与中央全会/中共八大以来重要中央工作会议资料.md",
        ],
        "meetings": meetings,
    }


def main() -> None:
    data = build()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    write_json_atomic(OUTPUT, data)
    print("wrote", OUTPUT)
    print("counts", data["counts"], "terms", data["terms"][0], "-", data["terms"][-1])


if __name__ == "__main__":
    main()
