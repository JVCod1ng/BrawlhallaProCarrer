"""
3v3 Crew Battle — Survival Mode Engine (3x 1v1 Gauntlet / King-of-the-Hill Relay).

Rules (authentic Brawlhalla Crew Battle):
  - Each side fields 3 fighters (Order: Starter -> Mid -> Anchor), each starting with 3 stocks (9 stocks total per crew).
  - Bouts are played 1v1 in sequence!
  - The winner of a bout STAYS IN THE ARENA carrying their exact remaining stocks (1, 2, or 3) into the next 1v1!
  - The loser is eliminated (0 stocks) and the next fighter in their crew enters fresh with 3 stocks.
  - First crew to eliminate all 3 opposing fighters (9 stocks total -> score 3) wins the Crew Battle!
"""

from __future__ import annotations

import json
import math
import random
import sqlite3
from typing import Optional

from app.data.maps import TOURNAMENT_MAPS_1V1
from app.data.skins import resolve_player_portrait
from app.engine.ranks import format_tagged_name
from app.engine.simulator import SimulatedGameResult, _player_power_1v1


def is_crew_battle_series(conn: sqlite3.Connection, series_row: sqlite3.Row) -> bool:
    if not series_row or series_row["mode"] != "3v3":
        return False
    tid = series_row["tournament_id"]
    if not tid:
        return False
    t = conn.execute("SELECT game_mode_variant FROM tournaments WHERE id = ?", (tid,)).fetchone()
    return bool(t and t["game_mode_variant"] == "crew_battle")


def _build_fighter_slot(conn: sqlite3.Connection, pid: Optional[int], slot_idx: int) -> Optional[dict]:
    if not pid:
        return None
    r = conn.execute(
        """
        SELECT p.id, p.name, p.is_user, p.region, p.overall, p.main_legend, p.equipped_skin_id,
               o.name AS org_name, o.tag AS org_tag
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.id = ?
        """,
        (pid,),
    ).fetchone()
    if not r:
        return None
    return {
        "player_id": int(r["id"]),
        "name": r["name"],
        "tagged_name": format_tagged_name(r["name"], r["org_name"], r["org_tag"]),
        "is_user": bool(r["is_user"]),
        "region": r["region"],
        "overall": int(r["overall"]),
        "legend": r["main_legend"],
        "portrait": resolve_player_portrait(r["main_legend"], r["equipped_skin_id"]),
        "stocks": 3,
        "max_stocks": 3,
        "eliminated": False,
        "kos_earned": 0,
        "bouts_won": 0,
        "slot": slot_idx,
    }


def get_or_init_crew_state(conn: sqlite3.Connection, series_row: sqlite3.Row) -> Optional[dict]:
    """Loads existing `crew_state_json` or builds a fresh 3v3 Survival Crew Battle state."""
    if not is_crew_battle_series(conn, series_row):
        return None
    keys = series_row.keys() if hasattr(series_row, "keys") else []
    raw = series_row["crew_state_json"] if "crew_state_json" in keys else None
    if raw:
        try:
            st = json.loads(raw)
            if isinstance(st, dict) and st.get("side1") and st.get("side2"):
                return st
        except Exception:
            pass

    p1_ids = [
        series_row["p1_a_id"],
        series_row["p1_b_id"],
        series_row["p1_c_id"] if "p1_c_id" in keys else None,
    ]
    p2_ids = [
        series_row["p2_a_id"],
        series_row["p2_b_id"],
        series_row["p2_c_id"] if "p2_c_id" in keys else None,
    ]
    s1 = [slot for i, pid in enumerate(p1_ids, start=1) if (slot := _build_fighter_slot(conn, pid, i))]
    s2 = [slot for i, pid in enumerate(p2_ids, start=1) if (slot := _build_fighter_slot(conn, pid, i))]
    if not s1 or not s2:
        return None

    state = {
        "mode": "survival_crew_battle",
        "side1": s1,
        "side2": s2,
        "active_idx1": 0,
        "active_idx2": 0,
        "stocks_total_1": sum(f["stocks"] for f in s1),
        "stocks_total_2": sum(f["stocks"] for f in s2),
        "bout_number": 1,
        "can_reorder": True,
        "bouts_log": [],
    }
    conn.execute(
        "UPDATE series SET crew_state_json = ? WHERE id = ?",
        (json.dumps(state, ensure_ascii=False), series_row["id"]),
    )
    return state


def reorder_crew_lineup(
    conn: sqlite3.Connection,
    series_id: int,
    side: int,
    ordered_player_ids: list[int],
) -> dict:
    """Allows the user to choose Starter / Mid / Anchor order before Bout #1 starts."""
    s = conn.execute("SELECT * FROM series WHERE id = ?", (series_id,)).fetchone()
    if not s:
        raise ValueError("Série não encontrada.")
    state = get_or_init_crew_state(conn, s)
    if not state:
        raise ValueError("Esta série não é um Crew Battle de Sobrevivência.")
    if not state.get("can_reorder", False) or len(state.get("bouts_log") or []) > 0:
        raise ValueError("A ordem da equipe só pode ser alterada antes do 1º duelo começar!")

    key = "side1" if side == 1 else "side2"
    curr = state[key]
    by_id = {int(f["player_id"]): f for f in curr}
    if len(ordered_player_ids) != len(curr) or set(int(x) for x in ordered_player_ids) != set(by_id.keys()):
        raise ValueError("Ordem inválida de jogadores para a equipe.")

    new_list = []
    for idx, pid in enumerate(ordered_player_ids, start=1):
        slot = dict(by_id[int(pid)])
        slot["slot"] = idx
        new_list.append(slot)
    state[key] = new_list
    conn.execute(
        "UPDATE series SET crew_state_json = ? WHERE id = ?",
        (json.dumps(state, ensure_ascii=False), series_id),
    )
    return state


def simulate_crew_bout(
    conn: sqlite3.Connection,
    series_row: sqlite3.Row,
    user_energy: int = 85,
    rng: Optional[random.Random] = None,
) -> SimulatedGameResult:
    """
    Simulates ONE 1v1 Survival Bout between the currently active fighters on Side 1 and Side 2,
    respecting exact carried-over stocks (1..3 vs 1..3) stock-by-stock!
    """
    rng = rng or random.Random()
    state = get_or_init_crew_state(conn, series_row)
    if not state:
        raise ValueError("Estado de Crew Battle indisponível para esta série.")

    i1 = min(int(state["active_idx1"]), len(state["side1"]) - 1)
    i2 = min(int(state["active_idx2"]), len(state["side2"]) - 1)
    f1 = state["side1"][i1]
    f2 = state["side2"][i2]

    p1 = conn.execute("SELECT * FROM players WHERE id = ?", (f1["player_id"],)).fetchone()
    p2 = conn.execute("SELECT * FROM players WHERE id = ?", (f2["player_id"],)).fetchone()
    if not p1 or not p2:
        raise ValueError("Lutadores ativos do Crew Battle não encontrados.")

    is_lan = False
    if series_row["tournament_id"]:
        tr = conn.execute("SELECT tier FROM tournaments WHERE id = ?", (series_row["tournament_id"],)).fetchone()
        if tr and tr["tier"] in ("lan", "bcx"):
            is_lan = True

    is_clutch = (i1 == len(state["side1"]) - 1) or (i2 == len(state["side2"]) - 1)
    pwr1 = _player_power_1v1(p1, is_clutch_game=is_clutch, energy=user_energy if p1["is_user"] else 85, is_lan_stage=is_lan)
    pwr2 = _player_power_1v1(p2, is_clutch_game=is_clutch, energy=user_energy if p2["is_user"] else 85, is_lan_stage=is_lan)

    # Stock-by-stock survival combat carrying exact remaining stocks!
    s1 = max(1, min(3, int(f1["stocks"])))
    s2 = max(1, min(3, int(f2["stocks"])))
    start_s1, start_s2 = s1, s2

    involves_user = bool(series_row["involves_user"]) if "involves_user" in series_row.keys() else bool(p1["is_user"] or p2["is_user"])
    stock_scale = 5.6 if involves_user else 4.2
    p1_stock_win = 1.0 / (1.0 + math.exp(-(pwr1 - pwr2) / stock_scale))
    while s1 > 0 and s2 > 0:
        if rng.random() < p1_stock_win:
            s2 -= 1
        else:
            s1 -= 1

    winner_side = 1 if s1 > 0 else 2
    stocks_rem = s1 if winner_side == 1 else s2
    s1_kos = start_s2 - s2
    s2_kos = start_s1 - s1
    s1_falls = s2_kos
    s2_falls = s1_kos

    # Damage & duration proportional to stocks fought
    p1_dmg = round(s1_kos * rng.uniform(165.0, 235.0) + rng.uniform(35.0, 115.0), 1)
    p2_dmg = round(s2_kos * rng.uniform(165.0, 235.0) + rng.uniform(35.0, 115.0), 1)
    dur = max(45, round((s1_kos + s2_kos) * rng.uniform(28.0, 44.0)))
    map_name = rng.choice(TOURNAMENT_MAPS_1V1)

    p1_stat = {
        "player_id": int(p1["id"]),
        "name": p1["name"],
        "side": 1,
        "is_user": bool(p1["is_user"]),
        "legend": f1["legend"],
        "damage_dealt": round(p1_dmg),
        "damage_taken": round(p2_dmg),
        "kos": s1_kos,
        "falls": s1_falls,
    }
    p2_stat = {
        "player_id": int(p2["id"]),
        "name": p2["name"],
        "side": 2,
        "is_user": bool(p2["is_user"]),
        "legend": f2["legend"],
        "damage_dealt": round(p2_dmg),
        "damage_taken": round(p1_dmg),
        "kos": s2_kos,
        "falls": s2_falls,
    }

    user_is_1 = bool(p1["is_user"])
    user_is_2 = bool(p2["is_user"])
    u_dmg = p1_dmg if user_is_1 else (p2_dmg if user_is_2 else p1_dmg)
    u_tkn = p2_dmg if user_is_1 else (p1_dmg if user_is_2 else p2_dmg)
    u_kos = s1_kos if user_is_1 else (s2_kos if user_is_2 else s1_kos)
    u_falls = s1_falls if user_is_1 else (s2_falls if user_is_2 else s1_falls)
    o_dmg = p2_dmg if user_is_1 else (p1_dmg if user_is_2 else p2_dmg)

    return SimulatedGameResult(
        game_number=int(state.get("bout_number") or 1),
        map_name=map_name,
        winner_side=winner_side,
        stocks_remaining=stocks_rem,
        duration_seconds=dur,
        p1_a_legend=f1["legend"],
        p1_b_legend=None,
        p1_c_legend=None,
        p2_a_legend=f2["legend"],
        p2_b_legend=None,
        p2_c_legend=None,
        user_damage_dealt=u_dmg,
        user_damage_taken=u_tkn,
        user_kos=u_kos,
        user_falls=u_falls,
        user_suicides=0,
        opp_damage_dealt=o_dmg,
        player_stats=[p1_stat, p2_stat],
    )


def apply_crew_bout_update(
    conn: sqlite3.Connection,
    series_row: sqlite3.Row,
    winner_side: int,
    stocks_remaining: int,
    map_name: str,
) -> tuple[dict, int, int, bool, Optional[int]]:
    """
    Advances the 3v3 Survival Crew Battle state after ONE 1v1 bout completes.
    Returns `(updated_state, new_score1, new_score2, series_completed, series_winner)`.
    Score tracks opposing fighters eliminated (0..3); first crew to 3 wins!
    """
    state = get_or_init_crew_state(conn, series_row)
    if not state:
        raise ValueError("Estado de Crew Battle indisponível.")

    i1 = min(int(state["active_idx1"]), len(state["side1"]) - 1)
    i2 = min(int(state["active_idx2"]), len(state["side2"]) - 1)
    f1 = state["side1"][i1]
    f2 = state["side2"][i2]

    start_s1 = max(1, min(3, int(f1["stocks"])))
    start_s2 = max(1, min(3, int(f2["stocks"])))
    bout_num = int(state.get("bout_number") or 1)

    if winner_side == 1:
        kept_stocks = max(1, min(start_s1, int(stocks_remaining or 1)))
        f1["stocks"] = kept_stocks
        f1["bouts_won"] = int(f1.get("bouts_won", 0)) + 1
        f1["kos_earned"] = int(f1.get("kos_earned", 0)) + start_s2
        f2["stocks"] = 0
        f2["eliminated"] = True
        f2["kos_earned"] = int(f2.get("kos_earned", 0)) + max(0, start_s1 - kept_stocks)
        state["active_idx2"] = min(len(state["side2"]), i2 + 1)
        win_stocks_left = kept_stocks
    else:
        kept_stocks = max(1, min(start_s2, int(stocks_remaining or 1)))
        f2["stocks"] = kept_stocks
        f2["bouts_won"] = int(f2.get("bouts_won", 0)) + 1
        f2["kos_earned"] = int(f2.get("kos_earned", 0)) + start_s1
        f1["stocks"] = 0
        f1["eliminated"] = True
        f1["kos_earned"] = int(f1.get("kos_earned", 0)) + max(0, start_s2 - kept_stocks)
        state["active_idx1"] = min(len(state["side1"]), i1 + 1)
        win_stocks_left = kept_stocks

    state["stocks_total_1"] = sum(int(x["stocks"]) for x in state["side1"])
    state["stocks_total_2"] = sum(int(x["stocks"]) for x in state["side2"])
    state["can_reorder"] = False
    state["bout_number"] = bout_num + 1

    state["bouts_log"].append(
        {
            "bout": bout_num,
            "map_name": map_name,
            "p1_id": f1["player_id"],
            "p1_name": f1["tagged_name"],
            "p1_legend": f1["legend"],
            "p1_start_stocks": start_s1,
            "p2_id": f2["player_id"],
            "p2_name": f2["tagged_name"],
            "p2_legend": f2["legend"],
            "p2_start_stocks": start_s2,
            "winner_side": winner_side,
            "winner_name": f1["tagged_name"] if winner_side == 1 else f2["tagged_name"],
            "winner_stocks_left": win_stocks_left,
            "eliminated_name": f2["tagged_name"] if winner_side == 1 else f1["tagged_name"],
        }
    )

    new_s1 = sum(1 for x in state["side2"] if x["eliminated"])
    new_s2 = sum(1 for x in state["side1"] if x["eliminated"])
    series_completed = (new_s1 >= len(state["side2"])) or (new_s2 >= len(state["side1"]))
    series_winner = (1 if new_s1 >= len(state["side2"]) else 2) if series_completed else None

    conn.execute(
        "UPDATE series SET crew_state_json = ? WHERE id = ?",
        (json.dumps(state, ensure_ascii=False), series_row["id"]),
    )
    return state, new_s1, new_s2, series_completed, series_winner
