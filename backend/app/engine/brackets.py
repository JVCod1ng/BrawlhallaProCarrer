"""
High-Performance Generalized Tournament Bracket Engine!
Supports ANY power-of-2 bracket size: 8, 16, 32, 64, 128, 256, 512, 1024!
  - Open Cups: 128 1v1 / 128 duos (256 players) 2v2 — Single Elimination
  - Seasonals: 256 1v1 / 256 duos (512 players) 2v2 — Double Elimination
  - Mid-Season LAN: 64 1v1 / 64 duos (128 players) 2v2 — Double Elimination
  - BCX World Championship: 1024 1v1 / 1024 duos (2048 players) 2v2 — Double Elimination + Bracket Reset!

Uses bulk executemany() + in-memory CPU simulation so even a 1,024-entry Double Elimination
bracket (2,047 series!) generates and simulates to the user's match in < 0.25 seconds!
"""

from datetime import datetime
import json
import math
import random
import sqlite3
from typing import Optional

from app.engine.elo import apply_series_elo
from app.engine.meta_2v2 import (
    award_legend_xp,
    award_player_stat_xp,
    bump_comp_synergy_after_match,
    resolve_duo_2v2_legends,
)
from app.engine.simulator import simulate_single_game

PRIZE_SPLITS = {
    1: 0.36,
    2: 0.18,
    3: 0.11,
    4: 0.07,
    5: 0.045,
    6: 0.045,
    7: 0.03,
    8: 0.03,
    9: 0.015,
    13: 0.008,
    17: 0.004,
}

POINTS_SPLITS = {
    1: 1.00,
    2: 0.72,
    3: 0.54,
    4: 0.40,
    5: 0.30,
    7: 0.22,
    9: 0.16,
    13: 0.12,
    17: 0.09,
    25: 0.06,
    33: 0.04,
    49: 0.03,
    65: 0.02,
}


def generate_seed_pairs(n: int) -> list[tuple[int, int]]:
    """Generates canonical tournament seeding pairs for any power of 2 (8..1024)."""
    seeds = [1, 2]
    while len(seeds) < n:
        nxt_size = len(seeds) * 2
        nxt = []
        for s in seeds:
            nxt.append(s)
            nxt.append(nxt_size + 1 - s)
        seeds = nxt
    return [(seeds[i], seeds[i + 1]) for i in range(0, len(seeds), 2)]


def _winners_round_label(matches_in_round: int, fmt: str) -> str:
    if fmt == "single_elimination":
        if matches_in_round == 1:
            return "Final"
        if matches_in_round == 2:
            return "Semifinais"
        if matches_in_round == 4:
            return "Quartas (Top 8)"
        if matches_in_round == 8:
            return "Oitavas (Top 16)"
        return f"Pools — Top {matches_in_round * 2}"
    # Double Elimination
    if matches_in_round == 1:
        return "Winners Final"
    if matches_in_round == 2:
        return "Winners Semis"
    if matches_in_round == 4:
        return "Winners Quartas (Top 12)"
    if matches_in_round == 8:
        return "Winners Top 24"
    return f"Winners R — Top {matches_in_round * 2}"


def _losers_round_label(lr: int, total_lr: int, matches_in_round: int) -> str:
    if lr == total_lr:
        return "Losers Final"
    if lr == total_lr - 1:
        return "Losers Semi"
    if lr == total_lr - 2:
        return "Losers Quartas"
    if lr == total_lr - 3:
        return "Losers Top 8"
    return f"Losers R{lr} ({matches_in_round} jogos)"


def _nearest_power_of_two(count: int) -> int:
    size = 8
    while size * 2 <= count and size < 1024:
        size *= 2
    return size


def _entry_players_map(conn: sqlite3.Connection, tournament_id: int) -> dict[int, tuple[Optional[int], Optional[int], Optional[int], bool]]:
    """Loads {entry_id: (pa_id, pb_id, pc_id, involves_user)} in ONE fast query (1v1, 2v2, 3v3!)."""
    rows = conn.execute(
        """
        SELECT te.id AS entry_id, te.player_id, te.duo_id, te.trio_id,
               p_solo.is_user AS solo_user,
               d.player1_id AS d_p1, d.player2_id AS d_p2,
               p1.is_user AS d_u1, p2.is_user AS d_u2,
               t.player1_id AS t_p1, t.player2_id AS t_p2, t.player3_id AS t_p3,
               tp1.is_user AS t_u1, tp2.is_user AS t_u2, tp3.is_user AS t_u3
        FROM tournament_entries te
        LEFT JOIN players p_solo ON p_solo.id = te.player_id
        LEFT JOIN duos d ON d.id = te.duo_id
        LEFT JOIN players p1 ON p1.id = d.player1_id
        LEFT JOIN players p2 ON p2.id = d.player2_id
        LEFT JOIN trios t ON t.id = te.trio_id
        LEFT JOIN players tp1 ON tp1.id = t.player1_id
        LEFT JOIN players tp2 ON tp2.id = t.player2_id
        LEFT JOIN players tp3 ON tp3.id = t.player3_id
        WHERE te.tournament_id = ?
        """,
        (tournament_id,),
    ).fetchall()
    out: dict[int, tuple[Optional[int], Optional[int], Optional[int], bool]] = {}
    for r in rows:
        if r["trio_id"]:
            out[r["entry_id"]] = (r["t_p1"], r["t_p2"], r["t_p3"], bool(r["t_u1"] or r["t_u2"] or r["t_u3"]))
        elif r["duo_id"]:
            out[r["entry_id"]] = (r["d_p1"], r["d_p2"], None, bool(r["d_u1"] or r["d_u2"]))
        else:
            out[r["entry_id"]] = (r["player_id"], None, None, bool(r["solo_user"]))
    return out


def generate_bracket(
    conn: sqlite3.Connection,
    tournament_id: int,
    career_id: int,
    mode: str,
    fmt: str,
    entries_by_seed: dict[int, int],
    best_of_early: int = 3,
    best_of_finals: int = 5,
) -> None:
    """Bulk-generates Single or Double Elimination bracket of size 8..1024 in <40ms!"""
    size = _nearest_power_of_two(len(entries_by_seed))
    r_total = int(math.log2(size))
    pairs = generate_seed_pairs(size)
    entry_map = _entry_players_map(conn, tournament_id)

    # Build node descriptors in memory first
    # Each node: dict with key, section, round_num, match_order, label, best_of, win_to, lose_to
    nodes: list[dict] = []
    node_idx_by_key: dict[tuple, int] = {}

    def add_node(key: tuple, section: str, rnum: int, morder: int, label: str, bo: int) -> int:
        idx = len(nodes)
        nodes.append(
            {
                "key": key,
                "section": section,
                "round_num": rnum,
                "match_order": morder,
                "label": label,
                "best_of": bo,
                "win_to": None,   # (target_idx, slot)
                "lose_to": None,  # (target_idx, slot)
                "e1": None,
                "e2": None,
            }
        )
        node_idx_by_key[key] = idx
        return idx

    if fmt == "single_elimination":
        for r in range(1, r_total + 1):
            m_count = size // (2 ** r)
            sec = "grand_final" if m_count == 1 else "winners"
            bo = best_of_finals if m_count <= 2 else best_of_early
            lbl = _winners_round_label(m_count, fmt)
            for i in range(m_count):
                add_node(("W", r, i), sec, r, i + 1, lbl, bo)
        for r in range(1, r_total):
            m_count = size // (2 ** r)
            for i in range(m_count):
                src = node_idx_by_key[("W", r, i)]
                dst = node_idx_by_key[("W", r + 1, i // 2)]
                nodes[src]["win_to"] = (dst, 1 if i % 2 == 0 else 2)
    else:
        # Double Elimination for ANY N = 2^r_total (8, 16, 32, 64, 128, 256, 512, 1024!)
        total_lr = 2 * (r_total - 1)

        # Winners rounds W[1..r_total]
        for r in range(1, r_total + 1):
            m_count = size // (2 ** r)
            bo = best_of_finals if m_count <= 2 else best_of_early
            lbl = _winners_round_label(m_count, fmt)
            for i in range(m_count):
                add_node(("W", r, i), "winners", r, i + 1, lbl, bo)

        # Losers rounds L[1..total_lr]
        for lr in range(1, total_lr + 1):
            m_count = size // (2 ** ((lr + 3) // 2))
            bo = best_of_finals if lr >= total_lr - 2 else best_of_early
            lbl = _losers_round_label(lr, total_lr, m_count)
            for i in range(m_count):
                add_node(("L", lr, i), "losers", lr, i + 1, lbl, bo)

        gf_idx = add_node(("GF", 0, 0), "grand_final", 99, 1, "Grand Finals", best_of_finals)
        gfr_idx = add_node(("GFR", 0, 0), "grand_final_reset", 100, 1, "Grand Finals (Reset)", best_of_finals)
        nodes[gf_idx]["lose_to"] = (gfr_idx, 1)  # reference to reset match

        # Wire Winners -> Winners & Winners -> Losers
        for r in range(1, r_total + 1):
            m_count = size // (2 ** r)
            for i in range(m_count):
                src = node_idx_by_key[("W", r, i)]
                if r < r_total:
                    dst_w = node_idx_by_key[("W", r + 1, i // 2)]
                    nodes[src]["win_to"] = (dst_w, 1 if i % 2 == 0 else 2)
                else:
                    nodes[src]["win_to"] = (gf_idx, 1)

                if r == 1:
                    dst_l = node_idx_by_key[("L", 1, i // 2)]
                    nodes[src]["lose_to"] = (dst_l, 1 if i % 2 == 0 else 2)
                else:
                    lr_drop = 2 * (r - 1)
                    # Cross-drop on even winners rounds to prevent immediate rematches
                    target_i = (m_count - 1 - i) if (r % 2 == 0) else i
                    dst_l = node_idx_by_key[("L", lr_drop, target_i)]
                    nodes[src]["lose_to"] = (dst_l, 1)

        # Wire Losers -> Losers & Losers Final -> GF
        for lr in range(1, total_lr + 1):
            m_count = size // (2 ** ((lr + 3) // 2))
            for i in range(m_count):
                src = node_idx_by_key[("L", lr, i)]
                if lr == total_lr:
                    nodes[src]["win_to"] = (gf_idx, 2)
                elif lr % 2 == 1:
                    # Odd -> Even (same count, goes to slot 2)
                    dst = node_idx_by_key[("L", lr + 1, i)]
                    nodes[src]["win_to"] = (dst, 2)
                else:
                    # Even -> Odd (halves count)
                    dst = node_idx_by_key[("L", lr + 1, i // 2)]
                    nodes[src]["win_to"] = (dst, 1 if i % 2 == 0 else 2)

    # Assign Round 1 seeds
    for idx, (s_a, s_b) in enumerate(pairs):
        w1_idx = node_idx_by_key[("W", 1, idx)]
        nodes[w1_idx]["e1"] = entries_by_seed[s_a]
        nodes[w1_idx]["e2"] = entries_by_seed[s_b]

    # Bulk-insert all series rows in ONE executemany!
    insert_rows = []
    for n in nodes:
        e1, e2 = n["e1"], n["e2"]
        p1a, p1b, p1c, u1 = entry_map.get(e1, (None, None, None, False)) if e1 else (None, None, None, False)
        p2a, p2b, p2c, u2 = entry_map.get(e2, (None, None, None, False)) if e2 else (None, None, None, False)
        status = "ready" if (e1 and e2) else "pending"
        insert_rows.append(
            (
                tournament_id, career_id, mode, n["section"], n["round_num"], n["match_order"],
                n["label"], n["best_of"], e1, e2, p1a, p1b, p1c, p2a, p2b, p2c, status, int(u1 or u2),
            )
        )

    conn.executemany(
        """
        INSERT INTO series (
            tournament_id, career_id, mode, bracket_section, round_num, match_order,
            round_label, best_of, entry1_id, entry2_id, p1_a_id, p1_b_id, p1_c_id, p2_a_id, p2_b_id, p2_c_id,
            status, involves_user
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        insert_rows,
    )

    # Fetch newly inserted series IDs in exact insertion order and bulk-wire pointers!
    db_ids = [
        r[0]
        for r in conn.execute(
            "SELECT id FROM series WHERE tournament_id = ? ORDER BY id ASC", (tournament_id,)
        ).fetchall()
    ]
    wire_updates = []
    for idx, n in enumerate(nodes):
        nw_id, nw_slot = (db_ids[n["win_to"][0]], n["win_to"][1]) if n["win_to"] else (None, None)
        nl_id, nl_slot = (db_ids[n["lose_to"][0]], n["lose_to"][1]) if n["lose_to"] else (None, None)
        if nw_id or nl_id:
            wire_updates.append((nw_id, nw_slot, nl_id, nl_slot, db_ids[idx]))

    conn.executemany(
        """
        UPDATE series
        SET next_winner_series_id = ?, next_winner_slot = ?,
            next_loser_series_id = ?, next_loser_slot = ?
        WHERE id = ?
        """,
        wire_updates,
    )

    conn.execute("UPDATE tournaments SET status = 'in_progress', bracket_size = ? WHERE id = ?", (size, tournament_id))


def _assign_entry_to_series(
    conn: sqlite3.Connection, series_id: int, slot: int, entry_id: int, entry_map: dict
) -> None:
    pa, pb, pc, has_user = entry_map.get(entry_id, (None, None, None, False))
    if slot == 1:
        conn.execute(
            "UPDATE series SET entry1_id = ?, p1_a_id = ?, p1_b_id = ?, p1_c_id = ?, involves_user = MAX(involves_user, ?) WHERE id = ?",
            (entry_id, pa, pb, pc, int(has_user), series_id),
        )
    else:
        conn.execute(
            "UPDATE series SET entry2_id = ?, p2_a_id = ?, p2_b_id = ?, p2_c_id = ?, involves_user = MAX(involves_user, ?) WHERE id = ?",
            (entry_id, pa, pb, pc, int(has_user), series_id),
        )
    row = conn.execute("SELECT entry1_id, entry2_id, status FROM series WHERE id = ?", (series_id,)).fetchone()
    if row and row["entry1_id"] and row["entry2_id"] and row["status"] == "pending":
        conn.execute("UPDATE series SET status = 'ready' WHERE id = ?", (series_id,))


def record_game_and_advance(
    conn: sqlite3.Connection,
    series_id: int,
    winner_side: int,
    map_name: str,
    stocks_remaining: int,
    duration_seconds: int,
    p1_a_legend: Optional[str] = None,
    p1_b_legend: Optional[str] = None,
    p2_a_legend: Optional[str] = None,
    p2_b_legend: Optional[str] = None,
    user_damage_dealt: Optional[float] = None,
    user_damage_taken: Optional[float] = None,
    user_kos: Optional[int] = None,
    user_falls: Optional[int] = None,
    user_suicides: int = 0,
    opp_damage_dealt: Optional[float] = None,
    player_stats: Optional[list[dict]] = None,
    source: str = "simulated",
    replay_file: Optional[str] = None,
    screenshot_file: Optional[str] = None,
    p1_c_legend: Optional[str] = None,
    p2_c_legend: Optional[str] = None,
) -> dict:
    s = conn.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
    if not s:
        raise ValueError(f"Série {series_id} não encontrada")
    if s["status"] == "completed":
        raise ValueError("Esta série já foi finalizada")
    if s["status"] not in ("ready", "in_progress"):
        raise ValueError("Esta série ainda aguarda definição dos adversários")

    game_number = s["score1"] + s["score2"] + 1
    now = datetime.now().isoformat(timespec="seconds")
    stats_json = json.dumps(player_stats, ensure_ascii=False) if player_stats else None

    conn.execute(
        """
        INSERT INTO games (
            series_id, game_number, map_name, winner_side, stocks_remaining,
            duration_seconds, p1_a_legend, p1_b_legend, p1_c_legend, p2_a_legend, p2_b_legend, p2_c_legend,
            user_damage_dealt, user_damage_taken, user_kos, user_falls,
            user_suicides, opp_damage_dealt, player_stats_json, source, replay_file, screenshot_file, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            series_id, game_number, map_name, winner_side, stocks_remaining,
            duration_seconds, p1_a_legend, p1_b_legend, p1_c_legend, p2_a_legend, p2_b_legend, p2_c_legend,
            user_damage_dealt, user_damage_taken, user_kos, user_falls,
            user_suicides, opp_damage_dealt, stats_json, source, replay_file, screenshot_file, now,
        ),
    )

    from app.engine.crew_battle import apply_crew_bout_update, is_crew_battle_series
    crew_state_after = None
    if is_crew_battle_series(conn, s):
        crew_state_after, new_s1, new_s2, series_completed, series_winner = apply_crew_bout_update(
            conn, s, winner_side=winner_side, stocks_remaining=stocks_remaining, map_name=map_name
        )
    else:
        new_s1 = s["score1"] + (1 if winner_side == 1 else 0)
        new_s2 = s["score2"] + (1 if winner_side == 2 else 0)
        needed = s["best_of"] // 2 + 1

        series_completed = (new_s1 >= needed) or (new_s2 >= needed)
        series_winner = (1 if new_s1 >= needed else 2) if series_completed else None
    new_status = "completed" if series_completed else "in_progress"

    conn.execute(
        """
        UPDATE series
        SET score1 = ?, score2 = ?, winner_side = ?, status = ?,
            completed_at = CASE WHEN ? = 'completed' THEN ? ELSE completed_at END
        WHERE id = ?
        """,
        (new_s1, new_s2, series_winner, new_status, new_status, now, series_id),
    )

    elo_res = {"elo_delta_user": 0, "md10_just_completed": False, "md10_games": None, "revealed_elo_2v2": None}
    tournament_completed = False
    bracket_reset_triggered = False
    legend_xp_res = None
    stat_gains_res = None
    rematch_offered_by_ai = False
    duo_missions_completed: list[dict] = []
    is_ranked = s["tournament_id"] is None

    p1c_id = s["p1_c_id"] if "p1_c_id" in s.keys() else None
    p2c_id = s["p2_c_id"] if "p2_c_id" in s.keys() else None

    user_id = None
    user_side = None
    if s["involves_user"]:
        c_row = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (s["career_id"],)).fetchone()
        if c_row:
            user_id = c_row["user_player_id"]
            user_side = 1 if user_id in (s["p1_a_id"], s["p1_b_id"], p1c_id) else 2
            user_won_game = winner_side == user_side

            # Count EVERY individual game played in Ranked
            if is_ranked:
                conn.execute(
                    "UPDATE careers SET ranked_matches_this_week = ranked_matches_this_week + 1 WHERE id = ?",
                    (s["career_id"],),
                )

            # Award Legend XP to ALL fighters in this match (user + every NPC partner & opponent!)
            slot_entries = [
                (1, s["p1_a_id"], p1_a_legend),
                (1, s["p1_b_id"], p1_b_legend),
                (1, p1c_id, p1_c_legend),
                (2, s["p2_a_id"], p2_a_legend),
                (2, s["p2_b_id"], p2_b_legend),
                (2, p2c_id, p2_c_legend),
            ]
            for f_side, f_pid, f_leg in slot_entries:
                if not f_pid:
                    continue
                f_won = winner_side == f_side
                leg_used = f_leg
                if not leg_used:
                    f_row = conn.execute("SELECT main_legend FROM players WHERE id = ?", (f_pid,)).fetchone()
                    leg_used = f_row["main_legend"] if f_row else "Bödvar"
                xp_amt = (120 if f_won else 65) if is_ranked else (180 if f_won else 95)
                res_xp = award_legend_xp(
                    conn=conn,
                    career_id=s["career_id"],
                    player_id=f_pid,
                    legend_name=leg_used,
                    xp_gain=xp_amt,
                    count_game=True,
                    won=f_won,
                )
                if f_pid == user_id:
                    legend_xp_res = res_xp

    if series_completed and series_winner:
        career = conn.execute("SELECT season, week, career_date, ranked_matches_this_week FROM careers WHERE id = ?", (s["career_id"],)).fetchone()
        t_row = (
            conn.execute("SELECT * FROM tournaments WHERE id = ?", (s["tournament_id"],)).fetchone()
            if s["tournament_id"]
            else None
        )
        tier = t_row["tier"] if t_row else "ranked"

        elo_res = apply_series_elo(
            conn=conn,
            career_id=s["career_id"],
            series_id=series_id,
            mode=s["mode"],
            winner_side=series_winner,
            p1_ids=[s["p1_a_id"], s["p1_b_id"], p1c_id],
            p2_ids=[s["p2_a_id"], s["p2_b_id"], p2c_id],
            score1=new_s1,
            score2=new_s2,
            tier=tier,
            season=career["season"],
            week=career["week"],
            best_of=s["best_of"],
        )
        conn.execute("UPDATE series SET elo_delta_user = ? WHERE id = ?", (elo_res["elo_delta_user"], series_id))

        if s["involves_user"] and user_id and user_side:
            user_won_series = series_winner == user_side
            conn.execute(
                "UPDATE careers SET energy = MAX(10, energy - 5), updated_at = ? WHERE id = ?",
                (now, s["career_id"]),
            )

            # Award match Stat XP (v0.17.0 longevity curve: Ranked is gentle & diminishes after 6 games/day; Camps reward big-stage growth!)
            games_n = new_s1 + new_s2
            if is_ranked:
                daily_played = int(career["ranked_matches_this_week"] or 0)
                grind_fatigue = 0.35 if daily_played > 6 else 1.0
                base_xp = (3.8 if user_won_series else 2.2) * (0.80 + 0.20 * games_n) * grind_fatigue
                if s["mode"] in ("2v2", "3v3"):
                    xp_map = {"teamplay": round(base_xp * 1.10, 1), "neutral": round(base_xp * 0.80, 1)}
                else:
                    picks = random.sample(["neutral", "punish", "edgeguard", "mental"], 2)
                    xp_map = {picks[0]: round(base_xp, 1), picks[1]: round(base_xp * 0.70, 1)}
            else:
                base_xp = (16.0 if user_won_series else 9.0) * (1.15 if s["best_of"] >= 5 else 1.0)
                if s["mode"] in ("2v2", "3v3"):
                    xp_map = {
                        "teamplay": round(base_xp * 1.05, 1),
                        "neutral": round(base_xp * 0.80, 1),
                        "mental": round(base_xp * 0.55, 1),
                    }
                else:
                    picks = random.sample(["neutral", "punish", "edgeguard", "mental"], 2)
                    xp_map = {
                        picks[0]: round(base_xp, 1),
                        picks[1]: round(base_xp * 0.80, 1),
                        "mental": round(base_xp * 0.50, 1),
                    }
            stat_gains_res = award_player_stat_xp(conn, user_id, xp_map)

            # 2v2 Per-Comp Synergy + Official Camp Duo Interactions Mission Progress!
            if s["mode"] == "2v2":
                ua, ub = (s["p1_a_id"], s["p1_b_id"]) if user_side == 1 else (s["p2_a_id"], s["p2_b_id"])
                ud = (
                    conn.execute(
                        """
                        SELECT * FROM duos
                        WHERE career_id = ?
                          AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                        ORDER BY is_active DESC, id DESC LIMIT 1
                        """,
                        (s["career_id"], ua, ub, ub, ua),
                    ).fetchone()
                    if (ua and ub)
                    else None
                )
                if ud:
                    l1, l2 = resolve_duo_2v2_legends(conn, ud)
                    bump_comp_synergy_after_match(conn, s["career_id"], ud["id"], l1, l2, won=user_won_series)
                    # Advance any active Official Camp Duo mission (e.g. "Jogue partidas com {{Duo}} 0/3")!
                    from app.engine.duo_interactions import advance_duo_mission_progress
                    duo_missions_completed = advance_duo_mission_progress(
                        conn, s["career_id"], ud["id"], games_added=games_n
                    )
                    # Gradual Hidden Duo Potential growth for Zattana / secret protocol partner!
                    part_id = ub if ua == user_id else ua
                    if part_id:
                        from app.engine.relationships import get_character_key_for_player, progress_secret_duo_growth
                        ck = get_character_key_for_player(conn, s["career_id"], part_id)
                        if ck:
                            progress_secret_duo_growth(
                                conn, s["career_id"], character_key=ck, trigger="match", games_played=games_n
                            )
                    # Track Ranked 2v2 games if user's duo is currently in an ORG Duo Trial!
                    if is_ranked:
                        tr_row = conn.execute(
                            "SELECT id FROM org_duo_trials WHERE career_id = ? AND duo_id = ? AND status = 'trial' LIMIT 1",
                            (s["career_id"], ud["id"]),
                        ).fetchone()
                        if tr_row:
                            conn.execute(
                                "UPDATE org_duo_trials SET ranked_games_played = ranked_games_played + ? WHERE id = ?",
                                (games_n, tr_row["id"]),
                            )
                            from app.engine.org_manager import _evaluate_org_duo_trial_graduation
                            _evaluate_org_duo_trial_graduation(
                                conn, s["career_id"], tr_row["id"],
                                career["season"], career["week"], career["career_date"],
                                datetime.now().isoformat(timespec="seconds"),
                            )

            # Dynamic Rivalries & Permanent Head-to-Head (H2H) — EXCLUSIVELY for Tournament (Camp) matches!
            from app.engine.longevity import record_rivalry_meeting, update_user_career_phase_after_match
            opp_primary_id = s["p2_a_id"] if user_side == 1 else s["p1_a_id"]
            if (not is_ranked) and opp_primary_id and s["mode"] in ("1v1", "2v2"):
                rl_low = str(s["round_label"] or "").lower()
                is_decisive = any(k in rl_low for k in ("top 8", "quarter", "semi", "final", "grand"))
                riv_res = record_rivalry_meeting(
                    conn=conn,
                    career_id=s["career_id"],
                    opponent_id=int(opp_primary_id),
                    mode=s["mode"],
                    user_won=user_won_series,
                    is_camp=True,
                    is_decisive=is_decisive,
                    iso_date=career["career_date"] or "2026-01-05",
                    season=int(career["season"]),
                    week=int(career["week"]),
                    now=now,
                )
                if riv_res.get("is_official") and user_won_series:
                    conn.execute(
                        "UPDATE careers SET fanbase = fanbase + 240, reputation = MIN(100, reputation + 2) WHERE id = ?",
                        (s["career_id"],),
                    )
                    if t_row:
                        from app.engine.press_conference import maybe_create_press_conference
                        maybe_create_press_conference(
                            conn=conn,
                            career_id=s["career_id"],
                            tournament_id=t_row["id"],
                            tournament_name=t_row["name"],
                            tier=t_row["tier"],
                            placement=4,
                            event_date=career["career_date"] or "2026-01-05",
                            rival_id=int(opp_primary_id),
                            rival_name=riv_res.get("opponent_name"),
                            trigger_kind="rival_win",
                            now=now,
                        )
            update_user_career_phase_after_match(conn, s["career_id"], user_id, user_won=user_won_series)

            # Follower-Driven Event: Organic Fan Friend Request after matching someone on Ranked!
            if is_ranked:
                opp_ranked_ids = [
                    int(x)
                    for x in ((s["p2_a_id"], s["p2_b_id"], p2c_id) if user_side == 1 else (s["p1_a_id"], s["p1_b_id"], p1c_id))
                    if x and int(x) != int(user_id)
                ]
                if opp_ranked_ids:
                    from app.engine.content_creator import maybe_trigger_ranked_fan_friend_request
                    maybe_trigger_ranked_fan_friend_request(
                        conn=conn,
                        career_id=s["career_id"],
                        opponent_ids=opp_ranked_ids,
                        iso_date=career["career_date"] or "2026-01-05",
                        season=int(career["season"]),
                        week=int(career["week"]),
                        now=now,
                    )

            # Ranked Rematch Roll: Opponent has a realistic chance to challenge you for a Rematch!
            if is_ranked and (career["ranked_matches_this_week"] or 0) < 20:
                close_match = (abs(new_s1 - new_s2) == 1) or (stocks_remaining == 1)
                offer_chance = 0.68 if (user_won_series or close_match) else 0.38
                if random.random() < offer_chance:
                    conn.execute("UPDATE series SET rematch_status = 'ai_pending' WHERE id = ?", (series_id,))
                    rematch_offered_by_ai = True

        if t_row:
            entry_map = _entry_players_map(conn, t_row["id"])
            tournament_completed, bracket_reset_triggered = _advance_bracket_after_series(
                conn, t_row, s, series_winner, entry_map
            )

    return {
        "series_id": series_id,
        "game_number": game_number,
        "score1": new_s1,
        "score2": new_s2,
        "series_completed": series_completed,
        "series_winner": series_winner,
        "elo_delta_user": elo_res["elo_delta_user"],
        "md10_just_completed": elo_res["md10_just_completed"],
        "md10_games": elo_res["md10_games"],
        "revealed_elo_2v2": elo_res["revealed_elo_2v2"],
        "md10_1v1_just_completed": elo_res.get("md10_1v1_just_completed", False),
        "md10_1v1_games": elo_res.get("md10_1v1_games"),
        "post_match_2v2_individual": elo_res.get("post_match_2v2_individual"),
        "sweep_2_0_bonus": elo_res.get("sweep_2_0_bonus", False),
        "player_stats": player_stats,
        "legend_xp": legend_xp_res,
        "stat_gains": stat_gains_res,
        "duo_missions_completed": duo_missions_completed,
        "rematch_offered_by_ai": rematch_offered_by_ai,
        "tournament_completed": tournament_completed,
        "bracket_reset_triggered": bracket_reset_triggered,
    }


def compute_series_phase(fmt: str, bracket_size: int, section: str, round_num: int) -> int:
    """
    Canonical synchronous wave/phase clock for Single & Double Elimination brackets.
    Guarantees every directed bracket edge strictly increases phase, so simulating
    phases < user_phase always populates the user's current round WITHOUT pre-simulating
    later rounds ahead of the user!
      - Single Elim: W[r] -> phase r (1..log2(N))
      - Double Elim:
          * W1 -> phase 1
          * W[r] (r >= 2) -> phase 2*(r - 1)   (W2=2, W3=4, ..., WF=total_lr)
          * L[lr] (lr >= 1) -> phase lr + 1    (L1=2 synced w/ W2, L2=3, L3=4 synced w/ W3, ..., LF=total_lr+1)
          * Grand Final -> total_lr + 2
          * Grand Final Reset -> total_lr + 3
    """
    r_total = int(math.log2(max(8, int(bracket_size or 16))))
    if fmt == "single_elimination":
        return max(1, int(round_num or 1))

    total_lr = 2 * (r_total - 1)
    if section == "winners":
        r = max(1, int(round_num or 1))
        return 1 if r == 1 else 2 * (r - 1)
    if section == "losers":
        return max(1, int(round_num or 1)) + 1
    if section == "grand_final":
        return total_lr + 2
    if section == "grand_final_reset":
        return total_lr + 3
    return total_lr + 4


def bcx_day_phase_limit(t_row: sqlite3.Row) -> Optional[int]:
    """
    Authentic BCX Fri/Sat/Sun Schedule Lock:
      - Friday (BCX 2v2 `day1_locked`): pauses right BEFORE Top 4 (`phase == total_lr`) until Championship Sunday!
      - Saturday (BCX 1v1 `day1_locked`): pauses right BEFORE Top 8 (`phase == total_lr - 2`) until Championship Sunday!
      - Sunday (`finals_unlocked` or non-BCX): returns None (unrestricted).
    """
    keys = t_row.keys() if hasattr(t_row, "keys") else []
    if t_row["tier"] != "bcx" or t_row["format"] != "double_elimination":
        return None
    stage = t_row["bcx_stage"] if "bcx_stage" in keys else None
    if stage != "day1_locked":
        return None
    bsize = max(8, int(t_row["bracket_size"] or 16))
    r_total = int(math.log2(bsize))
    total_lr = 2 * (r_total - 1)
    if t_row["mode"] == "2v2":
        return max(1, total_lr - 1)  # Stops right before Winners Final & Losers Semi (Top 4!)
    return max(1, total_lr - 3)      # Stops right before Winners Semis & Losers Top 8 (Top 8!)


def format_placement_label(placement: Optional[int], bracket_size: int, fmt: str) -> str:
    """Formats authentic Challengermode/Start.gg placement ranges (1º, 2º, 3º, 4º, 5º-6º, 7º-8º, 9º-12º...)."""
    if not placement:
        return "—"
    pl = int(placement)
    if pl <= 2:
        return f"{pl}º"
    if fmt == "single_elimination":
        # Single Elim: 3-4, 5-8, 9-16, 17-32...
        upper = min(bracket_size, (pl - 1) * 2)
        return f"{pl}º-{upper}º" if upper > pl else f"{pl}º"
    # Double Elim: 3, 4, 5-6, 7-8, 9-12, 13-16, 17-24, 25-32...
    if pl <= 4:
        return f"{pl}º"
    # Determine tie block size for standard DE placements
    # 5..6 (size 2), 7..8 (size 2), 9..12 (size 4), 13..16 (size 4), 17..24 (size 8), 25..32 (size 8)...
    p = 2
    while True:
        low_even = 2 * p + 1
        high_even = 3 * p
        low_odd = 3 * p + 1
        high_odd = 4 * p
        if pl == low_even:
            return f"{pl}º-{min(bracket_size, high_even)}º"
        if pl == low_odd:
            return f"{pl}º-{min(bracket_size, high_odd)}º"
        if low_even > bracket_size:
            break
        p *= 2
    return f"{pl}º"


def _elimination_placement_general(bracket_size: int, fmt: str, section: str, round_num: int) -> int:
    """
    Computes mathematically exact placement tier for ANY power-of-2 bracket size (8..1024):
      - Single Elim: 3, 5, 9, 17, 33, 65, ...
      - Double Elim Losers Round lr (m = N // 2^((lr+3)//2)):
          * Odd lr  (1, 3, ..., total_lr-1): 3*m + 1  (e.g. N=256: 193, 97, 49, 25, 13, 7, 4)
          * Even lr (2, 4, ..., total_lr):   2*m + 1  (e.g. N=256: 129, 65, 33, 17,  9, 5, 3)
    Strictly monotonic: winning a Losers match ALWAYS guarantees finishing strictly ahead of the defeated opponent!
    """
    if fmt == "single_elimination":
        return (bracket_size // (2 ** round_num)) + 1

    if section == "losers":
        m_count = max(1, bracket_size // (2 ** ((round_num + 3) // 2)))
        if round_num % 2 == 1:
            return (m_count * 3) + 1
        return (m_count * 2) + 1
    return bracket_size


def _advance_bracket_after_series(
    conn: sqlite3.Connection,
    t_row: sqlite3.Row,
    s: sqlite3.Row,
    series_winner: int,
    entry_map: dict,
) -> tuple[bool, bool]:
    win_entry = s["entry1_id"] if series_winner == 1 else s["entry2_id"]
    lose_entry = s["entry2_id"] if series_winner == 1 else s["entry1_id"]
    section = s["bracket_section"]
    fmt = t_row["format"]

    if section == "grand_final":
        if fmt == "double_elimination" and series_winner == 2 and s["next_loser_series_id"]:
            gfr_id = s["next_loser_series_id"]
            _assign_entry_to_series(conn, gfr_id, 1, s["entry1_id"], entry_map)
            _assign_entry_to_series(conn, gfr_id, 2, s["entry2_id"], entry_map)
            return False, True
        else:
            if s["next_loser_series_id"]:
                conn.execute("UPDATE series SET status = 'skipped' WHERE id = ?", (s["next_loser_series_id"],))
            _finalize_tournament(conn, t_row, win_entry, lose_entry, entry_map)
            return True, False

    if section == "grand_final_reset":
        _finalize_tournament(conn, t_row, win_entry, lose_entry, entry_map)
        return True, False

    if s["next_winner_series_id"] and s["next_winner_slot"]:
        _assign_entry_to_series(conn, s["next_winner_series_id"], s["next_winner_slot"], win_entry, entry_map)

    if s["next_loser_series_id"] and s["next_loser_slot"]:
        _assign_entry_to_series(conn, s["next_loser_series_id"], s["next_loser_slot"], lose_entry, entry_map)
    else:
        bsize = t_row["bracket_size"] or 16
        pl = _elimination_placement_general(bsize, fmt, section, s["round_num"])
        conn.execute(
            "UPDATE tournament_entries SET final_placement = ? WHERE id = ? AND final_placement IS NULL",
            (pl, lose_entry),
        )
    return False, False


def _finalize_tournament(
    conn: sqlite3.Connection,
    t_row: sqlite3.Row,
    champion_entry_id: int,
    runner_up_entry_id: int,
    entry_map: dict,
) -> None:
    conn.execute("UPDATE tournament_entries SET final_placement = 1 WHERE id = ?", (champion_entry_id,))
    conn.execute("UPDATE tournament_entries SET final_placement = 2 WHERE id = ?", (runner_up_entry_id,))
    conn.execute(
        "UPDATE tournaments SET status = 'completed', winner_entry_id = ? WHERE id = ?",
        (champion_entry_id, t_row["id"]),
    )

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (t_row["career_id"],)).fetchone()
    user_id = career["user_player_id"]
    now = datetime.now().isoformat(timespec="seconds")

    active_contract = conn.execute(
        "SELECT prize_cut_pct FROM contracts WHERE career_id = ? AND player_id = ? AND status = 'active' LIMIT 1",
        (t_row["career_id"], user_id),
    ).fetchone()
    prize_cut = active_contract["prize_cut_pct"] if active_contract else 0

    podium_bonus_total = conn.execute(
        "SELECT COALESCE(SUM(podium_bonus), 0) FROM sponsors WHERE career_id = ? AND is_active = 1",
        (t_row["career_id"],),
    ).fetchone()[0]

    entries = conn.execute(
        "SELECT * FROM tournament_entries WHERE tournament_id = ?", (t_row["id"],)
    ).fetchall()

    def split_for(table: dict[int, float], pl: int) -> float:
        if pl in table:
            return table[pl]
        for k in sorted(table.keys()):
            if pl <= k:
                return table[k]
        return 0.0

    entry_updates = []
    pts_col = "circuit_points_1v1" if t_row["mode"] == "1v1" else ("circuit_points_3v3" if t_row["mode"] == "3v3" else "circuit_points_2v2")
    pr_rec_col = "pr_recent_1v1" if t_row["mode"] == "1v1" else "pr_recent_2v2"
    title_col = "titles_1v1" if t_row["mode"] == "1v1" else ("titles_3v3" if t_row["mode"] == "3v3" else "titles_2v2")
    major_badge_col = None
    if t_row["tier"] == "bcx":
        major_badge_col = "bcx_titles_1v1" if t_row["mode"] == "1v1" else ("bcx_titles_2v2" if t_row["mode"] == "2v2" else None)
    elif t_row["tier"] == "lan":
        major_badge_col = "midseason_titles_1v1" if t_row["mode"] == "1v1" else ("midseason_titles_2v2" if t_row["mode"] == "2v2" else None)
    from app.engine.world_sim import TIER_PR_WEIGHT, recalculate_world_pr
    pr_tier_mult = TIER_PR_WEIGHT.get(t_row["tier"], 0.85)
    player_updates = []
    major_winner_pids: list[int] = []
    duo_updates = []
    trio_updates = []
    user_2v2_camp_placement: Optional[int] = None
    champion_name = ""

    # Check if user owns an ORG so prize cuts from signed NPC roster members flow back into treasury!
    user_org = conn.execute(
        "SELECT id, name FROM organizations WHERE career_id = ? AND is_user_owned = 1 LIMIT 1",
        (t_row["career_id"],),
    ).fetchone()
    org_roster_cuts: dict[int, int] = {}
    if user_org:
        for rc in conn.execute(
            """
            SELECT player_id, prize_cut_pct FROM contracts
            WHERE career_id = ? AND organization_id = ? AND status = 'active' AND player_id != ?
            """,
            (t_row["career_id"], user_org["id"], user_id),
        ).fetchall():
            org_roster_cuts[rc["player_id"]] = int(rc["prize_cut_pct"])
    org_prize_cut_earned = 0.0

    for e in entries:
        pl = e["final_placement"] or 129
        prize = round(t_row["prize_pool"] * split_for(PRIZE_SPLITS, pl), 2) if pl <= 17 else 0.0
        pts = round(t_row["points_pool"] * split_for(POINTS_SPLITS, pl)) if pl <= 65 else max(1, round(t_row["points_pool"] * 0.01))
        entry_updates.append((prize, pts, e["id"]))
        if pl == 1:
            champion_name = e["entry_name"]

        pa, pb, pc, has_user = entry_map.get(e["id"], (None, None, None, False))
        pids = [x for x in (pa, pb, pc) if x is not None]
        per_player_prize = round(prize / max(1, len(pids)), 2)

        pr_add = round(pts * pr_tier_mult, 1)
        for pid in pids:
            player_updates.append((pts, pr_add, per_player_prize, 1 if pl == 1 else 0, pid))
            if pl == 1 and major_badge_col:
                major_winner_pids.append(pid)
            if per_player_prize > 0 and pid in org_roster_cuts:
                org_prize_cut_earned += round(per_player_prize * (org_roster_cuts[pid] / 100.0), 2)

        if e["duo_id"] and pts > 0:
            duo_updates.append((pts, pr_add, e["duo_id"]))
        if "trio_id" in e.keys() and e["trio_id"] and pts > 0:
            trio_updates.append((pts, pr_add, e["trio_id"]))

        if has_user:
            if t_row["mode"] == "2v2":
                user_2v2_camp_placement = pl
            net_prize = round(per_player_prize * (1.0 - prize_cut / 100.0), 2)
            bonus = podium_bonus_total if pl <= 3 else 0.0
            rep_gain = {1: 16, 2: 11, 3: 8, 4: 6, 5: 4, 7: 3, 9: 2}.get(pl, 1)
            if t_row["tier"] in ("seasonal", "lan"):
                rep_gain = round(rep_gain * 1.5)
            elif t_row["tier"] == "bcx":
                rep_gain = round(rep_gain * 2.5)
            u_phase_row = conn.execute("SELECT career_phase FROM players WHERE id = ?", (user_id,)).fetchone()
            prime_fan_mult = 1.20 if (u_phase_row and u_phase_row["career_phase"] == "prime") else 1.0
            fan_gain = round(rep_gain * 65 * prime_fan_mult)

            conn.execute(
                """
                UPDATE careers
                SET cash = cash + ?, reputation = MIN(100, reputation + ?),
                    fanbase = fanbase + ?, morale = MIN(100, morale + ?), updated_at = ?
                WHERE id = ?
                """,
                (net_prize + bonus, rep_gain, fan_gain, 10 if pl <= 3 else 2, now, t_row["career_id"]),
            )
            if pl == 1:
                from app.engine.longevity import record_hall_of_fame_milestone, update_user_career_phase_after_match
                update_user_career_phase_after_match(conn, t_row["career_id"], user_id, user_won=True, is_camp_title=True)
                ev_dt_u = t_row["event_date"] or career["career_date"] or "2026-01-05"
                yr_u = int(str(ev_dt_u)[:4]) if str(ev_dt_u)[:4].isdigit() else (2025 + int(t_row["season"] or 1))
                u_name_r = conn.execute("SELECT name FROM players WHERE id = ?", (user_id,)).fetchone()
                u_nm = u_name_r["name"] if u_name_r else "Você"
                if t_row["tier"] in ("bcx", "lan", "seasonal") or conn.execute("SELECT COUNT(*) FROM trophies WHERE career_id = ? AND placement = 1", (t_row["career_id"],)).fetchone()[0] == 0:
                    record_hall_of_fame_milestone(
                        conn, t_row["career_id"], year=yr_u, event_date=ev_dt_u,
                        category="user_milestone",
                        title=f"Título: {u_nm} vence {t_row['name']} ({t_row['mode'].upper()})!",
                        subtitle=f"Conquista marcante (Tier {t_row['tier'].upper()}) com premiação líquida de USD {round(net_prize):,}!",
                        player_id=user_id, player_name=u_nm, region=t_row["region"],
                        dedup_key=f"utitle_{t_row['id']}", now=now,
                    )

            if pl <= 3:
                partner_name = None
                if t_row["mode"] in ("2v2", "3v3"):
                    others = [x for x in (pa, pb, pc) if x is not None and x != user_id]
                    if others:
                        p_names = [
                            r["name"]
                            for r in conn.execute(
                                f"SELECT name FROM players WHERE id IN ({','.join('?' * len(others))})",
                                others,
                            ).fetchall()
                        ]
                        partner_name = " & ".join(p_names) if p_names else None
                ev_dt = t_row["event_date"] or career["career_date"]
                conn.execute(
                    """
                    INSERT INTO trophies (career_id, season, week, event_date, tournament_name, mode, tier, placement, partner_name, prize_won)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        t_row["career_id"], t_row["season"], t_row["week"], ev_dt,
                        t_row["name"], t_row["mode"], t_row["tier"],
                        pl, partner_name, net_prize,
                    ),
                )

    conn.executemany(
        "UPDATE tournament_entries SET prize_won = ?, points_won = ? WHERE id = ?",
        entry_updates,
    )
    conn.executemany(
        f"UPDATE players SET {pts_col} = {pts_col} + ?, {pr_rec_col} = {pr_rec_col} + ?, earnings = ROUND(earnings + ?, 2), {title_col} = {title_col} + ? WHERE id = ?",
        player_updates,
    )
    if major_badge_col and major_winner_pids:
        conn.executemany(
            f"UPDATE players SET {major_badge_col} = {major_badge_col} + 1 WHERE id = ?",
            [(pid,) for pid in major_winner_pids],
        )

    # LAN / BCX Presencial Factor growth (+4 Champion, +2 Top 8) & Hall of Fame Champion record!
    if t_row["tier"] in ("bcx", "lan"):
        lan_boosts: list[tuple[int, int]] = []
        champ_pid_hof = None
        for e in entries:
            pl_e = int(e["final_placement"] or 999)
            if pl_e <= 8:
                pa_e, pb_e, pc_e, _ = entry_map.get(e["id"], (None, None, None, False))
                for pid_e in [x for x in (pa_e, pb_e, pc_e) if x is not None]:
                    lan_boosts.append((4 if pl_e == 1 else 2, pid_e))
                    if pl_e == 1 and champ_pid_hof is None:
                        champ_pid_hof = pid_e
        if lan_boosts:
            conn.executemany(
                "UPDATE players SET lan_factor = MIN(99, COALESCE(lan_factor, 75) + ?) WHERE id = ?",
                lan_boosts,
            )
        if champion_name:
            from app.engine.longevity import record_hall_of_fame_milestone
            ev_dt_m = t_row["event_date"] or career["career_date"] or "2026-01-05"
            yr_m = int(str(ev_dt_m)[:4]) if str(ev_dt_m)[:4].isdigit() else (2025 + int(t_row["season"] or 1))
            cat_m = "bcx_champ" if t_row["tier"] == "bcx" else "midseason_champ"
            record_hall_of_fame_milestone(
                conn,
                t_row["career_id"],
                year=yr_m,
                event_date=ev_dt_m,
                category=cat_m,
                title=f"Campeão {t_row['name']}: {champion_name} ({t_row['mode'].upper()})",
                subtitle=f"Premiação total USD {round(float(t_row['prize_pool'] or 0)):,} • Palco Presencial ({t_row['tier'].upper()}).",
                player_id=champ_pid_hof,
                player_name=champion_name,
                region=t_row["region"],
                dedup_key=f"major_{t_row['id']}",
                now=now,
            )
    if duo_updates:
        conn.executemany(
            "UPDATE duos SET circuit_points = circuit_points + ?, pr_recent = pr_recent + ? WHERE id = ?",
            duo_updates,
        )
    if trio_updates:
        conn.executemany(
            "UPDATE trios SET circuit_points = circuit_points + ?, pr_recent = pr_recent + ? WHERE id = ?",
            trio_updates,
        )

    # Immediately refresh world PR scores so next tournament seeds reflect this result!
    recalculate_world_pr(conn, t_row["career_id"])

    ev_dt = t_row["event_date"] or career["career_date"]
    # Trigger Official Camp Duo post-tournament interaction (celebrate title, happy Top 8, or angry if avg OVR >= 90!)
    if t_row["mode"] == "2v2" and user_2v2_camp_placement is not None:
        from app.engine.duo_interactions import trigger_post_camp_duo_interaction
        trigger_post_camp_duo_interaction(
            conn, t_row["career_id"], t_row["name"], user_2v2_camp_placement, ev_dt
        )
    if user_org and org_prize_cut_earned > 0:
        conn.execute(
            "UPDATE careers SET cash = ROUND(cash + ?, 2), updated_at = ? WHERE id = ?",
            (org_prize_cut_earned, now, t_row["career_id"]),
        )
        conn.execute(
            """
            INSERT INTO org_finance_logs (
                career_id, organization_id, season, week, event_date,
                prize_cut_revenue, net_cashflow, note, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                t_row["career_id"], user_org["id"], t_row["season"], t_row["week"], ev_dt,
                round(org_prize_cut_earned, 2), round(org_prize_cut_earned, 2),
                f"Corte de Premiações do elenco em {t_row['name']} ({t_row['mode'].upper()})",
                now,
            ),
        )

    # Record per-player ORG Camp placements, ROI cuts, Camp Top goals & Duo Trial evaluations!
    if user_org:
        from app.engine.org_manager import record_org_camp_results_from_tournament
        record_org_camp_results_from_tournament(conn, t_row, entries, entry_map, org_roster_cuts, now)

    # Award Official Brawlhalla Circuit Titles (Seasonals, Midseason LAN, BCX ONLY!)
    from app.engine.profiles import award_official_titles_for_tournament
    award_official_titles_for_tournament(conn, t_row, entries, entry_map, ev_dt, now)

    # Proactive post-tournament message from Zattana / unlocked secret character!
    user_camp_pl = None
    uid_chk = int(career["user_player_id"])
    for er in entries:
        pl_val = er["final_placement"]
        if not pl_val:
            continue
        if er["player_id"] == uid_chk:
            user_camp_pl = int(pl_val)
            break
        if er["duo_id"]:
            d_chk = conn.execute("SELECT player1_id, player2_id FROM duos WHERE id = ?", (er["duo_id"],)).fetchone()
            if d_chk and uid_chk in (d_chk["player1_id"], d_chk["player2_id"]):
                user_camp_pl = int(pl_val)
                break
        if "trio_id" in er.keys() and er["trio_id"]:
            t_chk = conn.execute("SELECT player1_id, player2_id, player3_id FROM trios WHERE id = ?", (er["trio_id"],)).fetchone()
            if t_chk and uid_chk in (t_chk["player1_id"], t_chk["player2_id"], t_chk["player3_id"]):
                user_camp_pl = int(pl_val)
                break
    if user_camp_pl is not None:
        from app.engine.relationships import maybe_trigger_proactive_messages
        maybe_trigger_proactive_messages(
            conn,
            t_row["career_id"],
            ev_dt,
            event_context={
                "type": "tournament",
                "tournament_name": t_row["name"],
                "placement": user_camp_pl,
            },
        )
        if user_camp_pl <= 4:
            from app.engine.press_conference import maybe_create_press_conference
            maybe_create_press_conference(
                conn=conn,
                career_id=t_row["career_id"],
                tournament_id=t_row["id"],
                tournament_name=t_row["name"],
                tier=t_row["tier"],
                placement=user_camp_pl,
                event_date=ev_dt or "2026-01-05",
                trigger_kind="title" if user_camp_pl == 1 else "top4",
                now=now,
            )

    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'TOURNAMENT', ?)
        """,
        (
            t_row["career_id"],
            t_row["season"],
            t_row["week"],
            ev_dt,
            f"{champion_name} vence o {t_row['name']} ({t_row['mode'].upper()} • {t_row['bracket_size']} chaves)!",
            f"Premiação de USD {t_row['prize_pool']:,.0f} e {t_row['points_pool']} Circuit Points distribuídos.",
            now,
        ),
    )


def simulate_series_remaining(
    conn: sqlite3.Connection,
    series_id: int,
    user_energy: int = 85,
    rng: Optional[random.Random] = None,
) -> dict:
    from app.engine.crew_battle import is_crew_battle_series, simulate_crew_bout
    rng = rng or random.Random()
    last_result = {}
    while True:
        s = conn.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
        if not s or s["status"] not in ("ready", "in_progress"):
            break
        gnum = s["score1"] + s["score2"] + 1
        sim = (
            simulate_crew_bout(conn, s, user_energy=user_energy, rng=rng)
            if is_crew_battle_series(conn, s)
            else simulate_single_game(conn, s, gnum, user_energy=user_energy, rng=rng)
        )
        last_result = record_game_and_advance(
            conn=conn,
            series_id=series_id,
            winner_side=sim.winner_side,
            map_name=sim.map_name,
            stocks_remaining=sim.stocks_remaining,
            duration_seconds=sim.duration_seconds,
            p1_a_legend=sim.p1_a_legend,
            p1_b_legend=sim.p1_b_legend,
            p1_c_legend=sim.p1_c_legend,
            p2_a_legend=sim.p2_a_legend,
            p2_b_legend=sim.p2_b_legend,
            p2_c_legend=sim.p2_c_legend,
            user_damage_dealt=sim.user_damage_dealt,
            user_damage_taken=sim.user_damage_taken,
            user_kos=sim.user_kos,
            user_falls=sim.user_falls,
            user_suicides=sim.user_suicides,
            opp_damage_dealt=sim.opp_damage_dealt,
            player_stats=sim.player_stats,
            source="simulated",
        )
        if last_result.get("series_completed"):
            break
    return last_result


def auto_simulate_cpu_series(
    conn: sqlite3.Connection,
    tournament_id: int,
    mode: str = "sync_to_user",
) -> int:
    """
    Ultra-fast IN-MEMORY Synchronous Phase-by-Phase CPU-vs-CPU tournament simulator!
    Modes:
      - 'sync_to_user' (default): Advances CPU matches ONLY synchronously with the user's current phase!
          * If user is NOT enrolled (declined invite / CPU-only tournament): simulates to completion.
          * If user is alive at phase P_u: simulates ONLY CPU matches in phases < P_u so the user's
            round opens while current-phase peers & future rounds remain live/TBD (no async spoiling!).
          * If user was just eliminated in phase P_elim: finishes remaining matches of P_elim and pauses
            so the user can watch the rest of the bracket unfold phase-by-phase or simulate to end!
      - 'one_phase': Simulates ONLY the single earliest active CPU phase (for step-by-step spectating).
      - 'all': Simulates all remaining non-user phases to completion (used by 'Simular Até o Final' & next-day cleanup).
    """
    t_row = conn.execute("SELECT * FROM tournaments WHERE id = ?", (tournament_id,)).fetchone()
    if not t_row or t_row["status"] == "completed":
        return 0

    entry_map = _entry_players_map(conn, tournament_id)
    user_enrolled = any(has_u for (_, _, _, has_u) in entry_map.values())
    effective_mode = "all" if (not user_enrolled and mode == "sync_to_user") else mode

    series_rows = conn.execute(
        "SELECT * FROM series WHERE tournament_id = ? ORDER BY id ASC", (tournament_id,)
    ).fetchall()

    # Load participating players' overall/form once into RAM
    all_pids: set[int] = set()
    for pa, pb, pc, _ in entry_map.values():
        if pa:
            all_pids.add(pa)
        if pb:
            all_pids.add(pb)
        if pc:
            all_pids.add(pc)

    power_by_entry: dict[int, float] = {}
    is_lan_cpu = t_row["tier"] in ("lan", "bcx")
    if all_pids:
        p_rows = conn.execute(
            f"SELECT id, overall, form, teamplay, career_phase, COALESCE(lan_factor, 75) AS lan_factor FROM players WHERE id IN ({','.join('?' * len(all_pids))})",
            list(all_pids),
        ).fetchall()
        p_map = {r["id"]: r for r in p_rows}

        def _extra_mod(row: sqlite3.Row) -> float:
            ph = str(row["career_phase"] or "normal")
            m = (1.8 if ph == "prime" else (-1.6 if ph == "slump" else 0.0))
            if is_lan_cpu:
                m += (int(row["lan_factor"] or 75) - 75) * 0.13
            return m

        for eid, (pa, pb, pc, _) in entry_map.items():
            if pa and pb and pc and pa in p_map and pb in p_map and pc in p_map:
                a, b, c = p_map[pa], p_map[pb], p_map[pc]
                power_by_entry[eid] = (
                    (a["overall"] + b["overall"] + c["overall"]) * (0.84 / 3.0)
                    + (a["teamplay"] + b["teamplay"] + c["teamplay"]) * (0.16 / 3.0)
                    + ((a["form"] + b["form"] + c["form"]) / 3.0 - 75.0) * 0.07
                    + (_extra_mod(a) + _extra_mod(b) + _extra_mod(c)) / 3.0
                )
            elif pa and pb and pa in p_map and pb in p_map:
                a, b = p_map[pa], p_map[pb]
                power_by_entry[eid] = (
                    (a["overall"] + b["overall"]) * 0.42
                    + (a["teamplay"] + b["teamplay"]) * 0.08
                    + ((a["form"] + b["form"]) / 2 - 75) * 0.07
                    + (_extra_mod(a) + _extra_mod(b)) / 2.0
                )
            elif pa and pa in p_map:
                a = p_map[pa]
                power_by_entry[eid] = a["overall"] + (a["form"] - 75) * 0.08 + _extra_mod(a)
            else:
                power_by_entry[eid] = 68.0

    # Mutable in-memory graph of all series with precomputed synchronous phase
    fmt = t_row["format"]
    bsize = t_row["bracket_size"] or 16
    s_map: dict[int, dict] = {}
    phase_by_sid: dict[int, int] = {}
    for r in series_rows:
        sd = dict(r)
        s_map[r["id"]] = sd
        phase_by_sid[r["id"]] = compute_series_phase(fmt, bsize, sd["bracket_section"], sd["round_num"])

    dirty_series: set[int] = set()
    placements_to_set: dict[int, int] = {}
    rng = random.Random()
    now = datetime.now().isoformat(timespec="seconds")
    simulated_count = 0
    finished_champ: Optional[tuple[int, int]] = None

    def assign_mem(target_id: int, slot: int, eid: int) -> None:
        st = s_map[target_id]
        pa, pb, pc, has_u = entry_map.get(eid, (None, None, None, False))
        if slot == 1:
            st["entry1_id"], st["p1_a_id"], st["p1_b_id"], st["p1_c_id"] = eid, pa, pb, pc
        else:
            st["entry2_id"], st["p2_a_id"], st["p2_b_id"], st["p2_c_id"] = eid, pa, pb, pc
        if has_u:
            st["involves_user"] = 1
        if st["entry1_id"] and st["entry2_id"] and st["status"] == "pending":
            st["status"] = "ready"
        dirty_series.add(target_id)

    bcx_cap = bcx_day_phase_limit(t_row)

    def current_phase_cap() -> Optional[int]:
        """Returns the maximum CPU phase allowed to run right now (inclusive), or None for unrestricted."""
        base_cap: Optional[int]
        if effective_mode == "all":
            base_cap = None
        else:
            # Check user's open (ready / in_progress / pending) matches
            user_open_phases = [
                phase_by_sid[st["id"]]
                for st in s_map.values()
                if st["involves_user"] and st["status"] in ("ready", "in_progress", "pending")
            ]
            if effective_mode == "one_phase":
                ready_cpu_phases = [
                    phase_by_sid[st["id"]]
                    for st in s_map.values()
                    if st["status"] in ("ready", "in_progress") and not st["involves_user"]
                ]
                if not ready_cpu_phases:
                    return -1
                earliest = min(ready_cpu_phases)
                if user_open_phases and min(user_open_phases) <= earliest:
                    return -1  # User must play their active match before advancing!
                base_cap = earliest
            elif user_open_phases:
                # Simulate ONLY phases strictly earlier than user's current phase (< user_phase)
                base_cap = min(user_open_phases) - 1
            else:
                # User has no open matches -> user was eliminated (or already won).
                # Finish ONLY the remaining CPU matches of the phase where the user last played, then pause!
                user_done_phases = [
                    phase_by_sid[st["id"]]
                    for st in s_map.values()
                    if st["involves_user"] and st["status"] == "completed"
                ]
                base_cap = max(user_done_phases) if user_done_phases else None

        if bcx_cap is not None:
            return bcx_cap if base_cap is None else min(base_cap, bcx_cap)
        return base_cap

    one_phase_target: Optional[int] = current_phase_cap() if effective_mode == "one_phase" else None

    while True:
        cap = one_phase_target if effective_mode == "one_phase" else current_phase_cap()
        if cap is not None and cap < 1:
            break

        ready_cpu = [
            st
            for st in s_map.values()
            if st["status"] in ("ready", "in_progress")
            and not st["involves_user"]
            and (cap is None or phase_by_sid[st["id"]] <= cap)
        ]
        if not ready_cpu:
            break

        # Always execute strictly in synchronous phase order (earliest phase first)
        earliest_phase = min(phase_by_sid[st["id"]] for st in ready_cpu)
        batch = [st for st in ready_cpu if phase_by_sid[st["id"]] == earliest_phase]

        for st in batch:
            e1, e2 = st["entry1_id"], st["entry2_id"]
            p1 = power_by_entry.get(e1, 68.0)
            p2 = power_by_entry.get(e2, 68.0)
            prob1 = 1.0 / (1.0 + math.exp(-(p1 - p2) / 6.8))
            needed = st["best_of"] // 2 + 1
            sc1, sc2 = st["score1"], st["score2"]
            while sc1 < needed and sc2 < needed:
                if rng.random() < prob1:
                    sc1 += 1
                else:
                    sc2 += 1
            win_side = 1 if sc1 >= needed else 2
            st["score1"], st["score2"], st["winner_side"], st["status"], st["completed_at"] = (
                sc1, sc2, win_side, "completed", now
            )
            dirty_series.add(st["id"])
            simulated_count += 1

            win_e = e1 if win_side == 1 else e2
            lose_e = e2 if win_side == 1 else e1
            sec = st["bracket_section"]

            if sec == "grand_final":
                if fmt == "double_elimination" and win_side == 2 and st["next_loser_series_id"]:
                    gfr_id = st["next_loser_series_id"]
                    assign_mem(gfr_id, 1, e1)
                    assign_mem(gfr_id, 2, e2)
                else:
                    if st["next_loser_series_id"] and st["next_loser_series_id"] in s_map:
                        s_map[st["next_loser_series_id"]]["status"] = "skipped"
                        dirty_series.add(st["next_loser_series_id"])
                    finished_champ = (win_e, lose_e)
            elif sec == "grand_final_reset":
                finished_champ = (win_e, lose_e)
            else:
                if st["next_winner_series_id"] and st["next_winner_slot"]:
                    assign_mem(st["next_winner_series_id"], st["next_winner_slot"], win_e)
                if st["next_loser_series_id"] and st["next_loser_slot"]:
                    assign_mem(st["next_loser_series_id"], st["next_loser_slot"], lose_e)
                else:
                    placements_to_set[lose_e] = _elimination_placement_general(bsize, fmt, sec, st["round_num"])

        if effective_mode == "one_phase":
            break

    # Bulk-flush all modified series and placements in TWO executemany calls!
    if dirty_series:
        conn.executemany(
            """
            UPDATE series
            SET entry1_id = ?, entry2_id = ?, p1_a_id = ?, p1_b_id = ?, p1_c_id = ?, p2_a_id = ?, p2_b_id = ?, p2_c_id = ?,
                score1 = ?, score2 = ?, winner_side = ?, status = ?, involves_user = ?, completed_at = ?
            WHERE id = ?
            """,
            [
                (
                    s_map[sid]["entry1_id"], s_map[sid]["entry2_id"],
                    s_map[sid]["p1_a_id"], s_map[sid]["p1_b_id"], s_map[sid].get("p1_c_id"),
                    s_map[sid]["p2_a_id"], s_map[sid]["p2_b_id"], s_map[sid].get("p2_c_id"),
                    s_map[sid]["score1"], s_map[sid]["score2"],
                    s_map[sid]["winner_side"], s_map[sid]["status"],
                    s_map[sid]["involves_user"], s_map[sid]["completed_at"],
                    sid,
                )
                for sid in dirty_series
            ],
        )

    if placements_to_set:
        conn.executemany(
            "UPDATE tournament_entries SET final_placement = ? WHERE id = ? AND final_placement IS NULL",
            [(pl, eid) for eid, pl in placements_to_set.items()],
        )

    if finished_champ:
        _finalize_tournament(conn, t_row, finished_champ[0], finished_champ[1], entry_map)

    return simulated_count
