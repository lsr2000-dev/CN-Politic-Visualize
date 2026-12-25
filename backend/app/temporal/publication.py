"""Project dated evidence before deriving role periods, counts and histories."""
from .time_rules import effective, iso, overlap
from .committees import compile_terms
from .membership import TERM_ID
from .evidence import materialize, visible_links


def _source(source, cutoff):
    # Collection and verification timestamps are not evidence of publication.
    return {k: v for k, v in source.items()
            if k in {"id", "url", "publisher", "title", "source_type", "published_at", "event_date"}
            or (k in {"retrieved_at", "recorded_at", "verified_at"} and effective(v, cutoff))}


def _mandate(m, sources):
    # Only a contiguous, documented chain can support a role. Never reuse a
    # later transition to reconstruct a missing predecessor.
    actions = []
    for action in m["actions"]:
        if action.get("evidence", {}).get("source_id") not in sources:
            break
        actions.append(action)
    if not actions:
        return None
    out = {"id": m["id"], "actions": actions}
    if "field_evidence" in m:
        out["field_evidence"] = m["field_evidence"]
    if conflict := m.get("binding_conflict"):
        if any(a["kind"] == "promote" for a in actions):
            out["binding_conflict"] = conflict
    elif profile := m.get("profile_evidence"):
        if profile["source_id"] in sources:
            out.update(officer_id=m.get("officer_id"), profile_evidence=profile)
    else:
        out["officer_id"] = m.get("officer_id")
    if review := m.get("review"):
        refs = [r for r in review["evidence"] if r["source_id"] in sources]
        if refs:
            out["review"] = {"start_date": review["start_date"], "evidence": refs}
    return out


def _period(r, sources):
    if "position_id" in r:
        # An end notice alone does not prove a reason, destination or free text.
        fields = r.get("field_evidence", {})
        r = {k: v for k, v in r.items() if k not in {"notes", "end_reason_detail", "exit_id"}
             and (k not in {"end_reason", "destination"} or fields.get(k, {}).get("status") == "verified")}
    # The importer retains an earlier attribution for audit. A newly published
    # appointment cannot make its provisional predecessor public.
    if "previous_source_id" in r and r["previous_source_id"] not in sources:
        r = {k: v for k, v in r.items() if k != "previous_source_id"}
    # A known appointment alone says nothing about a later dismissal. Project
    # the same open period for unpublished exits and for still-open records.
    end_source = r.get("end_source_id")
    if "position_id" not in r and "end_source_id" not in r:
        end_source = r["source_id"]
    if end_source in sources or r.get("end_state") == "unknown":
        return r
    hidden = {"end_date", "end_precision", "end_reason", "end_reason_detail",
              "end_source_id", "end_state", "notes", "exit_id", "destination"}
    return {**{k: v for k, v in r.items() if k not in hidden}, "end_date": None}


def project(data, cutoff):
    """Return a request-local view. Entity keys remain available for navigation."""
    iso(cutoff)
    data = materialize(data, cutoff)
    sources = {s["id"]: _source(s, cutoff) for s in data["sources"]
               if effective(s.get("published_at"), cutoff)}

    def documented(rows):
        return [r for r in rows if r.get("source_id") in sources]

    model = data["temporal"]
    # Assemble full chains before filtering. Otherwise a hidden intermediate
    # action could silently be skipped and its successor appear too early.
    views = {}
    for tid, term in (model.get("committee_views") or compile_terms(model)).items():
        if tid != TERM_ID and term.get("source_id") not in sources:
            continue
        rows = [item for m in term["mandates"] if (item := _mandate(m, sources)) is not None]
        exits = {m["id"] for m in rows if m["actions"][-1]["kind"] == "leave"}
        for m in rows:
            entry = m["actions"][0]
            if "replaces_id" in entry and entry["replaces_id"] not in exits:
                m["actions"][0] = {k: v for k, v in entry.items() if k != "replaces_id"}
        visible = term if tid == TERM_ID else _period(term, sources)
        views[tid] = {**visible, "mandates": rows}
    subset = {**model, "mandates": views[TERM_ID]["mandates"], "committee_views": views,
              "committee_terms": [], "committee_actions": []}
    subset.pop("field_evidence", None)
    for key in ("navigation", "organization_changes", "position_changes", "successions", "documents"):
        subset[key] = documented(model.get(key, []))

    def in_scope(rows):
        # Freeze the release population before masking endpoints. Hiding a
        # pre-pilot exit must never resurrect an earlier appointment.
        return [_period(r, sources) for r in documented(rows) if overlap(r)]

    for key in ("resume_entries", "organization_relations"):
        subset[key] = in_scope(model[key])
    tenures = in_scope(data["tenures"])
    subset = visible_links(subset, {t["id"] for t in tenures})
    # A source confirming the responsible ministry does not by itself
    # establish the later inauguration of a new agency.
    observed = {r["organization_id"] for r in subset["documents"] if r["kind"] == "inauguration"}
    subset["organization_relations"] = [
        r for r in subset["organization_relations"]
        if r.get("start_basis") != "organization_window" or r["to_org"] in observed
    ]
    # Undated names, organizational windows and position catalog metadata
    # are not treated as proven historical facts by the public-time reader.
    return {**data, "sources": list(sources.values()), "temporal": subset,
            "tenures": tenures,
            "identities": in_scope(data["identities"]),
            "events": documented(data["events"])}
