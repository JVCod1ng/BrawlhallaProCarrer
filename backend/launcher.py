"""Pro Brawlhalla Career — Standalone Windows Executable Launcher (Alpha)."""

from __future__ import annotations

import os
import socket
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser

# Ensure `app.*` imports resolve both in dev and PyInstaller frozen mode
if getattr(sys, "frozen", False):
    os.chdir(os.path.dirname(sys.executable))
else:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import uvicorn

from app.config import DATA_DIR, DB_PATH, DEFAULT_REPLAYS_DIR, FRONTEND_DIST_DIR
from app.main import app as fastapi_app


def _pick_free_port(preferred: int = 8000, max_tries: int = 25) -> int:
    for p in range(preferred, preferred + max_tries):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    return preferred


def _open_browser_when_ready(url: str, health_url: str) -> None:
    if os.environ.get("BRAWL_NO_BROWSER") == "1":
        return
    deadline = time.time() + 20.0
    while time.time() < deadline:
        try:
            with urllib.request.urlopen(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    break
        except Exception:
            time.sleep(0.25)
    try:
        webbrowser.open(url)
    except Exception:
        pass


def main() -> None:
    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW("Pro Brawlhalla Career — Alpha")
        except Exception:
            pass

    preferred = int(os.environ.get("BRAWL_PORT", "8000"))
    port = _pick_free_port(preferred)
    url = f"http://127.0.0.1:{port}"
    health_url = f"{url}/api/health"

    print("================================================================")
    print("   PRO BRAWLHALLA CAREER — VERSAO ALPHA (VALHALLA MANAGER)")
    print("================================================================")
    print(f"  Jogo aberto em : {url}")
    print(f"  Seus Saves     : {DB_PATH}")
    print(f"  Pasta Replays  : {DEFAULT_REPLAYS_DIR}")
    if not FRONTEND_DIST_DIR.exists():
        print(f"  [AVISO] Frontend nao encontrado em: {FRONTEND_DIST_DIR}")
    print("----------------------------------------------------------------")
    print("  Mantenha esta janela aberta enquanto joga.")
    print("  Para encerrar o jogo com seguranca, feche esta janela (X)")
    print("  ou pressione CTRL + C.")
    print("================================================================")
    print()

    DATA_DIR.mkdir(parents=True, exist_ok=True)
    threading.Thread(
        target=_open_browser_when_ready,
        args=(url, health_url),
        daemon=True,
    ).start()

    uvicorn.run(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        log_level="warning",
        access_log=False,
    )


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nEncerrando Pro Brawlhalla Career... Ate a proxima!")
    except Exception:
        print("\n[ERRO INESPERADO AO INICIAR O PRO BRAWLHALLA CAREER]")
        traceback.print_exc()
        if os.environ.get("BRAWL_NO_BROWSER") != "1":
            input("\nPressione ENTER para fechar esta janela...")
        sys.exit(1)
