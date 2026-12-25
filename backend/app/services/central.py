from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from ..core.vocabulary import (
    central_team_series,
    central_team_term,
    committee_label,
    rank_from_party_roles,
    rank_label,
    status_label,
)
from ..temporal.membership import END, START, TERM, TERM_ID, legacy_memberships
from ..temporal.query import TemporalIndex
from ..temporal.roster import roster_rows, roster_stats
from ..temporal.time_rules import overlap, state
from ..temporal.versions import ORG_FIELDS, active, display_version

DATASET = Path(__file__).resolve().parent.parent / "data" / "dataset.json"
CENTRAL_START = date(2012, 11, 8)
PSC_ORDER = {
    17: [700, 701, 516, 702, 703, 333, 509, 704, 705],  # 胡锦涛、吴邦国、温家宝、贾庆林、李长春、习近平、李克强、贺国强、周永康
    18: [333, 509, 162, 65, 620, 518, 7],  # 习近平、李克强、张德江、俞正声、刘云山、王岐山、张高丽
    19: [333, 509, 313, 139, 334, 194, 66],  # 习近平、李克强、栗战书、汪洋、王沪宁、赵乐际、韩正
    20: [333, 67, 194, 334, 2, 335, 43],  # 习近平、李强、赵乐际、王沪宁、蔡奇、丁薛祥、李希
}

FIRST_PLENUM = {
    17: "2007-10-22",
    18: "2012-11-15",
    19: "2017-10-25",
    20: "2022-10-23",
}

PLENUM_LABELS = {
    "2012-11-15": "十八届一中全会",
    "2013-11-12": "十八届三中全会",
    "2014-10-23": "十八届四中全会",
    "2015-10-29": "十八届五中全会",
    "2016-10-27": "十八届六中全会",
    "2017-10-25": "十九届一中全会",
    "2018-02-28": "十九届三中全会",
    "2019-10-31": "十九届四中全会",
    "2020-10-29": "十九届五中全会",
    "2021-11-11": "十九届六中全会",
    "2022-10-23": "二十届一中全会",
    "2024-07-18": "二十届三中全会",
    "2025-10-23": "二十届四中全会",
    "2026-10-29": "二十届五中全会",
}

# 合议制领导机构：党中央的政治局、书记处（沿用全会日期），以及国务院、中央军委、
# 全国人大、全国政协四个系统的多席位领导成员机构。后者的“初始”名单按各机构在本届
# 首次会议/全会上任职的日期（来自任期数据 start_date，未另造日期）界定。
COLLEGIAL_BODIES = {
    "party:politburo_standing",
    "party:politburo",
    "party:secretariat",
}
STATE_COLLEGIAL_BODIES = {
    "government:vice_premiers",
    "government:state_councillors",
    "other:military_vice",
    "other:military_members",
    "congress:vice_chairs",
    "cppcc:vice_chairs",
}

# 各系统领导成员机构在本系统各届首次组成任职的日期。国务院、全国人大、政协
# 使用各自系统的届次序号（十二/十三/十四届），中央军委跟随中共中央届次。
# 均取自任期数据的 start_date 分布，未引入额外人数或日期。
STATE_SESSIONS = {
    "government:vice_premiers": {12: "2013-03-16", 13: "2018-03-19", 14: "2023-03-12"},
    "government:state_councillors": {12: "2013-03-16", 13: "2018-03-19", 14: "2023-03-12"},
    "other:military_vice": {18: "2012-11-15", 19: "2017-10-25", 20: "2022-10-23"},
    "other:military_members": {18: "2012-11-15", 19: "2017-10-25", 20: "2022-10-23"},
    "congress:vice_chairs": {12: "2013-03-14", 13: "2018-03-18", 14: "2023-03-10"},
    "cppcc:vice_chairs": {12: "2013-03-11", 13: "2018-03-16", 14: "2023-03-12"},
}


class CentralService:
    def __init__(self) -> None:
        self._central_mtime = 0.0
        self._load_structure()
        self._people_mtime = 0.0
        self._people: dict[int, dict] = {}
        self._positions_by_inst: dict[str, list[dict]] = {}
        self._tenures_by_position: dict[int, list[dict]] = {}
        self._positions_by_id: dict[int, dict] = {}
        self._identities_by_person: dict[int, list[dict]] = {}

    def _load_structure(self) -> None:
        version = DATASET.stat().st_mtime_ns
        dataset = json.loads(DATASET.read_text(encoding="utf-8"))
        self._temporal = TemporalIndex(dataset) if "temporal" in dataset else None
        self._revised_bindings = set()
        if self._temporal:
            original = {m["id"]: m for m in dataset["temporal"]["mandates"]}
            for m in self._temporal.committees[TERM_ID]["mandates"]:
                if "field_evidence" not in m or m["id"] not in original:
                    continue
                old = original[m["id"]]
                if "officer_id" in old and old["officer_id"] != m.get("officer_id"):
                    self._revised_bindings.add(old["officer_id"])
                if "binding_conflict" in old and "binding_conflict" not in m:
                    self._revised_bindings.update(old["binding_conflict"][k] for k in ("before", "after"))
        self.data = dataset["central_overview"]
        self.sources = {s["id"]: s for s in dataset["sources"]}
        self.institutions = [r for r in dataset["organizations"] if r.get("scope") != "province"]
        self.memberships = {int(k): v for k, v in legacy_memberships(dataset).items()}
        self.unlinked = dataset["central_unlinked_roster"]
        self.party_roles = {int(k): v for k, v in dataset["central_party_roles"].items()}
        self.terms = {item["ordinal"]: item for item in dataset["central_terms"]}
        self.term_composition = dataset["central_term_composition"]
        self.by_id = {item["id"]: item for item in self.institutions}
        self._central_mtime = version

    def _reload_structure(self) -> None:
        if DATASET.stat().st_mtime_ns != self._central_mtime:
            self._load_structure()

    def temporal(self) -> TemporalIndex | None:
        self._reload_structure()
        return self._temporal

    def _reload_dataset(self) -> None:
        mtime = DATASET.stat().st_mtime_ns
        if mtime == self._people_mtime:
            return
        data = json.loads(DATASET.read_text(encoding="utf-8"))
        self._people = {int(officer["id"]): officer for officer in data.get("officers", [])}
        for person in self._people.values():
            if person.get("birth_year_verified") is False:
                person["birth_year"] = None
            if person.get("native_place_verified") is False:
                person["native_place"] = None
        self._positions_by_id = {
            int(position["id"]): position for position in data.get("positions", [])
        }
        self._positions_by_inst = {}
        for position in self._positions_by_id.values():
            inst_id = position.get("organization_id")
            if inst_id:
                self._positions_by_inst.setdefault(inst_id, []).append(position)
        self._tenures_by_position = {}
        for tenure in data.get("tenures", []):
            self._tenures_by_position.setdefault(int(tenure["position_id"]), []).append(tenure)
        self._identities_by_person = {}
        for identity in data.get("identities", []):
            self._identities_by_person.setdefault(int(identity["person_id"]), []).append(identity)
        self._people_mtime = mtime

    def active_roles(self, officer_id: int, day: date) -> set[str]:
        self._reload_dataset()
        return {item["role"] for item in self._identities_by_person.get(officer_id, [])
                if self._active(item, day)}

    def _canonical_people(self) -> dict[int, dict]:
        self._reload_dataset()
        return self._people

    def _person_fields(self, leader: dict) -> dict:
        person = self._canonical_people().get(int(leader.get("officer_id") or 0))
        if not person:
            return leader
        return {
            **leader,
            "name": person.get("name", leader.get("name")),
            "birth_year": person.get("birth_year"),
            "native_place": person.get("native_place"),
            "gender": person.get("gender"),
            "ethnicity": person.get("ethnicity"),
            "bio": person.get("bio"),
        }

    def _active(self, item: dict, day: date) -> bool:
        start = item.get("start_date")
        end = item.get("end_date")
        return bool(start and start <= day.isoformat() and (not end or day.isoformat() <= end))

    def _tenure_status_at(self, item: dict, day: date | None) -> str:
        """Whether a tenure at this seat is active at the viewing date.

        ``end_date`` is inclusive.  This is deliberately independent from the
        officer's central-committee membership status: leaving a seat and
        changing committee status are two different timelines.
        """
        if day is None:
            return "active"
        start = item.get("start_date")
        end = item.get("end_date")
        iso = day.isoformat()
        if start and iso < start:
            return "future"
        if end and iso > end:
            return "ended"
        return "active"

    @staticmethod
    def _tenure_state_fields(status: str) -> dict:
        return {
            "tenure_status": status,
            "tenure_status_label": status_label("tenure", "left" if status == "ended" else status),
        }

    def lookup_people(self, officer_id: int | None, name: str | None) -> list[dict]:
        people = self._canonical_people()
        if officer_id is not None:
            return [people[officer_id]] if officer_id in people else []
        return [p for p in people.values() if p["name"] == name]

    def party_roles_for(self, officer_id: int) -> list[dict]:
        self._reload_structure()
        return list(self.party_roles.get(officer_id, []))

    def committee(self, officer_id: int, day: date) -> dict | None:
        self._reload_structure()
        iso = day.isoformat()
        if self._temporal and START <= iso <= END:
            # The legacy badge only confirms a review once its source is public.
            linked = [m for m in self._temporal.memberships(officer_id, iso, published_reviews=True)
                      if m["term_id"] == TERM_ID]
            if linked:
                current = max(linked, key=lambda m: m["periods"][0]["start_date"])
                status = current["status"]
                if current["role"] is None:
                    return self._ended_committee(TERM, current["periods"][-1]["role"], status)
                return {"term": TERM, "term_label": self.terms[TERM]["label"], "type": current["role"],
                        "status": status, "label": committee_label(TERM, current["role"]),
                        "status_label": status_label("identity", status)}
        # Historical terms, old data packages and disputed v1 candidate IDs.
        records = self.memberships.get(officer_id) or []
        if START <= iso <= END and officer_id in self._revised_bindings:
            records = [r for r in records if r["term"] != TERM]
        if not records:
            return None
        active = [
            rec for rec in records
            if rec.get("start") and rec["start"] <= day.isoformat()
            and (not rec.get("end") or day.isoformat() < rec["end"]
                 or (rec.get("roster_ref") and day.isoformat() == rec["end"]))
        ]
        if active:
            rec = sorted(active, key=lambda r: r["term"])[-1]
            term = self.terms[rec["term"]]
            status = "active"
            if rec.get("roster_ref"):
                status = self._roster_status(rec, day, self._roster_sources(officer_id, rec, day))["status"]
            return {
                "term": rec["term"], "term_label": term["label"], "type": rec["type"],
                "status": status,
                "label": committee_label(rec["term"], rec["type"]),
                "status_label": status_label("identity", status),
            }
        ended = [rec for rec in records if rec.get("end") and rec["end"] <= day.isoformat()]
        if not ended:
            return None
        rec = sorted(ended, key=lambda r: (r["term"], r["end"]))[-1]
        status = "review_pending" if rec.get("verification") == "unverified" else rec.get("status", "term_ended")
        return self._ended_committee(rec["term"], rec["type"], status)

    def _ended_committee(self, ordinal: int, role: str, status: str) -> dict:
        term = self.terms[ordinal]
        term_end = term.get("end")
        if status == "review_pending":
            note = "离任依据待核，所选时点的资格结局尚不能确定；不能据此认定为已故、被开除或已辞职。"
        elif status == "expelled":
            note = "因严重违纪违法被开除党籍，其中央委员/候补委员资格终止。"
        elif status == "term_ended":
            note = (
                f"{term['label']}中央委员会任期至 {term_end}，所选时点已超过该届任期，"
                "因此显示为“原…”，不是被开除。"
            )
        elif status == "retired":
            note = "该官员已退休，所选时点不再担任本届中央委员/候补委员。"
        elif status == "deceased":
            note = "该官员已故，所选时点不再担任本届中央委员/候补委员。"
        else:
            note = "所选时点该官员已不再担任本届中央委员/候补委员。"
        return {
            "term": ordinal, "term_label": term["label"], "type": role,
            "status": status, "label": committee_label(ordinal, role, ended=True),
            "status_label": status_label("identity", status), "status_note": note,
        }

    def _pending_confirmation(self, record: dict, day: date) -> bool:
        return any(
            ref["scope"] == "discipline_notice"
            and self.sources[ref["source_id"]]["published_at"] <= day.isoformat() < record["status_date"]
            for ref in record.get("evidence", [])
        )

    def _term_ordinal(self, day: date) -> int:
        return 20 if day >= date(2022, 10, 23) else (
            19 if day >= date(2017, 10, 25) else (
                18 if day >= date(2012, 11, 15) else 17
            )
        )

    @staticmethod
    def _team_for_institution(inst: dict) -> str:
        team = str(inst.get("team") or "")
        if team == "other" and inst.get("group_type") == "military":
            return "military"
        return team

    @staticmethod
    def _team_term_ordinal(team: str, day: date) -> int | None:
        term = central_team_term(team, day)
        return int(term["ordinal"]) if term else None

    def committee_stats(self, day: date) -> dict:
        self._reload_structure()
        term = self._term_ordinal(day)
        composition = self.term_composition.get(str(term), {})
        if self._temporal and START <= day.isoformat() <= END:
            return roster_stats(self._temporal, day.isoformat(), self.terms[TERM]["label"], composition)
        records = [
            rec for recs in (*self.memberships.values(), *self.unlinked.values()) for rec in recs
            if rec.get("term") == term and rec["start"] <= day.isoformat()
        ]
        active = [
            rec for rec in records
            if rec.get("start") and rec["start"] <= day.isoformat()
            and (not rec.get("end") or day.isoformat() <= rec["end"])
        ]
        members = [rec for rec in active if rec.get("type") == "member"]
        alternates = [rec for rec in active if rec.get("type") == "alternate"]
        all_members = [rec for rec in records if rec.get("type") == "member"]
        all_alternates = [rec for rec in records if rec.get("type") == "alternate"]
        term_start = {
            17: date(2007, 10, 22),
            18: date(2012, 11, 15),
            19: date(2017, 10, 25),
            20: date(2022, 10, 23),
        }[term]
        at_first_plenum = day == term_start

        def status_at(rec: dict) -> str:
            status = rec.get("status", "active")
            if status not in {"expelled", "under_investigation", "resigned", "deceased", "promoted", "removed", "probation"}:
                return status
            status_date = rec.get("status_date") or rec.get("end")
            if status_date and day.isoformat() < status_date:
                if self._pending_confirmation(rec, day):
                    return "pending_confirmation"
                review_date = rec.get("review_date")
                if review_date and day.isoformat() >= review_date:
                    return "under_investigation"
                return "active"
            return status

        effective_expelled = {id(rec) for rec in all_members if status_at(rec) == "expelled"}
        effective_probation = {id(rec) for rec in all_members if status_at(rec) in {"probation", "removed"}}
        pending = {id(rec) for rec in all_members if status_at(rec) == "pending_confirmation"}
        effective_review = {id(rec) for rec in all_members if status_at(rec) == "under_investigation"}
        effective_resigned = {id(rec) for rec in all_members if status_at(rec) == "resigned"}
        effective_deceased = {id(rec) for rec in all_members if status_at(rec) == "deceased"}
        if at_first_plenum:
            actual_members = members
            actual_alternates = alternates
            effective_expelled = set()
            effective_review = set()
            effective_resigned = set()
            effective_deceased = set()
        else:
            unavailable = pending | effective_expelled | effective_review | effective_resigned | effective_deceased | effective_probation
            actual_members = [rec for rec in members if id(rec) not in unavailable]
            actual_alternates = [
                rec for rec in alternates
                if rec.get("status") not in {"expelled", "under_investigation", "resigned", "deceased"}
                and status_at(rec) not in {"expelled", "under_investigation", "resigned", "deceased"}
            ]
        current_unavailable = {
            id(rec) for rec in members
            if status_at(rec) in {"expelled", "resigned", "deceased", "probation", "removed"}
        }
        current_members = len(members) - len(current_unavailable)
        initial_records = [rec for rec in all_members if not rec.get("replacement")]
        initial_departed = [
            rec for rec in initial_records
            if status_at(rec) in {"expelled", "resigned", "deceased", "probation", "removed"}
        ]
        replacement_records = [
            rec for rec in all_members
            if rec.get("replacement") and (not rec.get("start") or rec["start"] <= day.isoformat())
        ]
        expelled_members = len(effective_expelled)
        alternate_stats = {}
        if term in (18, 19, 20):
            promoted_alternates = sum(1 for rec in all_alternates if status_at(rec) == "promoted")
            expelled_alternates = sum(1 for rec in all_alternates if status_at(rec) == "expelled")
            removed_alternates = sum(1 for rec in all_alternates if status_at(rec) == "removed")
            pending_alternates = sum(status_at(rec) == "pending_confirmation" for rec in all_alternates)
            review_alternates = sum(1 for rec in all_alternates if status_at(rec) == "under_investigation")
            deceased_alternates = sum(status_at(rec) == "deceased" for rec in all_alternates)
            departed_alternates = expelled_alternates + removed_alternates + deceased_alternates
            current_alternates = len(all_alternates) - promoted_alternates - departed_alternates
            alternate_stats = {
                "initial_alternates": len(all_alternates),
                "departed_alternates": departed_alternates,
                "promoted_alternates": promoted_alternates,
                "current_alternates": current_alternates,
                "under_investigation_alternates": review_alternates,
                "alternate_expelled": expelled_alternates,
                "alternate_removed": removed_alternates,
                "alternate_deceased": deceased_alternates,
                "initial_alternates_remaining": current_alternates,
                "pending_confirmation_alternates": pending_alternates,
                "actual_alternates": current_alternates - review_alternates - pending_alternates,
            }
        term_info = self.terms.get(term, {})
        return {
            "term": term,
            "term_label": term_info.get("label", f"{term}届"),
            "elected_members": composition.get("members"),
            "elected_alternates": composition.get("alternates"),
            "initial_members": len(initial_records),
            "departed_members": len(initial_records) + len(replacement_records) - current_members,
            "replacement_members": len(replacement_records),
            "initial_members_remaining": len(initial_records) - len(initial_departed),
            "member_list_collected": len(all_members),
            "alternate_list_collected": len(all_alternates),
            **alternate_stats,
            "recorded_members": len(all_members),
            "recorded_alternates": len(all_alternates),
            "active_members": len(members),
            "current_members": current_members,
            "actual_members": len(actual_members),
            "probation_members": len(effective_probation),
            "actual_alternates": alternate_stats.get("actual_alternates", len(actual_alternates)),
            "actual_total": len(actual_members) + alternate_stats.get("actual_alternates", len(actual_alternates)),
            "expelled_members": expelled_members,
            "expelled_alternates": alternate_stats.get("alternate_expelled", len(alternates) - len(actual_alternates)),
            "resigned_members": len(effective_resigned),
            "deceased_members": len(effective_deceased),
            "under_investigation": len(effective_review),
            "pending_confirmation_members": len(pending),
            "recorded_total": len(all_members) + len(all_alternates),
        }

    def _roster_sources(self, officer_id: int | None, record: dict, day: date) -> list[dict]:
        evidence = list(record.get("evidence", []))
        if "current" not in record and record.get("replacement") and not record.get("roster_ref") and officer_id is not None:
            for prior in self.memberships[officer_id]:
                if prior["term"] == record["term"] and prior["type"] == "alternate":
                    evidence.extend(e for e in prior.get("evidence", []) if e["scope"] == "election")
        result = []
        for ref in evidence:
            source = self.sources[ref["source_id"]]
            if source.get("published_at") and source["published_at"] <= day.isoformat():
                result.append({**ref, **{k: source[k] for k in ("title", "url", "publisher", "published_at")}})
        return sorted(result, key=lambda entry: entry["published_at"])

    def _roster_status(self, record: dict, day: date, evidence: list[dict]) -> dict:
        status = record["status"]
        transition = record.get("status_date") or record.get("end")
        if status == "term_ended" and day.isoformat() <= transition:
            status = "active"
        elif transition and day.isoformat() < transition:
            review = record.get("review_date")
            status = "under_investigation" if review and review <= day.isoformat() else "active"
        if self._pending_confirmation(record, day):
            status = "pending_confirmation"
        elif status == "under_investigation":
            scopes = {item["scope"] for item in evidence}
            if "suspension" in scopes:
                status = "suspension"
            elif "review" not in scopes:
                status = "review_pending"
        return {"status": status, "status_label": status_label("identity", status), "evidence": evidence}

    def _roster(self, day: date, kind: str) -> dict:
        self._reload_dataset()
        self._reload_structure()
        if self._temporal and START <= day.isoformat() <= END:
            term = TERM
            groups = ((r["officer_id"], [r]) for r in roster_rows(self._temporal, day.isoformat()))
        else:
            term = self.committee_stats(day)["term"]
            groups = list(self.memberships.items()) + [(None, records) for records in self.unlinked.values()]
        rows = []
        for officer_id, records in groups:
            for rec in records:
                if rec.get("term", term) != term or rec["type"] != kind or rec.get("start", "") > day.isoformat():
                    continue
                person = self._people[officer_id] if officer_id is not None else {}
                evidence = self._roster_sources(officer_id, rec, day)
                rows.append({
                    "name": rec.get("source_name") or person.get("name", ""),
                    "type": kind,
                    "officer_id": officer_id,
                    "roster_ref": rec.get("roster_ref"),
                    "initial": rec.get("initial", not bool(rec.get("replacement"))),
                    "replacement": bool(rec.get("replacement")),
                    **self._roster_status(rec, day, evidence),
                    **{field: person.get(field) for field in (
                        "birth_year", "native_place", "gender", "ethnicity", "party_join_date"
                    )},
                })
        rows.sort(key=lambda item: item["name"])
        return {"term": term, "term_label": self.terms[term]["label"], "members": rows}

    def committee_members(self, day: date) -> dict:
        return self._roster(day, "member")

    def committee_alternates(self, day: date) -> dict:
        return self._roster(day, "alternate")

    def _dataset_leaders(self, inst: dict, day: date | None = None, *, history_as_of: date | None = None) -> list[dict]:
        self._reload_dataset()
        positions = self._positions_by_inst.get(inst["id"], [])
        stamp = (day or history_as_of).isoformat() if day or history_as_of else None
        history = self._temporal.history if self._temporal and stamp and START <= stamp <= END else None
        groups = history.by_org.get(inst["id"], {}) if history else {}
        if history:
            # Preserve pre-window appointments, including posts transferred later.
            ids = dict.fromkeys([p["id"] for p in positions] + list(groups))
            positions = [self._positions_by_id[pid] for pid in ids]
        if not positions:
            return []
        metadata = {}
        latest = {}
        metadata_order = {}
        for index, leader in enumerate(inst.get("leaders", [])):
            key = (leader["seat_id"], leader["officer_id"])
            start = leader.get("start_date", "")
            metadata[(key, start)] = leader
            if key not in latest or start >= latest[key].get("start_date", ""):
                latest[key] = leader
            metadata_order[key] = index
        rows: list[dict] = []
        for position in positions:
            seat_id = position.get("code", position["position_uid"])
            tenures = self._tenures_by_position.get(int(position["id"]), [])
            if history and self._temporal.model.get("field_evidence"):
                tenures = [t for t in tenures if not overlap(t)] + self._temporal.by_post.get(position["id"], [])
            for tenure in tenures:
                start = str(tenure.get("start_date") or "")
                end = str(tenure["end_date"]) if tenure.get("end_date") else None
                if day is not None and not self._active(tenure, day):
                    continue
                version = None
                windows = []
                if history and overlap(tenure):
                    windows = [v for v in groups.get(position["id"], ())
                               if overlap(tenure, v["start_date"], v["end_date"])]
                    if day is not None and (not active(windows, stamp) or state(tenure, stamp) != "active"):
                        continue
                    if not windows and history.positions.get(position["id"]):
                        continue
                    if not windows and position.get("organization_id") != inst["id"]:
                        continue
                    version = display_version(windows, stamp)
                elif history and position.get("organization_id") != inst["id"]:
                    continue
                person = self._people.get(int(tenure["officer_id"]), {})
                key = (seat_id, int(tenure["officer_id"]))
                meta = metadata.get((key, start)) or latest.get(key, {})
                identities = []
                identity_day = day.isoformat() if day is not None else start
                for identity in self._identities_by_person.get(int(tenure["officer_id"]), []):
                    if identity.get("start_date", "") <= identity_day and (
                        not identity.get("end_date") or identity_day <= identity["end_date"]
                    ):
                        term = identity.get("term")
                        identities.append({
                            "term": term,
                            "term_label": identity.get("term_label") or f"{term}届",
                            "role": identity.get("role"),
                            "label": identity.get("label"),
                            "status": "active",
                        })
                if not identities:
                    identities = meta.get("party_roles", [])
                else:
                    seen_roles = {(item.get("term"), item.get("role")) for item in identities}
                    for extra in meta.get("party_roles", []):
                        key = (extra.get("term"), extra.get("role"))
                        if key not in seen_roles:
                            identities.append(extra)
                            seen_roles.add(key)
                revised = version and version.get("change_ids")
                title = (version["title"] if revised else
                         meta.get("title") or position.get("title") or position.get("full_title", ""))
                extra = {}
                if history and history_as_of:
                    status = state(tenure, stamp)
                    if status == "active" and not active(windows, stamp):
                        if not active(history.positions.get(position["id"], []), stamp):
                            status = "uncertain"
                        else:
                            status = "future" if stamp < windows[0]["start_date"] else "ended"
                    extra = {"tenure_status": status,
                             "tenure_status_label": status_label("tenure", "left" if status == "ended" else status),
                             "is_acting": tenure.get("is_acting", False)}
                elif history_as_of is not None and day is None:
                    extra = {
                        **self._tenure_state_fields(self._tenure_status_at(tenure, history_as_of)),
                        "is_acting": tenure.get("is_acting", False),
                    }
                if not meta and title.startswith(inst.get("name", "")):
                    title = title[len(inst.get("name", "")):] or title
                source = self.sources.get(tenure["source_id"])
                source_locator = tenure.get("source_locator") or meta.get("locator")
                if source is not None and source_locator:
                    source = {**source, "locator": source_locator}
                end_source = self.sources.get(tenure.get("end_source_id"))
                end_locator = tenure.get("end_source_locator") or meta.get("end_locator")
                if end_source is not None and end_locator:
                    end_source = {**end_source, "locator": end_locator}
                concurrent_titles = meta.get("concurrent_titles", [])
                rank_level = (
                    rank_from_party_roles(item.get("role") for item in identities)
                    or (version["rank_level"] if revised else meta.get("rank_override"))
                    or ("vice_national_leader" if "国务委员" in concurrent_titles else None)
                    or inst.get("institution_rank")
                    or "ministerial"
                )
                rows.append({
                    **extra,
                    "name": person.get("name", meta.get("name", "")),
                    "title": title,
                    "full_title": version["title"] if revised else tenure["title"],
                    "seat_id": seat_id,
                    "position_uid": position.get("position_uid", seat_id),
                    "start_date": start,
                    "end_date": end,
                    "seat_type": meta.get("seat_type") or "principal",
                    "officer_id": int(tenure["officer_id"]),
                    "tenure_id": tenure["id"],
                    "is_concurrent": tenure.get("is_concurrent", False),
                    "is_plural": tenure.get("is_plural", False),
                    "verified": tenure.get("verified", False),
                    "source": source,
                    "end_source": end_source,
                    "source_locator": source_locator,
                    "end_locator": end_locator,
                    "officer_slug": person["slug"],
                    "birth_year": person.get("birth_year"),
                    "native_place": person.get("native_place"),
                    "gender": person.get("gender"),
                    "ethnicity": person.get("ethnicity"),
                    "bio": person.get("bio"),
                    "party_roles": identities,
                    "primary_post": meta.get("primary_post"),
                    "concurrent_titles": concurrent_titles,
                    "rank_level": rank_level,
                    "rank_label": rank_label(rank_level),
                    "rank_override": version["rank_level"] if revised else meta.get("rank_override"),
                })
        psc_order: dict[int, int] = {}
        if inst["id"] in {"party:politburo_standing", "party:politburo"}:
            for row in rows:
                term = 20 if row["start_date"] >= "2022-10-23" else (
                    19 if row["start_date"] >= "2017-10-25" else (
                        18 if row["start_date"] >= "2012-11-15" else 17
                    )
                )
                psc_order.update({
                    oid: index for index, oid in enumerate(PSC_ORDER.get(term, []))
                })
        rows.sort(key=lambda row: (
            0 if inst["id"] == "party:politburo_standing" else 1,
            psc_order.get(row["officer_id"], 1000),
            metadata_order.get((row["seat_id"], row["officer_id"]), 10_000),
            row["start_date"],
            row["name"],
        ))
        if day is None and not history:
            merged: list[dict] = []
            for row in rows:
                previous = merged[-1] if merged else None
                if (
                    previous
                    and previous["seat_id"] == row["seat_id"]
                    and previous["officer_id"] == row["officer_id"]
                    and previous["source"] == row["source"]
                    and previous["end_source"] == row["end_source"]
                    and previous["is_concurrent"] == row["is_concurrent"]
                    and previous.get("end_date")
                ):
                    previous_end = date.fromisoformat(previous["end_date"])
                    current_start = date.fromisoformat(row["start_date"])
                    if (current_start - previous_end).days <= 1:
                        previous["end_date"] = row.get("end_date")
                        continue
                merged.append(row)
            rows = merged
        return rows

    def _leaders(self, inst: dict, day: date) -> list[dict]:
        out = self._dataset_leaders(inst, day)
        for leader in out:
            leader.update(self._tenure_state_fields("active"))
            leader["central_committee"] = self.committee(leader["officer_id"], day)
        return out

    def _decorate(self, inst: dict, day: date) -> dict:
        leaders = self._leaders(inst, day)
        valid_from = inst.get("valid_from")
        valid_to = inst.get("valid_to")
        status_at = "active"
        if valid_from and day.isoformat() < valid_from:
            status_at = "not_yet"
        elif valid_to and day.isoformat() > valid_to:
            status_at = "abolished"
        if self._temporal and START <= day.isoformat() <= END:
            versions = self._temporal.history.organizations.get(inst["id"])
            if versions is not None:
                selected = active(versions, day.isoformat())
                if selected:
                    status_at = "active"
                else:
                    status_at = "not_yet" if versions and day.isoformat() < versions[0]["start_date"] else "abolished"
                displayed = display_version(versions, day.isoformat())
                if displayed and displayed.get("change_ids") and displayed["start_date"] <= day.isoformat():
                    inst = {**inst, **{k: displayed[k] for k in ORG_FIELDS}}
        elected_members = self._elected_members(inst, day)
        roster_members = self._roster_members(elected_members, leaders, day)
        composition = self._composition(inst, elected_members, leaders)
        membership_changes = (
            self._membership_changes(inst, elected_members, leaders, day)
            if elected_members is not None
            else None
        )
        return {
            **inst,
            "leaders": leaders,
            "leader": leaders[0] if leaders else None,
            "status_at": status_at,
            **({"elected_members": elected_members} if elected_members is not None else {}),
            **({"roster_members": roster_members} if roster_members is not None else {}),
            **({"composition": composition} if composition is not None else {}),
            **({"membership_changes": membership_changes} if membership_changes is not None else {}),
        }

    def _composition(
        self,
        inst: dict,
        elected: list[dict] | None,
        current: list[dict],
    ) -> dict | None:
        if inst.get("id") not in (COLLEGIAL_BODIES | STATE_COLLEGIAL_BODIES) or not elected:
            return None
        elected_ids = {row["officer_id"] for row in elected}
        current_ids = {row["officer_id"] for row in current}
        initial = len(elected_ids)
        current_count = len(current_ids)
        removed = len(elected_ids - current_ids)
        added = len(current_ids - elected_ids)
        return {
            "initial": initial,
            "removed": removed,
            "added": added,
            "current": current_count,
            "display": str(current_count),
        }

    def _first_session(self, inst_id: str, term: int) -> str | None:
        if inst_id in COLLEGIAL_BODIES:
            return FIRST_PLENUM.get(term)
        return STATE_SESSIONS.get(inst_id, {}).get(term)

    def _roster_members(
        self,
        elected: list[dict] | None,
        current: list[dict],
        day: date | None = None,
    ) -> list[dict] | None:
        if elected is None:
            return None
        rows = [dict(row) for row in elected]
        elected_ids = {row["officer_id"] for row in elected}
        for row in current:
            if row["officer_id"] not in elected_ids:
                rows.append({
                    **row,
                    "member_status": "added",
                    "member_status_label": "新增选",
                    **self._tenure_state_fields(self._tenure_status_at(row, day)),
                })
        return rows

    def _membership_changes(
        self,
        inst: dict,
        elected: list[dict],
        current: list[dict],
        day: date,
    ) -> list[dict] | None:
        inst_id = inst.get("id")
        if inst_id not in (COLLEGIAL_BODIES | STATE_COLLEGIAL_BODIES):
            return None
        is_party = inst_id in COLLEGIAL_BODIES
        elected_ids = {row["officer_id"] for row in elected}
        current_ids = {row["officer_id"] for row in current}
        removed = elected_ids - current_ids
        added = current_ids - elected_ids
        if not removed and not added:
            return []
        groups: dict[tuple[str, str], list[str]] = {}
        dates: dict[tuple[str, str], str] = {}

        def add_event(event_date: str, change_type: str, name: str) -> None:
            event = PLENUM_LABELS.get(event_date, event_date) if is_party else event_date
            key = (event or "本届任期内", change_type)
            groups.setdefault(key, []).append(name)
            dates.setdefault(key, event_date or "9999-12-31")

        for row in elected:
            if row["officer_id"] not in removed:
                continue
            # 机构岗位离任以该机构任期的结束日为准（末日含当天）。
            # 党的合议制机构以全体会议确认离任，故用末日的次一日匹配全会；
            # 不再借用中央委员身份记录来决定机构名单的变动日期。
            end_date = row.get("end_date") or ""
            event_date = end_date
            if is_party and end_date:
                effective = (date.fromisoformat(end_date) + timedelta(days=1)).isoformat()
                if effective in PLENUM_LABELS:
                    event_date = effective
            add_event(event_date, "removed", row["name"])
        for row in current:
            if row["officer_id"] not in added:
                continue
            event_date = row.get("start_date", "")
            add_event(event_date, "added", row["name"])
        result = []
        removed_word = "除名" if is_party else "免职"
        added_word = "增选" if is_party else "增补"
        for (event, change_type), names in groups.items():
            result.append({
                "event": event,
                "change_type": change_type,
                "label": f"{event or '本届任期内'}{removed_word if change_type == 'removed' else added_word}",
                "members": sorted(names),
            })
        result.sort(key=lambda item: (
            dates.get((item["event"], item["change_type"]), "9999-12-31"),
            0 if item["change_type"] == "removed" else 1,
        ))
        return result

    def _elected_members(self, inst: dict, day: date) -> list[dict] | None:
        inst_id = inst.get("id")
        if inst_id not in (COLLEGIAL_BODIES | STATE_COLLEGIAL_BODIES):
            return None
        team = self._team_for_institution(inst)
        if team in {"party", "military"}:
            term = self._team_term_ordinal(team, day)
            if term is None:
                term = self._term_ordinal(day)
        else:
            # 国家系统领导人员可能在大会闭幕日（届次切换锚点）之前到任。
            # 以本机构该届首次任职日判断“当前届”，避免把新一届到任者
            # 记成上一届的新增，也避免原任被误记为新增。
            term = None
            for item in central_team_series(team):
                ordinal = int(item["ordinal"])
                first = self._first_session(inst_id, ordinal)
                if first and first <= day.isoformat():
                    term = ordinal
        first_session = self._first_session(inst_id, term) if term is not None else None
        # 初始名单 = 在该届首次任职日仍在本机构对应岗位上的所有人。
        # 连续跨届任职者的 start_date 早于首次任职日，也属于该届原任。
        all_rows = inst.get("leaders") or self._dataset_leaders(inst)
        rows = []
        seen: set[int] = set()
        if first_session:
            for row in all_rows:
                start = row.get("start_date") or ""
                end = row.get("end_date")
                if not start or start > first_session:
                    continue
                if end and end < first_session:
                    continue
                if not row.get("name") or row["officer_id"] in seen:
                    continue
                seen.add(row["officer_id"])
                rows.append({
                    **row,
                    **self._tenure_state_fields(self._tenure_status_at(row, day)),
                })
        if not rows:
            # 数据覆盖起点或首个有明确会期的届次之前，把当日在岗者视为
            # 基线初始名单；否则会出现有在任名单却没有构成，或把当日在岗者
            # 全部误记为新增。
            for row in all_rows:
                if not row.get("name") or row["officer_id"] in seen:
                    continue
                if not self._active(row, day):
                    continue
                seen.add(row["officer_id"])
                rows.append({
                    **row,
                    **self._tenure_state_fields(self._tenure_status_at(row, day)),
                })
            if not rows and (term is None or first_session is None):
                return None
        result: list[dict] = []
        for row in rows:
            committee = self.committee(row["officer_id"], day)
            status = committee.get("status") if committee else "active"
            status_label = {
                "expelled": "已开除",
                "resigned": "已辞职",
                "deceased": "已逝世",
                "under_investigation": "审查中",
            }.get(status or "active", "")
            result.append({
                **row,
                "member_status": status or "active",
                "member_status_label": status_label,
            })
        return result

    def _is_real(self, inst: dict) -> bool:
        kind = inst.get("institution_type", "")
        return kind != "group" and not kind.endswith("_group")

    def _exists(self, inst: dict, day: date) -> bool:
        if self._temporal and START <= day.isoformat() <= END:
            versions = self._temporal.history.organizations.get(inst["id"])
            if versions is not None:
                return active(versions, day.isoformat()) is not None
        valid_from = inst.get("valid_from")
        valid_to = inst.get("valid_to")
        return (not valid_from or valid_from <= day.isoformat()) and (
            not valid_to or day.isoformat() <= valid_to
        )

    def overview(self, day: date) -> dict:
        self._reload_structure()
        teams: dict[str, dict] = {}
        roots = {
            "party": "party:central_committee",
            "congress": "congress:npc",
            "president": "president:state_president",
            "government": "government:state_council",
            "military": "other:military",
            "cppcc": "cppcc:committee",
        }
        for team, root_id in roots.items():
            meta = self.data["teams"][team]
            root = self._decorate(self.by_id[root_id], day)
            if team == "party":
                # 党中央由中央委员会总书记领导
                general_secretary = self._decorate(self.by_id["party:general_secretary"], day)
                leader = general_secretary.get("leader")
            elif team == "cppcc":
                # 全国委员会本身不直接挂主席；主席是常务委员会的领导者。
                leader = self._decorate(self.by_id["cppcc:standing_committee"], day).get("leader")
            elif team == "congress":
                # 全国人民代表大会是最高国家权力机关，本身不设委员长；
                # 委员长是全国人大常委会的组成人员/领导职务。
                leader = self._decorate(self.by_id["congress:standing_committee"], day).get("leader")
            else:
                leader = root.get("leader")
            if team == "military":
                items = [i for i in self.institutions if i["team"] == "other"
                         and i["group_type"] == "military" and self._is_real(i)]
            else:
                items = [i for i in self.institutions if i["team"] == team and self._is_real(i)]
                if team == "party":
                    items += [i for i in self.institutions
                              if i["id"] == "other:military" and self._is_real(i)]
            term = central_team_term(team, day)
            if team == "cppcc":
                count = sum(
                    1 for item in items
                    if not item.get("hidden") and item.get("counted", True)
                )
            elif team == "congress":
                count = sum(
                    1 for item in items
                    if not item.get("hidden") and item.get("counted", True)
                )
            else:
                count = len(items)
            teams[team] = {
                "key": team, "label": meta["label"], "short": meta["short"],
                "color": meta["color"], "count": count,
                "leader": leader,
                "term": term,
                "term_label": term["label"] if term else None,
                "terms": central_team_series(team),
            }
        others = []
        for key, label in (("judicial", "两高"), ("mass", "群团"),
                           ("supervision", "纪委监委"), ("deliberative", "议事协调")):
            items = [i for i in self.institutions if i["team"] == "other"
                     and i["group_type"] == key and self._is_real(i)]
            others.append({"key": key, "label": label, "count": len(items),
                           "color": self.data["teams"]["other"]["color"]})
        required = [
            self._decorate(i, day) for i in self.institutions
            if self._is_real(i) and not i.get("hidden")
            and i.get("principal_required", True) and self._exists(i, day)
        ]
        filled = [i for i in required if i.get("leader")]
        return {
            "as_of": day.isoformat(),
            "coverage_start": self.data["coverage_start"],
            "team_coverage": self.data.get("team_coverage", {}),
            "teams": teams,
            "term_anchors": {team: central_team_series(team) for team in roots},
            "other": others,
            "coverage": {
                "required": len(required),
                "filled": len(filled),
                "missing": len(required) - len(filled),
                "ratio": round(len(filled) / len(required), 4) if required else 1.0,
            },
        }

    def org(self, team: str, day: date) -> dict:
        self._reload_structure()
        if team not in {"party", "congress", "president", "government", "military", "cppcc", "other"}:
            raise KeyError(team)
        if team == "military":
            items = [
                self._decorate(inst, day)
                for inst in self.institutions
                if inst["team"] == "other" and inst["group_type"] == "military"
            ]
        else:
            items = [
                self._decorate(inst, day)
                for inst in self.institutions
                if inst["team"] == team
                and not (team in {"cppcc", "congress"} and inst.get("hidden"))
            ]
        if team == "party":
            # 中央军事委员会由中央委员会决定组成人员，作为党中央组织序列中的
            # 军事机关展示；它在军委系统中仍保留独立入口。
            military = next((inst for inst in self.institutions if inst["id"] == "other:military"), None)
            if military is not None and all(item["id"] != military["id"] for item in items):
                items.append(self._decorate(military, day))
        items.sort(key=lambda i: (i["sort_order"], i["name"]))
        term = central_team_term(team, day)
        return {
            "team": team,
            "as_of": day.isoformat(),
            "term": term,
            "term_label": term["label"] if term else None,
            "terms": central_team_series(team),
            "scope": self.data.get("team_notes", {}).get(team),
            "institutions": items,
        }

    def institution(self, inst_id: str, day: date) -> dict:
        self._reload_structure()
        inst = self.by_id[inst_id]
        detail = self._decorate(inst, day)
        history = self._dataset_leaders(inst, history_as_of=day)
        for leader in history:
            leader["central_committee"] = self.committee(
                leader["officer_id"],
                min(day, date.fromisoformat(leader["end_date"])) if leader.get("end_date") else day,
            )
        seat_map: dict[str, dict] = {}
        for leader in history:
            inst_name = detail.get("name", "")
            seat_title = leader.get("full_title") or leader["title"]
            if inst_id == "party:general_secretary":
                seat_title = inst_name
            elif seat_title == leader["title"] and not seat_title.startswith(inst_name):
                seat_title = f"{inst_name}{seat_title}"
            seat_key = leader.get("seat_id") or seat_title
            seat = seat_map.setdefault(seat_key, {
                "id": seat_key,
                "title": seat_title,
                "is_principal": leader.get("seat_type") in {"principal", "minister"},
                "leaders": [],
                "history": [],
            })
            seat["history"].append(leader)
            is_current = (leader["tenure_status"] == "active" if "tenure_status" in leader
                          else self._active(leader, day))
            if is_current:
                seat["title"] = seat_title
                seat["leaders"].append(leader)
        team = self._team_for_institution(inst)
        term = central_team_term(team, day)
        return {
            **detail,
            "term": term,
            "term_label": term["label"] if term else None,
            "history": history,
            "leader_history": inst.get("leaders", []),
            "seats": list(seat_map.values()),
            **({"committee_stats": self.committee_stats(day),
                 "committee_members": self.committee_members(day),
                 "committee_alternates": self.committee_alternates(day)}
               if inst_id == "party:central_committee" else {}),
        }


central_service = CentralService()
