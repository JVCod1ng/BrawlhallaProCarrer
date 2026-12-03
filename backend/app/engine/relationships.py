"""
Secret Relationships, Life Interactions & Gemini-Powered NPC Chat Engine!
Foundation designed to scale for a massive future Living World Relationships & Life Update.

First Secret Character: **Zattana** (Main: Brynn | Initial OVR: 76 | Initial POT: 79)
  - Starts completely discreet as a Brynn main (76 OVR / 79 POT) in the player's home region.
  - Secret Duo Potential: Forming a Duo (Camp or Ranked 2v2) with Zattana awakens her Hidden Potential —
    her Overall & Potential dynamically mirror and grow alongside the user's Overall!
  - Secret Girlfriend Arc ("Namorada"): Befriending, playing together, chatting, and special life
    interactions build Affinity, unlocking the secret confession ("Pedir em Namoro") and dating status.
  - Custom Chat "Powered with Gemini": Uses Google Gemini REST API (when GEMINI_API_KEY or in-app key
    is configured) with live career context & memory, plus a rich context-aware Portuguese fallback engine
    so chat ALWAYS feels alive offline or without an API key.
  - Secret ORG Passive Buff: Having Zattana on the user's ORG speeds up daily Energy recovery (+12/day
    extra recovery & +45 on Rest instead of +32)!
"""

from __future__ import annotations

from datetime import datetime
import json
import os
from pathlib import Path
import random
import sqlite3
from typing import Optional

import httpx

from app.config import DATA_DIR
from app.data.legends import get_legend_info, legend_portrait_url

ZATTANA_KEY = "zattana"
ZATTANA_BH_ID = 999000777
ZATTANA_NAME = "Zattana"
ZATTANA_MAIN_LEGEND = "Brynn"
ZATTANA_SECONDARY_LEGEND = "Val"
ZATTANA_INITIAL_OVR = 76
ZATTANA_INITIAL_POT = 79
ZATTANA_ORG_ENERGY_BONUS_DAILY = 12
ZATTANA_ORG_ENERGY_BONUS_REST = 13  # Rest goes 32 -> 45

DEFAULT_GEMINI_MODEL = "gemini-2.5-flash"
FALLBACK_GEMINI_MODEL = "gemini-2.0-flash"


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
    Ensures the secret character Zattana (Brynn main, 76 OVR / 79 POT) exists in `career_id`
    in the user's home region, and has a corresponding `character_relationships` record.
    Idempotent & safe for both brand-new careers and existing saves!
    """
    career = conn.execute(
        "SELECT id, region, user_player_id, career_date FROM careers WHERE id = ?",
        (career_id,),
    ).fetchone()
    if not career:
        return None

    now = datetime.now().isoformat(timespec="seconds")
    existing = conn.execute(
        """
        SELECT id FROM players
        WHERE career_id = ? AND is_user = 0
          AND (brawlhalla_id = ? OR LOWER(name) = LOWER(?))
        ORDER BY CASE WHEN brawlhalla_id = ? THEN 0 ELSE 1 END, id ASC
        LIMIT 1
        """,
        (career_id, ZATTANA_BH_ID, ZATTANA_NAME, ZATTANA_BH_ID),
    ).fetchone()

    if existing:
        pid = int(existing["id"])
        # Ensure reserved brawlhalla_id is set so renames in ORG never lose track of her
        conn.execute(
            "UPDATE players SET brawlhalla_id = ? WHERE id = ? AND brawlhalla_id IS NULL",
            (ZATTANA_BH_ID, pid),
        )
    else:
        leg_info = get_legend_info(ZATTANA_MAIN_LEGEND)
        # Authentic 76 OVR stats + Brynn Lv. 42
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
                stats_enriched, pr_score_1v1, pr_score_2v2
            ) VALUES (
                ?, NULL, ?, ?, 0, 0,
                ?, ?, ?, ?, ?, 'All-Rounder',
                ?, ?, 1940, 1985, 1920, 1965,
                1930, 1975, 1880, 1910,
                76, 77, 75, 77, 78, 80,
                48, 34, 32, 22,
                68, 42, 24, 57800,
                1, 415.0, 405.0
            )
            """,
            (
                career_id, ZATTANA_BH_ID, ZATTANA_NAME,
                career["region"] or "BRZ",
                ZATTANA_MAIN_LEGEND, ZATTANA_SECONDARY_LEGEND,
                leg_info.weapon1, leg_info.weapon2,
                ZATTANA_INITIAL_OVR, ZATTANA_INITIAL_POT,
            ),
        )
        pid = int(cur.lastrowid)

    # Ensure character_relationships row exists
    rel = conn.execute(
        "SELECT id FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if not rel:
        conn.execute(
            """
            INSERT INTO character_relationships (
                career_id, player_id, character_key, relationship_stage,
                affinity, secret_potential_unlocked, is_dating, memories_json,
                created_at, updated_at
            ) VALUES (?, ?, ?, 'stranger', 15, 0, 0, '[]', ?, ?)
            """,
            (career_id, pid, ZATTANA_KEY, now, now),
        )
    return pid


def get_zattana_player_id(conn: sqlite3.Connection, career_id: int) -> Optional[int]:
    row = conn.execute(
        "SELECT player_id FROM character_relationships WHERE career_id = ? AND character_key = ? LIMIT 1",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if row:
        return int(row["player_id"])
    return ensure_zattana_in_career(conn, career_id)


def is_player_zattana(conn: sqlite3.Connection, career_id: int, player_id: int) -> bool:
    row = conn.execute(
        "SELECT 1 FROM character_relationships WHERE career_id = ? AND character_key = ? AND player_id = ? LIMIT 1",
        (career_id, ZATTANA_KEY, player_id),
    ).fetchone()
    return bool(row)


def is_zattana_in_user_org(conn: sqlite3.Connection, career_id: int) -> bool:
    """Returns True if Zattana is on the user's ORG (or shares the same ORG as the user)."""
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return False
    z_pid = get_zattana_player_id(conn, career_id)
    if not z_pid:
        return False
    u_org = conn.execute("SELECT organization_id FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    z_org = conn.execute("SELECT organization_id FROM players WHERE id = ?", (z_pid,)).fetchone()
    if not u_org or not z_org or not u_org["organization_id"] or not z_org["organization_id"]:
        return False
    return int(u_org["organization_id"]) == int(z_org["organization_id"])


def get_zattana_energy_bonus(conn: sqlite3.Connection, career_id: int) -> dict:
    active = is_zattana_in_user_org(conn, career_id)
    return {
        "active": active,
        "daily_bonus": ZATTANA_ORG_ENERGY_BONUS_DAILY if active else 0,
        "rest_bonus": ZATTANA_ORG_ENERGY_BONUS_REST if active else 0,
    }


def unlock_zattana_duo_potential(
    conn: sqlite3.Connection,
    career_id: int,
    reason_note: Optional[str] = None,
) -> dict:
    """
    Unlocks Zattana's Hidden Duo Potential when the user forms a Duo with her!
    Immediately syncs her Overall & Potential to accompany the user's Overall.
    """
    z_pid = ensure_zattana_in_career(conn, career_id)
    if not z_pid:
        return {"unlocked": False}

    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if not rel:
        return {"unlocked": False}

    now = datetime.now().isoformat(timespec="seconds")
    was_unlocked = bool(rel["secret_potential_unlocked"])
    new_stage = rel["relationship_stage"]
    if not rel["is_dating"]:
        new_stage = "duo_spark"
    new_affinity = min(100, int(rel["affinity"] or 15) + (25 if not was_unlocked else 5))

    conn.execute(
        """
        UPDATE character_relationships
        SET secret_potential_unlocked = 1,
            relationship_stage = ?,
            affinity = ?,
            updated_at = ?
        WHERE id = ?
        """,
        (new_stage, new_affinity, now, rel["id"]),
    )

    sync_res = sync_zattana_secret_potential(conn, career_id)

    if not was_unlocked:
        career = conn.execute("SELECT season, week, career_date, name FROM careers WHERE id = ?", (career_id,)).fetchone()
        ev_date = career["career_date"] if career else "2026-01-05"
        # Add a warm system + Zattana message into her secret chat history!
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
            VALUES (?, ?, 'system', ?, 'local', ?, ?)
            """,
            (
                career_id, rel["id"],
                f"✨ POTENCIAL OCULTO DESBLOQUEADO! Ao formar dupla com você, o Overall de Zattana passou a acompanhar o seu ({sync_res['new_overall']} OVR / {sync_res['new_potential']} POT)!",
                ev_date, now,
            ),
        )
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
            VALUES (?, ?, 'npc', ?, 'local', ?, ?)
            """,
            (
                career_id, rel["id"],
                "Ei... sério que você quis fechar duo comigo?! Confesso que eu tava esperando por isso. "
                "Quando eu jogo do teu lado minha Brynn simplesmente clica diferente — pode deixar que eu vou acompanhar teu ritmo até o topo!",
                ev_date, now,
            ),
        )
        if career:
            conn.execute(
                """
                INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                VALUES (?, ?, ?, ?, 'secret_bond', ?, ?, ?, 'unread', ?)
                """,
                (
                    career_id, career["season"], career["week"], ev_date,
                    "✨ Algo especial despertou em Zattana!",
                    (
                        f"Formar dupla com Zattana despertou o Potencial Oculto dela! "
                        f"A partir de agora, o Overall dela acompanha o seu ({sync_res['new_overall']} OVR). "
                        f"Abra o Perfil dela para conversar no chat exclusivo!"
                    ),
                    json.dumps({"character_key": ZATTANA_KEY, "player_id": z_pid}),
                    now,
                ),
            )

    return {
        "unlocked": True,
        "newly_unlocked": not was_unlocked,
        "new_overall": sync_res["new_overall"],
        "new_potential": sync_res["new_potential"],
    }


def sync_zattana_secret_potential(conn: sqlite3.Connection, career_id: int) -> dict:
    """
    If Zattana's hidden Duo Potential is unlocked, dynamically keeps her Overall & Potential
    tracking the user's Overall (never lower than 76 OVR / 79 POT)!
    If NOT unlocked, does nothing — she stays at her discreet 76 OVR / 79 POT.
    """
    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if not rel or not int(rel["secret_potential_unlocked"] or 0):
        return {"synced": False, "new_overall": ZATTANA_INITIAL_OVR, "new_potential": ZATTANA_INITIAL_POT}

    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return {"synced": False, "new_overall": ZATTANA_INITIAL_OVR, "new_potential": ZATTANA_INITIAL_POT}
    user = conn.execute("SELECT overall, potential, elo_1v1 FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    z_row = conn.execute("SELECT id, overall, potential FROM players WHERE id = ?", (rel["player_id"],)).fetchone()
    if not user or not z_row:
        return {"synced": False, "new_overall": ZATTANA_INITIAL_OVR, "new_potential": ZATTANA_INITIAL_POT}

    target_ovr = max(ZATTANA_INITIAL_OVR, min(99, int(user["overall"])))
    target_pot = max(ZATTANA_INITIAL_POT, target_ovr, min(99, int(user["potential"])))

    if int(z_row["overall"]) != target_ovr or int(z_row["potential"]) != target_pot:
        # Balanced Brynn (Axe/Spear) competitive stat spread matching target_ovr!
        n_stat = min(99, max(60, target_ovr))
        p_stat = min(99, max(60, target_ovr + 1))
        e_stat = min(99, max(60, target_ovr - 1))
        m_stat = min(99, max(60, target_ovr))
        t_stat = min(99, max(60, target_ovr + 2))
        conn.execute(
            """
            UPDATE players
            SET overall = ?, potential = ?,
                neutral = ?, punish = ?, edgeguard = ?, mental = ?, teamplay = ?
            WHERE id = ?
            """,
            (target_ovr, target_pot, n_stat, p_stat, e_stat, m_stat, t_stat, z_row["id"]),
        )
    return {"synced": True, "new_overall": target_ovr, "new_potential": target_pot}


def on_zattana_befriended(conn: sqlite3.Connection, career_id: int) -> None:
    """Upgrades Zattana relationship from 'stranger' -> 'friend' when added to Friends list."""
    ensure_zattana_in_career(conn, career_id)
    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    if not rel:
        return
    now = datetime.now().isoformat(timespec="seconds")
    stage = rel["relationship_stage"]
    if stage == "stranger":
        stage = "friend"
    new_aff = min(100, int(rel["affinity"] or 15) + 15)
    conn.execute(
        "UPDATE character_relationships SET relationship_stage = ?, affinity = ?, updated_at = ? WHERE id = ?",
        (stage, new_aff, now, rel["id"]),
    )


def get_zattana_relationship_summary(conn: sqlite3.Connection, career_id: int) -> Optional[dict]:
    """Returns full Zattana relationship state + chat messages + available actions + Gemini status."""
    z_pid = ensure_zattana_in_career(conn, career_id)
    if not z_pid:
        return None
    sync_zattana_secret_potential(conn, career_id)

    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    z_p = conn.execute(
        """
        SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
        FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ?
        """,
        (z_pid,),
    ).fetchone()
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not rel or not z_p or not career:
        return None

    uid = career["user_player_id"]
    is_friend = bool(
        conn.execute(
            "SELECT 1 FROM friends WHERE career_id = ? AND player_id = ?",
            (career_id, z_pid),
        ).fetchone()
    )
    duo_row = conn.execute(
        """
        SELECT id, elo_2v2, chemistry, is_camp_duo, is_active FROM duos
        WHERE career_id = ? AND is_active = 1
          AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
        ORDER BY is_camp_duo DESC, id DESC LIMIT 1
        """,
        (career_id, uid, z_pid, z_pid, uid),
    ).fetchone()
    in_user_org = is_zattana_in_user_org(conn, career_id)

    msgs = [
        dict(m)
        for m in conn.execute(
            """
            SELECT id, sender, content, powered_by, event_date, created_at
            FROM character_chat_messages
            WHERE relationship_id = ?
            ORDER BY id ASC LIMIT 60
            """,
            (rel["id"],),
        ).fetchall()
    ]

    # Auto-seed a subtle greeting the very first time the user opens her chat
    if not msgs:
        now = datetime.now().isoformat(timespec="seconds")
        ev_date = career["career_date"] or "2026-01-05"
        u_row = conn.execute("SELECT name FROM players WHERE id = ?", (uid,)).fetchone()
        u_name = u_row["name"] if u_row else "você"
        greeting = (
            f"Oii {u_name}! Vi seu nick subindo na ladder de {career['region']} e fiquei curiosa 👀 "
            f"Eu jogo bastante de Brynn — se um dia quiser testar uma 2v2 comigo ou só trocar ideia fora dos camps, tô por aqui!"
        )
        cur = conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
            VALUES (?, ?, 'npc', ?, 'local', ?, ?)
            """,
            (career_id, rel["id"], greeting, ev_date, now),
        )
        msgs.append(
            {
                "id": cur.lastrowid,
                "sender": "npc",
                "content": greeting,
                "powered_by": "local",
                "event_date": ev_date,
                "created_at": now,
            }
        )

    affinity = int(rel["affinity"] or 15)
    is_dating = bool(rel["is_dating"])
    secret_unlocked = bool(rel["secret_potential_unlocked"])
    today_iso = career["career_date"] or "2026-01-05"
    acted_today = rel["last_interaction_date"] == today_iso
    can_confess = (not is_dating) and (affinity >= 45 or (secret_unlocked and affinity >= 35))

    stage_labels = {
        "stranger": "Conhecida",
        "friend": "Amiga Próxima",
        "duo_spark": "Sintonia Especial ✨",
        "girlfriend": "Namorada 💖",
    }

    return {
        "id": rel["id"],
        "character_key": ZATTANA_KEY,
        "player_id": z_pid,
        "name": z_p["name"],
        "main_legend": z_p["main_legend"],
        "legend_portrait": legend_portrait_url(z_p["main_legend"]),
        "overall": z_p["overall"],
        "potential": z_p["potential"],
        "elo_1v1": z_p["elo_1v1"],
        "org_name": z_p["org_name"],
        "relationship_stage": rel["relationship_stage"],
        "stage_label": stage_labels.get(rel["relationship_stage"], "Conhecida"),
        "affinity": affinity,
        "secret_potential_unlocked": secret_unlocked,
        "is_dating": is_dating,
        "dating_since_date": rel["dating_since_date"],
        "is_friend": is_friend,
        "is_duo": bool(duo_row),
        "in_user_org": in_user_org,
        "org_energy_bonus": ZATTANA_ORG_ENERGY_BONUS_DAILY if in_user_org else 0,
        "acted_today": acted_today,
        "can_confess": can_confess,
        "gemini": get_gemini_config_public(),
        "messages": msgs,
    }


def _build_zattana_system_prompt(conn: sqlite3.Connection, career_id: int, rel: sqlite3.Row) -> str:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute(
        """
        SELECT p.*, o.name AS org_name
        FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ?
        """,
        (career["user_player_id"],),
    ).fetchone()
    z_p = conn.execute(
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
    in_same_org = is_zattana_in_user_org(conn, career_id)

    stage_desc = {
        "stranger": "Vocês acabaram de começar a conversar no cenário competitivo. Seja simpática, espirituosa, leve e levemente misteriosa.",
        "friend": "Vocês são amigos próximos no Brawlhalla. Seja carinhosa, divertida, provoca um pouco sobre ELO/gameplay e demonstra interesse genuíno nele.",
        "duo_spark": "Vocês formaram dupla 2v2 e existe uma química inegável entre vocês! Você sente que jogar ao lado dele despertou seu potencial oculto. Misture apoio competitivo com flerte sutil e carinho.",
        "girlfriend": f"Você é oficialmente a NAMORADA de {user['name']} (desde {rel['dating_since_date'] or career['career_date']})! Seja afetuosa, parceira de vida e de jogo, torça pelos camps dele, brinque com carinho e demonstre orgulho de estar ao lado dele.",
    }.get(rel["relationship_stage"], "Seja simpática e natural.")

    last_camp_txt = (
        f"Último campeonato de {user['name']}: #{last_t['final_placement']} lugar no {last_t['name']} ({last_t['mode']})."
        if last_t
        else "Ele ainda está se preparando para os próximos campeonatos do circuito."
    )

    return (
        f"Você é Zattana, uma pro player carismática de Brawlhalla (main Brynn — Machado e Lança) no universo do jogo Pro Brawlhalla Career.\n"
        f"Responda SEMPRE em Português do Brasil natural, jovem, expressivo e humano (2 a 4 frases curtas, sem parecer robô e sem quebrar a quarta parede).\n\n"
        f"CONTEXTO ATUAL DA CARREIRA:\n"
        f"- Jogador (usuário): {user['name']} | Região: {career['region']} | Main: {user['main_legend']} | OVR: {user['overall']} | ELO 1v1: {user['elo_1v1']}\n"
        f"- Data atual no jogo: {career['career_date']} | Energia do jogador: {career['energy']}% | ORG do jogador: {user['org_name'] or 'Free Agent'}\n"
        f"- Seu status (Zattana): Main Brynn | OVR: {z_p['overall']} | POT: {z_p['potential']} | "
        f"Potencial Oculto de Duo: {'DESBLOQUEADO (seu OVR acompanha o dele!)' if rel['secret_potential_unlocked'] else 'ainda adormecido'}\n"
        f"- Na mesma ORG: {'SIM (você cuida da rotina dele e a energia dele recupera muito mais rápido!)' if in_same_org else 'Não'}\n"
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


def _local_zattana_reply(
    conn: sqlite3.Connection,
    career_id: int,
    rel: sqlite3.Row,
    user_text: str,
) -> str:
    """Rich context-aware local PT-BR persona engine when Gemini API Key is not configured or offline."""
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT name, main_legend, overall, elo_1v1 FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    z_p = conn.execute("SELECT overall FROM players WHERE id = ?", (rel["player_id"],)).fetchone()
    in_org = is_zattana_in_user_org(conn, career_id)
    is_dating = bool(rel["is_dating"])
    is_duo_unlocked = bool(rel["secret_potential_unlocked"])
    low = user_text.lower()
    uname = user["name"]

    pet = random.choice(["amor", "meu bem", "vida", uname]) if is_dating else uname

    if any(k in low for k in ("amo", "gosto de você", "gosto de vc", "namor", "linda", "saudade", "beijo", "coração", "coracao")):
        if is_dating:
            return random.choice([
                f"Awnn {pet} 💖 você sabe exatamente como me deixar boba né? Torço por você em cada partida e cada dia ao seu lado deixa esse circuito muito mais leve.",
                f"Também te amo demais, {uname}! 💖 Prometo continuar sendo sua maior fã na torcida e sua melhor Brynn quando a gente entrar na 2v2!",
            ])
        return (
            f"Ei {uname}, desse jeito você me deixa sem jeito 😳✨ Confesso que conversar com você virou minha parte favorita do dia... "
            f"Acho que a gente tá bem perto de dar o próximo passo, né?"
        )

    if any(k in low for k in ("duo", "2v2", "parceir", "comp", "jogar junto", "brynn")):
        if is_duo_unlocked:
            return (
                f"Nossa sintonia na 2v2 tá absurda, {pet}! Com minha Brynn acompanhando seu ritmo ({z_p['overall']} OVR agora!), "
                f"nossa comp de Machado + Lança junto do seu {user['main_legend']} amassa qualquer dupla do servidor 🔥"
            )
        return (
            f"Se você me chamar pra formar duo 2v2, eu topo na hora! Minha Brynn pode parecer só 76 OVR agora, "
            f"mas eu juro que jogando do teu lado eu consigo acompanhar o seu nível 😉🪓"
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
            f"Ei, não se sobrecarrega treinando com {career['energy']}% de energia! Se um dia você me trouxer pra sua ORG, "
            f"prometo ajudar a cuidar do clima do time e deixar seus dias bem mais leves 😉"
        )

    if any(k in low for k in ("oi", "olá", "ola", "eae", "salve", "bom dia", "boa tarde", "boa noite", "tudo bem")):
        if is_dating:
            return random.choice([
                f"Oii {pet} 💖 Tudo ótimo por aqui, e ainda melhor agora que você mandou mensagem! Como tá a energia ({career['energy']}%) pros jogos de hoje?",
                f"Oi meu amor! Tava aqui treinando uns strings de Spear na Brynn pensando em você. Bora subir uns ELOs hoje ou sair um pouco depois do treino?",
            ])
        return random.choice([
            f"Oii {uname}! Tudo ótimo por aqui 😄 Tava aquecendo de Brynn no modo treino. E você, pronto pra grindar hoje?",
            f"Eae {uname}! Que bom que chamou ✨ Como tão as coisas na ladder ({user['elo_1v1']} ELO)?",
        ])

    if is_dating:
        return random.choice([
            f"Adoro quando você vem conversar comigo assim, {pet} 💖 Mesmo na correria de {career['region']}, sempre tenho tempo pra você. Me conta o que tá planejando pra essa temporada!",
            f"Você tá voando com esse {user['main_legend']} ({user['overall']} OVR), {pet}! Tô sempre aqui do seu lado — seja pra jogar 2v2, revisar VOD ou só desligar um pouco do jogo ✨",
            f"Haha concordo totalmente com você, {pet}! Aliás, já comeu direito hoje? Quero você 100% focado pra amassar nos próximos camps 🪓💖",
        ])
    return random.choice([
        f"Curti demais saber disso, {uname}! Você tem uma visão bem diferente da maioria dos players daqui de {career['region']} — tô gostando muito de te conhecer melhor ✨",
        f"Haha verdade! Jogando de Brynn eu percebo o quanto mental e ritmo fazem diferença. A gente devia jogar mais umas partidas juntos qualquer dia desses 😉",
        f"Boa, {uname}! Se precisar de alguém pra treinar matchup contra Machado/Lança ou só trocar ideia fora da fila, pode sempre mandar mensagem aqui!",
    ])


def send_zattana_chat_message(conn: sqlite3.Connection, career_id: int, message: str) -> dict:
    """Sends a user message to Zattana and generates a reply via Gemini API (or local smart persona fallback)."""
    clean = (message or "").strip()
    if not clean:
        raise ValueError("Digite uma mensagem para conversar com Zattana.")
    if len(clean) > 600:
        clean = clean[:600]

    ensure_zattana_in_career(conn, career_id)
    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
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
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
        VALUES (?, ?, 'user', ?, 'user', ?, ?)
        """,
        (career_id, rel["id"], clean, ev_date, now),
    )

    api_key, model, _ = _resolve_gemini_credentials()
    reply_text: Optional[str] = None
    powered_by = "local"
    if api_key:
        sys_prompt = _build_zattana_system_prompt(conn, career_id, rel)
        reply_text = _call_gemini_reply(api_key, model, sys_prompt, history, clean)
        if reply_text:
            powered_by = "gemini"

    if not reply_text:
        reply_text = _local_zattana_reply(conn, career_id, rel, clean)
        powered_by = "local"

    r_cur = conn.execute(
        """
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
        VALUES (?, ?, 'npc', ?, ?, ?, ?)
        """,
        (career_id, rel["id"], reply_text, powered_by, ev_date, now),
    )

    # Chatting builds Affinity organically (and upgrades 'stranger' -> 'friend'!)
    new_stage = "friend" if rel["relationship_stage"] == "stranger" else rel["relationship_stage"]
    today_user_msgs = conn.execute(
        "SELECT COUNT(*) FROM character_chat_messages WHERE relationship_id = ? AND sender = 'user' AND event_date = ?",
        (rel["id"], ev_date),
    ).fetchone()[0]
    aff_gain = 4 if today_user_msgs <= 4 else 1
    new_aff = min(100, int(rel["affinity"] or 15) + aff_gain)
    conn.execute(
        "UPDATE character_relationships SET relationship_stage = ?, affinity = ?, updated_at = ? WHERE id = ?",
        (new_stage, new_aff, now, rel["id"]),
    )

    summary = get_zattana_relationship_summary(conn, career_id)
    return {
        "ok": True,
        "powered_by": powered_by,
        "affinity_gained": aff_gain,
        "user_message": {"id": u_cur.lastrowid, "sender": "user", "content": clean, "event_date": ev_date, "created_at": now},
        "reply_message": {"id": r_cur.lastrowid, "sender": "npc", "content": reply_text, "powered_by": powered_by, "event_date": ev_date, "created_at": now},
        "relationship": summary,
    }


def perform_zattana_interaction(conn: sqlite3.Connection, career_id: int, action: str) -> dict:
    """
    Executes a special Life / Romance interaction with Zattana:
      - 'coffee_date': Sair juntos (+14 Afinidade, +8 Moral, +6 Energia)
      - 'private_sparring': Treino Privado c/ Brynn (+10 Afinidade, +4 Química Duo, +Mental/Neutral XP)
      - 'watch_vods': Assistir Finals Juntos (+10 Afinidade, +6 Moral, +2 Forma)
      - 'send_gift': Presente Especial (USD 250, +18 Afinidade, +5 Moral)
      - 'confess': Pedir em Namoro (unlocks official 'Namorada 💖' relationship!)
    """
    z_pid = ensure_zattana_in_career(conn, career_id)
    rel = conn.execute(
        "SELECT * FROM character_relationships WHERE career_id = ? AND character_key = ?",
        (career_id, ZATTANA_KEY),
    ).fetchone()
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not rel or not career or not z_pid:
        raise ValueError("Relacionamento não encontrado.")

    uid = career["user_player_id"]
    today_iso = career["career_date"] or "2026-01-05"
    now = datetime.now().isoformat(timespec="seconds")
    affinity = int(rel["affinity"] or 15)
    is_dating = bool(rel["is_dating"])
    secret_unlocked = bool(rel["secret_potential_unlocked"])

    if action == "confess":
        if is_dating:
            return {
                "ok": True,
                "action": action,
                "message": "Vocês já estão namorando! 💖",
                "relationship": get_zattana_relationship_summary(conn, career_id),
            }
        min_req = 35 if secret_unlocked else 45
        if affinity < min_req:
            raise ValueError(
                f"Aproxime-se um pouco mais da Zattana primeiro! (Afinidade atual: {affinity}/{min_req} — converse no chat ou saiam juntos!)"
            )
        new_aff = min(100, affinity + 20)
        conn.execute(
            """
            UPDATE character_relationships
            SET is_dating = 1, relationship_stage = 'girlfriend',
                dating_since_date = ?, affinity = ?, updated_at = ?
            WHERE id = ?
            """,
            (today_iso, new_aff, now, rel["id"]),
        )
        # Ensure she is on your Friends list & boost duo chemistry if you have a duo!
        conn.execute(
            """
            INSERT OR IGNORE INTO friends (
                career_id, player_id, friendship_level, games_played_together,
                is_online_today, status_text, online_refreshed_date, wants_2v2_today, added_date
            ) VALUES (?, ?, 5, 0, 1, 'Online • Com você 💖', ?, 0, ?)
            """,
            (career_id, z_pid, today_iso, today_iso),
        )
        conn.execute(
            "UPDATE friends SET friendship_level = MAX(friendship_level, 5), status_text = 'Online • Com você 💖' WHERE career_id = ? AND player_id = ?",
            (career_id, z_pid),
        )
        conn.execute(
            """
            UPDATE duos SET chemistry = MIN(100, chemistry + 12)
            WHERE career_id = ? AND is_active = 1
              AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
            """,
            (career_id, uid, z_pid, z_pid, uid),
        )
        conn.execute("UPDATE careers SET morale = 100, energy = MIN(100, energy + 10) WHERE id = ?", (career_id,))
        reply = (
            "Eu achei que você nunca ia perguntar!! 😳💖 É CLARO que eu aceito! "
            "Desde o começo eu senti que a gente tinha algo único — dentro e fora do Brawlhalla. "
            "Agora é oficial: tô do seu lado pra tudo nessa carreira e na vida!"
        )
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
            VALUES (?, ?, 'system', '💖 VOCÊS ESTÃO NAMORANDO! Zattana agora é oficialmente sua namorada!', 'local', ?, ?)
            """,
            (career_id, rel["id"], today_iso, now),
        )
        conn.execute(
            """
            INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
            VALUES (?, ?, 'npc', ?, 'local', ?, ?)
            """,
            (career_id, rel["id"], reply, today_iso, now),
        )
        return {
            "ok": True,
            "action": action,
            "message": "💖 Zattana aceitou! Vocês agora estão namorando (+20 Afinidade, Moral 100%)!",
            "relationship": get_zattana_relationship_summary(conn, career_id),
        }

    # Daily special hangout / life interactions (1/day limit for balance, except send_gift)
    if action != "send_gift" and rel["last_interaction_date"] == today_iso:
        raise ValueError("Você já fez uma atividade especial com a Zattana hoje! Avance o dia para sair novamente.")

    if action == "coffee_date":
        cost = 40.0 if float(career["cash"] or 0) >= 40.0 else 0.0
        conn.execute(
            "UPDATE careers SET cash = ROUND(cash - ?, 2), morale = MIN(100, morale + 8), energy = MIN(100, energy + 6) WHERE id = ?",
            (cost, career_id),
        )
        aff_gain = 14
        sys_txt = "☕ Vocês saíram juntos para tomar café e desligar um pouco da pressão dos camps (+14 Afinidade, +8 Moral, +6 Energia)."
        npc_txt = (
            "Amei demais nosso encontro hoje 💖 Sério, sair com você recarrega todas as minhas energias!"
            if is_dating
            else "Nossa, que tarde incrível! Fazia tempo que eu não dava tanta risada fora do PC ☕✨ Vamos repetir logo!"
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
            (career_id, uid, z_pid, z_pid, uid),
        )
        aff_gain = 10
        sys_txt = "🪓 Treino privado com a Brynn da Zattana concluído (+10 Afinidade, +XP Neutral/Mental, +4 Química 2v2)."
        npc_txt = "Caramba, você leu meu Nlight de Spear direitinho hoje! Treinar com você sempre me faz evoluir muito rápido 🪓🔥"
    elif action == "watch_vods":
        conn.execute("UPDATE careers SET morale = MIN(100, morale + 6) WHERE id = ?", (career_id,))
        conn.execute("UPDATE players SET form = MIN(99, form + 2) WHERE id = ?", (uid,))
        aff_gain = 10
        sys_txt = "🎬 Vocês assistiram VODs de Grand Finals juntos (+10 Afinidade, +6 Moral, +2 Forma)."
        npc_txt = "Anotou aquele edgeguard do último jogo? A gente tem que testar isso juntos na próxima Ranked! 🎬✨"
    elif action == "send_gift":
        if float(career["cash"] or 0) < 250.0:
            raise ValueError("Saldo insuficiente para enviar um presente especial (USD 250).")
        conn.execute(
            "UPDATE careers SET cash = ROUND(cash - 250, 2), morale = MIN(100, morale + 5) WHERE id = ?",
            (career_id,),
        )
        aff_gain = 18
        sys_txt = "🎁 Você enviou um presente especial para Zattana (-USD 250, +18 Afinidade, +5 Moral)."
        npc_txt = (
            "MENTIRA que você lembrou disso!! 🥺🎁💖 Obrigada meu amor, eu amei MUITO mesmo!"
            if is_dating
            else "Nossa, sério isso?! 🥺🎁 Você não precisava, mas eu simplesmente AMEI! Obrigada de coração!"
        )
    else:
        raise ValueError(f"Interação desconhecida: {action}")

    new_aff = min(100, affinity + aff_gain)
    new_stage = "friend" if rel["relationship_stage"] == "stranger" else rel["relationship_stage"]
    last_dt = today_iso if action != "send_gift" else rel["last_interaction_date"]
    conn.execute(
        """
        UPDATE character_relationships
        SET relationship_stage = ?, affinity = ?, last_interaction_date = ?, updated_at = ?
        WHERE id = ?
        """,
        (new_stage, new_aff, last_dt, now, rel["id"]),
    )
    conn.execute(
        """
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
        VALUES (?, ?, 'system', ?, 'local', ?, ?)
        """,
        (career_id, rel["id"], sys_txt, today_iso, now),
    )
    conn.execute(
        """
        INSERT INTO character_chat_messages (career_id, relationship_id, sender, content, powered_by, event_date, created_at)
        VALUES (?, ?, 'npc', ?, 'local', ?, ?)
        """,
        (career_id, rel["id"], npc_txt, today_iso, now),
    )

    return {
        "ok": True,
        "action": action,
        "message": sys_txt,
        "relationship": get_zattana_relationship_summary(conn, career_id),
    }
