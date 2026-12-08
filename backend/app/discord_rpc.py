r"""
Native Windows/Unix Discord Rich Presence (Local IPC) for BPC - Esports Manager.
Pure Python standard library (ZERO external dependencies, Python 3.14 safe, PyInstaller safe):
  - Connects directly to Discord Desktop's local IPC pipe (`\\.\pipe\discord-ipc-{0..9}` on Windows).
  - Runs strictly in a lightweight background daemon thread — NEVER blocks FastAPI or UI startup.
  - Fails silently when Discord is closed or not installed, and auto-reconnects if Discord opens later.
  - Strictly NO external links / NO buttons / NO secret keys (only the public Application ID).
  - Automatically discovers uploaded Rich Presence Art Assets (if any) without broken placeholders.
"""

from __future__ import annotations

import json
import os
import sqlite3
import struct
import sys
import threading
import time
import urllib.request
import uuid
from typing import Optional

from app.engine.ranks import format_tagged_name, get_rank_tier_info, is_player_live_valhallan

# Public Discord Application (Client) ID — safe to ship in desktop builds (NOT a secret/token)
DISCORD_CLIENT_ID = "1579982729850785885"

OP_HANDSHAKE = 0
OP_FRAME = 1
OP_CLOSE = 2
OP_PING = 3
OP_PONG = 4


def _clamp_str(val: str, limit: int = 128) -> str:
    s = (val or "").strip()
    if len(s) <= limit:
        return s
    return s[: limit - 1].rstrip() + "…"


class _DiscordIPCConnection:
    """Minimal pure-stdlib Discord local IPC transport (Windows Named Pipe)."""

    def __init__(self, client_id: str) -> None:
        self.client_id = client_id
        self._pipe = None

    @property
    def connected(self) -> bool:
        return self._pipe is not None

    def _write_packet(self, op: int, payload: dict) -> None:
        if self._pipe is None:
            raise OSError("Discord IPC pipe closed")
        raw = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        header = struct.pack("<II", op, len(raw))
        self._pipe.write(header + raw)
        self._pipe.flush()

    def _read_exact(self, n: int) -> bytes:
        if self._pipe is None:
            raise OSError("Discord IPC pipe closed")
        buf = b""
        while len(buf) < n:
            chunk = self._pipe.read(n - len(buf))
            if not chunk:
                raise OSError("Discord IPC EOF")
            buf += chunk
        return buf

    def _read_packet(self) -> tuple[int, dict]:
        hdr = self._read_exact(8)
        op, length = struct.unpack("<II", hdr)
        if length > 262144:
            raise OSError("Discord IPC frame too large")
        body = self._read_exact(length) if length > 0 else b""
        try:
            parsed = json.loads(body.decode("utf-8", errors="replace"))
        except Exception:
            parsed = {}
        return op, parsed

    def connect(self) -> bool:
        self.close()
        if sys.platform != "win32":
            return False
        for idx in range(10):
            pipe_path = rf"\\.\pipe\discord-ipc-{idx}"
            try:
                f = open(pipe_path, "r+b", buffering=0)
            except OSError:
                continue
            self._pipe = f
            try:
                self._write_packet(OP_HANDSHAKE, {"v": 1, "client_id": self.client_id})
                op, resp = self._read_packet()
                if op == OP_FRAME and resp.get("evt") == "READY":
                    return True
                self.close()
            except Exception:
                self.close()
        return False

    def set_activity(self, activity: Optional[dict]) -> bool:
        if not self.connected:
            return False
        frame = {
            "cmd": "SET_ACTIVITY",
            "args": {
                "pid": os.getpid(),
                "activity": activity,
            },
            "nonce": str(uuid.uuid4()),
        }
        try:
            self._write_packet(OP_FRAME, frame)
            op, _resp = self._read_packet()
            if op == OP_CLOSE:
                self.close()
                return False
            return True
        except Exception:
            self.close()
            return False

    def close(self) -> None:
        if self._pipe is not None:
            try:
                self._pipe.close()
            except Exception:
                pass
            self._pipe = None


class DiscordPresenceManager:
    """Thread-safe background manager for Discord Rich Presence."""

    def __init__(self, client_id: str = DISCORD_CLIENT_ID) -> None:
        self.client_id = client_id
        self._conn = _DiscordIPCConnection(client_id)
        self._lock = threading.Lock()
        self._wake = threading.Event()
        self._stop = threading.Event()
        self._thread: Optional[threading.Thread] = None
        self._start_time = int(time.time())
        self._desired_activity: Optional[dict] = None
        self._desired_meta: tuple[Optional[str], Optional[str]] = (None, None)
        self._last_sent_key: Optional[str] = None
        self._available_assets: set[str] = set()
        self._assets_checked = False
        self._enabled = True

    def _discover_art_assets_once(self) -> None:
        if self._assets_checked:
            return
        self._assets_checked = True
        try:
            url = f"https://discord.com/api/v10/oauth2/applications/{self.client_id}/assets"
            req = urllib.request.Request(url, headers={"User-Agent": "BPC-EsportsManager/1.0"})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                items = json.loads(resp.read().decode("utf-8", errors="replace"))
            if isinstance(items, list):
                self._available_assets = {str(x.get("name", "")).strip() for x in items if x.get("name")}
        except Exception:
            self._available_assets = set()

    def _attach_available_assets(
        self,
        activity: dict,
        rank_tier_key: Optional[str] = None,
        small_text: Optional[str] = None,
    ) -> dict:
        if not self._available_assets:
            return activity
        assets: dict[str, str] = {}
        # Prefer 'app_logo', 'logo', 'bpc_logo', or first non-rank asset as large_image
        for pref in ("app_logo", "bpc_logo", "logo", "cover", "icon"):
            if pref in self._available_assets:
                assets["large_image"] = pref
                assets["large_text"] = "BPC - Esports Manager"
                break
        if rank_tier_key:
            rk = rank_tier_key.lower()
            for cand in (f"rank_{rk}", rk):
                if cand in self._available_assets:
                    assets["small_image"] = cand
                    if small_text:
                        assets["small_text"] = _clamp_str(small_text, 64)
                    break
        if assets:
            activity = dict(activity)
            activity["assets"] = assets
        return activity

    def start(self) -> None:
        # Never spin up live Discord IPC inside pytest runs
        if os.environ.get("PYTEST_CURRENT_TEST") or "pytest" in sys.modules:
            self._enabled = False
            return
        with self._lock:
            if self._thread is not None and self._thread.is_alive():
                return
            self._stop.clear()
            self._start_time = int(time.time())
            self._desired_meta = (None, None)
            self._desired_activity = self._make_activity(
                details="No Menu Principal",
                state="Escolhendo carreira",
            )
            self._thread = threading.Thread(target=self._run_loop, name="discord-rpc", daemon=True)
            self._thread.start()

    def stop(self) -> None:
        self._stop.set()
        self._wake.set()
        t = self._thread
        if t is not None and t.is_alive():
            t.join(timeout=1.5)
        try:
            if self._conn.connected:
                self._conn.set_activity(None)
                self._conn.close()
        except Exception:
            pass

    def _make_activity(
        self,
        details: str,
        state: str,
        rank_tier_key: Optional[str] = None,
        small_text: Optional[str] = None,
    ) -> dict:
        act: dict = {
            "details": _clamp_str(details, 128),
            "state": _clamp_str(state, 128),
            "timestamps": {"start": self._start_time},
            "instance": False,
        }
        return self._attach_available_assets(act, rank_tier_key=rank_tier_key, small_text=small_text)

    def update(
        self,
        details: str,
        state: str,
        rank_tier_key: Optional[str] = None,
        small_text: Optional[str] = None,
    ) -> dict:
        act = self._make_activity(details=details, state=state, rank_tier_key=rank_tier_key, small_text=small_text)
        with self._lock:
            self._desired_activity = act
            self._desired_meta = (rank_tier_key, small_text)
        if not self._enabled:
            return {"connected": False, "details": act["details"], "state": act["state"]}
        self._wake.set()
        return {"connected": self._conn.connected, "details": act["details"], "state": act["state"]}

    def set_menu_presence(self) -> dict:
        return self.update(details="No Menu Principal", state="Escolhendo carreira")

    def status(self) -> dict:
        with self._lock:
            cur = dict(self._desired_activity) if self._desired_activity else None
        return {
            "enabled": self._enabled,
            "connected": self._conn.connected,
            "client_id": self.client_id,
            "assets_available": sorted(self._available_assets),
            "activity": cur,
        }

    def _run_loop(self) -> None:
        self._discover_art_assets_once()
        # Re-enrich initial activity if art assets were discovered after startup
        with self._lock:
            if self._desired_activity and "assets" not in self._desired_activity and self._available_assets:
                rk, st = self._desired_meta
                self._desired_activity = self._attach_available_assets(
                    self._desired_activity, rank_tier_key=rk, small_text=st
                )

        next_reconnect = 0.0
        while not self._stop.is_set():
            now = time.monotonic()
            if not self._conn.connected:
                if now >= next_reconnect:
                    if self._conn.connect():
                        self._last_sent_key = None
                    else:
                        next_reconnect = now + 15.0
            if self._conn.connected:
                with self._lock:
                    act = dict(self._desired_activity) if self._desired_activity else None
                key = json.dumps(act, sort_keys=True, ensure_ascii=False) if act else "NONE"
                if key != self._last_sent_key:
                    if self._conn.set_activity(act):
                        self._last_sent_key = key
                    else:
                        next_reconnect = time.monotonic() + 10.0

            self._wake.wait(timeout=5.0)
            self._wake.clear()


def build_career_presence_payload(
    conn: sqlite3.Connection,
    career_id: Optional[int],
    tab: str = "dashboard",
    series_id: Optional[int] = None,
) -> dict:
    """Computes clean PT-BR Discord Rich Presence lines for the user's current screen (ZERO links, ZERO secret leaks)."""
    if not career_id:
        return {
            "details": "No Menu Principal",
            "state": "Escolhendo carreira",
            "rank_tier_key": None,
            "small_text": None,
        }

    career = conn.execute(
        """
        SELECT id, user_player_id, region, bootcamp_region, bootcamp_weeks_remaining,
               season, career_date, md10_1v1_completed
        FROM careers WHERE id = ?
        """,
        (career_id,),
    ).fetchone()
    if not career:
        return {
            "details": "No Menu Principal",
            "state": "Escolhendo carreira",
            "rank_tier_key": None,
            "small_text": None,
        }

    user = conn.execute(
        """
        SELECT p.id, p.name, p.overall, p.elo_1v1, p.wins_1v1, p.main_legend, p.main_legend_level,
               o.name AS org_name, o.tag AS org_tag
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ?
        """,
        (career["user_player_id"],),
    ).fetchone()
    if not user:
        return {
            "details": "No Menu Principal",
            "state": "Escolhendo carreira",
            "rank_tier_key": None,
            "small_text": None,
        }

    active_reg = (
        career["bootcamp_region"]
        if (career["bootcamp_region"] and int(career["bootcamp_weeks_remaining"] or 0) > 0)
        else career["region"]
    )
    tagged = format_tagged_name(user["name"], user["org_name"], user["org_tag"])
    ovr = int(user["overall"] or 65)
    elo = int(user["elo_1v1"] or 1500)
    wins_1v1 = int(user["wins_1v1"] or 0)
    leg = str(user["main_legend"] or "Bödvar")
    lv = int(user["main_legend_level"] or 1)
    if int(career["md10_1v1_completed"] if career["md10_1v1_completed"] is not None else 1) == 0:
        rank_label = "MD10"
        tier_key = "unranked"
    else:
        is_val = is_player_live_valhallan(
            conn,
            int(career["id"]),
            int(user["id"]),
            str(career["region"]),
            elo,
            wins_1v1,
        )
        rinfo = get_rank_tier_info(elo, wins=wins_1v1, is_valhallan_override=is_val)
        rank_label = f"{rinfo.tier_pt} {rinfo.sub_roman}".strip()
        tier_key = rinfo.tier.lower()

    # Active Matchday (Tournament or Ranked)
    if tab == "matchday" and series_id:
        srow = conn.execute(
            """
            SELECT s.mode, s.round_label, s.tournament_id, t.name AS tournament_name
            FROM series s
            LEFT JOIN tournaments t ON t.id = s.tournament_id
            WHERE s.id = ? AND s.career_id = ?
            """,
            (series_id, career_id),
        ).fetchone()
        if srow:
            if srow["tournament_id"] and srow["tournament_name"]:
                details = f"{tagged} • {srow['tournament_name']}"
                state = f"{srow['round_label'] or 'Em Partida'} • {leg} (Nv.{lv})"
            else:
                mode_u = str(srow["mode"] or "1v1").upper()
                details = f"{tagged} • Ranked {mode_u} ({active_reg})"
                state = f"{rank_label} ({elo} ELO) • {leg} (Nv.{lv})"
            return {
                "details": details,
                "state": state,
                "rank_tier_key": tier_key,
                "small_text": f"{rank_label} • {elo} ELO",
            }

    tab_k = (tab or "dashboard").strip().lower()
    if tab_k == "ranked":
        details = f"{tagged} • Fila Ranked ({active_reg})"
        state = f"{rank_label} • {elo} ELO • {ovr} OVR"
    elif tab_k == "tournaments":
        details = f"{tagged} • Campeonatos ({active_reg})"
        state = f"{ovr} OVR • {rank_label} ({elo} ELO)"
    elif tab_k == "org":
        details = f"{tagged} • Gerenciando ORG"
        state = f"{ovr} OVR • {active_reg} • Temp. {career['season']}"
    elif tab_k == "content":
        details = f"{tagged} • Estúdio de Conteúdo"
        state = f"Vídeos & Lives • {ovr} OVR ({active_reg})"
    elif tab_k == "hub":
        details = f"{tagged} • Pro Shop & Skins"
        state = f"{rank_label} • {elo} ELO • {leg} (Nv.{lv})"
    elif tab_k == "duo":
        details = f"{tagged} • Duo 2v2 ({active_reg})"
        state = f"{ovr} OVR • {rank_label} ({elo} ELO)"
    elif tab_k == "trio":
        details = f"{tagged} • Trio 3v3 ({active_reg})"
        state = f"{ovr} OVR • {rank_label} ({elo} ELO)"
    elif tab_k == "rankings":
        details = f"{tagged} • Rankings Globais"
        state = f"{rank_label} • {elo} ELO • {ovr} OVR"
    elif tab_k == "calendar":
        details = f"{tagged} • Calendário (Temp. {career['season']})"
        state = f"{rank_label} • {elo} ELO • {ovr} OVR"
    elif tab_k == "inbox":
        details = f"{tagged} • Caixa de Entrada"
        state = f"{rank_label} • {elo} ELO • {ovr} OVR"
    elif tab_k == "profile":
        details = f"{tagged} • Inspecionando Perfil"
        state = f"{rank_label} • {elo} ELO • {leg} (Nv.{lv})"
    else:
        details = f"{tagged} • {ovr} OVR ({active_reg})"
        state = f"{rank_label} • {elo} ELO • {leg} (Nv.{lv})"

    return {
        "details": details,
        "state": state,
        "rank_tier_key": tier_key,
        "small_text": f"{rank_label} • {elo} ELO",
    }


discord_presence = DiscordPresenceManager(DISCORD_CLIENT_ID)
