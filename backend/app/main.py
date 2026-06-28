"""FastAPI application factory: CORS, lifespan, middleware, error handlers."""
from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

from app.core.config import Settings, get_settings
from app.core.database import MongoDBConnection
from app.core.errors import register_exception_handlers
from app.core.logging import RequestIdMiddleware, configure_logging
from app.core.ratelimit import limiter
from app.dependencies import resolve_actor
from app.routers import auth, health, jobs


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        connection = MongoDBConnection(settings)
        await connection.connect()
        app.state.mongo = connection
        app.state.settings = settings
        try:
            yield
        finally:
            await connection.disconnect()

    app = FastAPI(
        title="Mongo Job Operation Board",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.state.limiter = limiter

    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins_list,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Request-ID"],
    )

    register_exception_handlers(app)

    @app.exception_handler(RateLimitExceeded)
    async def _handle_rate_limit(
        request: Request, exc: RateLimitExceeded
    ) -> JSONResponse:
        rid = getattr(request.state, "request_id", "-")
        return JSONResponse(
            status_code=429,
            content={
                "error": {
                    "code": "rate_limited",
                    "message": "Too many requests, slow down",
                    "request_id": rid,
                }
            },
            headers={"X-Request-ID": rid},
        )

    # Exempt from the gate: /api/health/* (K8S probes) and /api/auth/* (login).
    app.include_router(health.router)
    app.include_router(auth.router)
    # Gate every jobs route (reads AND writes) behind resolve_actor.
    app.include_router(jobs.router, dependencies=[Depends(resolve_actor)])
    return app


app = create_app()
