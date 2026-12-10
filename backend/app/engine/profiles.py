"""
Player Profiles (User + ALL 45,000+ NPCs), Trophy Cabinet, Official Circuit Titles (Equippable!)
and FACEIT-Style Daily Friends System (Online status, +12 Friend Duo Synergy & 2v2 Invites).
"""

from __future__ import annotations

from datetime import date, datetime
import hashlib
import json
import random
import sqlite3
from typing import Optional

from app.data.legends import legend_portrait_url
from app.data.skins import resolve_player_portrait, skin_metadata_for_legend
from app.engine.meta_2v2 import build_player_prestige_fields, list_player_legend_xp
from app.engine.ranks import (
    format_tagged_name,
    is_duo_live_valhallan,
    is_player_live_valhallan,
    rank_info_dict,
    unranked_rank_info_dict,
)

OFFICIAL_TITLE_TIERS = {"seasonal", "lan", "bcx"}


def _official_circuit_prefix(tournament_name: str, tier: str, series_key: Optional[str] = None) -> str:
    low = f"{tournament_name or ''} {series_key or ''}".lower()
    if tier == "bcx" or "bcx" in low or "world championship" in low:
        return "BCX"
    if tier == "lan" or "midseason" in low:
        return "Midseason"
    if "winter" in low:
        return "Winter"
    if "spring" in low:
        return "Spring"
    if "summer" in low:
        return "Summer"
    if "autumn" in low:
        return "Autumn"
    return "Seasonal"


def build_official_title_spec(
    tournament_name: str,
    tier: str,
    mode: str,
    placement: int,
    year: int,
    series_key: Optional[str] = None,
) -> Optional[tuple[str, str]]:
    """
    Returns (title_text, color_hex) ONLY for Official Brawlhalla Circuit Camps (Seasonals, Midseason LAN, BCX):
      - Seasonals & Midseason:
          * #1 -> "<Event> Winner 'xx" (e.g. "Winter Winner '27", "Summer 2v2 Winner '26")
          * #2..#8 -> "<Event> Finalist 'xx" (e.g. "Winter Finalist '27", "Midseason Finalist '26")
      - BCX World Championship:
          * #1 -> "BCX World Champion 'xx" / "BCX 2v2 World Champion 'xx"
          * #2..#32 -> "BCX Finalist 'xx" / "BCX 2v2 Finalist 'xx"
    """
    if tier not in OFFICIAL_TITLE_TIERS:
        return None
    max_placement = 32 if tier == "bcx" else 8
    if placement < 1 or placement > max_placement:
        return None
    prefix = _official_circuit_prefix(tournament_name, tier, series_key)
    yr_short = f"'{str(year)[-2:]}"
    m_tag = " 2v2" if mode == "2v2" else (" 3v3" if mode == "3v3" else "")

    if placement == 1:
        if prefix == "BCX":
            return (f"BCX{m_tag} World Champion {yr_short}", "#ffd700")
        if prefix == "Midseason":
            return (f"Midseason{m_tag} Winner {yr_short}", "#38e8ff")
        return (f"{prefix}{m_tag} Winner {yr_short}", "#f8ce46")

    # Top 2..8 (Seasonals/Midseason) and Top 2..32 (BCX) ALL receive the Official Finalist title!
    color = "#f59e0b" if prefix == "BCX" else ("#38b6ff" if prefix == "Midseason" else "#c084fc")
    return (f"{prefix}{m_tag} Finalist {yr_short}", color)


def award_official_titles_for_tournament(
    conn: sqlite3.Connection,
    t_row: sqlite3.Row,
    entries: list[sqlite3.Row],
    entry_map: dict,
    ev_dt: Optional[str],
    now: str,
) -> int:
    """Awards Official Circuit Titles in `player_titles` (Top 8 Seasonals/Midseason, Top 32 BCX)."""
    tier = t_row["tier"]
    if tier not in OFFICIAL_TITLE_TIERS:
        return 0

    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (t_row["career_id"],)).fetchone()
    user_id = career["user_player_id"] if career else -1
    year = int(str(ev_dt)[:4]) if (ev_dt and len(str(ev_dt)) >= 4 and str(ev_dt)[:4].isdigit()) else (2025 + int(t_row["season"] or 1))
    s_key = t_row["series_key"] if "series_key" in t_row.keys() else None
    max_pl = 32 if tier == "bcx" else 8

    awarded = 0
    for e in entries:
        pl = int(e["final_placement"] or 999)
        if pl > max_pl:
            continue
        spec = build_official_title_spec(t_row["name"], tier, t_row["mode"], pl, year, series_key=s_key)
        if not spec:
            continue
        title_text, color_hex = spec
        emap_val = entry_map.get(e["id"], (None, None, None, False))
        for pid in [x for x in emap_val[:-1] if x is not None]:
            dup = conn.execute(
                "SELECT 1 FROM player_titles WHERE career_id = ? AND player_id = ? AND title_text = ? LIMIT 1",
                (t_row["career_id"], pid, title_text),
            ).fetchone()
            if dup:
                continue
            conn.execute(
                """
                INSERT INTO player_titles (
                    career_id, player_id, title_text, tier, tournament_name, mode, placement, year, color_hex, awarded_date
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (t_row["career_id"], pid, title_text, tier, t_row["name"], t_row["mode"], pl, year, color_hex, ev_dt),
            )
            awarded += 1
            if pid == user_id:
                conn.execute(
                    """
                    INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                    VALUES (?, ?, ?, ?, 'org_report', ?, ?, '{}', 'unread', ?)
                    """,
                    (
                        t_row["career_id"], t_row["season"], t_row["week"], ev_dt,
                        f"Novo Título Oficial Desbloqueado: {title_text}!",
                        f"Parabéns pelo #{pl} lugar no {t_row['name']} ({t_row['mode'].upper()})! "
                        f"O título oficial '{title_text}' foi adicionado ao seu Perfil — clique na sua foto no topo para equipá-lo!",
                        now,
                    ),
                )
                # Auto-equip if user doesn't have a title equipped yet
                conn.execute(
                    "UPDATE players SET equipped_title = COALESCE(equipped_title, ?) WHERE id = ?",
                    (title_text, pid),
                )
            else:
                # Auto-equip prestigious title on NPC pros
                if pl <= 2:
                    conn.execute("UPDATE players SET equipped_title = ? WHERE id = ?", (title_text, pid))
                else:
                    conn.execute(
                        "UPDATE players SET equipped_title = COALESCE(equipped_title, ?) WHERE id = ?",
                        (title_text, pid),
                    )
    return awarded


def seed_historical_official_titles(conn: sqlite3.Connection, career_id: int) -> int:
    """Seeds authentic historical ('24/'25) Official Circuit Titles for real BCX/Midseason champs & top PR stars."""
    rows = conn.execute(
        """
        SELECT id, name, region, overall, bcx_titles_1v1, bcx_titles_2v2,
               midseason_titles_1v1, midseason_titles_2v2
        FROM players
        WHERE career_id = ? AND is_user = 0
          AND (
              bcx_titles_1v1 > 0 OR bcx_titles_2v2 > 0
              OR midseason_titles_1v1 > 0 OR midseason_titles_2v2 > 0
              OR overall >= 93
          )
        ORDER BY overall DESC
        """,
        (career_id,),
    ).fetchall()

    inserts: list[tuple] = []
    equip_updates: list[tuple[str, int]] = []
    for r in rows:
        best_title: Optional[str] = None
        if r["bcx_titles_1v1"] > 0:
            for i in range(min(3, int(r["bcx_titles_1v1"]))):
                yr = 2025 - i
                t = f"BCX World Champion '{str(yr)[-2:]}"
                inserts.append((career_id, r["id"], t, "bcx", f"BCX World Championship {yr}", "1v1", 1, yr, "#ffd700", f"{yr}-11-15"))
                best_title = best_title or t
        if r["bcx_titles_2v2"] > 0:
            for i in range(min(3, int(r["bcx_titles_2v2"]))):
                yr = 2025 - i
                t = f"BCX 2v2 World Champion '{str(yr)[-2:]}"
                inserts.append((career_id, r["id"], t, "bcx", f"BCX World Championship {yr}", "2v2", 1, yr, "#ffd700", f"{yr}-11-14"))
                best_title = best_title or t
        if r["midseason_titles_1v1"] > 0:
            t = "Midseason Champion '25"
            inserts.append((career_id, r["id"], t, "lan", "Midseason Championship LAN 2025", "1v1", 1, 2025, "#38e8ff", "2025-06-14"))
            best_title = best_title or t
        if r["midseason_titles_2v2"] > 0:
            t = "Midseason 2v2 Champion '25"
            inserts.append((career_id, r["id"], t, "lan", "Midseason Championship LAN 2025", "2v2", 1, 2025, "#38e8ff", "2025-06-13"))
            best_title = best_title or t
        if not best_title and int(r["overall"]) >= 93:
            if int(r["overall"]) >= 95:
                t = "Summer Winner '25"
                inserts.append((career_id, r["id"], t, "seasonal", f"{r['region']} Summer Championship 2025", "1v1", 1, 2025, "#f8ce46", "2025-07-19"))
            else:
                t = "Autumn Finalist '25"
                inserts.append((career_id, r["id"], t, "seasonal", f"{r['region']} Autumn Championship 2025", "1v1", 2, 2025, "#f59e0b", "2025-09-20"))
            best_title = t

        if best_title:
            equip_updates.append((best_title, r["id"]))

    if inserts:
        conn.executemany(
            """
            INSERT INTO player_titles (
                career_id, player_id, title_text, tier, tournament_name, mode, placement, year, color_hex, awarded_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            inserts,
        )
    if equip_updates:
        conn.executemany(
            "UPDATE players SET equipped_title = COALESCE(equipped_title, ?) WHERE id = ?",
            equip_updates,
        )
    return len(inserts) + backfill_user_official_titles_from_trophies(conn, career_id)


def backfill_user_official_titles_from_trophies(conn: sqlite3.Connection, career_id: int) -> int:
    """Retroactively unlocks Official Circuit Titles for the user from already-won Official Camp trophies (seasonal/lan/bcx)."""
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return 0
    uid = career["user_player_id"]
    rows = conn.execute(
        """
        SELECT season, week, tournament_name, mode, tier, placement
        FROM trophies
        WHERE career_id = ?
          AND ((tier IN ('seasonal', 'lan') AND placement <= 8) OR (tier = 'bcx' AND placement <= 32))
        ORDER BY placement ASC, id DESC
        """,
        (career_id,),
    ).fetchall()
    added = 0
    for r in rows:
        year = 2025 + int(r["season"] or 1)
        spec = build_official_title_spec(r["tournament_name"], r["tier"], r["mode"], int(r["placement"]), year)
        if not spec:
            continue
        title_text, color_hex = spec
        dup = conn.execute(
            "SELECT 1 FROM player_titles WHERE career_id = ? AND player_id = ? AND title_text = ? LIMIT 1",
            (career_id, uid, title_text),
        ).fetchone()
        if dup:
            continue
        conn.execute(
            """
            INSERT INTO player_titles (
                career_id, player_id, title_text, tier, tournament_name, mode, placement, year, color_hex, awarded_date
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                career_id, uid, title_text, r["tier"], r["tournament_name"], r["mode"],
                int(r["placement"]), year, color_hex, f"{year}-01-01",
            ),
        )
        added += 1
    return added


def normalize_legacy_official_titles(conn: sqlite3.Connection, career_id: int) -> int:
    """
    Upgrades legacy 'Top 4' / 'Top 8' / 'Semifinalist' Official Circuit Titles in existing saves
    to the authentic 'Finalist' convention (Top 2-8 Seasonals/Midseason, Top 2-32 BCX) without duplicates!
    """
    rows = conn.execute(
        """
        SELECT id, player_id, title_text, tier, tournament_name, mode, placement, year
        FROM player_titles
        WHERE career_id = ?
          AND (title_text LIKE '%Top 4%' OR title_text LIKE '%Top 8%' OR title_text LIKE '%Semifinalist%')
        """,
        (career_id,),
    ).fetchall()
    updated = 0
    for r in rows:
        spec = build_official_title_spec(r["tournament_name"], r["tier"], r["mode"], int(r["placement"]), int(r["year"]))
        if not spec:
            continue
        new_title, new_color = spec
        if new_title == r["title_text"]:
            continue
        dup = conn.execute(
            "SELECT id FROM player_titles WHERE career_id = ? AND player_id = ? AND title_text = ? AND id != ? LIMIT 1",
            (career_id, r["player_id"], new_title, r["id"]),
        ).fetchone()
        if dup:
            conn.execute("DELETE FROM player_titles WHERE id = ?", (r["id"],))
        else:
            conn.execute(
                "UPDATE player_titles SET title_text = ?, color_hex = ? WHERE id = ?",
                (new_title, new_color, r["id"]),
            )
        conn.execute(
            "UPDATE players SET equipped_title = ? WHERE id = ? AND equipped_title = ?",
            (new_title, r["player_id"], r["title_text"]),
        )
        updated += 1
    return updated


def equip_user_title(conn: sqlite3.Connection, career_id: int, title_text: Optional[str]) -> dict:
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    if not title_text or not title_text.strip():
        conn.execute("UPDATE players SET equipped_title = NULL WHERE id = ?", (uid,))
        return {"equipped_title": None, "message": "Título removido do seu perfil."}

    clean = title_text.strip()
    owned = conn.execute(
        "SELECT title_text FROM player_titles WHERE career_id = ? AND player_id = ? AND title_text = ? LIMIT 1",
        (career_id, uid, clean),
    ).fetchone()
    if not owned:
        raise ValueError("Você ainda não desbloqueou este Título Oficial! Conquiste Top 8 em Seasonals/Midseason ou Top 32 na BCX.")

    conn.execute("UPDATE players SET equipped_title = ? WHERE id = ?", (clean, uid))
    return {"equipped_title": clean, "message": f"Título '{clean}' equipado no seu perfil!"}


# ==============================================================================
# FACEIT-STYLE DAILY FRIENDS SYSTEM
# ==============================================================================

def _daily_friend_roll(career_id: int, player_id: int, iso_date: str) -> float:
    digest = hashlib.sha256(f"{career_id}:{player_id}:{iso_date}".encode()).hexdigest()
    return int(digest[:8], 16) / 0xFFFFFFFF


def refresh_daily_friends_status(
    conn: sqlite3.Connection,
    career_id: int,
    iso_date: str,
    send_inbox_invite: bool = False,
) -> list[dict]:
    """
    Refreshes every friend's FACEIT-style daily Online/Offline status & occasionally triggers
    an online friend's invitation to queue Ranked 2v2 together!
    """
    career = conn.execute(
        "SELECT user_player_id, region, bootcamp_region, bootcamp_weeks_remaining, season, week FROM careers WHERE id = ?",
        (career_id,),
    ).fetchone()
    if not career:
        return []
    user_id = career["user_player_id"]
    user_row = conn.execute("SELECT organization_id FROM players WHERE id = ?", (user_id,)).fetchone()
    user_org_id = user_row["organization_id"] if user_row else None
    active_reg = (
        career["bootcamp_region"]
        if (career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0)
        else career["region"]
    )

    f_rows = conn.execute(
        """
        SELECT f.*, p.name, p.region, p.bootcamp_region, p.bootcamp_weeks_remaining,
               p.organization_id, p.overall, p.main_legend
        FROM friends f
        JOIN players p ON p.id = f.player_id
        WHERE f.career_id = ?
        """,
        (career_id,),
    ).fetchall()
    if not f_rows:
        return []

    invites_triggered: list[dict] = []
    now = datetime.now().isoformat(timespec="seconds")

    # Enforce a 4-day career-wide cooldown between Friend 2v2 callout days + ~25% daily gate
    # so invites feel organic (~1x per week) instead of firing every single day!
    last_inbox_inv = conn.execute(
        "SELECT MAX(event_date) FROM inbox_messages WHERE career_id = ? AND category = 'friend_2v2_invite' AND COALESCE(event_date, '') < ?",
        (career_id, iso_date),
    ).fetchone()[0]
    last_friend_inv = conn.execute(
        "SELECT MAX(online_refreshed_date) FROM friends WHERE career_id = ? AND wants_2v2_today = 1 AND COALESCE(online_refreshed_date, '') < ?",
        (career_id, iso_date),
    ).fetchone()[0]
    last_dismissed_inv = conn.execute(
        "SELECT MAX(invite_dismissed_date) FROM friends WHERE career_id = ? AND COALESCE(invite_dismissed_date, '') < ?",
        (career_id, iso_date),
    ).fetchone()[0]

    last_inv_date = max(
        [d for d in (last_inbox_inv, last_friend_inv, last_dismissed_inv) if d],
        default=None,
    )
    days_since_last_inv = 999
    if last_inv_date:
        try:
            days_since_last_inv = (date.fromisoformat(iso_date[:10]) - date.fromisoformat(str(last_inv_date)[:10])).days
        except Exception:
            days_since_last_inv = 999

    already_invited_today = bool(
        conn.execute(
            "SELECT 1 FROM friends WHERE career_id = ? AND online_refreshed_date = ? AND wants_2v2_today = 1 LIMIT 1",
            (career_id, iso_date),
        ).fetchone()
    )
    day_gate_roll = _daily_friend_roll(career_id, 0, iso_date + ":2v2_day")
    can_trigger_invite_today = (
        (not already_invited_today)
        and (days_since_last_inv >= 4)
        and (day_gate_roll < 0.25)
    )

    updates_pending: list[dict] = []
    eligible_inviters: list[tuple[float, dict]] = []

    for fr in f_rows:
        f_reg = (
            fr["bootcamp_region"]
            if (fr["bootcamp_region"] and (fr["bootcamp_weeks_remaining"] or 0) > 0)
            else fr["region"]
        )
        # Immediately revoke any stale 2v2 invite from an out-of-server friend (e.g. user started Bootcamp!)
        if f_reg != active_reg and int(fr["wants_2v2_today"] or 0) == 1:
            conn.execute(
                "UPDATE friends SET wants_2v2_today = 0, status_text = 'Online • Outro Servidor' WHERE id = ?",
                (fr["id"],),
            )
            dismiss_friend_invite(conn, career_id, int(fr["player_id"]), inbox_status="expired")
        if fr["online_refreshed_date"] == iso_date:
            continue
        r1 = _daily_friend_roll(career_id, fr["player_id"], iso_date)
        r2 = _daily_friend_roll(career_id, fr["player_id"], iso_date + ":status")
        r3 = _daily_friend_roll(career_id, fr["player_id"], iso_date + ":inv")

        same_org = bool(user_org_id and fr["organization_id"] == user_org_id)
        online_prob = min(0.88, 0.56 + int(fr["friendship_level"] or 1) * 0.04 + (0.12 if same_org else 0.0))
        is_online = 1 if r1 < online_prob else 0

        if is_online:
            if f_reg != active_reg:
                status_text = f"Online • Servidor {f_reg}"
            elif r2 < 0.52:
                status_text = "Online • Disponível p/ 2v2"
            elif r2 < 0.78:
                status_text = "Online • Em Fila Ranked 1v1"
            else:
                status_text = "Online • Treinando"
            item = {
                "id": fr["id"],
                "player_id": fr["player_id"],
                "name": fr["name"],
                "is_online": 1,
                "status_text": status_text,
                "wants_2v2": 0,
            }
            if can_trigger_invite_today and f_reg == active_reg:
                priority = r3 - (0.12 if same_org else 0.0) - min(0.10, int(fr["friendship_level"] or 1) * 0.02)
                eligible_inviters.append((priority, item))
        else:
            item = {
                "id": fr["id"],
                "player_id": fr["player_id"],
                "name": fr["name"],
                "is_online": 0,
                "status_text": "Offline",
                "wants_2v2": 0,
            }
        updates_pending.append(item)

    if can_trigger_invite_today and eligible_inviters:
        eligible_inviters.sort(key=lambda pair: pair[0])
        chosen = eligible_inviters[0][1]
        chosen["wants_2v2"] = 1
        chosen["status_text"] = "Online • Te chamou p/ Ranked 2v2!"
        invites_triggered.append({"player_id": chosen["player_id"], "name": chosen["name"]})

    for item in updates_pending:
        conn.execute(
            """
            UPDATE friends
            SET is_online_today = ?, status_text = ?, online_refreshed_date = ?,
                wants_2v2_today = ?, invite_dismissed_date = CASE WHEN ? = 1 THEN NULL ELSE invite_dismissed_date END
            WHERE id = ?
            """,
            (item["is_online"], item["status_text"], iso_date, item["wants_2v2"], item["wants_2v2"], item["id"]),
        )

    if send_inbox_invite and invites_triggered:
        first_inv = invites_triggered[0]
        # Only send at most 1 non-blocking friend invite email per day
        already_inv = conn.execute(
            "SELECT 1 FROM inbox_messages WHERE career_id = ? AND event_date = ? AND category = 'friend_2v2_invite' LIMIT 1",
            (career_id, iso_date),
        ).fetchone()
        if not already_inv:
            conn.execute(
                """
                INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                VALUES (?, ?, ?, ?, 'friend_2v2_invite', ?, ?, ?, 'unread', ?)
                """,
                (
                    career_id, career["season"], career["week"], iso_date,
                    f"Convite de Amigo: {first_inv['name']} quer jogar Ranked 2v2!",
                    f"Seu amigo {first_inv['name']} está online hoje e te chamou para puxar fila Ranked 2v2 juntos! "
                    f"Você pode aceitar direto pela Lista de Amigos no Painel Principal (sem perder sua dupla de Camps!).",
                    json.dumps(
                        {"friend_player_id": int(first_inv["player_id"]), "friend_name": str(first_inv["name"])},
                        ensure_ascii=False,
                    ),
                    now,
                ),
            )
    return invites_triggered


def add_friend(conn: sqlite3.Connection, career_id: int, target_player_id: int) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    if target_player_id == uid:
        raise ValueError("Você não pode adicionar a si mesmo como amigo.")

    user = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
    target = conn.execute(
        "SELECT * FROM players WHERE id = ? AND career_id = ? AND is_user = 0",
        (target_player_id, career_id),
    ).fetchone()
    if not target:
        raise ValueError("Jogador não encontrado.")

    already = conn.execute(
        "SELECT id FROM friends WHERE career_id = ? AND player_id = ?",
        (career_id, target_player_id),
    ).fetchone()
    if already:
        return {"accepted": True, "already_friend": True, "reason": f"{target['name']} já está na sua lista de amigos!"}

    same_org = bool(user["organization_id"] and user["organization_id"] == target["organization_id"])
    same_reg = target["region"] == user["region"]
    has_duo = bool(
        conn.execute(
            """
            SELECT 1 FROM duos
            WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
            LIMIT 1
            """,
            (career_id, uid, target_player_id, target_player_id, uid),
        ).fetchone()
    )
    from app.engine.relationships import (
        is_player_zattana,
        is_player_zattana_npc,
        on_secret_character_befriended,
    )
    # Zattana warmly accepts so the user can initiate her affinity protocol via Add Friend.
    # 4nto receives ZERO secret treatment unless already unlocked via 7 clicks on her avatar!
    is_secret_target = is_player_zattana(conn, career_id, target_player_id) or is_player_zattana_npc(
        conn, career_id, target_player_id
    )

    ovr_gap = int(target["overall"]) - int(user["overall"])
    score = (
        64
        - max(0, ovr_gap) * 2.4
        + int(career["reputation"] or 10) * 0.45
        + (35 if same_org else 0)
        + (40 if has_duo else 0)
        + (35 if is_secret_target else 0)
        + (12 if same_reg else 0)
        + (10 if target["is_retired_legend"] else 0)
    )
    if score < 38:
        return {
            "accepted": False,
            "reason": (
                f"{target['name']} ({target['overall']} OVR) ainda não aceitou seu pedido de amizade. "
                f"Suba seu OVR/Reputação ou jogue na mesma ORG para se aproximarem!"
            ),
        }

    iso_date = career["career_date"] or "2026-01-05"
    conn.execute(
        """
        INSERT INTO friends (
            career_id, player_id, friendship_level, games_played_together,
            is_online_today, status_text, online_refreshed_date, wants_2v2_today, added_date
        ) VALUES (?, ?, ?, 0, 1, 'Online • Disponível p/ 2v2', ?, 0, ?)
        """,
        (career_id, target_player_id, 2 if (same_org or has_duo or is_secret_target) else 1, iso_date, iso_date),
    )
    protocol_active = on_secret_character_befriended(conn, career_id, target_player_id)
    is_regen = bool(target["is_newgen"] if "is_newgen" in target.keys() else 0)
    if protocol_active:
        msg = f"{target['name']} aceitou seu pedido de amizade! Você desbloqueou o Chat Privado com ela no Perfil dela! ✨"
    elif is_regen:
        msg = (
            f"✨ Você encontrou um Regen! {target['name']} ({target['region']}) aceitou sua amizade — "
            f"uma joia rara gerada pela nova geração do circuito!"
        )
    else:
        msg = (
            f"{target['name']} aceitou seu pedido de amizade! "
            f"Agora aparece na sua Lista de Amigos (com +12 Sinergia em duplas 2v2 e convites ocasionais para jogar!)."
        )
    return {
        "accepted": True,
        "player_id": target_player_id,
        "player_name": target["name"],
        "found_regen": is_regen,
        "reason": msg,
    }


def remove_friend(conn: sqlite3.Connection, career_id: int, target_player_id: int) -> dict:
    conn.execute(
        "DELETE FROM friends WHERE career_id = ? AND player_id = ?",
        (career_id, target_player_id),
    )
    return {"removed": target_player_id}


def dismiss_friend_invite(
    conn: sqlite3.Connection,
    career_id: int,
    friend_player_id: int,
    inbox_status: str = "declined",
) -> dict:
    career = conn.execute("SELECT career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    iso_date = career["career_date"] if career else None
    conn.execute(
        """
        UPDATE friends
        SET wants_2v2_today = 0, invite_dismissed_date = ?,
            status_text = CASE WHEN is_online_today = 1 THEN 'Online • Disponível p/ 2v2' ELSE 'Offline' END
        WHERE career_id = ? AND player_id = ?
        """,
        (iso_date, career_id, friend_player_id),
    )
    # Keep Inbox synchronized so accepting/dismissing from Dashboard also resolves the friend_2v2_invite email!
    safe_status = inbox_status if inbox_status in ("accepted", "declined", "expired") else "declined"
    pending_rows = conn.execute(
        """
        SELECT id, payload_json FROM inbox_messages
        WHERE career_id = ? AND category = 'friend_2v2_invite' AND status IN ('unread', 'read')
        """,
        (career_id,),
    ).fetchall()
    for row in pending_rows:
        raw_p = str(row["payload_json"] or "")
        pid_match = None
        try:
            pid_match = int((json.loads(raw_p) or {}).get("friend_player_id") or 0)
        except Exception:
            import re
            m = re.search(r'"friend_player_id"\s*:\s*(\d+)', raw_p)
            if m:
                pid_match = int(m.group(1))
        if pid_match == int(friend_player_id):
            conn.execute("UPDATE inbox_messages SET status = ? WHERE id = ?", (safe_status, row["id"]))
    return {"dismissed": friend_player_id}


def get_friends_list(conn: sqlite3.Connection, career_id: int) -> list[dict]:
    career = conn.execute(
        "SELECT user_player_id, career_date, region, bootcamp_region, bootcamp_weeks_remaining FROM careers WHERE id = ?",
        (career_id,),
    ).fetchone()
    if not career:
        return []
    uid = career["user_player_id"]
    iso_date = career["career_date"] or "2026-01-05"
    active_reg = (
        career["bootcamp_region"]
        if (career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0)
        else career["region"]
    )
    refresh_daily_friends_status(conn, career_id, iso_date, send_inbox_invite=False)

    rows = conn.execute(
        """
        SELECT f.*, p.name, p.region, p.bootcamp_region, p.bootcamp_weeks_remaining,
               p.overall, p.elo_1v1, p.wins_1v1, p.main_legend,
               p.equipped_skin_id,
               p.main_legend_level, p.secondary_legend, p.secondary_legend_level, p.account_level,
               p.bcx_titles_1v1, p.bcx_titles_2v2, p.midseason_titles_1v1, p.midseason_titles_2v2,
               p.equipped_title, p.organization_id,
               o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
        FROM friends f
        JOIN players p ON p.id = f.player_id
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE f.career_id = ?
        ORDER BY f.wants_2v2_today DESC, f.is_online_today DESC, f.friendship_level DESC, p.overall DESC
        """,
        (career_id,),
    ).fetchall()

    from app.engine.relationships import is_character_protocol_active
    secret_rels = {
        int(sr["player_id"]): sr
        for sr in conn.execute(
            """
            SELECT cr.id, cr.player_id, cr.character_key, cr.relationship_stage, cr.affinity,
                   cr.secret_potential_unlocked, cr.is_dating,
                   (SELECT COUNT(*) FROM character_chat_messages m
                    WHERE m.relationship_id = cr.id AND m.sender = 'npc' AND m.is_read = 0) AS unread_count
            FROM character_relationships cr
            WHERE cr.career_id = ?
            """,
            (career_id,),
        ).fetchall()
        if is_character_protocol_active(conn, career_id, str(sr["character_key"]))
    }

    out = []
    for r in rows:
        duo_r = conn.execute(
            """
            SELECT id, elo_2v2, wins, losses, chemistry, md10_games, md10_completed, is_camp_duo
            FROM duos
            WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
            ORDER BY is_active DESC, id DESC LIMIT 1
            """,
            (career_id, uid, r["player_id"], r["player_id"], uid),
        ).fetchone()
        prestige = build_player_prestige_fields(conn, r, active_legend=r["main_legend"])
        srel = secret_rels.get(int(r["player_id"]))
        is_z = srel is not None
        eff_reg = (
            r["bootcamp_region"]
            if (r["bootcamp_region"] and (r["bootcamp_weeks_remaining"] or 0) > 0)
            else r["region"]
        )
        same_srv = eff_reg == active_reg
        out.append(
            {
                "id": r["id"],
                "player_id": r["player_id"],
                "name": r["name"],
                "tagged_name": format_tagged_name(r["name"], r["org_name"], r["org_tag"]),
                "org_name": r["org_name"],
                "org_color": r["org_color"],
                "region": r["region"],
                "effective_region": eff_reg,
                "same_server": same_srv,
                "overall": r["overall"],
                "elo_1v1": r["elo_1v1"],
                "main_legend": r["main_legend"],
                "legend_portrait": resolve_player_portrait(r["main_legend"], r["equipped_skin_id"]),
                "equipped_title": r["equipped_title"],
                "friendship_level": int(r["friendship_level"] or 1),
                "games_played_together": int(r["games_played_together"] or 0),
                "is_online_today": bool(r["is_online_today"]),
                "is_online": bool(r["is_online_today"]),
                "status_text": r["status_text"],
                "wants_2v2_today": bool(r["wants_2v2_today"]) and same_srv,
                "added_date": r["added_date"],
                "is_zattana": is_z,
                "character_key": srel["character_key"] if srel else None,
                "unread_chat_count": int(srel["unread_count"] or 0) if srel else 0,
                "is_dating": bool(srel["is_dating"]) if srel else False,
                "relationship_stage": srel["relationship_stage"] if srel else None,
                "secret_potential_unlocked": bool(srel["secret_potential_unlocked"]) if srel else False,
                **prestige,
                "duo_with_user": (
                    {
                        "duo_id": duo_r["id"],
                        "elo_2v2": duo_r["elo_2v2"],
                        "wins": duo_r["wins"],
                        "losses": duo_r["losses"],
                        "chemistry": duo_r["chemistry"],
                        "md10_games": int(duo_r["md10_games"] or 0),
                        "md10_completed": bool(duo_r["md10_completed"]),
                        "is_camp_duo": bool(duo_r["is_camp_duo"]),
                    }
                    if duo_r
                    else None
                ),
            }
        )
    return out


# ==============================================================================
# COMPLETE PLAYER PROFILE (FOR USER AND ALL 45,000+ NPCS!)
# ==============================================================================

def _trophy_icon_kind(tier: str, placement: int) -> str:
    if tier == "bcx":
        return "bcx_gold" if placement == 1 else "bcx_podium"
    if tier == "lan":
        return "midseason_gold" if placement == 1 else "midseason_podium"
    if tier == "seasonal":
        return "seasonal_gold" if placement == 1 else "seasonal_podium"
    return "community_gold" if placement == 1 else "community_podium"


def get_player_profile(conn: sqlite3.Connection, career_id: int, player_id: int) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]

    p = conn.execute(
        """
        SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.tier AS org_tier,
               o.color_hex AS org_color, o.is_originals AS org_is_originals,
               o.is_user_owned AS org_is_user_owned
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ? AND p.career_id = ?
        """,
        (player_id, career_id),
    ).fetchone()
    if not p:
        raise ValueError("Perfil de jogador não encontrado")

    reg_rank = conn.execute(
        "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND region = ? AND elo_1v1 > ?",
        (career_id, p["region"], p["elo_1v1"]),
    ).fetchone()[0]
    glob_rank = conn.execute(
        "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND elo_1v1 > ?",
        (career_id, p["elo_1v1"]),
    ).fetchone()[0]
    pr_rank_reg = conn.execute(
        "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND region = ? AND pr_score_1v1 > ?",
        (career_id, p["region"], float(p["pr_score_1v1"] or 0.0)),
    ).fetchone()[0]
    is_val = is_player_live_valhallan(conn, career_id, p["id"], p["region"], p["elo_1v1"], p["wins_1v1"])
    r_info = rank_info_dict(p["elo_1v1"], p["wins_1v1"], reg_rank, is_valhallan_override=is_val)
    if p["is_user"] and not bool(career["md10_1v1_completed"]):
        r_info = unranked_rank_info_dict()

    prestige = build_player_prestige_fields(conn, p, active_legend=p["main_legend"])
    tot_1v1 = int(p["wins_1v1"] or 0) + int(p["losses_1v1"] or 0)
    wr_1v1 = round((int(p["wins_1v1"] or 0) / tot_1v1) * 100, 1) if tot_1v1 > 0 else 0.0

    # Active 2v2 Duos of this player
    duo_rows = conn.execute(
        """
        SELECT d.*,
               p1.name AS p1_name, p1.main_legend AS p1_leg, p1.equipped_skin_id AS p1_skin, p1.overall AS p1_ovr, p1.organization_id AS p1_org,
               o1.name AS p1_org_name, o1.tag AS p1_org_tag,
               p2.name AS p2_name, p2.main_legend AS p2_leg, p2.equipped_skin_id AS p2_skin, p2.overall AS p2_ovr, p2.organization_id AS p2_org,
               o2.name AS p2_org_name, o2.tag AS p2_org_tag
        FROM duos d
        JOIN players p1 ON p1.id = d.player1_id
        JOIN players p2 ON p2.id = d.player2_id
        LEFT JOIN organizations o1 ON o1.id = p1.organization_id
        LEFT JOIN organizations o2 ON o2.id = p2.organization_id
        WHERE d.career_id = ? AND d.is_active = 1 AND (d.player1_id = ? OR d.player2_id = ?)
        ORDER BY d.is_camp_duo DESC, d.elo_2v2 DESC
        LIMIT 12
        """,
        (career_id, p["id"], p["id"]),
    ).fetchall()
    duos_out = []
    for d in duo_rows:
        is_p1 = d["player1_id"] == p["id"]
        partner_id = d["player2_id"] if is_p1 else d["player1_id"]
        partner_name = d["p2_name"] if is_p1 else d["p1_name"]
        partner_leg = (d["p2_legend_2v2"] or d["p2_leg"]) if is_p1 else (d["p1_legend_2v2"] or d["p1_leg"])
        partner_skin = d["p2_skin"] if is_p1 else d["p1_skin"]
        partner_ovr = d["p2_ovr"] if is_p1 else d["p1_ovr"]
        partner_tagged = (
            format_tagged_name(d["p2_name"], d["p2_org_name"], d["p2_org_tag"])
            if is_p1
            else format_tagged_name(d["p1_name"], d["p1_org_name"], d["p1_org_tag"])
        )
        md10_done = bool(d["md10_completed"])
        d_val = is_duo_live_valhallan(conn, career_id, d["id"], d["region"] or p["region"], d["elo_2v2"], d["wins"] or 0, md10_done)
        d_rank = rank_info_dict(d["elo_2v2"], d["wins"] or 0, is_valhallan_override=d_val) if md10_done else unranked_rank_info_dict()
        duos_out.append(
            {
                "id": d["id"],
                "team_name": d["team_name"],
                "partner_id": partner_id,
                "partner_name": partner_name,
                "partner_tagged_name": partner_tagged,
                "partner_legend": partner_leg,
                "partner_portrait": resolve_player_portrait(partner_leg, partner_skin),
                "partner_overall": partner_ovr,
                "region": d["region"],
                "elo_2v2": d["elo_2v2"],
                "peak_elo_2v2": d["peak_elo_2v2"],
                "wins": d["wins"],
                "losses": d["losses"],
                "chemistry": d["chemistry"],
                "md10_games": int(d["md10_games"] or 0),
                "md10_completed": md10_done,
                "is_camp_duo": bool(d["is_camp_duo"]),
                "trial_status": d["trial_status"] or "none",
                "same_org": bool(d["p1_org"] and d["p1_org"] == d["p2_org"]),
                "rank_info": d_rank,
            }
        )

    # Official Titles unlocked
    titles_rows = conn.execute(
        """
        SELECT * FROM player_titles
        WHERE career_id = ? AND player_id = ?
        ORDER BY CASE tier WHEN 'bcx' THEN 0 WHEN 'lan' THEN 1 ELSE 2 END, placement ASC, year DESC, id DESC
        """,
        (career_id, p["id"]),
    ).fetchall()
    official_titles = [dict(tr) for tr in titles_rows]

    # Trophy Cabinet (with styled icon_kind!)
    trophies_out: list[dict] = []
    seen_trophy_keys: set[tuple] = set()
    if p["is_user"]:
        for tr in conn.execute(
            "SELECT * FROM trophies WHERE career_id = ? ORDER BY placement ASC, id DESC LIMIT 30",
            (career_id,),
        ).fetchall():
            k = (tr["tournament_name"], tr["mode"], tr["placement"], tr["season"])
            seen_trophy_keys.add(k)
            trophies_out.append(
                {
                    "id": f"u_{tr['id']}",
                    "tournament_name": tr["tournament_name"],
                    "mode": tr["mode"],
                    "tier": tr["tier"],
                    "placement": tr["placement"],
                    "partner_name": tr["partner_name"],
                    "prize_won": round(float(tr["prize_won"] or 0.0), 2),
                    "event_date": tr["event_date"] or f"T{tr['season']} S{tr['week']}",
                    "icon_kind": _trophy_icon_kind(tr["tier"], int(tr["placement"])),
                }
            )

    # Also collect live career tournament podiums for BOTH NPCs and User from tournament_entries!
    te_rows = conn.execute(
        """
        SELECT te.final_placement, te.prize_won, te.entry_name,
               t.id AS tid, t.name AS t_name, t.mode, t.tier, t.season, t.week, t.event_date
        FROM tournament_entries te
        JOIN tournaments t ON t.id = te.tournament_id
        LEFT JOIN duos d ON d.id = te.duo_id
        WHERE t.career_id = ? AND te.final_placement IS NOT NULL AND te.final_placement <= 3
          AND (te.player_id = ? OR d.player1_id = ? OR d.player2_id = ?)
        ORDER BY te.final_placement ASC, t.id DESC
        LIMIT 24
        """,
        (career_id, p["id"], p["id"], p["id"]),
    ).fetchall()
    for te in te_rows:
        k = (te["t_name"], te["mode"], te["final_placement"], te["season"])
        if k in seen_trophy_keys:
            continue
        seen_trophy_keys.add(k)
        trophies_out.append(
            {
                "id": f"te_{te['tid']}_{te['final_placement']}",
                "tournament_name": te["t_name"],
                "mode": te["mode"],
                "tier": te["tier"],
                "placement": int(te["final_placement"]),
                "partner_name": None,
                "prize_won": round(float(te["prize_won"] or 0.0), 2),
                "event_date": te["event_date"] or f"T{te['season']} S{te['week']}",
                "icon_kind": _trophy_icon_kind(te["tier"], int(te["final_placement"])),
            }
        )

    # Include historical major trophies from `player_titles` (placement <= 3, year <= 2025) so pro profiles shine!
    for ot in official_titles:
        if int(ot["placement"]) <= 3 and int(ot["year"]) <= 2025:
            k = (ot["tournament_name"], ot["mode"], ot["placement"], ot["year"])
            if k not in seen_trophy_keys:
                seen_trophy_keys.add(k)
                trophies_out.append(
                    {
                        "id": f"hist_{ot['id']}",
                        "tournament_name": ot["tournament_name"],
                        "mode": ot["mode"],
                        "tier": ot["tier"],
                        "placement": int(ot["placement"]),
                        "partner_name": None,
                        "prize_won": 0.0,
                        "event_date": str(ot["year"]),
                        "icon_kind": _trophy_icon_kind(ot["tier"], int(ot["placement"])),
                    }
                )

    # Legend Mastery (Full validated Top 5 Mains with live XP progress bars for ALL players!)
    if p["is_user"]:
        legend_mastery = list_player_legend_xp(conn, p["id"], limit=8)
    else:
        from app.data.top_legends import format_top_legends_for_profile
        raw_top5 = format_top_legends_for_profile(
            p["top_legends_json"] if "top_legends_json" in p.keys() else None,
            p["main_legend"],
            int(p["main_legend_level"] or 15),
            int(p["main_legend_xp"] or 0) if "main_legend_xp" in p.keys() else 0,
            secondary_legend=p["secondary_legend"],
            secondary_level=int(p["secondary_legend_level"] or 10),
            overall=int(p["overall"] or 70),
            seed_val=int(p["brawlhalla_id"] or p["id"]),
        )
        legend_mastery = [
            {
                "legend_name": it["legend_name"],
                "level": it["level"],
                "xp": it["xp"],
                "next_level_xp": it["next_level_xp"],
                "progress_pct": it["progress_pct"],
                "weapon1": it["weapon1"],
                "weapon2": it["weapon2"],
                "is_main": it["is_main"],
                "portrait_url": (
                    resolve_player_portrait(it["legend_name"], p["equipped_skin_id"])
                    if it["is_main"]
                    else it["portrait"]
                ),
                "is_gold": it["is_lv100"],
            }
            for it in raw_top5
        ]

    # Recent completed matches involving this player
    recent_s = conn.execute(
        """
        SELECT s.id, s.mode, s.round_label, s.score1, s.score2, s.winner_side,
               s.p1_a_id, s.p1_b_id, s.p2_a_id, s.p2_b_id, s.completed_at,
               t.name AS tournament_name
        FROM series s
        LEFT JOIN tournaments t ON t.id = s.tournament_id
        WHERE s.career_id = ? AND s.status = 'completed'
          AND (s.p1_a_id = ? OR s.p1_b_id = ? OR s.p2_a_id = ? OR s.p2_b_id = ?)
        ORDER BY s.id DESC LIMIT 10
        """,
        (career_id, p["id"], p["id"], p["id"], p["id"]),
    ).fetchall()
    recent_matches = []
    for sr in recent_s:
        p_side = 1 if (sr["p1_a_id"] == p["id"] or sr["p1_b_id"] == p["id"]) else 2
        won = sr["winner_side"] == p_side
        opp_ids = [x for x in ((sr["p2_a_id"], sr["p2_b_id"]) if p_side == 1 else (sr["p1_a_id"], sr["p1_b_id"])) if x]
        opp_names = (
            [r[0] for r in conn.execute(f"SELECT name FROM players WHERE id IN ({','.join('?' * len(opp_ids))})", opp_ids).fetchall()]
            if opp_ids
            else ["Adversário"]
        )
        recent_matches.append(
            {
                "series_id": sr["id"],
                "mode": sr["mode"],
                "label": sr["tournament_name"] or sr["round_label"],
                "opponent_label": " & ".join(opp_names),
                "score": f"{sr['score1']}-{sr['score2']}" if p_side == 1 else f"{sr['score2']}-{sr['score1']}",
                "won": won,
                "completed_at": sr["completed_at"],
            }
        )

    # Relationship & Interactive Actions (when viewing an NPC!)
    relationship = None
    if not p["is_user"]:
        user_row = conn.execute("SELECT organization_id FROM players WHERE id = ?", (uid,)).fetchone()
        user_org = conn.execute(
            "SELECT id, name, tag FROM organizations WHERE career_id = ? AND is_user_owned = 1 LIMIT 1",
            (career_id,),
        ).fetchone()
        f_row = conn.execute(
            "SELECT * FROM friends WHERE career_id = ? AND player_id = ?",
            (career_id, p["id"]),
        ).fetchone()
        if f_row and f_row["online_refreshed_date"] != career["career_date"]:
            refresh_daily_friends_status(conn, career_id, career["career_date"] or "2026-01-05")
            f_row = conn.execute(
                "SELECT * FROM friends WHERE career_id = ? AND player_id = ?",
                (career_id, p["id"]),
            ).fetchone()

        duo_with_user = conn.execute(
            """
            SELECT * FROM duos
            WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
            ORDER BY is_active DESC, id DESC LIMIT 1
            """,
            (career_id, uid, p["id"], p["id"], uid),
        ).fetchone()

        from app.engine.org_manager import estimate_player_contract_terms
        from app.engine.season import _effective_user_region, effective_player_region
        terms = estimate_player_contract_terms(int(p["overall"]), int(p["potential"]))
        buyout = round(terms["weekly_salary"] * 3.0, 0) if p["organization_id"] else 0.0
        locked_originals = bool(p["is_retired_legend"] or p["org_is_originals"])
        in_user_org = bool(user_org and p["organization_id"] == user_org["id"])
        u_srv = _effective_user_region(career)
        p_srv = effective_player_region(p)

        relationship = {
            "is_friend": bool(f_row),
            "friendship_level": int(f_row["friendship_level"]) if f_row else 0,
            "is_online_today": bool(f_row["is_online_today"]) if f_row else False,
            "status_text": f_row["status_text"] if f_row else "Não adicionado",
            "wants_2v2_today": bool(f_row["wants_2v2_today"]) if f_row else False,
            "same_active_server": bool(u_srv == p_srv),
            "user_active_server": u_srv,
            "player_active_server": p_srv,
            "user_owns_org": bool(user_org),
            "user_org_name": user_org["name"] if user_org else None,
            "in_user_org": in_user_org,
            "is_same_org": bool(user_row and user_row["organization_id"] and user_row["organization_id"] == p["organization_id"]),
            "locked_originals": locked_originals,
            "can_invite_org": bool(user_org and not in_user_org and not locked_originals),
            "org_weekly_salary": terms["weekly_salary"],
            "org_total_upfront": terms["signing_bonus"] + buyout,
            "is_camp_duo_with_user": bool(duo_with_user and duo_with_user["is_active"] and duo_with_user["is_camp_duo"]),
            "is_ranked_partner_with_user": bool(duo_with_user and duo_with_user["is_active"]),
            "existing_duo_with_user": (
                {
                    "id": duo_with_user["id"],
                    "elo_2v2": duo_with_user["elo_2v2"],
                    "wins": duo_with_user["wins"],
                    "losses": duo_with_user["losses"],
                    "chemistry": duo_with_user["chemistry"],
                    "md10_games": int(duo_with_user["md10_games"] or 0),
                    "md10_completed": bool(duo_with_user["md10_completed"]),
                    "is_camp_duo": bool(duo_with_user["is_camp_duo"]),
                }
                if duo_with_user
                else None
            ),
        }

    # IMPORTANT: Notice we intentionally omit `elo_2v2_individual` here —
    # Individual 2v2 ELO is shown ONLY in the Post-Match Summary per user specification!
    skin_meta = skin_metadata_for_legend(p["main_legend"], p["equipped_skin_id"])
    from app.engine.longevity import format_career_phase, format_lan_badge, get_rivalry_info, list_career_rivalries
    p_keys = p.keys()
    lan_val = int(p["lan_factor"] or 75) if "lan_factor" in p_keys else 75
    phase_val = str(p["career_phase"] or "normal") if "career_phase" in p_keys else "normal"
    phase_wks = int(p["phase_weeks_left"] or 0) if "phase_weeks_left" in p_keys else 0
    player_card = {
        "id": p["id"],
        "name": p["name"],
        "tagged_name": format_tagged_name(p["name"], p["org_name"], p["org_tag"]),
        "is_user": bool(p["is_user"]),
        "is_retired_legend": bool(p["is_retired_legend"]),
        "age": int(p["age"] or 19) if "age" in p_keys else 19,
        "is_newgen": bool(p["is_newgen"]) if "is_newgen" in p_keys else False,
        "spawned_year": p["spawned_year"] if "spawned_year" in p_keys else None,
        "lan_factor": lan_val,
        "lan_badge": format_lan_badge(lan_val),
        "career_phase": phase_val,
        "career_phase_info": format_career_phase(phase_val, phase_wks),
        "region": p["region"],
        "bootcamp_region": p["bootcamp_region"],
        "bootcamp_weeks_remaining": int(p["bootcamp_weeks_remaining"] or 0),
        "org_id": p["organization_id"],
        "org_name": p["org_name"],
        "org_tag": p["org_tag"],
        "org_color": p["org_color"],
        "equipped_title": p["equipped_title"],
        "equipped_skin_id": skin_meta["equipped_skin_id"],
        "equipped_skin_name": skin_meta["equipped_skin_name"],
        "equipped_skin_category": skin_meta["equipped_skin_category"],
        "equipped_skin_origin": skin_meta["equipped_skin_origin"],
        "main_legend": p["main_legend"],
        "secondary_legend": p["secondary_legend"],
        "legend_portrait": skin_meta["portrait"],
        "secondary_portrait": legend_portrait_url(p["secondary_legend"]),
        "weapon1": p["weapon1"],
        "weapon2": p["weapon2"],
        "archetype": p["archetype"],
        "overall": p["overall"],
        "potential": p["potential"],
        "neutral": p["neutral"],
        "punish": p["punish"],
        "edgeguard": p["edgeguard"],
        "mental": p["mental"],
        "teamplay": p["teamplay"],
        "form": p["form"],
        "elo_1v1": p["elo_1v1"],
        "peak_elo_1v1": p["peak_elo_1v1"],
        "wins_1v1": p["wins_1v1"],
        "losses_1v1": p["losses_1v1"],
        "winrate_1v1": wr_1v1,
        "regional_rank_1v1": reg_rank,
        "global_rank_1v1": glob_rank,
        "pr_score_1v1": round(float(p["pr_score_1v1"] or 0.0), 1),
        "pr_rank_region_1v1": pr_rank_reg,
        "earnings": round(float(p["earnings"] or 0.0), 2),
        "titles_1v1": int(p["titles_1v1"] or 0),
        "titles_2v2": int(p["titles_2v2"] or 0),
        "circuit_points_1v1": int(p["circuit_points_1v1"] or 0),
        "circuit_points_2v2": int(p["circuit_points_2v2"] or 0),
        "rank_info": r_info,
        "md10_1v1_games": (
            int(career["md10_1v1_games"])
            if (p["is_user"] and "md10_1v1_games" in career.keys() and career["md10_1v1_games"] is not None)
            else 10
        ),
        "md10_1v1_completed": bool(career["md10_1v1_completed"]) if p["is_user"] else True,
        **prestige,
    }

    # Secret character relationship metadata (Zattana OR unlocked 4nto — ZERO spoiler on 4nto until 7x clicked!)
    from app.engine.relationships import (
        get_character_key_for_player,
        get_character_relationship_summary,
    )
    secret_relationship = None
    partner_romance = None
    char_key = get_character_key_for_player(conn, career_id, p["id"])
    if char_key:
        c_sum = get_character_relationship_summary(conn, career_id, char_key, mark_read=False)
        if c_sum:
            secret_relationship = {
                "character_key": char_key,
                "relationship_stage": c_sum["relationship_stage"],
                "stage_label": c_sum["stage_label"],
                "affinity": c_sum["affinity"],
                "secret_potential_unlocked": c_sum["secret_potential_unlocked"],
                "target_overall": c_sum["target_overall"],
                "target_potential": c_sum["target_potential"],
                "is_dating": c_sum["is_dating"],
                "dating_since_date": c_sum["dating_since_date"],
                "days_met": c_sum["days_met"],
                "confess_min_affinity": c_sum["confess_min_affinity"],
                "confess_min_days": c_sum["confess_min_days"],
                "in_user_org": c_sum["in_user_org"],
                "org_energy_bonus": c_sum["org_energy_bonus"],
                "can_confess": c_sum["can_confess"],
                "can_chat": True,
                "unread_count": c_sum["unread_count"],
                "gemini_configured": c_sum["gemini"]["configured"],
            }
    elif p["is_user"]:
        z_row = conn.execute(
            """
            SELECT cr.character_key, cr.player_id, cr.is_dating, cr.dating_since_date, cr.affinity,
                   p.name, p.main_legend, p.equipped_skin_id
            FROM character_relationships cr
            JOIN players p ON p.id = cr.player_id
            WHERE cr.career_id = ? AND cr.is_dating = 1
            ORDER BY cr.id DESC LIMIT 1
            """,
            (career_id,),
        ).fetchone()
        if z_row:
            partner_romance = {
                "character_key": z_row["character_key"],
                "player_id": z_row["player_id"],
                "name": z_row["name"],
                "legend_portrait": resolve_player_portrait(z_row["main_legend"], z_row["equipped_skin_id"]),
                "dating_since_date": z_row["dating_since_date"],
                "affinity": z_row["affinity"],
            }

    skins_summary = None
    if p["is_user"]:
        from app.data.skins import SKIN_UNLOCK_LEGEND_LEVEL, SKINS_CATALOG
        from app.engine.skins import get_player_legend_levels
        lv_map = get_player_legend_levels(conn, int(p["id"]))
        owned_rows = conn.execute(
            "SELECT skin_id, legend_name, is_equipped FROM player_skins WHERE career_id = ? AND player_id = ?",
            (career_id, p["id"]),
        ).fetchall()
        owned_ids = {r["skin_id"] for r in owned_rows}
        eq_by_leg = {r["legend_name"]: r["skin_id"] for r in owned_rows if r["is_equipped"]}
        unlocked_cnt = sum(
            1
            for s in SKINS_CATALOG
            if lv_map.get(s.legend_name, 1) >= SKIN_UNLOCK_LEGEND_LEVEL or s.skin_id in owned_ids
        )
        skins_summary = {
            "legend_levels": lv_map,
            "equipped_by_legend": eq_by_leg,
            "unlocked_skins_count": unlocked_cnt,
            "owned_count": len(owned_ids),
            "total_skins": len(SKINS_CATALOG),
        }

    from app.engine.awards import get_player_hltv_awards
    hltv_awards = get_player_hltv_awards(conn, career_id, p["id"])
    rivalry_h2h = get_rivalry_info(conn, career_id, p["id"]) if not p["is_user"] else None
    user_rivalries = list_career_rivalries(conn, career_id, only_official=False, limit=12) if p["is_user"] else []

    return {
        "player": player_card,
        "career_stats": (
            {
                "cash": round(float(career["cash"] or 0.0), 2),
                "fanbase": int(career["fanbase"] or 0),
                "energy": int(career["energy"] or 100),
                "reputation": int(career["reputation"] or 0),
            }
            if p["is_user"]
            else None
        ),
        "skins_summary": skins_summary,
        "duos": duos_out,
        "trophies": trophies_out,
        "official_titles": official_titles,
        "hltv_awards": hltv_awards,
        "rivalry_h2h": rivalry_h2h,
        "rivalries": user_rivalries,
        "legend_mastery": legend_mastery,
        "recent_matches": recent_matches,
        "relationship": relationship,
        "secret_relationship": secret_relationship,
        "partner_romance": partner_romance,
    }


def apply_user_hacktools(conn: sqlite3.Connection, career_id: int, updates: dict) -> dict:
    """Secret Dev/HackTools editor (unlocked by clicking 7x on your avatar in Player Profile)."""
    from app.data.legends import normalize_legend
    from app.engine.meta_2v2 import xp_required_for_level

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    user = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
    if not user:
        raise ValueError("Jogador da carreira não encontrado")

    p_fields: dict[str, object] = {}

    # Overall & individual stats
    explicit_stats = {
        k: max(1, min(99, int(updates[k])))
        for k in ("neutral", "punish", "edgeguard", "mental", "teamplay")
        if updates.get(k) is not None
    }
    new_ovr = max(1, min(99, int(updates["overall"]))) if updates.get("overall") is not None else int(user["overall"])
    if updates.get("overall") is not None and not explicit_stats:
        for k in ("neutral", "punish", "edgeguard", "mental", "teamplay"):
            p_fields[k] = new_ovr
        p_fields["overall"] = new_ovr
    else:
        for k, v in explicit_stats.items():
            p_fields[k] = v
        if updates.get("overall") is not None:
            p_fields["overall"] = new_ovr
        elif explicit_stats:
            s_vals = [
                int(p_fields.get(k, user[k]))
                for k in ("neutral", "punish", "edgeguard", "mental", "teamplay")
            ]
            new_ovr = max(1, min(99, round(sum(s_vals) / len(s_vals))))
            p_fields["overall"] = new_ovr

    if updates.get("potential") is not None:
        new_pot = max(new_ovr, min(99, int(updates["potential"])))
        p_fields["potential"] = new_pot
    elif new_ovr > int(user["potential"]):
        p_fields["potential"] = new_ovr

    if updates.get("elo_1v1") is not None:
        e1 = max(800, min(4000, int(updates["elo_1v1"])))
        p_fields["elo_1v1"] = e1
        p_fields["peak_elo_1v1"] = max(int(user["peak_elo_1v1"] or e1), e1)

    if updates.get("wins_1v1") is not None:
        p_fields["wins_1v1"] = max(0, min(9999, int(updates["wins_1v1"])))

    if updates.get("earnings") is not None:
        p_fields["earnings"] = max(0.0, float(updates["earnings"]))

    if updates.get("main_legend_level") is not None:
        lv = max(1, min(100, int(updates["main_legend_level"])))
        p_fields["main_legend_level"] = lv
        leg = normalize_legend(user["main_legend"])
        req_xp = xp_required_for_level(lv)
        p_fields["main_legend_xp"] = req_xp
        xp_row = conn.execute(
            "SELECT id FROM player_legend_xp WHERE player_id = ? AND legend_name = ?",
            (uid, leg),
        ).fetchone()
        if xp_row:
            conn.execute(
                "UPDATE player_legend_xp SET xp = ?, level = ? WHERE id = ?",
                (req_xp, lv, xp_row["id"]),
            )
        else:
            conn.execute(
                "INSERT INTO player_legend_xp (career_id, player_id, legend_name, xp, level, games_played, wins) VALUES (?, ?, ?, ?, ?, 0, 0)",
                (career_id, uid, leg, req_xp, lv),
            )

    if p_fields:
        if "overall" in p_fields:
            p_fields["peak_overall"] = max(int(user["peak_overall"] or 0) if "peak_overall" in user.keys() else 0, int(p_fields["overall"]))
        set_sql = ", ".join(f"{k} = ?" for k in p_fields)
        conn.execute(f"UPDATE players SET {set_sql} WHERE id = ?", list(p_fields.values()) + [uid])

    # Active 2v2 Camp Duo ELO override
    if updates.get("elo_2v2") is not None:
        e2 = max(800, min(4000, int(updates["elo_2v2"])))
        duo = conn.execute(
            """
            SELECT id, peak_elo_2v2 FROM duos
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
            ORDER BY is_camp_duo DESC, id DESC LIMIT 1
            """,
            (career_id, uid, uid),
        ).fetchone()
        if duo:
            conn.execute(
                """
                UPDATE duos
                SET elo_2v2 = ?, peak_elo_2v2 = MAX(COALESCE(peak_elo_2v2, ?), ?),
                    md10_games = 10, md10_completed = 1
                WHERE id = ?
                """,
                (e2, e2, e2, duo["id"]),
            )
        conn.execute(
            "UPDATE players SET elo_2v2 = ?, peak_elo_2v2 = MAX(COALESCE(peak_elo_2v2, ?), ?), elo_2v2_individual = ? WHERE id = ?",
            (e2, e2, e2, e2, uid),
        )

    # Career resources (cash, fanbase, energy, reputation, md10_1v1)
    c_fields: dict[str, object] = {}
    if updates.get("cash") is not None:
        c_fields["cash"] = max(0.0, min(99999999.0, float(updates["cash"])))
    if updates.get("fanbase") is not None:
        c_fields["fanbase"] = max(0, min(99999999, int(updates["fanbase"])))
    if updates.get("energy") is not None:
        c_fields["energy"] = max(0, min(100, int(updates["energy"])))
    if updates.get("reputation") is not None:
        c_fields["reputation"] = max(0, min(100, int(updates["reputation"])))
    if updates.get("elo_1v1") is not None:
        c_fields["md10_1v1_games"] = 10
        c_fields["md10_1v1_completed"] = 1
    if c_fields:
        c_fields["updated_at"] = datetime.now().isoformat(timespec="seconds")
        c_sql = ", ".join(f"{k} = ?" for k in c_fields)
        conn.execute(f"UPDATE careers SET {c_sql} WHERE id = ?", list(c_fields.values()) + [career_id])

    from app.engine.relationships import sync_zattana_secret_potential
    sync_zattana_secret_potential(conn, career_id)

    return {"ok": True, "message": "HackTools aplicado com sucesso!"}
