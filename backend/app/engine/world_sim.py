"""
Living World Simulation & Power Ranking (PR) Engine!
Runs every week skip in <0.35s across 45,000+ players and 2,250+ duos:
  1. Variable Weekly Ranked 1v1 & 2v2 Grinding (ELO swings, hot streaks, slumps, dynamic Valhallan battles!)
  2. Organic NPC Attribute & Overall Evolution + Breakout Talents + Veteran Drift
  3. Active Free-Agent Hiring & ORG Transfer Market (ORGs freely recruit unsigned talent!)
  4. Random Emergence of New Serious Brawlhalla Clans & Esports ORGs
  5. Other-Region Simulated Camps (Global Earnings & PR growth across all 9 servers!)
  6. Authentic Power Ranking (PR) Engine used to seed every tournament!
"""

from datetime import datetime
import math
import random
import sqlite3
from typing import Optional

from app.data.pr_2026 import SECRET_PRODIGY_BH_ID
from app.data.top_legends import add_xp_to_top_legends
from app.engine.elo import recalculate_player_overall


def _fast_level_from_xp(xp: int) -> int:
    """Fast O(1) exact level calculation matching meta_2v2.xp_required_for_level (140 * (lvl-1)^1.62)."""
    if xp < 140:
        return 1
    est = min(100, 1 + int((xp / 140.0) ** (1.0 / 1.62)))
    while est < 100 and xp >= round(140 * (est ** 1.62)):
        est += 1
    while est > 1 and xp < round(140 * ((est - 1) ** 1.62)):
        est -= 1
    return est

ALL_REGIONS = ["BRZ", "US-E", "US-W", "EU", "MENA", "SAF", "SEA", "AUS", "JPN"]

# Authentic Brawlhalla OVR -> Target 1v1 ELO piecewise anchors (calibrated to real BRZ/NA/EU ladder!).
# Eliminates low-OVR ELO inflation (e.g., 72-79 OVR inflating to 2400-2600!) while keeping 84-98 OVR Valhallan authentic.
_OVR_ELO_ANCHORS: list[tuple[float, float]] = [
    (50.0, 1120.0),
    (60.0, 1280.0),
    (65.0, 1490.0),
    (70.0, 1700.0),
    (72.0, 1880.0),
    (73.0, 1965.0),
    (74.0, 2030.0),
    (75.0, 2095.0),
    (76.0, 2155.0),
    (77.0, 2215.0),
    (78.0, 2265.0),
    (79.0, 2315.0),
    (80.0, 2370.0),
    (82.0, 2440.0),
    (85.0, 2545.0),
    (88.0, 2645.0),
    (91.0, 2745.0),
    (94.0, 2835.0),
    (97.0, 2925.0),
    (99.0, 2990.0),
]


def ovr_to_target_elo(ovr: float, form: float = 75.0) -> float:
    """Maps player Overall + Form to realistic Brawlhalla 1v1 ELO (prevents 75-79 OVR inflation into 2500-2600!)."""
    o = max(45.0, min(99.0, float(ovr)))
    if o <= _OVR_ELO_ANCHORS[0][0]:
        base = _OVR_ELO_ANCHORS[0][1] - (_OVR_ELO_ANCHORS[0][0] - o) * 18.0
    elif o >= _OVR_ELO_ANCHORS[-1][0]:
        base = _OVR_ELO_ANCHORS[-1][1]
    else:
        base = 1700.0
        for i in range(len(_OVR_ELO_ANCHORS) - 1):
            x0, y0 = _OVR_ELO_ANCHORS[i]
            x1, y1 = _OVR_ELO_ANCHORS[i + 1]
            if x0 <= o <= x1:
                t = (o - x0) / max(0.001, x1 - x0)
                base = y0 + (y1 - y0) * t
                break
    return base + (float(form) - 75.0) * 1.5


def ovr_elo_ceiling(ovr: float) -> int:
    """Realistic hard ceiling per OVR so an OVR 75-79 grinder NEVER flukes into 2500-2600 ELO!"""
    base = ovr_to_target_elo(ovr, form=75.0)
    margin = 85.0 if ovr < 80 else (105.0 if ovr < 85 else (125.0 if ovr < 90 else 150.0))
    return int(round(min(3120.0, base + margin)))

# Real serious Brawlhalla Clan / Esports ORG pool for organic circuit expansion!
# (name, tag, color_hex, preferred_tier)
EMERGING_CLAN_ORGS: list[tuple[str, str, str, int]] = [
    ("Krypton Esports", "KRY", "#38bdf8", 2),
    ("Omen Gaming", "OMN", "#a855f7", 2),
    ("Vanguard", "VGD", "#f59e0b", 2),
    ("Frostbite", "FRB", "#22d3ee", 2),
    ("Aether Esports", "AET", "#60a5fa", 2),
    ("Requiem", "RQM", "#f43f5e", 2),
    ("Eclipse Gaming", "ECL", "#c084fc", 2),
    ("Obsidian", "OBS", "#94a3b8", 2),
    ("Ascend Esports", "ASC", "#34d399", 2),
    ("Hyperion", "HYP", "#fb923c", 2),
    ("Sovereign", "SVR", "#facc15", 2),
    ("Solstice", "SLS", "#fbbf24", 3),
    ("Valiant", "VLT", "#38b6ff", 2),
    ("Pinnacle Esports", "PNC", "#2dd4bf", 2),
    ("Kuro Clan", "KRO", "#e11d48", 3),
    ("Nocturne", "NCT", "#818cf8", 2),
    ("Dominion", "DMN", "#ef4444", 2),
    ("Calamity", "CLM", "#f97316", 3),
    ("Polaris", "PLR", "#06b6d4", 2),
    ("Stratos Esports", "STR", "#0ea5e9", 3),
    ("Zenith", "ZNT", "#eab308", 2),
    ("Mirage Gaming", "MRG", "#d946ef", 3),
    ("Monolith", "MNL", "#64748b", 3),
    ("Genesis Clan", "GNS", "#10b981", 2),
    ("Nexus Esports", "NXS", "#6366f1", 2),
    ("Maelstrom", "MLS", "#0284c7", 3),
    ("Phantom", "PHT", "#8b5cf6", 3),
    ("Imperium", "IMP", "#dc2626", 2),
    ("Celestial", "CLS", "#fcd34d", 2),
    ("Rift Gaming", "RFT", "#14b8a6", 3),
    ("Tempest", "TMP", "#3b82f6", 2),
    ("Aegis Esports", "AGS", "#22c55e", 2),
    ("Apex Clan", "APX", "#f43f5e", 2),
    ("Titan Gaming", "TTN", "#fb7185", 3),
    ("Vortex", "VTX", "#7c3aed", 2),
    ("Catalyst", "CTL", "#0891b2", 3),
]

# Tier weights for adding recent tournament points into PR
TIER_PR_WEIGHT: dict[str, float] = {
    "bcx": 1.85,
    "lan": 1.45,
    "seasonal": 1.25,
    "org_cup": 0.95,
    "community": 0.78,
    "open": 0.75,
    "special": 0.55,
}


def seed_initial_pro_earnings(conn: sqlite3.Connection, career_id: int, rng: Optional[random.Random] = None) -> None:
    """
    Populates realistic career historical earnings for top PR Pros & The Originals
    so the Earnings Leaderboard looks authentic from Day 1 and grows dynamically with every Camp!
    """
    rng = rng or random.Random(career_id + 2026)
    rows = conn.execute(
        """
        SELECT id, overall, is_retired_legend, elo_1v1
        FROM players
        WHERE career_id = ? AND is_user = 0 AND (overall >= 80 OR is_retired_legend = 1)
        ORDER BY overall DESC, elo_1v1 DESC
        LIMIT 450
        """,
        (career_id,),
    ).fetchall()

    updates: list[tuple[float, int, int, int]] = []
    for idx, r in enumerate(rows):
        ovr = int(r["overall"])
        is_orig = bool(r["is_retired_legend"])
        if is_orig:
            base = rng.uniform(55000.0, 220000.0)
            t1, t2 = rng.randint(2, 9), rng.randint(1, 6)
        elif ovr >= 96:
            base = rng.uniform(165000.0, 340000.0)
            t1, t2 = rng.randint(4, 11), rng.randint(2, 7)
        elif ovr >= 93:
            base = rng.uniform(85000.0, 175000.0)
            t1, t2 = rng.randint(2, 6), rng.randint(1, 5)
        elif ovr >= 90:
            base = rng.uniform(38000.0, 92000.0)
            t1, t2 = rng.randint(1, 4), rng.randint(0, 3)
        elif ovr >= 87:
            base = rng.uniform(14000.0, 42000.0)
            t1, t2 = rng.randint(0, 2), rng.randint(0, 2)
        elif ovr >= 84:
            base = rng.uniform(4500.0, 16000.0)
            t1, t2 = (1 if rng.random() < 0.25 else 0), (1 if rng.random() < 0.2 else 0)
        else:
            base = rng.uniform(800.0, 5200.0)
            t1, t2 = 0, 0
        # Slight rank taper
        rank_mult = max(0.55, 1.0 - idx * 0.0012)
        amt = round((base * rank_mult) / 50.0) * 50.0
        updates.append((amt, t1, t2, r["id"]))

    if updates:
        conn.executemany(
            """
            UPDATE players
            SET earnings = MAX(earnings, ?),
                titles_1v1 = MAX(titles_1v1, ?),
                titles_2v2 = MAX(titles_2v2, ?)
            WHERE id = ?
            """,
            updates,
        )


def recalculate_world_pr(conn: sqlite3.Connection, career_id: int) -> None:
    """
    Computes functional Brawlhalla Power Ranking (PR) scores for ALL players (1v1 & 2v2) and ALL active duos!
    Runs in ONE vectorized SQL update (<60ms for 45,000+ rows).
    Formula blends:
      - Rolling recent tournament performance (pr_recent + circuit_points — primary driver of Seeds!)
      - Competitive pro skill (overall + titles + winrate consistency)
      - Live ranked ladder strength (current ELO + peak ELO)
    """
    conn.execute(
        """
        UPDATE players
        SET pr_score_1v1 = ROUND(
                MAX(
                    10.0,
                    (pr_recent_1v1 * 1.15)
                    + (circuit_points_1v1 * 0.48)
                    + (MAX(0, overall - 48) * 8.6)
                    + (titles_1v1 * 55.0)
                    + (MAX(0, elo_1v1 - 1200) * 0.26)
                    + (MAX(0, peak_elo_1v1 - 1200) * 0.07)
                    + (CASE WHEN (wins_1v1 + losses_1v1) >= 20
                            THEN ((CAST(wins_1v1 AS REAL) / (wins_1v1 + losses_1v1)) - 0.5) * 90.0
                            ELSE 0.0 END)
                ),
                1
            ),
            pr_score_2v2 = ROUND(
                MAX(
                    10.0,
                    (pr_recent_2v2 * 1.15)
                    + (circuit_points_2v2 * 0.48)
                    + (MAX(0, overall - 48) * 7.8)
                    + (teamplay * 1.2)
                    + (titles_2v2 * 50.0)
                    + (MAX(0, elo_2v2 - 1200) * 0.26)
                    + (MAX(0, peak_elo_2v2 - 1200) * 0.07)
                ),
                1
            )
        WHERE career_id = ?
        """,
        (career_id,),
    )

    conn.execute(
        """
        UPDATE duos
        SET pr_score = ROUND(
                MAX(
                    10.0,
                    (pr_recent * 1.20)
                    + (circuit_points * 0.52)
                    + (MAX(0, elo_2v2 - 1200) * 0.28)
                    + (MAX(0, peak_elo_2v2 - 1200) * 0.08)
                    + (chemistry * 1.4)
                    + COALESCE(
                        (SELECT ((p1.overall + p2.overall) * 0.5 - 48.0) * 8.4
                         FROM players p1 JOIN players p2 ON p2.id = duos.player2_id
                         WHERE p1.id = duos.player1_id),
                        160.0
                    )
                ),
                1
            )
        WHERE career_id = ? AND is_active = 1
        """,
        (career_id,),
    )

    conn.execute(
        """
        UPDATE trios
        SET pr_score = ROUND(
                MAX(
                    10.0,
                    (pr_recent * 1.20)
                    + (circuit_points * 0.52)
                    + (MAX(0, elo_3v3 - 1200) * 0.28)
                    + (MAX(0, peak_elo_3v3 - 1200) * 0.08)
                    + (chemistry * 1.4)
                    + COALESCE(
                        (SELECT (((p1.overall + p2.overall + p3.overall) / 3.0) - 48.0) * 8.4
                         FROM players p1
                         JOIN players p2 ON p2.id = trios.player2_id
                         JOIN players p3 ON p3.id = trios.player3_id
                         WHERE p1.id = trios.player1_id),
                        160.0
                    )
                ),
                1
            )
        WHERE career_id = ? AND is_active = 1
        """,
        (career_id,),
    )


def _resolve_career_active_region(conn: sqlite3.Connection, career_id: int) -> str:
    row = conn.execute(
        "SELECT region, bootcamp_region, bootcamp_weeks_remaining FROM careers WHERE id = ?",
        (career_id,),
    ).fetchone()
    if not row:
        return "BRZ"
    if row["bootcamp_region"] and int(row["bootcamp_weeks_remaining"] or 0) > 0:
        return str(row["bootcamp_region"])
    return str(row["region"] or "BRZ")


def _fetch_priority_ladder_players(conn: sqlite3.Connection, career_id: int) -> list[sqlite3.Row]:
    """
    Guarantees that important world NPCs ALWAYS participate in Ranked ladder simulation:
      - Secret relationship characters (Zattana BH ID 999000777 & unlocked characters)
      - All of the user's Friends, Duo/Trio partners, and ORG teammates
      - Any high-OVR rising stars (OVR >= 82) currently sitting below 2200 ELO
    Prevents characters inserted near the end of `players` (like Zattana at 1940 ELO) from freezing forever!
    """
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    uid = int(career["user_player_id"]) if career else -1
    u_org_row = conn.execute("SELECT organization_id FROM players WHERE id = ?", (uid,)).fetchone() if uid > 0 else None
    u_org_id = int(u_org_row["organization_id"]) if (u_org_row and u_org_row["organization_id"]) else -1

    return conn.execute(
        """
        SELECT DISTINCT p.id, p.overall, p.elo_1v1, p.peak_elo_1v1, p.wins_1v1, p.losses_1v1, p.form,
               COALESCE(p.elo_2v2_individual, p.elo_1v1) AS elo_2v2_ind,
               COALESCE(p.peak_elo_2v2_individual, p.peak_elo_1v1) AS peak_2v2_ind,
               COALESCE(p.elo_3v3, 1500) AS elo_3v3,
               COALESCE(p.peak_elo_3v3, 1500) AS peak_3v3,
               p.main_legend, p.secondary_legend, p.main_legend_level, p.secondary_legend_level,
               COALESCE(p.main_legend_xp, 0) AS main_xp, p.top_legends_json
        FROM players p
        WHERE p.career_id = ? AND p.is_user = 0
          AND (
              p.brawlhalla_id = 999000777
              OR (p.overall >= 82 AND p.elo_1v1 < 2200)
              OR (? > 0 AND p.organization_id = ?)
              OR p.id IN (SELECT player_id FROM character_relationships WHERE career_id = ?)
              OR p.id IN (SELECT player_id FROM friends WHERE career_id = ?)
              OR p.id IN (
                  SELECT CASE WHEN player1_id = ? THEN player2_id ELSE player1_id END
                  FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
              )
              OR p.id IN (
                  SELECT player1_id FROM trios WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
                  UNION
                  SELECT player2_id FROM trios WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
                  UNION
                  SELECT player3_id FROM trios WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
              )
          )
        """,
        (
            career_id,
            u_org_id, u_org_id,
            career_id,
            career_id,
            uid, career_id, uid, uid,
            career_id, uid, uid, uid,
            career_id, uid, uid, uid,
            career_id, uid, uid, uid,
        ),
    ).fetchall()


def _simulate_npc_ranked_ladder(
    conn: sqlite3.Connection,
    career_id: int,
    rng: random.Random,
    user_active_region: Optional[str] = None,
) -> dict:
    """
    Full-Server + High-OVR Global Ranked 1v1, 2v2 & 3v3 Simulation (v0.17.0):
      - Simulates 100% of ALL players in the user's active server (~5,000 players) so ZERO players freeze after resets!
      - Simulates 100% of ALL players with OVR >= 84 across ALL other 8 servers!
      - Plus Top 180 per other server + Priority Cohort (Zattana, friends, ORG, duo/trio partners)!
      - Accelerates post-reset climbing when `elo < target_elo - 250` so high-OVR pros exit Gold/Plat cleanly!
      - Updates `elo_1v1`, `elo_2v2_individual`, `elo_3v3` (realistic <=2390 cap), `main_legend_xp`, AND `top_legends_json`!
    """
    active_reg = user_active_region or _resolve_career_active_region(conn, career_id)

    # 1a. 100% of ALL NPCs in the user's active server (including bootcampers currently in active_reg!)
    local_rows = conn.execute(
        """
        SELECT id, overall, elo_1v1, peak_elo_1v1, wins_1v1, losses_1v1, form,
               COALESCE(elo_2v2_individual, elo_1v1) AS elo_2v2_ind,
               COALESCE(peak_elo_2v2_individual, peak_elo_1v1) AS peak_2v2_ind,
               COALESCE(elo_3v3, 1500) AS elo_3v3,
               COALESCE(peak_elo_3v3, 1500) AS peak_3v3,
               main_legend, secondary_legend, main_legend_level, secondary_legend_level,
               COALESCE(main_legend_xp, 0) AS main_xp, top_legends_json
        FROM players
        WHERE career_id = ? AND is_user = 0
          AND (region = ? OR (bootcamp_region = ? AND bootcamp_weeks_remaining > 0))
        """,
        (career_id, active_reg, active_reg),
    ).fetchall()

    # 1b. 100% of ALL OVR >= 84 players across ALL OTHER servers!
    global_elite_rows = conn.execute(
        """
        SELECT id, overall, elo_1v1, peak_elo_1v1, wins_1v1, losses_1v1, form,
               COALESCE(elo_2v2_individual, elo_1v1) AS elo_2v2_ind,
               COALESCE(peak_elo_2v2_individual, peak_elo_1v1) AS peak_2v2_ind,
               COALESCE(elo_3v3, 1500) AS elo_3v3,
               COALESCE(peak_elo_3v3, 1500) AS peak_3v3,
               main_legend, secondary_legend, main_legend_level, secondary_legend_level,
               COALESCE(main_legend_xp, 0) AS main_xp, top_legends_json
        FROM players
        WHERE career_id = ? AND is_user = 0 AND overall >= 84 AND region != ?
        """,
        (career_id, active_reg),
    ).fetchall()

    # 1c. Top 180 per other server so every foreign leaderboard stays alive and fluid
    other_top_rows = conn.execute(
        """
        WITH ranked AS (
            SELECT id, overall, elo_1v1, peak_elo_1v1, wins_1v1, losses_1v1, form,
                   COALESCE(elo_2v2_individual, elo_1v1) AS elo_2v2_ind,
                   COALESCE(peak_elo_2v2_individual, peak_elo_1v1) AS peak_2v2_ind,
                   COALESCE(elo_3v3, 1500) AS elo_3v3,
                   COALESCE(peak_elo_3v3, 1500) AS peak_3v3,
                   main_legend, secondary_legend, main_legend_level, secondary_legend_level,
                   COALESCE(main_legend_xp, 0) AS main_xp, top_legends_json,
                   ROW_NUMBER() OVER (PARTITION BY region ORDER BY overall DESC, elo_1v1 DESC) AS rn
            FROM players
            WHERE career_id = ? AND is_user = 0 AND region != ?
        )
        SELECT id, overall, elo_1v1, peak_elo_1v1, wins_1v1, losses_1v1, form,
               elo_2v2_ind, peak_2v2_ind, elo_3v3, peak_3v3,
               main_legend, secondary_legend, main_legend_level, secondary_legend_level,
               main_xp, top_legends_json
        FROM ranked
        WHERE rn <= 180
        """,
        (career_id, active_reg),
    ).fetchall()

    priority_rows = _fetch_priority_ladder_players(conn, career_id)

    seen_ids: set[int] = set()
    batch_players: list[sqlite3.Row] = []
    for grp in (local_rows, global_elite_rows, other_top_rows, priority_rows):
        for r in grp:
            rid = int(r["id"])
            if rid not in seen_ids:
                seen_ids.add(rid)
                batch_players.append(r)

    p_updates: list[tuple] = []
    total_1v1_games = 0

    for p in batch_players:
        ovr = int(p["overall"])
        elo = int(p["elo_1v1"])
        peak = int(p["peak_elo_1v1"] or elo)
        form = int(p["form"] or 75)

        base_target = ovr_to_target_elo(ovr, form=75.0)
        target_elo = ovr_to_target_elo(ovr, form=form)
        elo_cap = ovr_elo_ceiling(ovr)
        post_reset_lag = (target_elo - elo) >= 220.0
        over_inflated = elo > elo_cap

        # Active pros grind harder; players lagging far below true skill after a split reset recover rapidly!
        if post_reset_lag and ovr >= 80:
            games = rng.randint(18, 32)
        elif post_reset_lag:
            games = rng.randint(12, 22)
        elif ovr >= 86 or elo >= 2300:
            games = rng.randint(10, 24)
        elif elo >= 1750:
            games = rng.randint(6, 16)
        else:
            games = rng.randint(4, 12)
        total_1v1_games += games

        elo_gap = (target_elo - elo) / (210.0 if post_reset_lag else (180.0 if over_inflated else 255.0))
        # Tighter Brawlhalla skill variance -> far fewer low-OVR freak win streaks ("zebras")!
        streak_noise = rng.gauss(0.0, 0.055 if post_reset_lag else 0.060)
        win_prob = max(0.20, min(0.86 if post_reset_lag else 0.78, 0.50 + elo_gap * 0.30 + streak_noise))

        wins_add = sum(1 for _ in range(games) if rng.random() < win_prob)
        losses_add = games - wins_add
        net_w = wins_add - losses_add

        if post_reset_lag and elo < 2200:
            k_per_game = 15.0
        elif elo < 2200:
            k_per_game = 11.5
        elif elo < 2600:
            k_per_game = 9.5
        else:
            k_per_game = 7.8
        elo_delta = round(net_w * k_per_game + rng.uniform(-3.0, 3.0))
        if over_inflated:
            # Gently pull previously inflated accounts back down to their realistic OVR band
            raw_new = min(elo, max(round(target_elo), elo + min(-12, elo_delta)))
            new_elo = max(950, min(elo_cap, raw_new))
        else:
            new_elo = max(950, min(elo_cap, elo + elo_delta))
        new_peak = max(peak, new_elo)

        # Keep Individual 2v2 ELO calibrated to the exact same realistic OVR curve!
        cur_2v2_ind = int(p["elo_2v2_ind"] or elo)
        peak_2v2_ind = int(p["peak_2v2_ind"] or cur_2v2_ind)
        target_2v2_ind = max(1020.0, min(3040.0, target_elo - 20.0))
        cap_2v2_ind = max(1120, elo_cap - 10)
        drift_2v2 = round((target_2v2_ind - cur_2v2_ind) * (0.28 if abs(target_2v2_ind - cur_2v2_ind) > 220 else 0.16) + rng.uniform(-12.0, 12.0))
        new_2v2_ind = max(980, min(cap_2v2_ind, cur_2v2_ind + drift_2v2))
        new_peak_2v2_ind = max(peak_2v2_ind, new_2v2_ind)

        # Realistic 3v3 ELO (scarce unpopular queue: top pros sit around 2100..2385!)
        cur_3v3 = int(p["elo_3v3"] or 1500)
        peak_3v3 = int(p["peak_3v3"] or cur_3v3)
        target_3v3 = max(1120.0, min(2355.0, 1020.0 + ovr * 13.4 + (form - 75) * 1.1))
        drift_3v3 = round((target_3v3 - cur_3v3) * 0.16 + rng.uniform(-10.0, 10.0))
        new_3v3 = max(1000, min(2390, cur_3v3 + drift_3v3))
        new_peak_3v3 = max(peak_3v3, new_3v3)

        form_shift = max(-7, min(7, round(net_w * 1.0 + rng.uniform(-2.0, 2.0))))
        new_form = max(48, min(96, form + form_shift))

        # Slower, realistic Legend XP gain (~42% slower than v0.16) synced into `top_legends_json`!
        cur_lv = max(1, int(p["main_legend_level"] or 1))
        cur_xp = max(int(p["main_xp"] or 0), round(140 * ((cur_lv - 1) ** 1.62)) if cur_lv > 1 else 0)
        xp_gain = wins_add * rng.randint(58, 76) + losses_add * rng.randint(28, 42)
        new_top_json, new_lv, new_xp = add_xp_to_top_legends(
            p["top_legends_json"],
            p["main_legend"],
            xp_gain,
            fallback_level=cur_lv,
            fallback_xp=cur_xp,
            secondary_legend=p["secondary_legend"],
            secondary_level=int(p["secondary_legend_level"] or 10),
            overall=ovr,
            seed_val=int(p["id"]),
        )

        p_updates.append(
            (
                new_elo, new_peak, int(p["wins_1v1"]) + wins_add, int(p["losses_1v1"]) + losses_add,
                new_2v2_ind, new_peak_2v2_ind, new_3v3, new_peak_3v3,
                new_form, new_xp, new_lv, new_top_json, p["id"],
            )
        )

    if p_updates:
        conn.executemany(
            """
            UPDATE players
            SET elo_1v1 = ?, peak_elo_1v1 = ?, wins_1v1 = ?, losses_1v1 = ?,
                elo_2v2_individual = ?, peak_elo_2v2_individual = ?,
                elo_3v3 = ?, peak_elo_3v3 = ?,
                form = ?, main_legend_xp = ?, main_legend_level = ?, top_legends_json = ?
            WHERE id = ?
            """,
            p_updates,
        )

    # 2. Simulate 100% of active NPC 2v2 Duos in user's active server + Top 550 global duos!
    duo_rows = conn.execute(
        """
        SELECT d.id, d.player1_id, d.player2_id, d.elo_2v2, d.peak_elo_2v2, d.wins, d.losses, d.chemistry,
               p1.overall AS o1, p2.overall AS o2
        FROM duos d
        JOIN players p1 ON p1.id = d.player1_id
        JOIN players p2 ON p2.id = d.player2_id
        WHERE d.career_id = ? AND d.is_active = 1 AND d.md10_completed = 1
          AND p1.is_user = 0 AND p2.is_user = 0
          AND (
              d.region = ?
              OR d.id IN (
                  SELECT d2.id FROM duos d2
                  WHERE d2.career_id = ? AND d2.is_active = 1 AND d2.md10_completed = 1
                  ORDER BY d2.elo_2v2 DESC LIMIT 550
              )
          )
        """,
        (career_id, active_reg, career_id),
    ).fetchall()

    d_updates: list[tuple[int, int, int, int, int, int]] = []
    extra_xp_pids: list[tuple[int, int]] = []
    for d in duo_rows:
        avg_ovr = (int(d["o1"]) + int(d["o2"])) / 2.0
        chem = int(d["chemistry"] or 60)
        elo = int(d["elo_2v2"])
        peak = int(d["peak_elo_2v2"] or elo)

        # Realistic 2v2 ELO calibrated to the exact same OVR curve as 1v1 (prevents 75-79 OVR & 3150+ runaway duos!)
        base_duo = ovr_to_target_elo(avg_ovr, form=75.0) - 15.0
        target_elo = min(3020.0, base_duo + (chem - 65) * 1.15)
        duo_cap = max(1150, ovr_elo_ceiling(avg_ovr) + 5)
        post_reset_lag = (target_elo - elo) >= 220.0
        over_inflated = elo > duo_cap
        if not post_reset_lag and not over_inflated and rng.random() > 0.80:
            continue

        games = rng.randint(12, 22) if post_reset_lag else rng.randint(6, 14)
        win_prob = max(0.22, min(0.84 if post_reset_lag else 0.77, 0.50 + ((target_elo - elo) / 245.0) * 0.28 + rng.gauss(0.0, 0.055)))
        w_add = sum(1 for _ in range(games) if rng.random() < win_prob)
        l_add = games - w_add
        k_2v2 = 14.0 if (post_reset_lag and elo < 2200) else (10.5 if elo < 2450 else 7.8)
        delta = round((w_add - l_add) * k_2v2 + rng.uniform(-3.0, 3.0))
        if over_inflated:
            new_elo = max(1000, min(duo_cap, min(elo, max(round(target_elo), elo + min(-12, delta)))))
        else:
            new_elo = max(1000, min(duo_cap, elo + delta))
        new_peak = max(peak, new_elo)
        new_chem = max(35, min(100, chem + (1 if w_add > l_add else (-1 if l_add - w_add >= 3 else 0))))
        d_updates.append((new_elo, new_peak, int(d["wins"]) + w_add, int(d["losses"]) + l_add, new_chem, d["id"]))
        xp_2 = w_add * 52 + l_add * 26
        extra_xp_pids.append((xp_2, d["player1_id"]))
        extra_xp_pids.append((xp_2, d["player2_id"]))

    if d_updates:
        conn.executemany(
            """
            UPDATE duos
            SET elo_2v2 = ?, peak_elo_2v2 = ?, wins = ?, losses = ?, chemistry = ?
            WHERE id = ?
            """,
            d_updates,
        )

    # 3. Simulate 100% of active NPC 3v3 Trios in user's active server + Top 240 global trios!
    #    Calibrated for Brawlhalla's low-population 3v3 ladder (realistic peak ~2150..2390!)
    trio_rows = conn.execute(
        """
        SELECT t.id, t.player1_id, t.player2_id, t.player3_id, t.elo_3v3, t.peak_elo_3v3, t.wins, t.losses, t.chemistry,
               p1.overall AS o1, p2.overall AS o2, p3.overall AS o3
        FROM trios t
        JOIN players p1 ON p1.id = t.player1_id
        JOIN players p2 ON p2.id = t.player2_id
        JOIN players p3 ON p3.id = t.player3_id
        WHERE t.career_id = ? AND t.is_active = 1 AND t.md10_completed = 1
          AND p1.is_user = 0 AND p2.is_user = 0 AND p3.is_user = 0
          AND (
              t.region = ?
              OR t.id IN (
                  SELECT t2.id FROM trios t2
                  WHERE t2.career_id = ? AND t2.is_active = 1 AND t2.md10_completed = 1
                  ORDER BY t2.elo_3v3 DESC LIMIT 240
              )
          )
        """,
        (career_id, active_reg, career_id),
    ).fetchall()

    t_updates: list[tuple[int, int, int, int, int, int]] = []
    for t in trio_rows:
        avg_ovr = (int(t["o1"]) + int(t["o2"]) + int(t["o3"])) / 3.0
        chem = int(t["chemistry"] or 60)
        elo = int(t["elo_3v3"])
        peak = int(t["peak_elo_3v3"] or elo)
        target_elo = min(2345.0, 1015.0 + avg_ovr * 13.5 + (chem - 60) * 1.4)
        post_reset_lag = (target_elo - elo) >= 220.0
        if not post_reset_lag and rng.random() > 0.65:
            continue
        games = rng.randint(8, 16) if post_reset_lag else rng.randint(3, 10)
        win_prob = max(0.24, min(0.80, 0.50 + ((target_elo - elo) / 280.0) * 0.24 + rng.gauss(0.0, 0.11)))
        w_add = sum(1 for _ in range(games) if rng.random() < win_prob)
        l_add = games - w_add
        k_3v3 = 12.5 if elo < 2100 else (7.5 if elo < 2250 else 4.0)
        delta = round((w_add - l_add) * k_3v3 + rng.uniform(-3.0, 3.0))
        new_elo = max(1000, min(2395, elo + delta))
        new_peak = max(peak, new_elo)
        new_chem = max(35, min(100, chem + (1 if w_add > l_add else (-1 if l_add - w_add >= 3 else 0))))
        t_updates.append((new_elo, new_peak, int(t["wins"]) + w_add, int(t["losses"]) + l_add, new_chem, t["id"]))
        xp_3 = w_add * 45 + l_add * 22
        extra_xp_pids.append((xp_3, t["player1_id"]))
        extra_xp_pids.append((xp_3, t["player2_id"]))
        extra_xp_pids.append((xp_3, t["player3_id"]))

    if t_updates:
        conn.executemany(
            """
            UPDATE trios
            SET elo_3v3 = ?, peak_elo_3v3 = ?, wins = ?, losses = ?, chemistry = ?
            WHERE id = ?
            """,
            t_updates,
        )

    if extra_xp_pids:
        conn.executemany(
            """
            UPDATE players
            SET main_legend_xp = COALESCE(main_legend_xp, 0) + ?,
                main_legend_level = MIN(100, MAX(main_legend_level, 1 + CAST(POWER(MAX(0, COALESCE(main_legend_xp, 0) + ?) / 140.0, 0.61728395) AS INTEGER)))
            WHERE id = ?
            """,
            [(xp, xp, pid) for xp, pid in extra_xp_pids],
        )

    return {"players_simulated": len(p_updates), "games_1v1": total_1v1_games, "duos_simulated": len(d_updates), "trios_simulated": len(t_updates)}


def _simulate_npc_evolution(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    rng: random.Random,
    now: str,
    event_date: Optional[str] = None,
) -> int:
    """
    Organic weekly attribute & Overall progression for ~650 NPCs:
      - Rising talents (overall < potential) evolve noticeably, especially inside ORGs with training bonuses!
      - Hot-streak grinders (form >= 88) can achieve a Breakout Potential jump (+1..+3 POT)!
      - Slumping players (form <= 56) can lose 1 point in a stat so the rankings stay fluid across seasons!
      - Keeps hidden prodigy (101304040) rapid climb toward 91 OVR!
    """
    rows = conn.execute(
        """
        SELECT p.id, p.name, p.region, p.overall, p.potential, p.form, p.is_retired_legend,
               p.neutral, p.punish, p.edgeguard, p.mental, p.teamplay,
               COALESCE(o.training_bonus_pct, 0) AS org_train
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.career_id = ? AND p.is_user = 0 AND COALESCE(p.brawlhalla_id, 0) != 999000777
          AND (COALESCE(p.is_retired, 0) = 0 OR p.is_retired_legend = 1)
          AND (
              p.is_retired_legend = 1
              OR p.overall >= 82
              OR p.organization_id IS NOT NULL
              OR (p.id % 29 = ?)
          )
        LIMIT 750
        """,
        (career_id, week % 29),
    ).fetchall()

    evolved_count = 0
    for p in rows:
        ovr = int(p["overall"])
        pot = int(p["potential"])
        form = int(p["form"] or 75)
        org_boost = int(p["org_train"] or 0) / 100.0

        # 1. Breakout Potential Jump (young/hot-form grinder surprises the scene!)
        if not p["is_retired_legend"] and form >= 89 and pot < 96 and rng.random() < 0.045:
            pot_bump = rng.choice([1, 2, 2, 3])
            pot = min(97, pot + pot_bump)
            conn.execute("UPDATE players SET potential = ? WHERE id = ?", (pot, p["id"]))

        # 2. Upward growth if below potential (OR hot form)
        if ovr < pot:
            grow_chance = (0.52 if p["is_retired_legend"] else 0.36) + org_boost * 0.45 + (0.14 if form >= 84 else 0.0)
            if rng.random() < grow_chance:
                attrs = rng.sample(["neutral", "punish", "edgeguard", "mental", "teamplay"], k=2 if (form >= 86 or p["is_retired_legend"]) else 1)
                for attr in attrs:
                    bump = 2 if (p["is_retired_legend"] or (pot - ovr >= 8 and rng.random() < 0.45)) else 1
                    conn.execute(f"UPDATE players SET {attr} = MIN(99, {attr} + ?) WHERE id = ?", (bump, p["id"]))
                new_ovr = recalculate_player_overall(conn, p["id"])
                evolved_count += 1
                if p["is_retired_legend"] and new_ovr > ovr and new_ovr in (75, 80, 85, 90):
                    conn.execute(
                        """
                        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, 'COMEBACK', ?)
                        """,
                        (
                            career_id, season, week, event_date,
                            f"Retorno histórico! Legends | {p['name']} atinge {new_ovr} OVR!",
                            "A lenda da The Originals está recuperando o ritmo competitivo de alto nível.",
                            now,
                        ),
                    )
                elif new_ovr > ovr and new_ovr >= 91 and ovr < 91:
                    conn.execute(
                        """
                        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, 'BREAKOUT', ?)
                        """,
                        (
                            career_id, season, week, event_date,
                            f"NOVA ESTRELA! {p['name']} ({p['region']}) sobe para {new_ovr} OVR!",
                            "Desempenho explosivo na ladder coloca o jogador entre os principais favoritos do circuito.",
                            now,
                        ),
                    )
        # 3. Mild regression during deep slumps (keeps top leaderboard dynamic over multi-season careers)
        elif form <= 55 and ovr > 66 and not p["is_retired_legend"] and rng.random() < 0.14:
            attr = rng.choice(["neutral", "punish", "edgeguard", "mental", "teamplay"])
            conn.execute(f"UPDATE players SET {attr} = MAX(50, {attr} - 1) WHERE id = ?", (p["id"],))
            recalculate_player_overall(conn, p["id"])
            evolved_count += 1

    # 4. Hidden prodigy accelerated weekly evolution (player 101304040 -> rapid climb toward 91 OVR)
    prodigy = conn.execute(
        """
        SELECT id, name, region, overall, potential, elo_1v1, elo_2v2
        FROM players
        WHERE career_id = ? AND brawlhalla_id = ? AND is_user = 0
        LIMIT 1
        """,
        (career_id, SECRET_PRODIGY_BH_ID),
    ).fetchone()
    if prodigy and prodigy["overall"] < prodigy["potential"]:
        if rng.random() < 0.85:
            attrs = rng.sample(["neutral", "punish", "edgeguard", "mental", "teamplay"], k=3)
            for attr in attrs:
                bump = rng.choice([2, 2, 3])
                conn.execute(f"UPDATE players SET {attr} = MIN(99, {attr} + ?) WHERE id = ?", (bump, prodigy["id"]))
            elo_jump = rng.randint(18, 36)
            conn.execute(
                """
                UPDATE players
                SET elo_1v1 = elo_1v1 + ?, peak_elo_1v1 = MAX(peak_elo_1v1, elo_1v1 + ?),
                    elo_2v2 = elo_2v2 + ?, peak_elo_2v2 = MAX(peak_elo_2v2, elo_2v2 + ?)
                WHERE id = ?
                """,
                (elo_jump, elo_jump, elo_jump, elo_jump, prodigy["id"]),
            )
            old_ovr = prodigy["overall"]
            new_ovr = recalculate_player_overall(conn, prodigy["id"])
            for milestone in (80, 85, 88, 91):
                if old_ovr < milestone <= new_ovr:
                    conn.execute(
                        """
                        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                        VALUES (?, ?, ?, ?, ?, ?, 'PRODIGY', ?)
                        """,
                        (
                            career_id, season, week, event_date,
                            f"Ascensão meteórica em {prodigy['region']}! {prodigy['name']} alcança {new_ovr} OVR!",
                            "O prodígio vem impressionando scouts de todo o circuito com evolução muito acima da média.",
                            now,
                        ),
                    )
                    break

    return evolved_count


def _simulate_org_market_and_new_clans(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    rng: random.Random,
    now: str,
    event_date: Optional[str] = None,
) -> dict:
    """
    Active NPC ORG Free-Agent Market + Random Emergence of New Real-Style Brawlhalla Clans/ORGs!
    - Existing NPC ORGs actively hire unsigned Free Agents up to realistic roster targets (3..8 pros).
    - Top ORGs occasionally poach rising stars or release underperformers.
    - New serious Brawlhalla clans/orgs emerge organically (~38% chance per week) and sign 2-4 Free Agents!
    - NEVER touches user's owned ORG, NEVER touches user, NEVER transfers The Originals!
    """
    signings_made = 0
    new_orgs_created = 0
    headline_budget = 2  # Keep News Feed punchy without flooding

    orgs = conn.execute(
        """
        SELECT o.*, COUNT(p.id) AS roster_size
        FROM organizations o
        LEFT JOIN players p ON p.organization_id = o.id
        WHERE o.career_id = ? AND o.is_user_owned = 0 AND o.is_originals = 0
        GROUP BY o.id
        ORDER BY RANDOM()
        """,
        (career_id,),
    ).fetchall()

    # 1. Existing NPC ORGs actively fill roster slots from Free Agency!
    for org in orgs:
        if signings_made >= 10:
            break
        tier = int(org["tier"] or 3)
        target_cap = 7 if tier == 1 else (5 if tier == 2 else 4)
        curr_sz = int(org["roster_size"] or 0)
        if curr_sz >= target_cap:
            continue
        if rng.random() > 0.65:
            continue

        min_ovr = 84 if tier == 1 else (78 if tier == 2 else 72)
        if org["region"] != "GLOBAL":
            fa = conn.execute(
                """
                SELECT id, name, overall, region FROM players
                WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND COALESCE(is_retired, 0) = 0
                  AND organization_id IS NULL AND region = ? AND overall >= ?
                ORDER BY pr_score_1v1 DESC, overall DESC
                LIMIT 6
                """,
                (career_id, org["region"], min_ovr),
            ).fetchall()
        else:
            fa = []

        if not fa:
            fa = conn.execute(
                """
                SELECT id, name, overall, region FROM players
                WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND COALESCE(is_retired, 0) = 0
                  AND organization_id IS NULL AND overall >= ?
                ORDER BY pr_score_1v1 DESC, overall DESC
                LIMIT 10
                """,
                (career_id, min_ovr),
            ).fetchall()

        if fa:
            picked = rng.choice(fa[:4])
            conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (org["id"], picked["id"]))
            signings_made += 1
            if headline_budget > 0 and picked["overall"] >= 82:
                headline_budget -= 1
                conn.execute(
                    """
                    INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'MERCADO', ?)
                    """,
                    (
                        career_id, season, week, event_date,
                        f"MERCADO: {org['name']} contrata o Free Agent {picked['name']} ({picked['overall']} OVR)!",
                        f"O jogador de {picked['region']} reforça o elenco da {org['name']} (Tier {tier}) para os próximos campeonatos.",
                        now,
                    ),
                )

    # 2. Occasional Roster Turnover (15% chance/week: a Tier 1 ORG poaches a 86+ star from a Tier 3 ORG)
    if rng.random() < 0.18:
        t1_orgs = [o for o in orgs if int(o["tier"]) == 1 and int(o["roster_size"] or 0) < 8]
        if t1_orgs:
            buyer = rng.choice(t1_orgs)
            poach_target = conn.execute(
                """
                SELECT p.id, p.name, p.overall, p.region, o.name AS old_org
                FROM players p
                JOIN organizations o ON o.id = p.organization_id
                WHERE p.career_id = ? AND p.is_user = 0 AND p.is_retired_legend = 0 AND COALESCE(p.is_retired, 0) = 0
                  AND o.is_originals = 0 AND o.is_user_owned = 0 AND o.tier >= 2
                  AND p.overall >= 85
                ORDER BY p.pr_score_1v1 DESC LIMIT 5
                """,
                (career_id,),
            ).fetchall()
            if poach_target:
                star = rng.choice(poach_target)
                conn.execute("UPDATE players SET organization_id = ? WHERE id = ?", (buyer["id"], star["id"]))
                signings_made += 1
                conn.execute(
                    """
                    INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'TRANSFER', ?)
                    """,
                    (
                        career_id, season, week, event_date,
                        f"TRANSFERÊNCIA BOMBA: {buyer['name']} tira {star['name']} ({star['overall']} OVR) da {star['old_org']}!",
                        f"Movimentação pesada no mercado de {star['region']} visando os Seasonals e o BCX.",
                        now,
                    ),
                )

    # 3. Random Emergence of New Serious Brawlhalla Clans / ORGs (~38% chance per week, up to 55 orgs)
    total_orgs = conn.execute("SELECT COUNT(*) FROM organizations WHERE career_id = ?", (career_id,)).fetchone()[0]
    if total_orgs < 55 and rng.random() < 0.38:
        existing_names = {
            r[0].lower()
            for r in conn.execute("SELECT name FROM organizations WHERE career_id = ?", (career_id,)).fetchall()
        }
        available_clans = [c for c in EMERGING_CLAN_ORGS if c[0].lower() not in existing_names]
        if available_clans:
            clan_name, clan_tag, clan_color, pref_tier = rng.choice(available_clans)
            target_region = rng.choice(["BRZ", "US-E", "EU", "US-W", "SEA", "MENA", "AUS", "JPN"])

            founding_fas = conn.execute(
                """
                SELECT id, name, overall FROM players
                WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND COALESCE(is_retired, 0) = 0
                  AND organization_id IS NULL AND region = ? AND overall >= 75
                ORDER BY pr_score_1v1 DESC, overall DESC
                LIMIT 10
                """,
                (career_id, target_region),
            ).fetchall()
            if len(founding_fas) >= 2:
                tier = pref_tier
                prestige = rng.randint(66, 78) if tier == 2 else rng.randint(52, 65)
                base_sal = 900.0 if tier == 2 else 550.0
                train_b = 14 if tier == 2 else 10
                cur = conn.execute(
                    """
                    INSERT INTO organizations (
                        career_id, name, tag, tier, region, prestige, weekly_salary_base,
                        training_bonus_pct, prize_cut_pct, color_hex, is_originals, is_user_owned
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 15, ?, 0, 0)
                    """,
                    (career_id, clan_name, clan_tag, tier, target_region, prestige, base_sal, train_b, clan_color),
                )
                new_org_id = cur.lastrowid
                roster_picks = rng.sample(list(founding_fas[:8]), k=min(len(founding_fas), rng.randint(2, 4)))
                conn.executemany(
                    "UPDATE players SET organization_id = ? WHERE id = ?",
                    [(new_org_id, r["id"]) for r in roster_picks],
                )
                new_orgs_created = 1
                signings_made += len(roster_picks)
                picked_names = ", ".join(r["name"] for r in roster_picks)
                conn.execute(
                    """
                    INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'NOVA ORG', ?)
                    """,
                    (
                        career_id, season, week, event_date,
                        f"NOVA ORG NO CIRCUITO: {clan_name} [{clan_tag}] estreia em {target_region}!",
                        f"O clã profissionaliza sua line-up (Tier {tier}) contratando {len(roster_picks)} jogadores: {picked_names}.",
                        now,
                    ),
                )

    return {"signings": signings_made, "new_orgs": new_orgs_created}


def _simulate_other_region_camps(
    conn: sqlite3.Connection,
    career_id: int,
    ev_now: Optional[dict],
    user_active_region: str,
    rng: random.Random,
) -> None:
    """
    On regional tournament weeks, simulates realistic Top-8 earnings & PR points for the OTHER 8 regions
    so worldwide pros (NA, EU, SEA, etc.) progress dynamically in Earnings & Global PR!
    """
    if not ev_now or ev_now.get("scope") != "regional":
        return

    tier = ev_now["tier"]
    pr_w = TIER_PR_WEIGHT.get(tier, 0.8)
    prize_1v1 = float(ev_now.get("prize_1v1") or 0.0)
    prize_2v2 = float(ev_now.get("prize_2v2") or 0.0)
    pts_pool = int(ev_now.get("points") or 200)
    modes = ev_now.get("modes", ("1v1", "2v2"))

    splits = [0.36, 0.18, 0.11, 0.07, 0.045, 0.045, 0.03, 0.03]
    pts_splits = [1.0, 0.72, 0.54, 0.40, 0.30, 0.30, 0.22, 0.22]

    for reg in ALL_REGIONS:
        if reg == user_active_region:
            continue

        if "1v1" in modes and prize_1v1 > 0:
            contenders = conn.execute(
                """
                SELECT id, overall, form, pr_score_1v1
                FROM players
                WHERE career_id = ? AND is_user = 0 AND region = ?
                ORDER BY pr_score_1v1 DESC, elo_1v1 DESC
                LIMIT 20
                """,
                (career_id, reg),
            ).fetchall()
            if len(contenders) >= 8:
                scored = sorted(
                    contenders,
                    key=lambda r: float(r["overall"]) + (int(r["form"] or 75) - 75) * 0.08 + rng.gauss(0, 2.1),
                    reverse=True,
                )[:8]
                updates = []
                for idx, p in enumerate(scored):
                    pr_won = round(prize_1v1 * splits[idx], 2)
                    pts_won = round(pts_pool * pts_splits[idx])
                    pr_add = round(pts_won * pr_w, 1)
                    title_add = 1 if idx == 0 else 0
                    updates.append((pr_won, pts_won, pr_add, title_add, p["id"]))
                conn.executemany(
                    """
                    UPDATE players
                    SET earnings = ROUND(earnings + ?, 2),
                        circuit_points_1v1 = circuit_points_1v1 + ?,
                        pr_recent_1v1 = pr_recent_1v1 + ?,
                        titles_1v1 = titles_1v1 + ?
                    WHERE id = ?
                    """,
                    updates,
                )

        if "2v2" in modes and prize_2v2 > 0:
            duo_contenders = conn.execute(
                """
                SELECT d.id, d.player1_id, d.player2_id, d.elo_2v2, d.chemistry,
                       (p1.overall + p2.overall) / 2.0 AS avg_ovr
                FROM duos d
                JOIN players p1 ON p1.id = d.player1_id
                JOIN players p2 ON p2.id = d.player2_id
                WHERE d.career_id = ? AND d.is_active = 1 AND d.region = ?
                  AND p1.region = ? AND p2.region = ?
                  AND p1.is_user = 0 AND p2.is_user = 0
                ORDER BY d.pr_score DESC, d.elo_2v2 DESC
                LIMIT 16
                """,
                (career_id, reg, reg, reg),
            ).fetchall()
            if len(duo_contenders) >= 8:
                scored_d = sorted(
                    duo_contenders,
                    key=lambda r: float(r["avg_ovr"]) * 28.0 + float(r["elo_2v2"]) * 0.25 + int(r["chemistry"] or 60) * 1.2 + rng.gauss(0, 55.0),
                    reverse=True,
                )[:8]
                d_upd = []
                p_upd = []
                for idx, d in enumerate(scored_d):
                    per_p_prize = round((prize_2v2 * splits[idx]) / 2.0, 2)
                    pts_won = round(pts_pool * pts_splits[idx])
                    pr_add = round(pts_won * pr_w, 1)
                    title_add = 1 if idx == 0 else 0
                    d_upd.append((pts_won, pr_add, d["id"]))
                    p_upd.append((per_p_prize, pts_won, pr_add, title_add, d["player1_id"]))
                    p_upd.append((per_p_prize, pts_won, pr_add, title_add, d["player2_id"]))
                conn.executemany(
                    "UPDATE duos SET circuit_points = circuit_points + ?, pr_recent = pr_recent + ? WHERE id = ?",
                    d_upd,
                )
                conn.executemany(
                    """
                    UPDATE players
                    SET earnings = ROUND(earnings + ?, 2),
                        circuit_points_2v2 = circuit_points_2v2 + ?,
                        pr_recent_2v2 = pr_recent_2v2 + ?,
                        titles_2v2 = titles_2v2 + ?
                    WHERE id = ?
                    """,
                    p_upd,
                )


def simulate_daily_micro_tick(
    conn: sqlite3.Connection,
    career_id: int,
    rng: random.Random,
    user_active_region: Optional[str] = None,
) -> dict:
    """
    Fast daily ladder activity tick for Tue-Sun (v0.17.1):
      - Covers Top 180 + ALL OVR >= 84 in user's active server + ALL OVR >= 88 globally + Top 50 per other server + Priority Cohort!
      - Calibrated to realistic Brawlhalla OVR-to-ELO curve (ZERO low-OVR inflation!).
    """
    active_reg = user_active_region or _resolve_career_active_region(conn, career_id)

    top_rows = conn.execute(
        """
        WITH ranked AS (
            SELECT id, overall, elo_1v1, peak_elo_1v1, wins_1v1, losses_1v1, form,
                   COALESCE(elo_2v2_individual, elo_1v1) AS elo_2v2_ind,
                   COALESCE(peak_elo_2v2_individual, peak_elo_1v1) AS peak_2v2_ind,
                   main_legend, secondary_legend, main_legend_level, secondary_legend_level,
                   COALESCE(main_legend_xp, 0) AS main_xp, top_legends_json, region,
                   ROW_NUMBER() OVER (PARTITION BY region ORDER BY overall DESC, elo_1v1 DESC) AS rn
            FROM players
            WHERE career_id = ? AND is_user = 0
        )
        SELECT id, overall, elo_1v1, peak_elo_1v1, wins_1v1, losses_1v1, form,
               elo_2v2_ind, peak_2v2_ind,
               main_legend, secondary_legend, main_legend_level, secondary_legend_level,
               main_xp, top_legends_json
        FROM ranked
        WHERE (region = ? AND (rn <= 180 OR overall >= 84))
           OR (region != ? AND (rn <= 50 OR overall >= 88))
        """,
        (career_id, active_reg, active_reg),
    ).fetchall()

    priority_daily = _fetch_priority_ladder_players(conn, career_id)
    seen_daily = {int(r["id"]) for r in top_rows}
    daily_batch = list(top_rows) + [r for r in priority_daily if int(r["id"]) not in seen_daily]

    p_updates: list[tuple] = []
    games_total = 0
    for p in daily_batch:
        ovr = int(p["overall"])
        elo = int(p["elo_1v1"])
        peak = int(p["peak_elo_1v1"] or elo)
        form = int(p["form"] or 75)
        target_elo = ovr_to_target_elo(ovr, form=form)
        elo_cap = ovr_elo_ceiling(ovr)
        post_reset_lag = (target_elo - elo) >= 240.0
        over_inflated = elo > elo_cap

        if not post_reset_lag and not over_inflated and rng.random() > 0.65:
            continue
        games = rng.randint(5, 11) if post_reset_lag else rng.randint(2, 6)
        games_total += games

        win_prob = max(0.22, min(0.85 if post_reset_lag else 0.77, 0.50 + ((target_elo - elo) / (220.0 if post_reset_lag else 260.0)) * 0.28 + rng.gauss(0.0, 0.048)))
        w_add = sum(1 for _ in range(games) if rng.random() < win_prob)
        l_add = games - w_add
        k = 14.5 if (post_reset_lag and elo < 2200) else (10.5 if elo < 2300 else 8.2)
        delta_d = round((w_add - l_add) * k + rng.uniform(-2.0, 2.0))
        if over_inflated:
            new_elo = max(950, min(elo_cap, min(elo, max(round(target_elo), elo + min(-10, delta_d)))))
        else:
            new_elo = max(950, min(elo_cap, elo + delta_d))
        new_peak = max(peak, new_elo)

        cur_2v2_ind = int(p["elo_2v2_ind"] or elo)
        peak_2v2_ind = int(p["peak_2v2_ind"] or cur_2v2_ind)
        target_2v2_ind = max(1020.0, min(3040.0, target_elo - 20.0))
        cap_2v2_ind = max(1120, elo_cap - 10)
        new_2v2_ind = max(980, min(cap_2v2_ind, cur_2v2_ind + round((target_2v2_ind - cur_2v2_ind) * (0.18 if (post_reset_lag or cur_2v2_ind > cap_2v2_ind) else 0.09) + rng.uniform(-6.0, 6.0))))
        new_peak_2v2_ind = max(peak_2v2_ind, new_2v2_ind)

        new_form = max(48, min(96, form + max(-3, min(3, w_add - l_add))))
        cur_lv = max(1, int(p["main_legend_level"] or 1))
        cur_xp = max(int(p["main_xp"] or 0), round(140 * ((cur_lv - 1) ** 1.62)) if cur_lv > 1 else 0)
        xp_gain = w_add * rng.randint(58, 76) + l_add * rng.randint(28, 42)
        new_top_json, new_lv, new_xp = add_xp_to_top_legends(
            p["top_legends_json"],
            p["main_legend"],
            xp_gain,
            fallback_level=cur_lv,
            fallback_xp=cur_xp,
            secondary_legend=p["secondary_legend"],
            secondary_level=int(p["secondary_legend_level"] or 10),
            overall=ovr,
            seed_val=int(p["id"]),
        )
        p_updates.append(
            (
                new_elo, new_peak, int(p["wins_1v1"]) + w_add, int(p["losses_1v1"]) + l_add,
                new_2v2_ind, new_peak_2v2_ind,
                new_form, new_xp, new_lv, new_top_json, p["id"],
            )
        )

    if p_updates:
        conn.executemany(
            """
            UPDATE players
            SET elo_1v1 = ?, peak_elo_1v1 = ?, wins_1v1 = ?, losses_1v1 = ?,
                elo_2v2_individual = ?, peak_elo_2v2_individual = ?,
                form = ?, main_legend_xp = ?, main_legend_level = ?, top_legends_json = ?
            WHERE id = ?
            """,
            p_updates,
        )

    duo_rows = conn.execute(
        """
        SELECT d.id, d.elo_2v2, d.peak_elo_2v2, d.wins, d.losses, d.chemistry,
               p1.overall AS o1, p2.overall AS o2
        FROM duos d
        JOIN players p1 ON p1.id = d.player1_id
        JOIN players p2 ON p2.id = d.player2_id
        WHERE d.career_id = ? AND d.is_active = 1 AND d.md10_completed = 1
          AND p1.is_user = 0 AND p2.is_user = 0
          AND (
              d.region = ?
              OR d.id IN (
                  SELECT d2.id FROM duos d2
                  WHERE d2.career_id = ? AND d2.is_active = 1 AND d2.md10_completed = 1
                  ORDER BY d2.elo_2v2 DESC LIMIT 120
              )
          )
        """,
        (career_id, active_reg, career_id),
    ).fetchall()

    d_updates: list[tuple[int, int, int, int, int]] = []
    for d in duo_rows:
        avg_ovr = (int(d["o1"]) + int(d["o2"])) / 2.0
        elo = int(d["elo_2v2"])
        peak = int(d["peak_elo_2v2"] or elo)
        target_elo = min(3020.0, ovr_to_target_elo(avg_ovr, form=75.0) - 15.0 + (int(d["chemistry"] or 60) - 65) * 1.15)
        duo_cap = max(1150, ovr_elo_ceiling(avg_ovr) + 5)
        post_reset_lag = (target_elo - elo) >= 220.0
        over_inflated = elo > duo_cap
        if not post_reset_lag and not over_inflated and rng.random() > 0.38:
            continue
        games = rng.randint(3, 6) if post_reset_lag else rng.randint(1, 3)
        win_prob = max(0.22, min(0.83 if post_reset_lag else 0.76, 0.50 + ((target_elo - elo) / 245.0) * 0.27 + rng.gauss(0.0, 0.048)))
        w_add = sum(1 for _ in range(games) if rng.random() < win_prob)
        l_add = games - w_add
        k_2 = 13.0 if (post_reset_lag and elo < 2200) else 9.0
        delta_2 = round((w_add - l_add) * k_2)
        if over_inflated:
            new_elo = max(1000, min(duo_cap, min(elo, max(round(target_elo), elo + min(-10, delta_2)))))
        else:
            new_elo = max(1000, min(duo_cap, elo + delta_2))
        d_updates.append((new_elo, max(peak, new_elo), int(d["wins"]) + w_add, int(d["losses"]) + l_add, d["id"]))

    if d_updates:
        conn.executemany(
            "UPDATE duos SET elo_2v2 = ?, peak_elo_2v2 = ?, wins = ?, losses = ? WHERE id = ?",
            d_updates,
        )

    return {"players_simulated": len(p_updates), "games_1v1": games_total, "duos_simulated": len(d_updates)}


simulate_other_region_camps = _simulate_other_region_camps


def _simulate_same_org_duo_formation(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    rng: random.Random,
    now: str,
    event_date: Optional[str] = None,
) -> int:
    """
    Higher organic probability of 2v2 Duos forming between teammates of the SAME ORG!
      - Checks both the user's ORG and active NPC ORGs for same-region orgmates not yet paired with an orgmate.
      - Forms up to 6 organic same-ORG duos per week with boosted initial Chemistry (72-86) and active 2v2 status.
    """
    orgs = conn.execute(
        """
        SELECT id, name, tag, is_user_owned
        FROM organizations
        WHERE career_id = ?
        ORDER BY is_user_owned DESC, prestige DESC
        LIMIT 30
        """,
        (career_id,),
    ).fetchall()

    formed = 0
    for org in orgs:
        if formed >= 6:
            break
        # High probability for teammates in the same ORG to team up (80% for user's ORG, 60% for NPC ORGs)
        prob = 0.80 if org["is_user_owned"] else 0.60
        if rng.random() > prob:
            continue

        members = conn.execute(
            """
            SELECT id, name, region, bootcamp_region, bootcamp_weeks_remaining, overall, elo_1v1, elo_2v2
            FROM players
            WHERE career_id = ? AND organization_id = ? AND is_user = 0
            ORDER BY overall DESC
            """,
            (career_id, org["id"]),
        ).fetchall()
        if len(members) < 2:
            continue

        # Group strictly by effective active competitive region (never pair expired bootcamps or cross-server teammates!)
        by_reg: dict[str, list[sqlite3.Row]] = {}
        for m in members:
            eff_r = (
                m["bootcamp_region"]
                if (m["bootcamp_region"] and int(m["bootcamp_weeks_remaining"] or 0) > 0)
                else m["region"]
            )
            by_reg.setdefault(str(eff_r), []).append(m)

        # Players already in an active same-ORG duo or active ORG duo trial
        busy_pids: set[int] = set()
        for r in conn.execute(
            """
            SELECT d.player1_id, d.player2_id
            FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            WHERE d.career_id = ? AND d.is_active = 1
              AND p1.organization_id = ? AND p2.organization_id = ?
            """,
            (career_id, org["id"], org["id"]),
        ).fetchall():
            busy_pids.add(int(r["player1_id"]))
            busy_pids.add(int(r["player2_id"]))

        for reg_code, pool in by_reg.items():
            avail = [m for m in pool if int(m["id"]) not in busy_pids]
            if len(avail) < 2:
                continue
            p1, p2 = avail[0], avail[1]
            # Check if pair already exists (reactivate or insert)
            existing = conn.execute(
                """
                SELECT id FROM duos
                WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                LIMIT 1
                """,
                (career_id, p1["id"], p2["id"], p2["id"], p1["id"]),
            ).fetchone()
            avg_elo = round((int(p1["elo_2v2"] or p1["elo_1v1"]) + int(p2["elo_2v2"] or p2["elo_1v1"])) / 2)
            start_chem = rng.randint(74, 86)
            t_name = f"{p1['name']} & {p2['name']}"
            if existing:
                conn.execute(
                    "UPDATE duos SET is_active = 1, md10_completed = 1, region = ?, chemistry = MAX(chemistry, ?), team_name = ? WHERE id = ?",
                    (reg_code, start_chem, t_name, existing["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO duos (
                        career_id, player1_id, player2_id, team_name, region,
                        chemistry, elo_2v2, peak_elo_2v2, md10_games, md10_completed,
                        wins, losses, trial_status, is_active, formed_week
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 10, 1, 6, 4, 'none', 1, ?)
                    """,
                    (career_id, p1["id"], p2["id"], t_name, reg_code, start_chem, avg_elo, avg_elo, week),
                )
            formed += 1
            if org["is_user_owned"] or (int(p1["overall"]) >= 88 and int(p2["overall"]) >= 88):
                conn.execute(
                    """
                    INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, 'ORG DUO', ?)
                    """,
                    (
                        career_id, season, week, event_date,
                        f"SINERGIA DE ORG ({org['tag']}): {p1['name']} & {p2['name']} formam dupla 2v2!",
                        f"Companheiros de casa na {org['name']} ({reg_code}), os dois se uniram na 2v2 com Química inicial de {start_chem}/100!",
                        now,
                    ),
                )
            break

    return formed


def simulate_world_week(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    ev_now: Optional[dict],
    user_active_region: str,
    rng: random.Random,
    now: str,
    event_date: Optional[str] = None,
) -> dict:
    """Master weekly Living World tick — called every Monday inside advance_day()!"""
    # 1. Gentle rolling recency decay on PR tournament points (7%/week)
    conn.execute(
        """
        UPDATE players
        SET pr_recent_1v1 = ROUND(pr_recent_1v1 * 0.93, 1),
            pr_recent_2v2 = ROUND(pr_recent_2v2 * 0.93, 1)
        WHERE career_id = ? AND (pr_recent_1v1 > 0.5 OR pr_recent_2v2 > 0.5)
        """,
        (career_id,),
    )
    conn.execute(
        """
        UPDATE duos
        SET pr_recent = ROUND(pr_recent * 0.93, 1)
        WHERE career_id = ? AND pr_recent > 0.5
        """,
        (career_id,),
    )
    conn.execute(
        """
        UPDATE trios
        SET pr_recent = ROUND(pr_recent * 0.93, 1)
        WHERE career_id = ? AND pr_recent > 0.5
        """,
        (career_id,),
    )

    # 2. Full-Server + High-OVR Global Ranked 1v1, 2v2 & 3v3 simulation
    ladder_stats = _simulate_npc_ranked_ladder(conn, career_id, rng, user_active_region=user_active_region)

    # 3. Dynamic NPC OVR/Attribute Evolution + Breakouts + Hidden Prodigy + Weekly Career Phases (Prime/Slump)
    evolved = _simulate_npc_evolution(conn, career_id, season, week, rng, now, event_date=event_date)
    from app.engine.longevity import tick_weekly_career_phases
    tick_weekly_career_phases(conn, career_id, season, week, event_date or "2026-01-05", rng=rng, now=now)

    # 4. Free Agent Hiring, ORG Transfers & New Serious Brawlhalla Clans Emerging!
    market_stats = _simulate_org_market_and_new_clans(conn, career_id, season, week, rng, now, event_date=event_date)

    # 4b. High-probability organic Same-ORG 2v2 Duo formation!
    org_duos_formed = _simulate_same_org_duo_formation(conn, career_id, season, week, rng, now, event_date=event_date)

    # 5. Simulated Regional Camps in other 8 servers (when provided)
    if ev_now:
        _simulate_other_region_camps(conn, career_id, ev_now, user_active_region, rng)

    # 6. Recompute Power Ranking (PR) across all 45,000+ players and 2,250+ duos!
    recalculate_world_pr(conn, career_id)

    return {
        **ladder_stats,
        "evolved_npcs": evolved,
        **market_stats,
        "org_duos_formed": org_duos_formed,
    }
