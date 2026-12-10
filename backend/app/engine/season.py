"""
Daily Competitive Season Engine (365-day real Brawlhalla Esports Calendar):
  - Delegates exact real dates, edition numbers & banners to `app.engine.calendar`
  - Daily Loop (`advance_day`):
      * Supports advancing 1 day, 7 days, skipping straight to the next tournament, or jumping to any date!
      * Daily reset of training & daily Ranked limit (8 games/day) + passive daily energy regen
      * Mondays: Weekly financial settlement (ORG Sponsors + Merch/Mídia vs Payroll/Upkeep/12% Tax,
        personal salary/sponsors, Bootcamp & Contract countdowns) + full Living World weekly tick + career offers
      * Tue-Sun: Lightweight daily ladder micro-tick keeping regional Top 30 & 2v2 active every day
      * Tournament Days: Exact-date mandatory Camp Invites (Accept or Decline before advancing!) +
        other-region simulated camps + away ORG bootcamp earnings + live PR recalculation
      * Jan 1 Rollover: New competitive year (2026 -> 2027 -> 2028...), circuit points reset, cumulative editions!
  - Official Power Ranking (PR) Seeding for every tournament + Ranked 1v1 & 2v2 + Rematches!
"""

from datetime import date, datetime, timedelta
import json
import random
import sqlite3
from typing import Optional

from app.data.api_sync import fetch_single_player_legend_sync
from app.data.legends import get_legend_info
from app.engine.brackets import auto_simulate_cpu_series, generate_bracket
from app.engine.calendar import (
    BASE_YEAR,
    date_to_season_week,
    format_date_compact_pt,
    format_date_long_pt,
    get_event_by_key_or_date,
    get_events_on_date,
    get_next_upcoming_events,
    parse_iso_date,
    resolve_year_events,
)
from app.engine.org_manager import (
    get_user_org_row,
    settle_org_and_bootcamps_for_week,
    settle_org_away_camp_earnings,
)
from app.engine.world_sim import (
    _simulate_npc_evolution,
    recalculate_world_pr,
    simulate_daily_micro_tick,
    simulate_other_region_camps,
    simulate_world_week,
)

DAILY_RANKED_LIMIT = 20


def get_next_ranked_reset_info(iso_date: str) -> dict:
    """Returns exact next 6-month Ranked Soft Reset date (Jun 16 Post-Midseason OR Nov 18 Post-BCX)."""
    d = parse_iso_date(iso_date)
    jun_reset = date(d.year, 6, 16)
    nov_reset = date(d.year, 11, 18)
    if d < jun_reset:
        nxt, lbl = jun_reset, f"Reset Pós-Midseason ({d.year})"
    elif d < nov_reset:
        nxt, lbl = nov_reset, f"Reset Pós-BCX ({d.year})"
    else:
        nxt, lbl = date(d.year + 1, 6, 16), f"Reset Pós-Midseason ({d.year + 1})"
    days_left = max(0, (nxt - d).days)
    return {
        "date": nxt.isoformat(),
        "date_label": format_date_compact_pt(nxt),
        "label": lbl,
        "days_remaining": days_left,
        "days_until": days_left,
    }


def _soft_reset_elo_60(old_elo: int) -> int:
    """Loses ~60% of ELO progress above 1000 baseline (authentic Brawlhalla 6-month Ranked Soft Reset)."""
    return max(1050, round(1000 + (max(1000, int(old_elo)) - 1000) * 0.40))


def perform_ranked_split_reset(
    conn: sqlite3.Connection,
    career_id: int,
    split_key: str,
    split_label: str,
    iso_date: str,
    season: int,
    week: int,
    now: str,
) -> dict:
    """
    Executes the Semi-Annual Ranked Split Reset (Post-Midseason & Post-BCX) — v0.17.0:
      1) BEFORE resetting Peak ELO & W-L: crowns the Semi-Annual Top 20 HLTV Awards + Breakout + Best 2v2 Duo!
      2) Soft-resets ~60% of ELO above 1000 across 1v1, Individual 2v2, Team 2v2 & 3v3 + opens fresh MD10s!
      3) AFTER reset: triggers Independent Seasonal Meta Shift + Weapon-Continuity Pro Main Migrations!
    """
    career = conn.execute(
        "SELECT user_player_id, ranked_split, region, bootcamp_region, bootcamp_weeks_remaining FROM careers WHERE id = ?",
        (career_id,),
    ).fetchone()
    if not career:
        return {}
    uid = career["user_player_id"]
    active_reg = _effective_user_region(career)

    # 1. Crown Semi-Annual Top 20 HLTV Awards BEFORE Peak ELO & W-L reset clears the semester!
    from app.engine.awards import generate_semester_hltv_awards
    hltv_awards = generate_semester_hltv_awards(conn, career_id, split_key, iso_date, season, week, now)

    u_before = conn.execute(
        "SELECT elo_1v1, COALESCE(elo_2v2_individual, elo_2v2, 1500) AS ind2 FROM players WHERE id = ?",
        (uid,),
    ).fetchone()
    old_1v1 = int(u_before["elo_1v1"]) if u_before else 1500
    old_ind2 = int(u_before["ind2"]) if u_before else 1500
    new_u_1v1 = _soft_reset_elo_60(old_1v1)
    new_u_ind2 = _soft_reset_elo_60(old_ind2)

    # Bulk soft-reset ALL 45,000+ players in ONE fast SQL UPDATE!
    # Peak ELO resets cleanly per Split (NPCs -> new split baseline; User -> 0 during MD10!)
    conn.execute(
        """
        UPDATE players
        SET elo_1v1 = MAX(1050, CAST(ROUND(1000 + MAX(0, elo_1v1 - 1000) * 0.40) AS INTEGER)),
            peak_elo_1v1 = CASE
                WHEN is_user = 1 THEN 0
                ELSE MAX(1050, CAST(ROUND(1000 + MAX(0, elo_1v1 - 1000) * 0.40) AS INTEGER))
            END,
            elo_2v2 = MAX(1050, CAST(ROUND(1000 + MAX(0, elo_2v2 - 1000) * 0.40) AS INTEGER)),
            peak_elo_2v2 = CASE
                WHEN is_user = 1 THEN 0
                ELSE MAX(1050, CAST(ROUND(1000 + MAX(0, elo_2v2 - 1000) * 0.40) AS INTEGER))
            END,
            elo_2v2_individual = MAX(1050, CAST(ROUND(1000 + MAX(0, COALESCE(elo_2v2_individual, elo_2v2, 1500) - 1000) * 0.40) AS INTEGER)),
            peak_elo_2v2_individual = MAX(1050, CAST(ROUND(1000 + MAX(0, COALESCE(elo_2v2_individual, elo_2v2, 1500) - 1000) * 0.40) AS INTEGER)),
            elo_3v3 = MAX(1050, CAST(ROUND(1000 + MAX(0, COALESCE(elo_3v3, 1500) - 1000) * 0.40) AS INTEGER)),
            peak_elo_3v3 = CASE
                WHEN is_user = 1 THEN 0
                ELSE MAX(1050, CAST(ROUND(1000 + MAX(0, COALESCE(elo_3v3, 1500) - 1000) * 0.40) AS INTEGER))
            END,
            wins_1v1 = 0, losses_1v1 = 0, wins_2v2 = 0, losses_2v2 = 0, wins_3v3 = 0, losses_3v3 = 0
        WHERE career_id = ?
        """,
        (career_id,),
    )
    # Soft-reset ALL duos; user's duos re-enter MD10 (0/10) with Peak ELO reset to 0 until calibrated!
    conn.execute(
        """
        UPDATE duos
        SET elo_2v2 = MAX(1050, CAST(ROUND(1000 + MAX(0, elo_2v2 - 1000) * 0.40) AS INTEGER)),
            peak_elo_2v2 = CASE
                WHEN (player1_id = ? OR player2_id = ?) THEN 0
                ELSE MAX(1050, CAST(ROUND(1000 + MAX(0, elo_2v2 - 1000) * 0.40) AS INTEGER))
            END,
            wins = 0, losses = 0,
            md10_games = CASE WHEN (player1_id = ? OR player2_id = ?) THEN 0 ELSE 10 END,
            md10_completed = CASE WHEN (player1_id = ? OR player2_id = ?) THEN 0 ELSE 1 END
        WHERE career_id = ? AND is_active = 1
        """,
        (uid, uid, uid, uid, uid, uid, career_id),
    )
    # Soft-reset ALL 3v3 trios; user's trios re-enter MD10 (0/10) with Peak ELO reset to 0!
    conn.execute(
        """
        UPDATE trios
        SET elo_3v3 = MAX(1050, CAST(ROUND(1000 + MAX(0, elo_3v3 - 1000) * 0.40) AS INTEGER)),
            peak_elo_3v3 = CASE
                WHEN (player1_id = ? OR player2_id = ? OR player3_id = ?) THEN 0
                ELSE MAX(1050, CAST(ROUND(1000 + MAX(0, elo_3v3 - 1000) * 0.40) AS INTEGER))
            END,
            wins = 0, losses = 0,
            md10_games = CASE WHEN (player1_id = ? OR player2_id = ? OR player3_id = ?) THEN 0 ELSE 10 END,
            md10_completed = CASE WHEN (player1_id = ? OR player2_id = ? OR player3_id = ?) THEN 0 ELSE 1 END
        WHERE career_id = ? AND is_active = 1
        """,
        (uid, uid, uid, uid, uid, uid, uid, uid, uid, career_id),
    )

    new_split = int(career["ranked_split"] or 1) + 1
    conn.execute(
        """
        UPDATE careers
        SET ranked_split = ?, last_ranked_reset_key = ?,
            md10_1v1_games = 0, md10_1v1_completed = 0, updated_at = ?
        WHERE id = ?
        """,
        (new_split, split_key, now, career_id),
    )

    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'RESET', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"RESET DE RANKED — {split_label} (Split #{new_split})!",
            f"Soft reset semestral (~60% do ELO) aplicado em todas as regiões! Jogadores entram em nova MD10 e corrida zerada pelo Valhallan (100 vitórias).",
            now,
        ),
    )
    conn.execute(
        """
        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
        VALUES (?, ?, ?, ?, 'ranked_reset', ?, ?, '{}', 'unread', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"Reset de Ranked ({split_label}) — Nova MD10 Aberta!",
            (
                f"O Reset Semestral de Ranked chegou! Seu ELO 1v1 sofreu soft-reset de {old_1v1} → {new_u_1v1} "
                f"(~60% reduzido) e você entrou em uma nova MD10 (0/10) tanto no 1v1 quanto nas suas duplas 2v2! "
                f"A corrida pelas 100 vitórias do Valhallan recomeçou — boa sorte no Split #{new_split}!"
            ),
            now,
        ),
    )
    # 3. Trigger Independent Seasonal Meta Shift + Weapon-Continuity Pro Main Migrations for the new Split!
    from app.engine.meta_2v2 import apply_seasonal_meta_shift
    meta_shift = apply_seasonal_meta_shift(
        conn=conn,
        career_id=career_id,
        split_key=split_key,
        split_label=split_label,
        season=season,
        week=week,
        event_date=iso_date,
        active_region=active_reg,
        rng=random.Random(),
    )

    # 4. Scarce & Secret Regen Cycle + Matched Retirements (Strong regions every 6m; Medium/Weak every 12m Post-BCX!)
    from app.engine.longevity import run_split_regen_cycle
    regen_res = run_split_regen_cycle(
        conn=conn,
        career_id=career_id,
        split_key=split_key,
        is_full_season_reset=("-bcx" in split_key),
        iso_date=iso_date,
        season=season,
        week=week,
        active_region=active_reg,
        rng=random.Random(),
        now=now,
    )

    return {
        "split_key": split_key,
        "split_label": split_label,
        "ranked_split": new_split,
        "old_elo_1v1": old_1v1,
        "new_elo_1v1": new_u_1v1,
        "old_elo_2v2_ind": old_ind2,
        "new_elo_2v2_ind": new_u_ind2,
        "hltv_awards": hltv_awards,
        "meta_shift": meta_shift,
        "regen_cycle": regen_res,
    }


def get_season_schedule(season: int, region: str) -> list[dict]:
    """Returns the complete 12-month official daily tournament schedule for `season` (1 = 2026, 2 = 2027...)."""
    year = BASE_YEAR + max(1, int(season or 1))
    return resolve_year_events(year, region)


def _effective_user_region(career: sqlite3.Row) -> str:
    if career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0:
        return career["bootcamp_region"]
    return career["region"]


def effective_player_region(player_row: sqlite3.Row) -> str:
    keys = player_row.keys() if hasattr(player_row, "keys") else []
    b_reg = player_row["bootcamp_region"] if "bootcamp_region" in keys else None
    b_wks = int(player_row["bootcamp_weeks_remaining"] or 0) if "bootcamp_weeks_remaining" in keys else 0
    if b_reg and b_wks > 0:
        return str(b_reg)
    return str(player_row["region"] or "BRZ")


def assert_same_active_server(career: sqlite3.Row, target_player: sqlite3.Row) -> None:
    """Blocks pairing or queueing with an out-of-server player unless the user is currently Bootcamping there."""
    u_reg = _effective_user_region(career)
    t_reg = effective_player_region(target_player)
    if t_reg != u_reg:
        raise ValueError(
            f"Este jogador pertence ao servidor {t_reg}, para jogar com ele, você precisa estar lá. "
            f"Você pode fazer um Bootcamp em {t_reg} na aba Loja (Bootcamp & Contratos) ou pela sua ORG!"
        )


def assert_user_team_on_server(
    conn: sqlite3.Connection,
    career: sqlite3.Row,
    mode: str,
    target_region: str,
) -> None:
    """
    Blocks entering a REGIONAL 2v2 or 3v3 Camp if the user's active Camp Duo / Trio partner(s)
    are currently on a DIFFERENT server (e.g. User traveled to JPN on Bootcamp while Duo stayed in BRZ!).
    """
    uid = int(career["user_player_id"])
    cid = int(career["id"])
    if mode == "2v2":
        user_duo = conn.execute(
            """
            SELECT player1_id, player2_id FROM duos
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
            ORDER BY is_camp_duo DESC, elo_2v2 DESC, id DESC LIMIT 1
            """,
            (cid, uid, uid),
        ).fetchone()
        if not user_duo:
            raise ValueError("Você precisa formar uma dupla ativa no Duo 2v2 para disputar este Camp 2v2!")
        pid = int(user_duo["player2_id"]) if int(user_duo["player1_id"]) == uid else int(user_duo["player1_id"])
        partner = conn.execute(
            "SELECT name, region, bootcamp_region, bootcamp_weeks_remaining FROM players WHERE id = ?",
            (pid,),
        ).fetchone()
        if partner:
            p_reg = effective_player_region(partner)
            if p_reg != target_region:
                raise ValueError(
                    f"Seu duo de Camps ({partner['name']}) está no servidor {p_reg}, mas este campeonato é no servidor {target_region}! "
                    f"Leve-o para um Bootcamp em {target_region} pela sua ORG, forme uma dupla local de {target_region} no Duo 2v2 ou recuse o convite."
                )
    elif mode == "3v3":
        user_trio = conn.execute(
            """
            SELECT player1_id, player2_id, player3_id FROM trios
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
            ORDER BY is_camp_trio DESC, elo_3v3 DESC, id DESC LIMIT 1
            """,
            (cid, uid, uid, uid),
        ).fetchone()
        if not user_trio:
            raise ValueError("Você precisa formar um trio ativo no Trio 3v3 para disputar este Camp 3v3!")
        for pid in (user_trio["player1_id"], user_trio["player2_id"], user_trio["player3_id"]):
            if pid and int(pid) != uid:
                partner = conn.execute(
                    "SELECT name, region, bootcamp_region, bootcamp_weeks_remaining FROM players WHERE id = ?",
                    (int(pid),),
                ).fetchone()
                if partner:
                    p_reg = effective_player_region(partner)
                    if p_reg != target_region:
                        raise ValueError(
                            f"Seu parceiro de Trio ({partner['name']}) está no servidor {p_reg}, mas este campeonato é no servidor {target_region}! "
                            f"Leve-o para um Bootcamp em {target_region} ou monte um trio local de {target_region} antes de entrar."
                        )


def launch_single_tournament(
    conn: sqlite3.Connection,
    career_id: int,
    mode: str,
    include_user: bool = True,
    region_override: Optional[str] = None,
    event_date: Optional[str] = None,
    event_key: Optional[str] = None,
) -> Optional[int]:
    """Launches a single mode ('1v1' or '2v2') tournament for the specified/current date, seeded strictly by PR!"""
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    eff_date = event_date or career["career_date"]
    d_obj = parse_iso_date(eff_date, career["season"], career["week"])
    iso_date = d_obj.isoformat()
    season, week = date_to_season_week(d_obj)

    # Honor active bootcamp now OR the bootcamp region captured when the invite arrived
    if region_override:
        active_region = region_override
    elif career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0:
        active_region = career["bootcamp_region"]
    else:
        active_region = career["region"]

    ev = get_event_by_key_or_date(iso_date, active_region, event_key=event_key, mode=mode)
    if not ev:
        return None
    if mode not in ev["modes"]:
        return None

    # Strictly block joining a REGIONAL 2v2/3v3 Camp if your partner(s) are on a DIFFERENT server!
    if include_user and ev["scope"] == "regional" and mode in ("2v2", "3v3"):
        assert_user_team_on_server(conn, career, mode, active_region)

    existing = conn.execute(
        "SELECT id FROM tournaments WHERE career_id = ? AND event_date = ? AND mode = ?",
        (career_id, iso_date, mode),
    ).fetchone()
    if existing:
        return existing["id"]

    t_name = ev["name"]
    banner = ev["banner_image"]
    prize = ev["prize_1v1"] if mode == "1v1" else (ev.get("prize_3v3", 10000.0) if mode == "3v3" else ev["prize_2v2"])
    target_size = ev["size_1v1"] if mode == "1v1" else (ev.get("size_3v3_trios", 32) if mode == "3v3" else ev["size_2v2_duos"])
    variant = ev.get("variant", "standard")
    edition = int(ev["edition_number"])

    # Authentic BCX Fri/Sat/Sun Schedule:
    #   - Friday (2v2): plays down to Top 4, pauses Top 4 for Championship Sunday (+2d)
    #   - Saturday (1v1): plays down to Top 8, pauses Top 8 for Championship Sunday (+1d)
    bcx_stage = None
    bcx_unlock_date = None
    if ev["tier"] == "bcx" and ev["format"] == "double_elimination":
        if mode == "2v2":
            bcx_stage = "day1_locked"
            bcx_unlock_date = (d_obj + timedelta(days=2)).isoformat()
        elif mode == "1v1":
            bcx_stage = "day1_locked"
            bcx_unlock_date = (d_obj + timedelta(days=1)).isoformat()

    cur = conn.execute(
        """
        INSERT INTO tournaments (
            career_id, season, week, event_date, name, tier, mode, format, region, banner_image,
            bracket_size, prize_pool, points_pool, best_of_early, best_of_finals,
            game_mode_variant, edition_number, series_key, bcx_stage, bcx_unlock_date, status
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'upcoming')
        """,
        (
            career_id, season, week, iso_date, t_name, ev["tier"], mode, ev["format"],
            active_region if ev["scope"] == "regional" else "GLOBAL",
            banner, target_size, prize, ev["points"], ev["bo_early"], ev["bo_finals"],
            variant, edition, ev["series_key"], bcx_stage, bcx_unlock_date,
        ),
    )
    tid = cur.lastrowid

    if mode == "1v1":
        entries_by_seed = _seed_1v1_entries(
            conn, career, tid, ev["scope"], ev["tier"], target_size, active_region, include_user=include_user
        )
    elif mode == "3v3":
        entries_by_seed = _seed_3v3_entries(
            conn, career, tid, ev["scope"], ev["tier"], target_size, active_region, include_user=include_user
        )
    else:
        entries_by_seed = _seed_2v2_entries(
            conn, career, tid, ev["scope"], ev["tier"], target_size, active_region, include_user=include_user
        )

    generate_bracket(
        conn=conn,
        tournament_id=tid,
        career_id=career_id,
        mode=mode,
        fmt=ev["format"],
        entries_by_seed=entries_by_seed,
        best_of_early=ev["bo_early"],
        best_of_finals=ev["bo_finals"],
    )
    auto_simulate_cpu_series(conn, tid)
    return tid


def launch_date_tournaments(conn: sqlite3.Connection, career_id: int, iso_date: Optional[str] = None) -> list[int]:
    """Helper to launch all supported modes for events on `iso_date` (defaults to career current_date)."""
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return []
    eff_date = iso_date or career["career_date"]
    active_region = _effective_user_region(career)
    day_events = get_events_on_date(eff_date, active_region)
    out: list[int] = []
    for ev in day_events:
        for mode in ev["modes"]:
            tid = launch_single_tournament(
                conn, career_id, mode=mode, include_user=True, event_date=ev["date"], event_key=ev["event_key"]
            )
            if tid:
                out.append(tid)
    return out


launch_week_tournaments = launch_date_tournaments


def send_date_tournament_invites(
    conn: sqlite3.Connection,
    career_id: int,
    iso_date: Optional[str] = None,
) -> list[dict]:
    """
    Sends mandatory tournament invitation emails to Inbox on exact tournament dates.
    Supports standard 1v1/2v2 plus all 4 Eternal Sports special modes (Brawlball, Triples, Kung Foot, Crew Battle).
    The player MUST Accept or Decline each invite before advancing the day!
    """
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    eff_date = iso_date or career["career_date"]
    d_obj = parse_iso_date(eff_date, career["season"], career["week"])
    iso_str = d_obj.isoformat()
    season, week = date_to_season_week(d_obj)

    active_region = _effective_user_region(career)
    day_events = get_events_on_date(iso_str, active_region)
    if not day_events:
        return []

    now = datetime.now().isoformat(timespec="seconds")
    invites: list[dict] = []

    variant_notes = {
        "kung_foot": " • Modo Especial: KUNG FOOT 2v2 (Kung Foot Arena — 5 gols)",
        "brawlball": " • Modo Especial: BRAWLBALL 2v2 (Brawlball Arena — 5 gols)",
        "triples": " • Modo Especial: TRIPLES 3v3 PADRÃO (3x3 em Equipes)",
        "crew_battle": " • Modo Especial: 3v3 CREW BATTLE (Formato Crew Stock MD5)",
    }

    for ev in day_events:
        t_name = ev["name"]
        banner = ev["banner_image"]
        variant = ev.get("variant", "standard")
        edition = int(ev["edition_number"])
        v_note = variant_notes.get(variant, "")

        for mode in ev["modes"]:
            already_t = conn.execute(
                "SELECT 1 FROM tournaments WHERE career_id = ? AND event_date = ? AND mode = ?",
                (career_id, iso_str, mode),
            ).fetchone()
            already_msg = conn.execute(
                """
                SELECT 1 FROM inbox_messages
                WHERE career_id = ? AND event_date = ? AND category = 'tournament_invite'
                  AND payload_json LIKE ?
                """,
                (career_id, iso_str, f'%"mode": "{mode}"%'),
            ).fetchone()
            if already_t or already_msg:
                continue

            prize = ev["prize_1v1"] if mode == "1v1" else (ev.get("prize_3v3", 10000.0) if mode == "3v3" else ev["prize_2v2"])
            target_size = ev["size_1v1"] if mode == "1v1" else (ev.get("size_3v3_trios", 32) if mode == "3v3" else ev["size_2v2_duos"])
            players_label = (
                f"{target_size} jogadores"
                if mode == "1v1"
                else (
                    f"{target_size * 3} jogadores ({target_size} trios)"
                    if mode == "3v3"
                    else f"{target_size * 2} jogadores ({target_size} duplas)"
                )
            )
            fmt_label = "Double Elimination" if ev["format"] == "double_elimination" else "Single Elimination"
            region_tag = active_region if ev["scope"] == "regional" else "GLOBAL"

            payload = {
                "season": season,
                "week": week,
                "event_date": iso_str,
                "date_label": ev["date_label"],
                "event_key": ev["event_key"],
                "mode": mode,
                "name": t_name,
                "edition_number": edition,
                "series_key": ev["series_key"],
                "tier": ev["tier"],
                "variant": variant,
                "scope": ev["scope"],
                "region": region_tag,
                "active_region": active_region,
                "bracket_size": target_size,
                "prize_pool": prize,
                "points_pool": ev["points"],
                "banner_image": banner,
            }
            mode_tag = "" if ev["name"].endswith(mode) else f" ({mode.upper()})"
            title = f"Convite de Campeonato: {t_name}{mode_tag}"
            body = (
                f"Chegou o dia ({ev['date_compact']})! As inscrições oficiais para o {t_name} ({mode.upper()}) estão abertas! "
                f"Região: {region_tag} • Formato: {fmt_label} ({players_label}){v_note} • "
                f"Premiação: USD {prize:,.0f} • Circuit Points: {ev['points']} pts • Seeds definidos pelo Power Ranking (PR)! "
                f"Decisão obrigatória: Aceite para entrar na chave ou Recuse antes de avançar o dia."
            )
            cur = conn.execute(
                """
                INSERT INTO inbox_messages (
                    career_id, season, week, event_date, category, title, body, payload_json, status, expires_week, created_at
                ) VALUES (?, ?, ?, ?, 'tournament_invite', ?, ?, ?, 'unread', ?, ?)
                """,
                (career_id, season, week, iso_str, title, body, json.dumps(payload), week, now),
            )
            invites.append(
                {
                    "message_id": cur.lastrowid,
                    "mode": mode,
                    "name": t_name,
                    "region": region_tag,
                    "event_date": iso_str,
                    "event_key": ev["event_key"],
                }
            )

    return invites


send_week_tournament_invites = send_date_tournament_invites


def _seed_1v1_entries(
    conn: sqlite3.Connection,
    career: sqlite3.Row,
    tournament_id: int,
    scope: str,
    tier: str,
    target_size: int,
    active_region: str,
    include_user: bool = True,
) -> dict[int, int]:
    """Selects 1v1 tournament field with strict regional isolation and SEEDS BY OFFICIAL POWER RANKING (PR)!"""
    career_id = career["id"]
    user_id = career["user_player_id"]
    user_row = (
        conn.execute("SELECT id, name, elo_1v1, pr_score_1v1 FROM players WHERE id = ?", (user_id,)).fetchone()
        if include_user
        else None
    )

    need_npc = (target_size - 1) if user_row else target_size
    picked: list = []
    seen: set[int] = set()

    # Respect user ORG camp enrollment toggles: rested ORG players (camp_auto_enroll = 0) skip Camps!
    user_org = get_user_org_row(conn, career_id)
    if user_org:
        rested_rows = conn.execute(
            """
            SELECT player_id FROM contracts
            WHERE career_id = ? AND organization_id = ? AND status = 'active' AND COALESCE(camp_auto_enroll, 1) = 0
            """,
            (career_id, user_org["id"]),
        ).fetchall()
        for rr in rested_rows:
            seen.add(int(rr["player_id"]))

    if scope == "regional":
        reg_cond = "(region = ? OR (bootcamp_region = ? AND bootcamp_weeks_remaining > 0))"

        if user_org:
            org_eligible = conn.execute(
                f"""
                SELECT p.id, p.name, p.elo_1v1, p.pr_score_1v1
                FROM players p
                JOIN contracts ct ON ct.player_id = p.id AND ct.organization_id = ? AND ct.status = 'active'
                WHERE p.career_id = ? AND p.is_user = 0 AND p.organization_id = ?
                  AND COALESCE(ct.camp_auto_enroll, 1) = 1
                  AND (p.region = ? OR (p.bootcamp_region = ? AND p.bootcamp_weeks_remaining > 0))
                ORDER BY p.pr_score_1v1 DESC, p.elo_1v1 DESC
                """,
                (user_org["id"], career_id, user_org["id"], active_region, active_region),
            ).fetchall()
            for r in org_eligible:
                if r["id"] not in seen and len(picked) < need_npc:
                    picked.append(r)
                    seen.add(r["id"])

        if tier == "org_cup":
            org_pros = conn.execute(
                f"""
                SELECT id, name, elo_1v1, pr_score_1v1 FROM players
                WHERE career_id = ? AND is_user = 0 AND organization_id IS NOT NULL AND {reg_cond}
                ORDER BY pr_score_1v1 DESC, elo_1v1 DESC LIMIT ?
                """,
                (career_id, active_region, active_region, need_npc + len(seen)),
            ).fetchall()
            for r in org_pros:
                if r["id"] not in seen and len(picked) < need_npc:
                    picked.append(r)
                    seen.add(r["id"])

        if tier in ("community", "open", "special"):
            top_share = max(16, int(need_npc * 0.50))
            top_rows = conn.execute(
                f"""
                SELECT id, name, elo_1v1, pr_score_1v1 FROM players
                WHERE career_id = ? AND is_user = 0 AND {reg_cond}
                ORDER BY pr_score_1v1 DESC, elo_1v1 DESC LIMIT ?
                """,
                (career_id, active_region, active_region, top_share + len(seen)),
            ).fetchall()
            for r in top_rows:
                if r["id"] not in seen and len(picked) < top_share:
                    picked.append(r)
                    seen.add(r["id"])

            rand_rows = conn.execute(
                f"""
                SELECT id, name, elo_1v1, pr_score_1v1 FROM players
                WHERE career_id = ? AND is_user = 0 AND {reg_cond}
                ORDER BY RANDOM() LIMIT ?
                """,
                (career_id, active_region, active_region, need_npc + 40),
            ).fetchall()
            for r in rand_rows:
                if r["id"] not in seen and len(picked) < need_npc:
                    picked.append(r)
                    seen.add(r["id"])
        else:
            top_rows = conn.execute(
                f"""
                SELECT id, name, elo_1v1, pr_score_1v1 FROM players
                WHERE career_id = ? AND is_user = 0 AND {reg_cond}
                ORDER BY pr_score_1v1 DESC, elo_1v1 DESC LIMIT ?
                """,
                (career_id, active_region, active_region, need_npc + len(seen)),
            ).fetchall()
            for r in top_rows:
                if r["id"] not in seen and len(picked) < need_npc:
                    picked.append(r)
                    seen.add(r["id"])
    else:
        if user_org:
            org_global = conn.execute(
                """
                SELECT p.id, p.name, p.elo_1v1, p.pr_score_1v1
                FROM players p
                JOIN contracts ct ON ct.player_id = p.id AND ct.organization_id = ? AND ct.status = 'active'
                WHERE p.career_id = ? AND p.is_user = 0 AND p.organization_id = ?
                  AND COALESCE(ct.camp_auto_enroll, 1) = 1
                ORDER BY p.pr_score_1v1 DESC, p.elo_1v1 DESC
                """,
                (user_org["id"], career_id, user_org["id"]),
            ).fetchall()
            for r in org_global:
                if r["id"] not in seen and len(picked) < need_npc:
                    picked.append(r)
                    seen.add(r["id"])
        top_glob = conn.execute(
            """
            SELECT id, name, elo_1v1, pr_score_1v1 FROM players
            WHERE career_id = ? AND is_user = 0
            ORDER BY pr_score_1v1 DESC, elo_1v1 DESC LIMIT ?
            """,
            (career_id, need_npc + len(seen) + 20),
        ).fetchall()
        for r in top_glob:
            if r["id"] not in seen and len(picked) < need_npc:
                picked.append(r)
                seen.add(r["id"])

    if scope != "regional" and len(picked) < need_npc:
        extras = conn.execute(
            "SELECT id, name, elo_1v1, pr_score_1v1 FROM players WHERE career_id = ? AND is_user = 0 ORDER BY pr_score_1v1 DESC, elo_1v1 DESC LIMIT ?",
            (career_id, target_size),
        ).fetchall()
        for ex in extras:
            if ex["id"] not in seen and len(picked) < need_npc:
                picked.append(ex)
                seen.add(ex["id"])

    total_avail = len(picked) + (1 if user_row else 0)
    actual_size = 8
    while actual_size * 2 <= total_avail and actual_size < target_size:
        actual_size *= 2

    field = list(picked[: (actual_size - 1 if user_row else actual_size)])
    if user_row:
        field.append(user_row)
    field.sort(key=lambda r: (float(r["pr_score_1v1"] or 0.0), int(r["elo_1v1"])), reverse=True)

    conn.executemany(
        "INSERT INTO tournament_entries (tournament_id, seed, player_id, entry_name) VALUES (?, ?, ?, ?)",
        [(tournament_id, seed, p["id"], p["name"]) for seed, p in enumerate(field, start=1)],
    )
    rows = conn.execute(
        "SELECT id, seed FROM tournament_entries WHERE tournament_id = ? ORDER BY seed ASC",
        (tournament_id,),
    ).fetchall()
    return {r["seed"]: r["id"] for r in rows}


def _seed_2v2_entries(
    conn: sqlite3.Connection,
    career: sqlite3.Row,
    tournament_id: int,
    scope: str,
    tier: str,
    target_duos: int,
    active_region: str,
    include_user: bool = True,
) -> dict[int, int]:
    """Selects 2v2 tournament field with strict regional isolation and SEEDS BY OFFICIAL 2v2 POWER RANKING (PR)!"""
    career_id = career["id"]
    user_id = career["user_player_id"]

    user_duo = (
        conn.execute(
            """
            SELECT id, team_name, elo_2v2, pr_score, player1_id, player2_id FROM duos
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
            ORDER BY is_camp_duo DESC, elo_2v2 DESC
            LIMIT 1
            """,
            (career_id, user_id, user_id),
        ).fetchone()
        if include_user
        else None
    )

    need_npc = (target_duos - 1) if user_duo else target_duos

    if scope == "regional":
        order = "RANDOM()" if tier in ("community", "open", "special") else "d.pr_score DESC, d.elo_2v2 DESC"
        duos = list(
            conn.execute(
                f"""
                SELECT d.id, d.team_name, d.elo_2v2, d.pr_score, d.player1_id, d.player2_id
                FROM duos d
                JOIN players p1 ON p1.id = d.player1_id
                JOIN players p2 ON p2.id = d.player2_id
                WHERE d.career_id = ? AND d.is_active = 1
                  AND d.player1_id != ? AND d.player2_id != ?
                  AND (p1.region = ? OR (p1.bootcamp_region = ? AND p1.bootcamp_weeks_remaining > 0))
                  AND (p2.region = ? OR (p2.bootcamp_region = ? AND p2.bootcamp_weeks_remaining > 0))
                ORDER BY {order}
                LIMIT ?
                """,
                (
                    career_id, user_id, user_id,
                    active_region, active_region,
                    active_region, active_region,
                    need_npc * 2,
                ),
            ).fetchall()
        )
    else:
        duos = list(
            conn.execute(
                """
                SELECT d.id, d.team_name, d.elo_2v2, d.pr_score, d.player1_id, d.player2_id FROM duos d
                WHERE d.career_id = ? AND d.is_active = 1
                  AND d.player1_id != ? AND d.player2_id != ?
                ORDER BY d.pr_score DESC, d.elo_2v2 DESC
                LIMIT ?
                """,
                (career_id, user_id, user_id, need_npc * 2),
            ).fetchall()
        )

    used_pids: set[int] = set()
    if user_duo:
        used_pids.update([user_duo["player1_id"], user_duo["player2_id"]])

    # Exclude rested user-ORG members (camp_auto_enroll = 0) & prioritize active ORG Duo Trials / Official ORG Duos!
    picked: list[dict] = []
    user_org = get_user_org_row(conn, career_id)
    if user_org:
        rested_2v2 = conn.execute(
            """
            SELECT player_id FROM contracts
            WHERE career_id = ? AND organization_id = ? AND status = 'active' AND COALESCE(camp_auto_enroll, 1) = 0
            """,
            (career_id, user_org["id"]),
        ).fetchall()
        for rr in rested_2v2:
            used_pids.add(int(rr["player_id"]))

        if scope == "regional":
            org_duos_prio = conn.execute(
                """
                SELECT d.id, d.team_name, d.elo_2v2, d.pr_score, d.player1_id, d.player2_id
                FROM duos d
                JOIN players p1 ON p1.id = d.player1_id
                JOIN players p2 ON p2.id = d.player2_id
                WHERE d.career_id = ? AND d.is_active = 1
                  AND d.player1_id != ? AND d.player2_id != ?
                  AND p1.organization_id = ? AND p2.organization_id = ?
                  AND (p1.region = ? OR (p1.bootcamp_region = ? AND p1.bootcamp_weeks_remaining > 0))
                  AND (p2.region = ? OR (p2.bootcamp_region = ? AND p2.bootcamp_weeks_remaining > 0))
                ORDER BY CASE d.trial_status WHEN 'trial' THEN 0 WHEN 'official' THEN 1 ELSE 2 END, d.elo_2v2 DESC
                """,
                (
                    career_id, user_id, user_id, user_org["id"], user_org["id"],
                    active_region, active_region, active_region, active_region,
                ),
            ).fetchall()
        else:
            org_duos_prio = conn.execute(
                """
                SELECT d.id, d.team_name, d.elo_2v2, d.pr_score, d.player1_id, d.player2_id
                FROM duos d
                JOIN players p1 ON p1.id = d.player1_id
                JOIN players p2 ON p2.id = d.player2_id
                WHERE d.career_id = ? AND d.is_active = 1
                  AND d.player1_id != ? AND d.player2_id != ?
                  AND p1.organization_id = ? AND p2.organization_id = ?
                ORDER BY CASE d.trial_status WHEN 'trial' THEN 0 WHEN 'official' THEN 1 ELSE 2 END, d.elo_2v2 DESC
                """,
                (career_id, user_id, user_id, user_org["id"], user_org["id"]),
            ).fetchall()

        for d in org_duos_prio:
            if d["player1_id"] not in used_pids and d["player2_id"] not in used_pids and len(picked) < need_npc:
                picked.append(
                    {"id": d["id"], "team_name": d["team_name"], "elo_2v2": d["elo_2v2"], "pr_score": float(d["pr_score"] or 0.0)}
                )
                used_pids.update([d["player1_id"], d["player2_id"]])

    for d in duos:
        if d["player1_id"] not in used_pids and d["player2_id"] not in used_pids:
            picked.append(
                {"id": d["id"], "team_name": d["team_name"], "elo_2v2": d["elo_2v2"], "pr_score": float(d["pr_score"] or 0.0)}
            )
            used_pids.update([d["player1_id"], d["player2_id"]])
            if len(picked) >= need_npc:
                break

    if len(picked) < need_npc:
        missing_duos = need_npc - len(picked)
        if scope == "regional":
            solo_pool = conn.execute(
                """
                SELECT id, name, elo_2v2, pr_score_2v2, region FROM players
                WHERE career_id = ? AND is_user = 0
                  AND (region = ? OR (bootcamp_region = ? AND bootcamp_weeks_remaining > 0))
                ORDER BY pr_score_2v2 DESC, elo_1v1 DESC LIMIT ?
                """,
                (career_id, active_region, active_region, missing_duos * 2 + 240),
            ).fetchall()
        else:
            solo_pool = conn.execute(
                """
                SELECT id, name, elo_2v2, pr_score_2v2, region FROM players
                WHERE career_id = ? AND is_user = 0
                ORDER BY pr_score_2v2 DESC, elo_1v1 DESC LIMIT ?
                """,
                (career_id, missing_duos * 2 + 240),
            ).fetchall()

        free_solos = [r for r in solo_pool if r["id"] not in used_pids]
        # Group free solos by region so even global fallback pairings NEVER mix cross-region teammates!
        by_sreg: dict[str, list[sqlite3.Row]] = {}
        for r in free_solos:
            by_sreg.setdefault(active_region if scope == "regional" else str(r["region"]), []).append(r)

        temp_rows = []
        for sreg, spool in by_sreg.items():
            for i in range(0, len(spool) - 1, 2):
                if len(temp_rows) >= missing_duos:
                    break
                a, b = spool[i], spool[i + 1]
                used_pids.update([a["id"], b["id"]])
                avg_e = round((a["elo_2v2"] + b["elo_2v2"]) / 2)
                avg_pr = round((float(a["pr_score_2v2"] or 0.0) + float(b["pr_score_2v2"] or 0.0)) / 2.0, 1)
                temp_rows.append(
                    (
                        career_id, a["id"], b["id"], f"{a['name']} & {b['name']}",
                        sreg,
                        60, avg_e, avg_e, None, 10, 1, 0, 0, avg_pr, 0, career["week"],
                    )
                )
            if len(temp_rows) >= missing_duos:
                break
        if temp_rows:
            cur_max = conn.execute("SELECT COALESCE(MAX(id), 0) FROM duos").fetchone()[0]
            conn.executemany(
                """
                INSERT INTO duos (
                    career_id, player1_id, player2_id, team_name, region,
                    chemistry, elo_2v2, peak_elo_2v2, api_tier,
                    md10_games, md10_completed, wins, losses, pr_score, is_active, formed_week
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                temp_rows,
            )
            new_duos = conn.execute(
                "SELECT id, team_name, elo_2v2, pr_score FROM duos WHERE id > ? ORDER BY id ASC", (cur_max,)
            ).fetchall()
            for nd in new_duos:
                picked.append(
                    {"id": nd["id"], "team_name": nd["team_name"], "elo_2v2": nd["elo_2v2"], "pr_score": float(nd["pr_score"] or 0.0)}
                )

    total_avail = len(picked) + (1 if user_duo else 0)
    actual_size = 8
    while actual_size * 2 <= total_avail and actual_size < target_duos:
        actual_size *= 2

    field = picked[: (actual_size - 1 if user_duo else actual_size)]
    if user_duo:
        field.append(
            {
                "id": user_duo["id"],
                "team_name": user_duo["team_name"],
                "elo_2v2": user_duo["elo_2v2"],
                "pr_score": float(user_duo["pr_score"] or 0.0),
            }
        )
    field.sort(key=lambda d: (float(d["pr_score"] or 0.0), int(d["elo_2v2"])), reverse=True)

    conn.executemany(
        "INSERT INTO tournament_entries (tournament_id, seed, duo_id, entry_name) VALUES (?, ?, ?, ?)",
        [(tournament_id, seed, d["id"], d["team_name"]) for seed, d in enumerate(field, start=1)],
    )
    rows = conn.execute(
        "SELECT id, seed FROM tournament_entries WHERE tournament_id = ? ORDER BY seed ASC",
        (tournament_id,),
    ).fetchall()
    return {r["seed"]: r["id"] for r in rows}


def _seed_3v3_entries(
    conn: sqlite3.Connection,
    career: sqlite3.Row,
    tournament_id: int,
    scope: str,
    tier: str,
    target_trios: int,
    active_region: str,
    include_user: bool = True,
) -> dict[int, int]:
    """
    Selects 3v3 tournament field (Standard 3v3, 3v3 Crew Battle & Brawl World Cup!):
      - For Global Brawl World Cup (`scope == 'global'`, `target_trios == 32`):
        Selects the TOP 4 TRIOS from EACH of 8 competitive regions (8 x 4 = 32 trios)!
      - For Regional 3v3 / Crew Battle: seeds top regional trios by PR!
    """
    career_id = career["id"]
    user_id = career["user_player_id"]

    user_trio = (
        conn.execute(
            """
            SELECT id, team_name, region, elo_3v3, pr_score, player1_id, player2_id, player3_id FROM trios
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
            ORDER BY is_camp_trio DESC, elo_3v3 DESC, id DESC LIMIT 1
            """,
            (career_id, user_id, user_id, user_id),
        ).fetchone()
        if include_user
        else None
    )

    used_pids: set[int] = set()
    if user_trio:
        used_pids.update([user_trio["player1_id"], user_trio["player2_id"], user_trio["player3_id"]])

    # Special Inter-Regional Brawl World Cup Seeding: EXACTLY Top 4 Trios from each of 8 Regions (= 32 trios!)
    if scope == "global" and target_trios >= 32:
        wc_regions = ["BRZ", "US-E", "US-W", "EU", "MENA", "SEA", "AUS", "SAF"]
        if active_region not in wc_regions:
            wc_regions[-1] = active_region
        wc_field: list[dict] = []

        for reg in wc_regions:
            reg_picked: list[dict] = []
            if user_trio and reg == active_region:
                reg_picked.append(
                    {
                        "id": user_trio["id"],
                        "team_name": f"[{reg}] {user_trio['team_name']}" if not str(user_trio["team_name"]).startswith("[") else user_trio["team_name"],
                        "elo_3v3": int(user_trio["elo_3v3"]),
                        "pr_score": float(user_trio["pr_score"] or 0.0),
                    }
                )
            need_reg = 4 - len(reg_picked)
            reg_trios = conn.execute(
                """
                SELECT t.id, t.team_name, t.elo_3v3, t.pr_score, t.player1_id, t.player2_id, t.player3_id
                FROM trios t
                JOIN players p1 ON p1.id = t.player1_id
                JOIN players p2 ON p2.id = t.player2_id
                JOIN players p3 ON p3.id = t.player3_id
                WHERE t.career_id = ? AND t.is_active = 1 AND t.region = ?
                  AND p1.region = ? AND p2.region = ? AND p3.region = ?
                  AND t.player1_id != ? AND t.player2_id != ? AND t.player3_id != ?
                ORDER BY t.pr_score DESC, t.elo_3v3 DESC
                LIMIT 16
                """,
                (career_id, reg, reg, reg, reg, user_id, user_id, user_id),
            ).fetchall()
            for tr in reg_trios:
                if len(reg_picked) >= 4:
                    break
                t_set = {tr["player1_id"], tr["player2_id"], tr["player3_id"]}
                if not (t_set & used_pids):
                    used_pids.update(t_set)
                    reg_picked.append(
                        {
                            "id": tr["id"],
                            "team_name": f"[{reg}] {tr['team_name']}" if not str(tr["team_name"]).startswith("[") else tr["team_name"],
                            "elo_3v3": int(tr["elo_3v3"]),
                            "pr_score": float(tr["pr_score"] or 0.0),
                        }
                    )
            if len(reg_picked) < 4:
                miss_reg = 4 - len(reg_picked)
                solos = conn.execute(
                    """
                    SELECT id, name, elo_1v1, pr_score_1v1 FROM players
                    WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND COALESCE(is_retired, 0) = 0 AND region = ?
                    ORDER BY pr_score_1v1 DESC, overall DESC, elo_1v1 DESC
                    LIMIT ?
                    """,
                    (career_id, reg, miss_reg * 3 + 24),
                ).fetchall()
                free_s = [r for r in solos if r["id"] not in used_pids]
                for i in range(0, min(len(free_s) - 2, miss_reg * 3), 3):
                    a, b, c = free_s[i], free_s[i + 1], free_s[i + 2]
                    used_pids.update([a["id"], b["id"], c["id"]])
                    avg_e = round((a["elo_1v1"] + b["elo_1v1"] + c["elo_1v1"]) / 3.0)
                    avg_pr = round((float(a["pr_score_1v1"] or 0) + float(b["pr_score_1v1"] or 0) + float(c["pr_score_1v1"] or 0)) / 3.0, 1)
                    tname = f"[{reg}] {a['name']} / {b['name']} / {c['name']}"
                    cur_t = conn.execute(
                        """
                        INSERT INTO trios (
                            career_id, player1_id, player2_id, player3_id, team_name, region,
                            chemistry, elo_3v3, peak_elo_3v3, md10_games, md10_completed,
                            wins, losses, pr_score, is_camp_trio, is_active, formed_week
                        ) VALUES (?, ?, ?, ?, ?, ?, 74, ?, ?, 10, 1, 0, 0, ?, 0, 0, ?)
                        """,
                        (career_id, a["id"], b["id"], c["id"], tname, reg, avg_e, avg_e, avg_pr, career["week"]),
                    )
                    reg_picked.append({"id": cur_t.lastrowid, "team_name": tname, "elo_3v3": avg_e, "pr_score": avg_pr})
            wc_field.extend(reg_picked[:4])

        wc_field.sort(key=lambda t: (float(t["pr_score"] or 0.0), int(t["elo_3v3"])), reverse=True)
        wc_field = wc_field[:32]
        conn.executemany(
            "INSERT INTO tournament_entries (tournament_id, seed, trio_id, entry_name) VALUES (?, ?, ?, ?)",
            [(tournament_id, seed, t["id"], t["team_name"]) for seed, t in enumerate(wc_field, start=1)],
        )
        rows = conn.execute(
            "SELECT id, seed FROM tournament_entries WHERE tournament_id = ? ORDER BY seed ASC",
            (tournament_id,),
        ).fetchall()
        return {r["seed"]: r["id"] for r in rows}

    need_npc = (target_trios - 1) if user_trio else target_trios
    if scope == "regional":
        trios_rows = list(
            conn.execute(
                """
                SELECT t.id, t.team_name, t.elo_3v3, t.pr_score, t.player1_id, t.player2_id, t.player3_id
                FROM trios t
                JOIN players p1 ON p1.id = t.player1_id
                JOIN players p2 ON p2.id = t.player2_id
                JOIN players p3 ON p3.id = t.player3_id
                WHERE t.career_id = ? AND t.is_active = 1
                  AND (p1.region = ? OR (p1.bootcamp_region = ? AND p1.bootcamp_weeks_remaining > 0))
                  AND (p2.region = ? OR (p2.bootcamp_region = ? AND p2.bootcamp_weeks_remaining > 0))
                  AND (p3.region = ? OR (p3.bootcamp_region = ? AND p3.bootcamp_weeks_remaining > 0))
                  AND t.player1_id != ? AND t.player2_id != ? AND t.player3_id != ?
                ORDER BY t.pr_score DESC, t.elo_3v3 DESC
                LIMIT ?
                """,
                (
                    career_id,
                    active_region, active_region,
                    active_region, active_region,
                    active_region, active_region,
                    user_id, user_id, user_id,
                    need_npc * 2,
                ),
            ).fetchall()
        )
    else:
        trios_rows = list(
            conn.execute(
                """
                SELECT t.id, t.team_name, t.elo_3v3, t.pr_score, t.player1_id, t.player2_id, t.player3_id
                FROM trios t
                WHERE t.career_id = ? AND t.is_active = 1
                  AND t.player1_id != ? AND t.player2_id != ? AND t.player3_id != ?
                ORDER BY t.pr_score DESC, t.elo_3v3 DESC
                LIMIT ?
                """,
                (career_id, user_id, user_id, user_id, need_npc * 2),
            ).fetchall()
        )

    used_pids: set[int] = set()
    if user_trio:
        used_pids.update([user_trio["player1_id"], user_trio["player2_id"], user_trio["player3_id"]])

    picked: list[dict] = []
    for t in trios_rows:
        t_set = {t["player1_id"], t["player2_id"], t["player3_id"]}
        if not (t_set & used_pids):
            picked.append(
                {"id": t["id"], "team_name": t["team_name"], "elo_3v3": t["elo_3v3"], "pr_score": float(t["pr_score"] or 0.0)}
            )
            used_pids.update(t_set)
            if len(picked) >= need_npc:
                break

    if len(picked) < need_npc:
        missing = need_npc - len(picked)
        solo_pool = conn.execute(
            """
            SELECT id, name, elo_1v1, pr_score_1v1, region FROM players
            WHERE career_id = ? AND is_user = 0 AND (? != 'regional' OR region = ?)
            ORDER BY pr_score_1v1 DESC, elo_1v1 DESC LIMIT ?
            """,
            (career_id, scope, active_region, missing * 3 + 120),
        ).fetchall()
        free_solos = [r for r in solo_pool if r["id"] not in used_pids]
        temp_rows = []
        for i in range(0, min(len(free_solos) - 2, missing * 3), 3):
            a, b, c = free_solos[i], free_solos[i + 1], free_solos[i + 2]
            avg_e = round((a["elo_1v1"] + b["elo_1v1"] + c["elo_1v1"]) / 3.0)
            avg_pr = round((float(a["pr_score_1v1"] or 0) + float(b["pr_score_1v1"] or 0) + float(c["pr_score_1v1"] or 0)) / 3.0, 1)
            temp_rows.append(
                (
                    career_id, a["id"], b["id"], c["id"],
                    f"{a['name']} / {b['name']} / {c['name']}",
                    active_region if scope == "regional" else a["region"],
                    60, avg_e, avg_e, 10, 1, 0, 0, avg_pr, 0, 0, career["week"],
                )
            )
        if temp_rows:
            cur_max = conn.execute("SELECT COALESCE(MAX(id), 0) FROM trios").fetchone()[0]
            conn.executemany(
                """
                INSERT INTO trios (
                    career_id, player1_id, player2_id, player3_id, team_name, region,
                    chemistry, elo_3v3, peak_elo_3v3, md10_games, md10_completed,
                    wins, losses, pr_score, is_camp_trio, is_active, formed_week
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                temp_rows,
            )
            for nt in conn.execute("SELECT id, team_name, elo_3v3, pr_score FROM trios WHERE id > ? ORDER BY id ASC", (cur_max,)).fetchall():
                picked.append(
                    {"id": nt["id"], "team_name": nt["team_name"], "elo_3v3": nt["elo_3v3"], "pr_score": float(nt["pr_score"] or 0.0)}
                )

    total_avail = len(picked) + (1 if user_trio else 0)
    actual_size = 8
    while actual_size * 2 <= total_avail and actual_size < target_trios:
        actual_size *= 2

    field = picked[: (actual_size - 1 if user_trio else actual_size)]
    if user_trio:
        field.append(
            {
                "id": user_trio["id"],
                "team_name": user_trio["team_name"],
                "elo_3v3": user_trio["elo_3v3"],
                "pr_score": float(user_trio["pr_score"] or 0.0),
            }
        )
    field.sort(key=lambda t: (float(t["pr_score"] or 0.0), int(t["elo_3v3"])), reverse=True)

    conn.executemany(
        "INSERT INTO tournament_entries (tournament_id, seed, trio_id, entry_name) VALUES (?, ?, ?, ?)",
        [(tournament_id, seed, t["id"], t["team_name"]) for seed, t in enumerate(field, start=1)],
    )
    rows = conn.execute(
        "SELECT id, seed FROM tournament_entries WHERE tournament_id = ? ORDER BY seed ASC",
        (tournament_id,),
    ).fetchall()
    return {r["seed"]: r["id"] for r in rows}


def _ensure_user_ranked_trio(
    conn: sqlite3.Connection,
    career: sqlite3.Row,
    user: sqlite3.Row,
    trio_id: Optional[int] = None,
) -> sqlite3.Row:
    career_id = career["id"]
    uid = user["id"]
    trow = None
    if trio_id is not None:
        trow = conn.execute(
            """
            SELECT * FROM trios
            WHERE id = ? AND career_id = ? AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
            """,
            (int(trio_id), career_id, uid, uid, uid),
        ).fetchone()
        if trow and not trow["is_active"]:
            conn.execute("UPDATE trios SET is_active = 1 WHERE id = ?", (trow["id"],))
            trow = conn.execute("SELECT * FROM trios WHERE id = ?", (trow["id"],)).fetchone()
    if trow is None:
        trow = conn.execute(
            """
            SELECT * FROM trios
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
            ORDER BY is_camp_trio DESC, id DESC LIMIT 1
            """,
            (career_id, uid, uid, uid),
        ).fetchone()
    if not trow:
        raise ValueError("Você precisa de um Trio 3v3 ativo na aba Trio 3v3 para jogar Ranked 3v3!")

    # Block queueing 3v3 if any partner belongs to another server (unless Bootcamp matches!)
    for pid in (trow["player1_id"], trow["player2_id"], trow["player3_id"]):
        if pid and int(pid) != uid:
            p_row = conn.execute("SELECT * FROM players WHERE id = ?", (pid,)).fetchone()
            if p_row:
                assert_same_active_server(career, p_row)
    return trow


def _ensure_user_ranked_duo(
    conn: sqlite3.Connection,
    career: sqlite3.Row,
    user: sqlite3.Row,
    partner_id: Optional[int] = None,
) -> sqlite3.Row:
    """Resolves the user's selected 2v2 partner duo (Camp Duo by default, OR any extra Ranked partner / Friend with separate ELO!)."""
    career_id = career["id"]
    uid = user["id"]
    active_region = _effective_user_region(career)

    if partner_id is not None and int(partner_id) != uid:
        pid = int(partner_id)
        partner = conn.execute(
            "SELECT * FROM players WHERE id = ? AND career_id = ? AND is_user = 0",
            (pid, career_id),
        ).fetchone()
        if not partner:
            raise ValueError("Parceiro 2v2 não encontrado!")
        assert_same_active_server(career, partner)

        drow = conn.execute(
            """
            SELECT * FROM duos
            WHERE career_id = ?
              AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
            ORDER BY is_active DESC, id DESC LIMIT 1
            """,
            (career_id, uid, pid, pid, uid),
        ).fetchone()
        if drow:
            if not drow["is_active"]:
                conn.execute("UPDATE duos SET is_active = 1 WHERE id = ?", (drow["id"],))
                drow = conn.execute("SELECT * FROM duos WHERE id = ?", (drow["id"],)).fetchone()
            return drow

        # Allow instant Ranked 2v2 pairing with a Friend or Same-ORG teammate (separate new duo starting MD10 at 1500!)
        is_friend = bool(
            conn.execute("SELECT 1 FROM friends WHERE career_id = ? AND player_id = ?", (career_id, pid)).fetchone()
        )
        same_org = bool(user["organization_id"] and user["organization_id"] == partner["organization_id"])
        start_chem = min(94, 56 + (18 if same_org else 0) + (12 if is_friend else 0))
        cur = conn.execute(
            """
            INSERT INTO duos (
                career_id, player1_id, player2_id, team_name, region,
                chemistry, elo_2v2, peak_elo_2v2, api_tier,
                md10_games, md10_completed, wins, losses, is_camp_duo, is_active, formed_week
            ) VALUES (?, ?, ?, ?, ?, ?, 1500, 0, NULL, 0, 0, 0, 0, 0, 1, ?)
            """,
            (career_id, uid, pid, f"{user['name']} & {partner['name']}", active_region, start_chem, career["week"]),
        )
        return conn.execute("SELECT * FROM duos WHERE id = ?", (cur.lastrowid,)).fetchone()

    user_duo = conn.execute(
        """
        SELECT * FROM duos
        WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
        ORDER BY is_camp_duo DESC, id DESC LIMIT 1
        """,
        (career_id, uid, uid),
    ).fetchone()
    if not user_duo:
        raise ValueError("Você precisa de um parceiro 2v2 ativo no Duo Hub para entrar na fila Ranked 2v2!")

    p_id = user_duo["player2_id"] if user_duo["player1_id"] == uid else user_duo["player1_id"]
    p_row = conn.execute("SELECT * FROM players WHERE id = ?", (p_id,)).fetchone()
    if p_row:
        assert_same_active_server(career, p_row)
    return user_duo


def _recent_ranked_opponent_ids(
    conn: sqlite3.Connection,
    career_id: int,
    mode: str,
    limit: int = 4,
) -> set[int]:
    rows = conn.execute(
        """
        SELECT p2_a_id, p2_b_id FROM series
        WHERE career_id = ? AND tournament_id IS NULL AND involves_user = 1 AND mode = ?
        ORDER BY id DESC LIMIT ?
        """,
        (career_id, mode, limit),
    ).fetchall()
    out: set[int] = set()
    for r in rows:
        if r["p2_a_id"]:
            out.add(int(r["p2_a_id"]))
        if r["p2_b_id"]:
            out.add(int(r["p2_b_id"]))
    return out


def create_ranked_series(
    conn: sqlite3.Connection,
    career_id: int,
    mode: str = "1v1",
    best_of: int = 1,
    partner_id: Optional[int] = None,
    trio_id: Optional[int] = None,
    exclude_opp_ids: Optional[set[int]] = None,
    allow_live_api: bool = True,
) -> int:
    """
    Creates a Ranked 1v1, Ranked 2v2 OR Ranked 3v3 match (STRICT Regional Matchmaking + Opponent Diversity!):
      - ALWAYS matches strictly inside `_effective_user_region(career)` (Bootcamp-aware!), NEVER leaking foreign servers!
      - Widens local ELO/MMR band cleanly until >= 8 distinct local opponents exist AND avoids repeating the last 4 opponents!
      - Supports queueing 2v2 with ANY same-server partner / Friend via `partner_id` (each pair keeps its own ELO & MD10!)
      - Supports queueing 3v3 with ANY same-server active Trio via `trio_id`!
    """
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if (career["ranked_matches_this_week"] or 0) >= DAILY_RANKED_LIMIT:
        raise ValueError(f"Limite de {DAILY_RANKED_LIMIT} jogos Ranked por dia atingido. Avance o dia para continuar!")

    user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    active_region = _effective_user_region(career)
    bo = 3 if best_of == 3 else 1
    recent_opps = _recent_ranked_opponent_ids(conn, career_id, mode, limit=4)
    if exclude_opp_ids:
        recent_opps.update(int(x) for x in exclude_opp_ids)

    if mode == "3v3":
        user_trio = _ensure_user_ranked_trio(conn, career, user, trio_id=trio_id)
        u_pids = [user_trio["player1_id"], user_trio["player2_id"], user_trio["player3_id"]]
        partners_3 = [pid for pid in u_pids if pid != user["id"]]
        p1a_id, p1b_id, p1c_id = user["id"], partners_3[0], partners_3[1]
        mmr_rows = conn.execute(
            "SELECT COALESCE(elo_3v3, elo_1v1, 1500) AS e3 FROM players WHERE id IN (?, ?, ?)",
            (p1a_id, p1b_id, p1c_id),
        ).fetchall()
        team_mmr = round(sum(r["e3"] for r in mmr_rows) / max(1, len(mmr_rows)))

        opp_trios: list[sqlite3.Row] = []
        for band in (300, 560, 950):
            opp_trios = conn.execute(
                """
                SELECT t.* FROM trios t
                JOIN players p1 ON p1.id = t.player1_id
                JOIN players p2 ON p2.id = t.player2_id
                JOIN players p3 ON p3.id = t.player3_id
                WHERE t.career_id = ? AND t.is_active = 1 AND t.id != ?
                  AND (p1.region = ? OR (p1.bootcamp_region = ? AND p1.bootcamp_weeks_remaining > 0))
                  AND (p2.region = ? OR (p2.bootcamp_region = ? AND p2.bootcamp_weeks_remaining > 0))
                  AND (p3.region = ? OR (p3.bootcamp_region = ? AND p3.bootcamp_weeks_remaining > 0))
                  AND t.player1_id NOT IN (?, ?, ?) AND t.player2_id NOT IN (?, ?, ?) AND t.player3_id NOT IN (?, ?, ?)
                  AND t.elo_3v3 BETWEEN ? AND ?
                ORDER BY RANDOM() LIMIT 18
                """,
                (
                    career_id, user_trio["id"],
                    active_region, active_region,
                    active_region, active_region,
                    active_region, active_region,
                    p1a_id, p1b_id, p1c_id, p1a_id, p1b_id, p1c_id, p1a_id, p1b_id, p1c_id,
                    team_mmr - band, team_mmr + band,
                ),
            ).fetchall()
            if len(opp_trios) >= 6:
                break
        if len(opp_trios) < 4:
            opp_trios = conn.execute(
                """
                SELECT t.* FROM trios t
                JOIN players p1 ON p1.id = t.player1_id
                JOIN players p2 ON p2.id = t.player2_id
                JOIN players p3 ON p3.id = t.player3_id
                WHERE t.career_id = ? AND t.is_active = 1 AND t.id != ?
                  AND (p1.region = ? OR (p1.bootcamp_region = ? AND p1.bootcamp_weeks_remaining > 0))
                  AND (p2.region = ? OR (p2.bootcamp_region = ? AND p2.bootcamp_weeks_remaining > 0))
                  AND (p3.region = ? OR (p3.bootcamp_region = ? AND p3.bootcamp_weeks_remaining > 0))
                  AND t.player1_id NOT IN (?, ?, ?) AND t.player2_id NOT IN (?, ?, ?) AND t.player3_id NOT IN (?, ?, ?)
                ORDER BY ABS(t.elo_3v3 - ?) ASC LIMIT 16
                """,
                (
                    career_id, user_trio["id"],
                    active_region, active_region,
                    active_region, active_region,
                    active_region, active_region,
                    p1a_id, p1b_id, p1c_id, p1a_id, p1b_id, p1c_id, p1a_id, p1b_id, p1c_id,
                    team_mmr,
                ),
            ).fetchall()
        if not opp_trios:
            # Local-only pickup trio if active_region has 0 pre-built trios
            loc_3 = conn.execute(
                """
                SELECT id FROM players
                WHERE career_id = ? AND is_user = 0
                  AND (region = ? OR (bootcamp_region = ? AND bootcamp_weeks_remaining > 0))
                  AND id NOT IN (?, ?, ?)
                ORDER BY ABS(elo_1v1 - ?) ASC LIMIT 3
                """,
                (career_id, active_region, active_region, p1a_id, p1b_id, p1c_id, team_mmr),
            ).fetchall()
            if len(loc_3) == 3:
                opp_trios = [{"player1_id": loc_3[0]["id"], "player2_id": loc_3[1]["id"], "player3_id": loc_3[2]["id"]}]

        fresh_trios = [t for t in opp_trios if int(t["player1_id"]) not in recent_opps]
        chosen_trio = random.choice(fresh_trios or opp_trios)
        md10_tag = f" • MD10 ({user_trio['md10_games'] + 1}/10)" if not user_trio["md10_completed"] else ""
        label = f"Ranked 3v3{' (MD3)' if bo == 3 else ''}{md10_tag}"
        cur = conn.execute(
            """
            INSERT INTO series (
                tournament_id, career_id, mode, bracket_section, round_num,
                match_order, round_label, best_of,
                p1_a_id, p1_b_id, p1_c_id, p2_a_id, p2_b_id, p2_c_id, status, involves_user
            ) VALUES (NULL, ?, '3v3', 'ranked', 1, 1, ?, ?, ?, ?, ?, ?, ?, ?, 'ready', 1)
            """,
            (
                career_id, label, bo,
                p1a_id, p1b_id, p1c_id,
                chosen_trio["player1_id"], chosen_trio["player2_id"], chosen_trio["player3_id"],
            ),
        )
    elif mode == "2v2":
        user_duo = _ensure_user_ranked_duo(conn, career, user, partner_id=partner_id)
        p_id = user_duo["player2_id"] if user_duo["player1_id"] == user["id"] else user_duo["player1_id"]
        from app.engine.relationships import is_player_zattana, unlock_zattana_duo_potential
        if is_player_zattana(conn, career_id, p_id):
            unlock_zattana_duo_potential(conn, career_id, player_id=p_id)
        partner = conn.execute(
            "SELECT id, COALESCE(elo_2v2_individual, elo_2v2, 1500) AS ind2 FROM players WHERE id = ?",
            (p_id,),
        ).fetchone()
        user_ind2 = int(user["elo_2v2_individual"] or user["elo_2v2"] or 1500)
        part_ind2 = int(partner["ind2"]) if partner else 1500
        team_mmr = round((user_ind2 + part_ind2) / 2.0)

        opp_duos: list[sqlite3.Row] = []
        for band in (280, 500, 880):
            opp_duos = conn.execute(
                """
                SELECT d.*,
                       (COALESCE(p1.elo_2v2_individual, p1.elo_2v2, 1500) + COALESCE(p2.elo_2v2_individual, p2.elo_2v2, 1500)) / 2.0 AS opp_mmr
                FROM duos d
                JOIN players p1 ON p1.id = d.player1_id
                JOIN players p2 ON p2.id = d.player2_id
                WHERE d.career_id = ? AND d.is_active = 1 AND d.id != ?
                  AND (p1.region = ? OR (p1.bootcamp_region = ? AND p1.bootcamp_weeks_remaining > 0))
                  AND (p2.region = ? OR (p2.bootcamp_region = ? AND p2.bootcamp_weeks_remaining > 0))
                  AND d.player1_id NOT IN (?, ?) AND d.player2_id NOT IN (?, ?)
                  AND ((COALESCE(p1.elo_2v2_individual, p1.elo_2v2, 1500) + COALESCE(p2.elo_2v2_individual, p2.elo_2v2, 1500)) / 2.0) BETWEEN ? AND ?
                ORDER BY RANDOM() LIMIT 20
                """,
                (
                    career_id, user_duo["id"],
                    active_region, active_region, active_region, active_region,
                    user["id"], p_id, user["id"], p_id,
                    team_mmr - band, team_mmr + band,
                ),
            ).fetchall()
            if len(opp_duos) >= 8:
                break
        if len(opp_duos) < 6:
            opp_duos = conn.execute(
                """
                SELECT d.*
                FROM duos d
                JOIN players p1 ON p1.id = d.player1_id
                JOIN players p2 ON p2.id = d.player2_id
                WHERE d.career_id = ? AND d.is_active = 1 AND d.id != ?
                  AND (p1.region = ? OR (p1.bootcamp_region = ? AND p1.bootcamp_weeks_remaining > 0))
                  AND (p2.region = ? OR (p2.bootcamp_region = ? AND p2.bootcamp_weeks_remaining > 0))
                  AND d.player1_id NOT IN (?, ?) AND d.player2_id NOT IN (?, ?)
                ORDER BY ABS(((COALESCE(p1.elo_2v2_individual, p1.elo_2v2, 1500) + COALESCE(p2.elo_2v2_individual, p2.elo_2v2, 1500)) / 2.0) - ?) ASC
                LIMIT 20
                """,
                (
                    career_id, user_duo["id"],
                    active_region, active_region, active_region, active_region,
                    user["id"], p_id, user["id"], p_id,
                    team_mmr,
                ),
            ).fetchall()
        if not opp_duos:
            loc_2 = conn.execute(
                """
                SELECT id FROM players
                WHERE career_id = ? AND is_user = 0
                  AND (region = ? OR (bootcamp_region = ? AND bootcamp_weeks_remaining > 0))
                  AND id NOT IN (?, ?)
                ORDER BY ABS(elo_1v1 - ?) ASC LIMIT 2
                """,
                (career_id, active_region, active_region, user["id"], p_id, team_mmr),
            ).fetchall()
            if len(loc_2) == 2:
                opp_duos = [{"player1_id": loc_2[0]["id"], "player2_id": loc_2[1]["id"]}]

        fresh_duos = [
            d for d in opp_duos
            if int(d["player1_id"]) not in recent_opps and int(d["player2_id"]) not in recent_opps
        ]
        chosen_duo = random.choice(fresh_duos or opp_duos)
        md10_tag = f" • MD10 ({user_duo['md10_games'] + 1}/10)" if not user_duo["md10_completed"] else ""
        label = f"Ranked 2v2{' (MD3)' if bo == 3 else ''}{md10_tag}"

        cur = conn.execute(
            """
            INSERT INTO series (
                tournament_id, career_id, mode, bracket_section, round_num,
                match_order, round_label, best_of,
                p1_a_id, p1_b_id, p2_a_id, p2_b_id, status, involves_user
            ) VALUES (NULL, ?, '2v2', 'ranked', 1, 1, ?, ?, ?, ?, ?, ?, 'ready', 1)
            """,
            (career_id, label, bo, user["id"], p_id, chosen_duo["player1_id"], chosen_duo["player2_id"]),
        )
    else:
        candidates: list[sqlite3.Row] = []
        for band in (240, 460, 820):
            candidates = conn.execute(
                """
                SELECT * FROM players
                WHERE career_id = ? AND is_user = 0
                  AND (region = ? OR (bootcamp_region = ? AND bootcamp_weeks_remaining > 0))
                  AND elo_1v1 BETWEEN ? AND ?
                ORDER BY RANDOM() LIMIT 24
                """,
                (career_id, active_region, active_region, user["elo_1v1"] - band, user["elo_1v1"] + band),
            ).fetchall()
            if len(candidates) >= 8:
                break
        if len(candidates) < 6:
            candidates = conn.execute(
                """
                SELECT * FROM players
                WHERE career_id = ? AND is_user = 0
                  AND (region = ? OR (bootcamp_region = ? AND bootcamp_weeks_remaining > 0))
                ORDER BY ABS(elo_1v1 - ?) ASC LIMIT 20
                """,
                (career_id, active_region, active_region, user["elo_1v1"]),
            ).fetchall()
        if not candidates:
            candidates = conn.execute(
                "SELECT * FROM players WHERE career_id = ? AND is_user = 0 ORDER BY ABS(elo_1v1 - ?) ASC LIMIT 10",
                (career_id, user["elo_1v1"]),
            ).fetchall()

        fresh_cands = [c for c in candidates if int(c["id"]) not in recent_opps]
        chosen = random.choice(fresh_cands or candidates)
        if allow_live_api and chosen["brawlhalla_id"] and not chosen["stats_enriched"]:
            live_legs = fetch_single_player_legend_sync(chosen["brawlhalla_id"])
            if live_legs:
                m_leg, s_leg = live_legs
                info = get_legend_info(m_leg)
                conn.execute(
                    "UPDATE players SET main_legend = ?, secondary_legend = ?, weapon1 = ?, weapon2 = ?, stats_enriched = 1 WHERE id = ?",
                    (m_leg, s_leg, info.weapon1, info.weapon2, chosen["id"]),
                )

        md10_1v1_tag = (
            f" • MD10 ({int(career['md10_1v1_games'] or 0) + 1}/10)"
            if not int(career["md10_1v1_completed"] or 0)
            else ""
        )
        label = f"Ranked 1v1{' (MD3)' if bo == 3 else ''}{md10_1v1_tag}"
        cur = conn.execute(
            """
            INSERT INTO series (
                tournament_id, career_id, mode, bracket_section, round_num,
                match_order, round_label, best_of,
                p1_a_id, p2_a_id, status, involves_user
            ) VALUES (NULL, ?, '1v1', 'ranked', 1, 1, ?, ?, ?, ?, 'ready', 1)
            """,
            (career_id, label, bo, user["id"], chosen["id"]),
        )

    return cur.lastrowid


def spam_ranked_session(
    conn: sqlite3.Connection,
    career_id: int,
    mode: str = "1v1",
    partner_id: Optional[int] = None,
    count: Optional[int] = None,
    trio_id: Optional[int] = None,
) -> dict:
    """
    "Spammar Ranked": simulates the ENTIRE remaining daily Ranked limit (or `count`) in a single fast batch (<0.4s!)
    for 1v1, 2v2 OR 3v3 — with strict regional matching and rolling opponent diversity!
    """
    from collections import deque
    from app.data.legends import legend_portrait_url
    from app.engine.brackets import record_game_and_advance
    from app.engine.ranks import format_tagged_name
    from app.engine.simulator import simulate_single_game

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    used = int(career["ranked_matches_this_week"] or 0)
    remaining = max(0, DAILY_RANKED_LIMIT - used)
    if remaining <= 0:
        raise ValueError(f"Limite diário de {DAILY_RANKED_LIMIT} jogos Ranked já atingido hoje! Avance o dia para spammar novamente.")

    to_play = remaining if count is None else max(1, min(remaining, int(count)))
    uid = career["user_player_id"]
    u_start = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
    duo_before = None
    trio_before = None
    if mode == "3v3":
        trio_before = _ensure_user_ranked_trio(conn, career, u_start, trio_id=trio_id)
        elo_before = int(trio_before["elo_3v3"])
    elif mode == "2v2":
        duo_before = _ensure_user_ranked_duo(conn, career, u_start, partner_id=partner_id)
        elo_before = int(duo_before["elo_2v2"])
    else:
        elo_before = int(u_start["elo_1v1"])
    ind2_before = int(u_start["elo_2v2_individual"] or u_start["elo_2v2"] or 1500)

    rng = random.Random()
    matches_out: list[dict] = []
    wins_cnt = 0
    losses_cnt = 0
    total_dmg_dealt = 0.0
    total_dmg_taken = 0.0
    total_kos = 0
    total_falls = 0
    last_leg_xp = None
    recent_opps: deque[int] = deque(maxlen=5)

    for idx in range(1, to_play + 1):
        sid = create_ranked_series(
            conn,
            career_id,
            mode=mode,
            best_of=1,
            partner_id=partner_id,
            trio_id=trio_id,
            exclude_opp_ids=set(recent_opps),
            allow_live_api=False,
        )
        s_row = conn.execute("SELECT * FROM series WHERE id = ?", (sid,)).fetchone()
        if s_row and s_row["p2_a_id"]:
            recent_opps.append(int(s_row["p2_a_id"]))
        if s_row and s_row["p2_b_id"]:
            recent_opps.append(int(s_row["p2_b_id"]))
        sim = simulate_single_game(conn, s_row, 1, user_energy=int(career["energy"] or 85), rng=rng)
        res = record_game_and_advance(
            conn=conn,
            series_id=sid,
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
        won = res["series_winner"] == 1
        if won:
            wins_cnt += 1
        else:
            losses_cnt += 1
        total_dmg_dealt += float(sim.user_damage_dealt)
        total_dmg_taken += float(sim.user_damage_taken)
        total_kos += int(sim.user_kos)
        total_falls += int(sim.user_falls)
        if res.get("legend_xp"):
            last_leg_xp = res["legend_xp"]

        p2c_val = s_row["p2_c_id"] if "p2_c_id" in s_row.keys() else None
        opp_ids = [x for x in (s_row["p2_a_id"], s_row["p2_b_id"], p2c_val) if x]
        opp_rows = conn.execute(
            f"""
            SELECT p.id, p.name, p.elo_1v1, p.main_legend, p.equipped_skin_id, o.name AS org_name, o.tag AS org_tag
            FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE p.id IN ({','.join('?' * len(opp_ids))})
            """,
            opp_ids,
        ).fetchall()
        sep = " / " if mode == "3v3" else " & "
        opp_label = sep.join(format_tagged_name(o["name"], o["org_name"], o["org_tag"]) for o in opp_rows) if opp_rows else "Adversário"
        from app.data.skins import resolve_player_portrait
        opp_leg_eff = sim.p2_a_legend or (opp_rows[0]["main_legend"] if opp_rows else "Orion")
        opp_portrait = resolve_player_portrait(opp_leg_eff, opp_rows[0]["equipped_skin_id"] if opp_rows else None)
        opp_elo = opp_rows[0]["elo_1v1"] if opp_rows else 1500

        user_ind2_entry = None
        if mode == "2v2" and res.get("post_match_2v2_individual"):
            user_ind2_entry = next((x for x in res["post_match_2v2_individual"] if x["is_user"]), None)

        matches_out.append(
            {
                "index": idx,
                "series_id": sid,
                "won": won,
                "opponent_id": opp_ids[0] if opp_ids else None,
                "opponent_label": opp_label,
                "opponent_elo": opp_elo,
                "opponent_legend": sim.p2_a_legend,
                "opponent_portrait": opp_portrait,
                "user_legend": sim.p1_a_legend,
                "map_name": sim.map_name,
                "stocks_remaining": sim.stocks_remaining,
                "damage_dealt": round(sim.user_damage_dealt),
                "damage_taken": round(sim.user_damage_taken),
                "kos": sim.user_kos,
                "falls": sim.user_falls,
                "elo_delta": int(res["elo_delta_user"] or 0),
                "md10_games": res.get("md10_games") if mode in ("2v2", "3v3") else res.get("md10_1v1_games"),
                "md10_just_completed": bool(res.get("md10_just_completed") or res.get("md10_1v1_just_completed")),
                "player_stats": sim.player_stats,
                "post_match_2v2_individual": res.get("post_match_2v2_individual"),
                "user_ind2_after": user_ind2_entry["elo_after"] if user_ind2_entry else None,
                "user_ind2_delta": user_ind2_entry["delta"] if user_ind2_entry else None,
            }
        )

    u_after = conn.execute("SELECT elo_1v1, COALESCE(elo_2v2_individual, elo_2v2, 1500) AS ind2 FROM players WHERE id = ?", (uid,)).fetchone()
    if mode == "3v3" and trio_before:
        trio_after = conn.execute("SELECT elo_3v3, team_name, md10_games, md10_completed FROM trios WHERE id = ?", (trio_before["id"],)).fetchone()
        elo_after = int(trio_after["elo_3v3"])
        team_name = trio_after["team_name"]
    elif mode == "2v2" and duo_before:
        duo_after = conn.execute("SELECT elo_2v2, team_name, md10_games, md10_completed FROM duos WHERE id = ?", (duo_before["id"],)).fetchone()
        elo_after = int(duo_after["elo_2v2"])
        team_name = duo_after["team_name"]
    else:
        elo_after = int(u_after["elo_1v1"])
        team_name = None
    ind2_after = int(u_after["ind2"])

    return {
        "mode": mode,
        "team_name": team_name,
        "games_played": len(matches_out),
        "wins": wins_cnt,
        "losses": losses_cnt,
        "elo_before": elo_before,
        "elo_after": elo_after,
        "total_elo_delta": elo_after - elo_before,
        "ind2_before": ind2_before if mode == "2v2" else None,
        "ind2_after": ind2_after if mode == "2v2" else None,
        "ind2_delta": (ind2_after - ind2_before) if mode == "2v2" else None,
        "total_damage_dealt": round(total_dmg_dealt),
        "total_damage_taken": round(total_dmg_taken),
        "total_kos": total_kos,
        "total_falls": total_falls,
        "legend_xp": last_leg_xp,
        "matches": matches_out,
    }


def _spawn_rematch_series(conn: sqlite3.Connection, orig: sqlite3.Row) -> int:
    default_lbl = "Ranked 3v3" if orig["mode"] == "3v3" else ("Ranked 2v2" if orig["mode"] == "2v2" else "Ranked 1v1")
    base_label = (orig["round_label"] or default_lbl).replace(" • REVANCHE", "")
    new_label = f"{base_label} • REVANCHE"
    p1c = orig["p1_c_id"] if "p1_c_id" in orig.keys() else None
    p2c = orig["p2_c_id"] if "p2_c_id" in orig.keys() else None
    cur = conn.execute(
        """
        INSERT INTO series (
            tournament_id, career_id, mode, bracket_section, round_num,
            match_order, round_label, best_of,
            p1_a_id, p1_b_id, p1_c_id, p2_a_id, p2_b_id, p2_c_id, status, involves_user, is_rematch
        ) VALUES (NULL, ?, ?, 'ranked', 1, 1, ?, ?, ?, ?, ?, ?, ?, ?, 'ready', 1, 1)
        """,
        (
            orig["career_id"], orig["mode"], new_label, orig["best_of"],
            orig["p1_a_id"], orig["p1_b_id"], p1c, orig["p2_a_id"], orig["p2_b_id"], p2c,
        ),
    )
    new_sid = cur.lastrowid
    conn.execute(
        "UPDATE series SET rematch_status = 'accepted', rematch_series_id = ? WHERE id = ?",
        (new_sid, orig["id"]),
    )
    return new_sid


def request_ranked_rematch(
    conn: sqlite3.Connection,
    career_id: int,
    series_id: int,
    force_accept: Optional[bool] = None,
) -> dict:
    """Player calls their Ranked opponent for a Rematch — opponent accepts or declines realistically!"""
    career = conn.execute("SELECT user_player_id, ranked_matches_this_week FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    if (career["ranked_matches_this_week"] or 0) >= DAILY_RANKED_LIMIT:
        raise ValueError(f"Limite de {DAILY_RANKED_LIMIT} jogos Ranked por dia atingido. Avance o dia para continuar!")

    orig = conn.execute("SELECT * FROM series WHERE id = ? AND career_id = ?", (series_id, career_id)).fetchone()
    if not orig or orig["tournament_id"] is not None:
        raise ValueError("Revanche só está disponível para partidas Ranked!")
    if orig["status"] != "completed":
        raise ValueError("Finalize a partida antes de pedir Revanche!")
    if orig["rematch_series_id"]:
        return {"accepted": True, "rematch_series_id": orig["rematch_series_id"], "message": "Revanche já criada!"}
    if orig["rematch_status"] == "declined":
        raise ValueError("O adversário já recusou a revanche nesta partida.")

    uid = career["user_player_id"]
    user_side = 1 if (orig["p1_a_id"] == uid or orig["p1_b_id"] == uid) else 2
    user_won = orig["winner_side"] == user_side
    opp_id = orig["p2_a_id"] if user_side == 1 else orig["p1_a_id"]
    opp = conn.execute("SELECT name FROM players WHERE id = ?", (opp_id,)).fetchone()
    opp_name = opp["name"] if opp else "Adversário"

    if orig["rematch_status"] == "ai_pending":
        accepted = True
    elif force_accept is not None:
        accepted = force_accept
    else:
        close = abs(orig["score1"] - orig["score2"]) == 1
        chance = 0.80 if user_won else (0.72 if close else 0.58)
        accepted = random.random() < chance

    if not accepted:
        conn.execute("UPDATE series SET rematch_status = 'declined' WHERE id = ?", (series_id,))
        return {
            "accepted": False,
            "rematch_series_id": None,
            "message": f"{opp_name} recusou o pedido de revanche e saiu do lobby.",
        }

    new_sid = _spawn_rematch_series(conn, orig)
    return {
        "accepted": True,
        "rematch_series_id": new_sid,
        "message": f"{opp_name} aceitou sua REVANCHE! Nova partida pronta.",
    }


def respond_ai_rematch(conn: sqlite3.Connection, career_id: int, series_id: int, accept: bool) -> dict:
    """Player accepts or declines an incoming AI Rematch challenge after a Ranked match!"""
    career = conn.execute("SELECT user_player_id, ranked_matches_this_week FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")

    orig = conn.execute("SELECT * FROM series WHERE id = ? AND career_id = ?", (series_id, career_id)).fetchone()
    if not orig or orig["tournament_id"] is not None:
        raise ValueError("Série Ranked não encontrada")
    if orig["rematch_status"] != "ai_pending":
        raise ValueError("Não há um convite de revanche pendente para esta partida.")

    if not accept:
        conn.execute("UPDATE series SET rematch_status = 'declined' WHERE id = ?", (series_id,))
        return {"accepted": False, "rematch_series_id": None, "message": "Você recusou o pedido de revanche."}

    if (career["ranked_matches_this_week"] or 0) >= DAILY_RANKED_LIMIT:
        raise ValueError(f"Limite de {DAILY_RANKED_LIMIT} jogos Ranked por dia atingido!")

    new_sid = _spawn_rematch_series(conn, orig)
    return {
        "accepted": True,
        "rematch_series_id": new_sid,
        "message": "REVANCHE ACEITA! Adversário pronto no lobby.",
    }


def _settle_monday_personal_income(
    conn: sqlite3.Connection,
    career_id: int,
    user_id: int,
    season: int,
    week: int,
    iso_date: str,
    now: str,
) -> float:
    weekly_income = 0.0
    contract = conn.execute(
        "SELECT * FROM contracts WHERE career_id = ? AND player_id = ? AND status = 'active' LIMIT 1",
        (career_id, user_id),
    ).fetchone()
    if contract:
        weekly_income += float(contract["weekly_salary"])
        rem = int(contract["weeks_remaining"]) - 1
        if rem <= 0:
            conn.execute("UPDATE contracts SET weeks_remaining = 0, status = 'expired' WHERE id = ?", (contract["id"],))
            conn.execute("UPDATE players SET organization_id = NULL WHERE id = ?", (user_id,))
            conn.execute(
                """
                INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                VALUES (?, ?, ?, ?, 'news', 'Contrato encerrado', 'Seu contrato chegou ao fim. Você agora é Free Agent.', '{}', 'unread', ?)
                """,
                (career_id, season, week, iso_date, now),
            )
        else:
            conn.execute("UPDATE contracts SET weeks_remaining = ? WHERE id = ?", (rem, contract["id"]))

    active_sponsors = conn.execute(
        "SELECT * FROM sponsors WHERE career_id = ? AND is_active = 1", (career_id,)
    ).fetchall()
    has_legacy = conn.execute(
        "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'valhalla_legacy_institute' AND purchased = 1",
        (career_id,),
    ).fetchone()
    sponsor_mult = 1.25 if has_legacy else 1.0
    for sp in active_sponsors:
        weekly_income += round(float(sp["weekly_payout"]) * sponsor_mult, 2)
        rem = int(sp["weeks_remaining"]) - 1
        if rem <= 0:
            conn.execute("UPDATE sponsors SET is_active = 0, weeks_remaining = 0 WHERE id = ?", (sp["id"],))
        else:
            conn.execute("UPDATE sponsors SET weeks_remaining = ? WHERE id = ?", (rem, sp["id"]))

    if weekly_income > 0:
        conn.execute(
            "UPDATE careers SET cash = ROUND(cash + ?, 2) WHERE id = ?",
            (round(weekly_income, 2), career_id),
        )
    return round(weekly_income, 2)


def advance_day(
    conn: sqlite3.Connection,
    career_id: int,
    days: int = 1,
    skip_to_event: bool = False,
    target_date: Optional[str] = None,
) -> dict:
    """
    Core Daily Calendar Progression Engine!
    Advances day-by-day (1 day, 7 days, skip straight to next tournament, or jump to target_date):
      - ALWAYS blocks before moving if any mandatory Camp Invite is unanswered OR any tournament match is still open!
      - Stops IMMEDIATELY on the exact day a scheduled Tournament Invite arrives so you never skip past a Camp!
      - Mondays trigger weekly payroll/sponsors/ORG settlement + full Living World tick + contract/bootcamp countdown!
      - Tue-Sun trigger ultra-fast daily micro ladder ticks!
      - Jan 1 triggers Season Rollover (2026 -> 2027 -> 2028...)!
    """
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    user_id = career["user_player_id"]

    # 1. Block if any mandatory Camp Invite is pending in Inbox
    pending_invites = conn.execute(
        """
        SELECT id, title FROM inbox_messages
        WHERE career_id = ? AND category = 'tournament_invite'
          AND status IN ('unread', 'read')
        """,
        (career_id,),
    ).fetchall()
    if pending_invites:
        titles = ", ".join(r["title"] for r in pending_invites[:2])
        raise ValueError(
            f"Você precisa Aceitar ou Recusar os convites de Campeonato nos E-mails antes de avançar o dia! ({titles})"
        )

    # 2. Block if user still has an active tournament match waiting to be played (ignoring BCX Finals locked for Sunday!)
    from app.engine.brackets import bcx_day_phase_limit, compute_series_phase
    pending_user_rows = conn.execute(
        """
        SELECT s.id, s.bracket_section, s.round_num, s.round_label,
               t.id AS tid, t.name, t.tier, t.mode, t.format, t.bracket_size, t.bcx_stage
        FROM series s
        JOIN tournaments t ON t.id = s.tournament_id
        WHERE s.career_id = ? AND s.involves_user = 1
          AND s.status IN ('ready', 'in_progress')
          AND t.status != 'completed'
        """,
        (career_id,),
    ).fetchall()
    for pu in pending_user_rows:
        bcx_lim = bcx_day_phase_limit(pu)
        if bcx_lim is not None:
            p_seq = compute_series_phase(pu["format"], int(pu["bracket_size"] or 16), pu["bracket_section"], pu["round_num"])
            if p_seq > bcx_lim:
                continue  # Locked until BCX Championship Sunday!
        raise ValueError(
            f"Você ainda tem uma partida ativa em {pu['name']} ({pu['round_label']}). Jogue ou simule antes de avançar!"
        )

    # Auto-finish any CPU-only / user-eliminated brackets still marked in_progress (BCX locked brackets stop cleanly at Top 4 / Top 8!)
    open_tournaments = conn.execute(
        "SELECT id FROM tournaments WHERE career_id = ? AND status = 'in_progress'",
        (career_id,),
    ).fetchall()
    for t in open_tournaments:
        auto_simulate_cpu_series(conn, t["id"], mode="all")

    curr_d = parse_iso_date(career["career_date"], career["season"], career["week"])
    active_region = _effective_user_region(career)

    # Determine target step count
    if target_date:
        t_d = parse_iso_date(target_date)
        if t_d <= curr_d:
            raise ValueError("Selecione uma data futura no calendário para simular!")
        max_steps = min(120, (t_d - curr_d).days)
    elif skip_to_event:
        tomorrow = curr_d + timedelta(days=1)
        upcoming = get_next_upcoming_events(tomorrow.isoformat(), active_region, limit=1)
        if upcoming:
            ev_d = date.fromisoformat(upcoming[0]["date"])
            max_steps = min(120, max(1, (ev_d - curr_d).days))
        else:
            max_steps = 7
    else:
        max_steps = max(1, min(60, int(days)))

    psych = conn.execute(
        "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'sports_psychologist' AND purchased = 1",
        (career_id,),
    ).fetchone()
    ergo = conn.execute(
        "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'ergonomic_chair_setup' AND purchased = 1",
        (career_id,),
    ).fetchone()
    luxury = conn.execute(
        "SELECT 1 FROM upgrades WHERE career_id = ? AND code IN ('luxury_penthouse', 'luxury_gaming_house') AND purchased = 1",
        (career_id,),
    ).fetchone()
    from app.engine.relationships import (
        get_zattana_energy_bonus,
        maybe_trigger_proactive_messages,
        progress_secret_duo_growth,
    )
    z_energy_bonus = get_zattana_energy_bonus(conn, career_id)["daily_bonus"]
    daily_energy_rec = 10 + (2 if ergo else 0) + (3 if psych else 0) + (5 if luxury else 0) + z_energy_bonus

    now = datetime.now().isoformat(timespec="seconds")
    rng = random.Random()

    days_advanced = 0
    mondays_settled = 0
    total_weekly_income = 0.0
    total_org_net = 0.0
    season_rolled = False
    ranked_reset_info = None
    invites_sent: list[dict] = []
    stopped_reason = "completed"
    agg_world_sim = {
        "players_simulated": 0,
        "games_1v1": 0,
        "duos_simulated": 0,
        "evolved_npcs": 0,
        "signings": 0,
        "new_orgs": 0,
    }

    for step in range(1, max_steps + 1):
        next_d = curr_d + timedelta(days=1)
        iso_str = next_d.isoformat()
        new_season, new_week = date_to_season_week(next_d)

        # Year rollover (Dec 31 -> Jan 1)
        if next_d.year > curr_d.year:
            season_rolled = True
            conn.execute(
                "UPDATE players SET circuit_points_1v1 = 0, circuit_points_2v2 = 0, circuit_points_3v3 = 0 WHERE career_id = ?",
                (career_id,),
            )
            conn.execute("UPDATE duos SET circuit_points = 0 WHERE career_id = ?", (career_id,))
            conn.execute("UPDATE trios SET circuit_points = 0 WHERE career_id = ?", (career_id,))
            conn.execute(
                """
                INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                VALUES (?, ?, 1, ?, ?, ?, 'SEASON', ?)
                """,
                (
                    career_id,
                    new_season,
                    iso_str,
                    f"Feliz {next_d.year}! Temporada {new_season} do Pro Brawlhalla Circuit aberta!",
                    f"Calendário oficial {next_d.year} liberado — Circuit Points zerados na corrida rumo ao Midseason LAN e BCX {next_d.year}!",
                    now,
                ),
            )
            # Annual Generation Cycle: age +1, Veteran Retirements -> Hall of Fame, & 20 Newgen Prodigies!
            from app.engine.longevity import run_annual_generation_cycle
            run_annual_generation_cycle(
                conn, career_id, next_d.year, iso_str, new_season, 1, active_region=active_region, rng=rng, now=now
            )

        # Daily advance + daily training & daily ranked cap reset + passive daily energy recovery
        conn.execute(
            """
            UPDATE careers
            SET career_date = ?, season = ?, week = ?,
                energy = MIN(100, energy + ?),
                training_done_this_week = 0,
                ranked_matches_this_week = 0,
                updated_at = ?
            WHERE id = ?
            """,
            (iso_str, new_season, new_week, daily_energy_rec, now, career_id),
        )
        days_advanced += 1
        curr_d = next_d

        # Refresh active region (in case a Monday bootcamp just expired)
        fresh_c = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
        active_region = _effective_user_region(fresh_c)

        # Semi-Annual Ranked Split Reset (Every 6 months: Post-Midseason Jun 16 & Post-BCX Nov 18)!
        reset_key = None
        reset_label = None
        if next_d.month == 6 and next_d.day >= 16:
            reset_key = f"{next_d.year}-midseason"
            reset_label = f"Pós-Midseason {next_d.year}"
        elif next_d.month == 11 and next_d.day >= 18:
            reset_key = f"{next_d.year}-bcx"
            reset_label = f"Pós-BCX {next_d.year}"
        if reset_key and fresh_c["last_ranked_reset_key"] != reset_key:
            ranked_reset_info = perform_ranked_split_reset(
                conn, career_id, reset_key, reset_label, iso_str, new_season, new_week, now
            )

        # Post-BCX Off-Season Roster Shuffle (Nov 24+, once per year!)
        if next_d.month == 11 and next_d.day >= 24:
            sh_yr = fresh_c["last_shuffle_year"] if "last_shuffle_year" in fresh_c.keys() else None
            if sh_yr is None or int(sh_yr) < next_d.year:
                from app.engine.longevity import run_post_bcx_roster_shuffle
                run_post_bcx_roster_shuffle(
                    conn, career_id, next_d.year, iso_str, new_season, new_week, active_region=active_region, rng=rng, now=now
                )

        # Auto-read / auto-dismiss any unanswered Friend 2v2 callouts from previous days!
        conn.execute(
            """
            UPDATE inbox_messages
            SET status = 'expired'
            WHERE career_id = ? AND category = 'friend_2v2_invite'
              AND status IN ('unread', 'read')
              AND COALESCE(event_date, '') < ?
            """,
            (career_id, iso_str),
        )
        conn.execute(
            """
            UPDATE friends
            SET wants_2v2_today = 0,
                invite_dismissed_date = COALESCE(online_refreshed_date, ?),
                status_text = CASE
                    WHEN status_text LIKE '%2v2%' THEN 'Online • Disponível'
                    ELSE status_text
                END
            WHERE career_id = ? AND wants_2v2_today = 1 AND COALESCE(online_refreshed_date, '') < ?
            """,
            (iso_str, career_id, iso_str),
        )

        # Refresh FACEIT-style Friends daily Online/Offline status & Official Camp Duo Interactions!
        if step == max_steps or max_steps <= 3:
            from app.engine.profiles import refresh_daily_friends_status
            refresh_daily_friends_status(conn, career_id, iso_str, send_inbox_invite=True)
            from app.engine.duo_interactions import maybe_trigger_daily_duo_interaction
            maybe_trigger_daily_duo_interaction(conn, career_id, iso_str, rng=rng)

        # Gradual proactive messages ONLY from activated secret characters (befriended Zattana / 7-clicked 4nto)!
        maybe_trigger_proactive_messages(
            conn,
            career_id,
            iso_str,
            rng=rng,
            allow_ai=(step == max_steps and max_steps <= 3),
        )

        # Monday = Weekly Settlement + Full Living World Tick + Career Offers
        if next_d.weekday() == 0:
            mondays_settled += 1
            progress_secret_duo_growth(conn, career_id, trigger="week")
            total_weekly_income += _settle_monday_personal_income(
                conn, career_id, user_id, new_season, new_week, iso_str, now
            )
            from app.engine.content_creator import (
                maybe_trigger_pro_org_application,
                settle_monday_creator_income,
            )
            total_weekly_income += settle_monday_creator_income(
                conn, career_id, new_season, new_week, iso_str, now
            )
            ws = simulate_world_week(
                conn=conn,
                career_id=career_id,
                season=new_season,
                week=new_week,
                ev_now=None,
                user_active_region=active_region,
                rng=rng,
                now=now,
                event_date=iso_str,
            )
            for k in agg_world_sim:
                agg_world_sim[k] += int(ws.get(k, 0))

            _generate_career_offers(conn, career_id, new_season, new_week, rng, now, event_date=iso_str)

            org_set = settle_org_and_bootcamps_for_week(
                conn=conn,
                career_id=career_id,
                season=new_season,
                week=new_week,
                is_regional_camp_week=False,
                camp_tier=None,
                camp_prize_1v1=0.0,
                user_active_region=active_region,
                rng=rng,
                now=now,
                event_date=iso_str,
            )
            total_org_net += float(org_set.get("org_net", 0.0))

            # Living NPC ORG Economy (Super-ORG investor boom / buyout OR ORG crisis!) + Fame 85+ Pro Applications
            from app.engine.org_manager import run_living_org_economy
            run_living_org_economy(conn, career_id, new_season, new_week, iso_str, rng=rng, now=now)
            maybe_trigger_pro_org_application(conn, career_id, iso_str, new_season, new_week, rng=rng, now=now)

            # Refresh active region after bootcamp countdown
            fresh_c = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
            active_region = _effective_user_region(fresh_c)
        else:
            # Tue-Sun lightweight micro ladder tick (subsample on big jumps > 14d so skipping months stays <0.5s!)
            if max_steps <= 14 or (step % 2 == 1):
                mt = simulate_daily_micro_tick(conn, career_id, rng, user_active_region=active_region)
                agg_world_sim["players_simulated"] += int(mt.get("players_simulated", 0))
                agg_world_sim["games_1v1"] += int(mt.get("games_1v1", 0))
                agg_world_sim["duos_simulated"] += int(mt.get("duos_simulated", 0))

        # BCX Championship Sunday Auto-Unlock: unlocks BOTH 2v2 Top 4 & 1v1 Top 8 finals on Sunday!
        bcx_locked = conn.execute(
            """
            SELECT id, name, mode FROM tournaments
            WHERE career_id = ? AND status = 'in_progress'
              AND bcx_stage = 'day1_locked'
              AND COALESCE(bcx_unlock_date, '') <= ?
            """,
            (career_id, iso_str),
        ).fetchall()
        if bcx_locked:
            user_in_finals = False
            for bt in bcx_locked:
                conn.execute("UPDATE tournaments SET bcx_stage = 'finals_unlocked' WHERE id = ?", (bt["id"],))
                auto_simulate_cpu_series(conn, bt["id"])
                if conn.execute(
                    "SELECT 1 FROM series WHERE tournament_id = ? AND involves_user = 1 AND status IN ('ready', 'in_progress') LIMIT 1",
                    (bt["id"],),
                ).fetchone():
                    user_in_finals = True
            conn.execute(
                """
                INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'BCX', ?)
                """,
                (
                    career_id, new_season, new_week, iso_str,
                    f"🏟️ CHAMPIONSHIP SUNDAY — FINAIS DO BCX {next_d.year} AO VIVO!",
                    "O palco principal está pronto! Top 4 de Doubles (2v2) e Top 8 de Singles (1v1) acontecem hoje no encerramento do Mundial!",
                    now,
                ),
            )
            conn.execute(
                """
                INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                VALUES (?, ?, ?, ?, 'news', ?, ?, '{}', 'unread', ?)
                """,
                (
                    career_id, new_season, new_week, iso_str,
                    f"🏟️ BCX Championship Sunday ({next_d.year}) — Finais Liberadas!",
                    "Chegou o Domingo do Mundial! As chaves do Top 4 (2v2) e Top 8 (1v1) da BCX foram destravadas na aba Camps para a reta final!",
                    now,
                ),
            )
            if user_in_finals:
                stopped_reason = "bcx_championship_sunday"
                break

        # Check scheduled tournaments on `iso_str`!
        day_events = get_events_on_date(iso_str, active_region)
        if day_events:
            ran_regional = False
            for ev_day in day_events:
                if ev_day["scope"] == "regional":
                    ran_regional = True
                    simulate_other_region_camps(conn, career_id, ev_day, active_region, rng)
                    away_cut = settle_org_away_camp_earnings(
                        conn=conn,
                        career_id=career_id,
                        season=new_season,
                        week=new_week,
                        event_date=iso_str,
                        camp_prize=float(ev_day.get("prize_1v1") or ev_day.get("prize_2v2") or 4500.0),
                        user_active_region=active_region,
                        rng=rng,
                        now=now,
                        camp_name=ev_day["name"],
                    )
                    total_org_net += away_cut
            if ran_regional:
                recalculate_world_pr(conn, career_id)

            sent_today = send_date_tournament_invites(conn, career_id, iso_str)
            if sent_today:
                invites_sent.extend(sent_today)
                stopped_reason = "tournament_invite"
                break

    final_season, final_week = date_to_season_week(curr_d)
    return {
        "current_date": curr_d.isoformat(),
        "date_label": format_date_compact_pt(curr_d),
        "date_long": format_date_long_pt(curr_d),
        "season": final_season,
        "week": final_week,
        "days_advanced": days_advanced,
        "mondays_settled": mondays_settled,
        "stopped_reason": stopped_reason,
        "season_rolled": season_rolled,
        "ranked_reset": ranked_reset_info,
        "weekly_income": round(total_weekly_income, 2),
        "org_net": round(total_org_net, 2),
        "launched_tournaments": [],
        "tournament_invites_sent": invites_sent,
        "world_sim": agg_world_sim,
    }


def advance_week(conn: sqlite3.Connection, career_id: int) -> dict:
    """Smart 7-day advance (stops immediately if a mandatory Tournament Day falls within the 7 days!)."""
    return advance_day(conn, career_id, days=7, skip_to_event=False)


def _tick_npc_progression(
    conn: sqlite3.Connection, career_id: int, season: int, week: int, rng: random.Random, now: str
) -> None:
    """Backward-compatible wrapper delegating to the full Living World evolution engine."""
    _simulate_npc_evolution(conn, career_id, season, week, rng, now)


def _generate_career_offers(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    rng: random.Random,
    now: str,
    event_date: Optional[str] = None,
) -> None:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    owns_org = get_user_org_row(conn, career_id) is not None
    eff_date = event_date or career["career_date"]

    has_pending_org = conn.execute(
        "SELECT 1 FROM inbox_messages WHERE career_id = ? AND category = 'org_offer' AND status IN ('unread', 'read')",
        (career_id,),
    ).fetchone()

    if not owns_org and not has_pending_org and (week >= 2) and rng.random() < (0.45 if user["organization_id"] is None else 0.18):
        if user["overall"] >= 86 or career["reputation"] >= 65:
            min_tier = 1
        elif user["overall"] >= 75 or career["reputation"] >= 35:
            min_tier = 2
        else:
            min_tier = 3

        orgs = conn.execute(
            """
            SELECT * FROM organizations
            WHERE career_id = ? AND tier >= ? AND is_originals = 0
              AND (id != COALESCE(?, -1))
            ORDER BY CASE WHEN region = ? THEN 0 ELSE 1 END, tier ASC, RANDOM()
            LIMIT 3
            """,
            (career_id, min_tier, user["organization_id"], career["region"]),
        ).fetchall()
        if orgs:
            org = rng.choice(orgs)
            salary = round(org["weekly_salary_base"] * (0.85 + user["overall"] / 140.0), 0)
            signing_bonus = round(salary * 2.5, 0)
            weeks_total = 12 if org["tier"] == 3 else 16
            goal = (
                "Alcançar Top 16 em um Seasonal Regional"
                if org["tier"] >= 2
                else "Chegar ao Top 32 no Midseason LAN ou BCX"
            )
            payload = {
                "organization_id": org["id"],
                "organization_name": org["name"],
                "tier": org["tier"],
                "weekly_salary": salary,
                "signing_bonus": signing_bonus,
                "prize_cut_pct": org["prize_cut_pct"],
                "training_bonus_pct": org["training_bonus_pct"],
                "weeks_total": weeks_total,
                "goal_description": goal,
            }
            conn.execute(
                """
                INSERT INTO inbox_messages (
                    career_id, season, week, event_date, category, title, body, payload_json, status, expires_week, created_at
                ) VALUES (?, ?, ?, ?, 'org_offer', ?, ?, ?, 'unread', ?, ?)
                """,
                (
                    career_id, season, week, eff_date,
                    f"Proposta de Contrato — {org['name']} (Tier {org['tier']})",
                    (
                        f"A organização {org['name']} quer você no elenco! "
                        f"Salário: USD {salary:,.0f}/sem • Luvas: USD {signing_bonus:,.0f} • "
                        f"Bônus de Treino: +{org['training_bonus_pct']}% • Corte: {org['prize_cut_pct']}%. "
                        f"Meta: {goal}."
                    ),
                    json.dumps(payload),
                    week + 3,
                    now,
                ),
            )

    eligible_sponsor = conn.execute(
        "SELECT * FROM sponsors WHERE career_id = ? AND is_active = 0 AND min_fanbase <= ? ORDER BY tier DESC, weekly_payout DESC LIMIT 1",
        (career_id, career["fanbase"]),
    ).fetchone()
    if eligible_sponsor:
        already = conn.execute(
            "SELECT 1 FROM inbox_messages WHERE career_id = ? AND category = 'sponsor_offer' AND status IN ('unread', 'read') AND payload_json LIKE ?",
            (career_id, f'%"sponsor_id": {eligible_sponsor["id"]}%'),
        ).fetchone()
        if not already:
            payload = {
                "sponsor_id": eligible_sponsor["id"],
                "sponsor_name": eligible_sponsor["name"],
                "weekly_payout": eligible_sponsor["weekly_payout"],
                "podium_bonus": eligible_sponsor["podium_bonus"],
                "weeks": 12,
            }
            conn.execute(
                """
                INSERT INTO inbox_messages (
                    career_id, season, week, event_date, category, title, body, payload_json, status, expires_week, created_at
                ) VALUES (?, ?, ?, ?, 'sponsor_offer', ?, ?, ?, 'unread', ?, ?)
                """,
                (
                    career_id, season, week, eff_date,
                    f"Proposta de Patrocínio — {eligible_sponsor['name']}",
                    (
                        f"Com {career['fanbase']:,} fãs, a {eligible_sponsor['name']} ({eligible_sponsor['category']}) "
                        f"oferece USD {eligible_sponsor['weekly_payout']:,.0f}/sem + USD {eligible_sponsor['podium_bonus']:,.0f} por pódio."
                    ),
                    json.dumps(payload),
                    week + 4,
                    now,
                ),
            )
