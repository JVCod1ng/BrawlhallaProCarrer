"""
Importer for user-maintained Excel (.xlsx) and CSV (.csv) player databases.
Matches the exact columns of the user's spreadsheet:
  Nome, Lenda, Org, Servidor, Overall, Potencial, Stats, Arma 1, Arma 2, Arma 3
Supports blank rows, "Lendas Aposentadas" section marker, and ranges like "93-99".
"""

import csv
import io
import random
import re
import sqlite3
from typing import Any

from openpyxl import load_workbook

from app.data.legends import get_legend_info, normalize_legend, normalize_weapon
from app.data.real_players import overall_to_elo


def _parse_int(val: Any) -> int | None:
    if val is None:
        return None
    text = str(val).strip()
    if not text:
        return None
    m = re.search(r"\d+", text)
    return int(m.group(0)) if m else None


def _parse_potential(val: Any, fallback_ovr: int) -> tuple[int, int]:
    if val is None or not str(val).strip():
        return fallback_ovr, min(99, fallback_ovr + 2)
    text = str(val).strip()
    m = re.match(r"(\d+)\s*[-–]\s*(\d+)", text)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        return (min(lo, hi), max(lo, hi))
    single = _parse_int(text)
    if single is None:
        return fallback_ovr, min(99, fallback_ovr + 1)
    return max(fallback_ovr, single), max(fallback_ovr, single)


def _normalize_region(raw: Any) -> str:
    if not raw or not str(raw).strip():
        return "BRZ"
    r = str(raw).strip().upper()
    aliases = {
        "US": "US-E",
        "NA": "US-E",
        "USE": "US-E",
        "US-E": "US-E",
        "US-W": "US-E",
        "SA": "BRZ",
        "BR": "BRZ",
        "BRZ": "BRZ",
        "EU": "EU",
        "MENA": "MENA",
        "SAF": "SAF",
        "JPN": "JPN",
        "JP": "JPN",
        "SEA": "SEA",
        "AUS": "AUS",
    }
    return aliases.get(r, r)


def parse_rows_from_bytes(filename: str, content: bytes) -> list[dict]:
    """Parses .xlsx or .csv bytes into normalized player dicts."""
    raw_rows: list[list[Any]] = []
    lower = filename.lower()
    if lower.endswith(".xlsx") or lower.endswith(".xlsm"):
        wb = load_workbook(io.BytesIO(content), data_only=True, read_only=True)
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                raw_rows.append(list(row))
        wb.close()
    else:
        text = content.decode("utf-8-sig", errors="replace")
        reader = csv.reader(io.StringIO(text))
        raw_rows = list(reader)

    col_map: dict[str, int] = {
        "nome": 0,
        "lenda": 1,
        "org": 2,
        "servidor": 3,
        "overall": 4,
        "potencial": 5,
        "arma1": 7,
        "arma2": 8,
        "arma3": 9,
    }
    in_retired_section = False
    parsed: list[dict] = []

    for row in raw_rows:
        cells = [("" if c is None else str(c).strip()) for c in row]
        if not any(cells):
            continue

        joined_low = " ".join(cells).lower()
        if "lendas aposentadas" in joined_low:
            in_retired_section = True
            continue

        # Detect header row dynamically if present
        if cells[0].lower() in ("nome", "name", "player", "jogador"):
            for idx, label in enumerate(cells):
                lbl = label.lower().strip()
                if lbl in ("nome", "name", "player"):
                    col_map["nome"] = idx
                elif lbl in ("lenda", "legend"):
                    col_map["lenda"] = idx
                elif lbl in ("org", "organizacao", "organização"):
                    col_map["org"] = idx
                elif lbl in ("servidor", "server", "region", "regiao", "região"):
                    col_map["servidor"] = idx
                elif lbl in ("overall", "ovr"):
                    col_map["overall"] = idx
                elif lbl in ("potencial", "potential", "pot"):
                    col_map["potencial"] = idx
                elif lbl in ("arma 1", "arma1", "weapon 1"):
                    col_map["arma1"] = idx
                elif lbl in ("arma 2", "arma2", "weapon 2"):
                    col_map["arma2"] = idx
                elif lbl in ("arma 3", "arma3", "weapon 3"):
                    col_map["arma3"] = idx
            continue

        def get_cell(key: str) -> str:
            idx = col_map.get(key, -1)
            return cells[idx] if 0 <= idx < len(cells) else ""

        name = get_cell("nome")
        ovr = _parse_int(get_cell("overall"))
        if not name or ovr is None or ovr < 40 or ovr > 99:
            continue

        # Exit retired section once non-Originals regional rows appear
        org = get_cell("org") or None
        if org and org.lower() == "legion":
            org = "Legion Esports"
        if in_retired_section and org != "The Originals":
            in_retired_section = False

        legend = normalize_legend(get_cell("lenda"), fallback="Bödvar")
        leg_info = get_legend_info(legend)
        region = _normalize_region(get_cell("servidor"))
        pot_min, pot_max = _parse_potential(get_cell("potencial"), ovr)

        w1 = normalize_weapon(get_cell("arma1")) or leg_info.weapon1
        w2 = normalize_weapon(get_cell("arma2")) or leg_info.weapon2
        w3 = normalize_weapon(get_cell("arma3"))

        parsed.append(
            {
                "name": name,
                "legend": legend,
                "org": org,
                "region": region,
                "overall": ovr,
                "pot_min": pot_min,
                "pot_max": pot_max,
                "is_retired_legend": in_retired_section or (org == "The Originals"),
                "weapon1": w1,
                "weapon2": w2,
                "weapon3": w3,
            }
        )

    return parsed


def import_players_into_career(
    conn: sqlite3.Connection, career_id: int, filename: str, content: bytes
) -> dict:
    """Upserts parsed Excel/CSV players & orgs into an existing career save."""
    rows = parse_rows_from_bytes(filename, content)
    if not rows:
        return {"imported": 0, "updated": 0, "orgs_created": 0, "total_parsed": 0}

    existing_orgs = {
        r["name"].lower(): r["id"]
        for r in conn.execute(
            "SELECT id, name FROM organizations WHERE career_id = ?", (career_id,)
        ).fetchall()
    }
    existing_players = {
        r["name"].lower(): r["id"]
        for r in conn.execute(
            "SELECT id, name FROM players WHERE career_id = ? AND is_user = 0", (career_id,)
        ).fetchall()
    }

    imported = 0
    updated = 0
    orgs_created = 0

    for item in rows:
        org_id = None
        if item["org"]:
            key = item["org"].lower()
            if key not in existing_orgs:
                cur = conn.execute(
                    """
                    INSERT INTO organizations
                    (career_id, name, tier, region, prestige, weekly_salary_base,
                     training_bonus_pct, prize_cut_pct, color_hex, is_originals)
                    VALUES (?, ?, 3, ?, 65, 550.0, 12, 18, '#38bdf8', ?)
                    """,
                    (career_id, item["org"], item["region"], int(item["org"] == "The Originals")),
                )
                existing_orgs[key] = cur.lastrowid
                orgs_created += 1
            org_id = existing_orgs[key]

        ovr = item["overall"]
        pot = random.randint(item["pot_min"], item["pot_max"])
        elo = overall_to_elo(ovr)
        pkey = item["name"].lower()

        if pkey in existing_players:
            existing_row = conn.execute(
                "SELECT is_retired_legend, organization_id FROM players WHERE id = ?",
                (existing_players[pkey],),
            ).fetchone()
            # Protect "The Originals" from ever being transferred to another ORG
            locked_original = bool(existing_row and existing_row["is_retired_legend"])
            final_org_id = existing_row["organization_id"] if locked_original else org_id
            final_retired = 1 if locked_original else int(item["is_retired_legend"])
            conn.execute(
                """
                UPDATE players
                SET organization_id = ?, region = ?, main_legend = ?,
                    weapon1 = ?, weapon2 = ?, weapon3 = ?,
                    overall = ?, potential = ?, is_retired_legend = ?
                WHERE id = ?
                """,
                (
                    final_org_id,
                    item["region"],
                    item["legend"],
                    item["weapon1"],
                    item["weapon2"],
                    item["weapon3"],
                    ovr,
                    pot,
                    final_retired,
                    existing_players[pkey],
                ),
            )
            updated += 1
        else:
            jitter = lambda base: max(45, min(99, base + random.randint(-3, 3)))
            cur = conn.execute(
                """
                INSERT INTO players (
                    career_id, organization_id, name, is_user, is_retired_legend,
                    region, main_legend, secondary_legend, weapon1, weapon2, weapon3,
                    archetype, overall, potential, elo_1v1, elo_2v2,
                    neutral, punish, edgeguard, mental, teamplay, form
                ) VALUES (?, ?, ?, 0, ?, ?, ?, ?, ?, ?, ?, 'All-Rounder', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    career_id,
                    org_id,
                    item["name"],
                    int(item["is_retired_legend"]),
                    item["region"],
                    item["legend"],
                    item["legend"],
                    item["weapon1"],
                    item["weapon2"],
                    item["weapon3"],
                    ovr,
                    pot,
                    elo,
                    elo + random.randint(-40, 40),
                    jitter(ovr),
                    jitter(ovr),
                    jitter(ovr),
                    jitter(ovr),
                    jitter(ovr),
                    random.randint(68, 86),
                ),
            )
            existing_players[pkey] = cur.lastrowid
            imported += 1

    return {
        "imported": imported,
        "updated": updated,
        "orgs_created": orgs_created,
        "total_parsed": len(rows),
    }
