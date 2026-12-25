"""Local-only maintenance. Never accept paths, receipt bodies or executable commands."""
from contextlib import contextmanager
import json
import secrets
from typing import Annotated, Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Path, Request, Response
from pydantic import BaseModel, ConfigDict, Field

from ..services.maintenance import Conflict, Maintenance

router = APIRouter(prefix="/maintenance/term20")
LOCAL = {"localhost", "127.0.0.1", "::1"}


class Draft(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base: dict[str, str]
    facts: dict[str, list[dict]]


class Decision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    note: str = Field(default="", max_length=2000)


def local(request: Request, response: Response):
    response.headers["Cache-Control"] = "no-store"
    service = request.app.state.maintenance
    if service is None:
        raise HTTPException(404, "本部署未提供维护工具")
    try:
        origin = urlsplit(request.headers["origin"]).hostname if "origin" in request.headers else request.url.hostname
    except ValueError:
        origin = None
    if (not request.client or request.client.host not in LOCAL or request.url.hostname not in LOCAL
            or origin not in LOCAL):
        raise HTTPException(403, "仅限本机维护")
    return service


def authorized(request: Request, service: Maintenance = Depends(local)):
    if not service.token:
        raise HTTPException(403, "服务器未开启写入")
    if not secrets.compare_digest(request.headers.get("authorization", "").encode(),
                                  ("Bearer " + service.token).encode()):
        raise HTTPException(401, "维护密钥无效")
    return service


@contextmanager
def exclusive(service):
    if not service.lock.acquire(blocking=False):
        raise HTTPException(409, "已有维护操作进行中，请稍后重试")
    try:
        yield
    except (Conflict, FileExistsError) as exc:
        raise HTTPException(409, str(exc) if isinstance(exc, Conflict) else "已有发布进行中") from exc
    except (KeyError, TypeError, ValueError) as exc:
        message = str(exc).strip().splitlines()
        raise HTTPException(422, message[-1][:500] if message else "请核对字段格式") from exc
    except OSError as exc:
        raise HTTPException(500, "维护文件读写失败，请核对本机日志和发布凭据") from exc
    finally:
        service.lock.release()


@router.get("")
def catalog(service: Maintenance = Depends(local)):
    with exclusive(service):
        return service.catalog()


@router.post("/preview")
def preview(draft: Draft, service: Maintenance = Depends(authorized)):
    with exclusive(service):
        data = draft.model_dump()
        if len(json.dumps(data, ensure_ascii=False, allow_nan=False).encode()) > 2_000_000:
            raise HTTPException(413, "草稿超过 2 MB")
        return service.submit(data)


@router.post("/history")
def history(service: Maintenance = Depends(authorized)):
    with exclusive(service):
        return service.history()


@router.post("/{key}/{action}")
def decide(key: Annotated[str, Path(pattern=r"^[0-9a-f]{32}$")],
           action: Literal["view", "approve", "publish", "rollback"],
           decision: Decision, service: Maintenance = Depends(authorized)):
    with exclusive(service):
        return service.transition(key, action, decision.note)
