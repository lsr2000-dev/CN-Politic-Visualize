"""Read-only temporal queries; reject requests outside the declared coverage."""
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException

from ..services.central import central_service
from ..services.committee_evolution import committee_evolution
from ..services.dossier import dossier
from ..services.organization_history import organization_history, regional_organizations
from ..services.organization_graph import organization_graph
from ..temporal.membership import END, ORG_START, TERM_COVERAGE_START, TERM_ID
from ..temporal.query import TemporalIndex

router = APIRouter(prefix="/temporal", tags=["temporal"])


def _index(as_of: date, known_at: date | None, dataset_version: str | None) -> TemporalIndex:
    index = central_service.temporal()
    if index is None:
        raise HTTPException(503, detail={"code": "temporal_model_unavailable"})
    if dataset_version is not None and dataset_version != index.version:
        raise HTTPException(409, detail={"code": "dataset_version_mismatch", "current": index.version})
    return index.at_publication(known_at.isoformat() if known_at else None)


def term_snapshot(as_of: date, known_at: date | None = None, dataset_version: str | None = None) -> TemporalIndex:
    # Committee, roster, officer and evidence facts cover cc:18 through cc:20.
    if not TERM_COVERAGE_START <= as_of.isoformat() <= END:
        raise HTTPException(422, detail={"code": "outside_temporal_coverage",
                                         "coverage_start": TERM_COVERAGE_START, "coverage_end": END})
    return _index(as_of, known_at, dataset_version)


def org_snapshot(as_of: date, known_at: date | None = None, dataset_version: str | None = None) -> TemporalIndex:
    # Organization lives, versions, changes, successions and relations extend back
    # to the 2015 military reform decision.
    if not ORG_START <= as_of.isoformat() <= END:
        raise HTTPException(422, detail={"code": "outside_temporal_coverage",
                                         "coverage_start": ORG_START, "coverage_end": END})
    return _index(as_of, known_at, dataset_version)


TermIndex = Annotated[TemporalIndex, Depends(term_snapshot)]
OrgIndex = Annotated[TemporalIndex, Depends(org_snapshot)]


def require(available: bool):
    if not available:
        raise HTTPException(404, detail={"code": "unknown_temporal_entity"})


@router.get("/officers/{officer_id}")
def officer(officer_id: int, as_of: date, index: TermIndex) -> dict:
    require(officer_id in index.people)
    return index.officer(officer_id, as_of.isoformat())


@router.get("/officers/{officer_id}/dossier")
def officer_dossier(officer_id: int, as_of: date, index: TermIndex) -> dict:
    require(officer_id in index.people)
    return dossier(index, officer_id, as_of.isoformat())


@router.get("/positions/{position_uid}")
def position(position_uid: str, as_of: date, index: OrgIndex) -> dict:
    require(position_uid in index.by_uid)
    return index.position(position_uid, as_of.isoformat())


@router.get("/organization-graph")
def graph(as_of: date, index: OrgIndex) -> dict:
    return organization_graph(index, as_of.isoformat())


@router.get("/organizations/{organization_id}")
def organization(organization_id: str, as_of: date, index: OrgIndex) -> dict:
    require(organization_id in index.lives)
    return index.organization(organization_id, as_of.isoformat())


@router.get("/organizations/{organization_id}/relations")
def relations(organization_id: str, as_of: date, index: OrgIndex) -> dict:
    require(organization_id in index.orgs)
    return index.relations(organization_id, as_of.isoformat())


@router.get("/organizations/{organization_id}/history")
def history(organization_id: str, as_of: date, index: OrgIndex) -> dict:
    require(organization_id in index.lives)
    return organization_history(index, organization_id, as_of.isoformat())


@router.get("/regions/{region_code}/organizations")
def regional_directory(region_code: str, as_of: date, index: OrgIndex) -> dict:
    require(region_code in index.regions)
    return regional_organizations(index, region_code, as_of.isoformat())


def _term_in_range(index: TemporalIndex, term_id: str, as_of: date):
    require(term_id in index.committees)
    term = index.committees[term_id]
    end = term.get("end_date") or END
    if not term["start_date"] <= as_of.isoformat() <= end:
        raise HTTPException(422, detail={"code": "outside_temporal_coverage",
                                         "coverage_start": term["start_date"], "coverage_end": end})
    return term


@router.get("/committee")
def committee(as_of: date, index: TermIndex, term_id: str = TERM_ID) -> dict:
    _term_in_range(index, term_id, as_of)
    return index.committee(as_of.isoformat(), term_id)


@router.get("/committee/evolution")
def evolution(as_of: date, index: TermIndex, term_id: str = TERM_ID) -> dict:
    _term_in_range(index, term_id, as_of)
    return committee_evolution(index, as_of.isoformat(), term_id)


@router.get("/evidence/{subject}/{subject_id}")
def evidence(subject: str, subject_id: str, as_of: date, index: TermIndex) -> dict:
    try:
        key = int(subject_id) if subject == "tenure" else subject_id
        return index.evidence(subject, key, as_of.isoformat())
    except (KeyError, ValueError):
        raise HTTPException(404, detail={"code": "unknown_temporal_entity"}) from None
