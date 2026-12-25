"""Party identity and committee membership bands.

These records are party qualifications, not offices.  They are kept separate
from appointment tenures so a person's resume can show a single continuous
identity strip below the timeline.  The model distinguishes central and local
party committees as well as discipline inspection committees, and remains
compatible with future local committee terms.
"""
from __future__ import annotations

from datetime import date

from ..core.vocabulary import (
    COMMITTEE_TYPES,
    IDENTITY_TYPES,
    VOCABULARY,
    committee_label,
    identity_label,
    status_label,
    term_label as format_term_label,
)
from .membership import BODY
from .time_rules import interval, state

# Only the Politburo Standing Committee and Politburo are party identities that
# were historically also imported as office-like tenures.  The Secretariat and
# the Discipline Inspection Commission Secretary are offices and remain regular
# appointment rows.
IDENTITY_POSITION_ORGS = {
    "party:politburo_standing": "politburo_standing",
    "party:politburo": "politburo_member",
}
IDENTITY_ROLE_ORGS = {role: org for org, role in IDENTITY_POSITION_ORGS.items()}
IDENTITY_SEAT_PREFIXES = tuple(f"central:{org}:seat:" for org in IDENTITY_POSITION_ORGS)
IDENTITY_ROLES = {"politburo_standing", "politburo_member", "discipline_member"}
POLITBURO_ROLES = {"politburo_standing", "politburo_member"}
DISCIPLINE_ROLES = {"discipline_member"}


def is_identity_tenure(tenure, index=None) -> bool:
    """True for a tenure row that represents a party identity, not an office."""
    if isinstance(tenure, dict):
        org = tenure.get("organization_id")
        uid = tenure.get("position_uid") or tenure.get("seat_key") or ""
        pid = tenure.get("position_id")
    else:
        org = None
        uid = getattr(tenure, "position_uid", "") or getattr(tenure, "seat_key", "") or ""
        pid = getattr(tenure, "position_id", None)
    if org in IDENTITY_POSITION_ORGS:
        return True
    if index is not None and pid is not None:
        position = index.posts.get(pid)
        if position and position.get("organization_id") in IDENTITY_POSITION_ORGS:
            return True
    return any(str(uid).startswith(prefix) for prefix in IDENTITY_SEAT_PREFIXES)


def membership_refs(m: dict) -> list[dict]:
    refs = []
    for action in m.get("actions", []):
        if action.get("evidence"):
            refs.append({
                **action["evidence"],
                "label": action["effective_on"] + " · " +
                         VOCABULARY["committee_actions"].get(action["kind"], action["kind"]),
            })
    if m.get("profile_evidence"):
        refs.append({**m["profile_evidence"], "label": "档案关联"})
    for ref in m.get("review", {}).get("evidence", []):
        refs.append({**ref, "label": "审查依据"})
    return refs


def identity_refs(row: dict) -> list[dict]:
    if row.get("source_id") is None:
        return []
    return [{
        "label": "身份依据",
        "source_id": row["source_id"],
        "locator": row.get("locator"),
        "verified": row.get("verified"),
    }]


def _duration_days(start: str | None, end: str | None, day: str) -> int:
    if not start:
        return 0
    first = date.fromisoformat(start)
    last = date.fromisoformat(end) if end else date.fromisoformat(day)
    return max(0, (last - first).days + 1)


def _is_discipline_org(org_id: str, org: dict | None) -> bool:
    if org_id == "party:discipline" or "discipline" in org_id:
        return True
    return bool(org and "纪律检查" in (org.get("name") or ""))


def _is_local_org(org: dict | None, org_id: str) -> bool:
    if org_id.startswith("province:"):
        return True
    return bool(org and (org.get("scope") in {"province", "prefecture", "county"}
                         or org.get("region_code")))


def _raw_bands(index, oid: int, day: str) -> list[dict]:
    bands: list[dict] = []
    for row in index.identities.get(oid, []):
        role = row["role"]
        if role not in IDENTITY_ROLES:
            continue
        role_label = IDENTITY_TYPES.get(role, {}).get("label", role)
        term_text = row.get("term_label") or (
            format_term_label(row.get("term")) if row.get("term") is not None else ""
        )
        full_label = identity_label(row.get("term"), role)
        discipline = role in DISCIPLINE_ROLES
        bands.append({
            "source": "identity",
            "kind": "identity",
            "record_id": row["id"],
            "record_ids": [row["id"]],
            "role": role,
            "role_label": role_label,
            "base_label": role_label,
            "label": full_label,
            "title": full_label,
            "organization_id": "party:discipline" if discipline else IDENTITY_ROLE_ORGS.get(role),
            "term_labels": [term_text] if term_text else [],
            "terms": [row["term"]] if row.get("term") is not None else [],
            "track": "central_discipline" if discipline else "central_party",
            "track_label": "中央纪委身份" if discipline else "中央党内身份",
            "start_date": row.get("start_date"),
            "end_date": row.get("end_date"),
            "start_precision": row.get("start_precision", "day"),
            "end_precision": row.get("end_precision"),
            "end_state": "open" if not row.get("end_date") else "bounded",
            "refs": identity_refs(row),
            "fields": row.get("field_evidence", {}),
        })
    for m in index.memberships(oid, day):
        term = index.committees.get(m["term_id"])
        if term is None:
            continue
        org_id = term["organization_id"]
        org = index.orgs.get(org_id)
        org_name = (org["name"] if not index.known_at else org["id"]) if org else org_id
        org_short = (org.get("short_name") if org and not index.known_at else None) or org_name
        local = _is_local_org(org, org_id)
        central = not local
        discipline = _is_discipline_org(org_id, org)
        for period in m.get("periods", []):
            role = period["role"]
            ordinal = term["ordinal"]
            role_name = VOCABULARY["committee_roles"].get(role, role)
            if discipline:
                if central:
                    base_label = f"{org_short}{role_name}"
                    full_label = f"{format_term_label(ordinal)}{base_label}"
                    track = "central_discipline"
                    track_label = "中央纪委身份"
                    band_role_label = base_label
                else:
                    base_label = f"{org_name} · 纪委{role_name}"
                    full_label = f"{org_name} · 第{ordinal}届纪委{role_name}"
                    track = f"local_discipline:{org_id}"
                    track_label = f"{org_name}（纪律检查委员会）"
                    band_role_label = f"纪委{role_name}"
            elif central:
                base_label = COMMITTEE_TYPES.get(role, {}).get("label", role)
                full_label = committee_label(ordinal, role)
                track = "central_party"
                track_label = "中央党内身份"
                band_role_label = base_label
            else:
                base_label = f"{org_name} · {role_name}"
                full_label = f"{org_name} · 第{ordinal}届{role_name}"
                track = f"local_party:{org_id}"
                track_label = f"{org_name}（地方党委）"
                band_role_label = role_name
            bands.append({
                "source": "membership",
                "kind": "membership",
                "record_id": m["mandate_id"],
                "record_ids": [m["mandate_id"]],
                "role": role,
                "role_label": band_role_label,
                "base_label": base_label,
                "label": full_label,
                "title": full_label,
                "organization_id": org_id,
                "term_labels": [
                    (term.get("term_label") or format_term_label(ordinal))
                    if central else f"第{ordinal}届"
                ],
                "terms": [ordinal],
                "track": track,
                "track_label": track_label,
                "start_date": period.get("start_date"),
                "end_date": period.get("end_date"),
                "start_precision": period.get("start_precision", "day"),
                "end_precision": period.get("end_precision"),
                "end_state": "open" if not period.get("end_date") else "bounded",
                "refs": membership_refs(m),
                "fields": m.get("field_evidence", {}),
                "duty": m.get("status"),
            })
    return bands


def _band_key(band: dict) -> tuple:
    return (band["kind"], band["organization_id"], band["role"])


def _merge_group(rows: list[dict]) -> list[dict]:
    merged: list[dict] = []
    for row in sorted(rows, key=lambda item: (item.get("start_date") or "", item["record_id"])):
        previous = merged[-1] if merged else None
        if previous and previous.get("end_date") and row.get("start_date"):
            gap = (date.fromisoformat(row["start_date"]) -
                   date.fromisoformat(previous["end_date"])).days
            if gap <= 1:
                previous["end_date"] = row.get("end_date")
                previous["end_precision"] = row.get("end_precision")
                previous["end_state"] = "open" if not row.get("end_date") else "bounded"
                previous["record_ids"].extend(
                    key for key in row["record_ids"] if key not in previous["record_ids"]
                )
                previous["refs"].extend(row["refs"])
                for term in row.get("terms", []):
                    if term not in previous["terms"]:
                        previous["terms"].append(term)
                for label in row.get("term_labels", []):
                    if label not in previous["term_labels"]:
                        previous["term_labels"].append(label)
                if len(previous["record_ids"]) > 1:
                    previous["label"] = previous["base_label"]
                    previous["title"] = previous["base_label"]
                    previous["merged"] = True
                continue
        merged.append({**row, "record_ids": list(row["record_ids"]), "refs": list(row["refs"]),
                       "terms": list(row.get("terms", [])),
                       "term_labels": list(row.get("term_labels", [])),
                       "merged": False})
    return merged


def identity_bands(index, oid: int, day: str) -> list[dict]:
    """Return merged, date-bounded party identity bands for one person."""
    grouped: dict[tuple, list[dict]] = {}
    for band in _raw_bands(index, oid, day):
        grouped.setdefault(_band_key(band), []).append(band)
    result: list[dict] = []
    for rows in grouped.values():
        for band in _merge_group(rows):
            sized = {
                "start_date": band.get("start_date"),
                "end_date": band.get("end_date"),
                "start_precision": band.get("start_precision", "day"),
                "end_precision": band.get("end_precision"),
                "end_state": band.get("end_state", "open" if not band.get("end_date") else "bounded"),
            }
            first, latest, earliest, last, end_state = interval(sized)
            status = state(sized, day)
            band.update({
                "band_id": ":".join(str(part) for part in (
                    band["kind"], band.get("organization_id") or "", band["role"],
                    band.get("start_date") or "",
                )),
                "bounds": [first, latest, earliest, last],
                "end_state": end_state,
                "status": status,
                "status_label": status_label("identity", band.get("duty") if status == "active" else status),
                "duration_days": _duration_days(band.get("start_date"), band.get("end_date"), day),
            })
            result.append(band)
    result.sort(key=lambda item: (
        item.get("start_date") or "9999-12-31", item["kind"], item.get("role") or ""
    ))
    return result
