"""FastAPI application factory."""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

import httpx
from fastapi import FastAPI
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from maktabkhoone_downloader import __version__
from maktabkhoone_downloader.api.routes import router
from maktabkhoone_downloader.config import Settings
from maktabkhoone_downloader.db.repo import JobRepository
from maktabkhoone_downloader.services.auth import AuthService, CaptchaSolver
from maktabkhoone_downloader.services.client import MaktabKhooneClient
from maktabkhoone_downloader.services.downloader import VideoDownloader
from maktabkhoone_downloader.services.events import EventBus
from maktabkhoone_downloader.services.jobs import JobManager
from maktabkhoone_downloader.services.user_agents import UserAgentRotator

logger = logging.getLogger(__name__)


def create_app(
    settings: Settings | None = None,
    *,
    upstream_transport: httpx.AsyncBaseTransport | None = None,
    captcha_solver: CaptchaSolver | None = None,
) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
        engine = create_async_engine(settings.database_url, pool_pre_ping=True)
        session_factory = async_sessionmaker(engine, expire_on_commit=False)
        repo = JobRepository(engine, session_factory)
        try:
            await repo.create_schema()
            await repo.mark_interrupted()
        except Exception:
            await engine.dispose()
            logger.error(
                "Could not connect to PostgreSQL. Start it with "
                "`docker compose up -d db` and check MAKTABKHOONE_DATABASE_URL."
            )
            raise

        user_agents = UserAgentRotator()
        max_connections = max(1, int(settings.max_connections))
        http = httpx.AsyncClient(
            timeout=httpx.Timeout(settings.request_timeout),
            limits=httpx.Limits(
                max_connections=max_connections,
                max_keepalive_connections=max(1, max_connections // 2),
            ),
            follow_redirects=True,
            transport=upstream_transport,
        )
        auth = AuthService(settings, http, user_agents, captcha_solver=captcha_solver)
        client = MaktabKhooneClient(http, auth, user_agents)
        downloader = VideoDownloader(http, user_agents)
        events = EventBus()
        manager = JobManager(settings, repo, client, downloader, events)

        app.state.settings = settings
        app.state.repo = repo
        app.state.events = events
        app.state.manager = manager
        manager.start()
        try:
            yield
        finally:
            await manager.stop()
            await http.aclose()
            await engine.dispose()

    app = FastAPI(
        title="MaktabKhoone Downloader",
        version=__version__,
        lifespan=lifespan,
    )
    app.include_router(router, prefix="/api")

    dist: Path = settings.frontend_dist
    if dist.is_dir() and (dist / "index.html").is_file():
        assets = dist / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

        @app.get("/{full_path:path}", include_in_schema=False)
        async def serve_spa(full_path: str):
            if full_path:
                candidate = (dist / full_path).resolve()
                if candidate.is_file() and dist.resolve() in candidate.parents:
                    return FileResponse(candidate)
            return FileResponse(dist / "index.html")

    else:

        @app.get("/", include_in_schema=False)
        async def placeholder():
            return JSONResponse(
                {
                    "message": "MaktabKhoone Downloader API is running. Build the "
                    "frontend in ./frontend (npm run build) to enable the web UI.",
                    "docs": "/docs",
                }
            )

    return app


app = create_app()
