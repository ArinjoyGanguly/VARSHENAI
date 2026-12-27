from __future__ import annotations

from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api.routes import ai_routes, dashboard_routes, data, gee_routes, geography, health, map_routes, ml_routes, rainfall
from backend.config.settings import ensure_directories, settings
from backend.data_pipeline.database.session import init_db


@asynccontextmanager
async def lifespan(_app: FastAPI):
    ensure_directories()
    init_db()
    yield


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.app_name,
        version=settings.api_version,
        description="Real-data climate intelligence, geospatial aggregation, and rainfall REST API for India.",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(health.router, prefix=settings.api_prefix)
    app.include_router(data.router, prefix=settings.api_prefix)
    app.include_router(geography.router, prefix=settings.api_prefix)
    app.include_router(rainfall.router, prefix=settings.api_prefix)
    app.include_router(map_routes.router, prefix=settings.api_prefix)
    app.include_router(ml_routes.router, prefix=settings.api_prefix)
    app.include_router(dashboard_routes.router, prefix=settings.api_prefix)
    app.include_router(gee_routes.router, prefix=settings.api_prefix)
    app.include_router(ai_routes.router, prefix=settings.api_prefix)

    return app


app = create_app()
