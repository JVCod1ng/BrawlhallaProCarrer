"""Match & Series simulation engine (1v1 & 2v2) integrating Same-Org Synergy, 2v2 Weapon Meta/Comp Mastery & Legend XP Proficiency."""

from dataclasses import dataclass, field
import math
import random
import sqlite3
from typing import Optional

from app.data.maps import TOURNAMENT_MAPS_1V1, TOURNAMENT_MAPS_2V2
from app.engine.meta_2v2 import (
    comp_synergy_sim_modifier,
    get_legend_proficiency,
    get_or_init_comp_mastery,
    resolve_duo_2v2_legends,
)


@dataclass
class SimulatedGameResult:
    game_number: int
    map_name: str
    winner_side: int  # 1 or 2
    stocks_remaining: int  # 1, 2, or 3
    duration_seconds: int
    p1_a_legend: str
    p1_b_legend: Optional[str]
    p2_a_legend: str
    p2_b_legend: Optional[str]
    user_damage_dealt: float
    user_damage_taken: float
    user_kos: int
    user_falls: int
    user_suicides: int
    opp_damage_dealt: float
    player_stats: list[dict] = field(default_factory=list)


def _player_power_1v1(p: sqlite3.Row, is_clutch_game: bool, energy: int = 85, leg_bonus: float = 0.0) -> float:
    base = (
        p["overall"] * 0.45
        + p["neutral"] * 0.17
        + p["punish"] * 0.15
        + p["edgeguard"] * 0.13
        + p["mental"] * (0.16 if is_clutch_game else 0.10)
    )
    form_mod = (p["form"] - 75) * 0.09
    energy_mod = (energy - 70) * 0.06 if p["is_user"] else 0.0
    elo_anchor = (p["elo_1v1"] - 1700) * 0.004
    return base + form_mod + energy_mod + elo_anchor + leg_bonus


def _duo_power_2v2(
    pa: sqlite3.Row,
    pb: sqlite3.Row,
    chemistry: int,
    is_clutch_game: bool,
    user_energy: int = 85,
    comp_mod: float = 0.0,
    leg_bonus_avg: float = 0.0,
) -> float:
    def single(p: sqlite3.Row) -> float:
        e_mod = (user_energy - 70) * 0.05 if p["is_user"] else 0.0
        return (
            p["overall"] * 0.35
            + p["teamplay"] * 0.25
            + p["neutral"] * 0.15
            + p["punish"] * 0.15
            + p["mental"] * (0.15 if is_clutch_game else 0.10)
            + (p["form"] - 75) * 0.08
            + e_mod
        )

    chem_mod = (chemistry - 55) * 0.14
    same_org = bool(pa["organization_id"] and pa["organization_id"] == pb["organization_id"])
    org_synergy_bonus = 2.5 if same_org else 0.0
    return (single(pa) + single(pb)) / 2.0 + chem_mod + org_synergy_bonus + comp_mod + leg_bonus_avg


def _win_probability(power_1: float, power_2: float) -> float:
    diff = power_1 - power_2
    return 1.0 / (1.0 + math.exp(-diff / 7.2))


def _pick_legend(p: sqlite3.Row, trailing: bool, rng: random.Random) -> str:
    if trailing and p["secondary_legend"] and rng.random() < 0.32:
        return p["secondary_legend"]
    return p["main_legend"]


def simulate_single_game(
    conn: sqlite3.Connection,
    series_row: sqlite3.Row,
    game_number: int,
    user_energy: int = 85,
    rng: Optional[random.Random] = None,
) -> SimulatedGameResult:
    rng = rng or random.Random()
    mode = series_row["mode"]
    best_of = series_row["best_of"]
    needed = best_of // 2 + 1
    s1, s2 = series_row["score1"], series_row["score2"]
    is_clutch = (s1 == needed - 1) or (s2 == needed - 1)

    def load_player(pid: Optional[int]) -> Optional[sqlite3.Row]:
        if not pid:
            return None
        return conn.execute("SELECT * FROM players WHERE id = ?", (pid,)).fetchone()

    p1a = load_player(series_row["p1_a_id"])
    p1b = load_player(series_row["p1_b_id"])
    p2a = load_player(series_row["p2_a_id"])
    p2b = load_player(series_row["p2_b_id"])

    p1a_leg = _pick_legend(p1a, s1 < s2, rng) if p1a else "Bödvar"
    p1b_leg = _pick_legend(p1b, s1 < s2, rng) if p1b else None
    p2a_leg = _pick_legend(p2a, s2 < s1, rng) if p2a else "Orion"
    p2b_leg = _pick_legend(p2b, s2 < s1, rng) if p2b else None

    if mode == "2v2" and p1a and p1b and p2a and p2b:
        def load_duo_info(pa: sqlite3.Row, pb: sqlite3.Row) -> tuple[int, str, str, float]:
            drow = conn.execute(
                """
                SELECT * FROM duos
                WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                ORDER BY is_active DESC LIMIT 1
                """,
                (series_row["career_id"], pa["id"], pb["id"], pb["id"], pa["id"]),
            ).fetchone()
            if not drow:
                return 55, pa["main_legend"], pb["main_legend"], 0.0
            l1, l2 = resolve_duo_2v2_legends(conn, drow)
            leg_a = l1 if drow["player1_id"] == pa["id"] else l2
            leg_b = l2 if drow["player1_id"] == pa["id"] else l1
            comp = get_or_init_comp_mastery(conn, series_row["career_id"], drow["id"], leg_a, leg_b)
            cmod = comp_synergy_sim_modifier(comp["meta_score"], comp["comp_synergy"])
            return int(drow["chemistry"] or 55), leg_a, leg_b, cmod

        chem1, p1a_leg, p1b_leg, cmod1 = load_duo_info(p1a, p1b)
        chem2, p2a_leg, p2b_leg, cmod2 = load_duo_info(p2a, p2b)

        b1 = get_legend_proficiency(conn, p1a["id"], p1a_leg)["proficiency_bonus"] if p1a["is_user"] else (
            get_legend_proficiency(conn, p1b["id"], p1b_leg)["proficiency_bonus"] if p1b["is_user"] else 0.0
        )
        b2 = get_legend_proficiency(conn, p2a["id"], p2a_leg)["proficiency_bonus"] if p2a["is_user"] else (
            get_legend_proficiency(conn, p2b["id"], p2b_leg)["proficiency_bonus"] if p2b["is_user"] else 0.0
        )

        pow1 = _duo_power_2v2(p1a, p1b, chem1, is_clutch, user_energy, comp_mod=cmod1, leg_bonus_avg=b1)
        pow2 = _duo_power_2v2(p2a, p2b, chem2, is_clutch, user_energy, comp_mod=cmod2, leg_bonus_avg=b2)
        maps = TOURNAMENT_MAPS_2V2
    else:
        b1 = get_legend_proficiency(conn, p1a["id"], p1a_leg)["proficiency_bonus"] if (p1a and p1a["is_user"]) else 0.0
        b2 = get_legend_proficiency(conn, p2a["id"], p2a_leg)["proficiency_bonus"] if (p2a and p2a["is_user"]) else 0.0
        pow1 = _player_power_1v1(p1a, is_clutch, user_energy, leg_bonus=b1) if p1a else 70.0
        pow2 = _player_power_1v1(p2a, is_clutch, user_energy, leg_bonus=b2) if p2a else 70.0
        maps = TOURNAMENT_MAPS_1V1

    prob1 = _win_probability(pow1, pow2)
    winner_side = 1 if rng.random() < prob1 else 2

    edge = abs(pow1 - pow2)
    r_stock = rng.random()
    if edge > 12 and r_stock < 0.25:
        stocks_left = 3
    elif r_stock < (0.42 if edge > 6 else 0.28):
        stocks_left = 2
    else:
        stocks_left = 1

    duration = rng.randint(120, 210) if stocks_left == 3 else (
        rng.randint(155, 250) if stocks_left == 2 else rng.randint(185, 310)
    )
    map_name = rng.choice(maps)

    user_side = 1 if ((p1a and p1a["is_user"]) or (p1b and p1b["is_user"])) else (
        2 if ((p2a and p2a["is_user"]) or (p2b and p2b["is_user"])) else 0
    )
    user_won = user_side == winner_side
    user_suicides = 1 if rng.random() < 0.07 else 0

    # Generate realistic, mathematically consistent per-player DMG Dealt / Taken & KOs!
    player_stats: list[dict] = []
    if mode == "2v2" and p1a and p1b and p2a and p2b:
        win_team_stocks_left = min(5, max(1, stocks_left + rng.randint(0, 2)))
        w_kos_total = 6
        l_kos_total = 6 - win_team_stocks_left

        def _split_kos(total: int, pa: sqlite3.Row, pb: sqlite3.Row) -> tuple[int, int]:
            w_a = max(1.0, (pa["overall"] + pa["punish"]) / 2.0 + rng.uniform(-6.0, 6.0))
            w_b = max(1.0, (pb["overall"] + pb["punish"]) / 2.0 + rng.uniform(-6.0, 6.0))
            ka = sum(1 for _ in range(total) if rng.random() < (w_a / (w_a + w_b)))
            return ka, total - ka

        def _split_falls(total: int) -> tuple[int, int]:
            fa = min(3, max(0, total - rng.randint(max(0, total - 3), min(3, total))))
            return fa, total - fa

        if winner_side == 1:
            s1a_k, s1b_k = _split_kos(w_kos_total, p1a, p1b)
            s2a_k, s2b_k = _split_kos(l_kos_total, p2a, p2b)
            s1a_f, s1b_f = _split_falls(l_kos_total)
            s2a_f, s2b_f = 3, 3
        else:
            s2a_k, s2b_k = _split_kos(w_kos_total, p2a, p2b)
            s1a_k, s1b_k = _split_kos(l_kos_total, p1a, p1b)
            s2a_f, s2b_f = _split_falls(l_kos_total)
            s1a_f, s1b_f = 3, 3

        s1a_dd = round(s1a_k * rng.uniform(142.0, 188.0) + rng.uniform(70.0, 155.0))
        s1b_dd = round(s1b_k * rng.uniform(142.0, 188.0) + rng.uniform(70.0, 155.0))
        s2a_dd = round(s2a_k * rng.uniform(142.0, 188.0) + rng.uniform(70.0, 155.0))
        s2b_dd = round(s2b_k * rng.uniform(142.0, 188.0) + rng.uniform(70.0, 155.0))

        # Exact side DMG conservation (Side 1 taken == Side 2 dealt, split by falls + slight variance!)
        s1_taken_tot = s2a_dd + s2b_dd
        s2_taken_tot = s1a_dd + s1b_dd
        r1 = max(0.25, min(0.75, (s1a_f + 1.0) / max(1.0, s1a_f + s1b_f + 2.0) + rng.uniform(-0.08, 0.08)))
        r2 = max(0.25, min(0.75, (s2a_f + 1.0) / max(1.0, s2a_f + s2b_f + 2.0) + rng.uniform(-0.08, 0.08)))
        s1a_dt = round(s1_taken_tot * r1)
        s1b_dt = s1_taken_tot - s1a_dt
        s2a_dt = round(s2_taken_tot * r2)
        s2b_dt = s2_taken_tot - s2a_dt

        player_stats = [
            {"player_id": p1a["id"], "name": p1a["name"], "side": 1, "is_user": bool(p1a["is_user"]), "legend": p1a_leg, "damage_dealt": s1a_dd, "damage_taken": s1a_dt, "kos": s1a_k, "falls": s1a_f},
            {"player_id": p1b["id"], "name": p1b["name"], "side": 1, "is_user": bool(p1b["is_user"]), "legend": p1b_leg, "damage_dealt": s1b_dd, "damage_taken": s1b_dt, "kos": s1b_k, "falls": s1b_f},
            {"player_id": p2a["id"], "name": p2a["name"], "side": 2, "is_user": bool(p2a["is_user"]), "legend": p2a_leg, "damage_dealt": s2a_dd, "damage_taken": s2a_dt, "kos": s2a_k, "falls": s2a_f},
            {"player_id": p2b["id"], "name": p2b["name"], "side": 2, "is_user": bool(p2b["is_user"]), "legend": p2b_leg, "damage_dealt": s2b_dd, "damage_taken": s2b_dt, "kos": s2b_k, "falls": s2b_f},
        ]
        u_st = next((x for x in player_stats if x["is_user"]), player_stats[0])
        user_kos = int(u_st["kos"])
        user_falls = int(u_st["falls"])
        user_dmg_dealt = float(u_st["damage_dealt"])
        user_dmg_taken = float(u_st["damage_taken"])
        opp_dmg_dealt = float(s2_taken_tot if user_side == 2 else s1_taken_tot)
    else:
        s1_k = 3 if winner_side == 1 else (3 - stocks_left)
        s2_k = (3 - stocks_left) if winner_side == 1 else 3
        s1_f = s2_k
        s2_f = s1_k
        s1_dd = round(s1_k * rng.uniform(148.0, 196.0) + rng.uniform(45.0, 128.0))
        s2_dd = round(s2_k * rng.uniform(148.0, 196.0) + rng.uniform(45.0, 128.0))
        # Ensure winner always dealt solid damage consistent with 3 KOs
        if winner_side == 1 and s1_dd < 440:
            s1_dd = rng.randint(455, 595)
        elif winner_side == 2 and s2_dd < 440:
            s2_dd = rng.randint(455, 595)

        if p1a:
            player_stats.append(
                {"player_id": p1a["id"], "name": p1a["name"], "side": 1, "is_user": bool(p1a["is_user"]), "legend": p1a_leg, "damage_dealt": s1_dd, "damage_taken": s2_dd, "kos": s1_k, "falls": s1_f}
            )
        if p2a:
            player_stats.append(
                {"player_id": p2a["id"], "name": p2a["name"], "side": 2, "is_user": bool(p2a["is_user"]), "legend": p2a_leg, "damage_dealt": s2_dd, "damage_taken": s1_dd, "kos": s2_k, "falls": s2_f}
            )
        if user_side == 2:
            user_kos, user_falls, user_dmg_dealt, user_dmg_taken, opp_dmg_dealt = s2_k, s2_f, float(s2_dd), float(s1_dd), float(s1_dd)
        else:
            user_kos, user_falls, user_dmg_dealt, user_dmg_taken, opp_dmg_dealt = s1_k, s1_f, float(s1_dd), float(s2_dd), float(s2_dd)

    return SimulatedGameResult(
        game_number=game_number,
        map_name=map_name,
        winner_side=winner_side,
        stocks_remaining=stocks_left,
        duration_seconds=duration,
        p1_a_legend=p1a_leg,
        p1_b_legend=p1b_leg,
        p2_a_legend=p2a_leg,
        p2_b_legend=p2b_leg,
        user_damage_dealt=user_dmg_dealt,
        user_damage_taken=user_dmg_taken,
        user_kos=user_kos,
        user_falls=user_falls,
        user_suicides=user_suicides,
        opp_damage_dealt=opp_dmg_dealt,
        player_stats=player_stats,
    )
