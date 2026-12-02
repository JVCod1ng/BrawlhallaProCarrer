import sys
from pathlib import Path

IS_FROZEN = getattr(sys, "frozen", False) and hasattr(sys, "_MEIPASS")

if IS_FROZEN:
    # PyInstaller frozen executable:
    #   BUNDLE_DIR (_internal/) = read-only bundled frontend, schema & initial seed JSONs
    #   BASE_DIR (exe folder)   = writable folder where data/valhalla_career.db lives!
    BUNDLE_DIR = Path(sys._MEIPASS)  # type: ignore[attr-defined]
    BASE_DIR = Path(sys.executable).resolve().parent
    SEED_DATA_DIR = BUNDLE_DIR / "seed_data"
    FRONTEND_DIST_DIR = BUNDLE_DIR / "frontend" / "dist"
else:
    BASE_DIR = Path(__file__).resolve().parent.parent.parent
    BUNDLE_DIR = BASE_DIR
    SEED_DATA_DIR = BASE_DIR / "data"
    FRONTEND_DIST_DIR = BASE_DIR / "frontend" / "dist"

DATA_DIR = BASE_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

DB_PATH = DATA_DIR / "valhalla_career.db"
DEFAULT_REPLAYS_DIR = Path.home() / "BrawlhallaReplays"
STEAM_BRAWLHALLA_URI = "steam://rungameid/291550"


def resolve_data_read_path(filename: str) -> Path:
    """Reads from writable DATA_DIR if updated/present, else falls back to bundled SEED_DATA_DIR."""
    writable = DATA_DIR / filename
    if writable.exists():
        return writable
    bundled = SEED_DATA_DIR / filename
    if bundled.exists():
        return bundled
    return writable
