"""ELO rating engine (1v1 & 2v2):
- Per-game Ranked wins/losses & MD10 counting (so Ranked MD3 2-0 = +2 wins, 2-1 = +2 wins / +1 loss!)
- 2x ELO gain on a 2-0 sweep in Ranked MD3
- MD10 Duo Placement calibration & Same-Org Synergy
"""

from datetime import datetime
import json
import sqlite3
from typing import Optional


def expected_score(rating_a: float, rating_b: float) -> float:
    return 1.0 / (1.0 + 10.0 ** ((rating_b - rating_a) / 400.0))


def gradual_base_gain_loss(elo: float) -> tuple[float, float]:
    if elo < 1400:
        return 34.0, 10.0
    if elo < 1680:
        return 30.0, 14.0
    if elo < 2000:
        return 26.0, 18.0
    if elo < 2300:
        return 24.0, 22.0
    if elo < 2550:
        return 20.0, 26.0
    if elo < 2750:
        return 15.0, 30.0
    if elo < 2900:
        return 10.0, 35.0
    if elo < 3000:
        return 6.0, 40.0
    return 3.0, 46.0


def compute_elo_delta(
    rating_winner: float,
    rating_loser: float,
    k_factor: float = 28.0,
    dominance_bonus: float = 1.0,
) -> tuple[int, int]:
    exp_w = expected_score(rating_winner, rating_loser)
    base_gain, _ = gradual_base_gain_loss(rating_winner)
    _, base_loss = gradual_base_gain_loss(rating_loser)
    tier_scale = k_factor / 26.0

    # Authentic Brawlhalla high-ELO dampening:
    # No free +3 win floor above 2500 — beating lower-ELO rivals yields +1..+2 while losses hurt brutally!
    min_gain = 3 if rating_winner < 2200 else (2 if rating_winner < 2500 else 1)
    min_loss = 3 if rating_loser < 2200 else (5 if rating_loser < 2600 else 8)

    raw_gain = round(base_gain * tier_scale * (1.0 - exp_w) * dominance_bonus)
    raw_loss = round(base_loss * tier_scale * (1.0 - exp_w) * dominance_bonus)

    diff = rating_winner - rating_loser
    if rating_winner >= 3000 and diff >= -20:
        raw_gain = min(raw_gain, 1)
    elif rating_winner >= 2920 and diff >= 60:
        raw_gain = min(raw_gain, 1)
    elif rating_winner >= 2850 and diff >= 140:
        raw_gain = min(raw_gain, 2)

    gain = max(min_gain, min(48, raw_gain))
    loss = -max(min_loss, min(46, raw_loss))
    return gain, loss


def k_factor_for_tier(tier: Optional[str]) -> float:
    return {
        "ranked": 24.0,
        "community": 28.0,
        "special": 26.0,
        "org_cup": 32.0,
        "open": 28.0,
        "regional": 32.0,
        "seasonal": 36.0,
        "lan": 40.0,
        "bcx": 44.0,
    }.get(tier or "ranked", 26.0)


def apply_series_elo(
    conn: sqlite3.Connection,
    career_id: int,
    series_id: int,
    mode: str,
    winner_side: int,
    p1_ids: list[int],
    p2_ids: list[int],
    score1: int,
    score2: int,
    tier: Optional[str],
    season: int,
    week: int,
    best_of: int = 1,
) -> dict:
    """
    Applies ELO & Win/Loss changes for a completed 1v1 or 2v2 series:
      - Ranked (tier == 'ranked'): records EVERY individual game won/lost (e.g., MD3 2-1 -> +2W/+1L, MD3 2-0 -> +2W/+0L!)
        and advances 2v2 MD10 by total games played (score1 + score2)!
      - 2x ELO gain on a 2-0 sweep in Ranked MD3!
      - Accelerated chemistry & zero-drop on losses for Same-Org Duos!
    """
    elo_col = "elo_1v1" if mode == "1v1" else ("elo_3v3" if mode == "3v3" else "elo_2v2")
    peak_col = "peak_elo_1v1" if mode == "1v1" else ("peak_elo_3v3" if mode == "3v3" else "peak_elo_2v2")
    win_col = "wins_1v1" if mode == "1v1" else ("wins_3v3" if mode == "3v3" else "wins_2v2")
    loss_col = "losses_1v1" if mode == "1v1" else ("losses_3v3" if mode == "3v3" else "losses_2v2")

    def fetch_players(pids: list[int]) -> list[sqlite3.Row]:
        valid = [pid for pid in pids if pid is not None]
        if not valid:
            return []
        q = (
            f"SELECT id, name, is_user, organization_id, COALESCE({elo_col}, 1500) AS elo, COALESCE({peak_col}, 0) AS peak_elo, "
            f"COALESCE(elo_2v2_individual, elo_2v2, 1500) AS elo_2v2_ind, "
            f"COALESCE(peak_elo_2v2_individual, peak_elo_2v2, 1500) AS peak_2v2_ind "
            f"FROM players WHERE id IN ({','.join('?' * len(valid))})"
        )
        return conn.execute(q, valid).fetchall()

    side1 = fetch_players(p1_ids)
    side2 = fetch_players(p2_ids)
    if not side1 or not side2:
        return {
            "elo_delta_user": 0,
            "md10_just_completed": False,
            "md10_games": None,
            "revealed_elo_2v2": None,
            "md10_1v1_just_completed": False,
            "md10_1v1_games": None,
            "post_match_2v2_individual": None,
            "sweep_2_0_bonus": False,
        }

    # In 2v2, matchmaking & individual rating deltas use Individual 2v2 ELO average!
    if mode == "2v2":
        avg1 = sum(r["elo_2v2_ind"] for r in side1) / len(side1)
        avg2 = sum(r["elo_2v2_ind"] for r in side2) / len(side2)
    else:
        avg1 = sum(r["elo"] for r in side1) / len(side1)
        avg2 = sum(r["elo"] for r in side2) / len(side2)

    is_ranked = (tier or "ranked") == "ranked"
    is_ranked_md3_sweep = (
        is_ranked
        and best_of == 3
        and (
            (winner_side == 1 and score1 == 2 and score2 == 0)
            or (winner_side == 2 and score2 == 2 and score1 == 0)
        )
    )

    margin = abs(score1 - score2)
    dominance = 1.0 if is_ranked_md3_sweep else (1.12 if margin >= 2 else 1.0)
    k = k_factor_for_tier(tier)

    if winner_side == 1:
        avg_w, avg_l = avg1, avg2
        winners, losers = side1, side2
        win_games, lose_games = max(1, int(score1)), max(0, int(score2))
    else:
        avg_w, avg_l = avg2, avg1
        winners, losers = side2, side1
        win_games, lose_games = max(1, int(score2)), max(0, int(score1))

    # Tournament sets shouldn't dump huge Ranked ELO bonuses onto already-2450+ players
    k_eff_w = min(k, 22.0) if (not is_ranked and avg_w >= 2450) else k
    dom_eff_w = 1.0 if avg_w >= 2650 else dominance
    gain, _ = compute_elo_delta(avg_w, avg_l, k_eff_w, dom_eff_w)
    _, loss = compute_elo_delta(avg_w, avg_l, k, dominance)

    is_ranked_rematch = False
    if is_ranked_md3_sweep:
        gain = gain * 2
    elif is_ranked:
        # Reward winning a Ranked Rematch (+35% ELO clutch bonus, bounded at high ELO!)
        s_rem = conn.execute("SELECT is_rematch FROM series WHERE id = ?", (series_id,)).fetchone()
        if s_rem and s_rem["is_rematch"]:
            is_ranked_rematch = True
            if avg_w < 2750:
                gain = round(gain * 1.35)
            elif gain >= 2:
                gain = gain + 1

    # In Ranked (Bo1 or MD3), every game played counts toward wins/losses & MD10!
    # In Tournaments (Camps), each set counts as 1 set win/loss.
    w_add_wins = win_games if is_ranked else 1
    w_add_losses = lose_games if is_ranked else 0
    l_add_wins = lose_games if is_ranked else 0
    l_add_losses = win_games if is_ranked else 1
    total_games_played = max(1, win_games + lose_games)

    now = datetime.now().isoformat(timespec="seconds")
    career_row = conn.execute(
        "SELECT career_date, md10_1v1_games, md10_1v1_completed FROM careers WHERE id = ?",
        (career_id,),
    ).fetchone()
    ev_date = career_row["career_date"] if career_row else None
    user_in_1v1_md10 = bool(mode == "1v1" and is_ranked and career_row and not int(career_row["md10_1v1_completed"] or 0))

    user_delta = 0
    user_won = False
    md10_just_completed = False
    md10_games_out: Optional[int] = None
    revealed_elo_2v2: Optional[int] = None
    md10_1v1_just_completed = False
    md10_1v1_games_out: Optional[int] = None
    post_match_2v2_ind: list[dict] = []

    loser_side = 2 if winner_side == 1 else 1

    # =========================================================================
    # 2V2 MODE: Compute Team 2v2 ELO FIRST, then per-player Individual 2v2 ELO
    # so Individual ELO reflects each player's own MMR AND punishes losses
    # strictly harder than Team ELO (authentic Brawlhalla 2v2 mechanics!).
    # =========================================================================
    if mode == "2v2":
        def _fetch_duo_for_side(s_rows):
            if len(s_rows) != 2:
                return None
            a_id, b_id = s_rows[0]["id"], s_rows[1]["id"]
            return conn.execute(
                """
                SELECT * FROM duos
                WHERE career_id = ?
                  AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                ORDER BY is_active DESC, id DESC LIMIT 1
                """,
                (career_id, a_id, b_id, b_id, a_id),
            ).fetchone()

        w_duo = _fetch_duo_for_side(winners)
        l_duo = _fetch_duo_for_side(losers)
        w_avg_ind = sum(r["elo_2v2_ind"] for r in winners) / max(1, len(winners))
        l_avg_ind = sum(r["elo_2v2_ind"] for r in losers) / max(1, len(losers))

        team_delta_by_side: dict[int, int] = {}
        team_old_elo_by_side: dict[int, int] = {}

        for side_num, side_rows, duo, opp_duo, opp_avg_ind, won, add_w, add_l in (
            (winner_side, winners, w_duo, l_duo, l_avg_ind, True, w_add_wins, w_add_losses),
            (loser_side, losers, l_duo, w_duo, w_avg_ind, False, l_add_wins, l_add_losses),
        ):
            if len(side_rows) == 2 and duo:
                a, b = side_rows[0]["id"], side_rows[1]["id"]
                same_org = bool(
                    side_rows[0]["organization_id"]
                    and side_rows[0]["organization_id"] == side_rows[1]["organization_id"]
                )
                is_user_duo = any(r["is_user"] for r in side_rows)

                is_friend_duo = False
                if is_user_duo:
                    partner_id = b if side_rows[0]["is_user"] else a
                    fr = conn.execute(
                        "SELECT id, games_played_together FROM friends WHERE career_id = ? AND player_id = ?",
                        (career_id, partner_id),
                    ).fetchone()
                    if fr:
                        is_friend_duo = True
                        new_gt = int(fr["games_played_together"] or 0) + total_games_played
                        new_flv = min(10, 1 + new_gt // 5)
                        conn.execute(
                            "UPDATE friends SET games_played_together = ?, friendship_level = MAX(friendship_level, ?) WHERE id = ?",
                            (new_gt, new_flv, fr["id"]),
                        )

                old_duo_elo = int(duo["elo_2v2"])
                team_old_elo_by_side[side_num] = old_duo_elo
                opp_duo_e = int(opp_duo["elo_2v2"]) if opp_duo else 1500
                if old_duo_elo < 2350:
                    opp_team_ref = max(opp_duo_e, round(opp_avg_ind))
                else:
                    opp_team_ref = round((opp_duo_e + opp_avg_ind) / 2.0)

                if won:
                    if old_duo_elo < 2050:
                        k_team_w = k * 1.35
                    elif old_duo_elo < 2350:
                        k_team_w = min(k, 26.0) * 1.05
                    elif old_duo_elo < 2650:
                        k_team_w = min(k, 23.0) * 0.90
                    else:
                        k_team_w = min(k, 20.0) * 0.80

                    dom_t = 1.0 if old_duo_elo >= 2650 else dominance
                    t_gain, _ = compute_elo_delta(old_duo_elo, opp_team_ref, k_team_w, dom_t)
                    elo_gap = opp_team_ref - old_duo_elo
                    if old_duo_elo < 2150 and elo_gap >= 300:
                        t_gain = round(t_gain + min(26, elo_gap / 32.0))
                    if is_ranked_md3_sweep:
                        t_gain = (t_gain * 2) if old_duo_elo < 2600 else min(t_gain * 2, t_gain + 2)
                    elif is_ranked_rematch and old_duo_elo < 2700:
                        t_gain = round(t_gain * 1.30)

                    # High-ELO anti-inflation ceilings on Team 2v2 wins
                    if old_duo_elo >= 2950 and opp_team_ref <= old_duo_elo + 20:
                        t_gain = 1
                    elif old_duo_elo >= 2850 and opp_team_ref <= old_duo_elo - 80:
                        t_gain = min(t_gain, 2)
                    elif old_duo_elo >= 2700 and opp_team_ref <= old_duo_elo:
                        t_gain = min(t_gain, 5)

                    min_gain = 1 if old_duo_elo >= 2350 else 4
                    t_delta_base = max(min_gain, t_gain)
                else:
                    # NEVER shrink K on high-ELO Team losses (that previously capped losses at -18 and inflated 2v2 to 3300+!)
                    k_team_l = (k * 1.15) if old_duo_elo < 2050 else max(k, 25.0)
                    _, t_loss = compute_elo_delta(opp_team_ref, old_duo_elo, k_team_l, dominance)
                    elo_gap = opp_team_ref - old_duo_elo
                    if old_duo_elo < 2150 and elo_gap >= 350:
                        t_loss = max(-6, round(t_loss * 0.45))
                    elif old_duo_elo >= 2800:
                        t_loss = min(t_loss, -24)
                    elif old_duo_elo >= 2550:
                        t_loss = min(t_loss, -18)
                    t_delta_base = min(-2, t_loss)

                in_md10 = is_user_duo and not duo["md10_completed"]
                md10_step = total_games_played if is_ranked else 1
                if in_md10:
                    duo_delta = max(26, min(68, round(t_delta_base * 1.45))) if won else max(-24, min(-3, round(t_delta_base * 0.85)))
                    new_md10 = min(10, int(duo["md10_games"] or 0) + md10_step)
                    done_now = new_md10 >= 10
                else:
                    duo_delta = t_delta_base
                    new_md10 = int(duo["md10_games"] or 0)
                    done_now = bool(duo["md10_completed"])

                team_delta_by_side[side_num] = duo_delta
                new_duo_elo = max(850, old_duo_elo + duo_delta)
                if is_user_duo and in_md10:
                    new_duo_peak = new_duo_elo if done_now else 0
                else:
                    new_duo_peak = max(int(duo["peak_elo_2v2"] or 0), new_duo_elo)
                chem_gain = 3 + (2 if same_org else 0) + (1 if is_friend_duo else 0)
                chem_delta = chem_gain if won else (0 if (same_org or is_friend_duo) else -1)

                conn.execute(
                    """
                    UPDATE duos
                    SET elo_2v2 = ?, peak_elo_2v2 = ?,
                        wins = wins + ?, losses = losses + ?,
                        chemistry = MIN(100, MAX(20, chemistry + ?)),
                        md10_games = ?, md10_completed = ?
                    WHERE id = ?
                    """,
                    (
                        new_duo_elo, new_duo_peak,
                        add_w, add_l,
                        chem_delta, new_md10, int(done_now), duo["id"],
                    ),
                )

                if is_user_duo:
                    user_delta = duo_delta
                    if won:
                        user_won = True
                    md10_games_out = new_md10
                    uid = next(r["id"] for r in side_rows if r["is_user"])
                    conn.execute(
                        """
                        INSERT INTO elo_history (career_id, player_id, mode, season, week, event_date, elo_before, elo_after, series_id, recorded_at)
                        VALUES (?, ?, '2v2', ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (career_id, uid, season, week, ev_date, old_duo_elo, new_duo_elo, series_id, now),
                    )
                    if in_md10 and done_now:
                        md10_just_completed = True
                        revealed_elo_2v2 = new_duo_elo
                    if done_now:
                        conn.execute(
                            "UPDATE players SET elo_2v2 = ?, peak_elo_2v2 = MAX(COALESCE(peak_elo_2v2, 0), ?) WHERE id = ?",
                            (new_duo_elo, new_duo_elo, uid),
                        )

        # Now update EACH player's Individual 2v2 ELO separately (harsher loss punishment than Team ELO!)
        w_team_old = team_old_elo_by_side.get(winner_side)
        l_team_old = team_old_elo_by_side.get(loser_side)
        l_team_delta = team_delta_by_side.get(loser_side)

        for row in winners:
            old_ind = int(row["elo_2v2_ind"])
            k_ind_w = min(k, 19.0) if old_ind >= 2350 else min(k, 23.0)
            dom_ind_w = 1.0 if old_ind >= 2500 else dominance
            ind_gain, _ = compute_elo_delta(old_ind, l_avg_ind, k_ind_w, dom_ind_w)
            if is_ranked_md3_sweep:
                ind_gain = (ind_gain * 2) if old_ind < 2500 else min(ind_gain * 2, ind_gain + 2)
            elif is_ranked_rematch and old_ind < 2650:
                ind_gain = round(ind_gain * 1.25)
            # Carrying a lower-ELO team barely bumps an already-high Individual 2v2 ELO
            if w_team_old is not None and old_ind >= w_team_old + 150 and old_ind >= 2200:
                ind_gain = max(1, round(ind_gain * 0.60))
            if old_ind >= 2950 and old_ind >= l_avg_ind - 20:
                ind_gain = 1
            elif old_ind >= 2800 and old_ind - l_avg_ind >= 80:
                ind_gain = min(ind_gain, 2)
            elif old_ind >= 2650 and old_ind >= l_avg_ind:
                ind_gain = min(ind_gain, 4)
            ind_gain = max(1, ind_gain)

            new_ind = max(850, old_ind + ind_gain)
            new_ind_peak = max(int(row["peak_2v2_ind"]), new_ind)
            conn.execute(
                """
                UPDATE players
                SET elo_2v2_individual = ?, peak_elo_2v2_individual = ?,
                    wins_2v2 = wins_2v2 + ?, losses_2v2 = losses_2v2 + ?,
                    form = MIN(99, form + 2)
                WHERE id = ?
                """,
                (new_ind, new_ind_peak, w_add_wins, w_add_losses, row["id"]),
            )
            post_match_2v2_ind.append(
                {
                    "player_id": row["id"],
                    "name": row["name"],
                    "side": winner_side,
                    "is_user": bool(row["is_user"]),
                    "elo_before": old_ind,
                    "elo_after": new_ind,
                    "delta": new_ind - old_ind,
                }
            )
            if row["is_user"]:
                user_won = True

        for row in losers:
            old_ind = int(row["elo_2v2_ind"])
            _, raw_ind_loss = compute_elo_delta(w_avg_ind, old_ind, max(k, 28.0), dominance)
            # Authentic Brawlhalla rule: Individual 2v2 ELO punishes defeats STRICTLY harder than Team 2v2 ELO!
            ind_loss = round(raw_ind_loss * 1.25)
            if l_team_delta is not None and l_team_delta < 0 and old_ind >= 1500:
                ind_loss = min(ind_loss, round(l_team_delta * 1.25) - 2)
            if l_team_old is not None and old_ind >= l_team_old + 150 and old_ind >= 2100:
                ind_loss = ind_loss - 4
            ind_loss = max(-48, min(-4, ind_loss))

            new_ind = max(850, old_ind + ind_loss)
            conn.execute(
                """
                UPDATE players
                SET elo_2v2_individual = ?,
                    wins_2v2 = wins_2v2 + ?, losses_2v2 = losses_2v2 + ?,
                    form = MAX(40, form - 2)
                WHERE id = ?
                """,
                (new_ind, l_add_wins, l_add_losses, row["id"]),
            )
            post_match_2v2_ind.append(
                {
                    "player_id": row["id"],
                    "name": row["name"],
                    "side": loser_side,
                    "is_user": bool(row["is_user"]),
                    "elo_before": old_ind,
                    "elo_after": new_ind,
                    "delta": new_ind - old_ind,
                }
            )

        if post_match_2v2_ind:
            post_match_2v2_ind.sort(key=lambda x: (x["side"], 0 if x["is_user"] else 1))
            conn.execute(
                "UPDATE series SET post_match_2v2_ind_json = ? WHERE id = ?",
                (json.dumps(post_match_2v2_ind, ensure_ascii=False), series_id),
            )
    else:
        for row in winners:
            if mode == "3v3":
                old_3 = int(row["elo"])
                new_3 = max(850, old_3 + gain)
                new_3_peak = max(int(row["peak_elo"] or 0), new_3)
                conn.execute(
                    """
                    UPDATE players
                    SET elo_3v3 = ?, peak_elo_3v3 = ?,
                        wins_3v3 = wins_3v3 + ?, losses_3v3 = losses_3v3 + ?,
                        form = MIN(99, form + 2)
                    WHERE id = ?
                    """,
                    (new_3, new_3_peak, w_add_wins, w_add_losses, row["id"]),
                )
                if row["is_user"]:
                    user_won = True
            else:
                old_elo = int(row["elo"])
                step_gain = round(gain * 1.75) if (row["is_user"] and user_in_1v1_md10) else gain
                new_elo = max(800, old_elo + step_gain)
                # Peak ELO stays 0 during 1v1 MD10, revealing on MD10 completion!
                if row["is_user"] and user_in_1v1_md10:
                    new_m1 = min(10, int(career_row["md10_1v1_games"] or 0) + total_games_played)
                    done_m1 = new_m1 >= 10
                    new_peak = new_elo if done_m1 else 0
                else:
                    new_peak = max(int(row["peak_elo"] or 0), new_elo)
                conn.execute(
                    f"""
                    UPDATE players
                    SET {elo_col} = ?, {peak_col} = ?,
                        {win_col} = {win_col} + ?, {loss_col} = {loss_col} + ?,
                        form = MIN(99, form + 2)
                    WHERE id = ?
                    """,
                    (new_elo, new_peak, w_add_wins, w_add_losses, row["id"]),
                )
                if row["is_user"]:
                    user_delta = new_elo - old_elo
                    user_won = True
                    conn.execute(
                        """
                        INSERT INTO elo_history (career_id, player_id, mode, season, week, event_date, elo_before, elo_after, series_id, recorded_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (career_id, row["id"], mode, season, week, ev_date, old_elo, new_elo, series_id, now),
                    )
                    if user_in_1v1_md10:
                        conn.execute(
                            "UPDATE careers SET md10_1v1_games = ?, md10_1v1_completed = ? WHERE id = ?",
                            (new_m1, int(done_m1), career_id),
                        )
                        md10_1v1_games_out = new_m1
                        md10_1v1_just_completed = done_m1

        for row in losers:
            if mode == "3v3":
                old_3 = int(row["elo"])
                new_3 = max(850, old_3 + loss)
                conn.execute(
                    """
                    UPDATE players
                    SET elo_3v3 = ?,
                        wins_3v3 = wins_3v3 + ?, losses_3v3 = losses_3v3 + ?,
                        form = MAX(40, form - 2)
                    WHERE id = ?
                    """,
                    (new_3, l_add_wins, l_add_losses, row["id"]),
                )
            else:
                old_elo = int(row["elo"])
                step_loss = max(-26, round(loss * 0.85)) if (row["is_user"] and user_in_1v1_md10) else loss
                new_elo = max(800, old_elo + step_loss)
                conn.execute(
                    f"""
                    UPDATE players
                    SET {elo_col} = ?,
                        {win_col} = {win_col} + ?, {loss_col} = {loss_col} + ?,
                        form = MAX(40, form - 2)
                    WHERE id = ?
                    """,
                    (new_elo, l_add_wins, l_add_losses, row["id"]),
                )
                if row["is_user"]:
                    user_delta = new_elo - old_elo
                    conn.execute(
                        """
                        INSERT INTO elo_history (career_id, player_id, mode, season, week, event_date, elo_before, elo_after, series_id, recorded_at)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (career_id, row["id"], mode, season, week, ev_date, old_elo, new_elo, series_id, now),
                    )
                    if user_in_1v1_md10:
                        new_m1 = min(10, int(career_row["md10_1v1_games"] or 0) + total_games_played)
                        done_m1 = new_m1 >= 10
                        if done_m1:
                            conn.execute("UPDATE players SET peak_elo_1v1 = ? WHERE id = ?", (new_elo, row["id"]))
                        conn.execute(
                            "UPDATE careers SET md10_1v1_games = ?, md10_1v1_completed = ? WHERE id = ?",
                            (new_m1, int(done_m1), career_id),
                        )
                        md10_1v1_games_out = new_m1
                        md10_1v1_just_completed = done_m1

    # Update 3v3 Trios (SEPARATE Team ELO per 3-player squad with catch-up math & MD10!)
    if mode == "3v3":
        def _fetch_trio_for_side(s_rows):
            if len(s_rows) != 3:
                return None
            a_id, b_id, c_id = s_rows[0]["id"], s_rows[1]["id"], s_rows[2]["id"]
            return conn.execute(
                """
                SELECT * FROM trios
                WHERE career_id = ?
                  AND player1_id IN (?, ?, ?) AND player2_id IN (?, ?, ?) AND player3_id IN (?, ?, ?)
                ORDER BY is_active DESC, id DESC LIMIT 1
                """,
                (career_id, a_id, b_id, c_id, a_id, b_id, c_id, a_id, b_id, c_id),
            ).fetchone()

        w_trio = _fetch_trio_for_side(winners)
        l_trio = _fetch_trio_for_side(losers)
        w_avg_3 = sum(r["elo"] for r in winners) / max(1, len(winners))
        l_avg_3 = sum(r["elo"] for r in losers) / max(1, len(losers))

        for side_rows, trio, opp_trio, opp_avg_3, won, add_w, add_l in (
            (winners, w_trio, l_trio, l_avg_3, True, w_add_wins, w_add_losses),
            (losers, l_trio, w_trio, w_avg_3, False, l_add_wins, l_add_losses),
        ):
            if len(side_rows) == 3 and trio:
                orgs = [r["organization_id"] for r in side_rows if r["organization_id"]]
                same_org_3 = len(orgs) >= 2 and len(set(orgs)) < len(orgs)
                is_user_trio = any(r["is_user"] for r in side_rows)
                old_t_elo = int(trio["elo_3v3"])
                opp_trio_e = int(opp_trio["elo_3v3"]) if opp_trio else 1500
                # Authentic Brawlhalla 3v3 queue math (v0.17.0):
                # Because 3v3 is a low-population mode where virtually no squads sit above 2300-2400,
                # wins above 2200 grant EXTREMELY small ELO (+1..+4 at 2200-2299, +1..+2 at 2300-2399, +1 at 2400+),
                # while losses hurt severely! Low-ELO catch-up below 2000 stays responsive.
                if old_t_elo < 2050:
                    opp_ref = max(opp_trio_e, round(opp_avg_3))
                    k_team = k * 1.30
                else:
                    opp_ref = round((opp_trio_e + opp_avg_3) / 2.0)
                    k_team = k * (0.90 if old_t_elo < 2200 else 0.72)

                if won:
                    t_gain, _ = compute_elo_delta(old_t_elo, opp_ref, k_team, dominance)
                    elo_gap = opp_ref - old_t_elo
                    if old_t_elo < 2000 and elo_gap >= 300:
                        t_gain = round(t_gain + min(24, elo_gap / 34.0))
                    if is_ranked_md3_sweep and old_t_elo < 2200:
                        t_gain = t_gain * 2

                    if old_t_elo >= 2400:
                        t_delta_base = 1
                    elif old_t_elo >= 2300:
                        t_delta_base = max(1, min(2, round(t_gain * 0.16)))
                    elif old_t_elo >= 2200:
                        t_delta_base = max(1, min(4, round(t_gain * 0.30)))
                    elif old_t_elo >= 2050:
                        t_delta_base = max(2, min(10, round(t_gain * 0.65)))
                    else:
                        t_delta_base = max(4, t_gain)
                else:
                    _, t_loss = compute_elo_delta(opp_ref, old_t_elo, k_team, dominance)
                    elo_gap = opp_ref - old_t_elo
                    if old_t_elo < 2000 and elo_gap >= 350:
                        t_loss = max(-6, round(t_loss * 0.45))
                    elif old_t_elo >= 2200:
                        t_loss = min(-18, round(t_loss * 1.25))
                    t_delta_base = min(-2, t_loss)

                in_md10 = is_user_trio and not trio["md10_completed"]
                md10_step = total_games_played if is_ranked else 1
                if in_md10:
                    trio_delta = max(26, min(68, round(t_delta_base * 1.45))) if won else max(-24, min(-3, round(t_delta_base * 0.85)))
                    new_md10 = min(10, int(trio["md10_games"] or 0) + md10_step)
                    done_now = new_md10 >= 10
                else:
                    trio_delta = t_delta_base
                    new_md10 = int(trio["md10_games"] or 0)
                    done_now = bool(trio["md10_completed"])

                new_t_elo = max(850, old_t_elo + trio_delta)
                if is_user_trio and in_md10:
                    new_t_peak = new_t_elo if done_now else 0
                else:
                    new_t_peak = max(int(trio["peak_elo_3v3"] or 0), new_t_elo)
                chem_delta = (4 if same_org_3 else 3) if won else (0 if same_org_3 else -1)

                conn.execute(
                    """
                    UPDATE trios
                    SET elo_3v3 = ?, peak_elo_3v3 = ?,
                        wins = wins + ?, losses = losses + ?,
                        chemistry = MIN(100, MAX(20, chemistry + ?)),
                        md10_games = ?, md10_completed = ?
                    WHERE id = ?
                    """,
                    (new_t_elo, new_t_peak, add_w, add_l, chem_delta, new_md10, int(done_now), trio["id"]),
                )

                if is_user_trio:
                    user_delta = trio_delta
                    md10_games_out = new_md10
                    uid = next(r["id"] for r in side_rows if r["is_user"])
                    conn.execute(
                        """
                        INSERT INTO elo_history (career_id, player_id, mode, season, week, event_date, elo_before, elo_after, series_id, recorded_at)
                        VALUES (?, ?, '3v3', ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (career_id, uid, season, week, ev_date, old_t_elo, new_t_elo, series_id, now),
                    )
                    if in_md10 and done_now:
                        md10_just_completed = True
                        revealed_elo_2v2 = new_t_elo
                    if done_now:
                        conn.execute(
                            "UPDATE players SET elo_3v3 = ?, peak_elo_3v3 = MAX(COALESCE(peak_elo_3v3, 0), ?) WHERE id = ?",
                            (new_t_elo, new_t_elo, uid),
                        )

    return {
        "elo_delta_user": user_delta,
        "md10_just_completed": md10_just_completed,
        "md10_games": md10_games_out,
        "revealed_elo_2v2": revealed_elo_2v2,
        "md10_1v1_just_completed": md10_1v1_just_completed,
        "md10_1v1_games": md10_1v1_games_out,
        "post_match_2v2_individual": post_match_2v2_ind if mode == "2v2" else None,
        "sweep_2_0_bonus": bool(is_ranked_md3_sweep and user_won),
    }


def recalculate_player_overall(conn: sqlite3.Connection, player_id: int) -> int:
    row = conn.execute(
        "SELECT career_id, is_user, neutral, punish, edgeguard, mental, teamplay, potential FROM players WHERE id = ?",
        (player_id,),
    ).fetchone()
    if not row:
        return 70
    weighted = (
        row["neutral"] * 0.26
        + row["punish"] * 0.24
        + row["edgeguard"] * 0.20
        + row["mental"] * 0.16
        + row["teamplay"] * 0.14
    )
    new_ovr = max(50, min(row["potential"], round(weighted)))
    conn.execute(
        "UPDATE players SET overall = ?, peak_overall = MAX(COALESCE(peak_overall, 0), ?) WHERE id = ?",
        (new_ovr, new_ovr, player_id),
    )
    if row["is_user"]:
        from app.engine.relationships import sync_zattana_secret_potential
        sync_zattana_secret_potential(conn, row["career_id"])
    return new_ovr
