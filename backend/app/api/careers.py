"""Career save management, Dashboard HQ, Training, Advance Week, and Excel Importer API."""

import calendar as pycal
from dataclasses import asdict
import json
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from pydantic import BaseModel, Field

from app.config import DEFAULT_REPLAYS_DIR, STEAM_BRAWLHALLA_URI
from app.data.api_sync import load_master_cache
from app.data.excel_importer import import_players_into_career
from app.data.legends import (
    ALL_WEAPONS,
    LEGENDS,
    get_legend_info,
    legend_portrait_url,
    normalize_legend,
)
from app.data.skins import resolve_player_portrait, skin_metadata_for_legend
from app.engine.skins import sync_equipped_skin_for_main_legend
from app.data.maps import TOURNAMENT_MAPS_1V1, TOURNAMENT_MAPS_2V2
from app.data.world_seed import ARCHETYPES, create_new_career
from app.db.database import get_conn
from app.engine.calendar import (
    build_month_calendar,
    format_date_compact_pt,
    format_date_long_pt,
    format_date_short_pt,
    get_next_upcoming_events,
    parse_iso_date,
)
from app.engine.career import perform_weekly_training
from app.engine.difficulty import chemistry_to_bot_modifier, overall_to_bot_difficulty
from app.engine.meta_2v2 import (
    build_player_prestige_fields,
    get_legend_proficiency,
    get_or_init_comp_mastery,
    list_player_legend_xp,
    resolve_duo_2v2_legends,
)
from app.engine.profiles import get_friends_list
from app.engine.ranks import (
    format_tagged_name,
    is_duo_live_valhallan,
    is_player_live_valhallan,
    rank_info_dict,
    unranked_rank_info_dict,
)
from app.engine.season import (
    DAILY_RANKED_LIMIT,
    advance_day,
    advance_week,
    get_next_ranked_reset_info,
    get_season_schedule,
)
from app.replay.watcher import watcher_manager
from app.version import APP_VERSION

router = APIRouter(prefix="/api", tags=["careers"])


class CreateCareerRequest(BaseModel):
    player_name: str = Field(..., min_length=2, max_length=30)
    region: str = Field(default="BRZ")
    main_legend: str = Field(default="Mordex")
    archetype: str = Field(default="All-Rounder")
    starting_tier: str = Field(default="gold")  # silver | gold | platinum | diamond
    replays_dir: Optional[str] = None


class UpdateSettingsRequest(BaseModel):
    replays_dir: Optional[str] = None
    main_legend: Optional[str] = None
    secondary_legend: Optional[str] = None


class TrainRequest(BaseModel):
    focus: str


class AdvanceDayRequest(BaseModel):
    days: int = Field(default=1, ge=1, le=60)
    skip_to_event: bool = False
    target_date: Optional[str] = None


@router.get("/meta")
def get_meta() -> dict:
    cache = load_master_cache()
    legends_out = []
    for leg in LEGENDS:
        d = asdict(leg)
        d["portrait_url"] = f"/assets/legends/{leg.portrait_file}"
        legends_out.append(d)
    return {
        "legends": legends_out,
        "weapons": ALL_WEAPONS,
        "maps_1v1": TOURNAMENT_MAPS_1V1,
        "maps_2v2": TOURNAMENT_MAPS_2V2,
        "archetypes": ARCHETYPES,
        "regions": ["BRZ", "US-E", "US-W", "EU", "MENA", "SAF", "SEA", "AUS", "JPN"],
        "default_replays_dir": str(DEFAULT_REPLAYS_DIR),
        "steam_uri": STEAM_BRAWLHALLA_URI,
        "app_version": APP_VERSION,
        "master_db_players": cache.get("total_players", 0) if cache else 0,
        "master_db_teams_2v2": cache.get("total_teams_2v2", 0) if cache else 0,
        "master_db_synced_at": cache.get("synced_at") if cache else None,
    }


@router.get("/careers")
def list_careers() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            """
            SELECT c.*, p.name AS player_name, p.main_legend, p.equipped_skin_id, p.overall, p.potential,
                   p.elo_1v1, p.elo_2v2, p.wins_1v1, p.titles_1v1, p.titles_2v2,
                   o.name AS org_name, o.color_hex AS org_color
            FROM careers c
            LEFT JOIN players p ON p.id = c.user_player_id
            LEFT JOIN organizations o ON o.id = p.organization_id
            ORDER BY c.updated_at DESC
            """
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            c_date = parse_iso_date(d.get("career_date"), d.get("season", 1), d.get("week", 1))
            d["current_date"] = c_date.isoformat()
            d["date_short"] = format_date_short_pt(c_date)
            d["date_compact"] = format_date_compact_pt(c_date)
            d["legend_portrait"] = resolve_player_portrait(d.get("main_legend") or "Mordex", d.get("equipped_skin_id"))
            is_val = (
                is_player_live_valhallan(
                    conn, r["id"], r["user_player_id"], r["region"], r["elo_1v1"] or 1500, r["wins_1v1"] or 0
                )
                if r["user_player_id"]
                else False
            )
            d["rank_info"] = rank_info_dict(
                d.get("elo_1v1") or 1500, d.get("wins_1v1") or 0, is_valhallan_override=is_val
            )
            out.append(d)
    return out


@router.post("/careers")
def create_career_endpoint(req: CreateCareerRequest) -> dict:
    with get_conn() as conn:
        cid = create_new_career(
            conn=conn,
            player_name=req.player_name,
            region=req.region,
            main_legend=req.main_legend,
            archetype=req.archetype,
            starting_tier=req.starting_tier,
            replays_dir=req.replays_dir,
        )
        career = conn.execute("SELECT * FROM careers WHERE id = ?", (cid,)).fetchone()
    if career and career["replays_dir"]:
        watcher_manager.start(Path(career["replays_dir"]))
    return {"career_id": cid, "career": dict(career)}


@router.delete("/careers/{career_id}")
def delete_career(career_id: int) -> dict:
    with get_conn() as conn:
        exists = conn.execute("SELECT 1 FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not exists:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        # Fast indexed deletion across 45,000+ players (avoids slow unindexed SQLite ON DELETE CASCADE scans!)
        conn.execute("PRAGMA foreign_keys = OFF;")
        try:
            conn.execute(
                "DELETE FROM games WHERE series_id IN (SELECT id FROM series WHERE career_id = ?)",
                (career_id,),
            )
            conn.execute(
                "DELETE FROM tournament_entries WHERE tournament_id IN (SELECT id FROM tournaments WHERE career_id = ?)",
                (career_id,),
            )
            for tbl in (
                "series",
                "tournaments",
                "character_chat_messages",
                "character_relationships",
                "player_skins",
                "duo_interactions",
                "duo_comp_mastery",
                "duos",
                "trios",
                "player_legend_xp",
                "player_titles",
                "friends",
                "elo_history",
                "contracts",
                "season_awards",
                "rivalries",
                "career_hall_of_fame",
                "org_player_goals",
                "org_duo_trials",
                "org_player_camp_results",
                "org_finance_logs",
                "press_conferences",
                "creator_posts",
                "creator_profiles",
                "inbox_messages",
                "news_feed",
                "trophies",
                "sponsors",
                "upgrades",
                "players",
                "organizations",
            ):
                conn.execute(f"DELETE FROM {tbl} WHERE career_id = ?", (career_id,))
            conn.execute("DELETE FROM careers WHERE id = ?", (career_id,))
        finally:
            conn.execute("PRAGMA foreign_keys = ON;")
    return {"deleted": career_id}


@router.patch("/careers/{career_id}/settings")
def update_career_settings(career_id: int, req: UpdateSettingsRequest) -> dict:
    with get_conn() as conn:
        c = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not c:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        if req.replays_dir is not None:
            conn.execute("UPDATE careers SET replays_dir = ? WHERE id = ?", (req.replays_dir.strip(), career_id))
            watcher_manager.start(Path(req.replays_dir.strip()))
        if req.main_legend:
            leg = normalize_legend(req.main_legend)
            info = get_legend_info(leg)
            xp_row = conn.execute(
                "SELECT level, xp FROM player_legend_xp WHERE player_id = ? AND legend_name = ?",
                (c["user_player_id"], leg),
            ).fetchone()
            new_mlv = max(1, int(xp_row["level"])) if xp_row else 1
            new_mxp = max(0, int(xp_row["xp"])) if xp_row else 0
            conn.execute(
                "UPDATE players SET main_legend = ?, main_legend_level = ?, main_legend_xp = ?, weapon1 = ?, weapon2 = ?, career_phase = CASE WHEN career_phase = 'slump' THEN 'normal' ELSE career_phase END, phase_weeks_left = CASE WHEN career_phase = 'slump' THEN 0 ELSE phase_weeks_left END WHERE id = ?",
                (leg, new_mlv, new_mxp, info.weapon1, info.weapon2, c["user_player_id"]),
            )
            sync_equipped_skin_for_main_legend(conn, career_id, c["user_player_id"])
        if req.secondary_legend:
            leg2 = normalize_legend(req.secondary_legend)
            xp2_row = conn.execute(
                "SELECT level FROM player_legend_xp WHERE player_id = ? AND legend_name = ?",
                (c["user_player_id"], leg2),
            ).fetchone()
            new_slv = max(1, int(xp2_row["level"])) if xp2_row else 1
            conn.execute(
                "UPDATE players SET secondary_legend = ?, secondary_legend_level = ? WHERE id = ?",
                (leg2, new_slv, c["user_player_id"]),
            )
    return {"ok": True, "watcher": watcher_manager.status()}


@router.get("/careers/{career_id}/dashboard")
def get_dashboard(career_id: int) -> dict:
    with get_conn() as conn:
        career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not career:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")

        user = conn.execute(
            """
            SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.tier AS org_tier,
                   o.color_hex AS org_color, o.is_user_owned AS org_is_user_owned
            FROM players p
            LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE p.id = ?
            """,
            (career["user_player_id"],),
        ).fetchone()

        global_rank_1v1 = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND elo_1v1 > ?",
            (career_id, user["elo_1v1"]),
        ).fetchone()[0]
        regional_rank_1v1 = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND region = ? AND elo_1v1 > ?",
            (career_id, user["region"], user["elo_1v1"]),
        ).fetchone()[0]
        pr_rank_region_1v1 = conn.execute(
            "SELECT COUNT(*) + 1 FROM players WHERE career_id = ? AND region = ? AND pr_score_1v1 > ?",
            (career_id, user["region"], float(user["pr_score_1v1"] or 0.0)),
        ).fetchone()[0]

        duo_row = conn.execute(
            """
            SELECT d.*,
                   CASE WHEN d.player1_id = ? THEN d.player2_id ELSE d.player1_id END AS partner_id
            FROM duos d
            WHERE d.career_id = ? AND d.is_active = 1 AND (d.player1_id = ? OR d.player2_id = ?)
            ORDER BY d.is_camp_duo DESC, d.elo_2v2 DESC, d.id DESC
            LIMIT 1
            """,
            (user["id"], career_id, user["id"], user["id"]),
        ).fetchone()
        active_duo = None
        if duo_row:
            partner = conn.execute(
                """
                SELECT p.*, o.name AS org_name, o.tag AS org_tag FROM players p
                LEFT JOIN organizations o ON o.id = p.organization_id
                WHERE p.id = ?
                """,
                (duo_row["partner_id"],),
            ).fetchone()
            md10_done = bool(duo_row["md10_completed"])
            rank_2v2 = None
            if md10_done:
                rank_2v2 = conn.execute(
                    """
                    SELECT COUNT(*) + 1 FROM duos
                    WHERE career_id = ? AND is_active = 1 AND md10_completed = 1 AND elo_2v2 > ?
                    """,
                    (career_id, duo_row["elo_2v2"]),
                ).fetchone()[0]
            same_org_duo = bool(user["organization_id"] and user["organization_id"] == partner["organization_id"])
            chem_mod = chemistry_to_bot_modifier(duo_row["chemistry"], same_org=same_org_duo)
            bot_info = overall_to_bot_difficulty(partner["overall"], chem_mod)
            p_dict = dict(partner)
            p_dict["legend_portrait"] = resolve_player_portrait(partner["main_legend"], partner["equipped_skin_id"])
            p_dict["tagged_name"] = format_tagged_name(partner["name"], partner["org_name"], partner["org_tag"])
            p_dict.update(build_player_prestige_fields(conn, partner))
            duo_is_val = is_duo_live_valhallan(
                conn, career_id, duo_row["id"], duo_row["region"] or user["region"],
                duo_row["elo_2v2"], duo_row["wins"] or 0, md10_done,
            )
            duo_rank_info = (
                rank_info_dict(duo_row["elo_2v2"], duo_row["wins"], is_valhallan_override=duo_is_val)
                if md10_done
                else unranked_rank_info_dict()
            )
            l1, l2 = resolve_duo_2v2_legends(conn, duo_row)
            u_leg_2v2 = l1 if duo_row["player1_id"] == user["id"] else l2
            p_leg_2v2 = l2 if duo_row["player1_id"] == user["id"] else l1
            comp_info = get_or_init_comp_mastery(conn, career_id, duo_row["id"], u_leg_2v2, p_leg_2v2)
            active_duo = {
                **dict(duo_row),
                "md10_games": int(duo_row["md10_games"] or 0),
                "md10_completed": md10_done,
                "same_org": same_org_duo,
                "rank_2v2": rank_2v2,
                "rank_info": duo_rank_info,
                "partner": p_dict,
                "partner_bot_difficulty": asdict(bot_info),
                "chemistry_bot_bonus": chem_mod,
                "user_legend_2v2": u_leg_2v2,
                "partner_legend_2v2": p_leg_2v2,
                "comp": comp_info,
            }

        contract = conn.execute(
            """
            SELECT ct.*, o.name AS org_name, o.color_hex AS org_color, o.tier AS org_tier
            FROM contracts ct
            JOIN organizations o ON o.id = ct.organization_id
            WHERE ct.career_id = ? AND ct.player_id = ? AND ct.status = 'active'
            LIMIT 1
            """,
            (career_id, user["id"]),
        ).fetchone()

        active_sponsors = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM sponsors WHERE career_id = ? AND is_active = 1", (career_id,)
            ).fetchall()
        ]

        active_series = [
            dict(r)
            for r in conn.execute(
                """
                SELECT s.*, t.name AS tournament_name, t.tier AS tournament_tier,
                       t.format AS tournament_format, t.banner_image AS tournament_banner
                FROM series s
                LEFT JOIN tournaments t ON t.id = s.tournament_id
                WHERE s.career_id = ? AND s.involves_user = 1 AND s.status IN ('ready', 'in_progress')
                ORDER BY CASE WHEN s.tournament_id IS NOT NULL THEN 0 ELSE 1 END, s.id ASC
                """,
                (career_id,),
            ).fetchall()
        ]

        for s in active_series:
            user_is_side1 = (s["p1_a_id"] == user["id"] or s["p1_b_id"] == user["id"])
            opp_ids = [s["p2_a_id"], s["p2_b_id"]] if user_is_side1 else [s["p1_a_id"], s["p1_b_id"]]
            opp_ids = [x for x in opp_ids if x]
            if opp_ids:
                opps = conn.execute(
                    f"""
                    SELECT p.name, p.overall, p.main_legend, p.equipped_skin_id, o.name AS org_name
                    FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
                    WHERE p.id IN ({','.join('?' * len(opp_ids))})
                    """,
                    opp_ids,
                ).fetchall()
                s["opponent_label"] = " & ".join(format_tagged_name(o["name"], o["org_name"]) for o in opps)
                s["opponent_overall"] = round(sum(o["overall"] for o in opps) / len(opps))
                s["opponent_bot_difficulty"] = overall_to_bot_difficulty(s["opponent_overall"]).difficulty
                s["opponent_portrait"] = resolve_player_portrait(opps[0]["main_legend"], opps[0]["equipped_skin_id"])
            else:
                s["opponent_label"] = "TBD"

        today_d = parse_iso_date(career["career_date"], career["season"], career["week"])
        today_iso = today_d.isoformat()

        week_tournaments = [
            dict(r)
            for r in conn.execute(
                """
                SELECT * FROM tournaments
                WHERE career_id = ? AND (event_date = ? OR status != 'completed')
                ORDER BY COALESCE(event_date, '') DESC, mode ASC
                """,
                (career_id, today_iso),
            ).fetchall()
        ]

        unread_inbox = conn.execute(
            "SELECT COUNT(*) FROM inbox_messages WHERE career_id = ? AND status = 'unread'",
            (career_id,),
        ).fetchone()[0]

        pending_invite_rows = conn.execute(
            """
            SELECT id, season, week, event_date, title, body, payload_json, status
            FROM inbox_messages
            WHERE career_id = ? AND category = 'tournament_invite' AND status IN ('unread', 'read')
            ORDER BY id ASC
            """,
            (career_id,),
        ).fetchall()
        pending_camp_invites = []
        for inv in pending_invite_rows:
            d_inv = dict(inv)
            try:
                d_inv["payload"] = json.loads(d_inv.pop("payload_json") or "{}")
            except json.JSONDecodeError:
                d_inv["payload"] = {}
            pending_camp_invites.append(d_inv)

        main_legend_xp = get_legend_proficiency(conn, user["id"], user["main_legend"])
        legend_xp_list = list_player_legend_xp(conn, user["id"], limit=8)

        news = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM news_feed WHERE career_id = ? ORDER BY id DESC LIMIT 10",
                (career_id,),
            ).fetchall()
        ]

        elo_1v1_hist = [
            dict(r)
            for r in conn.execute(
                "SELECT season, week, event_date, elo_after FROM elo_history WHERE player_id = ? AND mode = '1v1' ORDER BY id ASC LIMIT 60",
                (user["id"],),
            ).fetchall()
        ]
        elo_2v2_hist = [
            dict(r)
            for r in conn.execute(
                "SELECT season, week, event_date, elo_after FROM elo_history WHERE player_id = ? AND mode = '2v2' ORDER BY id ASC LIMIT 60",
                (user["id"],),
            ).fetchall()
        ]

        trophies = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM trophies WHERE career_id = ? ORDER BY id DESC", (career_id,)
            ).fetchall()
        ]

        active_region = (
            career["bootcamp_region"]
            if (career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0)
            else career["region"]
        )
        schedule = get_season_schedule(career["season"], active_region)
        upcoming_events = get_next_upcoming_events(today_iso, active_region, limit=8)
        next_event = upcoming_events[0] if upcoming_events else None

        total_players = conn.execute(
            "SELECT COUNT(*) FROM players WHERE career_id = ?", (career_id,)
        ).fetchone()[0]
        user_is_val = is_player_live_valhallan(
            conn, career_id, user["id"], user["region"], user["elo_1v1"], user["wins_1v1"]
        )
        user_prestige = build_player_prestige_fields(conn, user, active_legend=user["main_legend"])
        friends_list = get_friends_list(conn, career_id)
        from app.engine.duo_interactions import list_duo_interactions
        duo_interactions_data = list_duo_interactions(conn, career_id)
        from app.engine.relationships import get_zattana_energy_bonus, list_active_secret_bonds_for_dashboard
        z_eb = get_zattana_energy_bonus(conn, career_id)
        psych_up = conn.execute(
            "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'sports_psychologist' AND purchased = 1",
            (career_id,),
        ).fetchone()
        ergo_up = conn.execute(
            "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'ergonomic_chair_setup' AND purchased = 1",
            (career_id,),
        ).fetchone()
        lux_up = conn.execute(
            "SELECT 1 FROM upgrades WHERE career_id = ? AND code IN ('luxury_penthouse', 'luxury_gaming_house') AND purchased = 1",
            (career_id,),
        ).fetchone()
        daily_energy_rec = 10 + (2 if ergo_up else 0) + (3 if psych_up else 0) + (5 if lux_up else 0) + z_eb["daily_bonus"]
        secret_bonds = list_active_secret_bonds_for_dashboard(conn, career_id)
        secret_bond = secret_bonds[0] if secret_bonds else None
        from app.engine.press_conference import get_pending_press_conference
        pending_press_conference = get_pending_press_conference(conn, career_id)

    if career["replays_dir"] and str(watcher_manager.watch_dir) != career["replays_dir"]:
        watcher_manager.start(Path(career["replays_dir"]))

    md10_1v1_done = bool(career["md10_1v1_completed"]) if "md10_1v1_completed" in career.keys() else True
    md10_1v1_games = (
        int(career["md10_1v1_games"])
        if ("md10_1v1_games" in career.keys() and career["md10_1v1_games"] is not None)
        else 10
    )

    user_dict = dict(user)
    user_dict.pop("elo_2v2_individual", None)
    user_dict.pop("peak_elo_2v2_individual", None)
    user_dict.update(user_prestige)
    user_dict["bot_difficulty"] = asdict(overall_to_bot_difficulty(user["overall"]))
    user_dict["global_rank_1v1"] = global_rank_1v1
    user_dict["regional_rank_1v1"] = regional_rank_1v1
    user_dict["pr_rank_region_1v1"] = pr_rank_region_1v1
    user_dict["pr_score_1v1"] = round(float(user["pr_score_1v1"] or 0.0), 1)
    user_dict["total_players"] = total_players
    u_skin = skin_metadata_for_legend(user["main_legend"], user["equipped_skin_id"])
    user_dict["legend_portrait"] = u_skin["portrait"]
    user_dict["equipped_skin_id"] = u_skin["equipped_skin_id"]
    user_dict["equipped_skin_name"] = u_skin["equipped_skin_name"]
    user_dict["equipped_skin_category"] = u_skin["equipped_skin_category"]
    user_dict["equipped_skin_origin"] = u_skin["equipped_skin_origin"]
    user_dict["tagged_name"] = format_tagged_name(user["name"], user["org_name"], user["org_tag"])
    user_dict["md10_1v1_games"] = md10_1v1_games
    user_dict["md10_1v1_completed"] = md10_1v1_done
    user_dict["rank_info"] = (
        rank_info_dict(user["elo_1v1"], user["wins_1v1"], regional_rank_1v1, is_valhallan_override=user_is_val)
        if md10_1v1_done
        else unranked_rank_info_dict()
    )
    from app.engine.longevity import format_career_phase, format_lan_badge
    u_keys = user.keys()
    u_lan = int(user["lan_factor"] or 76) if "lan_factor" in u_keys else 76
    u_phase = str(user["career_phase"] or "normal") if "career_phase" in u_keys else "normal"
    u_phase_wks = int(user["phase_weeks_left"] or 0) if "phase_weeks_left" in u_keys else 0
    user_dict["age"] = int(user["age"] or 17) if "age" in u_keys else 17
    user_dict["lan_factor"] = u_lan
    user_dict["lan_badge"] = format_lan_badge(u_lan)
    user_dict["career_phase"] = u_phase
    user_dict["career_phase_info"] = format_career_phase(u_phase, u_phase_wks)
    user_dict["main_legend_xp"] = main_legend_xp
    user_dict["stat_xp"] = {
        "neutral": round(float(user["xp_neutral"] or 0.0), 1),
        "punish": round(float(user["xp_punish"] or 0.0), 1),
        "edgeguard": round(float(user["xp_edgeguard"] or 0.0), 1),
        "mental": round(float(user["xp_mental"] or 0.0), 1),
        "teamplay": round(float(user["xp_teamplay"] or 0.0), 1),
    }

    career_dict = dict(career)
    career_dict["current_date"] = today_iso
    career_dict["date_short"] = format_date_short_pt(today_d)
    career_dict["date_compact"] = format_date_compact_pt(today_d)
    career_dict["date_long"] = format_date_long_pt(today_d)
    career_dict["day_of_year"] = today_d.timetuple().tm_yday
    career_dict["days_in_year"] = 366 if pycal.isleap(today_d.year) else 365
    career_dict["ranked_matches_limit"] = DAILY_RANKED_LIMIT
    career_dict["active_region"] = active_region
    career_dict["next_ranked_reset"] = get_next_ranked_reset_info(today_iso)
    career_dict["app_version"] = APP_VERSION
    career_dict["daily_energy_recovery"] = daily_energy_rec
    career_dict["zattana_org_energy_buff"] = z_eb["active"]

    return {
        "career": career_dict,
        "user": user_dict,
        "active_duo": active_duo,
        "duo_interactions": duo_interactions_data,
        "secret_bond": secret_bond,
        "secret_bonds": secret_bonds,
        "active_contract": dict(contract) if contract else None,
        "active_sponsors": active_sponsors,
        "active_series": active_series,
        "week_tournaments": week_tournaments,
        "pending_camp_invites": pending_camp_invites,
        "legend_xp_list": legend_xp_list,
        "friends": friends_list,
        "schedule": schedule,
        "upcoming_events": upcoming_events,
        "next_event": next_event,
        "unread_inbox": unread_inbox,
        "news": news,
        "elo_history_1v1": elo_1v1_hist,
        "elo_history_2v2": elo_2v2_hist,
        "trophies": trophies,
        "pending_press_conference": pending_press_conference,
        "watcher": watcher_manager.status(),
    }


@router.get("/careers/{career_id}/calendar")
def get_calendar_endpoint(
    career_id: int,
    year: Optional[int] = Query(default=None, ge=2026, le=2100),
    month: Optional[int] = Query(default=None, ge=1, le=12),
) -> dict:
    with get_conn() as conn:
        try:
            return build_month_calendar(conn, career_id, year=year, month=month)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.post("/careers/{career_id}/train")
def train_endpoint(career_id: int, req: TrainRequest) -> dict:
    with get_conn() as conn:
        try:
            changes = perform_weekly_training(conn, career_id, req.focus)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "focus": req.focus, "changes": changes}


@router.post("/careers/{career_id}/advance-day")
def advance_day_endpoint(career_id: int, req: AdvanceDayRequest = AdvanceDayRequest()) -> dict:
    with get_conn() as conn:
        try:
            result = advance_day(
                conn,
                career_id,
                days=req.days,
                skip_to_event=req.skip_to_event,
                target_date=req.target_date,
            )
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **result}


@router.post("/careers/{career_id}/advance-week")
def advance_week_endpoint(career_id: int) -> dict:
    with get_conn() as conn:
        try:
            result = advance_week(conn, career_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **result}


@router.post("/careers/{career_id}/import-excel")
async def import_excel_endpoint(career_id: int, file: UploadFile = File(...)) -> dict:
    content = await file.read()
    with get_conn() as conn:
        c = conn.execute("SELECT id FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not c:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        stats = import_players_into_career(conn, career_id, file.filename or "players.xlsx", content)
    return {"ok": True, **stats}
