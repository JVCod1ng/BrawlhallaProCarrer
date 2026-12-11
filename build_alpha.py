"""Builds the standalone Windows Alpha (.exe via PyInstaller --onedir) and packages release/ProBrawlhallaCareer_Alpha.zip."""

from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import sys
import zipfile

ROOT = Path(__file__).resolve().parent
BACKEND_DIR = ROOT / "backend"
FRONTEND_DIST = ROOT / "frontend" / "dist"
DATA_DIR = ROOT / "data"
BUILD_WORK = ROOT / "build_alpha_tmp"
RELEASE_DIR = ROOT / "release"
APP_NAME = "ProBrawlhallaCareer"
RELEASE_FOLDER = RELEASE_DIR / "ProBrawlhallaCareer_Alpha"
ZIP_PATH = RELEASE_DIR / "ProBrawlhallaCareer_Alpha.zip"

SEED_JSON_FILES = [
    "master_rankings.json",
    "brawltools_pr_cache.json",
    "player_levels_cache.json",
    "brawlchemist_meta.json",
]

README_TEXT = """====================================================================
  PRO BRAWLHALLA CAREER — VERSAO ALPHA
====================================================================

COMO JOGAR:
  1. ANTES DE EXTRAIR: clique com o botao direito no arquivo .zip
     baixado -> Propriedades -> marque "Desbloquear" -> OK.
     (Sem isso o Windows bloqueia a janela dedicada do jogo e ele
     abre no navegador.)

  2. EXTRAIA TODO ESTE ARQUIVO .ZIP para uma pasta normal no seu PC
     (ex: Area de Trabalho ou Documentos).
     NAO execute o .exe de dentro do WinRAR / ZIP!

  3. Abra a pasta extraida e de 2 cliques em:
       ProBrawlhallaCareer.exe

  4. Se o Windows SmartScreen mostrar o aviso azul
     ("O Windows protegeu o computador"):
     Clique em "Mais informacoes" -> "Executar assim mesmo".
     (Isso acontece apenas porque esta Alpha ainda nao tem certificado
     comercial pago da Microsoft.)

  5. O jogo abre direto em sua propria janela dedicada!
     - Pressione F11 (ou Alt+Enter) para alternar Tela Cheia.
     - Para sair com seguranca, basta fechar a janela (X).
     - Caso precise abrir no navegador tradicional, execute:
         ProBrawlhallaCareer.exe --browser

LEITOR AUTOMATICO DE REPLAYS:
  - O jogo monitora automaticamente sua pasta padrao de replays:
      C:\\Users\\<SeuUsuario>\\BrawlhallaReplays
  - Ao terminar uma partida no Brawlhalla, o resultado e detectado
    automaticamente na tela de partida!

COMO ATUALIZAR SEM PERDER SEUS SAVES:
  - Seus saves ficam salvos em: data\\valhalla_career.db
  - Backups automaticos ficam em: data\\backups\\
  - Logs de diagnostico ficam em: data\\app.log
  - Na tela inicial ("Atualizacoes & Backup Seguro"), clique em
    "Verificar Atualizacoes" -> "Atualizar Agora": o atualizador faz
    backup automatico e substitui APENAS o executavel, mantendo seus
    saves 100% intactos!

Obrigado por testar a Alpha!
====================================================================
"""


def _build_ico(target_ico: Path) -> Path | None:
    """Converts the Valhallan rank icon to a multi-resolution Windows .ico file."""
    candidates = [
        FRONTEND_DIST / "assets" / "rankingicons" / "Valhallan.webp",
        FRONTEND_DIST / "assets" / "ranks" / "RankedBannerValhallan.png",
        FRONTEND_DIST / "assets" / "camps" / "bcx_26_hero.png",
    ]
    src = next((c for c in candidates if c.exists()), None)
    if not src:
        return None
    try:
        from PIL import Image

        img = Image.open(src).convert("RGBA")
        # Pad into a clean square canvas so the icon never looks squished
        side = max(img.width, img.height)
        square = Image.new("RGBA", (side, side), (0, 0, 0, 0))
        square.paste(img, ((side - img.width) // 2, (side - img.height) // 2), img)
        target_ico.parent.mkdir(parents=True, exist_ok=True)
        square.save(
            target_ico,
            format="ICO",
            sizes=[(256, 256), (128, 128), (64, 64), (48, 48), (32, 32), (16, 16)],
        )
        print(f"[BUILD] Icone gerado: {target_ico} (fonte: {src.name})", flush=True)
        return target_ico
    except Exception as exc:
        print(f"[BUILD] Aviso: nao foi possivel gerar .ico ({exc}), seguindo sem icone.", flush=True)
        return None


def main() -> None:
    if not (FRONTEND_DIST / "index.html").exists():
        raise FileNotFoundError(
            f"Frontend compilado nao encontrado em {FRONTEND_DIST}. Rode 'npm run build' em frontend/ primeiro."
        )

    for fname in SEED_JSON_FILES:
        fpath = DATA_DIR / fname
        if not fpath.exists():
            raise FileNotFoundError(f"Arquivo de dados obrigatorio ausente: {fpath}")

    BUILD_WORK.mkdir(parents=True, exist_ok=True)
    RELEASE_DIR.mkdir(parents=True, exist_ok=True)

    persistent_ico = BACKEND_DIR / "app" / "assets" / "app_icon.ico"
    ico_path = persistent_ico if persistent_ico.exists() else _build_ico(persistent_ico)

    dist_tmp = BUILD_WORK / "dist"
    work_tmp = BUILD_WORK / "work"
    spec_tmp = BUILD_WORK / "spec"
    for d in (dist_tmp, work_tmp, spec_tmp):
        if d.exists():
            shutil.rmtree(d)

    cmd = [
        sys.executable,
        "-m",
        "PyInstaller",
        "--onedir",
        "--noconfirm",
        "--clean",
        "--windowed",
        f"--name={APP_NAME}",
        f"--distpath={dist_tmp}",
        f"--workpath={work_tmp}",
        f"--specpath={spec_tmp}",
        f"--paths={BACKEND_DIR}",
        # Native Desktop Window (PyWebView + Edge WebView2 + pythonnet DLLs)
        "--collect-all=webview",
        "--collect-all=clr_loader",
        "--collect-all=pythonnet",
        # Bundled frontend & DB schema
        f"--add-data={FRONTEND_DIST};frontend/dist",
        f"--add-data={BACKEND_DIR / 'app' / 'db' / 'schema.sql'};app/db",
    ]
    if ico_path and ico_path.exists():
        cmd.append(f"--icon={ico_path}")
        cmd.append(f"--add-data={ico_path};app/assets")

    # Bundle ONLY clean seed JSON files (NEVER personal valhalla_career.db!)
    for fname in SEED_JSON_FILES:
        cmd.append(f"--add-data={DATA_DIR / fname};seed_data")

    # Explicit hidden imports for FastAPI / Uvicorn / Watchdog / Httpx / PyWebView
    hidden_imports = [
        "uvicorn.logging",
        "uvicorn.loops",
        "uvicorn.loops.auto",
        "uvicorn.loops.asyncio",
        "uvicorn.protocols",
        "uvicorn.protocols.http",
        "uvicorn.protocols.http.auto",
        "uvicorn.protocols.http.h11_impl",
        "uvicorn.protocols.http.httptools_impl",
        "h11",
        "uvicorn.protocols.websockets",
        "uvicorn.protocols.websockets.auto",
        "uvicorn.lifespan",
        "uvicorn.lifespan.on",
        "uvicorn.lifespan.off",
        "watchdog.observers",
        "watchdog.observers.read_directory_changes",
        "watchdog.observers.polling",
        "watchdog.events",
        "multipart",
        "multipart.multipart",
        "python_multipart",
        "email.mime.multipart",
        "email.mime.text",
        "sqlite3",
        "httpx",
        "httpcore",
        "anyio._backends._asyncio",
        "webview",
        "webview.platforms.winforms",
        "webview.platforms.edgechromium",
        "clr",
        "clr_loader",
        "pythonnet",
        "cffi",
        "bottle",
        "proxy_tools",
        "app.main",
        "app.version",
        "app.updater",
        "app.discord_rpc",
        "app.data.top_legends",
        "app.data.ranked_beasts_roster",
        "app.engine.profiles",
        "app.engine.longevity",
        "app.engine.awards",
        "app.engine.crew_battle",
        "app.engine.press_conference",
        "app.engine.content_creator",
        "app.engine.skins",
        "app.engine.relationships",
        "app.engine.duo_interactions",
        "app.engine.trios",
        "app.api.careers",
        "app.api.tournaments",
        "app.api.world",
        "app.api.org",
        "app.api.replays",
        "app.api.automation",
    ]
    for hi in hidden_imports:
        cmd.append(f"--hidden-import={hi}")

    # Exclude dev/test bloat to keep the Alpha .zip lean & clean!
    excludes = [
        "pytest",
        "_pytest",
        "pluggy",
        "tkinter",
        "matplotlib",
        "numpy",
        "scipy",
        "pandas",
        "IPython",
        "jupyter",
        "notebook",
        "PIL",
        "pydoc",
        "doctest",
    ]
    for ex in excludes:
        cmd.append(f"--exclude-module={ex}")

    cmd.append(str(BACKEND_DIR / "launcher.py"))

    print("[BUILD] Executando PyInstaller (--onedir)...", flush=True)
    subprocess.run(cmd, check=True, cwd=str(ROOT))

    built_dir = dist_tmp / APP_NAME
    if not (built_dir / f"{APP_NAME}.exe").exists():
        raise RuntimeError(f"Executavel nao gerado em {built_dir}")

    # Move cleanly into release/ProBrawlhallaCareer_Alpha
    if RELEASE_FOLDER.exists():
        shutil.rmtree(RELEASE_FOLDER)
    shutil.move(str(built_dir), str(RELEASE_FOLDER))

    # Add friendly LEIA-ME.txt, update_config.json & clean empty data/ directory
    (RELEASE_FOLDER / "LEIA-ME.txt").write_text(README_TEXT, encoding="utf-8")
    cfg_src = ROOT / "update_config.json"
    if cfg_src.exists():
        shutil.copy2(cfg_src, RELEASE_FOLDER / "update_config.json")
    (RELEASE_FOLDER / "data").mkdir(parents=True, exist_ok=True)

    # Safety check: guarantee personal DB & local API keys were NEVER copied into release!
    leaked_db = list(RELEASE_FOLDER.rglob("*.db*"))
    if leaked_db:
        raise RuntimeError(f"ABORTADO: banco pessoal encontrado na pasta release: {leaked_db}")
    leaked_secrets = list(RELEASE_FOLDER.rglob("*gemini_config*"))
    if leaked_secrets:
        raise RuntimeError(f"ABORTADO: arquivo local de chave Gemini encontrado na pasta release: {leaked_secrets}")

    # Package clean .zip
    if ZIP_PATH.exists():
        ZIP_PATH.unlink()
    print(f"[BUILD] Compactando {ZIP_PATH} ...", flush=True)
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as zf:
        for f in sorted(RELEASE_FOLDER.rglob("*")):
            if f.is_file():
                arcname = Path(RELEASE_FOLDER.name) / f.relative_to(RELEASE_FOLDER)
                zf.write(f, arcname=str(arcname))

    # Clean temporary build artifacts
    shutil.rmtree(BUILD_WORK, ignore_errors=True)

    folder_mb = sum(f.stat().st_size for f in RELEASE_FOLDER.rglob("*") if f.is_file()) / (1024 * 1024)
    zip_mb = ZIP_PATH.stat().st_size / (1024 * 1024)
    print("================================================================", flush=True)
    print(f"  ALPHA BUILD CONCLUIDO COM SUCESSO!", flush=True)
    print(f"  Pasta pronta : {RELEASE_FOLDER} ({folder_mb:.1f} MB)", flush=True)
    print(f"  ZIP pronto   : {ZIP_PATH} ({zip_mb:.1f} MB)", flush=True)
    print("================================================================", flush=True)


if __name__ == "__main__":
    main()
