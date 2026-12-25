"""Rebuild the BIO-20 review queue from the live dataset, including unbound mandates."""
import json
from collections import Counter
from datetime import date
from pathlib import Path

from atomic_json import write_bytes_atomic

ROOT = Path(__file__).resolve().parents[1]
FIELDS = {
    "birth_year": "出生年", "birth_month": "出生月", "native_place": "籍贯", "gender": "性别",
    "ethnicity": "民族", "party_join_date": "入党年月", "work_start_date": "参加工作年月",
    "education": "学历", "degree": "学位", "school": "院校", "bio": "简历摘记",
}


def render(data):
    officials = {p["id"]: p for p in data["officers"]}
    sources = {s["id"]: s for s in data["sources"]}
    review_tenures = {t["id"] for t in data.get("tenures", ()) if t["officer_id"] == 292}
    filled, cited = Counter(), Counter()
    rows = []
    records = data["temporal"]["mandates"]
    for m in records:
        first = m["actions"][0]["evidence"]
        sid, number = first["source_id"], first["ordinal"]
        oid = m.get("officer_id")
        p = officials[oid] if oid else {}
        refs = p.get("profile_evidence", [])
        supported = {key for ref in refs for key in ref["fields"]}
        populated = {key for key in FIELDS if p.get(key) and p.get(key + "_verified", True)}
        filled.update(populated)
        cited.update(supported)
        def labels(keys):
            return "、".join(v for k, v in FIELDS.items() if k in keys) or "—"
        def link(i):
            return f"[#{i}]({sources[i]['url']})"
        person = f"{p['name']} #{oid}" if oid else "人员关联待核"
        reason = m.get("binding_conflict", {}).get("review", "")
        if oid == 292:
            if {25, 1107} <= review_tenures:
                reason = "[任职 #25 与 #1107 已确认不同人，待拆分](term20-profiles.md#li-wei)"
            elif review_tenures & {25, 1107, 1282, 1374}:
                reason = "[军队任职及个人资料待核](term20-profiles.md#li-wei)"
        elif oid == 796:
            reason = "与河南王凯 #125 分列，出生年与籍贯待核"
        elif oid == 823 and any(
            row["roster_ref"] == "22:86"
            for row in data.get("central_memberships", {}).get(str(oid), ())
        ):
            reason = "[十八届 22:86 跨届身份待核](archive/historical-binding-audit.md#身份仍需核实)"
        review = p.get("profile_review")
        if review:
            reason = review["reason"] + " " + " ".join(link(r["source_id"]) for r in review["leads"])
        if not oid:
            subject = "待核关联"
        elif review:
            subject = "线索待核"
        elif "bio" not in supported:
            subject = "缺独立简历"
        elif "—" in p["bio"]:
            subject = "有起止段"
        else:
            subject = "简要摘记"
        refs_text = " ".join(link(i) for i in dict.fromkeys(r["source_id"] for r in refs))
        rank = (bool(oid), "bio" in supported, len(supported), sid, number)
        rows.append((rank, f"| {link(sid)} 第{number}位 | {person} | {subject} | "
                     f"{labels(set(FIELDS) - populated)} | {labels(populated - supported)} | "
                     f"{refs_text or '—'} | {reason or '—'} |"))
    lines = [
        "# BIO-20 全员核查表", "",
        f"> 生成日期：{date.today().isoformat()}；当前基线见 [status.md](status.md)。"
        "本文件由脚本生成，禁止手改。", "",
        "由 `python scripts/audit_term20_profiles.py` 从主数据生成。按初选资格逐条计数，递补不重复计数，离任保留。"
        "优先显示人员关联待核、缺简历和证据较少的记录。可点击编号查原文。", "",
        "“有出处”只统计本轮已建立字段引用的记录。已有值未附本轮依据时仍需复查。缺失表示尚未收录，"
        "不能据此推定个人未取得学位或没有相关经历。简历摘记可能只含一项职务，含起止段的摘记也可能不连续。", "",
        "明确标为待核的出生年、籍贯不计入可展示值。备注中的线索链接只用于核查，不计入简历出处。", "",
        "| 字段 | 可展示 | 有出处 | 缺失、待核或未关联 |", "| --- | ---: | ---: | ---: |",
        *[f"| {v} | {filled[k]} | {cited[k]} | {len(records) - filled[k]} |" for k, v in FIELDS.items()],
        "", "## 逐项核查", "",
        "| 名单顺位 | 人员 | 简历进度 | 未收录 | 已有值待复核 | 本轮出处 | 备注 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *[row for _, row in sorted(rows)], "",
    ]
    return "\n".join(lines)


if __name__ == "__main__":
    dataset = json.loads((ROOT / "backend/app/data/dataset.json").read_bytes())
    write_bytes_atomic(ROOT / "docs/term20-profile-audit.md", render(dataset).encode("utf-8"))
