"""Compile and check the bounded release. No filesystem or application dependencies."""
from collections import Counter

from .membership import (
    BODY, END, ORG_START, START, TERM, TERM_COVERAGE_START, TERM_ID,
    legacy_memberships, migrate_memberships,
)
from .time_rules import bounds, iso, overlap, state
from .resume import validate_entry
from .versions import VersionIndex, covers
from .committees import compile_terms, validate_terms
from .evidence import validate_evidence

SCOPE = {"schema_version": 1, "term_id": TERM_ID, "organization_id": BODY, "ordinal": TERM,
         "coverage_start": TERM_COVERAGE_START, "coverage_end": END,
         "organization_coverage_start": ORG_START}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def period(row):
    start = iso(row["start_date"])
    end = iso(row.get("end_date") or END)
    check(ORG_START <= start <= end <= END, f"outside pilot: {row['id']}")
    return start, end


def base_versions(data, links):
    # The original entity holds the attributes of its first known version.
    # These are observation windows, never inferred founding or abolition dates.
    lives, navigation, posts = [], [], []
    orgs = {r["id"]: r for r in data["organizations"]}
    for oid, org in orgs.items():
        # The committee body's own terms start before the 2015 organization
        # observation window; keep its life aligned with TERM_COVERAGE_START so
        # cc:18/cc:19 term lifetimes validate without widening other orgs.
        lower = TERM_COVERAGE_START if oid == BODY else ORG_START
        start, end = max(lower, org["valid_from"] or lower), min(END, org.get("valid_to") or END)
        if start > end:
            continue
        if not org["institution_type"].endswith("group"):
            lives.append({"organization_id": oid, "start_date": start, "end_date": end})
        if parent := org.get("parent_id"):
            parent_row = orgs[parent]
            left = max(start, parent_row["valid_from"] or ORG_START)
            right = min(end, parent_row.get("valid_to") or END)
            if left <= right:
                navigation.append({"from_org": parent, "to_org": oid,
                                   "start_date": left, "end_date": right})
    active = {t["position_id"] for t in data["tenures"] if overlap(t)}
    for post in data["positions"]:
        if post["id"] not in active:
            continue
        oid = post.get("organization_id") or links.get(post["id"])
        org = orgs.get(oid, {})
        extra = {}
        if post.get("region_code"):
            check(org.get("scope") == "province" and org["team"] == post["category"]
                  and org["region_code"] == post["region_code"], "incorrect provincial assignment")
            extra = {"verification_status": org["verification_status"], "source_id": org["source_id"]}
        posts.append({"position_id": post["id"], "seat_id": post.get("code") or post["position_uid"],
                      "organization_id": oid, "region_code": post.get("region_code"),
                      "start_date": max(ORG_START, org.get("valid_from") or ORG_START),
                      "end_date": min(END, org.get("valid_to") or END), **extra})
    return {"organization_lives": lives, "navigation": navigation, "position_versions": posts}


def migrate(data, supplements, links):
    original = data["central_memberships"]
    data["temporal"] = {**SCOPE, **base_versions(data, links), **supplements,
                        "mandates": migrate_memberships(data),
                        "position_view_aliases": data.get("position_view_aliases", [])}
    check(original == legacy_memberships(data), "lossy membership migration")


def legacy_snapshot(data):
    """Build the previous JSON shape in memory without changing the release."""
    result = {key: value for key, value in data.items()
              if key not in {"temporal", "central_membership_updates"}}
    result["central_memberships"] = legacy_memberships(data)
    return result


def validate_mandates(data, model, people, sources):
    ids, elections, promotions, bindings = set(), set(), set(), set()
    counts = Counter()
    positions = {"member": set(), "alternate": set()}
    election_sources = {}
    for m in model["mandates"]:
        mid, actions = m["id"], m["actions"]
        check(mid not in ids and 1 <= len(actions) <= 2, f"duplicate/invalid mandate {mid}")
        ids.add(mid)
        entry = actions[0]
        check(entry["kind"] == "elect" and entry["effective_on"] == START and
              entry["role"] in ("member", "alternate"), f"invalid election {mid}")
        counts[entry["role"]] += 1
        check(("officer_id" in m) != ("binding_conflict" in m), f"bad binding {mid}")
        candidates = [m["officer_id"]] if "officer_id" in m else [
            m["binding_conflict"]["before"], m["binding_conflict"]["after"]]
        for oid in candidates:
            check(oid in people and oid not in bindings, f"unknown/duplicate officer {oid}")
            bindings.add(oid)
        if "binding_conflict" in m:
            check(actions[-1]["kind"] == "promote" and m["binding_conflict"]["review"],
                  f"unexplained conflict {mid}")
        ref = entry["evidence"]
        key = (ref["source_id"], ref["ordinal"])
        check(ref["scope"] == "election" and key not in elections and
              mid == f"{TERM_ID}:{key[0]}:{key[1]}", f"invalid election locator {mid}")
        elections.add(key)
        role = entry["role"]
        check(election_sources.setdefault(role, key[0]) == key[0], "inconsistent election source")
        positions[role].add(key[1])
        if len(actions) == 2:
            change = actions[-1]
            check(START < iso(change["effective_on"]) <= END, f"invalid transition date {mid}")
            if change["kind"] == "promote":
                ref = change["evidence"]
                key = (ref["source_id"], ref["ordinal"])
                check(entry["role"] == "alternate" and change["role"] == "member"
                      and ref["scope"] == "promotion" and key not in promotions,
                      f"invalid promotion {mid}")
                promotions.add(key)
            else:
                check(change["kind"] == "leave" and change["reason"] in
                      {"expelled", "removed", "resigned", "deceased"}, f"invalid exit {mid}")
                check("role" not in change and ("evidence" not in change or
                      change["evidence"]["scope"] == change["reason"]), f"invalid exit evidence {mid}")
        if "review" in m:
            check(m["review"]["evidence"] or m["review"].get("verification") == "unverified",
                  f"review without evidence {mid}")
            check(START <= iso(m["review"]["start_date"]) <=
                  (actions[-1]["effective_on"] if len(actions) == 2 else END), f"review date {mid}")
        for action in actions:
            check(action.get("evidence") or action.get("verification") == "unverified",
                  f"action without evidence {mid}")
        if "profile_evidence" in m:
            check(m["profile_evidence"]["scope"] == "profile", f"wrong binding evidence {mid}")
    composition = data["central_term_composition"][str(TERM)]
    check(counts == {"member": composition["members"], "alternate": composition["alternates"]},
          "term composition mismatch")
    for role, ordinals in positions.items():
        check(ordinals == set(range(1, counts[role] + 1)), f"incomplete {role} ordinals")
    deferred = set()
    for r in data["central_membership_updates"]:
        key = r["mandate_id"]
        check(key in ids and key not in deferred and iso(r["status_date"]) > END and
              r["review_date"] == r["status_date"] and r["status"] == "under_investigation",
              "invalid outside update")
        deferred.add(key)
    for group in ("central_memberships", "central_unlinked_roster"):
        check(all(x["term"] != TERM for rows in data[group].values() for x in rows),
              "legacy copy of migrated term")
    for rows in legacy_memberships(data).values():
        for r in rows:
            if r["term"] == TERM:
                for ref in r["evidence"]:
                    check(ref["source_id"] in sources, "missing committee source")
                    source = sources[ref["source_id"]]
                    check(source["source_type"] in ("official", "official_media") and
                          source.get("url", "").startswith(("https://", "http://")), "invalid committee source")


def check_hierarchy(edges):
    # At each insertion boundary only edges alive on that day can form a cycle.
    for day in {e["start_date"] for e in edges}:
        parents = {}
        for e in edges:
            if e["start_date"] <= day <= (e.get("end_date") or END):
                child = e["to_org"]
                check(child not in parents, f"multiple parents {child} on {day}")
                parents[child] = e["from_org"]
        for node in parents:
            seen = set()
            while node in parents:
                check(node not in seen, f"hierarchy cycle on {day}")
                seen.add(node)
                node = parents[node]


def validate(data, rank_codes=()):
    model = data["temporal"]
    check(all(model[k] == v for k, v in SCOPE.items()), "unexpected temporal scope")
    term, = [t for t in data["central_terms"] if t["ordinal"] == TERM]
    check(term["start"] == START and term["end"] >= END and data["meta"]["coverage_end"] >= END,
          "invalid term coverage")
    local = [r for r in model["position_versions"] if r["region_code"]]
    links = {r["position_id"]: r["organization_id"] for r in local}
    for key, expected in base_versions(data, links).items():
        check(model[key] == expected, f"stale temporal index: {key}")
    people = {r["id"] for r in data["officers"]}
    sources = {s["id"]: s for s in data["sources"]}
    validate_mandates(data, model, people, sources)
    lives = {r["organization_id"]: r for r in model["organization_lives"]}
    check(BODY in lives, "missing committee")
    check(len(lives) == len(model["organization_lives"]), "duplicate organization")
    org_ids = [r["id"] for r in data["organizations"]]
    check(len(set(org_ids)) == len(org_ids), "duplicate organization key")
    regions = {r["code"] for r in data["regions"]}
    for org in data["organizations"]:
        if org.get("scope") == "province":
            check(org["region_code"] in regions and org["source_id"] in sources
                  and org["id"] in links.values() and org["verification_status"] == "provisional",
                  "invalid provincial organization")
    seats = set()
    for row in model["position_versions"]:
        check(row["seat_id"] and row["seat_id"] not in seats, "duplicate seat")
        seats.add(row["seat_id"])
        period({**row, "id": row["position_id"]})
        check(row["organization_id"] in lives if row["organization_id"] else row["region_code"] in regions,
              "post without organization or region")
    for alias in model.get("position_view_aliases", []):
        canonical = next((row for row in model["position_versions"]
                          if row["position_id"] == alias["position_id"]), None)
        check(
            canonical is not None
            and canonical["seat_id"] == alias["equivalent_seat_id"]
            and alias["seat_id"] != alias["equivalent_seat_id"]
            and alias.get("policy") == "same_raw_appointment_not_duplicate_tenure"
            and alias["organization_id"] in lives,
            f"invalid position alias {alias}",
        )
    check_hierarchy(model["navigation"])
    tenures = {t["id"]: t for t in data["tenures"]}
    posts = {r["position_id"]: r["organization_id"] for r in model["position_versions"]}
    mandates = {m["id"] for m in model["mandates"]}
    for doc in model["documents"]:
        source = sources[doc["source_id"]]
        check(source["source_type"] in {"official", "official_media"} and source["confidence"] == "verified"
              and source["url"].startswith(("https://", "http://")) and doc["locator"]
              and START <= iso(doc["observed_on"]) <= iso(source["published_at"]) <= END,
              "invalid supporting document")
        if doc["kind"] == "npc_termination_notice":
            check(doc["candidate_mandates"] and set(doc["candidate_mandates"]) <= mandates
                  and "officer_id" not in doc, "invalid notice candidate")
            continue
        check(doc["organization_id"] in lives and doc["kind"] in
              {"inauguration", "reform_plan", "in_office", "appointment_notice"}, "invalid observation")
        if doc["kind"] in {"in_office", "appointment_notice"}:
            t = tenures[doc["tenure_id"]]
            check(t["officer_id"] == doc["officer_id"] and posts[t["position_id"]] == doc["organization_id"],
                  "incorrect appointment document")
    keys = set()
    versions = VersionIndex(data, strict=True, ranks=rank_codes)
    existing_edges = {}
    succession_keys = set()
    for section in ("organization_changes", "position_changes", "organization_relations", "successions",
                    "resume_entries", "committee_terms", "committee_actions"):
        for r in model.get(section, []):
            check(r["id"] not in keys, "duplicate fact")
            keys.add(r["id"])
            src = sources[r["source_id"]]
            check(isinstance(r["id"], str) and r["id"].strip() and type(r.get("verified", False)) is bool,
                  "invalid fact metadata")
            check(not r.get("verified") or str(r.get("locator") or "").strip(), "missing evidence locator")
            check(not r.get("verified") or (src["source_type"] in {"official", "official_media"}
                  and src.get("confidence") == "verified"
                  and src.get("url", "").startswith(("https://", "http://"))),
                  "unverified source")
            if section in {"organization_changes", "position_changes"}:
                continue
            if section in {"committee_terms", "committee_actions"}:
                check(isinstance(r.get("locator"), str) and r["locator"].strip(), "missing committee locator")
                continue
            if section == "resume_entries":
                validate_entry(r, people, lives, tenures, versions.positions, rank_codes)
                continue
            a, b = r["from_org"], r["to_org"]
            check(a in lives and b in lives and a != b and isinstance(r["scope"], str)
                  and r["scope"].strip(), "invalid organizational edge")
            if section == "successions":
                check(ORG_START <= iso(r["effective_on"]) <= END and
                      r.get("kind", "transfer") in {"merge", "split", "transfer", "absorb"},
                      "invalid succession")
                key = (a, b, r["effective_on"], r["scope"])
                check(key not in succession_keys, "duplicate succession")
                succession_keys.add(key)
                continue
            left, right = period(r)
            check(r["kind"] in {"administrative_parent", "leadership", "guidance", "supervision", "hosted_by"}
                  and all(covers(versions.organizations[o], left, right) for o in (a, b)),
                  "invalid relationship type or lifetime")
            intervals = existing_edges.setdefault((a, b, r["kind"], r["scope"].strip()), [])
            check(all(right < prev or left > last for prev, last in intervals), "duplicate relationship period")
            intervals.append((left, right))
    validate_terms(model, people, sources, versions)
    terms = compile_terms(model)
    for term_id, compiled in terms.items():
        composition = data.get("central_term_composition", {}).get(str(compiled["ordinal"]))
        if not composition:
            continue
        first_actions = Counter(
            action["role"] for mandate in compiled["mandates"]
            for action in mandate["actions"][:1]
            if action["kind"] in {"elect", "reelect"} and action["effective_on"] == compiled["start_date"]
        )
        check(first_actions == {"member": composition["members"], "alternate": composition["alternates"]},
              f"term composition mismatch {term_id}")
    validate_evidence(data, keys, people, sources)
    check_hierarchy([r for r in model["organization_relations"] if r["kind"] == "administrative_parent"])
