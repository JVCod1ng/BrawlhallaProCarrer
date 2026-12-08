"""Tournaments (128/256/1024 Scalable Phases + Map Striking 1-2-1), Ranked 1v1 & 2v2, and LIGA Matchday API."""

from dataclasses import asdict
import json
import math
import random
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.config import STEAM_BRAWLHALLA_URI
from app.data.legends import legend_portrait_url
from app.data.skins import resolve_player_portrait, skin_metadata_for_legend
from app.data.maps import TOURNAMENT_MAPS_1V1, TOURNAMENT_MAPS_2V2
from app.db.database import get_conn
from app.engine.brackets import (
    auto_simulate_cpu_series,
    bcx_day_phase_limit,
    compute_series_phase,
    format_placement_label,
    record_game_and_advance,
    simulate_series_remaining,
)
from app.engine.profiles import build_official_title_spec
from app.engine.difficulty import chemistry_to_bot_modifier, overall_to_bot_difficulty
from app.engine.map_striking import apply_map_strike_action, get_or_init_strike_state
from app.engine.meta_2v2 import (
    build_player_prestige_fields,
    evaluate_comp_synergy,
    get_legend_proficiency,
    get_or_init_comp_mastery,
    list_player_legend_xp,
    resolve_duo_2v2_legends,
)
from app.engine.ranks import (
    format_tagged_name,
    get_live_valhallan_duo_ids,
    get_live_valhallan_player_ids,
    is_duo_live_valhallan,
    is_player_live_valhallan,
    rank_info_dict,
    unranked_rank_info_dict,
)
from app.engine.calendar import format_date_compact_pt, format_date_long_pt, parse_iso_date
from app.engine.season import (
    DAILY_RANKED_LIMIT,
    create_ranked_series,
    get_next_ranked_reset_info,
    get_season_schedule,
    request_ranked_rematch,
    respond_ai_rematch,
    spam_ranked_session,
)
from app.engine.simulator import simulate_single_game

router = APIRouter(prefix="/api/careers/{career_id}", tags=["tournaments"])


class RankedRequest(BaseModel):
    mode: str = Field(default="1v1")  # "1v1" | "2v2" | "3v3"
    best_of: int = Field(default=1)   # 1 (single Ranked match) or 3 (Bo3 set)
    partner_id: Optional[int] = None
    trio_id: Optional[int] = None


class SpamRankedRequest(BaseModel):
    mode: str = Field(default="1v1")  # "1v1" | "2v2" | "3v3"
    partner_id: Optional[int] = None
    trio_id: Optional[int] = None
    count: Optional[int] = Field(default=None, ge=1, le=20)


class RematchRespondRequest(BaseModel):
    accept: bool


class MapStrikeRequest(BaseModel):
    map_name: Optional[str] = None
    auto_random: bool = False


class RecordGameRequest(BaseModel):
    winner_side: int = Field(..., ge=1, le=2)
    map_name: str = Field(default="Small Brawlhalla")
    stocks_remaining: int = Field(default=1, ge=1, le=3)
    duration_seconds: int = Field(default=180, ge=15, le=1200)
    p1_a_legend: Optional[str] = None
    p1_b_legend: Optional[str] = None
    p1_c_legend: Optional[str] = None
    p2_a_legend: Optional[str] = None
    p2_b_legend: Optional[str] = None
    p2_c_legend: Optional[str] = None
    user_damage_dealt: Optional[float] = None
    user_damage_taken: Optional[float] = None
    user_kos: Optional[int] = None
    user_falls: Optional[int] = None
    user_suicides: int = 0
    opp_damage_dealt: Optional[float] = None
    opp_kos: Optional[int] = None
    source: str = Field(default="manual")
    replay_file: Optional[str] = None


@router.get("/tournaments")
def list_tournaments(career_id: int) -> dict:
    with get_conn() as conn:
        career = conn.execute(
            "SELECT season, week, career_date, region, bootcamp_region, bootcamp_weeks_remaining FROM careers WHERE id = ?",
            (career_id,),
        ).fetchone()
        if not career:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        rows = conn.execute(
            """
            SELECT t.*, te.entry_name AS winner_name
            FROM tournaments t
            LEFT JOIN tournament_entries te ON te.id = t.winner_entry_id
            WHERE t.career_id = ?
            ORDER BY COALESCE(t.event_date, '') DESC, t.season DESC, t.week DESC, t.id DESC
            """,
            (career_id,),
        ).fetchall()
    active_region = (
        career["bootcamp_region"]
        if (career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0)
        else career["region"]
    )
    today_d = parse_iso_date(career["career_date"], career["season"], career["week"])
    return {
        "tournaments": [dict(r) for r in rows],
        "schedule": get_season_schedule(career["season"], active_region),
        "current_season": career["season"],
        "current_week": career["week"],
        "current_date": today_d.isoformat(),
        "current_date_compact": format_date_compact_pt(today_d),
        "active_region": active_region,
    }


@router.post("/tournaments/{tournament_id}/advance-phase")
def advance_tournament_phase_endpoint(career_id: int, tournament_id: int) -> dict:
    """Advances a tournament synchronously by ONE wave/phase (for watching eliminated brackets unfold step-by-step)."""
    with get_conn() as conn:
        t = conn.execute(
            "SELECT * FROM tournaments WHERE id = ? AND career_id = ?", (tournament_id, career_id)
        ).fetchone()
        if not t:
            raise HTTPException(status_code=404, detail="Torneio não encontrado")
        if t["status"] == "completed":
            return {"ok": True, "simulated_series": 0, "tournament_completed": True}
        user_ready = conn.execute(
            """
            SELECT id, round_label FROM series
            WHERE tournament_id = ? AND involves_user = 1 AND status IN ('ready', 'in_progress')
            LIMIT 1
            """,
            (tournament_id,),
        ).fetchone()
        if user_ready:
            raise HTTPException(
                status_code=400,
                detail=f"Você ainda tem uma partida ativa ({user_ready['round_label']}). Jogue ou simule sua partida antes de avançar a fase!",
            )
        sim_n = auto_simulate_cpu_series(conn, tournament_id, mode="one_phase")
        t_after = conn.execute("SELECT status FROM tournaments WHERE id = ?", (tournament_id,)).fetchone()
    return {
        "ok": True,
        "simulated_series": sim_n,
        "tournament_completed": bool(t_after and t_after["status"] == "completed"),
    }


@router.post("/tournaments/{tournament_id}/simulate-rest")
def simulate_tournament_rest_endpoint(career_id: int, tournament_id: int) -> dict:
    """Simulates all remaining CPU phases of a tournament to completion (once user is eliminated)."""
    with get_conn() as conn:
        t = conn.execute(
            "SELECT * FROM tournaments WHERE id = ? AND career_id = ?", (tournament_id, career_id)
        ).fetchone()
        if not t:
            raise HTTPException(status_code=404, detail="Torneio não encontrado")
        if t["status"] == "completed":
            return {"ok": True, "simulated_series": 0, "tournament_completed": True}
        user_ready = conn.execute(
            """
            SELECT id, round_label FROM series
            WHERE tournament_id = ? AND involves_user = 1 AND status IN ('ready', 'in_progress')
            LIMIT 1
            """,
            (tournament_id,),
        ).fetchone()
        if user_ready:
            raise HTTPException(
                status_code=400,
                detail=f"Você ainda está vivo no torneio ({user_ready['round_label']})! Jogue ou simule sua partida primeiro.",
            )
        sim_n = auto_simulate_cpu_series(conn, tournament_id, mode="all")
        t_after = conn.execute("SELECT status FROM tournaments WHERE id = ?", (tournament_id,)).fetchone()
    return {
        "ok": True,
        "simulated_series": sim_n,
        "tournament_completed": bool(t_after and t_after["status"] == "completed"),
    }


@router.get("/tournaments/{tournament_id}")
def get_tournament_bracket(
    career_id: int,
    tournament_id: int,
    view: str = Query(default="top16"),  # my_path | top16 | round | live_phase | all
    section: Optional[str] = Query(default=None),
    round_num: Optional[int] = Query(default=None),
    search: Optional[str] = Query(default=None),
    entries_page: int = Query(default=1, ge=1),
    entries_page_size: int = Query(default=50, ge=10, le=200),
) -> dict:
    """
    Challengermode-style scalable synchronous bracket inspector for 8..1024-entry tournaments:
      - view=my_path:    user's complete run through the bracket (Pools -> Finals)
      - view=top16:      Top 16 / Finals visual tree (or entire bracket if <= 16 entries)
      - view=live_phase: matches unfolding right now in the active synchronous phase
      - view=round:      specific phase/round (e.g. Winners R1..WF or Losers R1..LF) + instant player search
      - view=all:        full raw series list (recommended only for small brackets)
    """
    with get_conn() as conn:
        t = conn.execute(
            "SELECT * FROM tournaments WHERE id = ? AND career_id = ?", (tournament_id, career_id)
        ).fetchone()
        if not t:
            raise HTTPException(status_code=404, detail="Torneio não encontrado")

        career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
        user_id = career["user_player_id"] if career else -1

        total_entries = conn.execute(
            "SELECT COUNT(*) FROM tournament_entries WHERE tournament_id = ?", (tournament_id,)
        ).fetchone()[0]
        bracket_size = int(total_entries) if total_entries > 0 else int(t["bracket_size"] or 16)
        fmt = t["format"]

        # Rounds summary across the whole tournament (fast SQL GROUP BY)
        rounds_rows = conn.execute(
            """
            SELECT bracket_section AS section,
                   round_num,
                   MIN(round_label) AS round_label,
                   COUNT(*) AS match_count,
                   SUM(CASE WHEN status IN ('completed', 'skipped') THEN 1 ELSE 0 END) AS completed_count,
                   SUM(CASE WHEN status IN ('ready', 'in_progress') THEN 1 ELSE 0 END) AS ready_count,
                   SUM(CASE WHEN status = 'pending' THEN 1 ELSE 0 END) AS pending_count,
                   MAX(involves_user) AS user_in_round
            FROM series
            WHERE tournament_id = ?
            GROUP BY bracket_section, round_num
            ORDER BY CASE bracket_section
                WHEN 'winners' THEN 1
                WHEN 'losers' THEN 2
                WHEN 'grand_final' THEN 3
                WHEN 'grand_final_reset' THEN 4
                ELSE 5 END,
                round_num ASC
            """,
            (tournament_id,),
        ).fetchall()

        rounds_summary = []
        phase_buckets: dict[int, dict] = {}
        total_series_cnt = 0
        completed_series_cnt = 0
        for r in rounds_rows:
            p_seq = compute_series_phase(fmt, bracket_size, r["section"], r["round_num"])
            m_cnt = int(r["match_count"] or 0)
            c_cnt = int(r["completed_count"] or 0)
            rd_cnt = int(r["ready_count"] or 0)
            pd_cnt = int(r["pending_count"] or 0)
            if r["section"] != "grand_final_reset" or rd_cnt > 0 or c_cnt > 0:
                total_series_cnt += m_cnt
                completed_series_cnt += c_cnt
            if c_cnt >= m_cnt and m_cnt > 0:
                r_status = "completed"
            elif rd_cnt > 0 or c_cnt > 0:
                r_status = "live"
            else:
                r_status = "upcoming"
            rounds_summary.append(
                {
                    "section": r["section"],
                    "round_num": r["round_num"],
                    "round_label": r["round_label"],
                    "phase_seq": p_seq,
                    "match_count": m_cnt,
                    "completed_count": c_cnt,
                    "ready_count": rd_cnt,
                    "pending_count": pd_cnt,
                    "status": r_status,
                    "user_in_round": bool(r["user_in_round"]),
                }
            )
            if r["section"] == "grand_final_reset" and rd_cnt == 0 and c_cnt == 0:
                continue
            b = phase_buckets.setdefault(
                p_seq,
                {
                    "phase_seq": p_seq,
                    "labels": [],
                    "match_count": 0,
                    "completed_count": 0,
                    "ready_count": 0,
                    "user_in_phase": False,
                },
            )
            b["labels"].append(r["round_label"])
            b["match_count"] += m_cnt
            b["completed_count"] += c_cnt
            b["ready_count"] += rd_cnt
            if r["user_in_round"]:
                b["user_in_phase"] = True

        phases_timeline = []
        active_phase_seq: Optional[int] = None
        for p_seq in sorted(phase_buckets.keys()):
            b = phase_buckets[p_seq]
            if b["completed_count"] >= b["match_count"] and b["match_count"] > 0:
                p_st = "completed"
            elif b["ready_count"] > 0 or b["completed_count"] > 0:
                p_st = "live"
                if active_phase_seq is None:
                    active_phase_seq = p_seq
            else:
                p_st = "upcoming"
            phases_timeline.append(
                {
                    "phase_seq": p_seq,
                    "label": " + ".join(b["labels"]),
                    "match_count": b["match_count"],
                    "completed_count": b["completed_count"],
                    "ready_count": b["ready_count"],
                    "status": p_st,
                    "user_in_phase": b["user_in_phase"],
                }
            )
        if active_phase_seq is None and phases_timeline:
            active_phase_seq = phases_timeline[-1]["phase_seq"]

        val_1v1_ids = get_live_valhallan_player_ids(conn, career_id) if t["mode"] == "1v1" else set()
        val_2v2_ids = get_live_valhallan_duo_ids(conn, career_id) if t["mode"] == "2v2" else set()

        def entry_rank_icon(player_id, elo_1v1, wins_1v1, duo_id, elo_2v2, duo_wins, md10_done, trio_id=None, elo_3v3=None, trio_wins=None, trio_md10=True) -> str:
            if t["mode"] == "3v3":
                if trio_id and not trio_md10:
                    return "/assets/ranks/RankedBannerUnranked.png"
                return rank_info_dict(elo_3v3 or 1500, trio_wins or 0)["icon_url"]
            if t["mode"] == "2v2":
                if duo_id and not md10_done:
                    return "/assets/ranks/RankedBannerUnranked.png"
                is_val = bool(duo_id and int(duo_id) in val_2v2_ids)
                return rank_info_dict(elo_2v2 or 1500, duo_wins or 0, is_valhallan_override=is_val)["icon_url"]
            is_val = bool(player_id and int(player_id) in val_1v1_ids)
            return rank_info_dict(elo_1v1 or 1500, wins_1v1 or 0, is_valhallan_override=is_val)["icon_url"]

        ev_dt = t["event_date"]
        t_year = int(str(ev_dt)[:4]) if (ev_dt and len(str(ev_dt)) >= 4 and str(ev_dt)[:4].isdigit()) else (2025 + int(t["season"] or 1))
        t_skey = t["series_key"] if "series_key" in t.keys() else None

        # Locate user's entry + active match in this tournament
        user_entry_row = conn.execute(
            """
            SELECT te.*,
                   p.elo_1v1 AS p_elo, p.wins_1v1 AS p_wins, p.main_legend AS p_leg, p.equipped_skin_id AS p_skin, p.overall AS p_ovr,
                   d.elo_2v2 AS d_elo, d.wins AS d_wins, d.md10_completed AS d_md10,
                   tr.elo_3v3 AS t_elo, tr.wins AS t_wins, tr.md10_completed AS t_md10
            FROM tournament_entries te
            LEFT JOIN players p ON p.id = te.player_id
            LEFT JOIN duos d ON d.id = te.duo_id
            LEFT JOIN trios tr ON tr.id = te.trio_id
            WHERE te.tournament_id = ?
              AND (te.player_id = ? OR d.player1_id = ? OR d.player2_id = ?
                   OR tr.player1_id = ? OR tr.player2_id = ? OR tr.player3_id = ?)
            LIMIT 1
            """,
            (tournament_id, user_id, user_id, user_id, user_id, user_id, user_id),
        ).fetchone()
        user_entry = None
        user_active_series_card = None
        if user_entry_row:
            active_u_series = conn.execute(
                """
                SELECT id, round_label, bracket_section, round_num, best_of, score1, score2, entry1_id, entry2_id
                FROM series
                WHERE tournament_id = ? AND involves_user = 1 AND status IN ('ready', 'in_progress')
                ORDER BY id ASC LIMIT 1
                """,
                (tournament_id,),
            ).fetchone()
            u_pl = user_entry_row["final_placement"]
            u_title_spec = build_official_title_spec(t["name"], t["tier"], t["mode"], int(u_pl), t_year, series_key=t_skey) if u_pl else None
            user_entry = {
                **dict(user_entry_row),
                "placement_label": format_placement_label(u_pl, bracket_size, fmt) if u_pl else None,
                "earned_title": u_title_spec[0] if u_title_spec else None,
                "earned_title_color": u_title_spec[1] if u_title_spec else None,
                "rank_icon": entry_rank_icon(
                    user_entry_row["player_id"], user_entry_row["p_elo"], user_entry_row["p_wins"],
                    user_entry_row["duo_id"], user_entry_row["d_elo"], user_entry_row["d_wins"],
                    bool(user_entry_row["d_md10"]) if user_entry_row["duo_id"] else True,
                    user_entry_row["trio_id"], user_entry_row["t_elo"], user_entry_row["t_wins"],
                    bool(user_entry_row["t_md10"]) if user_entry_row["trio_id"] else True,
                ),
                "active_series_id": active_u_series["id"] if active_u_series else None,
                "current_round_label": active_u_series["round_label"] if active_u_series else None,
                "current_phase_seq": (
                    compute_series_phase(fmt, bracket_size, active_u_series["bracket_section"], active_u_series["round_num"])
                    if active_u_series
                    else None
                ),
            }
            if active_u_series:
                opp_eid = active_u_series["entry2_id"] if active_u_series["entry1_id"] == user_entry_row["id"] else active_u_series["entry1_id"]
                opp_row = conn.execute(
                    """
                    SELECT te.entry_name, te.seed, p.main_legend AS p_leg, p.equipped_skin_id AS p_skin, p.overall AS p_ovr, p.elo_1v1 AS p_elo, p.wins_1v1 AS p_wins,
                           d.elo_2v2 AS d_elo, d.wins AS d_wins, d.md10_completed AS d_md10,
                           tr.elo_3v3 AS t_elo, tr.wins AS t_wins, tr.md10_completed AS t_md10,
                           te.player_id, te.duo_id, te.trio_id
                    FROM tournament_entries te
                    LEFT JOIN players p ON p.id = te.player_id
                    LEFT JOIN duos d ON d.id = te.duo_id
                    LEFT JOIN trios tr ON tr.id = te.trio_id
                    WHERE te.id = ?
                    """,
                    (opp_eid,),
                ).fetchone() if opp_eid else None
                user_active_series_card = {
                    "series_id": active_u_series["id"],
                    "round_label": active_u_series["round_label"],
                    "bracket_section": active_u_series["bracket_section"],
                    "best_of": active_u_series["best_of"],
                    "score1": active_u_series["score1"],
                    "score2": active_u_series["score2"],
                    "user_name": user_entry_row["entry_name"],
                    "user_seed": user_entry_row["seed"],
                    "user_rank_icon": user_entry["rank_icon"],
                    "user_portrait": resolve_player_portrait(user_entry_row["p_leg"], user_entry_row["p_skin"]) if user_entry_row["p_leg"] else None,
                    "opponent_name": opp_row["entry_name"] if opp_row else "TBD",
                    "opponent_seed": opp_row["seed"] if opp_row else None,
                    "opponent_ovr": opp_row["p_ovr"] if opp_row else None,
                    "opponent_portrait": resolve_player_portrait(opp_row["p_leg"], opp_row["p_skin"]) if (opp_row and opp_row["p_leg"]) else None,
                    "opponent_rank_icon": (
                        entry_rank_icon(
                            opp_row["player_id"], opp_row["p_elo"], opp_row["p_wins"],
                            opp_row["duo_id"], opp_row["d_elo"], opp_row["d_wins"],
                            bool(opp_row["d_md10"]) if opp_row["duo_id"] else True,
                            opp_row["trio_id"], opp_row["t_elo"], opp_row["t_wins"],
                            bool(opp_row["t_md10"]) if opp_row["trio_id"] else True,
                        )
                        if opp_row
                        else None
                    ),
                }

        # Filter series according to view/search
        order_clause = """
            ORDER BY CASE s.bracket_section
                WHEN 'winners' THEN 1
                WHEN 'losers' THEN 2
                WHEN 'grand_final' THEN 3
                WHEN 'grand_final_reset' THEN 4
                ELSE 5 END,
                s.round_num ASC, s.match_order ASC
        """
        base_select = """
            SELECT s.*,
                   e1.entry_name AS entry1_name, e1.seed AS entry1_seed,
                   e1.player_id AS e1_pid, p1.elo_1v1 AS e1_p_elo, p1.wins_1v1 AS e1_p_wins,
                   p1.main_legend AS e1_p_leg, p1.equipped_skin_id AS e1_p_skin, p1.overall AS e1_p_ovr,
                   e1.duo_id AS e1_did, d1.elo_2v2 AS e1_d_elo, d1.wins AS e1_d_wins, d1.md10_completed AS e1_d_md10,
                   e1.trio_id AS e1_tid, tr1.elo_3v3 AS e1_t_elo, tr1.wins AS e1_t_wins, tr1.md10_completed AS e1_t_md10,
                   e2.entry_name AS entry2_name, e2.seed AS entry2_seed,
                   e2.player_id AS e2_pid, p2.elo_1v1 AS e2_p_elo, p2.wins_1v1 AS e2_p_wins,
                   p2.main_legend AS e2_p_leg, p2.equipped_skin_id AS e2_p_skin, p2.overall AS e2_p_ovr,
                   e2.duo_id AS e2_did, d2.elo_2v2 AS e2_d_elo, d2.wins AS e2_d_wins, d2.md10_completed AS e2_d_md10,
                   e2.trio_id AS e2_tid, tr2.elo_3v3 AS e2_t_elo, tr2.wins AS e2_t_wins, tr2.md10_completed AS e2_t_md10
            FROM series s
            LEFT JOIN tournament_entries e1 ON e1.id = s.entry1_id
            LEFT JOIN players p1 ON p1.id = e1.player_id
            LEFT JOIN duos d1 ON d1.id = e1.duo_id
            LEFT JOIN trios tr1 ON tr1.id = e1.trio_id
            LEFT JOIN tournament_entries e2 ON e2.id = s.entry2_id
            LEFT JOIN players p2 ON p2.id = e2.player_id
            LEFT JOIN duos d2 ON d2.id = e2.duo_id
            LEFT JOIN trios tr2 ON tr2.id = e2.trio_id
        """

        search_q = (search or "").strip().lower()
        if search_q:
            like = f"%{search_q}%"
            series_rows = conn.execute(
                f"""
                {base_select}
                WHERE s.tournament_id = ?
                  AND (LOWER(COALESCE(e1.entry_name, '')) LIKE ? OR LOWER(COALESCE(e2.entry_name, '')) LIKE ?)
                {order_clause}
                LIMIT 200
                """,
                (tournament_id, like, like),
            ).fetchall()
        elif view == "my_path":
            series_rows = conn.execute(
                f"{base_select} WHERE s.tournament_id = ? AND s.involves_user = 1 {order_clause}",
                (tournament_id,),
            ).fetchall()
        elif view == "live_phase":
            # Fetch all matches belonging to the currently active synchronous phase (e.g. W2 + L1 together!)
            matching_rounds = [r for r in rounds_summary if r["phase_seq"] == active_phase_seq]
            if matching_rounds:
                conds = " OR ".join("(s.bracket_section = ? AND s.round_num = ?)" for _ in matching_rounds)
                params_lp: list = [tournament_id]
                for mr in matching_rounds:
                    params_lp.extend([mr["section"], mr["round_num"]])
                series_rows = conn.execute(
                    f"{base_select} WHERE s.tournament_id = ? AND ({conds}) {order_clause} LIMIT 260",
                    params_lp,
                ).fetchall()
            else:
                series_rows = []
        elif view == "round":
            target_sec = section or "winners"
            if round_num is None:
                matching = [r for r in rounds_summary if r["section"] == target_sec]
                target_rn = matching[0]["round_num"] if matching else 1
            else:
                target_rn = round_num
            series_rows = conn.execute(
                f"""
                {base_select}
                WHERE s.tournament_id = ? AND s.bracket_section = ? AND s.round_num = ?
                {order_clause}
                LIMIT 260
                """,
                (tournament_id, target_sec, target_rn),
            ).fetchall()
        elif view == "all":
            series_rows = conn.execute(
                f"{base_select} WHERE s.tournament_id = ? {order_clause}",
                (tournament_id,),
            ).fetchall()
        else:
            # view == "top16": entire bracket if <= 16, else Top 16 Finals (last 4 W rounds, last 6 L rounds, GF/GFR)
            if bracket_size <= 16:
                series_rows = conn.execute(
                    f"{base_select} WHERE s.tournament_id = ? {order_clause}",
                    (tournament_id,),
                ).fetchall()
            else:
                w_rounds = [r["round_num"] for r in rounds_summary if r["section"] == "winners"]
                l_rounds = [r["round_num"] for r in rounds_summary if r["section"] == "losers"]
                w_keep = 3 if fmt == "single_elimination" else 4
                min_w = w_rounds[-w_keep] if len(w_rounds) >= w_keep else (w_rounds[0] if w_rounds else 1)
                min_l = l_rounds[-6] if len(l_rounds) >= 6 else (l_rounds[0] if l_rounds else 1)
                series_rows = conn.execute(
                    f"""
                    {base_select}
                    WHERE s.tournament_id = ?
                      AND (
                        (s.bracket_section = 'winners' AND s.round_num >= ?)
                        OR (s.bracket_section = 'losers' AND s.round_num >= ?)
                        OR s.bracket_section IN ('grand_final', 'grand_final_reset')
                      )
                    {order_clause}
                    """,
                    (tournament_id, min_w, min_l),
                ).fetchall()

        series_list = []
        for s in series_rows:
            sd = dict(s)
            sd["phase_seq"] = compute_series_phase(fmt, bracket_size, s["bracket_section"], s["round_num"])
            sd["entry1_name"] = sd.get("entry1_name") or "TBD"
            sd["entry2_name"] = sd.get("entry2_name") or "TBD"
            sd["entry1_portrait"] = resolve_player_portrait(s["e1_p_leg"], s["e1_p_skin"]) if s["e1_p_leg"] else None
            sd["entry2_portrait"] = resolve_player_portrait(s["e2_p_leg"], s["e2_p_skin"]) if s["e2_p_leg"] else None
            sd["entry1_ovr"] = s["e1_p_ovr"]
            sd["entry2_ovr"] = s["e2_p_ovr"]
            sd["entry1_rank_icon"] = (
                entry_rank_icon(
                    s["e1_pid"], s["e1_p_elo"], s["e1_p_wins"],
                    s["e1_did"], s["e1_d_elo"], s["e1_d_wins"],
                    bool(s["e1_d_md10"]) if s["e1_did"] else True,
                    s["e1_tid"], s["e1_t_elo"], s["e1_t_wins"],
                    bool(s["e1_t_md10"]) if s["e1_tid"] else True,
                )
                if s["entry1_id"]
                else None
            )
            sd["entry2_rank_icon"] = (
                entry_rank_icon(
                    s["e2_pid"], s["e2_p_elo"], s["e2_p_wins"],
                    s["e2_did"], s["e2_d_elo"], s["e2_d_wins"],
                    bool(s["e2_d_md10"]) if s["e2_did"] else True,
                    s["e2_tid"], s["e2_t_elo"], s["e2_t_wins"],
                    bool(s["e2_t_md10"]) if s["e2_tid"] else True,
                )
                if s["entry2_id"]
                else None
            )
            series_list.append(sd)

        # Paginated standings/entries (ranked by placement first, then seed)
        e_offset = (entries_page - 1) * entries_page_size
        e_clauses = ["te.tournament_id = ?"]
        e_params: list = [tournament_id]
        if search_q:
            e_clauses.append("LOWER(te.entry_name) LIKE ?")
            e_params.append(f"%{search_q}%")
        e_where = " AND ".join(e_clauses)

        filtered_entries_total = conn.execute(
            f"SELECT COUNT(*) FROM tournament_entries te WHERE {e_where}", e_params
        ).fetchone()[0]

        entry_rows = conn.execute(
            f"""
            SELECT te.*,
                   p.elo_1v1 AS p_elo, p.wins_1v1 AS p_wins, p.main_legend AS p_leg, p.overall AS p_ovr,
                   d.elo_2v2 AS d_elo, d.wins AS d_wins, d.md10_completed AS d_md10,
                   tr.elo_3v3 AS t_elo, tr.wins AS t_wins, tr.md10_completed AS t_md10
            FROM tournament_entries te
            LEFT JOIN players p ON p.id = te.player_id
            LEFT JOIN duos d ON d.id = te.duo_id
            LEFT JOIN trios tr ON tr.id = te.trio_id
            WHERE {e_where}
            ORDER BY CASE WHEN te.final_placement IS NULL THEN 999999 ELSE te.final_placement END ASC,
                     te.seed ASC
            LIMIT ? OFFSET ?
            """,
            e_params + [entries_page_size, e_offset],
        ).fetchall()
        entries = []
        for r in entry_rows:
            ed = dict(r)
            pl_val = r["final_placement"]
            ed["placement_label"] = format_placement_label(pl_val, bracket_size, fmt) if pl_val else "Vivo"
            t_spec = build_official_title_spec(t["name"], t["tier"], t["mode"], int(pl_val), t_year, series_key=t_skey) if pl_val else None
            ed["earned_title"] = t_spec[0] if t_spec else None
            ed["earned_title_color"] = t_spec[1] if t_spec else None
            ed["legend_portrait"] = legend_portrait_url(r["p_leg"]) if r["p_leg"] else None
            ed["overall"] = r["p_ovr"]
            ed["rank_icon"] = entry_rank_icon(
                r["player_id"], r["p_elo"], r["p_wins"],
                r["duo_id"], r["d_elo"], r["d_wins"],
                bool(r["d_md10"]) if r["duo_id"] else True,
                r["trio_id"], r["t_elo"], r["t_wins"],
                bool(r["t_md10"]) if r["trio_id"] else True,
            )
            entries.append(ed)

        # Podium Top 3 when completed
        podium = []
        if t["status"] == "completed":
            pod_rows = conn.execute(
                """
                SELECT te.id, te.entry_name, te.seed, te.final_placement, te.prize_won, te.points_won,
                       te.player_id, p.main_legend AS p_leg, p.overall AS p_ovr,
                       p.elo_1v1 AS p_elo, p.wins_1v1 AS p_wins,
                       te.duo_id, d.elo_2v2 AS d_elo, d.wins AS d_wins, d.md10_completed AS d_md10,
                       te.trio_id, tr.elo_3v3 AS t_elo, tr.wins AS t_wins, tr.md10_completed AS t_md10
                FROM tournament_entries te
                LEFT JOIN players p ON p.id = te.player_id
                LEFT JOIN duos d ON d.id = te.duo_id
                LEFT JOIN trios tr ON tr.id = te.trio_id
                WHERE te.tournament_id = ? AND te.final_placement IN (1, 2, 3)
                ORDER BY te.final_placement ASC, te.seed ASC
                LIMIT 3
                """,
                (tournament_id,),
            ).fetchall()
            for pr in pod_rows:
                pspec = build_official_title_spec(t["name"], t["tier"], t["mode"], int(pr["final_placement"]), t_year, series_key=t_skey)
                podium.append(
                    {
                        "id": pr["id"],
                        "player_id": pr["player_id"],
                        "entry_name": pr["entry_name"],
                        "seed": pr["seed"],
                        "placement": pr["final_placement"],
                        "prize_won": pr["prize_won"],
                        "points_won": pr["points_won"],
                        "earned_title": pspec[0] if pspec else None,
                        "earned_title_color": pspec[1] if pspec else None,
                        "legend_portrait": legend_portrait_url(pr["p_leg"]) if pr["p_leg"] else None,
                        "rank_icon": entry_rank_icon(
                            pr["player_id"], pr["p_elo"], pr["p_wins"],
                            pr["duo_id"], pr["d_elo"], pr["d_wins"],
                            bool(pr["d_md10"]) if pr["duo_id"] else True,
                            pr["trio_id"], pr["t_elo"], pr["t_wins"],
                            bool(pr["t_md10"]) if pr["trio_id"] else True,
                        ),
                    }
                )

    t_dict = dict(t)
    t_dict["bracket_size"] = bracket_size
    t_dict["total_players_count"] = bracket_size * 3 if t["mode"] == "3v3" else (bracket_size * 2 if t["mode"] == "2v2" else bracket_size)

    bcx_limit = bcx_day_phase_limit(t)
    bcx_unlock_date = t["bcx_unlock_date"] if "bcx_unlock_date" in t.keys() else None
    bcx_finals_locked = bool(bcx_limit is not None and t["status"] != "completed")
    if user_active_series_card and bcx_limit is not None and user_entry:
        u_pseq = user_entry.get("current_phase_seq") or 0
        if u_pseq > bcx_limit:
            user_active_series_card["bcx_locked"] = True
            user_active_series_card["bcx_unlock_date"] = bcx_unlock_date

    user_has_active_match = bool(
        user_entry
        and user_entry.get("active_series_id")
        and not (user_active_series_card and user_active_series_card.get("bcx_locked"))
    )
    user_eliminated = bool(user_entry and user_entry.get("final_placement") and t["status"] != "completed")
    active_phase_obj = next((p for p in phases_timeline if p["phase_seq"] == active_phase_seq), None)
    can_advance_phase = bool(
        t["status"] != "completed"
        and not user_has_active_match
        and not (bcx_limit is not None and (active_phase_seq or 999) > bcx_limit)
    )

    phase_progress = {
        "current_phase": active_phase_seq or 1,
        "total_phases": len(phases_timeline),
        "current_phase_label": active_phase_obj["label"] if active_phase_obj else "Finalizado",
        "live_matches_count": active_phase_obj["ready_count"] if active_phase_obj else 0,
        "completed_matches_count": completed_series_cnt,
        "total_matches_count": max(1, total_series_cnt),
        "progress_pct": 100 if t["status"] == "completed" else min(99, round((completed_series_cnt / max(1, total_series_cnt)) * 100)),
        "can_advance_phase": can_advance_phase,
        "user_eliminated": user_eliminated,
        "bcx_finals_locked": bcx_finals_locked,
        "bcx_unlock_date": bcx_unlock_date,
    }

    return {
        "tournament": t_dict,
        "view": view,
        "rounds_summary": rounds_summary,
        "phases_timeline": phases_timeline,
        "phase_progress": phase_progress,
        "user_entry": user_entry,
        "user_active_series": user_active_series_card,
        "podium": podium,
        "series": series_list,
        "entries": entries,
        "total_entries": filtered_entries_total,
        "entries_page": entries_page,
        "entries_page_size": entries_page_size,
        "total_entries_pages": max(1, math.ceil(filtered_entries_total / entries_page_size)),
    }


@router.get("/ranked/overview")
def get_ranked_overview(career_id: int) -> dict:
    """Complete data feed for the dedicated Ranked Hub tab (1v1 & 2v2 queues, Valhallan progress, Legend XP, Comp, History)."""
    with get_conn() as conn:
        career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not career:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")

        user = conn.execute(
            """
            SELECT p.*, o.name AS org_name, o.tag AS org_tag
            FROM players p
            LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE p.id = ?
            """,
            (career["user_player_id"],),
        ).fetchone()
        uid = user["id"]

        reg_rank_1v1 = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND region = ? AND elo_1v1 > ?",
            (career_id, user["region"], user["elo_1v1"]),
        ).fetchone()[0]
        glob_rank_1v1 = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND elo_1v1 > ?",
            (career_id, user["elo_1v1"]),
        ).fetchone()[0]
        user_is_val = is_player_live_valhallan(
            conn, career_id, uid, user["region"], user["elo_1v1"], user["wins_1v1"]
        )
        main_leg_xp = get_legend_proficiency(conn, uid, user["main_legend"])
        leg_xp_list = list_player_legend_xp(conn, uid, limit=16)
        if not any(x["legend_name"] == main_leg_xp["legend_name"] for x in leg_xp_list):
            leg_xp_list.insert(0, main_leg_xp)

        # Active 2v2 Duos (Primary Camp Duo + ALL extra Ranked 2v2 Partners, each with separate Team ELO!)
        all_user_duos_rows = conn.execute(
            """
            SELECT d.*,
                   CASE WHEN d.player1_id = ? THEN d.player2_id ELSE d.player1_id END AS partner_id
            FROM duos d
            WHERE d.career_id = ? AND d.is_active = 1 AND (d.player1_id = ? OR d.player2_id = ?)
            ORDER BY d.is_camp_duo DESC, d.elo_2v2 DESC, d.id DESC
            """,
            (uid, career_id, uid, uid),
        ).fetchall()
        user_2v2_duos = []
        for d_row in all_user_duos_rows:
            partner = conn.execute(
                """
                SELECT p.*, o.name AS org_name, o.tag AS org_tag
                FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
                WHERE p.id = ?
                """,
                (d_row["partner_id"],),
            ).fetchone()
            if not partner:
                continue
            md10_done = bool(d_row["md10_completed"])
            rank_2v2 = None
            if md10_done:
                rank_2v2 = conn.execute(
                    "SELECT COUNT(*) + 1 FROM duos WHERE career_id = ? AND is_active = 1 AND md10_completed = 1 AND elo_2v2 > ?",
                    (career_id, d_row["elo_2v2"]),
                ).fetchone()[0]
            same_org = bool(user["organization_id"] and user["organization_id"] == partner["organization_id"])
            duo_is_val = is_duo_live_valhallan(
                conn, career_id, d_row["id"], d_row["region"] or user["region"],
                d_row["elo_2v2"], d_row["wins"] or 0, md10_done,
            )
            l1, l2 = resolve_duo_2v2_legends(conn, d_row)
            u_leg_2v2 = l1 if d_row["player1_id"] == uid else l2
            p_leg_2v2 = l2 if d_row["player1_id"] == uid else l1
            comp = get_or_init_comp_mastery(conn, career_id, d_row["id"], u_leg_2v2, p_leg_2v2)
            user_2v2_duos.append(
                {
                    **dict(d_row),
                    "md10_games": int(d_row["md10_games"] or 0),
                    "md10_completed": md10_done,
                    "is_camp_duo": bool(d_row["is_camp_duo"]),
                    "same_org": same_org,
                    "rank_2v2": rank_2v2,
                    "rank_info": (
                        rank_info_dict(d_row["elo_2v2"], d_row["wins"], is_valhallan_override=duo_is_val)
                        if md10_done
                        else unranked_rank_info_dict()
                    ),
                    "user_legend_2v2": u_leg_2v2,
                    "partner_legend_2v2": p_leg_2v2,
                    "user_legend_2v2_xp": get_legend_proficiency(conn, uid, u_leg_2v2),
                    "comp": comp,
                    "partner": {
                        "id": partner["id"],
                        "name": partner["name"],
                        "tagged_name": format_tagged_name(partner["name"], partner["org_name"], partner["org_tag"]),
                        "overall": partner["overall"],
                        "main_legend": partner["main_legend"],
                        "legend_portrait": resolve_player_portrait(p_leg_2v2, partner["equipped_skin_id"] if "equipped_skin_id" in partner.keys() else None),
                        **build_player_prestige_fields(conn, partner, active_legend=p_leg_2v2),
                    },
                }
            )
        active_duo = user_2v2_duos[0] if user_2v2_duos else None

        # Active 3v3 Trios (Primary Camp Trio + ALL extra Ranked 3v3 Trios!)
        from app.engine.trios import _enrich_trio_row
        trio_rows = conn.execute(
            """
            SELECT * FROM trios
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
            ORDER BY is_camp_trio DESC, elo_3v3 DESC, id DESC
            """,
            (career_id, uid, uid, uid),
        ).fetchall()
        user_3v3_trios = [_enrich_trio_row(conn, career_id, uid, r) for r in trio_rows]
        active_trio = user_3v3_trios[0] if user_3v3_trios else None

        # Any active (uncompleted) Ranked series
        active_ranked_rows = conn.execute(
            """
            SELECT * FROM series
            WHERE career_id = ? AND tournament_id IS NULL AND involves_user = 1
              AND status IN ('ready', 'in_progress')
            ORDER BY id DESC LIMIT 5
            """,
            (career_id,),
        ).fetchall()

        def enrich_ranked_row(sr) -> dict:
            sd = dict(sr)
            p1c = sr["p1_c_id"] if "p1_c_id" in sr.keys() else None
            p2c = sr["p2_c_id"] if "p2_c_id" in sr.keys() else None
            u_s = 1 if uid in (sr["p1_a_id"], sr["p1_b_id"], p1c) else 2
            opp_ids = [x for x in ([sr["p2_a_id"], sr["p2_b_id"], p2c] if u_s == 1 else [sr["p1_a_id"], sr["p1_b_id"], p1c]) if x]
            if opp_ids:
                opps = conn.execute(
                    f"""
                    SELECT p.name, p.overall, p.main_legend, p.equipped_skin_id, o.name AS org_name, o.tag AS org_tag
                    FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
                    WHERE p.id IN ({','.join('?' * len(opp_ids))})
                    """,
                    opp_ids,
                ).fetchall()
                sep = " / " if sr["mode"] == "3v3" else " & "
                sd["opponent_label"] = sep.join(format_tagged_name(o["name"], o["org_name"], o["org_tag"]) for o in opps)
                sd["opponent_overall"] = round(sum(o["overall"] for o in opps) / len(opps))
                sd["opponent_portrait"] = resolve_player_portrait(opps[0]["main_legend"], opps[0]["equipped_skin_id"])
            else:
                sd["opponent_label"] = "Adversário"
                sd["opponent_overall"] = 70
                sd["opponent_portrait"] = legend_portrait_url("Bödvar")
            sd["user_side"] = u_s
            sd["user_won"] = (sr["winner_side"] == u_s) if sr["winner_side"] else None
            return sd

        active_ranked = [enrich_ranked_row(r) for r in active_ranked_rows]

        recent_rows = conn.execute(
            """
            SELECT * FROM series
            WHERE career_id = ? AND tournament_id IS NULL AND involves_user = 1 AND status = 'completed'
            ORDER BY id DESC LIMIT 20
            """,
            (career_id,),
        ).fetchall()
        recent_ranked = [enrich_ranked_row(r) for r in recent_rows]
        user_prestige = build_player_prestige_fields(conn, user, active_legend=user["main_legend"])

    today_d = parse_iso_date(career["career_date"], career["season"], career["week"])
    md10_1v1_done = bool(career["md10_1v1_completed"]) if "md10_1v1_completed" in career.keys() else True
    md10_1v1_games = (
        int(career["md10_1v1_games"])
        if ("md10_1v1_games" in career.keys() and career["md10_1v1_games"] is not None)
        else 10
    )
    return {
        "career": {
            "id": career["id"],
            "season": career["season"],
            "week": career["week"],
            "current_date": today_d.isoformat(),
            "date_compact": format_date_compact_pt(today_d),
            "date_long": format_date_long_pt(today_d),
            "region": career["region"],
            "energy": career["energy"],
            "ranked_matches_this_week": int(career["ranked_matches_this_week"] or 0),
            "ranked_matches_limit": DAILY_RANKED_LIMIT,
            "ranked_split": int(career["ranked_split"] or 1) if "ranked_split" in career.keys() else 1,
            "md10_1v1_games": md10_1v1_games,
            "md10_1v1_completed": md10_1v1_done,
            "next_ranked_reset": get_next_ranked_reset_info(today_d.isoformat()),
        },
        "user_1v1": {
            "id": uid,
            "name": user["name"],
            "tagged_name": format_tagged_name(user["name"], user["org_name"], user["org_tag"]),
            "equipped_title": user["equipped_title"] if "equipped_title" in user.keys() else None,
            "main_legend": user["main_legend"],
            "legend_portrait": resolve_player_portrait(user["main_legend"], user["equipped_skin_id"] if "equipped_skin_id" in user.keys() else None),
            "overall": user["overall"],
            "elo_1v1": user["elo_1v1"],
            "peak_elo_1v1": user["peak_elo_1v1"],
            "wins_1v1": user["wins_1v1"],
            "losses_1v1": user["losses_1v1"],
            "regional_rank_1v1": reg_rank_1v1,
            "global_rank_1v1": glob_rank_1v1,
            "md10_games": md10_1v1_games,
            "md10_completed": md10_1v1_done,
            "rank_info": (
                rank_info_dict(user["elo_1v1"], user["wins_1v1"], reg_rank_1v1, is_valhallan_override=user_is_val)
                if md10_1v1_done
                else unranked_rank_info_dict()
            ),
            "main_legend_xp": main_leg_xp,
            **user_prestige,
            "valhallan_progress": {
                "elo": user["elo_1v1"],
                "elo_target": 2000,
                "wins": user["wins_1v1"],
                "wins_target": 100,
                "regional_rank": reg_rank_1v1,
                "rank_target": 100,
                "is_valhallan": user_is_val and md10_1v1_done,
            },
        },
        "active_duo": active_duo,
        "user_2v2_duos": user_2v2_duos,
        "active_trio": active_trio,
        "user_3v3_trios": user_3v3_trios,
        "active_ranked_series": active_ranked,
        "legend_xp_list": leg_xp_list,
        "recent_ranked": recent_ranked,
    }


@router.post("/ranked")
def start_ranked_series(career_id: int, req: RankedRequest = RankedRequest()) -> dict:
    """Ranked 1v1, Ranked 2v2 OR Ranked 3v3 Ladder match (NO Map Striking!)."""
    mode = req.mode if req.mode in ("1v1", "2v2", "3v3") else "1v1"
    with get_conn() as conn:
        try:
            sid = create_ranked_series(
                conn, career_id, mode=mode, best_of=req.best_of,
                partner_id=req.partner_id, trio_id=req.trio_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"series_id": sid, "mode": mode}


@router.post("/ranked/spam")
def spam_ranked_endpoint(career_id: int, req: SpamRankedRequest = SpamRankedRequest()) -> dict:
    """Batch-simulates ALL remaining daily Ranked matches (or `count`) for 1v1, 2v2 or 3v3!"""
    mode = req.mode if req.mode in ("1v1", "2v2", "3v3") else "1v1"
    with get_conn() as conn:
        try:
            res = spam_ranked_session(
                conn, career_id, mode=mode, partner_id=req.partner_id,
                count=req.count, trio_id=req.trio_id,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/series/{series_id}/rematch/request")
def request_rematch_endpoint(career_id: int, series_id: int) -> dict:
    """Calls your Ranked opponent for a Rematch — opponent accepts or declines."""
    with get_conn() as conn:
        try:
            res = request_ranked_rematch(conn, career_id, series_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/series/{series_id}/rematch/respond")
def respond_rematch_endpoint(career_id: int, series_id: int, req: RematchRespondRequest) -> dict:
    """Accepts or declines an incoming Ranked Rematch challenge from your opponent."""
    with get_conn() as conn:
        try:
            res = respond_ai_rematch(conn, career_id, series_id, accept=req.accept)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/series/{series_id}/map-strike")
def map_strike_endpoint(career_id: int, series_id: int, req: MapStrikeRequest) -> dict:
    """Interactive 1-2-1 Map Striking / Counterpick — Standard & Crew Battle Tournament matches ONLY (Kung Foot uses Kung Foot Arena)."""
    with get_conn() as conn:
        s = conn.execute("SELECT * FROM series WHERE id = ? AND career_id = ?", (series_id, career_id)).fetchone()
        if not s:
            raise HTTPException(status_code=404, detail="Série não encontrada")
        if s["tournament_id"]:
            t_var = conn.execute("SELECT game_mode_variant FROM tournaments WHERE id = ?", (s["tournament_id"],)).fetchone()
            if t_var and t_var["game_mode_variant"] in ("kung_foot", "brawlball"):
                arena = "Kung Foot Arena" if t_var["game_mode_variant"] == "kung_foot" else "Brawlball Arena"
                raise HTTPException(status_code=400, detail=f"Este modo especial sempre é jogado na {arena} (sem Map Striking)!")
        career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
        uid = career["user_player_id"]
        user_side = 1 if (s["p1_a_id"] == uid or s["p1_b_id"] == uid) else 2
        try:
            state = apply_map_strike_action(
                conn, s, user_side, map_name=req.map_name, auto_random=req.auto_random
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "map_strike": state}


@router.get("/series/{series_id}")
def get_matchday_briefing(career_id: int, series_id: int) -> dict:
    with get_conn() as conn:
        s = conn.execute(
            """
            SELECT s.*, t.name AS tournament_name, t.tier AS tournament_tier,
                   t.format AS tournament_format, t.banner_image AS tournament_banner,
                   t.bracket_size AS tournament_bracket_size,
                   COALESCE(t.game_mode_variant, 'standard') AS game_mode_variant
            FROM series s
            LEFT JOIN tournaments t ON t.id = s.tournament_id
            WHERE s.id = ? AND s.career_id = ?
            """,
            (series_id, career_id),
        ).fetchone()
        if not s:
            raise HTTPException(status_code=404, detail="Série não encontrada")

        career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
        user_id = career["user_player_id"]

        def load_fighter(pid: Optional[int], chem_bonus: int = 0, legend_override: Optional[str] = None) -> Optional[dict]:
            if not pid:
                return None
            p = conn.execute(
                """
                SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
                FROM players p
                LEFT JOIN organizations o ON o.id = p.organization_id
                WHERE p.id = ?
                """,
                (pid,),
            ).fetchone()
            if not p:
                return None
            d = dict(p)
            d.pop("elo_2v2_individual", None)
            d.pop("peak_elo_2v2_individual", None)
            active_leg = legend_override or p["main_legend"]
            d["match_legend"] = active_leg
            d["main_legend"] = active_leg
            d["bot_setup"] = asdict(overall_to_bot_difficulty(p["overall"], chem_bonus))
            sm = skin_metadata_for_legend(active_leg, p["equipped_skin_id"] if "equipped_skin_id" in p.keys() else None)
            d["legend_portrait"] = sm["portrait"]
            d["equipped_skin_name"] = sm["equipped_skin_name"]
            d["equipped_skin_category"] = sm["equipped_skin_category"]
            d["tagged_name"] = format_tagged_name(p["name"], p["org_name"], p["org_tag"])
            is_val = is_player_live_valhallan(
                conn, career_id, p["id"], p["region"], p["elo_1v1"], p["wins_1v1"]
            )
            d["rank_info"] = rank_info_dict(
                p["elo_1v1"], p["wins_1v1"], is_valhallan_override=is_val
            )
            if p["is_user"]:
                d["legend_xp"] = get_legend_proficiency(conn, p["id"], active_leg)
            d.update(build_player_prestige_fields(conn, p, active_legend=active_leg))
            return d

        def load_duo_meta(pa: Optional[int], pb: Optional[int]) -> tuple[int, Optional[str], Optional[str], Optional[dict]]:
            if not pa or not pb:
                return 55, None, None, None
            drow = conn.execute(
                """
                SELECT * FROM duos
                WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                ORDER BY is_active DESC LIMIT 1
                """,
                (career_id, pa, pb, pb, pa),
            ).fetchone()
            if not drow:
                return 55, None, None, None
            l1, l2 = resolve_duo_2v2_legends(conn, drow)
            leg_a = l1 if drow["player1_id"] == pa else l2
            leg_b = l2 if drow["player1_id"] == pa else l1
            comp = get_or_init_comp_mastery(conn, career_id, drow["id"], leg_a, leg_b)
            return int(drow["chemistry"] or 55), leg_a, leg_b, comp

        p1c_id = s["p1_c_id"] if "p1_c_id" in s.keys() else None
        p2c_id = s["p2_c_id"] if "p2_c_id" in s.keys() else None

        def load_trio_meta(pa: Optional[int], pb: Optional[int], pc: Optional[int]) -> tuple[int, Optional[str], Optional[str], Optional[str], Optional[dict]]:
            if not pa or not pb or not pc:
                return 55, None, None, None, None
            from app.engine.trios import evaluate_trio_comp, resolve_trio_3v3_legends
            trow = conn.execute(
                """
                SELECT * FROM trios
                WHERE career_id = ?
                  AND player1_id IN (?, ?, ?) AND player2_id IN (?, ?, ?) AND player3_id IN (?, ?, ?)
                ORDER BY is_active DESC, id DESC LIMIT 1
                """,
                (career_id, pa, pb, pc, pa, pb, pc, pa, pb, pc),
            ).fetchone()
            if not trow:
                return 55, None, None, None, None
            l1, l2, l3 = resolve_trio_3v3_legends(conn, trow)
            lmap = {trow["player1_id"]: l1, trow["player2_id"]: l2, trow["player3_id"]: l3}
            la, lb, lc = lmap.get(pa), lmap.get(pb), lmap.get(pc)
            comp = evaluate_trio_comp(conn, career_id, la or "Bödvar", lb or "Val", lc or "Ada")
            return int(trow["chemistry"] or 55), la, lb, lc, comp

        s1_leg_c = s2_leg_c = None
        if s["mode"] == "3v3":
            chem1, s1_leg_a, s1_leg_b, s1_leg_c, comp1 = load_trio_meta(s["p1_a_id"], s["p1_b_id"], p1c_id)
            chem2, s2_leg_a, s2_leg_b, s2_leg_c, comp2 = load_trio_meta(s["p2_a_id"], s["p2_b_id"], p2c_id)
        elif s["mode"] == "2v2":
            chem1, s1_leg_a, s1_leg_b, comp1 = load_duo_meta(s["p1_a_id"], s["p1_b_id"])
            chem2, s2_leg_a, s2_leg_b, comp2 = load_duo_meta(s["p2_a_id"], s["p2_b_id"])
        else:
            chem1 = chem2 = None
            s1_leg_a = s1_leg_b = s2_leg_a = s2_leg_b = None
            comp1 = comp2 = None

        user_side = 1 if user_id in (s["p1_a_id"], s["p1_b_id"], p1c_id) else (
            2 if user_id in (s["p2_a_id"], s["p2_b_id"], p2c_id) else 0
        )

        # User active duo/trio MD10 status for 2v2/3v3 matches
        user_duo_md10 = None
        if s["mode"] == "2v2" and user_side in (1, 2):
            ua, ub = (s["p1_a_id"], s["p1_b_id"]) if user_side == 1 else (s["p2_a_id"], s["p2_b_id"])
            if ua and ub:
                drow = conn.execute(
                    """
                    SELECT team_name, elo_2v2, md10_games, md10_completed
                    FROM duos
                    WHERE career_id = ? AND is_active = 1
                      AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
                    LIMIT 1
                    """,
                    (career_id, ua, ub, ub, ua),
                ).fetchone()
                if drow:
                    user_duo_md10 = {
                        "team_name": drow["team_name"],
                        "elo_2v2": drow["elo_2v2"],
                        "md10_games": int(drow["md10_games"] or 0),
                        "md10_completed": bool(drow["md10_completed"]),
                    }
        elif s["mode"] == "3v3" and user_side in (1, 2):
            ua, ub, uc = (s["p1_a_id"], s["p1_b_id"], p1c_id) if user_side == 1 else (s["p2_a_id"], s["p2_b_id"], p2c_id)
            if ua and ub and uc:
                trow = conn.execute(
                    """
                    SELECT team_name, elo_3v3, md10_games, md10_completed
                    FROM trios
                    WHERE career_id = ? AND is_active = 1
                      AND player1_id IN (?, ?, ?) AND player2_id IN (?, ?, ?) AND player3_id IN (?, ?, ?)
                    LIMIT 1
                    """,
                    (career_id, ua, ub, uc, ua, ub, uc, ua, ub, uc),
                ).fetchone()
                if trow:
                    user_duo_md10 = {
                        "team_name": trow["team_name"],
                        "elo_2v2": trow["elo_3v3"],
                        "md10_games": int(trow["md10_games"] or 0),
                        "md10_completed": bool(trow["md10_completed"]),
                    }

        def is_pair_same_org(pa: Optional[int], pb: Optional[int]) -> bool:
            if not pa or not pb:
                return False
            rows = conn.execute(
                "SELECT organization_id FROM players WHERE id IN (?, ?)", (pa, pb)
            ).fetchall()
            return (
                len(rows) == 2
                and rows[0]["organization_id"] is not None
                and rows[0]["organization_id"] == rows[1]["organization_id"]
            )

        same_org1 = is_pair_same_org(s["p1_a_id"], s["p1_b_id"]) if s["mode"] in ("2v2", "3v3") else False
        same_org2 = is_pair_same_org(s["p2_a_id"], s["p2_b_id"]) if s["mode"] in ("2v2", "3v3") else False
        side1_mod = chemistry_to_bot_modifier(chem1, same_org=same_org1) if (s["mode"] in ("2v2", "3v3") and chem1 is not None) else 0
        side2_mod = chemistry_to_bot_modifier(chem2, same_org=same_org2) if (s["mode"] in ("2v2", "3v3") and chem2 is not None) else 0

        p1a = load_fighter(s["p1_a_id"], side1_mod if user_side == 1 else 0, legend_override=s1_leg_a)
        p1b = load_fighter(s["p1_b_id"], side1_mod if user_side == 1 else 0, legend_override=s1_leg_b)
        p1c = load_fighter(p1c_id, side1_mod if user_side == 1 else 0, legend_override=s1_leg_c)
        p2a = load_fighter(s["p2_a_id"], side2_mod if user_side == 2 else 0, legend_override=s2_leg_a)
        p2b = load_fighter(s["p2_b_id"], side2_mod if user_side == 2 else 0, legend_override=s2_leg_b)
        p2c = load_fighter(p2c_id, side2_mod if user_side == 2 else 0, legend_override=s2_leg_c)

        games = []
        box_agg: dict[int, dict] = {}
        for g_row in conn.execute("SELECT * FROM games WHERE series_id = ? ORDER BY game_number ASC", (series_id,)).fetchall():
            gd = dict(g_row)
            p_stats = []
            if gd.get("player_stats_json"):
                try:
                    p_stats = json.loads(gd["player_stats_json"])
                except Exception:
                    p_stats = []
            gd["player_stats"] = p_stats
            for ps in p_stats:
                pid_k = int(ps["player_id"])
                if pid_k not in box_agg:
                    box_agg[pid_k] = {
                        "player_id": pid_k,
                        "name": ps["name"],
                        "side": ps["side"],
                        "is_user": bool(ps.get("is_user")),
                        "legend": ps.get("legend", ""),
                        "damage_dealt": 0,
                        "damage_taken": 0,
                        "kos": 0,
                        "falls": 0,
                    }
                box_agg[pid_k]["damage_dealt"] += round(float(ps.get("damage_dealt") or 0))
                box_agg[pid_k]["damage_taken"] += round(float(ps.get("damage_taken") or 0))
                box_agg[pid_k]["kos"] += int(ps.get("kos") or 0)
                box_agg[pid_k]["falls"] += int(ps.get("falls") or 0)
            games.append(gd)

        series_box_score = sorted(box_agg.values(), key=lambda x: (x["side"], 0 if x["is_user"] else 1, -x["damage_dealt"]))

        # Individual 2v2 ELOs are strictly shown ONLY POST-MATCH when series is completed!
        post_match_2v2_ind = None
        if s["mode"] == "2v2" and s["status"] == "completed" and "post_match_2v2_ind_json" in s.keys() and s["post_match_2v2_ind_json"]:
            try:
                post_match_2v2_ind = json.loads(s["post_match_2v2_ind_json"])
            except Exception:
                post_match_2v2_ind = None

        # Map Striking ONLY for Tournament matches (NOT Ranked, NOT Kung Foot / Brawlball fixed arenas!)
        variant = s["game_mode_variant"] if "game_mode_variant" in s.keys() else "standard"
        fixed_arena = variant in ("kung_foot", "brawlball")
        map_strike = get_or_init_strike_state(conn, s, user_side) if (s["tournament_id"] and not fixed_arena) else None

        maps = TOURNAMENT_MAPS_2V2 if s["mode"] in ("2v2", "3v3") else TOURNAMENT_MAPS_1V1
        next_game_num = len(games) + 1
        if variant == "kung_foot":
            suggested_map = "Kung Foot Arena"
            mode_label = "Kung Foot 2v2 (Primeiro a 5 Gols)"
            rules_label = "Kung Foot • 5 Gols • 3:00 • Sem Gadgets • Mapa Fixo: Kung Foot Arena"
        elif variant == "brawlball":
            suggested_map = "Brawlball Arena"
            mode_label = "Brawlball 2v2 (Primeiro a 5 Gols)"
            rules_label = "Brawlball • 5 Gols • 3:00 • Sem Gadgets • Mapa Fixo: Brawlball Arena"
        elif variant == "triples":
            suggested_map = (
                map_strike["picked_map"]
                if (map_strike and map_strike.get("picked_map"))
                else maps[(series_id + next_game_num) % len(maps)]
            )
            mode_label = "Eternal Sports Triples 3v3"
            rules_label = "3v3 Padrão • 3 Stocks • 8:00 • Team Damage: ON • Gadgets: OFF"
        elif variant == "crew_battle":
            suggested_map = (
                map_strike["picked_map"]
                if (map_strike and map_strike.get("picked_map"))
                else TOURNAMENT_MAPS_1V1[(series_id + next_game_num) % len(TOURNAMENT_MAPS_1V1)]
            )
            mode_label = "3v3 Crew Battle — Modo Sobrevivência (3× 1v1)"
            rules_label = "Modo Sobrevivência • 3 Stocks/Player (9/Crew) • Vencedor mantém os stocks restantes e enfrenta o próximo!"
        else:
            suggested_map = (
                map_strike["picked_map"]
                if (map_strike and map_strike.get("picked_map"))
                else maps[(series_id + next_game_num) % len(maps)]
            )
            mode_label = (
                "3v3 Stock (Team Damage: ON)"
                if s["mode"] == "3v3"
                else ("2v2 Stock (Team Damage: ON)" if s["mode"] == "2v2" else "1v1 Stock")
            )
            rules_label = "3 Stocks • 8:00 • Gadgets: OFF • Test Features: OFF"

        bots_setup = []
        if user_side in (1, 2):
            allies = [p for p in ([p1a, p1b, p1c] if user_side == 1 else [p2a, p2b, p2c]) if p and not p["is_user"]]
            enemies = [p for p in ([p2a, p2b, p2c] if user_side == 1 else [p1a, p1b, p1c]) if p]
            for ally in allies:
                bots_setup.append(
                    {
                        "role": "Seu Parceiro (Bot Aliado)",
                        "team_color": "Mesmo Time que Você",
                        "player_name": ally["tagged_name"],
                        "legend": ally["main_legend"],
                        "legend_portrait": ally["legend_portrait"],
                        "overall": ally["overall"],
                        "difficulty": ally["bot_setup"]["difficulty"],
                        "difficulty_color": ally["bot_setup"]["color"],
                        "note": f"Química da dupla: {chem1 if user_side == 1 else chem2}/100",
                    }
                )
            for idx, en in enumerate(enemies, start=1):
                bots_setup.append(
                    {
                        "role": f"Adversário {idx} (Bot Rival)" if len(enemies) > 1 else "Adversário (Bot Rival)",
                        "team_color": "Time Inimigo",
                        "player_name": en["tagged_name"],
                        "legend": en["main_legend"],
                        "legend_portrait": en["legend_portrait"],
                        "overall": en["overall"],
                        "difficulty": en["bot_setup"]["difficulty"],
                        "difficulty_color": en["bot_setup"]["color"],
                        "note": f"{en['region']} • {en['org_name'] or 'Free Agent'}",
                    }
                )

        opp_primary_id = (p2a["id"] if user_side == 1 else p1a["id"]) if (p1a and p2a and user_side in (1, 2)) else None
        h2h = {"user_wins": 0, "opp_wins": 0}
        if opp_primary_id:
            past = conn.execute(
                """
                SELECT p1_a_id, p1_b_id, p2_a_id, p2_b_id, winner_side
                FROM series
                WHERE career_id = ? AND status = 'completed' AND mode = ?
                  AND tournament_id IS NOT NULL
                  AND (
                    ((p1_a_id = ? OR p1_b_id = ?) AND (p2_a_id = ? OR p2_b_id = ?))
                    OR ((p2_a_id = ? OR p2_b_id = ?) AND (p1_a_id = ? OR p1_b_id = ?))
                  )
                """,
                (
                    career_id, s["mode"],
                    user_id, user_id, opp_primary_id, opp_primary_id,
                    user_id, user_id, opp_primary_id, opp_primary_id,
                ),
            ).fetchall()
            for r in past:
                u_s = 1 if (r["p1_a_id"] == user_id or r["p1_b_id"] == user_id) else 2
                if r["winner_side"] == u_s:
                    h2h["user_wins"] += 1
                else:
                    h2h["opp_wins"] += 1

        rivalry_info = None
        if opp_primary_id and s["tournament_id"]:
            from app.engine.longevity import get_rivalry_info
            rivalry_info = get_rivalry_info(conn, career_id, int(opp_primary_id), mode=s["mode"])

        is_lan_stage = False
        if s["tournament_id"]:
            tt_r = conn.execute("SELECT tier FROM tournaments WHERE id = ?", (s["tournament_id"],)).fetchone()
            if tt_r and tt_r["tier"] in ("lan", "bcx"):
                is_lan_stage = True

        is_ranked_completed = (s["tournament_id"] is None) and (s["status"] == "completed")
        r_status = (s["rematch_status"] if "rematch_status" in s.keys() else None) or "none"
        rematch_info = {
            "eligible": is_ranked_completed,
            "status": r_status,
            "ai_offered": is_ranked_completed and r_status == "ai_pending",
            "can_request": is_ranked_completed and r_status == "none" and (career["ranked_matches_this_week"] or 0) < DAILY_RANKED_LIMIT,
            "rematch_series_id": s["rematch_series_id"] if "rematch_series_id" in s.keys() else None,
            "is_rematch": bool(s["is_rematch"] if "is_rematch" in s.keys() else 0),
        }

        from app.engine.crew_battle import get_or_init_crew_state
        crew_state = get_or_init_crew_state(conn, s) if variant == "crew_battle" else None

    return {
        "series": dict(s),
        "is_tournament": bool(s["tournament_id"]),
        "map_strike": map_strike,
        "crew_state": crew_state,
        "user_side": user_side,
        "user_duo_md10": user_duo_md10,
        "rematch": rematch_info,
        "side1": {"players": [p for p in (p1a, p1b, p1c) if p], "chemistry": chem1, "same_org": same_org1, "comp": comp1},
        "side2": {"players": [p for p in (p2a, p2b, p2c) if p], "chemistry": chem2, "same_org": same_org2, "comp": comp2},
        "games": games,
        "series_box_score": series_box_score,
        "post_match_2v2_individual": post_match_2v2_ind,
        "h2h": h2h,
        "rivalry": rivalry_info,
        "is_lan_stage": is_lan_stage,
        "room_setup": {
            "mode_label": mode_label,
            "rules": rules_label,
            "game_mode_variant": variant,
            "best_of": s["best_of"],
            "next_game_number": next_game_num,
            "suggested_map": suggested_map,
            "bots": bots_setup,
            "steam_uri": STEAM_BRAWLHALLA_URI,
        },
    }


class CrewOrderRequest(BaseModel):
    player_ids: list[int]


@router.post("/series/{series_id}/crew-order")
def set_crew_battle_order(career_id: int, series_id: int, req: CrewOrderRequest) -> dict:
    """Reorders the user's 3 fighters (Starter / Mid / Anchor) before Bout #1 of a Survival Crew Battle."""
    from app.engine.crew_battle import reorder_crew_lineup
    with get_conn() as conn:
        s = conn.execute("SELECT * FROM series WHERE id = ? AND career_id = ?", (series_id, career_id)).fetchone()
        if not s:
            raise HTTPException(status_code=404, detail="Série não encontrada")
        career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
        uid = career["user_player_id"] if career else -1
        p1c = s["p1_c_id"] if "p1_c_id" in s.keys() else None
        user_side = 1 if uid in (s["p1_a_id"], s["p1_b_id"], p1c) else 2
        try:
            st = reorder_crew_lineup(conn, series_id, user_side, req.player_ids)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "crew_state": st}


@router.post("/series/{series_id}/simulate-game")
def simulate_one_game(career_id: int, series_id: int) -> dict:
    from app.engine.brackets import bcx_day_phase_limit, compute_series_phase
    from app.engine.crew_battle import is_crew_battle_series, simulate_crew_bout
    with get_conn() as conn:
        s = conn.execute("SELECT * FROM series WHERE id = ? AND career_id = ?", (series_id, career_id)).fetchone()
        if not s:
            raise HTTPException(status_code=404, detail="Série não encontrada")
        if s["status"] not in ("ready", "in_progress"):
            raise HTTPException(status_code=400, detail="Série já finalizada ou aguardando definição")
        if s["tournament_id"]:
            t_chk = conn.execute("SELECT * FROM tournaments WHERE id = ?", (s["tournament_id"],)).fetchone()
            lim = bcx_day_phase_limit(t_chk) if t_chk else None
            if lim is not None and compute_series_phase(t_chk["format"], int(t_chk["bracket_size"] or 16), s["bracket_section"], s["round_num"]) > lim:
                stage_lbl = "Top 4 (2v2)" if t_chk["mode"] == "2v2" else "Top 8 (1v1)"
                raise HTTPException(
                    status_code=400,
                    detail=f"🏟️ Finais {stage_lbl} da BCX reservadas para o Championship Sunday (Domingo)! Avance o dia para disputar a reta final no palco principal!",
                )
        career = conn.execute("SELECT energy FROM careers WHERE id = ?", (career_id,)).fetchone()
        gnum = s["score1"] + s["score2"] + 1
        sim = (
            simulate_crew_bout(conn, s, user_energy=career["energy"], rng=random.Random())
            if is_crew_battle_series(conn, s)
            else simulate_single_game(conn, s, gnum, user_energy=career["energy"], rng=random.Random())
        )
        res = record_game_and_advance(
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
        conn.execute("UPDATE series SET map_strike_json = NULL WHERE id = ?", (series_id,))
        if res["series_completed"] and s["tournament_id"]:
            auto_simulate_cpu_series(conn, s["tournament_id"])
    return {"ok": True, "game": asdict(sim), **res}


@router.post("/series/{series_id}/simulate-all")
def simulate_full_series(career_id: int, series_id: int) -> dict:
    from app.engine.brackets import bcx_day_phase_limit, compute_series_phase
    with get_conn() as conn:
        s = conn.execute("SELECT * FROM series WHERE id = ? AND career_id = ?", (series_id, career_id)).fetchone()
        if not s:
            raise HTTPException(status_code=404, detail="Série não encontrada")
        if s["tournament_id"]:
            t_chk = conn.execute("SELECT * FROM tournaments WHERE id = ?", (s["tournament_id"],)).fetchone()
            lim = bcx_day_phase_limit(t_chk) if t_chk else None
            if lim is not None and compute_series_phase(t_chk["format"], int(t_chk["bracket_size"] or 16), s["bracket_section"], s["round_num"]) > lim:
                stage_lbl = "Top 4 (2v2)" if t_chk["mode"] == "2v2" else "Top 8 (1v1)"
                raise HTTPException(
                    status_code=400,
                    detail=f"🏟️ Finais {stage_lbl} da BCX reservadas para o Championship Sunday (Domingo)! Avance o dia para disputar as Finais!",
                )
        career = conn.execute("SELECT energy FROM careers WHERE id = ?", (career_id,)).fetchone()
        res = simulate_series_remaining(conn, series_id, user_energy=career["energy"])
        conn.execute("UPDATE series SET map_strike_json = NULL WHERE id = ?", (series_id,))
        if s["tournament_id"]:
            auto_simulate_cpu_series(conn, s["tournament_id"])
    return {"ok": True, **res}


@router.post("/series/{series_id}/record-game")
def record_played_game(career_id: int, series_id: int, req: RecordGameRequest) -> dict:
    from app.engine.brackets import bcx_day_phase_limit, compute_series_phase
    with get_conn() as conn:
        s = conn.execute("SELECT * FROM series WHERE id = ? AND career_id = ?", (series_id, career_id)).fetchone()
        if not s:
            raise HTTPException(status_code=404, detail="Série não encontrada")
        if s["tournament_id"]:
            t_chk = conn.execute("SELECT * FROM tournaments WHERE id = ?", (s["tournament_id"],)).fetchone()
            lim = bcx_day_phase_limit(t_chk) if t_chk else None
            if lim is not None and compute_series_phase(t_chk["format"], int(t_chk["bracket_size"] or 16), s["bracket_section"], s["round_num"]) > lim:
                stage_lbl = "Top 4 (2v2)" if t_chk["mode"] == "2v2" else "Top 8 (1v1)"
                raise HTTPException(
                    status_code=400,
                    detail=f"🏟️ Finais {stage_lbl} da BCX reservadas para o Championship Sunday (Domingo)! Avance o dia para disputar as Finais!",
                )

        # Synthesize per-player box score stats when user reports manual DMG / KOs so Series Box Score populates!
        manual_player_stats = None
        if any(
            v is not None
            for v in (req.user_damage_dealt, req.user_damage_taken, req.user_kos, req.user_falls, req.opp_damage_dealt)
        ):
            career_row = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
            uid = career_row["user_player_id"] if career_row else -1
            p1c_id = s["p1_c_id"] if "p1_c_id" in s.keys() else None
            p2c_id = s["p2_c_id"] if "p2_c_id" in s.keys() else None
            u_side = 1 if uid in (s["p1_a_id"], s["p1_b_id"], p1c_id) else 2
            pids = [
                (1, s["p1_a_id"], req.p1_a_legend),
                (1, s["p1_b_id"], req.p1_b_legend),
                (1, p1c_id, req.p1_c_legend),
                (2, s["p2_a_id"], req.p2_a_legend),
                (2, s["p2_b_id"], req.p2_b_legend),
                (2, p2c_id, req.p2_c_legend),
            ]
            u_dmg = round(float(req.user_damage_dealt or 0.0), 1)
            u_taken = round(float(req.user_damage_taken if req.user_damage_taken is not None else (req.opp_damage_dealt or 0.0)), 1)
            opp_dmg = round(float(req.opp_damage_dealt if req.opp_damage_dealt is not None else u_taken), 1)
            u_won = req.winner_side == u_side
            u_kos = int(req.user_kos) if req.user_kos is not None else (3 if u_won else max(0, 3 - req.stocks_remaining))
            u_falls = int(req.user_falls) if req.user_falls is not None else (max(0, 3 - req.stocks_remaining) if u_won else 3)
            o_kos = int(req.opp_kos) if req.opp_kos is not None else (u_falls if s["mode"] == "1v1" else (3 if not u_won else max(0, 3 - req.stocks_remaining)))
            o_falls = u_kos if s["mode"] == "1v1" else (3 if u_won else max(0, 3 - req.stocks_remaining))

            manual_player_stats = []
            for side_idx, pid, leg_ov in pids:
                if not pid:
                    continue
                prow = conn.execute("SELECT id, name, is_user, main_legend FROM players WHERE id = ?", (pid,)).fetchone()
                if not prow:
                    continue
                is_u = bool(prow["is_user"])
                leg_used = leg_ov or prow["main_legend"]
                if is_u:
                    manual_player_stats.append({
                        "player_id": prow["id"],
                        "name": prow["name"],
                        "side": side_idx,
                        "is_user": True,
                        "legend": leg_used,
                        "damage_dealt": u_dmg,
                        "damage_taken": u_taken,
                        "kos": u_kos,
                        "falls": u_falls,
                    })
                elif side_idx == u_side:
                    # 2v2 Ally estimate when reporting manually
                    manual_player_stats.append({
                        "player_id": prow["id"],
                        "name": prow["name"],
                        "side": side_idx,
                        "is_user": False,
                        "legend": leg_used,
                        "damage_dealt": round(u_dmg * 0.92, 1),
                        "damage_taken": round(u_taken * 0.95, 1),
                        "kos": max(0, (6 if u_won else 6 - req.stocks_remaining) - u_kos),
                        "falls": max(0, (6 - req.stocks_remaining if u_won else 6) - u_falls),
                    })
                else:
                    # Opponent (1v1 exact mirror, 2v2 split evenly)
                    div = 2 if s["mode"] == "2v2" else 1
                    manual_player_stats.append({
                        "player_id": prow["id"],
                        "name": prow["name"],
                        "side": side_idx,
                        "is_user": False,
                        "legend": leg_used,
                        "damage_dealt": round(opp_dmg / div, 1),
                        "damage_taken": round(u_dmg / div, 1),
                        "kos": max(0, round(o_kos / div)),
                        "falls": max(0, round(o_falls / div)),
                    })

        try:
            res = record_game_and_advance(
                conn=conn,
                series_id=series_id,
                winner_side=req.winner_side,
                map_name=req.map_name,
                stocks_remaining=req.stocks_remaining,
                duration_seconds=req.duration_seconds,
                p1_a_legend=req.p1_a_legend,
                p1_b_legend=req.p1_b_legend,
                p1_c_legend=req.p1_c_legend,
                p2_a_legend=req.p2_a_legend,
                p2_b_legend=req.p2_b_legend,
                p2_c_legend=req.p2_c_legend,
                user_damage_dealt=req.user_damage_dealt,
                user_damage_taken=req.user_damage_taken,
                user_kos=req.user_kos,
                user_falls=req.user_falls,
                user_suicides=req.user_suicides,
                opp_damage_dealt=req.opp_damage_dealt,
                player_stats=manual_player_stats,
                source=req.source,
                replay_file=req.replay_file,
                screenshot_file=None,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

        conn.execute("UPDATE series SET map_strike_json = NULL WHERE id = ?", (series_id,))
        if res["series_completed"] and s["tournament_id"]:
            auto_simulate_cpu_series(conn, s["tournament_id"])
    return {"ok": True, **res}
