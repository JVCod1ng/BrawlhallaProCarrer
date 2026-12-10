"""Save-safe Backup & GitHub Releases Auto-Updater for Pro Brawlhalla Career."""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import time
from typing import Optional
import zipfile

import httpx

from app.config import BASE_DIR, BUNDLE_DIR, DATA_DIR, DB_PATH, IS_FROZEN
from app.version import APP_VERSION, DEFAULT_GITHUB_REPO

BACKUPS_DIR = DATA_DIR / "backups"
UPDATES_DIR = BASE_DIR / "updates"


def _config_file_read() -> Path:
    writable = BASE_DIR / "update_config.json"
    if writable.exists():
        return writable
    bundled = BUNDLE_DIR / "update_config.json"
    if bundled.exists():
        return bundled
    return writable


def load_update_config() -> dict:
    cfg = {"github_repo": DEFAULT_GITHUB_REPO, "auto_check": True}
    path = _config_file_read()
    if path.exists():
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                cfg.update(raw)
        except Exception:
            pass
    env_repo = os.environ.get("BRAWL_GITHUB_REPO", "").strip()
    if env_repo:
        cfg["github_repo"] = env_repo
    return cfg


def save_update_config(github_repo: str) -> dict:
    cleaned = github_repo.strip()
    # Allow pasting full https://github.com/owner/repo URL or owner/repo directly
    m = re.search(r"github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)", cleaned)
    if m:
        cleaned = m.group(1).removesuffix(".git")
    cleaned = cleaned.strip("/")
    if cleaned and "/" not in cleaned:
        raise ValueError("Informe o repositório no formato 'usuario/repositorio' ou cole o link do GitHub.")
    cfg = load_update_config()
    cfg["github_repo"] = cleaned
    out_path = BASE_DIR / "update_config.json"
    out_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return cfg


def _parse_version_tuple(v: str) -> tuple[int, int, int, int]:
    """Parses 'v0.11.0-alpha' or '1.0.0' into a comparable tuple."""
    clean = (v or "").strip().lstrip("vV")
    nums = [int(x) for x in re.findall(r"\d+", clean)[:3]]
    while len(nums) < 3:
        nums.append(0)
    # Stable release > beta > alpha for identical numeric version
    low = clean.lower()
    stage = 0 if "alpha" in low else (1 if "beta" in low else (2 if "rc" in low else 3))
    return (nums[0], nums[1], nums[2], stage)


def is_newer_version(latest: str, current: str = APP_VERSION) -> bool:
    return _parse_version_tuple(latest) > _parse_version_tuple(current)


def backup_save_database(reason: str = "manual", max_keep: int = 8) -> Optional[dict]:
    """Uses SQLite's online backup API (WAL-safe!) to snapshot data/valhalla_career.db into data/backups/."""
    if not DB_PATH.exists():
        return None
    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_reason = re.sub(r"[^A-Za-z0-9_.-]+", "_", reason)[:32]
    dst_path = BACKUPS_DIR / f"valhalla_career_{ts}_{safe_reason}.db"

    src_conn = sqlite3.connect(str(DB_PATH), timeout=15.0)
    dst_conn = sqlite3.connect(str(dst_path))
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    # Prune old backups beyond max_keep
    existing = sorted(BACKUPS_DIR.glob("valhalla_career_*.db"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in existing[max_keep:]:
        try:
            old.unlink()
        except Exception:
            pass

    return {
        "filename": dst_path.name,
        "path": str(dst_path),
        "size_mb": round(dst_path.stat().st_size / (1024 * 1024), 2),
        "created_at": datetime.now().isoformat(timespec="seconds"),
    }


def list_save_backups() -> list[dict]:
    if not BACKUPS_DIR.exists():
        return []
    out = []
    for p in sorted(BACKUPS_DIR.glob("valhalla_career_*.db"), key=lambda x: x.stat().st_mtime, reverse=True)[:10]:
        out.append(
            {
                "filename": p.name,
                "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
                "modified_at": datetime.fromtimestamp(p.stat().st_mtime).isoformat(timespec="seconds"),
            }
        )
    return out


def check_github_release(repo_override: Optional[str] = None) -> dict:
    cfg = load_update_config()
    repo = (repo_override if repo_override is not None else cfg.get("github_repo", "")).strip()
    base_res = {
        "current_version": APP_VERSION,
        "is_frozen_exe": IS_FROZEN,
        "github_repo": repo,
        "configured": bool(repo),
        "update_available": False,
        "latest_version": APP_VERSION,
        "release_name": None,
        "release_notes": "",
        "release_url": f"https://github.com/{repo}/releases" if repo else None,
        "download_url": None,
        "asset_name": None,
        "asset_size_mb": None,
        "backups": list_save_backups(),
        "save_path": str(DB_PATH),
    }
    if not repo:
        base_res["message"] = (
            "Configure o repositório GitHub (ex: usuario/ProBrawlhallaCareer) para verificar novas versões automaticamente. "
            "Seus saves ficam sempre protegidos na pasta data/!"
        )
        return base_res

    api_url = f"https://api.github.com/repos/{repo}/releases/latest"
    try:
        r = httpx.get(
            api_url,
            headers={"Accept": "application/vnd.github+json", "User-Agent": f"ProBrawlhallaCareer/{APP_VERSION}"},
            timeout=10.0,
            follow_redirects=True,
        )
        if r.status_code == 404:
            # Try listing all releases (including prereleases/alphas!) when /latest returns 404
            r2 = httpx.get(
                f"https://api.github.com/repos/{repo}/releases?per_page=5",
                headers={"Accept": "application/vnd.github+json", "User-Agent": f"ProBrawlhallaCareer/{APP_VERSION}"},
                timeout=10.0,
                follow_redirects=True,
            )
            if r2.status_code != 200 or not r2.json():
                base_res["message"] = f"Nenhuma Release encontrada em github.com/{repo} ainda."
                return base_res
            rel = r2.json()[0]
        elif r.status_code != 200:
            base_res["message"] = f"GitHub respondeu HTTP {r.status_code} ao buscar atualizações."
            return base_res
        else:
            rel = r.json()
    except Exception as exc:
        base_res["message"] = f"Sem conexão com o GitHub no momento ({exc})."
        return base_res

    tag = str(rel.get("tag_name") or APP_VERSION)
    assets = rel.get("assets") or []
    zip_asset = next((a for a in assets if str(a.get("name", "")).lower().endswith(".zip")), None)

    newer = is_newer_version(tag, APP_VERSION)
    base_res.update(
        {
            "update_available": newer,
            "latest_version": tag.lstrip("vV"),
            "release_name": rel.get("name") or tag,
            "release_notes": (rel.get("body") or "")[:1200],
            "release_url": rel.get("html_url") or base_res["release_url"],
            "download_url": zip_asset.get("browser_download_url") if zip_asset else None,
            "asset_name": zip_asset.get("name") if zip_asset else None,
            "asset_size_mb": round((zip_asset.get("size") or 0) / (1024 * 1024), 2) if zip_asset else None,
            "message": (
                f"Nova versão disponível: {tag}! Clique em Atualizar para baixar mantendo 100% dos seus saves."
                if newer
                else f"Você já está na versão mais recente ({APP_VERSION})!"
            ),
        }
    )
    return base_res


def apply_github_zip_update(download_url: str) -> dict:
    """
    Save-safe in-place updater for the standalone Windows .exe release:
      1. Creates an automatic WAL-safe backup of data/valhalla_career.db into data/backups/
      2. Downloads & verifies the release .zip from GitHub into updates/
      3. Launches updates/apply_update.bat which waits for the .exe to exit, replaces ONLY
         ProBrawlhallaCareer.exe, _internal/ and LEIA-ME.txt (NEVER touching data/!), and relaunches!
    """
    if not download_url or not download_url.startswith("https://"):
        raise ValueError("URL de download inválida para atualização.")
    if not IS_FROZEN:
        raise ValueError(
            "A atualização automática em 1 clique é exclusiva da versão .exe compilada. "
            "No modo desenvolvimento, use 'git pull' ou extraia a nova versão mantendo sua pasta data/!"
        )

    backup_info = backup_save_database(reason=f"pre_update_{APP_VERSION}")
    UPDATES_DIR.mkdir(parents=True, exist_ok=True)
    zip_file = UPDATES_DIR / "pending_update.zip"
    extract_dir = UPDATES_DIR / "staged"

    with httpx.stream(
        "GET",
        download_url,
        headers={"User-Agent": f"ProBrawlhallaCareer/{APP_VERSION}"},
        timeout=httpx.Timeout(connect=25.0, read=180.0, write=30.0, pool=30.0),
        follow_redirects=True,
    ) as resp:
        resp.raise_for_status()
        with zip_file.open("wb") as f:
            for chunk in resp.iter_bytes(chunk_size=65536):
                f.write(chunk)

    # Verify ZIP integrity & stage extraction (strictly deleting any empty data/ inside zip so saves are untouched!)
    if extract_dir.exists():
        import shutil
        shutil.rmtree(extract_dir, ignore_errors=True)
    with zipfile.ZipFile(zip_file, "r") as zf:
        zf.extractall(extract_dir)

    # Locate the folder containing ProBrawlhallaCareer.exe inside the extracted archive
    exe_matches = list(extract_dir.rglob("ProBrawlhallaCareer.exe"))
    if not exe_matches:
        raise ValueError("O arquivo .zip baixado não contém ProBrawlhallaCareer.exe válido.")
    staged_root = exe_matches[0].parent

    # Strip any data/ directory from staged update so robocopy/xcopy NEVER overwrites user saves!
    staged_data = staged_root / "data"
    if staged_data.exists():
        import shutil
        shutil.rmtree(staged_data, ignore_errors=True)

    pid = os.getpid()
    bat_path = UPDATES_DIR / "apply_update.bat"
    # Use UTF-8 codepage (chcp 65001) so accented folders (e.g. 'Área de Trabalho') NEVER break,
    # wait 2s after PID exits so Edge WebView2 releases DLL locks, and use robocopy with retries!
    bat_content = f"""@echo off
chcp 65001 >nul
title Atualizando Pro Brawlhalla Career...
echo Aguardando encerramento seguro do jogo (PID {pid})...
:waitloop
tasklist /FI "PID eq {pid}" 2>nul | find "{pid}" >nul
if not errorlevel 1 (
    timeout /t 1 /nobreak >nul
    goto waitloop
)
timeout /t 2 /nobreak >nul
echo Aplicando nova versao (sua pasta data\\ de saves e mantida intacta!)...
if exist "{staged_root}\\_internal" (
    robocopy "{staged_root}\\_internal" "{BASE_DIR}\\_internal" /MIR /R:10 /W:1 /NFL /NDL /NJH /NJS /NC /NS /NP >nul
)
robocopy "{staged_root}" "{BASE_DIR}" /E /R:10 /W:1 /XD data _internal /NFL /NDL /NJH /NJS /NC /NS /NP >nul
if errorlevel 8 (
    xcopy /E /Y /I "{staged_root}\\*" "{BASE_DIR}\\" >nul
)
rmdir /S /Q "{extract_dir}" >nul 2>&1
del /F /Q "{zip_file}" >nul 2>&1
echo Atualizacao concluida! Reiniciando Pro Brawlhalla Career...
start "" "{BASE_DIR}\\ProBrawlhallaCareer.exe"
exit
"""
    bat_path.write_text(bat_content, encoding="utf-8")

    def _launch_and_exit() -> None:
        # Give WebView2 plenty of time to receive and render the JSON response before terminating
        time.sleep(2.5)
        subprocess.Popen(
            ["cmd", "/c", str(bat_path)],
            cwd=str(BASE_DIR),
            creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
        )
        os._exit(0)

    threading.Thread(target=_launch_and_exit, daemon=True).start()
    return {
        "ok": True,
        "backup": backup_info,
        "message": "Backup do save criado e atualização baixada! O jogo vai reiniciar automaticamente em 3 segundos na nova versão.",
    }
