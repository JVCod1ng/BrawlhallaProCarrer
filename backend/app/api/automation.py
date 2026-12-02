"""Official Brawlhalla API Master Database Sync endpoints (Auto-Starter removed)."""

import asyncio
import threading

from typing import Optional
from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.data.api_sync import build_master_database, load_master_cache
from app.updater import (
    apply_github_zip_update,
    backup_save_database,
    check_github_release,
    list_save_backups,
    load_update_config,
    save_update_config,
)
from app.version import APP_VERSION

router = APIRouter(prefix="/api", tags=["database"])


class UpdateConfigRequest(BaseModel):
    github_repo: str


class ApplyUpdateRequest(BaseModel):
    download_url: str

_sync_state = {"running": False, "last_error": None}


@router.get("/database/status")
def get_master_db_status() -> dict:
    cache = load_master_cache()
    if not cache:
        return {
            "synced": False,
            "syncing": _sync_state["running"],
            "total_players": 0,
            "total_teams_2v2": 0,
            "region_counts": {},
            "synced_at": None,
            "last_error": _sync_state["last_error"],
        }
    return {
        "synced": True,
        "syncing": _sync_state["running"],
        "total_players": cache.get("total_players", 0),
        "total_teams_2v2": cache.get("total_teams_2v2", 0),
        "region_counts": cache.get("region_counts", {}),
        "synced_at": cache.get("synced_at"),
        "last_error": _sync_state["last_error"],
    }


@router.post("/database/sync-official")
def trigger_official_sync() -> dict:
    if _sync_state["running"]:
        raise HTTPException(status_code=409, detail="Sincronização oficial já está em andamento.")

    def _worker():
        _sync_state["running"] = True
        _sync_state["last_error"] = None
        try:
            asyncio.run(build_master_database())
        except Exception as exc:
            _sync_state["last_error"] = str(exc)
        finally:
            _sync_state["running"] = False

    threading.Thread(target=_worker, daemon=True).start()
    return {"ok": True, "message": "Sincronização oficial (5.000 players + 250 duplas por região) iniciada em segundo plano!"}


@router.get("/updater/status")
def get_updater_status() -> dict:
    cfg = load_update_config()
    return {
        "current_version": APP_VERSION,
        "github_repo": cfg.get("github_repo", ""),
        "configured": bool(cfg.get("github_repo", "")),
        "backups": list_save_backups(),
    }


@router.post("/updater/check")
def check_updates_endpoint(repo: Optional[str] = None) -> dict:
    return check_github_release(repo_override=repo)


@router.post("/updater/config")
def save_updater_config_endpoint(req: UpdateConfigRequest) -> dict:
    try:
        cfg = save_update_config(req.github_repo)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **cfg}


@router.post("/updater/backup")
def create_save_backup_endpoint() -> dict:
    res = backup_save_database(reason="manual")
    if not res:
        raise HTTPException(status_code=404, detail="Nenhum banco de saves encontrado para backup ainda.")
    return {"ok": True, "backup": res, "backups": list_save_backups()}


@router.post("/updater/apply")
def apply_update_endpoint(req: ApplyUpdateRequest) -> dict:
    try:
        return apply_github_zip_update(req.download_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"Falha ao baixar/aplicar atualização: {exc}")
