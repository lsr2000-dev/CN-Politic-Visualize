from __future__ import annotations

import json
from datetime import date
from pathlib import Path

DATA = Path(__file__).resolve().parent.parent / "data" / "vocabulary.json"
VOCABULARY = json.loads(DATA.read_text(encoding="utf-8"))

TERMS = {item["ordinal"]: item for item in VOCABULARY["terms"]}
CENTRAL_TERM_SERIES = VOCABULARY.get("central_term_series", {})
CENTRAL_TEAM_TERMS = VOCABULARY.get("central_team_terms", {})
RANKS = VOCABULARY["ranks"]
PERSON_STATUS = VOCABULARY["person_status"]
TENURE_STATUS = VOCABULARY["tenure_status"]
IDENTITY_STATUS = VOCABULARY["identity_status"]
IDENTITY_TYPES = VOCABULARY["identity_types"]
COMMITTEE_TYPES = VOCABULARY["committee_types"]


def term_label(ordinal: int | str | None) -> str:
    try:
        return TERMS[int(ordinal)]["label"]
    except (KeyError, TypeError, ValueError):
        return f"{ordinal}届" if ordinal is not None else ""


def central_team_series(team: str | None) -> list[dict]:
    """Return the vocabulary-defined term series followed by a central team."""
    series = CENTRAL_TEAM_TERMS.get(team or "")
    if not series:
        return []
    return [dict(item) for item in CENTRAL_TERM_SERIES.get(series, [])]


def central_team_term(team: str | None, day: date | str | None) -> dict | None:
    """Resolve the active term for a central team at a given day."""
    if day is None:
        return None
    iso = day.isoformat() if isinstance(day, date) else str(day)
    current = None
    for term in central_team_series(team):
        if term["anchor"] <= iso:
            current = term
    return current


def rank_label(code: str | None) -> str:
    return RANKS.get(code or "", RANKS["unknown"])


_PARTY_ROLE_RANKS = (
    ({"politburo_standing", "military_chair"}, "national_leader"),
    (
        {
            "politburo_member",
            "secretariat_member",
            "discipline_secretary",
            "military_vice_chair",
            "military_member",
        },
        "vice_national_leader",
    ),
)


def rank_from_party_roles(roles) -> str | None:
    """Resolve leadership rank from party/military roles on the server.

    Frontends must not decide Politburo or military leadership levels; they use
    the returned rank code and label instead.
    """
    codes = set(roles or ())
    for rule, level in _PARTY_ROLE_RANKS:
        if codes & rule:
            return level
    return None


def status_label(scope: str, code: str | None) -> str:
    table = {
        "person": PERSON_STATUS,
        "tenure": TENURE_STATUS,
        "identity": IDENTITY_STATUS,
    }.get(scope, {})
    return table.get(code or "", code or "")


def identity_label(
    ordinal: int | str | None,
    role: str,
    status: str = "active",
) -> str:
    role_label = IDENTITY_TYPES.get(role, {}).get("label", role)
    label = f"{term_label(ordinal)}{role_label}"
    return f"原{label}" if status != "active" else label


def committee_label(ordinal: int | str | None, member_type: str, ended: bool = False) -> str:
    kind = COMMITTEE_TYPES.get(member_type, {}).get("label", member_type)
    label = f"{term_label(ordinal)}{kind}"
    return f"原{label}" if ended else label
