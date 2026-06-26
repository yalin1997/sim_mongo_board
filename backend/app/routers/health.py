"""Liveness and readiness probes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, Response, status

from app.core.database import MongoDBConnection
from app.dependencies import get_connection

router = APIRouter(prefix="/api/health", tags=["health"])


@router.get("/live")
async def live() -> dict[str, str]:
    """Liveness — the process is up."""
    return {"status": "ok"}


@router.get("/ready")
async def ready(
    response: Response,
    connection: MongoDBConnection = Depends(get_connection),
) -> dict[str, str]:
    """Readiness — MongoDB must answer a ping, else 503."""
    ok = await connection.ping()
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "unavailable"}
    return {"status": "ok"}
