"""Pro Brawlhalla Career — FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api import automation, careers, org, replays, tournaments, world
from app.config import DEFAULT_REPLAYS_DIR, FRONTEND_DIST_DIR
from app.db.database import init_db
from app.replay.watcher import watcher_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    watcher_manager.start(DEFAULT_REPLAYS_DIR)
    try:
        yield
    finally:
        watcher_manager.stop()


app = FastAPI(
    title="Pro Brawlhalla Career",
    version="4.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(careers.router)
app.include_router(tournaments.router)
app.include_router(world.router)
app.include_router(org.router)
app.include_router(replays.router)
app.include_router(automation.router)


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "pro-brawlhalla-career"}


if FRONTEND_DIST_DIR.exists() and (FRONTEND_DIST_DIR / "index.html").exists():
    assets_dir = FRONTEND_DIST_DIR / "assets"
    if assets_dir.exists():
        app.mount("/assets", StaticFiles(directory=str(assets_dir)), name="assets")

    @app.get("/{full_path:path}")
    def serve_spa(full_path: str):
        if full_path == "api" or full_path.startswith("api/"):
            raise HTTPException(status_code=404, detail="Endpoint não encontrado")
        candidate = FRONTEND_DIST_DIR / full_path
        if full_path and candidate.exists() and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(FRONTEND_DIST_DIR / "index.html")
