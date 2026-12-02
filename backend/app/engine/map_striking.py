"""
Competitive Brawlhalla Map Striking Engine (1-2-1 for Game 1, Ban-2/Pick-1 for Counterpicks).
EXCLUSIVELY for Tournament (Camp) series — NEVER active in Ranked 1v1!
"""

import json
import random
import sqlite3
from typing import Optional

POOL_1V1 = [
    "Small Brawlhalla",
    "Mammoth Fortress",
    "Demon Island",
    "Apocalypse",
    "Miami Dome",
]

POOL_2V2 = [
    "Small Brawlhalla",
    "Mammoth Fortress",
    "Blackguard Keep",
    "Miami Dome",
    "Demon Island",
]


def init_strike_state(mode: str, game_number: int, prev_user_won: Optional[bool]) -> dict:
    pool = list(POOL_2V2 if mode == "2v2" else POOL_1V1)
    if game_number <= 1 or prev_user_won is None:
        return {
            "game_number": game_number,
            "phase": "strike_1_2_1",
            "pool": pool,
            "banned": [],
            "picked_map": None,
            "turn": "user",
            "user_action": "strike",
            "strikes_remaining": 1,
            "log": ["Game 1 (1-2-1 Map Striking): Bane 1 mapa inicial."],
        }

    # Counterpick phase (Game 2..5):
    # Winner of previous game bans 2 maps; loser picks 1 of the remaining 3!
    if prev_user_won:
        return {
            "game_number": game_number,
            "phase": "counterpick",
            "pool": pool,
            "banned": [],
            "picked_map": None,
            "turn": "user",
            "user_action": "strike",
            "strikes_remaining": 2,
            "log": [f"Game {game_number} (Counterpick): Você venceu o game anterior — bana 2 mapas e o adversário escolherá o palco."],
        }
    else:
        rng = random.Random()
        ai_bans = rng.sample(pool, 2)
        return {
            "game_number": game_number,
            "phase": "counterpick",
            "pool": pool,
            "banned": ai_bans,
            "picked_map": None,
            "turn": "user",
            "user_action": "pick",
            "strikes_remaining": 1,
            "log": [
                f"Game {game_number} (Counterpick): Adversário baniu {', '.join(ai_bans)}. Escolha o mapa do counterpick!"
            ],
        }


def get_or_init_strike_state(
    conn: sqlite3.Connection, series_row: sqlite3.Row, user_side: int
) -> Optional[dict]:
    """Returns active Map Striking state for Tournament series, or None for Ranked."""
    if not series_row["tournament_id"] or series_row["status"] == "completed":
        return None

    next_game = series_row["score1"] + series_row["score2"] + 1
    raw = series_row["map_strike_json"]
    if raw:
        try:
            st = json.loads(raw)
            if st.get("game_number") == next_game:
                return st
        except json.JSONDecodeError:
            pass

    prev_user_won = None
    if next_game > 1:
        last_g = conn.execute(
            "SELECT winner_side FROM games WHERE series_id = ? ORDER BY game_number DESC LIMIT 1",
            (series_row["id"],),
        ).fetchone()
        if last_g and user_side in (1, 2):
            prev_user_won = last_g["winner_side"] == user_side

    st = init_strike_state(series_row["mode"], next_game, prev_user_won)
    conn.execute(
        "UPDATE series SET map_strike_json = ? WHERE id = ?",
        (json.dumps(st, ensure_ascii=False), series_row["id"]),
    )
    return st


def apply_map_strike_action(
    conn: sqlite3.Connection,
    series_row: sqlite3.Row,
    user_side: int,
    map_name: Optional[str] = None,
    auto_random: bool = False,
) -> dict:
    if not series_row["tournament_id"]:
        raise ValueError("Map Striking só está disponível em Campeonatos (Ranked 1v1 não usa Map Striking).")

    st = get_or_init_strike_state(conn, series_row, user_side)
    if not st:
        raise ValueError("Série já finalizada.")
    if st.get("picked_map"):
        return st

    rng = random.Random()
    remaining = [m for m in st["pool"] if m not in st["banned"]]

    if auto_random:
        chosen = rng.choice(remaining)
        st["banned"] = [m for m in st["pool"] if m != chosen]
        st["picked_map"] = chosen
        st["turn"] = "done"
        st["log"].append(f"Mapa sorteado automaticamente: {chosen}!")
        conn.execute(
            "UPDATE series SET map_strike_json = ? WHERE id = ?",
            (json.dumps(st, ensure_ascii=False), series_row["id"]),
        )
        return st

    if not map_name or map_name not in remaining:
        raise ValueError("Mapa inválido ou já banido.")

    if st["phase"] == "strike_1_2_1":
        if len(st["banned"]) == 0:
            # User's 1st strike -> AI immediately strikes 2 maps
            st["banned"].append(map_name)
            st["log"].append(f"Você baniu {map_name}.")
            rem_after = [m for m in st["pool"] if m not in st["banned"]]
            ai_bans = rng.sample(rem_after, min(2, len(rem_after) - 1))
            st["banned"].extend(ai_bans)
            st["log"].append(f"Adversário baniu {' e '.join(ai_bans)}.")
            st["strikes_remaining"] = 1
            st["log"].append("Sua vez: bana 1 dos 2 mapas finais.")
        else:
            # User's final strike -> last remaining map is locked!
            st["banned"].append(map_name)
            st["log"].append(f"Você baniu {map_name}.")
            left = [m for m in st["pool"] if m not in st["banned"]]
            st["picked_map"] = left[0]
            st["turn"] = "done"
            st["strikes_remaining"] = 0
            st["log"].append(f"Mapa oficial travado: {st['picked_map']}!")
    else:
        # Counterpick phase
        if st["user_action"] == "pick":
            st["picked_map"] = map_name
            st["turn"] = "done"
            st["strikes_remaining"] = 0
            st["log"].append(f"Você escolheu {map_name} como counterpick!")
        else:
            # User bans 2 maps, then AI picks 1 of the remaining 3
            st["banned"].append(map_name)
            st["log"].append(f"Você baniu {map_name}.")
            st["strikes_remaining"] = max(0, st["strikes_remaining"] - 1)
            if st["strikes_remaining"] == 0:
                left = [m for m in st["pool"] if m not in st["banned"]]
                ai_pick = rng.choice(left)
                st["picked_map"] = ai_pick
                st["turn"] = "done"
                st["log"].append(f"Adversário escolheu {ai_pick} como counterpick!")

    conn.execute(
        "UPDATE series SET map_strike_json = ? WHERE id = ?",
        (json.dumps(st, ensure_ascii=False), series_row["id"]),
    )
    return st
