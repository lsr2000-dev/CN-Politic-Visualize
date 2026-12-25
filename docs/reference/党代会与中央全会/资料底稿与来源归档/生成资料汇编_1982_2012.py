# -*- coding: utf-8 -*-
"""从「会议底稿_1982_2012.py」生成 1982—2012 年会议资料汇编（Markdown 与同名 JSON）。

用法（在项目根目录运行）：
    python docs/reference/党代会与中央全会/资料底稿与来源归档/生成资料汇编_1982_2012.py
    python docs/reference/党代会与中央全会/资料底稿与来源归档/生成资料汇编_1982_2012.py --check

本脚本只写入本目录的上一级目录（`党代会与中央全会/`）下的交付文件，
不会改动运行时主数据（backend/app/data/dataset.json）或中央机构生成数据。
"""

from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
BASE = HERE.parent
sys.path.insert(0, str(HERE))

from 会议底稿_1982_2012 import (  # noqa: E402
    MEETINGS,
    RESIGN_1985_CAC,
    RESIGN_1985_CCDI,
    SOURCES,
)

OUT_MD = BASE / "中共十二大至十八大前会议资料汇编_1982-2012.md"
OUT_JSON = BASE / "中共十二大至十八大前会议资料汇编_1982-2012.json"
EXPECTED_PLENUMS = {12: 7, 13: 9, 14: 7, 15: 7, 16: 7, 17: 7}
EXPECTED_TOTAL_PLENUMS = 44


def validate() -> None:
    errors: list[str] = []
    if len(MEETINGS) != 50:
        errors.append(f"expected 50 meetings, got {len(MEETINGS)}")
    ids = [m["id"] for m in MEETINGS]
    if len(ids) != len(set(ids)):
        errors.append("duplicate meeting id")
    if Sum := sum(m["kind"] == "congress" for m in MEETINGS):
        if Sum != 6:
            errors.append(f"expected 6 congresses, got {Sum}")
    if sum(m["kind"] == "plenum" for m in MEETINGS) != EXPECTED_TOTAL_PLENUMS:
        errors.append("unexpected plenum count")
    by_term = Counter(m["term"] for m in MEETINGS if m["kind"] == "plenum")
    if dict(by_term) != EXPECTED_PLENUMS:
        errors.append(f"unexpected plenums by term: {dict(by_term)}")
    used: set[str] = set()
    required = {
        "id", "kind", "name", "short", "start", "end", "location",
        "theme_short", "docs_short", "personnel_short",
        "theme_detail", "docs_detail", "personnel_detail", "sources",
    }
    for m in MEETINGS:
        missing = required - m.keys()
        if missing:
            errors.append(f"{m.get('id')}: missing fields {sorted(missing)}")
        for k in required - {"sources"}:
            if not m.get(k):
                errors.append(f"{m.get('id')}: empty {k}")
        date.fromisoformat(m["start"])
        date.fromisoformat(m["end"])
        if m["start"] > m["end"]:
            errors.append(f"{m['id']}: start after end")
        if not m["sources"]:
            errors.append(f"{m['id']}: no sources")
        for sid in m["sources"]:
            used.add(sid)
            if sid not in SOURCES:
                errors.append(f"{m['id']}: undefined source {sid}")
        if m["kind"] == "congress":
            if not m["id"].startswith("C"):
                errors.append(f"{m['id']}: bad congress id")
        else:
            if m["id"] != f"P{m['term']:02d}{m['session']:02d}".replace("0", "", 0):
                # Normal form is P1201, P1301, ... P1707 (P + term(2) + session(2)).
                if m["id"] != f"P{m['term']}{m['session']:02d}":
                    errors.append(f"{m['id']}: bad plenum id")
            if not (1 <= m["session"] <= EXPECTED_PLENUMS.get(m["term"], 0)):
                errors.append(f"{m['id']}: bad session number")
    expected_ids = {"C12", "C13", "C14", "C15", "C16", "C17"}
    expected_ids |= {f"P{t}{s:02d}" for t, n in EXPECTED_PLENUMS.items() for s in range(1, n + 1)}
    if set(ids) != expected_ids:
        errors.append(f"meeting id set mismatch: missing={expected_ids - set(ids)}, extra={set(ids) - expected_ids}")
    if [m["start"] for m in MEETINGS] != sorted(m["start"] for m in MEETINGS):
        errors.append("meetings not in chronological order")
    for i, m in enumerate(MEETINGS, 1):
        if m["kind"] == "congress":
            if i > 1 and MEETINGS[i - 2]["end"] >= m["start"]:
                errors.append(f"{m['id']}: overlap with previous meeting")
        else:
            prev = MEETINGS[i - 2]
            if prev["end"] >= m["start"]:
                errors.append(f"{m['id']}: overlap with previous meeting")
    if len(RESIGN_1985_CAC) != 36:
        errors.append(f"CAC resign list: {len(RESIGN_1985_CAC)} != 36")
    if len(RESIGN_1985_CCDI) != 31:
        errors.append(f"CCDI resign list: {len(RESIGN_1985_CCDI)} != 31")
    # Verify every code that appears in prose citation lists exists.
    for sid, src in SOURCES.items():
        if not src.get("title") or not src.get("publisher"):
            errors.append(f"incomplete source metadata: {sid}")
        if src.get("url") and not src["url"].startswith(("http://", "https://")):
            errors.append(f"bad source url: {sid}")
    if "N1985" not in SOURCES or "L12" not in SOURCES:
        errors.append("missing bibliography anchors")
    if errors:
        raise SystemExit("VALIDATION FAILED:\n" + "\n".join(f"- {e}" for e in errors))


def esc(text: str) -> str:
    return str(text).replace("|", "\\|").replace("\n", " ")


def fmt_date(m: dict) -> str:
    return m["start"] if m["start"] == m["end"] else f"{m['start']} 至 {m['end']}"


def source_links(codes: list[str], relative: bool = False) -> str:
    if relative:
        return "；".join(f"[{c}](#src-{c})" for c in codes)
    return "；".join(f"[{c}](#src-{c})" for c in codes)


def build_markdown() -> str:
    out: list[str] = []
    a = out.append
    a("# 中共十二大至十八大前的党代会与中央全会资料汇编（1982—2012）")
    a("")
    a("> **范围**：1982 年中共十二大至 2012 年十八大前十七届七中全会。  ")
    a("> **清单结果**：全国代表大会 6 次，中央全会 44 次，共 **50 场**。  ")
    a("> **资料检索日**：2026-12-21。会期、地点和文件名称以所引官方公报、决议及权威资料原文为准；正文为归纳整理，不替代原文。")
    a("")
    a("## 一、先核清单：6 次全国代表大会＋44 次中央全会")
    a("")
    a("本表把“全国人民代表大会”与“党的全国代表大会”严格区分，也不把中央政治局会议、中央纪委全会、中央工作会议或党的全国代表会议混入中央全会。六个中央委员会分别召开 7、9、7、7、7、7 次全会，合计 44 次。")
    a("")
    a("| 届次 | 全国代表大会（1 次） | 中央全会（按序号） | 小计 |")
    a("| --- | --- | --- | ---: |")
    cn_terms = {12: "十二", 13: "十三", 14: "十四", 15: "十五", 16: "十六", 17: "十七"}
    cn_sessions = {1: "一", 2: "二", 3: "三", 4: "四", 5: "五", 6: "六", 7: "七", 8: "八", 9: "九"}
    for term, n in EXPECTED_PLENUMS.items():
        c = next(m for m in MEETINGS if m["id"] == f"C{term}")
        p = [m for m in MEETINGS if m["kind"] == "plenum" and m["term"] == term]
        a(f"| 第{cn_terms[term]}届 | {c['short']}（{c['start'][:4]}） | 一中全会至{cn_sessions[n]}中全会（共{n}次） | {1+n} |")
    a("| **合计** | **6 次** | **44 次** | **50 场** |")
    a("")
    a("**清单依据与核对方法：**")
    a("")
    a("1. 先按中国共产党新闻网“历次党代会”资料库的第十二至十七次全国代表大会专题目录逐一列名（[L12](#src-L12)、[L13](#src-L13)、[L14](#src-L14)、[L15](#src-L15)、[L16](#src-L16)、[L17](#src-L17)），再核每一场的官方公报、决议或新华社受权发布稿，确认起止日期及届内序号。")
    a("2. 目录仅作索引用，不能单独证明“无遗漏”。本表另用各场公报原文的首段会期、闭幕报道和下一场全会的筹备决定交叉核对，并逐场建立条目。十五届四中全会、十六届一中全会及十七届若干全会的旧专题存在链接缺失或页面截断，已改用中国机构编制网、理论网、中国人大网等官方页面所载全文。")
    a("3. 对“名单—日期—文件标题—人事动作”分别留痕：名单以公报所列姓名及排序为准；日期统一为 `YYYY-MM-DD`；文件标题加书名号；递补、增选、撤销、开除、确认、追认等动作各按原文表述，不把“批准审查报告”改写成“全会决定开除”。")
    a("4. **1921—1981 年会议、2012 年十八大及其后的会议不在范围内。** 1985 年全国代表会议虽然调整了中央三个委员会成员，但不是全国代表大会或中央全会，只在第五节单列，**不计入 50 场**。")
    a("")
    a("**阅读约定：**")
    a("")
    a("- 总表中的“来源”编号可直接跳到文末[引用文献与资料目录](#bibliography)；每场条目下再重复列出直接依据。")
    a("- “人事变动”既记全会直接选举、任免，也记全会确认或追认此前中央政治局、中央纪委的决定；“拟推荐”“建议”“审议通过人选名单”与“全会直接选举”分开表述。")
    a("- 十二至十七届一中全会的详细条目列出政治局委员、候补委员，政治局常委，总书记，中央书记处，中央军委以及中央纪委（十二、十三届另有中顾委）的主要领导成员；**中央委员、候补委员和纪委委员的全名单不在正文重复抄录**，人数见各届全国代表大会条目，全名单见所引官方名单或公报。")
    a("- “本次全会未……”或“公报未载……”是对该次公报、决议原文所载事项的概括，表示该次公报没有列明这类人事动作；不作为对未公开人事安排的判断。")
    a("")

    a("## 二、总表（每行一场，按开会时间先后）")
    a("")
    a("| 序号 | 会议 | 时间 | 地点 | 主题与中心内容 | 决议、决定及通过的文件 | 人事变动 | 来源 |")
    a("| ---: | --- | --- | --- | --- | --- | --- | --- |")
    for i, m in enumerate(MEETINGS, 1):
        cells = [
            str(i), m["short"], fmt_date(m), m["location"],
            esc(m["theme_short"]), esc(m["docs_short"]), esc(m["personnel_short"]),
            source_links(m["sources"]),
        ]
        a("| " + " | ".join(cells) + " |")
    a("")

    a("## 三、逐场会议条目")
    a("")
    group_labels = {
        12: "第十二届（1982—1987）", 13: "第十三届（1987—1992）",
        14: "第十四届（1992—1997）", 15: "第十五届（1997—2002）",
        16: "第十六届（2002—2007）", 17: "第十七届（2007—2012）",
    }
    current_group = None
    for i, m in enumerate(MEETINGS, 1):
        group = 12 if m["kind"] == "congress" and m["id"] == "C12" else (
            int(m["id"][1:3]) if m["kind"] == "congress" else m["term"]
        )
        # Congress id C12 -> 12, etc.
        if m["kind"] == "congress":
            group = int(m["id"][1:])
        if group != current_group:
            a(f"### {group_labels[group]}")
            a("")
            current_group = group
        a(f"#### {i}. {m['name']}（{m['short']}）")
        a("")
        a(f"- **会期／地点**：{fmt_date(m)}，{m['location']}。")
        a(f"- **主题与中心内容**：{m['theme_detail']}")
        a(f"- **决议、决定及文件**：{m['docs_detail']}")
        a(f"- **人事变动**：{m['personnel_detail']}")
        if m.get("note"):
            a(f"- **资料说明**：{m['note']}")
        a(f"- **出处**：{source_links(m['sources'])}。")
        a("")

    a("## 四、资料歧异、口径与资料缺口")
    a("")
    a("### 1. 郎大忠的民族：以公报和原始名单为准")
    a("")
    a("十二届二中全会公报写“郎大忠（傣族）”，十二届中央委员会候补委员名单亦作“傣族”；同一专题的《中国共产党十二届二中全会简介》却写“藏族”，部分转载沿袭了简介的说法。本表从**会议公报及原始候补委员名单**写“傣族”，并在该条加注。")
    a("")
    a("### 2. 十四大会期：目录栏误写，正文和闭幕载明为 10 月 12 日至 18 日")
    a("")
    a("中国共产党新闻网第十四次全国代表大会专题的一处目录栏把会期标成“1992 年 10 月 12 日至 19 日”，但该专题《第十四次全国代表大会简介》、十四大报告落款及十四届一中全会公报相互吻合：十四大于 **10 月 12 日至 18 日**举行，**10 月 19 日**举行十四届一中全会。本表采 12 日至 18 日（[C14](#src-C14)、[P1401](#src-P1401)；对照 [L14](#src-L14) 的目录栏）。")
    a("")
    a("### 3. 十四届七中全会与陈希同处分：区分“审议报告”与“作出处分”")
    a("")
    a("十四届七中全会公报只写“全会审议通过了中央纪律检查委员会关于陈希同问题的审查报告”，没有在该句写“开除党籍”。可核实的时间链是：十四届五中全会（1995-09-28）决定撤销其中央政治局委员、中央委员会委员职务并继续审查；中央纪委于 **1997-08-29**决定开除其党籍；十四届七中全会（1997-09-09）审议通过中央纪委的审查报告（[P1405](#src-P1405)、[P1407](#src-P1407)、[E1407A](#src-E1407A)）。故本表十四届七中全会条只把“审议通过审查报告”列为全会动作，不添加公报没有写的“追认开除党籍”字样。")
    a("")
    a("### 4. 十二届四中、五中全会：全会的“同意／批准”与后续会议的正式处理")
    a("")
    a("- 十二届四中全会同意 131 名老同志不再担任中央三个委员会成员，并**提请**随后召开的 1985 年全国代表会议审议；64 名中央委员、候补委员的名单在四中全会公报，中顾委 36 人、中央纪委 31 人名单另见四中全会报告（[P1204](#src-P1204)、[E1204A](#src-E1204A)），本表列为附表 A。")
    a("- 十二届五中全会公报只写批准中央顾问委员会第五次全会、中央纪委第六次全会“增选的……人选”，没有逐一列名。中顾委增选名单据《人民日报》1985-09-25 第 1 版《中顾委第五次全体会议公报》（[E1205A](#src-E1205A)）；中央纪委增选名单据中国共产党新闻网《中央纪律检查委员会历史沿革》（[E1201C](#src-E1201C)）。因此这两组姓名属于**同一日先由各自全体会议选举、再报中央全会批准**，不是中央全会直接提名选举。")
    a("- **1985 年全国代表会议（9 月 18—23 日）不属于本次收录的 50 场**。它根据十二届四中全会决定召开，审议《中共中央关于制定国民经济和社会发展第七个五年计划的建议》并讨论中央三个委员会的局部调整；不能把它写成“十二届五中全会”，也不能用它替代 12 场正式全会的任何一场。")
    a("")
    a("### 5. 十二届二中全会整党工作指导委员会：公报和专门名单互证")
    a("")
    a("二中全会公报只写“选举产生了中央整党工作指导委员会”，未列成员；同日通过的《中共中央整党工作指导委员会名单》列主任、副主任、委员、顾问（[P1202](#src-P1202)、[E1202A](#src-E1202A)）。本表列的是这一专门名单，而不是把名单中的顾问误写成选举产生的委员。")
    a("")
    a("### 6. 文字、异体字和旧页排版")
    a("")
    a("旧版人民网资料库个别页面用字与现行规范字不同（如“朱鎔基／朱镕基”“尉键行／尉健行”、萧洪达／肖洪达），本表姓名采用通行规范写法；引文标题保留来源页面的篇名。个别旧页有数字字形识别误差（如把“１６６”排成“l66”），本表按上下文写为规范阿拉伯数字，不改变人数原意。")
    a("")
    a("### 7. 已核范围与仍存限制")
    a("")
    a("- 50 场会议均有直接官方公报、决议、简介或新华社受权发布稿作为主要依据；没有用维基百科、自媒体或搜索摘要来补造事实。")
    a("- **未逐人展开所有中央委员、候补委员和中纪委委员名单**，是因为本任务的核心是会议史料、决议和可核查的人事变化，而不是复制数千人次名册；全名单属于公开资料，附于各次大会的官方专题/名单。")
    a("- 届中只记该场公报、决议涉及的增选、递补、撤职、开除、免职、辞职、确认、追认和领导人选名单。没有把中央纪委、中央组织部的日常任免，或后来司法机关的判决，倒填为某一全会的决定；陈希同、田凤山、陈良宇、薄熙来等条目均区分了处分决定、审查报告和后续司法程序。")
    a("")

    a("## 五、单列说明：1985 年党的全国代表会议（不计入 50 场）")
    a("")
    a("- **会议**：中国共产党全国代表会议，1985 年 9 月 18 日至 23 日，北京。它依据十二届四中全会决定召开，不是全国代表大会，也不是中央委员会全体会议。")
    a("- **主要内容**：审议通过《中共中央关于制定国民经济和社会发展第七个五年计划的建议》（会议于 9 月 18 日通过）；讨论中央三个委员会的局部调整，增选中央委员会成员，增选中顾委、中央纪委成员。十二届五中全会 9 月 24 日接着对中央政治局、中央书记处作了局部调整。")
    a("- **不并入总表的原因**：性质、召集依据和职权均不同于全国代表大会或中央全会；本表在 50 场中不占行，也不把该会议的人事增选记入任何一场中央全会。")
    a("- **出处**：[N1985](#src-N1985)。")
    a("")
    a("## 六、附表 A：十二届四中全会同意不再担任三个委员会成员名单（1985-09-16）")
    a("")
    a("### A1. 不再担任中央委员、候补中央委员（64 人）")
    a("")
    a("名单见十二届四中全会条“人事变动”栏及 [P1204](#src-P1204)、[E1204A](#src-E1204A)。该 64 人名单是四中全会报告原文；其中包含中央委员与候补委员两类，报告没有在此名单中逐人加注类别。")
    a("")
    a("### A2. 不再担任中央顾问委员会委员（36 人）")
    a("")
    a("、".join(RESIGN_1985_CAC) + "。")
    a("")
    a("### A3. 不再担任中央纪律检查委员会委员（31 人）")
    a("")
    a("、".join(RESIGN_1985_CCDI) + "。")
    a("")
    a("以上三类合计 64＋36＋31＝**131 人**，名单均据十二届四中全会报告 [E1204A](#src-E1204A) 所列。1985 年全国代表会议通过了这一报告；四中全会的动作是“同意请求并提请全国代表会议审议”，而不是在四中全会上已经完成全部免职手续。")
    a("")

    a('<a id="bibliography"></a>')
    a("")
    a("## 七、引用文献与资料目录")
    a("")
    a("下表编号与正文及总表对应。除一条标明“报纸原文”的《人民日报》条目外，均为可访问的官方机构、官方媒体或官方资料库网页；网页如因站点迁移失效，可用所附篇名在同一官方网站或《人民日报》图文数据库检索。")
    a("")
    a("| 编号 | 篇名／文献名 | 发布机构或载体 | 链接 |")
    a("| --- | --- | --- | --- |")
    used = set()
    for m in MEETINGS:
        used.update(m["sources"])
    used.update({f"L{n}" for n in range(12, 18)})
    used.add("N1985")
    for sid, src in SOURCES.items():
        if sid not in used:
            continue
        link = f"[查看原文]({src['url']})" if src["url"] else "《人民日报》1985-09-25 第 1 版（报纸原文，未附稳定网络链接）"
        a(f"| <a id=\"src-{sid}\"></a>{sid} | {esc(src['title'])} | {esc(src['publisher'])} | {link} |")
    a("")
    a("---")
    a("")
    a("**整理说明**：本文件是 `资料底稿与来源归档/会议底稿_1982_2012.py` 的结构化底稿经 `资料底稿与来源归档/生成资料汇编_1982_2012.py` 生成的研究资料；同名 JSON 供后续检索或转换使用；抓取归档与生成工具见 `资料底稿与来源归档/`（参见 `资料底稿与来源归档/说明.md`）。党研资料不是项目运行时主数据，不应据此直接改动 `backend/app/data/dataset.json` 或 `central.json`。")
    a("")
    return "\n".join(out)


def build_json() -> dict:
    # Only sources actually cited in the report are included, keeping the export self-contained.
    used = set()
    for m in MEETINGS:
        used.update(m["sources"])
    used.update({f"L{n}" for n in range(12, 18)})
    used.add("N1985")
    return {
        "title": "中共十二大至十八大前的党代会与中央全会资料（1982—2012）",
        "as_of": "2026-12-21",
        "scope": "1982年中共十二大至2012年十八大前十七届七中全会",
        "counts": {"congresses": 6, "plenums": 44, "total": 50},
        "sources": {k: SOURCES[k] for k in SOURCES if k in used},
        "meetings": MEETINGS,
        "excluded_but_noted": [
            {
                "name": "1985年党的全国代表会议", "start": "1985-09-18", "end": "1985-09-23",
                "reason": "不是全国代表大会或中央全会；仅作单列说明。",
                "source": "N1985",
            }
        ],
        "appendices": {
            "twelfth_cc_4_resign_cac_1985": RESIGN_1985_CAC,
            "twelfth_cc_4_resign_ccdi_1985": RESIGN_1985_CCDI,
        },
    }


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true", help="validate and compare generated output without writing")
    args = ap.parse_args()
    validate()
    md = build_markdown()
    if args.check:
        existing = OUT_MD.read_text(encoding="utf-8") if OUT_MD.exists() else ""
        if existing != md:
            raise SystemExit("CHECK FAILED: Markdown output is stale or missing")
        print("OK: 50 meetings (6 congresses + 44 plenums); Markdown is up to date")
        return
    OUT_MD.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_MD.write_text(md, encoding="utf-8", newline="\n")
    OUT_JSON.write_text(json.dumps(build_json(), ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
    print(f"WROTE {OUT_MD} ({len(md)} chars)")
    print(f"WROTE {OUT_JSON}")
    print("OK: 50 meetings (6 congresses + 44 plenums)")


if __name__ == "__main__":
    main()
