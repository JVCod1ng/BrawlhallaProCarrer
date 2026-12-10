"""
Background watcher for the user's BrawlhallaReplays folder.
Pushes real-time parsed .replay events to connected SSE clients.
"""

import asyncio
from collections import deque
from datetime import datetime
from pathlib import Path
import threading
import time
from typing import Optional

from watchdog.events import FileSystemEventHandler
from watchdog.observers import Observer

from app.config import DEFAULT_REPLAYS_DIR
from app.replay.parser import parse_replay_file


class _ReplayHandler(FileSystemEventHandler):
    def __init__(self, manager: "ReplayWatcherManager") -> None:
        self.manager = manager

    def on_created(self, event) -> None:
        if not event.is_directory and str(event.src_path).lower().endswith(".replay"):
            self.manager.handle_replay_path(Path(event.src_path))

    def on_modified(self, event) -> None:
        if not event.is_directory and str(event.src_path).lower().endswith(".replay"):
            self.manager.handle_replay_path(Path(event.src_path))


class ReplayWatcherManager:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._observer: Optional[Observer] = None
        self._watch_dir: Path = DEFAULT_REPLAYS_DIR
        self._recent_events: deque[dict] = deque(maxlen=25)
        self._seen_mtime: dict[str, float] = {}
        self._subscribers: set[tuple[asyncio.AbstractEventLoop, asyncio.Queue]] = set()
        self._running = False

    @property
    def watch_dir(self) -> Path:
        return self._watch_dir

    def status(self) -> dict:
        exists = self._watch_dir.exists() and self._watch_dir.is_dir()
        replay_count = len(list(self._watch_dir.glob("*.replay"))) if exists else 0
        return {
            "watching": self._running and exists,
            "replays_dir": str(self._watch_dir),
            "directory_exists": exists,
            "replay_files_count": replay_count,
            "recent_detections": list(self._recent_events),
        }

    def start(self, directory: Optional[Path] = None) -> dict:
        with self._lock:
            if directory is not None:
                self._watch_dir = Path(directory)
            self._stop_locked()
            if not self._watch_dir.exists() or not self._watch_dir.is_dir():
                self._running = False
                return self.status()

            try:
                observer = Observer()
                observer.schedule(_ReplayHandler(self), str(self._watch_dir), recursive=False)
                observer.daemon = True
                observer.start()
                self._observer = observer
                self._running = True
            except Exception:
                self._observer = None
                self._running = False
            return self.status()

    def stop(self) -> None:
        with self._lock:
            self._stop_locked()

    def _stop_locked(self) -> None:
        if self._observer is not None:
            try:
                self._observer.stop()
                self._observer.join(timeout=2.0)
            except Exception:
                pass
            self._observer = None
        self._running = False

    def handle_replay_path(self, path: Path) -> Optional[dict]:
        """Debounces, parses, records, and broadcasts a newly saved .replay file."""
        # Wait briefly for Brawlhalla to flush the replay file to disk
        time.sleep(0.35)
        if not path.exists():
            return None
        try:
            mtime = path.stat().st_mtime
        except OSError:
            return None

        key = str(path.resolve())
        with self._lock:
            prev = self._seen_mtime.get(key)
            if prev is not None and abs(mtime - prev) < 0.8:
                return None
            self._seen_mtime[key] = mtime

        parsed = parse_replay_file(path)
        event_payload = {
            "detected_at": datetime.now().isoformat(timespec="seconds"),
            "full_path": str(path),
            "replay": parsed.to_dict(),
        }
        with self._lock:
            self._recent_events.appendleft(event_payload)
            subs = list(self._subscribers)

        for loop, queue in subs:
            try:
                loop.call_soon_threadsafe(queue.put_nowait, event_payload)
            except Exception:
                pass
        return event_payload

    def list_recent_files(self, limit: int = 12) -> list[dict]:
        if not self._watch_dir.exists() or not self._watch_dir.is_dir():
            return []
        files = sorted(
            self._watch_dir.glob("*.replay"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )[:limit]
        out = []
        for f in files:
            st = f.stat()
            out.append(
                {
                    "filename": f.name,
                    "full_path": str(f),
                    "size_bytes": st.st_size,
                    "modified_at": datetime.fromtimestamp(st.st_mtime).isoformat(timespec="seconds"),
                }
            )
        return out

    def subscribe(self) -> tuple[asyncio.AbstractEventLoop, asyncio.Queue]:
        loop = asyncio.get_running_loop()
        q: asyncio.Queue = asyncio.Queue(maxsize=32)
        with self._lock:
            self._subscribers.add((loop, q))
        return loop, q

    def unsubscribe(self, sub: tuple[asyncio.AbstractEventLoop, asyncio.Queue]) -> None:
        with self._lock:
            self._subscribers.discard(sub)


watcher_manager = ReplayWatcherManager()
