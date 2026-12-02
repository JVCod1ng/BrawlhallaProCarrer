"""Live Replay Folder Watcher (SSE) and Native .replay Binary Parser API (OCR/Prints removed)."""

import asyncio
import json
from pathlib import Path

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from app.replay.parser import parse_replay_bytes, parse_replay_file
from app.replay.watcher import watcher_manager

router = APIRouter(prefix="/api/replays", tags=["replays"])


class WatchDirRequest(BaseModel):
    replays_dir: str


class ParsePathRequest(BaseModel):
    full_path: str


@router.get("/status")
def replay_watcher_status() -> dict:
    return {
        **watcher_manager.status(),
        "recent_files": watcher_manager.list_recent_files(15),
    }


@router.post("/watch")
def set_watch_directory(req: WatchDirRequest) -> dict:
    status = watcher_manager.start(Path(req.replays_dir.strip()))
    return {**status, "recent_files": watcher_manager.list_recent_files(15)}


@router.post("/parse-path")
def parse_replay_from_path(req: ParsePathRequest) -> dict:
    p = Path(req.full_path)
    if not p.exists() or not p.is_file():
        raise HTTPException(status_code=404, detail="Arquivo .replay não encontrado")
    parsed = parse_replay_file(p)
    return {"ok": True, "replay": parsed.to_dict()}


@router.post("/parse-upload")
async def parse_replay_upload(file: UploadFile = File(...)) -> dict:
    raw = await file.read()
    parsed = parse_replay_bytes(raw, filename=file.filename or "uploaded.replay")
    return {"ok": True, "replay": parsed.to_dict()}


@router.get("/stream")
async def stream_replays():
    """Server-Sent Events stream delivering newly detected .replay files in real time."""
    sub = watcher_manager.subscribe()
    _loop, queue = sub

    async def event_gen():
        try:
            init_payload = json.dumps(watcher_manager.status())
            yield f"event: status\ndata: {init_payload}\n\n"
            while True:
                try:
                    evt = await asyncio.wait_for(queue.get(), timeout=15.0)
                    yield f"event: replay_detected\ndata: {json.dumps(evt)}\n\n"
                except asyncio.TimeoutError:
                    yield ": keep-alive\n\n"
        finally:
            watcher_manager.unsubscribe(sub)

    return StreamingResponse(
        event_gen(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive"},
    )
