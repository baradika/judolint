"""FastAPI application factory for JUDOLINT."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from . import __version__
from .config import get_settings
from .db import configure_database, init_db
from .jobs.worker import JobWorker
from .services import Services
from .api.routes_candidates import router as candidates_router
from .api.routes_discovery import router as discovery_router
from .api.routes_evidence import router as evidence_router
from .api.routes_exports import router as exports_router
from .api.routes_health import health_router, system_router
from .api.routes_jobs import router as jobs_router
from .api.routes_urls import router as urls_router

logger = logging.getLogger("judolint")


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(
        level=getattr(logging, settings.log_level.upper(), logging.INFO),
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    configure_database(settings.database_url)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        init_db()
        services = Services(settings)
        app.state.services = services
        app.state.settings = settings
        worker = JobWorker(services, settings)
        app.state.worker = worker
        recovered = worker.recover_interrupted()
        if recovered:
            logger.info("memulihkan %s job yang terputus", recovered)
        if settings.worker_enabled:
            worker.start()
        try:
            yield
        finally:
            worker.stop()
            services.close()

    app = FastAPI(
        title="JUDOLINT API",
        description="Backend OSINT untuk penemuan dan analisis situs judi online.",
        version=__version__,
        lifespan=lifespan,
        openapi_url="/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
    )

    origins = settings.cors_origin_list
    app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_credentials=origins != ["*"],
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health_router)
    app.include_router(system_router)
    app.include_router(discovery_router)
    app.include_router(jobs_router)
    app.include_router(candidates_router)
    app.include_router(evidence_router)
    app.include_router(urls_router)
    app.include_router(exports_router)

    @app.exception_handler(Exception)
    async def unhandled_exception_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("kesalahan tak tertangani pada %s", request.url.path)
        return JSONResponse(status_code=500, content={"detail": "terjadi kesalahan internal"})

    return app


app = create_app()
