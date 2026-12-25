"""Read-only issues for the current term-20 snapshot, with stable record locators."""
from collections import Counter, defaultdict
from datetime import date

from ..temporal.evidence import official
from ..temporal.identities import is_identity_tenure
from ..temporal.membership import START, END, TERM_ID
from ..temporal.time_rules import bounds
from ..temporal.versions import covers

CATEGORIES = {
    "people": "人员", "resume": "履历", "tenures": "任职", "organizations": "机构",
    "relations": "关系", "committee": "委员", "sources": "来源", "time": "时间",
    "consistency": "跨入口一致性",
}


def term20_report(index, central, query, day: date) -> dict:
    """Audit the release, using day only for the cross-view comparison."""
    issues = []
    sources = index.sources
    used = set()
    people = set(index.by_person) | set(index.resume) | set(index.identities) | set(index.events)
    committee_people = set()
    by_post = defaultdict(list)
    checks = {}

    def add(group, code, subject, key, title, detail, *, priority=2, officer=None, post=None,
            org=None, refs=(), related=(), field=None, leads=None):
        source_ids = sorted({sid for sid in refs if sid is not None})
        used.update(source_ids)
        locator = f"{subject}:{key}"
        links = [locator, *related]
        if officer is not None:
            links.append(f"officer:{officer}")
        if post:
            links.append(f"position:{post}")
        if org:
            links.append(f"organization:{org}")
        issues.append(dict(id=f"{code}/{locator}", group=group, code=code, subject=subject, key=key,
                           title=title, detail=detail, priority=priority, officer_id=officer,
                           position_uid=post, organization_id=org, sources=source_ids,
                           links=sorted(set(links)), field=field, **({"leads": leads} if leads else {})))

    def has_source(sid):
        return sid in sources and official(sources[sid]) and bool(sources[sid].get("published_at"))

    def name(oid):
        return index.people.get(oid, {}).get("name", "未绑定档案")

    def field_issues(subject, row, title, **links):
        for field, finding in row.get("field_evidence", {}).items():
            refs = [r["source_id"] for r in finding["history"] if r.get("source_id") is not None]
            used.update(refs)
            if finding["status"] in {"disputed", "withdrawn", "unknown"}:
                message = {"disputed": "依据冲突", "withdrawn": "依据已撤回", "unknown": "线索待核"}[finding["status"]]
                add("sources", f"field_{field}_{finding['status']}", subject, row["id"], title,
                    f"{field} · {message}，请复核原文及修订历史", refs=refs,
                    priority=1, field=field, **links)

    # The term-20 quality queue intentionally stays scoped to cc:20; historical
    # cc:18/cc:19 terms are available through the temporal APIs but have their
    # own later review batches.
    for term in [index.committees[TERM_ID]] if TERM_ID in index.committees else []:
        for m in term["mandates"]:
            oid = m.get("officer_id")
            if oid is not None:
                people.add(oid)
                committee_people.add(oid)
            links = dict(officer=oid, org=term["organization_id"])
            refs = [a.get("evidence", {}).get("source_id") for a in m["actions"]]
            used.update(s for s in refs if s is not None)
            title = name(oid)
            if conflict := m.get("binding_conflict"):
                candidates = [conflict["before"], conflict["after"]]
                people.update(candidates)
                add("committee", "binding_conflict", "mandate", m["id"], "委员档案关联争议",
                    " · ".join(f"{name(i)} #{i}" for i in candidates) + "。分别复核档案和递补原文。",
                    priority=1, refs=refs, related=[f"officer:{i}" for i in candidates], **links)
            elif oid is None:
                add("committee", "unbound", "mandate", m["id"], title, "资格未绑定人员档案",
                    priority=1, refs=refs, **links)
            if review := m.get("review"):
                evidence = [r["source_id"] for r in review["evidence"]]
                used.update(evidence)
                if not any(map(has_source, evidence)):
                    add("committee", "review_source", "mandate", m["id"], title,
                        f"{review['start_date']} 的审查状态缺独立通报", priority=1, refs=refs + evidence, **links)
            for a, sid in zip(m["actions"], refs):
                if not has_source(sid) or a["evidence"].get("verified") is False:
                    detail = "离任缺独立依据" if a["kind"] == "leave" else "资格变动缺已核验依据"
                    add("committee", "action_" + a.get("id", a["kind"]), "mandate", m["id"], title,
                        f"{a['effective_on']} · {detail}", priority=1, refs=refs, **links)
            field_issues("mandate", m, title, **links)

    for oid in sorted(people):
        person = index.people[oid]
        missing = [label for key, label in (("birth_year", "出生年"), ("native_place", "籍贯"),
                                             ("ethnicity", "民族")) if not person.get(key)]
        if missing or person.get("native_place_verified") is False or person.get("birth_year_verified") is False:
            text = ["缺" + "、".join(missing)] if missing else []
            if person.get("birth_year_verified") is False:
                text.append("出生年待核验")
            if person.get("native_place_verified") is False:
                text.append("籍贯待核验")
            add("people", "profile", "officer", oid, name(oid), " · ".join(text), officer=oid,
                refs=[person.get("profile_source_id"), person.get("native_place_source_id")], priority=3)
        entries = index.resume.get(oid, [])
        if review := person.get("profile_review"):
            add("resume", "profile_lead", "officer", oid, name(oid), review["reason"],
                officer=oid, related=["mandate:" + review["mandate_id"]],
                refs=[r["source_id"] for r in review["leads"]], leads=review["leads"])
        elif not entries and not person.get("bio"):
            add("resume", "no_resume", "officer", oid, name(oid),
                "未收录履历原文或补充经历，已有任职可单独查阅", officer=oid, priority=3)
        elif not entries and oid in committee_people:
            citations = [r["source_id"] for r in person.get("profile_evidence", []) if "bio" in r["fields"]]
            add("resume", "bio_only", "officer", oid, name(oid),
                "仅有简历摘记，需核对原文时段后逐段录入。" if citations else "简历摘记缺字段出处，需先核实来源。",
                officer=oid, refs=citations, priority=3)
        for entry in entries:
            used.add(entry["source_id"])
            if entry.get("mapping") == "partial" or not entry.get("verified"):
                add("resume", "resume_review", "resume", entry["id"], name(oid),
                    entry.get("unmapped_text") or "履历原文待核验", officer=oid,
                    refs=[entry["source_id"]], related=[f"tenure:{t}" for t in entry.get("tenure_ids", [])])

    for org in index.lives:
        row = index.orgs[org]
        if row.get("verification_status") == "provisional":
            local = row.get("scope") == "province"
            add("organizations", "province_link" if local else "org_source", "organization", org, row["name"],
                "地方机构与岗位归属待核验" if local else "机构登记依据待核验",
                refs=[row.get("source_id"), row.get("creation_source_id")], org=org)

    for edge in index.model["organization_relations"]:
        a, b = edge["from_org"], edge["to_org"]
        used.add(edge["source_id"])
        title = index.orgs[a]["name"] + " → " + index.orgs[b]["name"]
        links = dict(org=b, related=[f"organization:{a}"], refs=[edge["source_id"]])
        if not edge.get("verified") or not edge.get("locator") or not has_source(edge["source_id"]):
            add("relations", "edge_source", "relation", edge["id"], title, "关系依据或原文位置待核", **links)
        if not all(covers(index.history.organizations[o], edge["start_date"], edge.get("end_date") or END)
                   for o in (a, b)):
            add("relations", "edge_lifetime", "relation", edge["id"], title, "关系超出机构存续期", priority=1, **links)

    for pid, records in index.by_post.items():
        uid = index.posts[pid]["position_uid"]
        for t in records:
            tid, oid = t["id"], t["officer_id"]
            view = index.tenure(t, END)
            links = dict(officer=oid, post=uid, org=view["organization_id"])
            title = f"{name(oid)} · {view['position_title']}"
            refs = [t.get("source_id"), t.get("end_source_id")]
            used.update(s for s in refs if s is not None)
            if not t.get("verified") or not has_source(refs[0]):
                add("tenures", "start_source", "tenure", tid, title, f"起任依据待核 · {t['start_date']}",
                    field="start_date", refs=refs[:1], **links)
            if t.get("end_date") and not has_source(refs[1]):
                add("tenures", "end_source", "tenure", tid, title, f"缺独立离任依据 · {t['end_date']}",
                    field="end_date", refs=refs[1:], **links)
            if t.get("end_precision") in {"year", "month"}:
                add("time", "imprecise_end", "tenure", tid, title, f"结束边界精度待核 · {t['end_date']}",
                    priority=3, field="end_date", refs=refs, **links)
            for code, detail in (("before_organization", "早于机构观察窗口"),
                                 ("after_organization", "晚于机构观察窗口"),
                                 ("outside_position_lifetime", "不在岗位存续期内")):
                if code in view["issues"]:
                    add("time", code, "tenure", tid, title, f"{detail} · 起任 {t['start_date']}",
                        priority=1, refs=refs, **links)
            field_issues("tenure", t, title, **links)
            by_post[pid].append(t)

    for t in index.excluded_appointments():
        field_issues("tenure", t, f"原记录 #{t['id']} · {t['title']}",
                     officer=t["officer_id"], post=index.posts[t["position_id"]]["position_uid"])

    for pid, records in by_post.items():
        ordered = sorted(records, key=lambda r: (r["start_date"], r["id"]))
        for i, row in enumerate(ordered):
            for other in ordered[:i]:
                last = bounds(other.get("end_date"), other.get("end_precision"))[1] or END
                if last < row["start_date"]:
                    continue
                same = row["officer_id"] == other["officer_id"]
                if not same and (not index.posts[pid]["is_singular"] or
                                 any(t.get("is_acting") or t.get("is_plural") for t in (other, row))):
                    continue
                add("time", f"overlap_{other['id']}", "tenure", row["id"], row["title"],
                    f"任职 #{other['id']} 与 #{row['id']} 的日期可能重叠，请核对交接边界",
                    priority=1, officer=row["officer_id"], post=index.posts[pid]["position_uid"],
                    related=[f"tenure:{other['id']}", f"officer:{other['officer_id']}"])

    for sid in sorted(used):
        if not has_source(sid):
            source = sources.get(sid, {})
            add("sources", "source_metadata", "source", sid, source.get("title", "来源未登记"),
                "缺公开日期或未核验为官方材料", refs=[sid])

    _compare(index, central, query, day, add, checks)
    issues.sort(key=lambda r: (r["priority"], r["group"], r["id"]))
    counts = Counter(issue["group"] for issue in issues)
    return {"dataset_version": index.version, "coverage_start": START, "coverage_end": END,
            "relations_checked": len(index.model["organization_relations"]),
            "as_of": day.isoformat(), "checks": checks, "issues": issues,
            "categories": [{"key": k, "label": v, "count": counts[k]} for k, v in CATEGORIES.items()],
            "sources": [{"id": sid, "title": sources[sid]["title"], "published_at": sources[sid].get("published_at"),
                         "url": sources[sid].get("url") if official(sources[sid]) else None}
                        for sid in sorted(used) if sid in sources]}


def _compare(index, central, query, day, add, checks):
    stamp = day.isoformat()

    def compare(code, label, subject, key, expected, actual, **links):
        checks[label] = checks.get(label, 0) + 1
        if sorted(expected) != sorted(actual):
            add("consistency", f"{code}_{stamp}", subject, key, label + " · " + str(key),
                f"{stamp} · 时态查询 {sorted(expected)} · 旧接口 {sorted(actual)}",
                priority=1, **links)

    def signature(row):
        person = row["officer_id"] if "officer_id" in row else row["officer"]["id"]
        return f"#{row['tenure_id']} / 人员 {person} / {row['position_uid']}"

    for oid in index.by_person:
        expected = [signature(t) for t in index.officer(oid, stamp)["tenures"]
                    if t["status"] == "active" and not is_identity_tenure(t)]
        actual = [signature(t) for t in query.officer_profile(oid, day)["current"]]
        compare("person", "个人在任", "officer", oid, expected, actual, officer=oid)

    provincial = defaultdict(list)
    for org in index.lives:
        view = index.organization(org, stamp)
        current = set(view["active_tenure_ids"])
        expected = [signature(t) for t in view["tenures"] if t["id"] in current]
        if org in central.by_id:
            detail = central.institution(org, day)
            compare("org", "机构在任", "organization", org, expected,
                    [signature(t) for t in detail["leaders"]], org=org)
            compare("seat", "中央席位", "organization", org, expected,
                    [signature(t) for seat in detail["seats"] for t in seat["leaders"]], org=org)
        elif index.orgs[org].get("scope") == "province":
            provincial[index.orgs[org]["region_code"]].extend(expected)
    snapshot, _ = query.snapshot(day)
    actual = {region["region_code"]: [signature(t) for team in region["teams"].values()
                                      for t in team["members"]] for region in snapshot["regions"]}
    for code in provincial.keys() | actual.keys():
        compare("map", "地区地图", "region", code, provincial[code], actual.get(code, []))
    counts = index.committee(stamp)["counts"]
    stats = central.committee_stats(day)
    compare("roster", "委员在册", "organization", "party:central_committee",
            [f"委员 {counts['member']}", f"候补 {counts['alternate']}"],
            [f"委员 {stats['current_members']}", f"候补 {stats['current_alternates']}"])
