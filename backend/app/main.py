"""Pro Brawlhalla Career — FastAPI Application Entrypoint."""

from contextlib import asynccontextmanager
from datetime import datetime
import traceback

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel

from app.api import automation, careers, org, replays, tournaments, world
from app.config import DATA_DIR, DEFAULT_REPLAYS_DIR, FRONTEND_DIST_DIR
from app.db.database import get_conn, init_db
from app.discord_rpc import build_career_presence_payload, discord_presence
from app.engine.relationships import (
    get_gemini_config_public,
    save_gemini_config,
    test_gemini_connection,
)
from app.replay.watcher import watcher_manager


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    watcher_manager.start(DEFAULT_REPLAYS_DIR)
    discord_presence.start()
    try:
        yield
    finally:
        discord_presence.stop()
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


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tb = "".join(traceback.format_exception(type(exc), exc, exc.__traceback__))
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(DATA_DIR / "app.log", "a", encoding="utf-8") as fp:
            fp.write(f"[{ts}] [API 500] {request.method} {request.url.path}\n{tb}\n")
    except Exception:
        pass
    return JSONResponse(
        status_code=500,
        content={"detail": f"Erro interno no servidor ({type(exc).__name__}: {exc}). Veja data/app.log."},
    )

app.include_router(careers.router)
app.include_router(tournaments.router)
app.include_router(world.router)
app.include_router(org.router)
app.include_router(replays.router)
app.include_router(automation.router)


class GeminiConfigRequest(BaseModel):
    api_key: str | None = None
    model: str | None = None


class DiscordPresenceRequest(BaseModel):
    career_id: int | None = None
    tab: str = "dashboard"
    series_id: int | None = None


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "service": "pro-brawlhalla-career"}


@app.get("/api/discord/status")
def discord_status_endpoint() -> dict:
    return discord_presence.status()


@app.post("/api/discord/presence")
def discord_presence_endpoint(req: DiscordPresenceRequest) -> dict:
    if req.career_id is None:
        res = discord_presence.set_menu_presence()
        return {"ok": True, **res}
    with get_conn() as conn:
        payload = build_career_presence_payload(conn, req.career_id, req.tab, req.series_id)
    res = discord_presence.update(
        details=payload["details"],
        state=payload["state"],
        rank_tier_key=payload["rank_tier_key"],
        small_text=payload["small_text"],
    )
    return {"ok": True, **res}


@app.get("/api/ai/gemini-config")
def get_gemini_config_endpoint() -> dict:
    return get_gemini_config_public()


@app.post("/api/ai/gemini-config")
def save_gemini_config_endpoint(req: GeminiConfigRequest) -> dict:
    return {"ok": True, **save_gemini_config(req.api_key, req.model)}


@app.post("/api/ai/gemini-test")
def test_gemini_config_endpoint(req: GeminiConfigRequest = GeminiConfigRequest()) -> dict:
    return test_gemini_connection(api_key=req.api_key, model=req.model)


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
