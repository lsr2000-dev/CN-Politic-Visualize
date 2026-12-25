"""Read-only audit of a single dataset snapshot, independent of the timeline."""
from collections import defaultdict
from datetime import date

from ..core.vocabulary import committee_label
from ..temporal.membership import legacy_memberships


def quality_report(data: dict) -> dict:
    data = {**data, "central_memberships": legacy_memberships(data)}
    people = {r["id"]: r for r in data["officers"]}
    posts = {r["id"]: r for r in data["positions"]}
    regions = {r["code"]: r["name"] for r in data["regions"]}
    sources = {r["id"]: r for r in data["sources"]}
    official = {
        key for key, s in sources.items()
        if s.get("source_type") in {"official", "official_media"}
        and s.get("confidence") == "verified" and (s.get("url") or "").startswith("https://")
    }
    rows = []
    terms = []
    totals = {}
    for period in data["central_terms"]:
        term = period["ordinal"]
        composition = data["central_term_composition"].get(str(term))
        if composition:
            total = composition["members"] + composition["alternates"]
            totals[term] = dict(term=term, label=period["label"], total=total, linked=0, documented=0)
            terms.append(totals[term])

    def add(group, key, title, detail, issues, refs, officer_id=None, term=None, region=None):
        rows.append(dict(group=group, key=str(key), title=title, detail=detail, issues=issues,
                         sources=sorted(set(refs)), officer_id=officer_id, term=term, region=region))

    for group in ("central_memberships", "central_unlinked_roster"):
        for key, records in data[group].items():
            oid = int(key) if group == "central_memberships" else None
            for rec in records:
                term = rec["term"]
                if term not in totals:
                    continue
                name = rec.get("source_name") or people.get(oid, {}).get("name", "未知档案")
                evidence = rec.get("evidence", [])
                refs = [e["source_id"] for e in evidence]
                initial = not rec.get("replacement")
                scope = "election" if initial else "promotion"
                documented = any(e["scope"] == scope and e["source_id"] in official for e in evidence)
                issues = []
                if oid not in people:
                    issues.append("未关联档案" if oid is None else "档案不存在")
                if not documented:
                    issues.append("缺官方名单")
                if any(e.get("review") for e in evidence):
                    issues.append("关联待核验")
                if rec.get("status_date_basis") == "publication":
                    issues.append("事件日待核验")
                scopes = {e["scope"] for e in evidence if e["source_id"] in official}
                if rec.get("review_date") and not scopes.intersection({"review", "suspension"}):
                    issues.append("缺审查通报")
                if rec.get("status") == "deceased" and "deceased" not in scopes:
                    issues.append("缺逝世依据")
                if initial:
                    totals[term]["linked"] += int(oid in people)
                    totals[term]["documented"] += int(documented)
                locator = rec.get("roster_ref") or f"{term}/ID {oid}"
                add("roster", locator + ("" if initial else " 递补"), name,
                    committee_label(term, rec["type"]), issues, refs, oid, term)
                rows[-1]["initial"] = initial

    names = defaultdict(list)
    for person in people.values():
        names[person["name"]].append(person["id"])
    for oid, person in people.items():
        issues = [label for k, label in (("birth_year", "缺出生年"), ("native_place", "缺籍贯"),
                                       ("ethnicity", "缺民族")) if not person.get(k)]
        evidence_fields = {
            field for ref in (person.get("profile_evidence") or [])
            for field in ref.get("fields", [])
        }
        birth_supported = person.get("birth_year_verified") is True or "birth_year" in evidence_fields
        if person.get("birth_year") and not birth_supported:
            issues.append("出生年待核验")
        if len(names[person["name"]]) > 1:
            issues.append("同名待区分")
        if person.get("native_place_verified") is False:
            issues.append("籍贯待核验")
        if person.get("birth_year_verified") is False:
            issues.append("出生年待核验")
        refs = [person[k] for k in ("profile_source_id", "native_place_source_id", "birth_year_source_id") if person.get(k)]
        add("people", oid, person["name"], person["slug"], issues, refs, oid)

    by_post = defaultdict(list)
    verified = 0
    tenures = {}
    for t in data["tenures"]:
        pid, oid, sid = t["position_id"], t["officer_id"], t.get("source_id")
        post = posts.get(pid, {})
        issues = []
        if sid not in sources:
            issues.append("缺信源")
        elif sid not in official:
            issues.append("缺官方依据")
        elif t.get("end_source_id") is not None and t["end_source_id"] not in official:
            issues.append("任期结束依据待核")
        elif not t.get("verified"):
            issues.append("任职待核验")
        verified_source = not issues
        verified += int(verified_source)
        if not post or oid not in people:
            issues.append("关联不存在")
        start, end = t.get("start_date"), t.get("end_date")
        try:
            first = date.fromisoformat(start or "")
            last = date.fromisoformat(end) if end else date.max
            if first > last:
                issues.append("日期倒置")
            else:
                by_post[pid].append((first, last, t, issues))
        except (ValueError, TypeError):
            issues.append("日期缺失或无效")
        region = regions.get(post.get("region_code"), "中央机构")
        name = people.get(oid, {}).get("name", "未知档案")
        title = t.get("title") or post.get("full_title") or post.get("title")
        refs = [t[k] for k in ("source_id", "end_source_id") if t.get(k) is not None]
        add("tenures", t["id"], name, f"{title} · {start or '日期缺失'} — {end or '至今'}",
            issues, refs, oid, region=region)
        rows[-1]["verified"] = verified_source
        rows[-1]["position_uid"] = post.get("position_uid")
        if t.get("end_source_id"):
            rows[-1]["end_source_id"] = t["end_source_id"]
        tenures[t["id"]] = rows[-1]

    for pid, periods in by_post.items():
        singular = posts.get(pid, {}).get("is_singular")
        periods.sort(key=lambda p: (p[0], p[1]))
        active = []
        covered_until = None
        for start, end, t, issues in periods:
            active = [p for p in active if p[1] >= start]
            for _, prior_end, prior, prior_issues in active:
                if t["officer_id"] == prior["officer_id"]:
                    problem = "同人任期重叠"
                elif singular and not any(r.get("is_plural") or r.get("is_acting") for r in (prior, t)):
                    problem = "同日交接待核" if prior_end == start else "单人岗位交叠待核"
                else:
                    continue
                for target in (issues, prior_issues):
                    if problem not in target:
                        target.append(problem)
                for a, b in ((prior, t), (t, prior)):
                    other = tenures[b["id"]]
                    tenures[a["id"]].setdefault("related", []).append(
                        f'{other["title"]} #{b["id"]} · {b["start_date"]} — {b.get("end_date") or "至今"}'
                    )
            if singular and covered_until and (start - covered_until).days > 1:
                issues.append("前序记录有间隔")
                tenures[t["id"]].setdefault("related", []).append(
                    f"前段截至 {covered_until} · 相隔 {(start - covered_until).days - 1} 天"
                )
            covered_until = max(covered_until or end, end)
            active.append((start, end, t, issues))

    for org in data["organizations"]:
        if org.get("creation_source_id"):
            add("organizations", org["id"], org["name"], f'组建依据 · {org["valid_from"]}',
                [], [org["creation_source_id"]])
    for r in data["identities"]:
        oid, sid = r["person_id"], r.get("source_id")
        add("identities", r["id"], people.get(oid, {}).get("name", "未知档案"), r["label"],
            [] if sid in official else ["缺官方依据"], [sid] if sid is not None else [], oid, r["term"])
    return dict(terms=terms, rows=rows, verified_tenures=verified, dataset=data["meta"]["id"],
                sources=[dict(id=k, title=s["title"], publisher=s["publisher"], official=k in official,
                              published_at=s.get("published_at"), url=s.get("url") if k in official else None)
                         for k, s in sorted(sources.items())])


def quality_page(data: dict, *, group: str = "", term: int = 0, region: str = "",
                 issue: str = "", search: str = "", source: int | None = None,
                 page: int = 1, page_size: int = 30) -> dict:
    """Return a filtered, server-paginated quality report while keeping the full report contract intact."""
    report = quality_report(data)
    rows = report["rows"]
    counts = {key: 0 for key in ("roster", "people", "tenures", "identities", "organizations")}
    refs = {}
    for row in rows:
        counts[row["group"]] = counts.get(row["group"], 0) + 1
        for source_id in row["sources"]:
            refs[source_id] = refs.get(source_id, 0) + 1
    missing = sum(1 for row in rows if row.get("initial") and row["officer_id"] is None)
    base = ([row for row in rows if source in row["sources"]]
            if source is not None else [row for row in rows if row["group"] == group])
    issues = sorted({label for row in base for label in row["issues"]})
    regions = sorted({row["region"] for row in base if row.get("region")})

    def matches(row: dict) -> bool:
        if term and row["term"] != term:
            return False
        if region and row["region"] != region:
            return False
        if issue == "unlinked":
            if not (row.get("initial") and row["officer_id"] is None):
                return False
        elif issue == "verified":
            if row.get("verified") is not True:
                return False
        elif issue == "unverified":
            if row.get("verified") is not False:
                return False
        elif issue == "*":
            if not row["issues"]:
                return False
        elif issue and issue not in row["issues"]:
            return False
        needle = search.strip()
        if needle:
            haystack = " ".join([row["title"], row["detail"], row["key"],
                                 str(row.get("position_uid") or ""),
                                 "" if row["officer_id"] is None else str(row["officer_id"]),
                                 *row["issues"]])
            if needle not in haystack:
                return False
        return True

    filtered = [row for row in base if matches(row)]
    start = (page - 1) * page_size
    return {**report, "rows": filtered[start:start + page_size], "total": len(filtered),
            "page": page, "page_size": page_size, "counts": counts, "issues": issues,
            "regions": regions, "missing": missing, "refs": refs}
