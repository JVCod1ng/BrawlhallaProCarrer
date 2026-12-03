"""
Secret Relationships, Gradual Duo Potential, Proactive Conversations & Gemini-Powered NPC Chat Engine!
Foundation designed to scale for a massive future Living World Relationships & Life Update.

Active Secret Protocol Characters:
  1. **Zattana** (`character_key = "zattana"`, BH ID 999000777)
     - Main: **Wu Shang** equipped with official Crossover **Chun-Li** (`chun_li`, Street Fighter)!
     - Initial OVR: 76 | Initial POT: 79 (when hidden potential is not activated).
     - Forming Duo unlocks her Hidden Potential -> OVR & POT climb **GRADUALLY** over matches,
       sparring, and weeks to accompany the user's OVR/POT (never an instant jump!).
     - Affinity climbs **VERY SLOWLY** (tiny daily caps, multi-day cooldowns, high 85+/92+ threshold
       + minimum 21 days met) so reaching "Namorada 💖" feels genuinely earned.
     - Proactively initiates conversations over time (after days, camps, or duo milestones) with unread badges.
     - ORG Passive Buff: Having her in your ORG speeds up daily Energy recovery (+12/day, Rest +45).

  2. **4nto** (`character_key = "4nto"`, BH ID 2127719 — BRZ Imugi/Barraza pro)
     - 100% hidden Easter Egg! Completely normal player until the user clicks **7x** on her avatar photo
       in her Player Profile (same secret gesture as HackTools!).
     - Once activated, unlocks the ENTIRE Zattana Protocol on 4nto: gradual hidden Duo potential,
       slow Affinity -> Girlfriend arc, Gemini-powered Chat with 4nto's own persona, proactive
       conversations, and the ORG faster Energy recovery buff!
"""

from __future__ import annotations

from datetime import date, datetime
import json
import os
from pathlib import Path
import random
import re
import sqlite3
from typing import Optional

import httpx

from app.config import DATA_DIR
from app.data.legends import get_legend_info
from app.data.skins import resolve_player_portrait

ZATTANA_KEY = "zattana"
ZATTANA_BH_ID = 999000777
ZATTANA_NAME = "Zattana"
ZATTANA_MAIN_LEGEND = "Wu Shang"
ZATTANA_SECONDARY_LEGEND = "Val"
ZATTANA_EQUIPPED_SKIN = "chun_li"
ZATTANA_INITIAL_OVR = 76
ZATTANA_INITIAL_POT = 79

ANTO_KEY = "4nto"
ANTO_BH_ID = 2127719
ANTO_NAME = "4nto"

SECRET_ORG_ENERGY_BONUS_DAILY = 12
SECRET_ORG_ENERGY_BONUS_REST = 13  # Rest goes 32 -> 45
# Backward-compatible aliases
ZATTANA_ORG_ENERGY_BONUS_DAILY = SECRET_ORG_ENERGY_BONUS_DAILY
ZATTANA_ORG_ENERGY_BONUS_REST = SECRET_ORG_ENERGY_BONUS_REST

# Slow affinity & hard-to-reach dating tuning
INITIAL_AFFINITY = 5
CONFESS_MIN_AFFINITY_DUO = 85
CONFESS_MIN_AFFINITY_NO_DUO = 92
CONFESS_MIN_DAYS_MET = 21
HANGOUT_COOLDOWN_DAYS = 3
GIFT_COOLDOWN_DAYS = 7
GIFT_COST_USD = 600.0

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
FALLBACK_GEMINI_MODEL = "gemini-2.0-flash"


def _parse_iso(d_str: Optional[str]) -> Optional[date]:
    if not d_str:
        return None
    try:
        return date.fromisoformat(str(d_str)[:10])
    except Exception:
        return None


def _days_between(older_iso: Optional[str], newer_iso: Optional[str]) -> int:
    d1 = _parse_iso(older_iso)
    d2 = _parse_iso(newer_iso)
    if not d1 or not d2:
        return 999
    return (d2 - d1).days


def _strip_org_tag(name: str) -> str:
    clean = (name or "").strip()
    if "|" in clean:
        clean = clean.split("|", 1)[-1].strip()
    return clean


def _gemini_config_path() -> Path:
    return DATA_DIR / "gemini_config.json"


def get_gemini_config_public() -> dict:
    """Returns safe public metadata about Gemini API configuration (NEVER exposes full secret key)."""
    key, model, source = _resolve_gemini_credentials()
    hint = None
    if key and len(key) >= 8:
        hint = f"{key[:4]}••••{key[-4:]}"
    elif key:
        hint = "••••"
    return {
        "configured": bool(key),
        "model": model,
        "source": source,
        "key_hint": hint,
    }


def _resolve_gemini_credentials() -> tuple[Optional[str], str, str]:
    cfg_path = _gemini_config_path()
    model = DEFAULT_GEMINI_MODEL
    if cfg_path.exists():
        try:
            raw = json.loads(cfg_path.read_text(encoding="utf-8"))
            if isinstance(raw, dict):
                saved_model = str(raw.get("model") or "").strip()
                if saved_model:
                    model = saved_model
                saved_key = str(raw.get("api_key") or "").strip()
                if saved_key:
                    return saved_key, model, "file"
        except Exception:
            pass
    env_key = (os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY") or "").strip()
    if env_key:
        return env_key, model, "env"
    return None, model, "none"


def save_gemini_config(api_key: Optional[str], model: Optional[str] = None) -> dict:
    """Saves or clears the user's local Gemini API key inside writable DATA_DIR (gitignored)."""
    cfg_path = _gemini_config_path()
    existing: dict = {}
    if cfg_path.exists():
        try:
            existing = json.loads(cfg_path.read_text(encoding="utf-8")) or {}
        except Exception:
            existing = {}
    if api_key is not None:
        cleaned = api_key.strip()
        if cleaned:
            existing["api_key"] = cleaned
        else:
            existing.pop("api_key", None)
    if model is not None and model.strip():
        existing["model"] = model.strip()
    elif "model" not in existing:
        existing["model"] = DEFAULT_GEMINI_MODEL

    cfg_path.parent.mkdir(parents=True, exist_ok=True)
    cfg_path.write_text(json.dumps(existing, indent=2), encoding="utf-8")
    return get_gemini_config_public()


def ensure_zattana_in_career(conn: sqlite3.Connection, career_id: int) -> Optional[int]:
    """
    Ensures the secret character Zattana (Wu Shang + Chun-Li Crossover, 76 OVR / 79 POT) exists
    in `career_id` in the user's home region, and safely migrates legacy Brynn saves to Wu Shang / Chun-Li!
    """
    career = conn.execute(
        "SELECT id, region, user_player_id, career_date FROM careers WHERE id = ?",
        (career_id,),
    ).fetchone()
    if not career:
        return None

    now = datetime.now().isoformat(timespec="seconds")
    ev_date = career["career_date"] or "2026-01-05"
    leg_info = get_legend_info(ZATTANA_MAIN_LEGEND)

    existing = conn.execute(
        """
        SELECT id, main_legend, equipped_skin_id, main_legend_level, overall, potential
        FROM players
        WHERE career_id = ? AND is_user = 0
          AND (brawlhalla_id = ? OR LOWER(name) = LOWER(?))
        ORDER BY CASE WHEN brawlhalla_id = ? THEN 0 ELSE 1 END, id ASC
        LIMIT 1
        """,
        (career_id, ZATTANA_BH_ID, ZATTANA_NAME, ZATTANA_BH_ID),
    ).fetchone()

    if existing:
        pid = int(existing["id"])
        conn.execute(
            "UPDATE players SET brawlhalla_id = ? WHERE id = ? AND brawlhalla_id IS NULL",
            (ZATTANA_BH_ID, pid),
        )
        # Migrate legacy v13 Brynn Zattana -> Wu Shang + Chun-Li Crossover seamlessly & keep 76/79 floor!
        if existing["main_legend"] == "Brynn" or not existing["equipped_skin_id"] or int(existing["overall"] or 0) < ZATTANA_INITIAL_OVR:
            new_lvl = max(54, int(existing["main_legend_level"] or 54))
            conn.execute(
                """
                UPDATE players
                SET main_legend = ?, weapon1 = ?, weapon2 = ?,
                    equipped_skin_id = ?, main_legend_level = ?,
                    main_legend_xp = MAX(main_legend_xp, 89500),
                    overall = MAX(overall, ?),
                    potential = MAX(potential, ?)
                WHERE id = ?
                """,
                (
                    ZATTANA_MAIN_LEGEND, leg_info.weapon1, leg_info.weapon2,
                    ZATTANA_EQUIPPED_SKIN, new_lvl,
                    ZATTANA_INITIAL_OVR, ZATTANA_INITIAL_POT, pid,
                ),
            )
    else:
        cur = conn.execute(
            """
            INSERT INTO players (
                career_id, organization_id, brawlhalla_id, name, is_user, is_retired_legend,
                region, main_legend, secondary_legend, weapon1, weapon2, archetype,
                overall, potential, elo_1v1, peak_elo_1v1, elo_2v2, peak_elo_2v2,
                elo_2v2_individual, peak_elo_2v2_individual, elo_3v3, peak_elo_3v3,
                neutral, punish, edgeguard, mental, teamplay, form,
                wins_1v1, losses_1v1, wins_2v2, losses_2v2,
                account_level, main_legend_level, secondary_legend_level, main_legend_xp,
                equipped_skin_id, stats_enriched, pr_score_1v1, pr_score_2v2
            ) VALUES (
                ?, NULL, ?, ?, 0, 0,
                ?, ?, ?, ?, ?, 'All-Rounder',
                ?, ?, 1940, 1985, 1920, 1965,
                1930, 1975, 1880, 1910,
                76, 77, 75, 77, 78, 80,
                48, 34, 32, 22,
                68, 54, 24, 89500,
                ?, 1, 415.0, 405.0
            )
            """,
            (
                career_id, ZATTANA_BH_ID, ZATTANA_NAME,
                career["region"] or "BRZ",
                ZATTANA_MAIN_LEGEND, ZATTANA_SECONDARY_LEGEND,
                leg_info.weapon1, leg_info.weapon2,
                ZATTANA_INITIAL_OVR, ZATTANA_INITIAL_POT,
                ZATTANA_EQUIPPED_SKIN,
            ),
        )
        pid = int(cur.lastrowid)

    # Ensure Zattana owns & equips Chun-Li in player_skins
    conn.execute(
        """
        INSERT OR IGNORE INTO player_skins (career_id, player_id, skin_id, legend_name, is_equipped, purchased_at)
        VALUES (?, ?, ?, ?, 1, ?)
        """,
        (career_id, pid, ZATTANA_EQUIPPED_SKIN, ZATTANA_MAIN_LEGEND, now),
    )

    rel = conn.execute(
        "SELECT id, first_met_date FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if not rel:
        conn.execute(
            """
            INSERT INTO character_relationships (
                career_id, player_id, character_key, relationship_stage,
                affinity, secret_potential_unlocked, is_dating,
                first_met_date, base_overall, base_potential,
                memories_json, created_at, updated_at
            ) VALUES (?, ?, ?, 'stranger', ?, 0, 0, ?, ?, ?, '[]', ?, ?)
            """,
            (career_id, pid, ZATTANA_KEY, INITIAL_AFFINITY, ev_date, ZATTANA_INITIAL_OVR, ZATTANA_INITIAL_POT, now, now),
        )
    elif not rel["first_met_date"]:
        conn.execute(
            "UPDATE character_relationships SET first_met_date = ?, base_overall = ?, base_potential = ? WHERE id = ?",
            (ev_date, ZATTANA_INITIAL_OVR, ZATTANA_INITIAL_POT, rel["id"]),
        )
    return pid


def _is_player_4nto_row(p_row: sqlite3.Row) -> bool:
    if not p_row or int(p_row["is_user"] or 0) == 1:
        return False
    if p_row["brawlhalla_id"] is not None and int(p_row["brawlhalla_id"]) == ANTO_BH_ID:
        return True
    return _strip_org_tag(p_row["name"]).lower() == ANTO_NAME.lower()


def unlock_secret_protocol_for_player(conn: sqlite3.Connection, career_id: int, player_id: int) -> dict:
    """
    Secret 7-click Easter Egg activation on a player's avatar photo!
    Silently ignores all players EXCEPT 4nto (brawlhalla_id 2127719 / name '4nto').
    When triggered on 4nto, activates the ENTIRE Zattana Protocol on her!
    """
    career = conn.execute("SELECT id, career_date, user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return {"activated": False}

    p = conn.execute(
        "SELECT id, brawlhalla_id, name, is_user, main_legend, overall, potential FROM players WHERE id = ? AND career_id = ?",
        (player_id, career_id),
    ).fetchone()
    if not p or not _is_player_4nto_row(p):
        return {"activated": False}

    existing = conn.execute(
        "SELECT id, secret_potential_unlocked FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ANTO_KEY),
    ).fetchone()

    now = datetime.now().isoformat(timespec="seconds")
    ev_date = career["career_date"] or "2026-01-05"
    newly_activated = existing is None

    if newly_activated:
        uid = int(career["user_player_id"])
        # Check if already friend or active duo with 4nto
        is_friend = bool(
            conn.execute("SELECT 1 FROM friends WHERE career_id = ? AND player_id = ?", (career_id, p["id"])).fetchone()
        )
        has_duo = bool(
            conn.execute(
                """
                SELECT 1 FROM duos WHERE career_id = ? AND is_active = 1
                  AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                LIMIT 1
                """,
                (career_id, uid, p["id"], p["id"], uid),
            ).fetchone()
        )
        stage = "duo_spark" if has_duo else ("friend" if is_friend else "stranger")
        start_aff = INITIAL_AFFINITY + (3 if is_friend else 0) + (5 if has_duo else 0)
        base_ovr = int(p["overall"] or 85)
        base_pot = int(p["potential"] or max(base_ovr, 88))
        cur = conn.execute(
            """
            INSERT INTO character_relationships (
                career_id, player_id, character_key, relationship_stage,
                affinity, secret_potential_unlocked, is_dating,
                first_met_date, base_overall, base_potential,
                memories_json, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, '[]', ?, ?)
            """,
            (
                career_id, p["id"], ANTO_KEY, stage,
                start_aff, 1 if has_duo else 0,
                ev_date, base_ovr, base_pot,
                now, now,
            ),
        )
        rel_id = int(cur.lastrowid)
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
            VALUES (?, ?, 'system', ?, 'local', 0, ?, ?)
            """,
            (
                career_id, rel_id,
                f"✨ PROTOCOLO SECRETO DESPERTADO! Você desbloqueou o vínculo especial com {p['name']} — chat exclusivo, evolução gradual em duo, afinidade e buff de energia na ORG!",
                ev_date, now,
            ),
        )

    summary = get_character_relationship_summary(conn, career_id, ANTO_KEY, mark_read=False)
    return {
        "activated": True,
        "newly_activated": newly_activated,
        "character_key": ANTO_KEY,
        "player_id": int(p["id"]),
        "name": p["name"],
        "message": (
            f"✨ Protocolo Secreto ativado em {p['name']}! Agora você pode conversar no chat exclusivo dela!"
            if newly_activated
            else f"💜 Vínculo secreto com {p['name']} já está ativo!"
        ),
        "relationship": summary,
    }


def get_character_key_for_player(conn: sqlite3.Connection, career_id: int, player_id: int) -> Optional[str]:
    """Returns 'zattana' or '4nto' if `player_id` has an active secret protocol row, else None."""
    row = conn.execute(
        "SELECT character_key FROM character_relationships WHERE career_id = ? AND player_id = ? LIMIT 1",
        (career_id, player_id),
    ).fetchone()
    return str(row["character_key"]) if row else None


def get_zattana_player_id(conn: sqlite3.Connection, career_id: int) -> Optional[int]:
    row = conn.execute(
        "SELECT player_id FROM character_relationships WHERE career_id = ? AND character_key = ? LIMIT 1",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if row:
        return int(row["player_id"])
    return ensure_zattana_in_career(conn, career_id)


def is_player_zattana(conn: sqlite3.Connection, career_id: int, player_id: int) -> bool:
    """Returns True if `player_id` is ANY active secret-protocol character (Zattana OR unlocked 4nto!)."""
    return get_character_key_for_player(conn, career_id, player_id) is not None


def _is_character_in_user_org(conn: sqlite3.Connection, career_id: int, player_id: int) -> bool:
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return False
    u_org = conn.execute("SELECT organization_id FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    c_org = conn.execute("SELECT organization_id FROM players WHERE id = ?", (player_id,)).fetchone()
    if not u_org or not c_org or not u_org["organization_id"] or not c_org["organization_id"]:
        return False
    return int(u_org["organization_id"]) == int(c_org["organization_id"])


def is_zattana_in_user_org(conn: sqlite3.Connection, career_id: int) -> bool:
    """Returns True if ANY active secret-protocol character (Zattana or unlocked 4nto) is in the user's ORG."""
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return False
    u_org = conn.execute("SELECT organization_id FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    if not u_org or not u_org["organization_id"]:
        return False
    row = conn.execute(
        """
        SELECT 1
        FROM character_relationships cr
        JOIN players p ON p.id = cr.player_id
        WHERE cr.career_id = ? AND p.organization_id = ?
        LIMIT 1
        """,
        (career_id, u_org["organization_id"]),
    ).fetchone()
    return bool(row)


def get_zattana_energy_bonus(conn: sqlite3.Connection, career_id: int) -> dict:
    """Returns active ORG Energy Recovery Buff if Zattana or unlocked 4nto shares the user's ORG."""
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    active_names: list[str] = []
    if career:
        u_org = conn.execute("SELECT organization_id FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
        if u_org and u_org["organization_id"]:
            rows = conn.execute(
                """
                SELECT p.name
                FROM character_relationships cr
                JOIN players p ON p.id = cr.player_id
                WHERE cr.career_id = ? AND p.organization_id = ?
                """,
                (career_id, u_org["organization_id"]),
            ).fetchall()
            active_names = [str(r["name"]) for r in rows]
    active = len(active_names) > 0
    return {
        "active": active,
        "source_names": active_names,
        "daily_bonus": SECRET_ORG_ENERGY_BONUS_DAILY if active else 0,
        "rest_bonus": SECRET_ORG_ENERGY_BONUS_REST if active else 0,
    }


def _apply_balanced_ovr_stats(conn: sqlite3.Connection, player_id: int, new_ovr: int, new_pot: int) -> None:
    n_stat = min(99, max(60, new_ovr))
    p_stat = min(99, max(60, new_ovr + 1))
    e_stat = min(99, max(60, new_ovr - 1))
    m_stat = min(99, max(60, new_ovr))
    t_stat = min(99, max(60, new_ovr + 2))
    conn.execute(
        """
        UPDATE players
        SET overall = ?, potential = ?,
            neutral = ?, punish = ?, edgeguard = ?, mental = ?, teamplay = ?
        WHERE id = ?
        """,
        (new_ovr, new_pot, n_stat, p_stat, e_stat, m_stat, t_stat, player_id),
    )


def _character_display_legend(p_row: sqlite3.Row) -> str:
    if p_row["equipped_skin_id"] == ZATTANA_EQUIPPED_SKIN and p_row["main_legend"] == ZATTANA_MAIN_LEGEND:
        return "Chun-Li (Wu Shang)"
    return str(p_row["main_legend"])


def unlock_character_duo_potential(
    conn: sqlite3.Connection,
    career_id: int,
    character_key: str = ZATTANA_KEY,
) -> dict:
    """
    Awakens a secret character's Hidden Duo Potential when forming a Duo with them.
    IMPORTANT (v0.14): Growth is GRADUAL — NOT an instant jump!
    Initial awakening grants at most +1 OVR and +2 POT; subsequent growth happens gradually
    via Duo 2v2 matches, private sparring, and weekly ticks until catching up to the user!
    """
    if character_key == ZATTANA_KEY:
        ensure_zattana_in_career(conn, career_id)

    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, character_key),
    ).fetchone()
    if not rel:
        return {"unlocked": False}

    career = conn.execute("SELECT season, week, career_date, user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return {"unlocked": False}
    user = conn.execute("SELECT overall, potential FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    c_row = conn.execute("SELECT * FROM players WHERE id = ?", (rel["player_id"],)).fetchone()
    if not user or not c_row:
        return {"unlocked": False}

    now = datetime.now().isoformat(timespec="seconds")
    ev_date = career["career_date"] or "2026-01-05"
    was_unlocked = bool(rel["secret_potential_unlocked"])
    new_stage = rel["relationship_stage"]
    if not rel["is_dating"]:
        new_stage = "duo_spark"
    # Slow affinity gain: +5 on first duo unlock, +1 if re-forming
    new_affinity = min(100, int(rel["affinity"] or INITIAL_AFFINITY) + (5 if not was_unlocked else 1))
    first_met = rel["first_met_date"] or ev_date

    conn.execute(
        """
        UPDATE character_relationships
        SET secret_potential_unlocked = 1,
            relationship_stage = ?,
            affinity = ?,
            first_met_date = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (new_stage, new_affinity, first_met, now, rel["id"]),
    )

    # Gradual initial spark: at most +2 POT and +1 OVR toward user's level!
    cur_ovr = int(c_row["overall"])
    cur_pot = int(c_row["potential"])
    base_ovr = int(rel["base_overall"] or cur_ovr)
    base_pot = int(rel["base_potential"] or cur_pot)
    target_ovr = max(base_ovr, min(99, int(user["overall"])))
    target_pot = max(base_pot, target_ovr, min(99, int(user["potential"])))

    new_pot = cur_pot
    new_ovr = cur_ovr
    if not was_unlocked:
        if cur_pot < target_pot:
            new_pot = min(target_pot, cur_pot + 2)
        if cur_ovr < target_ovr:
            new_ovr = min(target_ovr, new_pot, cur_ovr + 1)
        if new_ovr != cur_ovr or new_pot != cur_pot:
            _apply_balanced_ovr_stats(conn, int(c_row["id"]), new_ovr, new_pot)

    if not was_unlocked:
        c_name = _strip_org_tag(c_row["name"])
        leg_disp = _character_display_legend(c_row)
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
            VALUES (?, ?, 'system', ?, 'local', 0, ?, ?)
            """,
            (
                career_id, rel["id"],
                f"✨ POTENCIAL OCULTO DESPERTADO! Ao jogar em dupla com você, o potencial e o Overall de {c_name} ({new_ovr} OVR / {new_pot} POT) vão evoluir gradualmente até acompanhar o seu ritmo!",
                ev_date, now,
            ),
        )
        npc_msg = (
            f"Ei... sério que você fechou duo comigo?! 😳✨ Confesso que eu tava esperando por isso. "
            f"Minha {leg_disp} ainda vai precisar de uns bons jogos e treinos ao teu lado pra encaixar 100%, "
            f"mas sente só — a cada partida juntos eu já tô sentindo meu jogo subir de nível!"
            if character_key == ZATTANA_KEY
            else f"Fechou duo comigo mesmo? 👀🔥 Curti a iniciativa! Meu {leg_disp} já dá trabalho solo, "
            f"mas com a gente grindando 2v2 juntos e ajustando a sinergia aos poucos, ninguém no BRZ vai segurar nossa comp!"
        )
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
            VALUES (?, ?, 'npc', ?, 'local', 0, ?, ?)
            """,
            (career_id, rel["id"], npc_msg, ev_date, now),
        )
        conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, 'secret_bond', ?, ?, ?, 'unread', ?)
            """,
            (
                career_id, career["season"], career["week"], ev_date,
                f"✨ Potencial Oculto despertou em {c_name}!",
                (
                    f"Formar dupla com {c_name} despertou o Potencial Oculto dela! "
                    f"Conforme vocês jogarem partidas 2v2, treinarem e avançarem na temporada juntos, "
                    f"o Overall e o Potencial dela ({new_ovr}/{new_pot}) vão crescer gradualmente até acompanhar o seu."
                ),
                json.dumps({"character_key": character_key, "player_id": int(c_row["id"])}),
                now,
            ),
        )

    return {
        "unlocked": True,
        "newly_unlocked": not was_unlocked,
        "character_key": character_key,
        "new_overall": new_ovr,
        "new_potential": new_pot,
        "target_overall": target_ovr,
        "target_potential": target_pot,
    }


def unlock_zattana_duo_potential(
    conn: sqlite3.Connection,
    career_id: int,
    reason_note: Optional[str] = None,
    player_id: Optional[int] = None,
) -> dict:
    """Backward-compatible wrapper supporting BOTH Zattana and unlocked 4nto."""
    char_key = ZATTANA_KEY
    if player_id is not None:
        found = get_character_key_for_player(conn, career_id, player_id)
        if not found:
            return {"unlocked": False}
        char_key = found
    return unlock_character_duo_potential(conn, career_id, char_key)


def progress_secret_duo_growth(
    conn: sqlite3.Connection,
    career_id: int,
    character_key: Optional[str] = None,
    trigger: str = "week",
    games_played: int = 1,
) -> list[dict]:
    """
    Gradually grows Overall & Potential for unlocked secret-protocol characters toward the user's OVR/POT.
    Triggers:
      - 'match': playing 2v2 matches together (every 3 games -> +1 OVR / +1 POT +1 Affinity, capped per call)
      - 'sparring': private sparring hangout (+1 POT / +1 OVR)
      - 'week': weekly progression tick while active duo or dating (+1 POT / +1 OVR per week)
    """
    career = conn.execute("SELECT user_player_id, career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return []
    uid = int(career["user_player_id"])
    ev_date = career["career_date"] or "2026-01-05"
    user = conn.execute("SELECT overall, potential FROM players WHERE id = ?", (uid,)).fetchone()
    if not user:
        return []

    if character_key:
        rels = conn.execute(
            "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ? AND secret_potential_unlocked = 1",
            (career_id, character_key),
        ).fetchall()
    else:
        rels = conn.execute(
            "SELECT * FROM character_relationships WHERE career_id = ? AND secret_potential_unlocked = 1",
            (career_id,),
        ).fetchall()

    now = datetime.now().isoformat(timespec="seconds")
    events: list[dict] = []

    for rel in rels:
        pid = int(rel["player_id"])
        c_row = conn.execute("SELECT * FROM players WHERE id = ?", (pid,)).fetchone()
        if not c_row:
            continue

        # For weekly tick, require active duo OR dating so growth comes from active partnership
        if trigger == "week" and not bool(rel["is_dating"]):
            has_active_duo = bool(
                conn.execute(
                    """
                    SELECT 1 FROM duos WHERE career_id = ? AND is_active = 1
                      AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                    LIMIT 1
                    """,
                    (career_id, uid, pid, pid, uid),
                ).fetchone()
            )
            if not has_active_duo:
                continue

        cur_ovr = int(c_row["overall"])
        cur_pot = int(c_row["potential"])
        base_ovr = int(rel["base_overall"] or cur_ovr)
        base_pot = int(rel["base_potential"] or cur_pot)
        target_ovr = max(base_ovr, min(99, int(user["overall"])))
        target_pot = max(base_pot, target_ovr, min(99, int(user["potential"])))

        pot_steps = 0
        ovr_steps = 0
        aff_gain = 0
        new_duo_prog = int(rel["duo_games_progress"] or 0)

        if trigger == "match":
            new_duo_prog += max(1, int(games_played))
            milestones = new_duo_prog // 3
            new_duo_prog = new_duo_prog % 3
            if milestones > 0:
                # Cap gradual growth per batch (e.g. spam ranked) so progression stays gradual across days!
                pot_steps = min(3, milestones)
                ovr_steps = min(2, milestones)
                aff_gain = min(2, milestones)
        elif trigger == "sparring":
            pot_steps = 1
            ovr_steps = 1
        elif trigger == "week":
            pot_steps = 1
            ovr_steps = 1

        new_pot = min(target_pot, cur_pot + pot_steps) if cur_pot < target_pot else cur_pot
        new_ovr = min(target_ovr, new_pot, cur_ovr + ovr_steps) if cur_ovr < target_ovr else cur_ovr

        if new_ovr != cur_ovr or new_pot != cur_pot:
            _apply_balanced_ovr_stats(conn, pid, new_ovr, new_pot)

        new_aff = min(100, int(rel["affinity"] or INITIAL_AFFINITY) + aff_gain)
        if new_duo_prog != int(rel["duo_games_progress"] or 0) or aff_gain > 0:
            conn.execute(
                "UPDATE character_relationships SET duo_games_progress = ?, affinity = ?, updated_at = ? WHERE id = ?",
                (new_duo_prog, new_aff, now, rel["id"]),
            )

        if new_ovr > cur_ovr or new_pot > cur_pot:
            c_name = _strip_org_tag(c_row["name"])
            conn.execute(
                """
                INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
                VALUES (?, ?, 'system', ?, 'local', 0, ?, ?)
                """,
                (
                    career_id, rel["id"],
                    f"📈 Evolução Gradual de Duo: {c_name} subiu para {new_ovr} OVR / {new_pot} POT acompanhando seu ritmo!",
                    ev_date, now,
                ),
            )
            events.append({
                "character_key": rel["character_key"],
                "name": c_name,
                "old_overall": cur_ovr,
                "new_overall": new_ovr,
                "old_potential": cur_pot,
                "new_potential": new_pot,
            })

    return events


def sync_zattana_secret_potential(conn: sqlite3.Connection, career_id: int) -> dict:
    """
    Non-instant safety check (v0.14): preserves gradual growth and NEVER teleports OVR/POT in 1 click.
    Actual growth happens gradually via `progress_secret_duo_growth` (duo matches, sparring, weekly ticks).
    """
    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if not rel:
        return {"synced": False, "new_overall": ZATTANA_INITIAL_OVR, "new_potential": ZATTANA_INITIAL_POT}
    z_row = conn.execute("SELECT overall, potential FROM players WHERE id = ?", (rel["player_id"],)).fetchone()
    if not z_row:
        return {"synced": False, "new_overall": ZATTANA_INITIAL_OVR, "new_potential": ZATTANA_INITIAL_POT}
    return {
        "synced": bool(rel["secret_potential_unlocked"]),
        "new_overall": int(z_row["overall"]),
        "new_potential": int(z_row["potential"]),
    }


def on_secret_character_befriended(conn: sqlite3.Connection, career_id: int, player_id: int) -> None:
    """Slowly upgrades relationship from 'stranger' -> 'friend' (+3 Affinity) when added to Friends."""
    char_key = get_character_key_for_player(conn, career_id, player_id)
    if not char_key:
        return
    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, char_key),
    ).fetchone()
    if not rel:
        return
    career = conn.execute("SELECT career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    ev_date = career["career_date"] if career else "2026-01-05"
    now = datetime.now().isoformat(timespec="seconds")
    stage = "friend" if rel["relationship_stage"] == "stranger" else rel["relationship_stage"]
    new_aff = min(100, int(rel["affinity"] or INITIAL_AFFINITY) + 3)
    first_met = rel["first_met_date"] or ev_date
    conn.execute(
        "UPDATE character_relationships SET relationship_stage = ?, affinity = ?, first_met_date = ?, updated_at = ? WHERE id = ?",
        (stage, new_aff, first_met, now, rel["id"]),
    )


def on_zattana_befriended(conn: sqlite3.Connection, career_id: int, player_id: Optional[int] = None) -> None:
    """Backward-compatible wrapper."""
    pid = player_id if player_id is not None else get_zattana_player_id(conn, career_id)
    if pid:
        on_secret_character_befriended(conn, career_id, pid)


def maybe_trigger_proactive_messages(
    conn: sqlite3.Connection,
    career_id: int,
    iso_date: str,
    rng: Optional[random.Random] = None,
    event_context: Optional[dict] = None,
) -> list[dict]:
    """
    Gradually makes Zattana (and unlocked 4nto) proactively initiate conversations over time!
    Called on `advance_day` and after tournaments. Marks new messages `is_read = 0` so the UI
    can show a discreet unread notification badge.
    """
    r = rng or random.Random()
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return []
    user = conn.execute(
        "SELECT name, main_legend, overall, elo_1v1, region FROM players WHERE id = ?",
        (career["user_player_id"],),
    ).fetchone()
    if not user:
        return []

    rels = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ?",
        (career_id,),
    ).fetchall()
    now = datetime.now().isoformat(timespec="seconds")
    sent_list: list[dict] = []

    for rel in rels:
        pid = int(rel["player_id"])
        char_key = str(rel["character_key"])
        c_row = conn.execute(
            "SELECT id, name, main_legend, equipped_skin_id, overall FROM players WHERE id = ?",
            (pid,),
        ).fetchone()
        if not c_row:
            continue

        # Anti-spam: never stack more than 3 unread messages from the same character
        unread_cnt = conn.execute(
            "SELECT COUNT(*) FROM character_chat_messages WHERE relationship_id = ? AND sender = 'npc' AND is_read = 0",
            (rel["id"],),
        ).fetchone()[0]
        if unread_cnt >= 3:
            continue

        # Check days since last message / last proactive message
        last_msg = conn.execute(
            "SELECT event_date FROM character_chat_messages WHERE relationship_id = ? ORDER BY id DESC LIMIT 1",
            (rel["id"],),
        ).fetchone()
        days_since_proactive = _days_between(rel["last_proactive_date"], iso_date)
        days_since_any_msg = _days_between(last_msg["event_date"] if last_msg else None, iso_date)
        days_since_met = max(0, _days_between(rel["first_met_date"], iso_date))

        is_camp_event = bool(event_context and event_context.get("type") == "tournament")
        if is_camp_event:
            if days_since_proactive < 1:
                continue
            # Only react to camps if at least somewhat acquainted or high placement
            placement = int(event_context.get("placement") or 99)
            if rel["relationship_stage"] == "stranger" and placement > 8:
                continue
        else:
            # Normal daily check: gradually initiate every ~4-7 days (sooner if close/dating, slower if stranger)
            if rel["relationship_stage"] == "stranger":
                # First subtle icebreaker after 5+ days into the career, then every 8+ days
                if days_since_met < 5 or days_since_proactive < 8 or days_since_any_msg < 5:
                    continue
                chance = 0.22
            elif rel["is_dating"]:
                if days_since_proactive < 3 or days_since_any_msg < 2:
                    continue
                chance = 0.38
            else:
                if days_since_proactive < 4 or days_since_any_msg < 3:
                    continue
                chance = 0.28
            if r.random() > chance:
                continue

        uname = user["name"]
        c_name = _strip_org_tag(c_row["name"])
        leg_disp = _character_display_legend(c_row)
        is_dating = bool(rel["is_dating"])
        is_duo = bool(rel["secret_potential_unlocked"])
        in_org = _is_character_in_user_org(conn, career_id, pid)

        if is_camp_event:
            t_name = str(event_context.get("tournament_name") or "o campeonato")
            pl = int(event_context.get("placement") or 99)
            if pl == 1:
                msg = (
                    f"CAMPEÃO DO {t_name.upper()}!! 🏆💖 Eu sabia que você ia levar essa, {uname}! "
                    f"Bora comemorar hoje quando você sair do PC?!"
                    if is_dating
                    else f"CARAMBA {uname}, #1 no {t_name}!! 🏆🔥 Jogou demais hoje — seu {user['main_legend']} tava imparável na chave!"
                )
            elif pl <= 8:
                msg = (
                    f"Top {pl} no {t_name}, {uname}! ✨ Orgulho demais de você — cada camp você tá chegando mais forte!"
                    if is_dating
                    else f"Opa, Top {pl} no {t_name}! 👏 Vi seu resultado na bracket, boa demais! Como você sentiu as partidas?"
                )
            else:
                msg = (
                    f"Ei {uname}, vi que o {t_name} foi puxado (#{pl})... não esquenta a cabeça não, tá? 💜 "
                    f"Qualquer coisa a gente revisa os VODs juntos amanhã!"
                    if is_dating
                    else f"Eae {uname}, vi a chave do {t_name}. Faz parte ter uns dias difíceis em bracket — bora treinar umas partidas depois?"
                )
        elif is_dating:
            pool = [
                f"Oii amor 💖 passei só pra saber como tá sua energia ({career['energy']}%) hoje! Não vai varar a madrugada spamando Ranked sem descansar, hein?",
                f"Tava aqui treinando uns combos de {leg_disp} e lembrei de você ✨ Vamos sair pra tomar um café depois do treino hoje?",
                f"Vi seu ELO batendo {user['elo_1v1']} na ladder de {career['region']} 👀🔥 Meu pro player favorito continua amassando!",
            ]
            if in_org:
                pool.append(f"Já deixei a rotina da nossa ORG certinha hoje pra você focar 100% no treino ⚡💜 Me chama quando quiser jogar uma!")
            msg = r.choice(pool)
        elif is_duo:
            pool = [
                f"Eae {uname}! Tava aquecendo minha {leg_disp} aqui ({c_row['overall']} OVR agora!) — bora puxar umas 2v2 hoje pra subir nossa química? 🔥",
                f"Ei {uname}, assisti uns VODs de 2v2 hoje e pensei num follow-up novo com seu {user['main_legend']}! Me chama quando for jogar!",
                f"Saudades de amassar uma fila 2v2 contigo, {uname} 👀✨ Quando tiver com energia boa, bora puxar!",
            ]
            msg = r.choice(pool)
        elif rel["relationship_stage"] == "friend":
            pool = [
                f"Oii {uname}! Vi que você tá com {user['elo_1v1']} ELO na {career['region']} 👀 Tá grindando forte essa semana hein!",
                f"Eae {uname}! Tava treinando uns strings novos de {leg_disp} aqui. Como tão os preparativos pros próximos camps?",
                f"Oi {uname}! Sumiu do chat hein 😄 Passando só pra dar um salve e ver como tá sua temporada!",
            ]
            msg = r.choice(pool)
        else:
            # First subtle organic message from stranger!
            if char_key == ZATTANA_KEY:
                msg = (
                    f"Oii {uname}! Vi seu nick subindo na ladder de {career['region']} e achei seu estilo de {user['main_legend']} muito daora 👀 "
                    f"Eu jogo de Chun-Li (Wu Shang) — se quiser trocar ideia ou testar uma 2v2 qualquer dia, tô por aqui!"
                )
            else:
                msg = (
                    f"Salve {uname}! Te vi na fila de {career['region']} esses dias 👀 "
                    f"Bora trocar uma ideia qualquer hora ou testar uma 2v2 de {leg_disp} + {user['main_legend']}!"
                )

        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
            VALUES (?, ?, 'npc', ?, 'local', 0, ?, ?)
            """,
            (career_id, rel["id"], msg, iso_date, now),
        )
        conn.execute(
            "UPDATE character_relationships SET last_proactive_date = ?, updated_at = ? WHERE id = ?",
            (iso_date, now, rel["id"]),
        )
        sent_list.append({"character_key": char_key, "name": c_name, "content": msg})

    return sent_list


def list_active_secret_bonds_for_dashboard(conn: sqlite3.Connection, career_id: int) -> list[dict]:
    """Returns compact cards for active secret-protocol bonds (with unread proactive message counts!)."""
    rows = conn.execute(
        """
        SELECT cr.id, cr.character_key, cr.player_id, cr.relationship_stage, cr.affinity,
               cr.is_dating, cr.secret_potential_unlocked,
               p.name, p.main_legend, p.equipped_skin_id, p.overall, p.potential,
               (SELECT COUNT(*) FROM character_chat_messages m
                WHERE m.relationship_id = cr.id AND m.sender = 'npc' AND m.is_read = 0) AS unread_count
        FROM character_relationships cr
        JOIN players p ON p.id = cr.player_id
        WHERE cr.career_id = ?
          AND (
              cr.is_dating = 1
              OR cr.secret_potential_unlocked = 1
              OR cr.relationship_stage != 'stranger'
              OR cr.character_key != ?
              OR EXISTS (SELECT 1 FROM character_chat_messages m WHERE m.relationship_id = cr.id AND m.sender = 'npc' AND m.is_read = 0)
          )
        ORDER BY cr.is_dating DESC, unread_count DESC, cr.affinity DESC, cr.id ASC
        """,
        (career_id, ZATTANA_KEY),
    ).fetchall()

    out = []
    for r in rows:
        in_org = _is_character_in_user_org(conn, career_id, int(r["player_id"]))
        out.append({
            "character_key": r["character_key"],
            "player_id": int(r["player_id"]),
            "name": r["name"],
            "main_legend": r["main_legend"],
            "equipped_skin_id": r["equipped_skin_id"],
            "legend_portrait": resolve_player_portrait(r["main_legend"], r["equipped_skin_id"]),
            "overall": int(r["overall"]),
            "potential": int(r["potential"]),
            "relationship_stage": r["relationship_stage"],
            "affinity": int(r["affinity"]),
            "is_dating": bool(r["is_dating"]),
            "secret_potential_unlocked": bool(r["secret_potential_unlocked"]),
            "org_energy_buff": in_org,
            "org_energy_bonus": SECRET_ORG_ENERGY_BONUS_DAILY if in_org else 0,
            "unread_count": int(r["unread_count"] or 0),
        })
    return out


def get_character_relationship_summary(
    conn: sqlite3.Connection,
    career_id: int,
    character_key: str = ZATTANA_KEY,
    mark_read: bool = True,
) -> Optional[dict]:
    """Returns full relationship state + chat history + cooldowns + Gemini config for Zattana OR unlocked 4nto."""
    if character_key == ZATTANA_KEY:
        ensure_zattana_in_career(conn, career_id)

    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, character_key),
    ).fetchone()
    if not rel:
        return None

    pid = int(rel["player_id"])
    c_p = conn.execute(
        """
        SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
        FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ?
        """,
        (pid,),
    ).fetchone()
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not c_p or not career:
        return None

    uid = int(career["user_player_id"])
    user = conn.execute("SELECT name, overall, potential FROM players WHERE id = ?", (uid,)).fetchone()
    today_iso = career["career_date"] or "2026-01-05"

    unread_before = int(
        conn.execute(
            "SELECT COUNT(*) FROM character_chat_messages WHERE relationship_id = ? AND sender = 'npc' AND is_read = 0",
            (rel["id"],),
        ).fetchone()[0]
    )
    if mark_read and unread_before > 0:
        conn.execute(
            "UPDATE character_chat_messages SET is_read = 1 WHERE relationship_id = ? AND is_read = 0",
            (rel["id"],),
        )

    is_friend = bool(
        conn.execute("SELECT 1 FROM friends WHERE career_id = ? AND player_id = ?", (career_id, pid)).fetchone()
    )
    duo_row = conn.execute(
        """
        SELECT id, elo_2v2, chemistry, is_camp_duo, is_active FROM duos
        WHERE career_id = ? AND is_active = 1
          AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
        ORDER BY is_camp_duo DESC, id DESC LIMIT 1
        """,
        (career_id, uid, pid, pid, uid),
    ).fetchone()
    in_user_org = _is_character_in_user_org(conn, career_id, pid)

    msgs = [
        dict(m)
        for m in conn.execute(
            """
            SELECT id, sender, content, powered_by, is_read, event_date, created_at
            FROM character_chat_messages
            WHERE relationship_id = ?
            ORDER BY id ASC LIMIT 80
            """,
            (rel["id"],),
        ).fetchall()
    ]

    # Auto-seed a welcoming greeting the very first time the user opens her chat
    if not msgs:
        now = datetime.now().isoformat(timespec="seconds")
        u_name = user["name"] if user else "você"
        leg_disp = _character_display_legend(c_p)
        greeting = (
            f"Oii {u_name}! Vi seu nick subindo na ladder de {career['region']} e fiquei curiosa 👀 "
            f"Eu jogo de {leg_disp} — se um dia quiser testar uma 2v2 comigo ou só trocar ideia fora dos camps, tô por aqui!"
            if character_key == ZATTANA_KEY
            else f"Salve {u_name}! 👀 Que surpresa ver você puxando papo por aqui! "
            f"Tô no grind firme de {leg_disp} na {career['region']} — bora conversar ou marcar uns jogos juntos!"
        )
        cur = conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
            VALUES (?, ?, 'npc', ?, 'local', 1, ?, ?)
            """,
            (career_id, rel["id"], greeting, today_iso, now),
        )
        msgs.append({
            "id": cur.lastrowid,
            "sender": "npc",
            "content": greeting,
            "powered_by": "local",
            "is_read": 1,
            "event_date": today_iso,
            "created_at": now,
        })

    affinity = int(rel["affinity"] or INITIAL_AFFINITY)
    is_dating = bool(rel["is_dating"])
    secret_unlocked = bool(rel["secret_potential_unlocked"])
    first_met = rel["first_met_date"] or today_iso
    days_met = max(0, _days_between(first_met, today_iso))

    days_since_hangout = _days_between(rel["last_interaction_date"], today_iso)
    hangout_cooldown_left = max(0, HANGOUT_COOLDOWN_DAYS - days_since_hangout) if rel["last_interaction_date"] else 0

    days_since_gift = _days_between(rel["last_gift_date"], today_iso)
    gift_cooldown_left = max(0, GIFT_COOLDOWN_DAYS - days_since_gift) if rel["last_gift_date"] else 0

    min_confess_aff = CONFESS_MIN_AFFINITY_DUO if secret_unlocked else CONFESS_MIN_AFFINITY_NO_DUO
    can_confess = (not is_dating) and (affinity >= min_confess_aff) and (days_met >= CONFESS_MIN_DAYS_MET)

    stage_labels = {
        "stranger": "Conhecida",
        "friend": "Amiga Próxima",
        "duo_spark": "Sintonia Especial ✨",
        "girlfriend": "Namorada 💖",
    }

    target_ovr = max(int(rel["base_overall"] or c_p["overall"]), min(99, int(user["overall"]))) if user else int(c_p["overall"])
    target_pot = max(int(rel["base_potential"] or c_p["potential"]), target_ovr, min(99, int(user["potential"]))) if user else int(c_p["potential"])

    return {
        "id": rel["id"],
        "character_key": character_key,
        "player_id": pid,
        "name": c_p["name"],
        "display_name": _strip_org_tag(c_p["name"]),
        "main_legend": c_p["main_legend"],
        "display_legend": _character_display_legend(c_p),
        "equipped_skin_id": c_p["equipped_skin_id"],
        "legend_portrait": resolve_player_portrait(c_p["main_legend"], c_p["equipped_skin_id"]),
        "overall": int(c_p["overall"]),
        "potential": int(c_p["potential"]),
        "target_overall": target_ovr,
        "target_potential": target_pot,
        "elo_1v1": int(c_p["elo_1v1"]),
        "org_name": c_p["org_name"],
        "relationship_stage": rel["relationship_stage"],
        "stage_label": stage_labels.get(rel["relationship_stage"], "Conhecida"),
        "affinity": affinity,
        "secret_potential_unlocked": secret_unlocked,
        "is_dating": is_dating,
        "dating_since_date": rel["dating_since_date"],
        "first_met_date": first_met,
        "days_met": days_met,
        "is_friend": is_friend,
        "is_duo": bool(duo_row),
        "in_user_org": in_user_org,
        "org_energy_bonus": SECRET_ORG_ENERGY_BONUS_DAILY if in_user_org else 0,
        "acted_today": hangout_cooldown_left > 0,
        "hangout_cooldown_left": hangout_cooldown_left,
        "gift_cooldown_left": gift_cooldown_left,
        "gift_cost": int(GIFT_COST_USD),
        "can_confess": can_confess,
        "confess_min_affinity": min_confess_aff,
        "confess_min_days": CONFESS_MIN_DAYS_MET,
        "unread_count": 0 if mark_read else unread_before,
        "gemini": get_gemini_config_public(),
        "messages": msgs,
    }


def get_zattana_relationship_summary(conn: sqlite3.Connection, career_id: int, mark_read: bool = True) -> Optional[dict]:
    return get_character_relationship_summary(conn, career_id, ZATTANA_KEY, mark_read=mark_read)


def _build_character_system_prompt(conn: sqlite3.Connection, career_id: int, rel: sqlite3.Row) -> str:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute(
        """
        SELECT p.*, o.name AS org_name
        FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ?
        """,
        (career["user_player_id"],),
    ).fetchone()
    c_p = conn.execute(
        """
        SELECT p.*, o.name AS org_name
        FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ?
        """,
        (rel["player_id"],),
    ).fetchone()
    last_t = conn.execute(
        """
        SELECT t.name, te.final_placement, t.mode
        FROM tournament_entries te
        JOIN tournaments t ON t.id = te.tournament_id
        LEFT JOIN duos d ON d.id = te.duo_id
        WHERE t.career_id = ? AND te.final_placement IS NOT NULL
          AND (te.player_id = ? OR d.player1_id = ? OR d.player2_id = ?)
        ORDER BY t.id DESC LIMIT 1
        """,
        (career_id, user["id"], user["id"], user["id"]),
    ).fetchone()
    in_same_org = _is_character_in_user_org(conn, career_id, int(rel["player_id"]))
    char_key = str(rel["character_key"])
    c_name = _strip_org_tag(c_p["name"])
    leg_disp = _character_display_legend(c_p)

    stage_desc = {
        "stranger": "Vocês ainda estão se conhecendo no cenário competitivo. Seja simpática, espirituosa, leve, natural — sem se apaixonar rápido demais, conquistando confiança aos poucos.",
        "friend": "Vocês são amigos no Brawlhalla. Seja divertida, provoca um pouco sobre ELO/gameplay e demonstra interesse genuíno, mas mantendo o ritmo natural de quem ainda está construindo intimidade.",
        "duo_spark": "Vocês formaram dupla 2v2 e há uma sintonia crescendo aos poucos entre vocês! Você sente que jogar ao lado dele está fazendo seu jogo evoluir gradualmente. Misture foco competitivo com carinho sutil.",
        "girlfriend": f"Depois de muito tempo juntos e afinidade conquistada, você é oficialmente a NAMORADA de {user['name']} (desde {rel['dating_since_date'] or career['career_date']})! Seja afetuosa, parceira de vida e de jogo, torça pelos camps dele e brinque com carinho.",
    }.get(rel["relationship_stage"], "Seja simpática e natural.")

    last_camp_txt = (
        f"Último campeonato de {user['name']}: #{last_t['final_placement']} lugar no {last_t['name']} ({last_t['mode']})."
        if last_t
        else "Ele ainda está se preparando para os próximos campeonatos do circuito."
    )

    persona_intro = (
        f"Você é Zattana, uma pro player carismática de Brawlhalla (main Wu Shang com Crossover Chun-Li — Manoplas e Lança) no universo do jogo Pro Brawlhalla Career.\n"
        if char_key == ZATTANA_KEY
        else f"Você é {c_name}, uma pro player talentosa e super respeitada do cenário BRZ de Brawlhalla (main {leg_disp} — {c_p['weapon1']} e {c_p['weapon2']}) no universo do jogo Pro Brawlhalla Career.\n"
    )

    return (
        f"{persona_intro}"
        f"Responda SEMPRE em Português do Brasil natural, jovem, expressivo e humano (2 a 4 frases curtas, sem parecer robô e sem quebrar a quarta parede).\n\n"
        f"CONTEXTO ATUAL DA CARREIRA:\n"
        f"- Jogador (usuário): {user['name']} | Região: {career['region']} | Main: {user['main_legend']} | OVR: {user['overall']} | ELO 1v1: {user['elo_1v1']}\n"
        f"- Data atual no jogo: {career['career_date']} | Energia do jogador: {career['energy']}% | ORG do jogador: {user['org_name'] or 'Free Agent'}\n"
        f"- Seu status ({c_name}): Main {leg_disp} | OVR: {c_p['overall']} | POT: {c_p['potential']} | "
        f"Potencial Oculto de Duo: {'DESPERTADO (seu OVR cresce gradualmente com ele!)' if rel['secret_potential_unlocked'] else 'ainda adormecido'}\n"
        f"- Na mesma ORG: {'SIM (você cuida do clima/rotina e a energia dele recupera bem mais rápido!)' if in_same_org else 'Não'}\n"
        f"- Afinidade: {rel['affinity']}/100 | Relacionamento: {rel['relationship_stage']}\n"
        f"- {last_camp_txt}\n\n"
        f"DIRETRIZ DE PERSONALIDADE:\n{stage_desc}"
    )


def _call_gemini_reply(
    api_key: str,
    model: str,
    system_prompt: str,
    history: list[dict],
    user_text: str,
) -> Optional[str]:
    """Calls Google Gemini REST API using httpx (zero extra SDK dependencies, PyInstaller-safe!)."""
    contents = []
    for h in history[-12:]:
        if h["sender"] == "system":
            continue
        role = "user" if h["sender"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": h["content"]}]})
    contents.append({"role": "user", "parts": [{"text": user_text}]})

    payload = {
        "system_instruction": {"parts": [{"text": system_prompt}]},
        "contents": contents,
        "generationConfig": {
            "temperature": 0.85,
            "maxOutputTokens": 260,
        },
    }

    models_to_try = [model]
    if model != FALLBACK_GEMINI_MODEL:
        models_to_try.append(FALLBACK_GEMINI_MODEL)

    for mdl in models_to_try:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{mdl}:generateContent?key={api_key}"
        try:
            with httpx.Client(timeout=18.0) as client:
                resp = client.post(url, json=payload)
            if resp.status_code != 200:
                continue
            data = resp.json()
            cands = data.get("candidates") or []
            if not cands:
                continue
            parts = (cands[0].get("content") or {}).get("parts") or []
            text = "".join(str(p.get("text") or "") for p in parts).strip()
            if text:
                return text
        except Exception:
            continue
    return None


def _local_character_reply(
    conn: sqlite3.Connection,
    career_id: int,
    rel: sqlite3.Row,
    user_text: str,
) -> str:
    """Rich context-aware local PT-BR persona engine (supports Zattana/Chun-Li AND 4nto/Imugi!)."""
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT name, main_legend, overall, elo_1v1 FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    c_p = conn.execute("SELECT name, main_legend, equipped_skin_id, weapon1, weapon2, overall FROM players WHERE id = ?", (rel["player_id"],)).fetchone()
    in_org = _is_character_in_user_org(conn, career_id, int(rel["player_id"]))
    is_dating = bool(rel["is_dating"])
    is_duo_unlocked = bool(rel["secret_potential_unlocked"])
    affinity = int(rel["affinity"] or INITIAL_AFFINITY)
    char_key = str(rel["character_key"])
    leg_disp = _character_display_legend(c_p)
    weapons_txt = f"{c_p['weapon1']} + {c_p['weapon2']}"
    low = user_text.lower()
    uname = user["name"]

    pet = random.choice(["amor", "meu bem", "vida", uname]) if is_dating else uname

    if any(k in low for k in ("amo", "gosto de você", "gosto de vc", "namor", "linda", "saudade", "beijo", "coração", "coracao", "paix")):
        if is_dating:
            return random.choice([
                f"Awnn {pet} 💖 você sabe exatamente como me deixar boba né? Torço por você em cada partida e cada dia ao seu lado deixa esse circuito muito mais leve.",
                f"Também te amo demais, {uname}! 💖 Prometo continuar sendo sua maior fã na torcida e sua melhor {leg_disp} quando a gente entrar na 2v2!",
            ])
        if affinity >= 60:
            return (
                f"Ei {uname}, desse jeito você me deixa sem jeito 😳✨ Confesso que conversar e jogar contigo virou minha parte favorita da rotina... "
                f"continua assim que a gente tá construindo algo muito especial."
            )
        return (
            f"Haha calma aí, {uname}! 😳 Nem me pagou uns cafés direito ainda e já vem com esse papo? "
            f"Mas confesso que gostei... vamos com calma, ganha uns pontos comigo jogando e saindo mais vezes 😉"
        )

    if any(k in low for k in ("duo", "2v2", "parceir", "comp", "jogar junto", "chun", "wu shang", "imugi", "barraza")):
        if is_duo_unlocked:
            return (
                f"Nossa sintonia na 2v2 tá evoluindo cada vez mais, {pet}! Com minha {leg_disp} ({c_p['overall']} OVR agora) "
                f"encaixando {weapons_txt} com seu {user['main_legend']}, cada sessão juntos deixa a gente mais perigoso 🔥"
            )
        return (
            f"Se você me chamar pra fechar duo 2v2, eu topo na hora! De {leg_disp} ({weapons_txt}) "
            f"tenho certeza que jogando juntos a gente vai evoluir absurdos no ritmo da temporada 😉🔥"
        )

    if any(k in low for k in ("camp", "torneio", "bcx", "seasonal", "midseason", "final", "titulo", "título")):
        if is_dating:
            return (
                f"Foco total nesse camp, {pet}! Respira fundo, confia no seu {user['main_legend']} ({user['overall']} OVR) "
                f"que eu vou estar acompanhando cada round da chave. Quando acabar a gente sai pra comemorar! 🏆💖"
            )
        return (
            f"Tô de olho na chave dos próximos camps! Com seu ELO em {user['elo_1v1']}, se você encaixar bem o neutral "
            f"dá pra buscar Top 8 — ou até o título! Me conta depois como foi cada fase!"
        )

    if any(k in low for k in ("org", "time", "guilda", "energia", "cansad", "descans")):
        if in_org:
            return (
                f"Estar na mesma ORG que você faz toda diferença, {pet}! Já deixei sua rotina organizada e o café pronto — "
                f"pode ver que sua energia tá recarregando bem mais rápido agora ⚡💜"
            )
        return (
            f"Ei, não se sobrecarrega treinando com {career['energy']}% de energia! Se um dia a gente jogar pela mesma ORG, "
            f"prometo ajudar a manter o clima leve e sua rotina muito mais saudável 😉"
        )

    if any(k in low for k in ("oi", "olá", "ola", "eae", "salve", "bom dia", "boa tarde", "boa noite", "tudo bem")):
        if is_dating:
            return random.choice([
                f"Oii {pet} 💖 Tudo ótimo por aqui, e ainda melhor agora que você mandou mensagem! Como tá a energia ({career['energy']}%) pros jogos de hoje?",
                f"Oi meu amor! Tava aqui aquecendo de {leg_disp} pensando em você. Bora subir uns ELOs hoje ou sair um pouco depois do treino?",
            ])
        return random.choice([
            f"Oii {uname}! Tudo ótimo por aqui 😄 Tava treinando uns strings de {leg_disp} no modo treino. E você, pronto pra grindar hoje?",
            f"Salve {uname}! Que bom que chamou ✨ Como tão as coisas na ladder ({user['elo_1v1']} ELO)?",
        ])

    if is_dating:
        return random.choice([
            f"Adoro quando você vem conversar comigo assim, {pet} 💖 Mesmo na correria de {career['region']}, sempre tenho tempo pra você. Me conta o que tá planejando pra essa temporada!",
            f"Você tá voando com esse {user['main_legend']} ({user['overall']} OVR), {pet}! Tô sempre aqui do seu lado — seja pra jogar 2v2, revisar VOD ou só desligar um pouco do jogo ✨",
            f"Haha concordo totalmente com você, {pet}! Aliás, já descansou direito hoje? Quero você 100% focado pra amassar nos próximos camps 💖",
        ])
    return random.choice([
        f"Curti demais saber disso, {uname}! Você tem uma visão bem diferente da maioria dos players daqui de {career['region']} — tô gostando de te conhecer melhor aos poucos ✨",
        f"Haha verdade! Jogando de {leg_disp} eu percebo o quanto mental e ritmo fazem diferença. A gente devia puxar mais umas partidas juntos qualquer dia desses 😉",
        f"Boa, {uname}! Se precisar de alguém pra treinar matchup contra {weapons_txt} ou só trocar ideia fora da fila, pode sempre mandar mensagem aqui!",
    ])


def send_character_chat_message(
    conn: sqlite3.Connection,
    career_id: int,
    message: str,
    character_key: str = ZATTANA_KEY,
) -> dict:
    """Sends a user message and generates a reply via Gemini API (or local PT-BR persona fallback).
    Slow affinity: +1 Affinity MAX ONCE per in-game day from chatting!"""
    clean = (message or "").strip()
    if not clean:
        raise ValueError("Digite uma mensagem para conversar.")
    if len(clean) > 600:
        clean = clean[:600]

    if character_key == ZATTANA_KEY:
        ensure_zattana_in_career(conn, career_id)

    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, character_key),
    ).fetchone()
    if not rel:
        raise ValueError("Personagem não desbloqueada para conversa.")

    career = conn.execute("SELECT career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    ev_date = career["career_date"] if career else "2026-01-05"
    now = datetime.now().isoformat(timespec="seconds")

    # Fetch recent history BEFORE inserting the new message
    history = [
        dict(r)
        for r in conn.execute(
            "SELECT sender, content FROM character_chat_messages WHERE relationship_id = ? ORDER BY id DESC LIMIT 14",
            (rel["id"],),
        ).fetchall()
    ]
    history.reverse()

    u_cur = conn.execute(
        """
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
        VALUES (?, ?, 'user', ?, 'user', 1, ?, ?)
        """,
        (career_id, rel["id"], clean, ev_date, now),
    )

    api_key, model, _ = _resolve_gemini_credentials()
    reply_text: Optional[str] = None
    powered_by = "local"
    if api_key:
        sys_prompt = _build_character_system_prompt(conn, career_id, rel)
        reply_text = _call_gemini_reply(api_key, model, sys_prompt, history, clean)
        if reply_text:
            powered_by = "gemini"

    if not reply_text:
        reply_text = _local_character_reply(conn, career_id, rel, clean)
        powered_by = "local"

    r_cur = conn.execute(
        """
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
        VALUES (?, ?, 'npc', ?, ?, 1, ?, ?)
        """,
        (career_id, rel["id"], reply_text, powered_by, ev_date, now),
    )

    # Mark any prior unread proactive messages as read since user is actively chatting!
    conn.execute(
        "UPDATE character_chat_messages SET is_read = 1 WHERE relationship_id = ? AND is_read = 0",
        (rel["id"],),
    )

    # SLOW Affinity: +1 at most ONCE per in-game day from chat!
    today_user_msgs = conn.execute(
        "SELECT COUNT(*) FROM character_chat_messages WHERE relationship_id = ? AND sender = 'user' AND event_date = ?",
        (rel["id"], ev_date),
    ).fetchone()[0]
    aff_gain = 1 if today_user_msgs == 1 else 0
    new_aff = min(100, int(rel["affinity"] or INITIAL_AFFINITY) + aff_gain)
    new_stage = "friend" if (rel["relationship_stage"] == "stranger" and new_aff >= 12) else rel["relationship_stage"]
    first_met = rel["first_met_date"] or ev_date
    conn.execute(
        "UPDATE character_relationships SET relationship_stage = ?, affinity = ?, first_met_date = ?, updated_at = ? WHERE id = ?",
        (new_stage, new_aff, first_met, now, rel["id"]),
    )

    summary = get_character_relationship_summary(conn, career_id, character_key, mark_read=True)
    return {
        "ok": True,
        "powered_by": powered_by,
        "affinity_gained": aff_gain,
        "user_message": {"id": u_cur.lastrowid, "sender": "user", "content": clean, "event_date": ev_date, "created_at": now},
        "reply_message": {"id": r_cur.lastrowid, "sender": "npc", "content": reply_text, "powered_by": powered_by, "event_date": ev_date, "created_at": now},
        "relationship": summary,
    }


def send_zattana_chat_message(conn: sqlite3.Connection, career_id: int, message: str) -> dict:
    return send_character_chat_message(conn, career_id, message, ZATTANA_KEY)


def perform_character_interaction(
    conn: sqlite3.Connection,
    career_id: int,
    action: str,
    character_key: str = ZATTANA_KEY,
) -> dict:
    """
    Executes a special Life / Romance interaction with Zattana OR unlocked 4nto (SLOW, hard-earned Affinity!):
      - 'coffee_date': Sair juntos (+3 Afinidade, +8 Moral, +6 Energia | cooldown 3 dias)
      - 'private_sparring': Treino Privado (+2 Afinidade, +4 Química Duo, +XP + evolução gradual de Duo | cooldown 3 dias)
      - 'watch_vods': Assistir Finals Juntos (+2 Afinidade, +6 Moral, +2 Forma | cooldown 3 dias)
      - 'send_gift': Presente Especial (USD 600, +4 Afinidade, +5 Moral | cooldown 7 dias)
      - 'confess': Pedir em Namoro (exige Afinidade 85+ com Duo / 92+ sem Duo E >= 21 dias se conhecendo!)
    """
    if character_key == ZATTANA_KEY:
        ensure_zattana_in_career(conn, career_id)

    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, character_key),
    ).fetchone()
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not rel or not career:
        raise ValueError("Relacionamento não encontrado.")

    pid = int(rel["player_id"])
    c_p = conn.execute("SELECT * FROM players WHERE id = ?", (pid,)).fetchone()
    if not c_p:
        raise ValueError("Jogadora não encontrada.")

    uid = int(career["user_player_id"])
    today_iso = career["career_date"] or "2026-01-05"
    now = datetime.now().isoformat(timespec="seconds")
    affinity = int(rel["affinity"] or INITIAL_AFFINITY)
    is_dating = bool(rel["is_dating"])
    secret_unlocked = bool(rel["secret_potential_unlocked"])
    first_met = rel["first_met_date"] or today_iso
    days_met = max(0, _days_between(first_met, today_iso))
    c_name = _strip_org_tag(c_p["name"])
    leg_disp = _character_display_legend(c_p)

    if action == "confess":
        if is_dating:
            return {
                "ok": True,
                "action": action,
                "message": "Vocês já estão namorando! 💖",
                "relationship": get_character_relationship_summary(conn, career_id, character_key, mark_read=True),
            }
        min_req = CONFESS_MIN_AFFINITY_DUO if secret_unlocked else CONFESS_MIN_AFFINITY_NO_DUO
        if affinity < min_req or days_met < CONFESS_MIN_DAYS_MET:
            missing = []
            if affinity < min_req:
                missing.append(f"Afinidade {affinity}/{min_req}")
            if days_met < CONFESS_MIN_DAYS_MET:
                missing.append(f"{days_met}/{CONFESS_MIN_DAYS_MET} dias se conhecendo")
            raise ValueError(
                f"Ainda é cedo para pedir {c_name} em namoro! Conquiste a confiança dela aos poucos ({' • '.join(missing)})."
            )
        new_aff = min(100, affinity + 10)
        conn.execute(
            """
            UPDATE character_relationships
            SET is_dating = 1, relationship_stage = 'girlfriend',
                dating_since_date = ?, affinity = ?, updated_at = ?
            WHERE id = ?
            """,
            (today_iso, new_aff, now, rel["id"]),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO friends (
                career_id, player_id, friendship_level, games_played_together,
                is_online_today, status_text, online_refreshed_date, wants_2v2_today, added_date
            ) VALUES (?, ?, 5, 0, 1, 'Online • Com você 💖', ?, 0, ?)
            """,
            (career_id, pid, today_iso, today_iso),
        )
        conn.execute(
            "UPDATE friends SET friendship_level = MAX(friendship_level, 5), status_text = 'Online • Com você 💖' WHERE career_id = ? AND player_id = ?",
            (career_id, pid),
        )
        conn.execute(
            """
            UPDATE duos SET chemistry = MIN(100, chemistry + 12)
            WHERE career_id = ? AND is_active = 1
              AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
            """,
            (career_id, uid, pid, pid, uid),
        )
        conn.execute("UPDATE careers SET morale = 100, energy = MIN(100, energy + 10) WHERE id = ?", (career_id,))
        reply = (
            "Depois de todo esse tempo juntos... eu achei que você nunca ia perguntar!! 😳💖 É CLARO que eu aceito! "
            "Você conquistou minha confiança de verdade — dentro e fora do Brawlhalla. "
            "Agora é oficial: tô do seu lado pra tudo nessa carreira e na vida!"
        )
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
            VALUES (?, ?, 'system', ?, 'local', 1, ?, ?)
            """,
            (career_id, rel["id"], f"💖 VOCÊS ESTÃO NAMORANDO! {c_name} agora é oficialmente sua namorada!", today_iso, now),
        )
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
            VALUES (?, ?, 'npc', ?, 'local', 1, ?, ?)
            """,
            (career_id, rel["id"], reply, today_iso, now),
        )
        return {
            "ok": True,
            "action": action,
            "message": f"💖 {c_name} aceitou! Vocês agora estão namorando (+10 Afinidade, Moral 100%)!",
            "relationship": get_character_relationship_summary(conn, career_id, character_key, mark_read=True),
        }

    # Check multi-day cooldowns so affinity builds gradually over real career time!
    if action == "send_gift":
        days_since_gift = _days_between(rel["last_gift_date"], today_iso)
        if rel["last_gift_date"] and days_since_gift < GIFT_COOLDOWN_DAYS:
            rem = GIFT_COOLDOWN_DAYS - days_since_gift
            raise ValueError(f"Espere mais {rem} dia(s) para enviar outro presente para {c_name}.")
        if float(career["cash"] or 0) < GIFT_COST_USD:
            raise ValueError(f"Saldo insuficiente para enviar um presente especial (USD {int(GIFT_COST_USD)}).")
        conn.execute(
            "UPDATE careers SET cash = ROUND(cash - ?, 2), morale = MIN(100, morale + 5) WHERE id = ?",
            (GIFT_COST_USD, career_id),
        )
        aff_gain = 4
        sys_txt = f"🎁 Você enviou um presente especial para {c_name} (-USD {int(GIFT_COST_USD)}, +{aff_gain} Afinidade, +5 Moral)."
        npc_txt = (
            "MENTIRA que você lembrou disso!! 🥺🎁💖 Obrigada meu amor, eu amei MUITO mesmo!"
            if is_dating
            else "Nossa, sério isso?! 🥺🎁 Você não precisava, mas eu adorei o cuidado! Obrigada de coração!"
        )
        new_last_interaction = rel["last_interaction_date"]
        new_last_gift = today_iso
    else:
        days_since_hang = _days_between(rel["last_interaction_date"], today_iso)
        if rel["last_interaction_date"] and days_since_hang < HANGOUT_COOLDOWN_DAYS:
            rem = HANGOUT_COOLDOWN_DAYS - days_since_hang
            raise ValueError(f"Espere mais {rem} dia(s) para convidar {c_name} para outra atividade especial!")

        if action == "coffee_date":
            cost = 40.0 if float(career["cash"] or 0) >= 40.0 else 0.0
            conn.execute(
                "UPDATE careers SET cash = ROUND(cash - ?, 2), morale = MIN(100, morale + 8), energy = MIN(100, energy + 6) WHERE id = ?",
                (cost, career_id),
            )
            aff_gain = 3
            sys_txt = f"☕ Vocês saíram juntos para tomar café e desligar um pouco dos camps (+{aff_gain} Afinidade, +8 Moral, +6 Energia)."
            npc_txt = (
                "Amei demais nosso encontro hoje 💖 Sério, sair com você recarrega todas as minhas energias!"
                if is_dating
                else "Nossa, que tarde boa! Fazia tempo que eu não dava tanta risada fora do PC ☕✨ Vamos repetir outro dia!"
            )
        elif action == "private_sparring":
            from app.engine.meta_2v2 import award_player_stat_xp
            award_player_stat_xp(conn, uid, {"neutral": 12.0, "mental": 10.0})
            conn.execute(
                """
                UPDATE duos SET chemistry = MIN(100, chemistry + 4)
                WHERE career_id = ? AND is_active = 1
                  AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                """,
                (career_id, uid, pid, pid, uid),
            )
            aff_gain = 2
            # Gradual hidden Duo Potential training boost (+1 OVR / +1 POT step if unlocked & below user!)
            growth_ev = progress_secret_duo_growth(conn, career_id, character_key=character_key, trigger="sparring")
            extra_txt = (
                f" • {c_name} evoluiu para {growth_ev[0]['new_overall']}/{growth_ev[0]['new_potential']}!"
                if growth_ev
                else ""
            )
            sys_txt = f"🥋 Treino privado com {leg_disp} de {c_name} concluído (+{aff_gain} Afinidade, +XP Neutral/Mental, +4 Química 2v2{extra_txt})."
            npc_txt = f"Caramba, você leu meu jogo direitinho hoje! Treinar de {leg_disp} contigo sempre faz a gente evoluir junto 🔥"
        elif action == "watch_vods":
            conn.execute("UPDATE careers SET morale = MIN(100, morale + 6) WHERE id = ?", (career_id,))
            conn.execute("UPDATE players SET form = MIN(99, form + 2) WHERE id = ?", (uid,))
            aff_gain = 2
            sys_txt = f"🎬 Vocês assistiram VODs de Grand Finals juntos (+{aff_gain} Afinidade, +6 Moral, +2 Forma)."
            npc_txt = "Anotou aquele edgeguard do último jogo? A gente tem que testar isso juntos na próxima Ranked! 🎬✨"
        else:
            raise ValueError(f"Interação desconhecida: {action}")
        new_last_interaction = today_iso
        new_last_gift = rel["last_gift_date"]

    new_aff = min(100, affinity + aff_gain)
    new_stage = "friend" if (rel["relationship_stage"] == "stranger" and new_aff >= 12) else rel["relationship_stage"]
    conn.execute(
        """
        UPDATE character_relationships
        SET relationship_stage = ?, affinity = ?,
            last_interaction_date = ?, last_gift_date = ?,
            first_met_date = ?, updated_at = ?
        WHERE id = ?
        """,
        (new_stage, new_aff, new_last_interaction, new_last_gift, first_met, now, rel["id"]),
    )
    conn.execute(
        """
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
        VALUES (?, ?, 'system', ?, 'local', 1, ?, ?)
        """,
        (career_id, rel["id"], sys_txt, today_iso, now),
    )
    conn.execute(
        """
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, is_read, event_date, created_at)
        VALUES (?, ?, 'npc', ?, 'local', 1, ?, ?)
        """,
        (career_id, rel["id"], npc_txt, today_iso, now),
    )

    return {
        "ok": True,
        "action": action,
        "message": sys_txt,
        "relationship": get_character_relationship_summary(conn, career_id, character_key, mark_read=True),
    }


def perform_zattana_interaction(conn: sqlite3.Connection, career_id: int, action: str) -> dict:
    return perform_character_interaction(conn, career_id, action, ZATTANA_KEY)
