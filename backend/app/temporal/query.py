"""Read only indexes into a single published dataset. No copies of appointments."""
from collections import Counter, defaultdict
from copy import copy
import hashlib
import json

from .membership import END, ORG_START, START, TERM, TERM_ID, segments
from .committees import compile_terms
from .identities import identity_bands
from .model import SCOPE
from .publication import project
from .evidence import EvidenceIndex, materialize
from .resume import career_timeline
from .time_rules import effective, overlap, state
from .versions import VersionIndex, active, display_version, ORG_FIELDS


def index_by(rows, key):
    index = defaultdict(list)
    for row in rows:
        index[row[key]].append(row)
    return index


def review_status(review):
    scopes = {ref["scope"] for ref in review["evidence"]}
    return ("suspension" if "suspension" in scopes else
            "under_investigation" if "review" in scopes else "review_pending")


def visible_mandate(m, day, term, *, review_sources=None):
    history = [a for a in m["actions"] if effective(a["effective_on"], day)]
    if not history:
        return None
    last = history[-1]
    periods = list(segments({"actions": history}, term.get("end_date")))
    result = {"mandate_id": m["id"], "officer_id": m.get("officer_id"), "actions": history,
              "term_id": term["id"], "organization_id": term["organization_id"],
              "periods": periods, "role": periods[-1]["role"], "status": "active",
              "binding": "linked" if m.get("officer_id") is not None else "unresolved"}
    if conflict := m.get("binding_conflict"):
        result["binding"] = "disputed"
        promoted = any(a["kind"] == "promote" for a in history)
        result["candidate_officer_id"] = conflict["after" if promoted else "before"]
        if promoted:
            result["binding_conflict"] = conflict
    if "profile_evidence" in m:
        result["profile_evidence"] = m["profile_evidence"]
    if "field_evidence" in m:
        result["field_evidence"] = m["field_evidence"]
    review = m.get("review")
    if review and effective(review["start_date"], day):
        if review_sources is not None:
            review = {**review, "evidence": [ref for ref in review["evidence"]
                                           if effective(review_sources[ref["source_id"]].get("published_at"), day)]}
        result["review"] = review
        result["status"] = review_status(review)
    duty = next((a for a in reversed(history) if a["kind"] in {"suspend", "resume"}), None)
    if duty and (not review or duty["effective_on"] >= review["start_date"]):
        result["status"] = "suspension" if duty["kind"] == "suspend" else "active"
    if last["kind"] == "leave":
        result["role"] = None
        if not last.get("evidence"):
            # Keep the reported outcome for audit, but never present an
            # unevidenced departure (for example a death) as established fact.
            result["status"] = "review_pending"
            result["claimed_status"] = last["reason"]
            result["issues"] = ["missing_exit_evidence"]
        else:
            result["status"] = last["reason"]
    elif term.get("end_date") and term["end_date"] < day:
        result.update(role=None, status="term_ended")
    return result


class TemporalIndex:
    def __init__(self, data):
        self._data = data
        self.version = hashlib.sha256(json.dumps(data, sort_keys=True, ensure_ascii=False,
                                                separators=(",", ":")).encode()).hexdigest()
        self.known_at = None
        self._build(data)

    def at_publication(self, cutoff):
        if cutoff == self.known_at:
            return self
        view = copy(self)
        view.known_at = cutoff
        view._build(project(self._data, cutoff) if cutoff else self._data)
        return view

    def _build(self, data):
        if self.known_at is None:
            data = materialize(data)
        self.model = data["temporal"]
        self.committees = self.model.get("committee_views") or compile_terms(self.model)
        self.mandates_by_person = defaultdict(list)
        for term in self.committees.values():
            for mandate in term["mandates"]:
                if mandate.get("officer_id") is not None:
                    self.mandates_by_person[mandate["officer_id"]].append((term, mandate))
        self.sources = {s["id"]: s for s in data["sources"]}
        self.people = {r["id"]: r for r in data["officers"]}
        self.regions = {r["code"]: r for r in data.get("regions", [])}
        self.orgs = {r["id"]: r for r in data["organizations"]}
        self.lives = {r["organization_id"]: r for r in self.model["organization_lives"]}
        self.history = VersionIndex(data, published=self.known_at is not None)
        # An explicit display alias exposes the same canonical appointment under
        # a second official label. It is a read view, not a second tenure.
        for alias in self.model.get("position_view_aliases", []):
            positions = self.history.positions.get(alias["position_id"], [])
            if positions:
                self.history.by_org[alias["organization_id"]][alias["position_id"]] = positions
        self.changes = self.history.org_changes
        self.posts = {p["id"]: p for p in data["positions"]}
        self.versions = {p["position_id"]: p for p in self.model["position_versions"]}
        self.by_uid = {self.posts[k]["position_uid"]: k for k in self.versions}
        rows = sorted((t for t in data["tenures"] if overlap(t)), key=lambda t: (t["start_date"], t["id"]))
        self.by_person = index_by(rows, "officer_id")
        self.by_post = index_by(rows, "position_id")
        self.identities = index_by([r for r in data["identities"] if overlap(r, "1900-01-01", END)],
                                   "person_id")
        self.events = index_by([r for r in data["events"] if START <= r["event_date"] <= END], "officer_id")
        self.resume = index_by(self.model["resume_entries"], "officer_id")

    def envelope(self, day, **payload):
        return {"scope": SCOPE, "as_of": day, "known_at": self.known_at,
                "dataset_version": self.version,
                "basis": "published_evidence" if self.known_at else "reconstruction", **payload}

    def documents(self, day, key, value):
        return [{**doc, "source": self.sources[doc["source_id"]]}
                for doc in self.model.get("documents", [])
                if doc.get(key) == value and effective(doc["observed_on"], day)]

    def evidence(self, subject, key, day):
        """Field history is still addressable after a withdrawal."""
        index = EvidenceIndex(self._data, self.known_at)
        if subject == "tenure":
            row = next((t for t in self._data["tenures"] if t["id"] == key and overlap(t)), None)
            if row is None:
                raise KeyError(key)
            fields = index.fields(subject, row, audit=True)
            if self.known_at and not fields["start_date"]["history"]:
                raise KeyError(key)
        elif subject == "mandate":
            terms = compile_terms(self._data["temporal"])
            row = next((m for term in terms.values() for m in term["mandates"] if m["id"] == key), None)
            if not row or not effective(row["actions"][0]["effective_on"], day) or not any(
                    m["id"] == key for term in self.committees.values() for m in term["mandates"]):
                raise KeyError(key)
            fields = index.fields(subject, row, audit=True)
        else:
            raise KeyError(subject)
        ids = {c["source_id"] for f in fields.values() for c in f["history"] if c["source_id"] in self.sources}
        return self.envelope(day, subject=subject, subject_id=key, fields=fields,
                             sources=[self.sources[sid] for sid in sorted(ids)])

    def excluded_appointments(self):
        """Retain an audit path for withdrawn or disputed starts omitted from live lists."""
        if self.known_at or not self.model.get("field_evidence"):
            return
        included = {r["id"] for rows in self.by_post.values() for r in rows}
        evidence = EvidenceIndex(self._data)
        for row in self._data["tenures"]:
            if row["id"] not in included and overlap(row):
                yield {**row, "field_evidence": evidence.fields("tenure", row)}

    def tenure(self, row, day, *, within=None):
        pid = row["position_id"]
        post = self.posts[pid]
        segments = self.history.positions[pid] if within is None else within
        matching = [v for v in segments if overlap(row, v["start_date"], v["end_date"])]
        v = display_version(matching, day) or self.versions[pid]
        issues = []
        if not v["organization_id"]:
            issues.append("missing_organization")
        elif not self.known_at and v.get("verification_status") == "provisional":
            issues.append("provisional_organization")
        all_versions = self.history.positions[pid]
        if not self.known_at and all_versions:
            if max(row["start_date"], START) < all_versions[0]["start_date"]:
                issues.append("before_organization")
            if min(row.get("end_date") or END, END) > all_versions[-1]["end_date"]:
                issues.append("after_organization")
        status = state(row, day)
        if status == "active" and not self.known_at and not active(all_versions, day):
            status = "uncertain"
            if not issues:
                issues.append("outside_position_lifetime")
        return {**row, "tenure_id": row["id"], "position_uid": post["position_uid"],
                "documents": self.documents(day, "tenure_id", row["id"]),
                "seat_id": v["seat_id"], "organization_id": v["organization_id"],
                "position_title": v.get("title", row["title"]),
                "position_versions": [w for w in matching if not self.known_at or w.get("change_ids")],
                "officer_name": None if self.known_at else self.people[row["officer_id"]]["name"],
                "status": status, "issues": issues}

    def memberships(self, oid, day, *, published_reviews=False):
        sources = self.sources if published_reviews else None
        return [row for term, m in self.mandates_by_person.get(oid, ())
                if (row := visible_mandate(m, day, term, review_sources=sources))]

    def officer(self, oid, day):
        officer = self.people[oid]
        memberships = self.memberships(oid, day)
        tenures = [self.tenure(t, day) for t in self.by_person.get(oid, [])]
        identities = [{**r, "status": state(r, day)} for r in self.identities.get(oid, [])]
        events = [r for r in self.events.get(oid, []) if effective(r["event_date"], day)]
        entries = [{**r, "status": state(r, day)} for r in self.resume.get(oid, [])]
        return self.envelope(day, officer_id=oid, name=None if self.known_at else officer["name"],
                             tenures=tenures, identities=identities, events=events,
                             resume_entries=entries, memberships=memberships,
                             identity_bands=identity_bands(self, oid, day),
                             timeline=career_timeline(day, tenures, identities, events, entries, memberships))

    def position(self, uid, day):
        pid = self.by_uid[uid]
        versions = self.history.positions[pid]
        shown = [v for v in versions if not self.known_at or v.get("change_ids")]
        current = active(shown, day)
        return self.envelope(day, position_uid=uid, title=current.get("title") if current else None,
                             version=current, versions=shown,
                             changes=[c for c in self.history.post_changes[pid] if effective(c["effective_on"], day)],
                             tenures=[self.tenure(t, day) for t in self.by_post.get(pid, [])])

    def organization(self, oid, day):
        org = self.orgs[oid]
        versions = self.history.organizations[oid]
        selected = active(versions, day)
        attributes = {} if self.known_at else {key: org.get(key) for key in ORG_FIELDS}
        changes = []
        for key in ("created_at", "inaugurated_at", "valid_to"):
            if self.known_at and (key != "created_at" or org.get("creation_source_id") not in self.sources):
                continue
            event_date = org.get(key)
            if event_date and ORG_START <= event_date <= day:
                changes.append({"kind": key, "date": event_date,
                                "source_id": org.get("creation_source_id") if key == "created_at" else None})
        for change in self.changes.get(oid, []):
            if effective(change["effective_on"], day):
                fields = change.get("fields", {})
                changes.append({"kind": "revision", "date": change["effective_on"], **change,
                                "previous": {k: attributes.get(k) for k in fields}})
                attributes.update(fields)
        successions = [r for r in self.model["successions"]
                       if oid in (r["from_org"], r["to_org"]) and effective(r["effective_on"], day)]
        posts = self.history.by_org.get(oid, {})
        if self.known_at:
            posts = {pid: group for pid, group in posts.items() if pid in self.by_post}
        history, current_ids = [], []
        for pid, group in posts.items():
            for t in self.by_post.get(pid, []):
                if not any(overlap(t, v["start_date"], v["end_date"]) for v in group):
                    continue
                record = self.tenure(t, day, within=group)
                history.append(record)
                if record["status"] == "active" and active(group, day):
                    current_ids.append(t["id"])
        status = "active" if selected else "future" if versions and day < versions[0]["start_date"] else "ended"
        return self.envelope(day, organization_id=oid, organization=attributes,
                             window=None if self.known_at else self.lives[oid],
                             versions=[v for v in versions if not self.known_at or v.get("change_ids")],
                             documents=self.documents(day, "organization_id", oid),
                             region_code=org.get("region_code"),
                             verification_status=None if self.known_at else org.get("verification_status"),
                             source_id=None if self.known_at else org.get("source_id"),
                             valid_from=None if self.known_at else org.get("valid_from"),
                             valid_to=None if self.known_at else org.get("valid_to"),
                             status="uncertain" if self.known_at else status,
                             changes=sorted(changes, key=lambda r: r["date"]), successions=successions,
                             positions=[self.posts[pid]["position_uid"] for pid in posts],
                             active_positions=[self.posts[pid]["position_uid"] for pid, group in posts.items()
                                               if active(group, day)],
                             tenures=history, active_tenure_ids=current_ids)

    def active_edges(self, kind, day, oid=None):
        return [r for r in self.model[kind]
                if (oid is None or oid in (r["from_org"], r["to_org"]))
                and state(r, day) == "active"
                and all(node not in self.lives or active(self.history.organizations[node], day)
                        for node in (r["from_org"], r["to_org"]))]

    def relations(self, oid, day):
        if oid not in self.orgs:
            raise KeyError(oid)

        relations = self.active_edges("organization_relations", day, oid)
        source_ids = sorted({r["source_id"] for r in relations})
        return self.envelope(day, node_id=oid, directory_only=oid not in self.lives,
                             navigation=self.active_edges("navigation", day, oid), relations=relations,
                             sources=[self.sources[sid] for sid in source_ids])

    def committee(self, day, term_id=TERM_ID):
        term = self.committees[term_id]
        rows = [r for m in term["mandates"] if (r := visible_mandate(m, day, term))]
        counts = Counter(r["role"] for r in rows if r["role"])
        unresolved = sum(r["binding"] == "unresolved" for r in rows)
        return self.envelope(day, committee_term={k: v for k, v in term.items() if k != "mandates"},
                             suspended_count=sum(r["status"] == "suspension" for r in rows),
                             counts={"member": counts["member"], "alternate": counts["alternate"],
                                     "departed": sum(r["role"] is None for r in rows),
                                     **({"unresolved": unresolved} if self.known_at or unresolved else {}),
                                     "disputed": sum(r["binding"] == "disputed" for r in rows)},
                             related_npc_notices=(self.documents(day, "kind", "npc_termination_notice")
                                                  if term_id == TERM_ID else []),
                             mandates=rows)
