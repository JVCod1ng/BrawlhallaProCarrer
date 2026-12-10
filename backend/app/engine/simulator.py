"""Match & Series simulation engine (1v1, 2v2 & 3v3) integrating Same-Org Synergy, Weapon Meta/Comp Mastery & Legend XP Proficiency."""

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
    p1_c_legend: Optional[str] = None
    p2_c_legend: Optional[str] = None


def _phase_and_lan_modifier(p: sqlite3.Row, is_lan_stage: bool) -> float:
    p_keys = p.keys() if hasattr(p, "keys") else []
    phase = str(p["career_phase"] or "normal") if "career_phase" in p_keys else "normal"
    is_u = bool(p["is_user"])
    mod = 0.0
    if phase == "prime":
        mod += 1.8 if is_u else 2.0
    elif phase == "slump":
        mod -= 1.4 if is_u else 1.8
    if is_lan_stage:
        lf = int(p["lan_factor"] or 75) if "lan_factor" in p_keys else 75
        mod += (lf - 75) * 0.14
    return mod


def _player_power_1v1(
    p: sqlite3.Row,
    is_clutch_game: bool,
    energy: int = 85,
    leg_bonus: float = 0.0,
    is_lan_stage: bool = False,
) -> float:
    base = (
        p["overall"] * 0.45
        + p["neutral"] * 0.17
        + p["punish"] * 0.15
        + p["edgeguard"] * 0.13
        + p["mental"] * (0.16 if is_clutch_game else 0.10)
    )
    form_mod = (p["form"] - 75) * 0.09
    energy_mod = (energy - 70) * 0.06 if p["is_user"] else 0.0
    elo_anchor = (min(2950, int(p["elo_1v1"] or 1700)) - 1700) * 0.0032
    return base + form_mod + energy_mod + elo_anchor + leg_bonus + _phase_and_lan_modifier(p, is_lan_stage)


def _duo_power_2v2(
    pa: sqlite3.Row,
    pb: sqlite3.Row,
    chemistry: int,
    is_clutch_game: bool,
    user_energy: int = 85,
    comp_mod: float = 0.0,
    leg_bonus_avg: float = 0.0,
    is_lan_stage: bool = False,
) -> float:
    def single(p: sqlite3.Row) -> float:
        e_mod = (user_energy - 70) * 0.05 if p["is_user"] else 0.0
        p_keys = p.keys() if hasattr(p, "keys") else []
        ind_e = int(p["elo_2v2_individual"]) if ("elo_2v2_individual" in p_keys and p["elo_2v2_individual"]) else int(p["elo_1v1"] or 1700)
        elo_anchor = (min(2950, ind_e) - 1700) * 0.0032
        return (
            p["overall"] * 0.42
            + p["teamplay"] * 0.20
            + p["neutral"] * 0.14
            + p["punish"] * 0.13
            + p["mental"] * (0.15 if is_clutch_game else 0.10)
            + (p["form"] - 75) * 0.08
            + elo_anchor
            + e_mod
            + _phase_and_lan_modifier(p, is_lan_stage)
        )

    chem_mod = (chemistry - 62) * 0.055
    same_org = bool(pa["organization_id"] and pa["organization_id"] == pb["organization_id"])
    org_synergy_bonus = 1.0 if same_org else 0.0
    return (single(pa) + single(pb)) / 2.0 + chem_mod + org_synergy_bonus + comp_mod + (leg_bonus_avg * 0.65)


def _trio_power_3v3(
    players: list[sqlite3.Row],
    chemistry: int,
    is_clutch_game: bool,
    user_energy: int = 85,
    comp_mod: float = 0.0,
    leg_bonus_avg: float = 0.0,
    is_lan_stage: bool = False,
) -> float:
    def single(p: sqlite3.Row) -> float:
        e_mod = (user_energy - 70) * 0.05 if p["is_user"] else 0.0
        p_keys = p.keys() if hasattr(p, "keys") else []
        e3 = int(p["elo_3v3"]) if ("elo_3v3" in p_keys and p["elo_3v3"]) else int(p["elo_1v1"] or 1600)
        elo_anchor = (e3 - 1600) * 0.004
        return (
            p["overall"] * 0.40
            + p["teamplay"] * 0.22
            + p["neutral"] * 0.14
            + p["punish"] * 0.13
            + p["mental"] * (0.15 if is_clutch_game else 0.10)
            + (p["form"] - 75) * 0.08
            + elo_anchor
            + e_mod
            + _phase_and_lan_modifier(p, is_lan_stage)
        )

    chem_mod = (chemistry - 62) * 0.050
    orgs = [p["organization_id"] for p in players if p["organization_id"]]
    org_bonus = 0.0
    if len(orgs) == 3 and len(set(orgs)) == 1:
        org_bonus = 1.2
    elif len(orgs) >= 2 and len(set(orgs)) < len(orgs):
        org_bonus = 0.6
    return (sum(single(p) for p in players) / max(1, len(players))) + chem_mod + org_bonus + comp_mod + (leg_bonus_avg * 0.60)


def _win_probability(power_1: float, power_2: float, involves_user: bool = False) -> float:
    diff = power_1 - power_2
    # Brawlhalla is skill-punitive: NPC vs NPC brackets use a sharper logistic curve (3.6) so
    # higher-OVR pros reliably beat weaker opponents with far fewer unrealistic upsets ("zebras").
    scale = 5.2 if involves_user else 3.6
    return 1.0 / (1.0 + math.exp(-diff / scale))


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

    # Detect LAN / BCX presencial stage (activates `lan_factor`!)
    is_lan_stage = False
    if series_row["tournament_id"]:
        t_tier_row = conn.execute("SELECT tier FROM tournaments WHERE id = ?", (series_row["tournament_id"],)).fetchone()
        if t_tier_row and t_tier_row["tier"] in ("lan", "bcx"):
            is_lan_stage = True

    def load_player(pid: Optional[int]) -> Optional[sqlite3.Row]:
        if not pid:
            return None
        return conn.execute("SELECT * FROM players WHERE id = ?", (pid,)).fetchone()

    p1a = load_player(series_row["p1_a_id"])
    p1b = load_player(series_row["p1_b_id"])
    p1c = load_player(series_row["p1_c_id"]) if "p1_c_id" in series_row.keys() else None
    p2a = load_player(series_row["p2_a_id"])
    p2b = load_player(series_row["p2_b_id"])
    p2c = load_player(series_row["p2_c_id"]) if "p2_c_id" in series_row.keys() else None

    # Official Rivalry match raises Mental clutch pressure throughout the entire series!
    if series_row["involves_user"]:
        u_is_s1 = any(p and p["is_user"] for p in (p1a, p1b, p1c))
        opp_primary = p2a if u_is_s1 else p1a
        if opp_primary is not None:
            riv_hit = conn.execute(
                "SELECT 1 FROM rivalries WHERE career_id = ? AND opponent_id = ? AND is_official = 1 LIMIT 1",
                (series_row["career_id"], opp_primary["id"]),
            ).fetchone()
            if riv_hit:
                is_clutch = True

    p1a_leg = _pick_legend(p1a, s1 < s2, rng) if p1a else "Bödvar"
    p1b_leg = _pick_legend(p1b, s1 < s2, rng) if p1b else None
    p1c_leg = _pick_legend(p1c, s1 < s2, rng) if p1c else None
    p2a_leg = _pick_legend(p2a, s2 < s1, rng) if p2a else "Orion"
    p2b_leg = _pick_legend(p2b, s2 < s1, rng) if p2b else None
    p2c_leg = _pick_legend(p2c, s2 < s1, rng) if p2c else None

    if mode == "3v3" and p1a and p1b and p1c and p2a and p2b and p2c:
        from app.engine.trios import evaluate_trio_comp, resolve_trio_3v3_legends

        def load_trio_info(pa: sqlite3.Row, pb: sqlite3.Row, pc: sqlite3.Row) -> tuple[int, str, str, str, float]:
            trow = conn.execute(
                """
                SELECT * FROM trios
                WHERE career_id = ?
                  AND player1_id IN (?, ?, ?) AND player2_id IN (?, ?, ?) AND player3_id IN (?, ?, ?)
                ORDER BY is_active DESC, id DESC LIMIT 1
                """,
                (
                    series_row["career_id"],
                    pa["id"], pb["id"], pc["id"],
                    pa["id"], pb["id"], pc["id"],
                    pa["id"], pb["id"], pc["id"],
                ),
            ).fetchone()
            if not trow:
                comp = evaluate_trio_comp(conn, series_row["career_id"], pa["main_legend"], pb["main_legend"], pc["main_legend"])
                return 55, pa["main_legend"], pb["main_legend"], pc["main_legend"], comp_synergy_sim_modifier(comp["meta_score"], 55)
            l1, l2, l3 = resolve_trio_3v3_legends(conn, trow)
            lmap = {trow["player1_id"]: l1, trow["player2_id"]: l2, trow["player3_id"]: l3}
            la, lb, lc = lmap.get(pa["id"], pa["main_legend"]), lmap.get(pb["id"], pb["main_legend"]), lmap.get(pc["id"], pc["main_legend"])
            comp = evaluate_trio_comp(conn, series_row["career_id"], la, lb, lc)
            chem = int(trow["chemistry"] or 55)
            return chem, la, lb, lc, comp_synergy_sim_modifier(comp["meta_score"], chem)

        chem1, p1a_leg, p1b_leg, p1c_leg, cmod1 = load_trio_info(p1a, p1b, p1c)
        chem2, p2a_leg, p2b_leg, p2c_leg, cmod2 = load_trio_info(p2a, p2b, p2c)
        b1 = next(
            (get_legend_proficiency(conn, p["id"], lg)["proficiency_bonus"] for p, lg in ((p1a, p1a_leg), (p1b, p1b_leg), (p1c, p1c_leg)) if p["is_user"]),
            0.0,
        )
        b2 = next(
            (get_legend_proficiency(conn, p["id"], lg)["proficiency_bonus"] for p, lg in ((p2a, p2a_leg), (p2b, p2b_leg), (p2c, p2c_leg)) if p["is_user"]),
            0.0,
        )
        pow1 = _trio_power_3v3([p1a, p1b, p1c], chem1, is_clutch, user_energy, comp_mod=cmod1, leg_bonus_avg=b1, is_lan_stage=is_lan_stage)
        pow2 = _trio_power_3v3([p2a, p2b, p2c], chem2, is_clutch, user_energy, comp_mod=cmod2, leg_bonus_avg=b2, is_lan_stage=is_lan_stage)
        maps = TOURNAMENT_MAPS_2V2
    elif mode == "2v2" and p1a and p1b and p2a and p2b:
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

        pow1 = _duo_power_2v2(p1a, p1b, chem1, is_clutch, user_energy, comp_mod=cmod1, leg_bonus_avg=b1, is_lan_stage=is_lan_stage)
        pow2 = _duo_power_2v2(p2a, p2b, chem2, is_clutch, user_energy, comp_mod=cmod2, leg_bonus_avg=b2, is_lan_stage=is_lan_stage)
        maps = TOURNAMENT_MAPS_2V2
    else:
        b1 = get_legend_proficiency(conn, p1a["id"], p1a_leg)["proficiency_bonus"] if (p1a and p1a["is_user"]) else 0.0
        b2 = get_legend_proficiency(conn, p2a["id"], p2a_leg)["proficiency_bonus"] if (p2a and p2a["is_user"]) else 0.0
        pow1 = _player_power_1v1(p1a, is_clutch, user_energy, leg_bonus=b1, is_lan_stage=is_lan_stage) if p1a else 70.0
        pow2 = _player_power_1v1(p2a, is_clutch, user_energy, leg_bonus=b2, is_lan_stage=is_lan_stage) if p2a else 70.0
        maps = TOURNAMENT_MAPS_1V1

    prob1 = _win_probability(pow1, pow2, involves_user=bool(series_row["involves_user"]))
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

    user_side = (
        1
        if any(p and p["is_user"] for p in (p1a, p1b, p1c))
        else (2 if any(p and p["is_user"] for p in (p2a, p2b, p2c)) else 0)
    )
    user_won = user_side == winner_side
    user_suicides = 1 if rng.random() < 0.07 else 0

    # Generate realistic, mathematically consistent per-player DMG Dealt / Taken & KOs!
    player_stats: list[dict] = []
    if mode == "3v3" and p1a and p1b and p1c and p2a and p2b and p2c:
        win_team_stocks_left = min(8, max(1, stocks_left + rng.randint(0, 3)))
        w_kos_total = 9
        l_kos_total = 9 - win_team_stocks_left

        def _split_kos_3(total: int, trio_p: list[sqlite3.Row]) -> list[int]:
            weights = [max(1.0, (p["overall"] + p["punish"]) / 2.0 + rng.uniform(-6.0, 6.0)) for p in trio_p]
            tot_w = sum(weights)
            res = [0, 0, 0]
            for _ in range(total):
                r = rng.random() * tot_w
                acc = 0.0
                for idx, w in enumerate(weights):
                    acc += w
                    if r <= acc:
                        res[idx] += 1
                        break
            return res

        def _split_falls_3(total: int) -> list[int]:
            res = [0, 0, 0]
            rem = min(9, max(0, total))
            order = [0, 1, 2]
            rng.shuffle(order)
            while rem > 0:
                progressed = False
                for idx in order:
                    if rem > 0 and res[idx] < 3:
                        res[idx] += 1
                        rem -= 1
                        progressed = True
                if not progressed:
                    break
            return res

        s1_players = [p1a, p1b, p1c]
        s2_players = [p2a, p2b, p2c]
        s1_legs = [p1a_leg, p1b_leg, p1c_leg]
        s2_legs = [p2a_leg, p2b_leg, p2c_leg]
        if winner_side == 1:
            s1_ks = _split_kos_3(w_kos_total, s1_players)
            s2_ks = _split_kos_3(l_kos_total, s2_players)
            s1_fs = _split_falls_3(l_kos_total)
            s2_fs = [3, 3, 3]
        else:
            s2_ks = _split_kos_3(w_kos_total, s2_players)
            s1_ks = _split_kos_3(l_kos_total, s1_players)
            s2_fs = _split_falls_3(l_kos_total)
            s1_fs = [3, 3, 3]

        s1_dds = [round(k * rng.uniform(138.0, 184.0) + rng.uniform(75.0, 150.0)) for k in s1_ks]
        s2_dds = [round(k * rng.uniform(138.0, 184.0) + rng.uniform(75.0, 150.0)) for k in s2_ks]
        s1_taken_tot = sum(s2_dds)
        s2_taken_tot = sum(s1_dds)

        def _split_taken_3(tot: int, falls: list[int]) -> list[int]:
            ws = [max(0.5, f + 1.0 + rng.uniform(-0.2, 0.2)) for f in falls]
            sw = sum(ws)
            d0 = round(tot * ws[0] / sw)
            d1 = round(tot * ws[1] / sw)
            d2 = max(0, tot - d0 - d1)
            return [d0, d1, d2]

        s1_dts = _split_taken_3(s1_taken_tot, s1_fs)
        s2_dts = _split_taken_3(s2_taken_tot, s2_fs)

        for idx in range(3):
            player_stats.append(
                {
                    "player_id": s1_players[idx]["id"],
                    "name": s1_players[idx]["name"],
                    "side": 1,
                    "is_user": bool(s1_players[idx]["is_user"]),
                    "legend": s1_legs[idx],
                    "damage_dealt": s1_dds[idx],
                    "damage_taken": s1_dts[idx],
                    "kos": s1_ks[idx],
                    "falls": s1_fs[idx],
                }
            )
        for idx in range(3):
            player_stats.append(
                {
                    "player_id": s2_players[idx]["id"],
                    "name": s2_players[idx]["name"],
                    "side": 2,
                    "is_user": bool(s2_players[idx]["is_user"]),
                    "legend": s2_legs[idx],
                    "damage_dealt": s2_dds[idx],
                    "damage_taken": s2_dts[idx],
                    "kos": s2_ks[idx],
                    "falls": s2_fs[idx],
                }
            )
        u_st = next((x for x in player_stats if x["is_user"]), player_stats[0])
        user_kos = int(u_st["kos"])
        user_falls = int(u_st["falls"])
        user_dmg_dealt = float(u_st["damage_dealt"])
        user_dmg_taken = float(u_st["damage_taken"])
        opp_dmg_dealt = float(s2_taken_tot if user_side == 2 else s1_taken_tot)
    elif mode == "2v2" and p1a and p1b and p2a and p2b:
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
        p1_c_legend=p1c_leg,
        p2_a_legend=p2a_leg,
        p2_b_legend=p2b_leg,
        p2_c_legend=p2c_leg,
        user_damage_dealt=user_dmg_dealt,
        user_damage_taken=user_dmg_taken,
        user_kos=user_kos,
        user_falls=user_falls,
        user_suicides=user_suicides,
        opp_damage_dealt=opp_dmg_dealt,
        player_stats=player_stats,
    )
