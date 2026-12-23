from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy import text

from app.core.db import Database

router = APIRouter(prefix="/health", tags=["health"])


class LiveOut(BaseModel):
    status: Literal["ok"]
    version: str
    environment: str


class ReadyOut(BaseModel):
    status: Literal["ok", "degraded"]
    checks: dict[str, Literal["ok", "fail"]]


@router.get("/live", response_model=LiveOut)
async def live(request: Request) -> LiveOut:
    """Process is up. Does not touch dependencies."""
    s = request.app.state.settings
    return LiveOut(status="ok", version=s.version, environment=s.environment)


@router.get("/ready", response_model=ReadyOut, responses={503: {"model": ReadyOut}})
async def ready(request: Request) -> JSONResponse:
    """Dependencies reachable. Used by the load balancer before routing traffic."""
    database: Database = request.app.state.db
    checks: dict[str, Literal["ok", "fail"]] = {}
    try:
        async with database.engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:
        checks["database"] = "fail"
    healthy = all(v == "ok" for v in checks.values())
    body = ReadyOut(status="ok" if healthy else "degraded", checks=checks)
    return JSONResponse(status_code=200 if healthy else 503, content=body.model_dump())
