from __future__ import annotations

import hashlib
import json
from datetime import date
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response

from ..core.cache import dumps
from ..core.vocabulary import VOCABULARY
from ..domain import CATEGORY_ORDER
from ..schemas import (
    CareerResponse,
    CompareResponse,
    CoverageResponse,
    DirectoryResponse,
    EventInfo,
    MetaResponse,
    OfficerOut,
    OfficerProfileResponse,
    RegionDetailResponse,
    RegionOut,
    RegionTimelineResponse,
    SeatHistoryResponse,
    SnapshotResponse,
)
from ..services.query import NotFoundError, QueryService
from ..services.central import CENTRAL_START, DATASET, central_service
from ..services.quality import quality_page, quality_report
from ..services.quality_term20 import term20_report
from ..services.temporal_diff import temporal_diff
from ..temporal.membership import START, END, TERM_COVERAGE_START
from ..temporal.model import SCOPE
from ..services.institution_contract import child_summary, institution_envelope
from .temporal import router as temporal_router

router = APIRouter()
router.include_router(temporal_router)

MIN_DATE = date(2012, 11, 8)


@router.get("/quality")
def get_quality(
    page: int | None = Query(None, ge=1),
    page_size: int | None = Query(None, ge=1, le=200),
    group: str = "",
    term: int = 0,
    region: str = "",
    issue: str = "",
    search: str = "",
    source: int | None = Query(None, ge=1),
):
    data = json.loads(DATASET.read_text(encoding="utf-8"))
    if page is None and page_size is None:
        return quality_report(data)
    return quality_page(data, group=group, term=term, region=region, issue=issue,
                        search=search, source=source, page=page or 1, page_size=page_size or 30)


def get_service(request: Request) -> QueryService:
    return request.app.state.service


Service = Annotated[QueryService, Depends(get_service)]


@router.get("/temporal/diff")
def get_temporal_diff(
    before: date,
    after: date,
    service: Service,
    dataset_version: str | None = None,
):
    if not (TERM_COVERAGE_START <= before.isoformat() < after.isoformat() <= END):
        raise HTTPException(422, detail={"code": "outside_temporal_coverage",
                                         "coverage_start": TERM_COVERAGE_START, "coverage_end": END})
    index = central_service.temporal()
    if index is None:
        raise HTTPException(503, detail={"code": "temporal_model_unavailable"})
    if dataset_version is not None and dataset_version != index.version:
        raise HTTPException(409, detail={"code": "dataset_version_mismatch", "current": index.version})
    service.repo.reload_if_changed()
    return temporal_diff(index, service, before.isoformat(), after.isoformat())


@router.get("/quality/term20")
def get_term20_quality(service: Service, as_of: date = date.fromisoformat(END)) -> dict:
    if not START <= as_of.isoformat() <= END:
        raise HTTPException(422, detail={"code": "outside_temporal_coverage"})
    version = DATASET.stat().st_mtime_ns
    index = central_service.temporal()
    if index is None:
        raise HTTPException(503, detail={"code": "temporal_model_unavailable"})
    service.repo.reload_if_changed()
    if getattr(service.repo, "dataset_version", None) != version:
        raise HTTPException(409, detail={"code": "dataset_version_mismatch"})
    report = term20_report(index, central_service, service, as_of)
    if DATASET.stat().st_mtime_ns != version:
        raise HTTPException(409, detail={"code": "dataset_version_mismatch"})
    return report


def _ensure_day(day: date) -> date:
    if day < MIN_DATE:
        raise HTTPException(
            status_code=422,
            detail={"code": "date_out_of_range", "message": "时间轴最早支持 2012-11-08（中共十八大）"},
        )
    if day > date.today():
        raise HTTPException(
            status_code=422,
            detail={"code": "date_in_future", "message": "不能查询未来日期"},
        )
    return day


def _ok(payload, request: Request, response: Response, cache_status: str) -> Response:
    body = dumps(payload)
    etag = '"' + hashlib.sha1(body.encode()).hexdigest()[:20] + '"'
    headers = {
        "ETag": etag,
        "X-Cache": cache_status,
        "Cache-Control": "no-cache, max-age=0, must-revalidate",
    }
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers=headers)
    return Response(content=body, media_type="application/json; charset=utf-8", headers=headers)


def _parse_categories(value: str | None) -> list[str] | None:
    if not value:
        return None
    items = [item.strip() for item in value.split(",") if item.strip()]
    unknown = [item for item in items if item not in CATEGORY_ORDER]
    if unknown:
        raise HTTPException(
            status_code=422,
            detail={"code": "invalid_categories", "message": f"未知分类: {', '.join(unknown)}"},
        )
    return items or None


def _central_day(day: date) -> date:
    if day < CENTRAL_START:
        raise HTTPException(
            status_code=422,
            detail={"code": "central_date_out_of_range",
                    "message": "中央机构数据从 2012-11-08（十八大开幕）开始"},
        )
    return day


@router.get("/central/overview", tags=["central"], summary="中央机构四套班子概览")
def central_overview(
    request: Request,
    response: Response,
    day: Annotated[date | None, Query(alias="date")] = None,
):
    day = _central_day(day or date(2026, 10, 29))
    payload = central_service.overview(day)
    return _ok(payload, request, response, "miss")


@router.get("/central/org", tags=["central"], summary="中央机构组织架构")
def central_org(
    request: Request,
    response: Response,
    team: str = Query("party"),
    day: Annotated[date | None, Query(alias="date")] = None,
):
    day = _central_day(day or date(2026, 10, 29))
    if team not in {"party", "congress", "president", "government", "military", "cppcc", "other"}:
        raise HTTPException(status_code=422, detail={"code": "bad_team", "message": "未知中央板块"})
    return _ok(central_service.org(team, day), request, response, "miss")


@router.get("/central/snapshot", tags=["central"], summary="中央机构时点快照")
def central_snapshot(
    request: Request,
    response: Response,
    team: str = Query("party"),
    day: Annotated[date | None, Query(alias="date")] = None,
):
    day = _central_day(day or date(2026, 10, 29))
    if team not in {"party", "congress", "president", "government", "military", "cppcc", "other"}:
        raise HTTPException(status_code=422, detail={"code": "bad_team", "message": "未知中央板块"})
    payload = {
        "team": team,
        "as_of": day.isoformat(),
        "overview": central_service.overview(day),
        "org": central_service.org(team, day),
    }
    return _ok(payload, request, response, "miss")


@router.get("/institutions/{entity_type}/{inst_id}", tags=["institutions"], summary="机构信息统一详情")
def institution_detail(
    entity_type: str,
    inst_id: str,
    request: Request,
    response: Response,
    day: Annotated[date | None, Query(alias="date")] = None,
):
    if entity_type not in {"central", "province", "prefecture", "county", "subordinate"}:
        raise HTTPException(
            status_code=422,
            detail={"code": "bad_entity_type", "message": f"未知机构类型: {entity_type}"},
        )
    if entity_type != "central":
        raise HTTPException(
            status_code=404,
            detail={
                "code": "institution_adapter_not_available",
                "message": f"{entity_type} 机构适配器尚未接入统一数据源",
            },
        )
    day = _central_day(day or date(2026, 10, 29))
    if inst_id not in central_service.by_id:
        raise NotFoundError(f"未知机构: {inst_id}")
    payload = central_service.institution(inst_id, day)
    children = [
        child_summary(item)
        for item in central_service.by_id.values()
        if item.get("parent_id") == inst_id
    ]
    return _ok(
        institution_envelope(
            payload,
            entity_type="central",
            children=children,
            history_available=TERM_COVERAGE_START <= day.isoformat() <= END,
        ),
        request,
        response,
        "miss",
    )


@router.get("/central/institutions/{inst_id}", tags=["central"], summary="中央机构详情")
def central_institution(
    inst_id: str,
    request: Request,
    response: Response,
    day: Annotated[date | None, Query(alias="date")] = None,
):
    day = _central_day(day or date(2026, 10, 29))
    if inst_id not in central_service.by_id:
        raise NotFoundError(f"未知中央机构: {inst_id}")
    return _ok(central_service.institution(inst_id, day), request, response, "miss")


@router.get("/central/committee", tags=["central"], summary="官员中央委员身份")
def central_committee(
    request: Request,
    response: Response,
    officer_id: Annotated[int | None, Query(gt=0)] = None,
    name: Annotated[str | None, Query(min_length=1)] = None,
    day: Annotated[date | None, Query(alias="date")] = None,
):
    # 中央机构图从二十大开始，但中央委员身份要覆盖十八/十九/二十届，
    # 因此这里只受全局时间轴下限约束。
    day = _ensure_day(day or date(2026, 10, 29))
    if (officer_id is None) == (name is None):
        raise HTTPException(422, "请提供 officer_id 或姓名中的一项")
    matches = central_service.lookup_people(officer_id, name)
    if not matches:
        raise HTTPException(404, "未找到人员")
    if len(matches) > 1:
        raise HTTPException(409, "存在同名人员，请使用 officer_id 查询")
    person = matches[0]
    return _ok({"officer_id": person["id"], "name": person["name"], "as_of": day.isoformat(),
                "committee": central_service.committee(person["id"], day),
                "party_roles": central_service.party_roles_for(person["id"])},
               request, response, "miss")

@router.get("/meta/vocabulary", tags=["meta"], summary="统一标识词汇表")
def get_vocabulary(request: Request, response: Response):
    return _ok({**VOCABULARY, "temporal_scope": SCOPE}, request, response, "miss")


@router.get("/meta", response_model=MetaResponse, tags=["meta"], summary="数据集元信息")
def get_meta(request: Request, response: Response, service: Service):
    payload, status = service.meta()
    return _ok(payload, request, response, status)


@router.get("/events", response_model=list[EventInfo], tags=["meta"], summary="时间轴里程碑")
def get_events(request: Request, response: Response, service: Service):
    return _ok(service.events(), request, response, "STATIC")


@router.get("/regions", response_model=list[RegionOut], tags=["regions"], summary="行政区划列表")
def list_regions(
    request: Request,
    response: Response,
    service: Service,
    level: str | None = Query(None, pattern="^(country|province|prefecture|county)$"),
    parent_code: str | None = None,
):
    regions = service.repo.list_regions(level=level, parent_code=parent_code)
    return _ok(
        [
            {
                "code": region.code,
                "name": region.name,
                "short_name": region.short_name,
                "level": region.level,
                "parent_code": region.parent_code,
                "centroid": list(region.centroid) if region.centroid else None,
                "sort_order": region.sort_order,
            }
            for region in regions
        ],
        request,
        response,
        "MISS",
    )


@router.get(
    "/map/snapshot",
    response_model=SnapshotResponse,
    tags=["map"],
    summary="按日期获取 31 省四套班子快照",
)
def map_snapshot(
    request: Request,
    response: Response,
    service: Service,
    as_of: date | None = Query(None, alias="date", description="YYYY-MM-DD，默认今天"),
    regions: str | None = Query(None, description="逗号分隔的省级行政区划代码"),
    categories: str | None = Query(None, description="party,congress,government,cppcc"),
):
    day = _ensure_day(as_of or date.today())
    codes = [code.strip() for code in regions.split(",") if code.strip()] if regions else None
    payload, status = service.snapshot(day, codes, _parse_categories(categories))
    return _ok(payload, request, response, status)


@router.get(
    "/regions/{region_code}/leaders",
    response_model=RegionDetailResponse,
    tags=["map"],
    summary="某省某日四套班子详情",
)
def region_leaders(
    region_code: str,
    request: Request,
    response: Response,
    service: Service,
    as_of: date | None = Query(None, alias="date"),
):
    day = _ensure_day(as_of or date.today())
    payload, status = service.region_detail(region_code, day)
    return _ok(payload, request, response, status)


@router.get(
    "/regions/{region_code}/timeline",
    response_model=RegionTimelineResponse,
    tags=["map"],
    summary="某省四套班子席位更替时间线",
)
def region_timeline(
    region_code: str,
    request: Request,
    response: Response,
    service: Service,
    from_date: date | None = Query(None, alias="from"),
    to_date: date | None = Query(None, alias="to"),
):
    start = _ensure_day(from_date or MIN_DATE)
    end = _ensure_day(to_date or date.today())
    payload, status = service.region_timeline(region_code, start, end)
    return _ok(payload, request, response, status)


@router.get(
    "/regions/{region_code}/seats/{seat_key}/history",
    response_model=SeatHistoryResponse,
    tags=["seats"],
    summary="单个席位自十八大以来的完整任职史",
)
def seat_history(
    region_code: str,
    seat_key: str,
    request: Request,
    response: Response,
    service: Service,
    as_of: date | None = Query(None, alias="date"),
):
    day = _ensure_day(as_of or date.today())
    payload, status = service.seat_history(region_code, seat_key, day)
    return _ok(payload, request, response, status)


@router.get("/officers", response_model=list[OfficerOut], tags=["officers"], summary="按姓名搜索官员")
def search_officers(
    request: Request,
    response: Response,
    service: Service,
    q: str = Query("", max_length=32),
    limit: int = Query(20, ge=1, le=50),
):
    payload = service.search_officers(q, limit)
    result = _ok(payload, request, response, "MISS")
    result.headers["X-Total-Count"] = str(service.count_officers(q))
    return result


@router.get("/directory", response_model=DirectoryResponse, tags=["directory"],
            summary="官员名册（人类可读表格数据）")
def directory(
    request: Request,
    response: Response,
    service: Service,
    q: str = Query("", max_length=64),
    region: str | None = Query(None, description="省级行政区划代码"),
    category: str | None = Query(None, pattern="^(party|congress|government|cppcc|other)$"),
    status: str | None = Query(None, pattern="^(active|retired|under_investigation|expelled|deceased|left|unknown|review_pending)$"),
    rank: str | None = Query(None, description="行政级别 key"),
    as_of: date | None = Query(None, alias="date"),
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
):
    day = _ensure_day(as_of) if as_of else service.coverage_end
    payload, cache_status = service.directory(
        query=q, region=region, category=category, status=status,
        rank_level=rank, as_of=day, page=page, page_size=page_size,
    )
    return _ok(payload, request, response, cache_status)


@router.get("/coverage", response_model=CoverageResponse, tags=["meta"],
            summary="数据覆盖率与完整率报告")
def coverage(
    request: Request,
    response: Response,
    service: Service,
    as_of: date | None = Query(None, alias="date"),
):
    day = _ensure_day(as_of) if as_of else service.coverage_end
    payload, cache_status = service.coverage(day)
    return _ok(payload, request, response, cache_status)


@router.get("/officers/{officer_id}", response_model=OfficerProfileResponse,
            tags=["officers"], summary="官员档案与当前职务")
def officer_profile(
    officer_id: int,
    request: Request,
    response: Response,
    service: Service,
    as_of: date | None = Query(None, alias="date"),
):
    day = _ensure_day(as_of or date.today())
    payload = service.officer_profile(officer_id, day)
    return _ok(payload, request, response, "MISS")


@router.get(
    "/officers/{officer_id}/career",
    response_model=CareerResponse,
    tags=["officers"],
    summary="官员履历甘特图数据",
)
def officer_career(
    officer_id: int,
    request: Request,
    response: Response,
    service: Service,
    from_date: date | None = Query(None, alias="from"),
    to_date: date | None = Query(None, alias="to"),
):
    start = _ensure_day(from_date or MIN_DATE)
    end = _ensure_day(to_date or date.today())
    payload, status = service.career(officer_id, start, end)
    return _ok(payload, request, response, status)


@router.get("/compare", response_model=CompareResponse, tags=["compare"],
            summary="多省班子对比")
def compare(
    request: Request,
    response: Response,
    service: Service,
    regions: str = Query(..., description="逗号分隔，最多 6 个省"),
    as_of: date | None = Query(None, alias="date"),
):
    day = _ensure_day(as_of or date.today())
    codes = [code.strip() for code in regions.split(",") if code.strip()]
    if not codes:
        raise HTTPException(status_code=422, detail={"code": "empty_regions", "message": "至少选择 1 个省"})
    payload, status = service.compare(day, codes)
    return _ok(payload, request, response, status)


@router.get("/health", tags=["meta"], summary="健康检查")
def health(request: Request):
    service: QueryService = request.app.state.service
    return {
        "status": "ok",
        "repository": service.repo.health(),
        "cache": service.cache.stats(),
    }
