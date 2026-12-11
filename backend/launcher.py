"""Pro Brawlhalla Career — Native Desktop Window Launcher (PyWebView + Edge WebView2)."""

from __future__ import annotations

import ctypes
from datetime import datetime
import html as html_lib
import os
from pathlib import Path
import socket
import sys
import threading
import time
import traceback
from typing import Optional
import urllib.request
import webbrowser

# Ensure `app.*` imports resolve both in dev and PyInstaller frozen mode
if getattr(sys, "frozen", False):
    os.chdir(os.path.dirname(sys.executable))
else:
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.config import BUNDLE_DIR, DATA_DIR, DB_PATH, DEFAULT_REPLAYS_DIR, FRONTEND_DIST_DIR, IS_FROZEN
from app.version import APP_VERSION

LOG_PATH = DATA_DIR / "app.log"
APP_TITLE = "BPC - Esports Manager"
APP_USER_MODEL_ID = "ProBrawlhallaCareer.ValhallaEsportsManager.Desktop"


def _setup_safe_logging() -> None:
    """
    Redirects stdout/stderr to data/app.log whenever running windowless (pythonw.exe / PyInstaller --windowed),
    preventing `NoneType has no attribute isatty` crashes and capturing diagnostics cleanly.
    """
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    try:
        if LOG_PATH.exists() and LOG_PATH.stat().st_size > 2 * 1024 * 1024:
            backup_log = DATA_DIR / "app.log.old"
            if backup_log.exists():
                backup_log.unlink(missing_ok=True)
            LOG_PATH.rename(backup_log)
    except Exception:
        pass

    if sys.stdout is None or sys.stderr is None:
        log_fp = open(LOG_PATH, "a", encoding="utf-8", buffering=1)
        if sys.stdout is None:
            sys.stdout = log_fp
        if sys.stderr is None:
            sys.stderr = log_fp


def _log(msg: str) -> None:
    ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{ts}] {msg}"
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        with open(LOG_PATH, "a", encoding="utf-8") as fp:
            fp.write(line + "\n")
    except Exception:
        pass
    try:
        if sys.stdout is not None and not getattr(sys.stdout, "closed", False):
            # Avoid duplicate writes when stdout IS already pointing to LOG_PATH
            if getattr(sys.stdout, "name", "") != str(LOG_PATH):
                print(line, flush=True)
    except Exception:
        pass


def _show_native_error(title: str, message: str) -> None:
    if sys.platform == "win32":
        try:
            MB_OK = 0x0
            MB_ICONERROR = 0x10
            ctypes.windll.user32.MessageBoxW(0, message, title, MB_OK | MB_ICONERROR)
            return
        except Exception:
            pass
    _log(f"[ERROR] {title}: {message}")


def _resolve_icon_path() -> Optional[Path]:
    candidates = [
        BUNDLE_DIR / "app" / "assets" / "app_icon.ico",
        Path(__file__).resolve().parent / "app" / "assets" / "app_icon.ico",
    ]
    for c in candidates:
        if c.exists():
            return c
    return None


def _set_windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(APP_USER_MODEL_ID)
    except Exception:
        pass


def _apply_windows_dark_titlebar(hwnd: int) -> None:
    """Applies immersive dark titlebar + matching deep-navy caption color (#0b1624) on Windows 10/11."""
    if sys.platform != "win32" or not hwnd:
        return
    try:
        dwmapi = ctypes.windll.dwmapi
        val_dark = ctypes.c_int(1)
        # DWMWA_USE_IMMERSIVE_DARK_MODE (20 on Win10 2004+ / Win11, fallback 19 on older Win10)
        res = dwmapi.DwmSetWindowAttribute(hwnd, 20, ctypes.byref(val_dark), ctypes.sizeof(val_dark))
        if res != 0:
            dwmapi.DwmSetWindowAttribute(hwnd, 19, ctypes.byref(val_dark), ctypes.sizeof(val_dark))
        # DWMWA_CAPTION_COLOR (35 on Win11): COLORREF is 0x00BBGGRR -> #0b1624 => 0x0024160B
        caption_bgr = ctypes.c_int(0x0024160B)
        dwmapi.DwmSetWindowAttribute(hwnd, 35, ctypes.byref(caption_bgr), ctypes.sizeof(caption_bgr))
        # DWMWA_TEXT_COLOR (36 on Win11): warm gold-white #f1f5f9 => 0x00F9F5F1
        text_bgr = ctypes.c_int(0x00F9F5F1)
        dwmapi.DwmSetWindowAttribute(hwnd, 36, ctypes.byref(text_bgr), ctypes.sizeof(text_bgr))
    except Exception:
        pass


def _find_window_hwnd_by_title(title: str) -> int:
    if sys.platform != "win32":
        return 0
    try:
        return int(ctypes.windll.user32.FindWindowW(None, title) or 0)
    except Exception:
        return 0


def _pick_free_port(preferred: int = 8000, max_tries: int = 40) -> int:
    for p in range(preferred, preferred + max_tries):
        # 1) Probe if ANY server is already accepting connections on 127.0.0.1:p
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as probe:
            probe.settimeout(0.15)
            if probe.connect_ex(("127.0.0.1", p)) == 0:
                continue
        # 2) Verify exclusive bind (NEVER use SO_REUSEADDR on Windows — it allows dual-bind collisions!)
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            if sys.platform == "win32" and hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                try:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                except OSError:
                    pass
            try:
                s.bind(("127.0.0.1", p))
                return p
            except OSError:
                continue
    return preferred


def _open_external_url(url: str) -> bool:
    cleaned = (url or "").strip()
    if not cleaned:
        return False
    low = cleaned.lower()
    if not (low.startswith("steam://") or low.startswith("https://") or low.startswith("http://")):
        return False
    try:
        if sys.platform == "win32":
            os.startfile(cleaned)  # type: ignore[attr-defined]
        else:
            webbrowser.open(cleaned)
        return True
    except Exception:
        try:
            webbrowser.open(cleaned)
            return True
        except Exception:
            return False


SPLASH_HTML = f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width,initial-scale=1" />
<title>{html_lib.escape(APP_TITLE)}</title>
<style>
  * {{ box-sizing: border-box; margin: 0; padding: 0; }}
  html, body {{
    height: 100%; width: 100%; overflow: hidden;
    background: radial-gradient(circle at 50% 35%, #16324d 0%, #0b1624 60%, #070e18 100%);
    color: #e6f1fa;
    font-family: 'Segoe UI', system-ui, -apple-system, sans-serif;
    display: flex; align-items: center; justify-content: center;
    user-select: none;
  }}
  .card {{
    text-align: center;
    padding: 36px 44px;
    border-radius: 18px;
    border: 2px solid #2b4e6e;
    background: rgba(12, 24, 38, 0.88);
    box-shadow: 0 24px 64px rgba(0,0,0,0.6), 0 0 40px rgba(56,182,255,0.12);
    max-width: 520px; width: 92%;
  }}
  .badge {{
    display: inline-block;
    padding: 4px 12px;
    border-radius: 999px;
    border: 1px solid rgba(255,215,0,0.5);
    background: rgba(59, 44, 6, 0.7);
    color: #ffd700;
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 1.4px;
    text-transform: uppercase;
    margin-bottom: 14px;
  }}
  h1 {{
    font-size: 26px;
    font-weight: 900;
    letter-spacing: 1px;
    text-transform: uppercase;
    color: #ffd700;
    text-shadow: 0 2px 10px rgba(0,0,0,0.65);
    margin-bottom: 6px;
  }}
  .sub {{
    font-size: 13px;
    color: #8fb4d4;
    margin-bottom: 26px;
  }}
  .spinner {{
    width: 44px; height: 44px;
    margin: 0 auto 18px auto;
    border-radius: 50%;
    border: 4px solid rgba(56,182,255,0.2);
    border-top-color: #ffd700;
    border-right-color: #38b6ff;
    animation: spin 0.85s linear infinite;
  }}
  @keyframes spin {{ to {{ transform: rotate(360deg); }} }}
  .status {{
    font-size: 12px;
    color: #cfe4f5;
    letter-spacing: 0.3px;
  }}
  .hint {{
    margin-top: 20px;
    font-size: 11px;
    color: #6b89a6;
  }}
  .err {{
    margin-top: 16px;
    padding: 12px 14px;
    border-radius: 10px;
    border: 1px solid #ef4444;
    background: rgba(69, 10, 10, 0.7);
    color: #fecaca;
    font-size: 12px;
    text-align: left;
    white-space: pre-wrap;
    word-break: break-word;
    user-select: text;
    display: none;
  }}
</style>
</head>
<body>
  <div class="card">
    <div class="badge">v{html_lib.escape(APP_VERSION)}</div>
    <h1>BPC - Esports Manager</h1>
    <div class="sub">Preparando servidor local, banco de saves e leitor de replays...</div>
    <div id="spinner" class="spinner"></div>
    <div id="status" class="status">Inicializando circuito competitivo...</div>
    <div id="err" class="err"></div>
    <div class="hint">Dica: pressione <strong>F11</strong> a qualquer momento para alternar Tela Cheia</div>
  </div>
</body>
</html>
"""

DESKTOP_CLIENT_HOOK_JS = """
(function() {
  if (window.__pbcDesktopHooked) return;
  window.__pbcDesktopHooked = true;

  // F11 or Alt+Enter toggles native desktop Fullscreen cleanly
  window.addEventListener('keydown', function(ev) {
    if (ev.key === 'F11' || (ev.altKey && ev.key === 'Enter')) {
      ev.preventDefault();
      if (window.pywebview && window.pywebview.api && window.pywebview.api.toggle_fullscreen) {
        window.pywebview.api.toggle_fullscreen();
      }
    }
  });

  // Route steam:// protocol links & external target="_blank" URLs cleanly to Windows OS handler
  document.addEventListener('click', function(ev) {
    var a = ev.target && ev.target.closest ? ev.target.closest('a[href]') : null;
    if (!a) return;
    var href = a.getAttribute('href') || '';
    var isSteam = href.toLowerCase().indexOf('steam://') === 0;
    var isExternalHttp = (href.toLowerCase().indexOf('https://') === 0 || href.toLowerCase().indexOf('http://') === 0)
      && href.indexOf('127.0.0.1') === -1 && href.indexOf('localhost') === -1;
    if ((isSteam || isExternalHttp) && window.pywebview && window.pywebview.api && window.pywebview.api.open_external) {
      ev.preventDefault();
      window.pywebview.api.open_external(href);
    }
  }, true);
})();
"""


class DesktopBridge:
    """JS <-> Python bridge exposed inside the native desktop window."""

    def __init__(self, window_ref: list) -> None:
        self._window_ref = window_ref

    def toggle_fullscreen(self) -> bool:
        win = self._window_ref[0] if self._window_ref else None
        if win is not None:
            try:
                win.toggle_fullscreen()
                return True
            except Exception:
                return False
        return False

    def open_external(self, url: str) -> bool:
        return _open_external_url(url)

    def get_app_info(self) -> dict:
        return {
            "version": APP_VERSION,
            "desktop_mode": True,
            "is_frozen": IS_FROZEN,
        }


def _wait_for_health(health_url: str, server_error: list, timeout_s: float = 35.0) -> tuple[bool, Optional[str]]:
    # Bypass any system HTTP proxy / VPN when checking localhost 127.0.0.1!
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        if server_error[0] is not None:
            return False, str(server_error[0])
        try:
            with opener.open(health_url, timeout=1.5) as resp:
                if resp.status == 200:
                    return True, None
        except Exception:
            pass
        time.sleep(0.15)
    return False, "Tempo esgotado ao aguardar o servidor interno iniciar. Verifique data/app.log."


def _run_browser_fallback(url: str, health_url: str, port: int, headless: bool) -> None:
    import uvicorn
    from app.main import app as fastapi_app

    if sys.platform == "win32":
        try:
            ctypes.windll.kernel32.SetConsoleTitleW(APP_TITLE)
        except Exception:
            pass

    _log(f"Iniciando em modo {'headless' if headless else 'navegador'} em {url}")
    if not headless:
        def _open_later() -> None:
            ok, _ = _wait_for_health(health_url, [None], timeout_s=25.0)
            if ok:
                webbrowser.open(url)
        threading.Thread(target=_open_later, daemon=True).start()

    uvicorn.run(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        http="h11",
        timeout_keep_alive=65,
        log_level="warning",
        access_log=False,
        log_config=None if sys.stdout is None else uvicorn.config.LOGGING_CONFIG,
    )


def _run_desktop_window(url: str, health_url: str, port: int) -> None:
    import uvicorn
    from app.main import app as fastapi_app

    _set_windows_app_id()
    icon_path = _resolve_icon_path()

    server_error: list[Optional[str]] = [None]
    uv_config = uvicorn.Config(
        fastapi_app,
        host="127.0.0.1",
        port=port,
        http="h11",
        timeout_keep_alive=65,
        log_level="warning",
        access_log=False,
        log_config=None,
    )
    server = uvicorn.Server(uv_config)
    # Disable uvicorn's own signal handlers since it runs on a worker thread (PyWebView owns the main GUI thread)
    server.install_signal_handlers = lambda: None  # type: ignore[method-assign]

    def _serve_backend() -> None:
        try:
            server.run()
        except BaseException as exc:
            server_error[0] = f"{type(exc).__name__}: {exc}"
            _log(f"[BACKEND CRASH]\n{traceback.format_exc()}")

    server_thread = threading.Thread(target=_serve_backend, name="uvicorn-backend", daemon=True)
    server_thread.start()

    try:
        _open_native_window(url, health_url, port, server_error, icon_path)
    except Exception as exc:
        tb = traceback.format_exc()
        _log(
            f"[AVISO] Falha ao abrir janela nativa PyWebView ({exc}) — abrindo no navegador "
            f"usando o MESMO servidor local ja iniciado.\n{tb}"
        )
        if _is_windows_download_block(tb):
            threading.Thread(target=_show_unblock_help, daemon=True).start()
        ok, err_msg = _wait_for_health(health_url, server_error, timeout_s=35.0)
        if ok:
            webbrowser.open(url)
        else:
            _show_native_error("Erro ao iniciar Pro Brawlhalla Career", f"{err_msg}\n\nLog: {LOG_PATH}")
            return
        # Keep the already-running backend alive while the game is used in the browser
        while server_thread.is_alive():
            server_thread.join(1.0)
        return

    # Window closed -> shut down Uvicorn & SQLite/Watchdog gracefully!
    _log("Janela encerrada pelo usuario — finalizando servidor local com seguranca...")
    server.should_exit = True
    server_thread.join(timeout=2.5)
    _log("Pro Brawlhalla Career encerrado com seguranca.")


def _is_windows_download_block(tb_text: str) -> bool:
    low = (tb_text or "").lower()
    return "python.runtime" in low or "clr_loader" in low or "import clr" in low


def _show_unblock_help() -> None:
    _show_native_error(
        "Pro Brawlhalla Career — janela dedicada bloqueada pelo Windows",
        "O Windows bloqueou alguns arquivos do jogo porque eles vieram da internet.\n"
        "Por isso a janela dedicada nao abriu e o jogo foi aberto no navegador.\n\n"
        "Para corrigir (so precisa fazer uma vez):\n"
        "1. Feche o jogo.\n"
        "2. Clique com o botao direito no arquivo .zip baixado -> Propriedades.\n"
        "3. Marque 'Desbloquear' e clique em OK.\n"
        "4. Extraia o .zip novamente.\n\n"
        "Seus saves ficam na pasta data\\ — basta copia-la para a nova pasta.",
    )


def _open_native_window(
    url: str, health_url: str, port: int, server_error: list, icon_path: Optional[Path]
) -> None:
    import webview

    window_ref: list = [None]
    bridge = DesktopBridge(window_ref)

    webview.settings["OPEN_EXTERNAL_LINKS_IN_BROWSER"] = True
    webview.settings["ALLOW_DOWNLOADS"] = True

    window = webview.create_window(
        title=APP_TITLE,
        html=SPLASH_HTML,
        js_api=bridge,
        width=1420,
        height=880,
        min_size=(1060, 680),
        resizable=True,
        background_color="#0b1520",
        text_select=True,
    )
    window_ref[0] = window

    def _on_shown() -> None:
        def _style_later() -> None:
            for _ in range(15):
                hwnd = _find_window_hwnd_by_title(APP_TITLE)
                if hwnd:
                    _apply_windows_dark_titlebar(hwnd)
                    break
                time.sleep(0.08)
        threading.Thread(target=_style_later, daemon=True).start()

    def _on_loaded() -> None:
        try:
            current = window.get_current_url() or ""
            if current.startswith(f"http://127.0.0.1:{port}"):
                window.evaluate_js(DESKTOP_CLIENT_HOOK_JS)
        except Exception:
            pass

    window.events.shown += _on_shown
    window.events.loaded += _on_loaded

    def _boot_into_app() -> None:
        ok, err_msg = _wait_for_health(health_url, server_error, timeout_s=35.0)
        if ok:
            _log(f"Servidor pronto em {url} — carregando interface dedicada.")
            window.load_url(url)
            # Optional auto-close hook for automated smoke verification only!
            smoke_sec = os.environ.get("BRAWL_SMOKE_EXIT_SECONDS", "").strip()
            if smoke_sec:
                try:
                    delay = max(1.0, float(smoke_sec))
                    time.sleep(delay)
                    _log(f"Smoke test concluido ({delay}s) — fechando janela limpa.")
                    window.destroy()
                except Exception:
                    pass
        else:
            safe_err = (err_msg or "Erro desconhecido").replace("\\", "\\\\").replace("'", "\\'").replace("\n", "\\n")
            safe_log = str(LOG_PATH).replace("\\", "\\\\").replace("'", "\\'")
            _log(f"Falha ao iniciar servidor: {err_msg}")
            try:
                window.evaluate_js(
                    f"document.getElementById('spinner').style.display='none';"
                    f"document.getElementById('status').innerText='Erro ao iniciar o servidor local:';"
                    f"var e=document.getElementById('err');e.style.display='block';"
                    f"e.innerText='{safe_err}\\n\\nDetalhes completos em: {safe_log}';"
                )
            except Exception:
                _show_native_error("Erro ao iniciar Pro Brawlhalla Career", f"{err_msg}\n\nLog: {LOG_PATH}")

    storage_dir = DATA_DIR / "webview_cache"
    storage_dir.mkdir(parents=True, exist_ok=True)

    _log(f"Abrindo janela nativa dedicada (PyWebView Edge WebView2) em {url} | Saves: {DB_PATH}")
    webview.start(
        func=_boot_into_app,
        gui="edgechromium" if sys.platform == "win32" else None,
        private_mode=False,
        storage_path=str(storage_dir),
        icon=str(icon_path) if icon_path else None,
        debug=os.environ.get("BRAWL_DEBUG") == "1",
    )


def main() -> None:
    _setup_safe_logging()
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    args = set(sys.argv[1:])
    headless = os.environ.get("BRAWL_NO_BROWSER") == "1" or "--headless" in args
    force_browser = os.environ.get("BRAWL_MODE", "").lower() == "browser" or "--browser" in args

    preferred = int(os.environ.get("BRAWL_PORT", "8000"))
    port = _pick_free_port(preferred)
    url = f"http://127.0.0.1:{port}"
    health_url = f"{url}/api/health"

    if not FRONTEND_DIST_DIR.exists():
        _log(f"[AVISO] Frontend compilado nao encontrado em: {FRONTEND_DIST_DIR}")

    if headless or force_browser:
        _run_browser_fallback(url, health_url, port, headless=headless)
        return

    try:
        _run_desktop_window(url, health_url, port)
    except Exception as exc:
        _log(f"[AVISO] Falha ao abrir janela nativa PyWebView ({exc}) — usando fallback no navegador.\n{traceback.format_exc()}")
        _run_browser_fallback(url, health_url, port, headless=False)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        _log("Encerrado via KeyboardInterrupt.")
    except Exception:
        tb = traceback.format_exc()
        _log(f"[ERRO FATAL]\n{tb}")
        _show_native_error(
            "Erro ao iniciar Pro Brawlhalla Career",
            f"Ocorreu um erro inesperado ao iniciar o jogo.\n\nConsulte o arquivo de log:\n{LOG_PATH}",
        )
        sys.exit(1)
    finally:
        # Ensure daemon threads (e.g. watchdog observer) never keep a ghost pythonw.exe process alive
        if os.environ.get("BRAWL_NO_FORCE_EXIT") != "1":
            os._exit(0)
