"""Paginated Rankings (45,000+ players 1v1 & Complete 2v2 Doubles + MD10), Duo Hub, Economy, and Inbox API."""

from dataclasses import asdict
import json
import math
from typing import Optional

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from app.data.brawlchemist import get_top_brawlchemist_legends_for_2v2, load_brawlchemist_cache
from app.data.legends import LEGENDS, legend_portrait_url, normalize_legend
from app.data.skins import resolve_player_portrait, skin_metadata_for_legend
from app.db.database import get_conn
from app.engine.career import evaluate_duo_invite, purchase_upgrade, respond_inbox_message
from app.engine.difficulty import chemistry_to_bot_modifier, overall_to_bot_difficulty
from app.engine.duo_interactions import list_duo_interactions, respond_duo_interaction
from app.engine.meta_2v2 import (
    apply_brawlchemist_meta_patch,
    build_player_prestige_fields,
    evaluate_comp_synergy,
    get_career_weapon_tiers,
    get_legend_proficiency,
    get_or_init_comp_mastery,
    get_weapon_meta_tierlist,
    legend_level_from_xp,
    request_partner_2v2_legend,
    resolve_duo_2v2_legends,
    set_user_2v2_legend,
    train_duo_comp_session,
)
from app.engine.trios import (
    form_user_trio,
    get_trio_hub_data,
    get_trios_rankings,
    set_trio_legend,
    train_trio_comp_session,
)
from app.engine.org_manager import ALL_REGIONS, compute_bootcamp_cost, get_user_org_row
from app.engine.profiles import (
    add_friend,
    apply_user_hacktools,
    dismiss_friend_invite,
    equip_user_title,
    get_friends_list,
    get_player_profile,
    remove_friend,
)
from app.engine.ranks import (
    format_tagged_name,
    get_live_valhallan_duo_ids,
    get_live_valhallan_player_ids,
    is_duo_live_valhallan,
    rank_info_dict,
    unranked_rank_info_dict,
)
from app.engine.relationships import (
    get_character_relationship_summary,
    perform_character_interaction,
    send_character_chat_message,
    unlock_secret_protocol_for_player,
)
from app.engine.season import create_ranked_series
from app.engine.skins import buy_skin, equip_skin, list_skins_store

router = APIRouter(prefix="/api/careers/{career_id}", tags=["world"])


class DuoInviteRequest(BaseModel):
    target_player_id: int
    role: str = "camp"  # "camp" | "ranked"


class LegendPickRequest(BaseModel):
    legend_name: str


class InboxRespondRequest(BaseModel):
    action: str


class EquipTitleRequest(BaseModel):
    title_text: Optional[str] = None


class HackToolsRequest(BaseModel):
    overall: Optional[int] = Field(default=None, ge=1, le=99)
    potential: Optional[int] = Field(default=None, ge=1, le=99)
    neutral: Optional[int] = Field(default=None, ge=1, le=99)
    punish: Optional[int] = Field(default=None, ge=1, le=99)
    edgeguard: Optional[int] = Field(default=None, ge=1, le=99)
    mental: Optional[int] = Field(default=None, ge=1, le=99)
    teamplay: Optional[int] = Field(default=None, ge=1, le=99)
    elo_1v1: Optional[int] = Field(default=None, ge=800, le=4000)
    elo_2v2: Optional[int] = Field(default=None, ge=800, le=4000)
    wins_1v1: Optional[int] = Field(default=None, ge=0, le=9999)
    main_legend_level: Optional[int] = Field(default=None, ge=1, le=100)
    cash: Optional[float] = Field(default=None, ge=0, le=99999999)
    fanbase: Optional[int] = Field(default=None, ge=0, le=99999999)
    energy: Optional[int] = Field(default=None, ge=0, le=100)
    reputation: Optional[int] = Field(default=None, ge=0, le=100)
    earnings: Optional[float] = Field(default=None, ge=0, le=99999999)


class FriendActionRequest(BaseModel):
    target_player_id: int


class TrioFormRequest(BaseModel):
    partner1_id: int
    partner2_id: int
    role: str = "camp"  # "camp" | "ranked"


class TrioLegendRequest(BaseModel):
    slot: str = "user"  # "user" | "partner1" | "partner2"
    legend_name: str


class DuoInteractionRespondRequest(BaseModel):
    choice: str


@router.get("/rankings")
def get_rankings(
    career_id: int,
    region: Optional[str] = Query(default=None),
    tier: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    retired_only: bool = Query(default=False),
    newgen_only: bool = Query(default=False),
    sort_by: str = Query(default="elo_1v1"),
    sort_by_2v2: str = Query(default="elo_2v2"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=10, le=100),
) -> dict:
    order_map_1v1 = {
        "elo_1v1": "p.elo_1v1 DESC, p.pr_score_1v1 DESC",
        "pr_score_1v1": "p.pr_score_1v1 DESC, p.elo_1v1 DESC",
        "earnings": "p.earnings DESC, p.titles_1v1 + p.titles_2v2 DESC, p.pr_score_1v1 DESC",
        "overall": "p.overall DESC, p.pr_score_1v1 DESC",
        "circuit_points_1v1": "p.circuit_points_1v1 DESC, p.pr_score_1v1 DESC",
        "potential": "p.potential DESC, p.overall DESC",
    }
    order_sql_1v1 = order_map_1v1.get(sort_by, "p.elo_1v1 DESC, p.pr_score_1v1 DESC")

    order_map_2v2 = {
        "elo_2v2": "d.elo_2v2 DESC, d.peak_elo_2v2 DESC",
        "pr_score": "d.pr_score DESC, d.elo_2v2 DESC",
        "peak_elo_2v2": "d.peak_elo_2v2 DESC, d.elo_2v2 DESC",
        "circuit_points": "d.circuit_points DESC, d.pr_score DESC",
        "chemistry": "d.chemistry DESC, d.elo_2v2 DESC",
        "wins": "d.wins DESC, d.elo_2v2 DESC",
    }
    order_sql_2v2 = order_map_2v2.get(sort_by_2v2, "d.elo_2v2 DESC, d.peak_elo_2v2 DESC")

    offset = (page - 1) * page_size

    with get_conn() as conn:
        career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
        user_id = career["user_player_id"] if career else -1

        # Compute LIVE Valhallan sets (strictly Top 100 in region + ELO >= 2000 + Wins >= 100!)
        val_1v1_ids = get_live_valhallan_player_ids(conn, career_id)
        val_2v2_ids = get_live_valhallan_duo_ids(conn, career_id)

        clauses = ["p.career_id = ?"]
        params: list = [career_id]
        if region and region != "ALL":
            clauses.append("p.region = ?")
            params.append(region)
        if tier and tier != "ALL":
            t_low = tier.lower()
            if t_low == "valhallan":
                if val_1v1_ids:
                    id_csv = ",".join(str(x) for x in val_1v1_ids)
                    clauses.append(f"p.id IN ({id_csv})")
                else:
                    clauses.append("1 = 0")
            elif t_low == "diamond":
                clauses.append("p.elo_1v1 >= 2000")
                if val_1v1_ids:
                    id_csv = ",".join(str(x) for x in val_1v1_ids)
                    clauses.append(f"p.id NOT IN ({id_csv})")
            elif t_low == "platinum":
                clauses.append("p.elo_1v1 BETWEEN 1680 AND 1999")
            elif t_low == "gold":
                clauses.append("p.elo_1v1 BETWEEN 1390 AND 1679")
            elif t_low == "silver":
                clauses.append("p.elo_1v1 <= 1389")
        if search and search.strip():
            clauses.append("(LOWER(p.name) LIKE ? OR LOWER(p.main_legend) LIKE ? OR LOWER(COALESCE(o.name, '')) LIKE ?)")
            like = f"%{search.strip().lower()}%"
            params.extend([like, like, like])
        if retired_only:
            clauses.append("p.is_retired_legend = 1")
        if newgen_only:
            clauses.append("p.is_newgen = 1")

        where_sql = " AND ".join(clauses)

        total_1v1 = conn.execute(
            f"SELECT COUNT(*) FROM players p LEFT JOIN organizations o ON o.id = p.organization_id WHERE {where_sql}",
            params,
        ).fetchone()[0]

        players_rows = conn.execute(
            f"""
            SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color, o.tier AS org_tier
            FROM players p
            LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE {where_sql}
            ORDER BY {order_sql_1v1}
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()

        players = []
        for idx, r in enumerate(players_rows, start=offset + 1):
            d = dict(r)
            d.pop("elo_2v2_individual", None)
            d.pop("peak_elo_2v2_individual", None)
            d["rank"] = idx
            sm = skin_metadata_for_legend(r["main_legend"], r["equipped_skin_id"])
            d["legend_portrait"] = sm["portrait"]
            d["equipped_skin_name"] = sm["equipped_skin_name"]
            d["equipped_skin_category"] = sm["equipped_skin_category"]
            d["tagged_name"] = format_tagged_name(r["name"], r["org_name"], r["org_tag"])
            d["pr_score_1v1"] = round(float(r["pr_score_1v1"] or 0.0), 1)
            d["pr_score_2v2"] = round(float(r["pr_score_2v2"] or 0.0), 1)
            d["earnings"] = round(float(r["earnings"] or 0.0), 2)
            d["rank_info"] = rank_info_dict(
                r["elo_1v1"], r["wins_1v1"], is_valhallan_override=(r["id"] in val_1v1_ids)
            )
            d.update(build_player_prestige_fields(conn, r))
            players.append(d)

        # Complete 2v2 Doubles Rankings (only calibrated duos with md10_completed = 1)
        duo_clauses = ["d.career_id = ?", "d.is_active = 1", "d.md10_completed = 1"]
        duo_params: list = [career_id]
        if region and region != "ALL":
            duo_clauses.append("(d.region = ? OR p1.region = ? OR p2.region = ?)")
            duo_params.extend([region, region, region])
        if tier and tier != "ALL":
            t_low = tier.lower()
            if t_low == "valhallan":
                if val_2v2_ids:
                    id_csv2 = ",".join(str(x) for x in val_2v2_ids)
                    duo_clauses.append(f"d.id IN ({id_csv2})")
                else:
                    duo_clauses.append("1 = 0")
            elif t_low == "diamond":
                duo_clauses.append("d.elo_2v2 >= 2000")
                if val_2v2_ids:
                    id_csv2 = ",".join(str(x) for x in val_2v2_ids)
                    duo_clauses.append(f"d.id NOT IN ({id_csv2})")
            elif t_low == "platinum":
                duo_clauses.append("d.elo_2v2 BETWEEN 1680 AND 1999")
            elif t_low == "gold":
                duo_clauses.append("d.elo_2v2 BETWEEN 1390 AND 1679")
            elif t_low == "silver":
                duo_clauses.append("d.elo_2v2 <= 1389")
        if search and search.strip():
            like = f"%{search.strip().lower()}%"
            duo_clauses.append(
                """(
                    LOWER(d.team_name) LIKE ?
                    OR LOWER(p1.name) LIKE ?
                    OR LOWER(p2.name) LIKE ?
                    OR LOWER(p1.main_legend) LIKE ?
                    OR LOWER(p2.main_legend) LIKE ?
                    OR LOWER(COALESCE(o1.name, '')) LIKE ?
                    OR LOWER(COALESCE(o2.name, '')) LIKE ?
                )"""
            )
            duo_params.extend([like, like, like, like, like, like, like])

        duo_where = " AND ".join(duo_clauses)
        total_2v2 = conn.execute(
            f"""
            SELECT COUNT(*)
            FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            LEFT JOIN organizations o1 ON o1.id = p1.organization_id
            LEFT JOIN organizations o2 ON o2.id = p2.organization_id
            WHERE {duo_where}
            """,
            duo_params,
        ).fetchone()[0]

        duo_rows = conn.execute(
            f"""
            SELECT d.*,
                   p1.name AS p1_name, p1.overall AS p1_ovr, p1.main_legend AS p1_legend,
                   p1.equipped_skin_id AS p1_skin,
                   p1.secondary_legend AS p1_sec_legend, p1.region AS p1_region, p1.is_user AS p1_is_user,
                   p1.organization_id AS p1_org_id, p1.account_level AS p1_acc_lv,
                   p1.main_legend_level AS p1_leg_lv, p1.secondary_legend_level AS p1_sec_lv,
                   p1.bcx_titles_1v1 AS p1_bcx1, p1.bcx_titles_2v2 AS p1_bcx2,
                   p1.midseason_titles_1v1 AS p1_ms1, p1.midseason_titles_2v2 AS p1_ms2,
                   o1.name AS p1_org_name, o1.tag AS p1_org_tag,
                   p2.name AS p2_name, p2.overall AS p2_ovr, p2.main_legend AS p2_legend,
                   p2.equipped_skin_id AS p2_skin,
                   p2.secondary_legend AS p2_sec_legend, p2.region AS p2_region, p2.is_user AS p2_is_user,
                   p2.organization_id AS p2_org_id, p2.account_level AS p2_acc_lv,
                   p2.main_legend_level AS p2_leg_lv, p2.secondary_legend_level AS p2_sec_lv,
                   p2.bcx_titles_1v1 AS p2_bcx1, p2.bcx_titles_2v2 AS p2_bcx2,
                   p2.midseason_titles_1v1 AS p2_ms1, p2.midseason_titles_2v2 AS p2_ms2,
                   o2.name AS p2_org_name, o2.tag AS p2_org_tag
            FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            LEFT JOIN organizations o1 ON o1.id = p1.organization_id
            LEFT JOIN organizations o2 ON o2.id = p2.organization_id
            WHERE {duo_where}
            ORDER BY {order_sql_2v2}
            LIMIT ? OFFSET ?
            """,
            duo_params + [page_size, offset],
        ).fetchall()

        duos = []
        for idx, r in enumerate(duo_rows, start=offset + 1):
            d = dict(r)
            total_g = (r["wins"] or 0) + (r["losses"] or 0)
            d["rank"] = idx
            d["involves_user"] = bool(r["p1_is_user"] or r["p2_is_user"])
            d["same_org"] = bool(r["p1_org_id"] and r["p1_org_id"] == r["p2_org_id"])
            p1_leg_eff = r["p1_legend_2v2"] or r["p1_legend"]
            p2_leg_eff = r["p2_legend_2v2"] or r["p2_legend"]
            d["p1_legend"] = p1_leg_eff
            d["p2_legend"] = p2_leg_eff
            d["p1_portrait"] = resolve_player_portrait(p1_leg_eff, r["p1_skin"])
            d["p2_portrait"] = resolve_player_portrait(p2_leg_eff, r["p2_skin"])
            d["p1_tagged_name"] = format_tagged_name(r["p1_name"], r["p1_org_name"], r["p1_org_tag"])
            d["p2_tagged_name"] = format_tagged_name(r["p2_name"], r["p2_org_name"], r["p2_org_tag"])
            p1_prestige = build_player_prestige_fields(
                conn,
                {
                    "id": r["player1_id"], "is_user": r["p1_is_user"], "main_legend": r["p1_legend"],
                    "secondary_legend": r["p1_sec_legend"], "account_level": r["p1_acc_lv"],
                    "main_legend_level": r["p1_leg_lv"], "secondary_legend_level": r["p1_sec_lv"],
                    "bcx_titles_1v1": r["p1_bcx1"], "bcx_titles_2v2": r["p1_bcx2"],
                    "midseason_titles_1v1": r["p1_ms1"], "midseason_titles_2v2": r["p1_ms2"],
                },
                active_legend=p1_leg_eff,
            )
            p2_prestige = build_player_prestige_fields(
                conn,
                {
                    "id": r["player2_id"], "is_user": r["p2_is_user"], "main_legend": r["p2_legend"],
                    "secondary_legend": r["p2_sec_legend"], "account_level": r["p2_acc_lv"],
                    "main_legend_level": r["p2_leg_lv"], "secondary_legend_level": r["p2_sec_lv"],
                    "bcx_titles_1v1": r["p2_bcx1"], "bcx_titles_2v2": r["p2_bcx2"],
                    "midseason_titles_1v1": r["p2_ms1"], "midseason_titles_2v2": r["p2_ms2"],
                },
                active_legend=p2_leg_eff,
            )
            d["p1_legend_level"] = p1_prestige["main_legend_level"]
            d["p1_is_gold_name"] = p1_prestige["is_gold_name"]
            d["p1_champion_badges"] = p1_prestige["champion_badges"]
            d["p2_legend_level"] = p2_prestige["main_legend_level"]
            d["p2_is_gold_name"] = p2_prestige["is_gold_name"]
            d["p2_champion_badges"] = p2_prestige["champion_badges"]
            d["avg_overall"] = round(((r["p1_ovr"] or 70) + (r["p2_ovr"] or 70)) / 2)
            d["winrate"] = round((r["wins"] / total_g) * 100, 1) if total_g > 0 else 0.0
            d["region"] = r["region"] or r["p1_region"] or "BRZ"
            d["peak_elo_2v2"] = max(r["elo_2v2"], r["peak_elo_2v2"] or r["elo_2v2"])
            d["pr_score"] = round(float(r["pr_score"] or 0.0), 1)
            d["rank_info"] = rank_info_dict(
                r["elo_2v2"], r["wins"] or 0, is_valhallan_override=(r["id"] in val_2v2_ids)
            )
            duos.append(d)

        # User's own active Camp Duo status (strictly prioritizes is_camp_duo DESC so switching duos NEVER shows old duo W-L!)
        u_duo = conn.execute(
            """
            SELECT d.*,
                   p1.name AS p1_name, p1.is_user AS p1_is_user,
                   p2.name AS p2_name, p2.is_user AS p2_is_user
            FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            WHERE d.career_id = ? AND d.is_active = 1 AND (d.player1_id = ? OR d.player2_id = ?)
            ORDER BY d.is_camp_duo DESC, d.id DESC
            LIMIT 1
            """,
            (career_id, user_id, user_id),
        ).fetchone()
        user_duo_status = None
        if u_duo:
            md10_done = bool(u_duo["md10_completed"])
            u_rank_2v2 = None
            if md10_done:
                u_rank_2v2 = conn.execute(
                    """
                    SELECT COUNT(*) + 1 FROM duos
                    WHERE career_id = ? AND is_active = 1 AND md10_completed = 1 AND elo_2v2 > ?
                    """,
                    (career_id, u_duo["elo_2v2"]),
                ).fetchone()[0]
            user_duo_status = {
                "team_name": u_duo["team_name"],
                "partner_name": u_duo["p2_name"] if u_duo["p1_is_user"] else u_duo["p1_name"],
                "elo_2v2": u_duo["elo_2v2"],
                "peak_elo_2v2": u_duo["peak_elo_2v2"],
                "wins": u_duo["wins"],
                "losses": u_duo["losses"],
                "chemistry": u_duo["chemistry"],
                "md10_games": int(u_duo["md10_games"] or 0),
                "md10_completed": md10_done,
                "rank_2v2": u_rank_2v2,
                "rank_info": (
                    rank_info_dict(
                        u_duo["elo_2v2"], u_duo["wins"], is_valhallan_override=(u_duo["id"] in val_2v2_ids)
                    )
                    if md10_done
                    else unranked_rank_info_dict()
                ),
            }

    return {
        "page": page,
        "page_size": page_size,
        "total_1v1": total_1v1,
        "total_pages_1v1": max(1, math.ceil(total_1v1 / page_size)),
        "total_2v2": total_2v2,
        "total_pages_2v2": max(1, math.ceil(total_2v2 / page_size)),
        "players_1v1": players,
        "duos_2v2": duos,
        "user_duo_status": user_duo_status,
    }


@router.get("/rankings/orgs")
def get_orgs_pr_ranking(
    career_id: int,
    region: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
) -> dict:
    """Guild / ORG Ranking strictly ordered by members' combined Power Ranking (PR Score)!"""
    with get_conn() as conn:
        clauses = ["o.career_id = ?"]
        params: list = [career_id]
        if region and region != "ALL":
            clauses.append("(o.region = ? OR o.region = 'GLOBAL')")
            params.append(region)
        if search and search.strip():
            like = f"%{search.strip().lower()}%"
            clauses.append("(LOWER(o.name) LIKE ? OR LOWER(o.tag) LIKE ?)")
            params.extend([like, like])

        rows = conn.execute(
            f"""
            SELECT o.id, o.name, o.tag, o.tier, o.region, o.prestige, o.color_hex,
                   o.is_user_owned, o.is_originals,
                   COUNT(p.id) AS roster_size,
                   ROUND(COALESCE(SUM(p.pr_score_1v1), 0.0), 1) AS total_pr,
                   ROUND(COALESCE(AVG(p.pr_score_1v1), 0.0), 1) AS avg_pr,
                   ROUND(COALESCE(AVG(p.overall), 0.0), 1) AS avg_ovr,
                   ROUND(COALESCE(SUM(p.earnings), 0.0), 2) AS total_earnings,
                   COALESCE(SUM(p.titles_1v1 + p.titles_2v2 + COALESCE(p.titles_3v3, 0)), 0) AS total_titles,
                   MAX(COALESCE(p.elo_1v1, 0)) AS peak_member_elo
            FROM organizations o
            LEFT JOIN players p ON p.organization_id = o.id AND p.career_id = o.career_id
            WHERE {' AND '.join(clauses)}
            GROUP BY o.id
            HAVING roster_size > 0 OR o.is_user_owned = 1
            ORDER BY total_pr DESC, avg_ovr DESC, o.prestige DESC
            """,
            params,
        ).fetchall()

        orgs_out = []
        for idx, r in enumerate(rows, start=1):
            stars = conn.execute(
                """
                SELECT id, name, overall, pr_score_1v1, main_legend, is_user
                FROM players
                WHERE career_id = ? AND organization_id = ?
                ORDER BY pr_score_1v1 DESC, overall DESC
                LIMIT 5
                """,
                (career_id, r["id"]),
            ).fetchall()
            top5_pr = round(sum(float(s["pr_score_1v1"] or 0.0) for s in stars), 1)
            orgs_out.append(
                {
                    "rank": idx,
                    "id": r["id"],
                    "name": r["name"],
                    "tag": r["tag"],
                    "tier": r["tier"],
                    "region": r["region"],
                    "prestige": r["prestige"],
                    "color_hex": r["color_hex"],
                    "is_user_owned": bool(r["is_user_owned"]),
                    "is_originals": bool(r["is_originals"]),
                    "roster_size": int(r["roster_size"] or 0),
                    "total_pr": float(r["total_pr"] or 0.0),
                    "top5_pr": top5_pr,
                    "avg_pr": float(r["avg_pr"] or 0.0),
                    "avg_ovr": float(r["avg_ovr"] or 0.0),
                    "total_earnings": float(r["total_earnings"] or 0.0),
                    "total_titles": int(r["total_titles"] or 0),
                    "top_members": [
                        {
                            "id": s["id"],
                            "name": s["name"],
                            "overall": s["overall"],
                            "pr_score_1v1": round(float(s["pr_score_1v1"] or 0.0), 1),
                            "main_legend": s["main_legend"],
                            "legend_portrait": legend_portrait_url(s["main_legend"]),
                            "is_user": bool(s["is_user"]),
                        }
                        for s in stars[:3]
                    ],
                }
            )
    return {"total": len(orgs_out), "orgs": orgs_out}


@router.get("/rankings/mastery")
def get_legend_mastery_ranking(
    career_id: int,
    legend: Optional[str] = Query(default=None),
    region: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=10, le=100),
) -> dict:
    """
    Functional Legend Mastery Leaderboard across ALL 45,000+ players (User + NPCs)!
    Merges players.main_legend_xp with player_legend_xp so every player's live XP growth shows up immediately!
    """
    offset = (page - 1) * page_size
    leg_filter = normalize_legend(legend) if (legend and legend != "ALL") else None

    with get_conn() as conn:
        extra_clauses = []
        params: list = [career_id, career_id]
        if leg_filter:
            extra_clauses.append("m.legend_name = ?")
            params.append(leg_filter)
        if region and region != "ALL":
            extra_clauses.append("p.region = ?")
            params.append(region)
        if search and search.strip():
            like = f"%{search.strip().lower()}%"
            extra_clauses.append("(LOWER(p.name) LIKE ? OR LOWER(m.legend_name) LIKE ? OR LOWER(COALESCE(o.name, '')) LIKE ?)")
            params.extend([like, like, like])
        where_extra = (" AND " + " AND ".join(extra_clauses)) if extra_clauses else ""

        cte = """
            WITH mastery_union AS (
                SELECT id AS player_id, main_legend AS legend_name,
                       COALESCE(main_legend_xp, 0) AS xp,
                       COALESCE(main_legend_level, 1) AS level
                FROM players
                WHERE career_id = ?
                UNION ALL
                SELECT player_id, legend_name, xp, level
                FROM player_legend_xp
                WHERE career_id = ?
            ),
            mastery_best AS (
                SELECT player_id, legend_name, MAX(xp) AS xp, MAX(level) AS level
                FROM mastery_union
                GROUP BY player_id, legend_name
            )
        """
        total = conn.execute(
            f"""
            {cte}
            SELECT COUNT(*)
            FROM mastery_best m
            JOIN players p ON p.id = m.player_id
            LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE 1=1 {where_extra}
            """,
            params,
        ).fetchone()[0]

        rows = conn.execute(
            f"""
            {cte}
            SELECT m.player_id, m.legend_name, m.xp, m.level,
                   p.name, p.region, p.overall, p.elo_1v1, p.is_user,
                   p.bcx_titles_1v1, p.bcx_titles_2v2, p.midseason_titles_1v1, p.midseason_titles_2v2,
                   o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
            FROM mastery_best m
            JOIN players p ON p.id = m.player_id
            LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE 1=1 {where_extra}
            ORDER BY m.level DESC, m.xp DESC, p.overall DESC, p.elo_1v1 DESC
            LIMIT ? OFFSET ?
            """,
            params + [page_size, offset],
        ).fetchall()

        entries = []
        for idx, r in enumerate(rows, start=offset + 1):
            xp_val = int(r["xp"] or 0)
            lv_calc, into, span = legend_level_from_xp(xp_val)
            lv = max(int(r["level"] or 1), lv_calc)
            entries.append(
                {
                    "rank": idx,
                    "player_id": r["player_id"],
                    "name": r["name"],
                    "tagged_name": format_tagged_name(r["name"], r["org_name"], r["org_tag"]),
                    "is_user": bool(r["is_user"]),
                    "region": r["region"],
                    "org_name": r["org_name"],
                    "org_color": r["org_color"],
                    "overall": r["overall"],
                    "elo_1v1": r["elo_1v1"],
                    "legend_name": r["legend_name"],
                    "legend_portrait": legend_portrait_url(r["legend_name"]),
                    "level": lv,
                    "xp": xp_val,
                    "xp_into_level": into,
                    "xp_to_next": span,
                    "progress_pct": 100 if lv >= 100 else min(100, round((into / max(1, span)) * 100)),
                    "is_gold_name": lv >= 100,
                    "champion_badges": {
                        "bcx_1v1": int(r["bcx_titles_1v1"] or 0),
                        "bcx_2v2": int(r["bcx_titles_2v2"] or 0),
                        "midseason_1v1": int(r["midseason_titles_1v1"] or 0),
                        "midseason_2v2": int(r["midseason_titles_2v2"] or 0),
                    },
                }
            )

    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, math.ceil(total / page_size)),
        "legend_filter": leg_filter or "ALL",
        "all_legends": sorted(l.name for l in LEGENDS),
        "entries": entries,
    }


@router.get("/rankings/trios")
def get_trios_rankings_endpoint(
    career_id: int,
    region: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    sort_by: str = Query(default="elo_3v3"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=50, ge=10, le=100),
) -> dict:
    with get_conn() as conn:
        return get_trios_rankings(
            conn, career_id, region=region, search=search, sort_by=sort_by, page=page, page_size=page_size
        )


@router.get("/trios")
def get_trio_hub_endpoint(
    career_id: int,
    region: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
) -> dict:
    with get_conn() as conn:
        try:
            return get_trio_hub_data(conn, career_id, region=region, search=search)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.post("/trios/form")
def form_user_trio_endpoint(career_id: int, req: TrioFormRequest) -> dict:
    with get_conn() as conn:
        try:
            return form_user_trio(conn, career_id, req.partner1_id, req.partner2_id, role=req.role)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/trios/legend")
def set_trio_legend_endpoint(career_id: int, req: TrioLegendRequest) -> dict:
    with get_conn() as conn:
        try:
            return set_trio_legend(conn, career_id, req.slot, req.legend_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/trios/train-comp")
def train_trio_comp_endpoint(career_id: int) -> dict:
    with get_conn() as conn:
        try:
            return train_trio_comp_session(conn, career_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.get("/duos/interactions")
def get_duo_interactions_endpoint(career_id: int) -> dict:
    with get_conn() as conn:
        return list_duo_interactions(conn, career_id)


@router.post("/duos/interactions/{interaction_id}/respond")
def respond_duo_interaction_endpoint(career_id: int, interaction_id: int, req: DuoInteractionRespondRequest) -> dict:
    with get_conn() as conn:
        try:
            return respond_duo_interaction(conn, career_id, interaction_id, req.choice)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.get("/duos")
def get_duo_hub(
    career_id: int,
    region: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
) -> dict:
    with get_conn() as conn:
        career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not career:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()

        active = conn.execute(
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
        current_partner_id = None
        if active:
            current_partner_id = active["partner_id"]
            partner = conn.execute(
                """
                SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
                FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
                WHERE p.id = ?
                """,
                (current_partner_id,),
            ).fetchone()
            md10_done = bool(active["md10_completed"])
            rank_2v2 = None
            if md10_done:
                rank_2v2 = conn.execute(
                    """
                    SELECT COUNT(*) + 1 FROM duos
                    WHERE career_id = ? AND is_active = 1 AND md10_completed = 1 AND elo_2v2 > ?
                    """,
                    (career_id, active["elo_2v2"]),
                ).fetchone()[0]
            same_org_duo = bool(user["organization_id"] and user["organization_id"] == partner["organization_id"])
            chem_mod = chemistry_to_bot_modifier(active["chemistry"], same_org=same_org_duo)
            p_dict = dict(partner)
            p_dict["legend_portrait"] = resolve_player_portrait(partner["main_legend"], partner["equipped_skin_id"])
            p_dict["tagged_name"] = format_tagged_name(partner["name"], partner["org_name"], partner["org_tag"])
            p_dict.update(build_player_prestige_fields(conn, partner))
            duo_is_val = is_duo_live_valhallan(
                conn, career_id, active["id"], active["region"] or user["region"],
                active["elo_2v2"], active["wins"] or 0, md10_done,
            )
            l1, l2 = resolve_duo_2v2_legends(conn, active)
            u_leg_2v2 = l1 if active["player1_id"] == user["id"] else l2
            p_leg_2v2 = l2 if active["player1_id"] == user["id"] else l1
            comp_info = get_or_init_comp_mastery(conn, career_id, active["id"], u_leg_2v2, p_leg_2v2)
            saved_rows = conn.execute(
                """
                SELECT legend_a, legend_b, comp_synergy, games_played, trained_sessions
                FROM duo_comp_mastery
                WHERE duo_id = ?
                ORDER BY comp_synergy DESC, games_played DESC
                LIMIT 10
                """,
                (active["id"],),
            ).fetchall()
            wt_active, _, _ = get_career_weapon_tiers(conn, career_id)
            saved_comps = []
            for sr in saved_rows:
                ev_c = evaluate_comp_synergy(sr["legend_a"], sr["legend_b"], weapon_tiers=wt_active)
                saved_comps.append(
                    {
                        "legend_a": sr["legend_a"],
                        "legend_b": sr["legend_b"],
                        "comp_synergy": int(sr["comp_synergy"]),
                        "games_played": int(sr["games_played"]),
                        "trained_sessions": int(sr["trained_sessions"]),
                        "comp_tier": ev_c["comp_tier"],
                        "meta_score": ev_c["meta_score"],
                        "color": ev_c["color"],
                    }
                )
            active_duo = {
                **dict(active),
                "md10_games": int(active["md10_games"] or 0),
                "md10_completed": md10_done,
                "same_org": same_org_duo,
                "rank_2v2": rank_2v2,
                "rank_info": (
                    rank_info_dict(active["elo_2v2"], active["wins"], is_valhallan_override=duo_is_val)
                    if md10_done
                    else unranked_rank_info_dict()
                ),
                "partner": p_dict,
                "partner_bot_difficulty": asdict(overall_to_bot_difficulty(partner["overall"], chem_mod)),
                "chemistry_bot_bonus": chem_mod,
                "user_legend_2v2": u_leg_2v2,
                "partner_legend_2v2": p_leg_2v2,
                "user_legend_2v2_xp": get_legend_proficiency(conn, user["id"], u_leg_2v2),
                "comp": comp_info,
                "saved_comps": saved_comps,
            }

        clauses = ["p.career_id = ?", "p.is_user = 0"]
        params: list = [career_id]
        if current_partner_id:
            clauses.append("p.id != ?")
            params.append(current_partner_id)
        if region and region != "ALL":
            clauses.append("p.region = ?")
            params.append(region)
        if search and search.strip():
            clauses.append("(LOWER(p.name) LIKE ? OR LOWER(p.main_legend) LIKE ?)")
            like = f"%{search.strip().lower()}%"
            params.extend([like, like])

        rows = conn.execute(
            f"""
            SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
            FROM players p
            LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE {' AND '.join(clauses)}
            ORDER BY CASE WHEN p.organization_id IS NOT NULL AND p.organization_id = ? THEN 0 ELSE 1 END,
                     CASE WHEN p.region = ? THEN 0 ELSE 1 END,
                     ABS(p.overall - ?) ASC, p.overall DESC
            LIMIT 60
            """,
            params + [user["organization_id"] or -1, user["region"], user["overall"] + 4],
        ).fetchall()

        candidates = []
        for r in rows:
            d = dict(r)
            ovr_gap = r["overall"] - user["overall"]
            same_org = bool(user["organization_id"] and user["organization_id"] == r["organization_id"])
            same_region = r["region"] == user["region"]
            score = 65 - (ovr_gap * 4.5) + (career["reputation"] * 0.45)
            if same_org:
                score += 32
            if same_region:
                score += 10
            if r["is_retired_legend"]:
                score += 12
            d["same_org"] = same_org
            d["likely_accepts"] = score >= 42
            d["interest_score"] = max(5, min(100, round(score)))
            d["bot_difficulty"] = asdict(overall_to_bot_difficulty(r["overall"]))
            d["legend_portrait"] = resolve_player_portrait(r["main_legend"], r["equipped_skin_id"])
            d["tagged_name"] = format_tagged_name(r["name"], r["org_name"], r["org_tag"])
            d.update(build_player_prestige_fields(conn, r))
            candidates.append(d)

        active_tiers, patch_label, last_patch_date = get_career_weapon_tiers(conn, career_id)
        bc_cache = load_brawlchemist_cache()

        # Also list ALL active 2v2 partners (Camp Duo + Extra Ranked 2v2 Partners, each with separate ELO, W-L & nested partner!)
        all_user_duos = []
        for ud_r in conn.execute(
            """
            SELECT d.*,
                   CASE WHEN d.player1_id = ? THEN d.player2_id ELSE d.player1_id END AS partner_id
            FROM duos d
            WHERE d.career_id = ? AND d.is_active = 1 AND (d.player1_id = ? OR d.player2_id = ?)
            ORDER BY d.is_camp_duo DESC, d.elo_2v2 DESC, d.id DESC
            """,
            (user["id"], career_id, user["id"], user["id"]),
        ).fetchall():
            pt = conn.execute(
                """
                SELECT p.id, p.name, p.overall, p.main_legend, p.equipped_skin_id, p.region, p.organization_id,
                       o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
                FROM players p
                LEFT JOIN organizations o ON o.id = p.organization_id
                WHERE p.id = ?
                """,
                (ud_r["partner_id"],),
            ).fetchone()
            if not pt:
                continue
            md10_d = bool(ud_r["md10_completed"])
            pt_portrait = resolve_player_portrait(pt["main_legend"], pt["equipped_skin_id"])
            pt_tagged = format_tagged_name(pt["name"], pt["org_name"], pt["org_tag"])
            all_user_duos.append(
                {
                    "id": ud_r["id"],
                    "team_name": ud_r["team_name"],
                    "partner_id": pt["id"],
                    "partner_name": pt["name"],
                    "partner_overall": pt["overall"],
                    "partner_portrait": pt_portrait,
                    "partner": {
                        "id": pt["id"],
                        "name": pt["name"],
                        "tagged_name": pt_tagged,
                        "overall": pt["overall"],
                        "main_legend": pt["main_legend"],
                        "region": pt["region"],
                        "legend_portrait": pt_portrait,
                        "org_name": pt["org_name"],
                        "org_color": pt["org_color"],
                    },
                    "elo_2v2": ud_r["elo_2v2"],
                    "peak_elo_2v2": ud_r["peak_elo_2v2"] if md10_d else 0,
                    "wins": ud_r["wins"],
                    "losses": ud_r["losses"],
                    "chemistry": ud_r["chemistry"],
                    "md10_games": int(ud_r["md10_games"] or 0),
                    "md10_completed": md10_d,
                    "is_camp_duo": bool(ud_r["is_camp_duo"]),
                    "same_org": bool(user["organization_id"] and user["organization_id"] == pt["organization_id"]),
                    "rank_info": rank_info_dict(ud_r["elo_2v2"], ud_r["wins"]) if md10_d else unranked_rank_info_dict(),
                }
            )

        duo_interactions = list_duo_interactions(conn, career_id)

    return {
        "active_duo": active_duo,
        "user_duos": all_user_duos,
        "duo_interactions": duo_interactions,
        "candidates": candidates,
        "weapon_tierlist": get_weapon_meta_tierlist(weapon_tiers=active_tiers, include_brawlchemist=True),
        "meta_patch_label": patch_label,
        "last_meta_patch_date": last_patch_date,
        "brawlchemist_fetched_at": bc_cache.get("fetched_at"),
        "top_meta_legends": get_top_brawlchemist_legends_for_2v2(active_tiers, limit=10),
        "training_done_this_week": bool(career["training_done_this_week"]),
        "energy": int(career["energy"]),
    }


@router.post("/meta/refresh-brawlchemist")
def refresh_brawlchemist_meta_endpoint(career_id: int) -> dict:
    """Syncs live Brawlchemist weapon/legend winrates & pickrates, updates 2v2 Meta tiers & shifts Pro picks!"""
    with get_conn() as conn:
        c = conn.execute("SELECT season, week, career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not c:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        res = apply_brawlchemist_meta_patch(
            conn, career_id, c["season"], c["week"], event_date=c["career_date"], live_refresh=True
        )
    return {"ok": True, **res}


@router.post("/duos/invite")
def invite_duo_partner(career_id: int, req: DuoInviteRequest) -> dict:
    with get_conn() as conn:
        try:
            res = evaluate_duo_invite(conn, career_id, req.target_player_id, role=req.role)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return res


# ==================== PLAYER PROFILES, OFFICIAL TITLES & FRIENDS ====================

@router.get("/players/{player_id}/profile")
def get_player_profile_endpoint(career_id: int, player_id: int) -> dict:
    with get_conn() as conn:
        try:
            return get_player_profile(conn, career_id, player_id)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.post("/profile/equip-title")
def equip_title_endpoint(career_id: int, req: EquipTitleRequest) -> dict:
    with get_conn() as conn:
        try:
            res = equip_user_title(conn, career_id, req.title_text)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/profile/hacktools")
def hacktools_endpoint(career_id: int, req: HackToolsRequest) -> dict:
    with get_conn() as conn:
        try:
            res = apply_user_hacktools(conn, career_id, req.model_dump(exclude_none=True))
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return res


@router.get("/friends")
def list_friends_endpoint(career_id: int) -> dict:
    with get_conn() as conn:
        return {"friends": get_friends_list(conn, career_id)}


@router.post("/friends/add")
def add_friend_endpoint(career_id: int, req: FriendActionRequest) -> dict:
    with get_conn() as conn:
        try:
            return add_friend(conn, career_id, req.target_player_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.delete("/friends/{target_player_id}")
def remove_friend_endpoint(career_id: int, target_player_id: int) -> dict:
    with get_conn() as conn:
        return {"ok": True, **remove_friend(conn, career_id, target_player_id)}


@router.post("/friends/{target_player_id}/dismiss")
def dismiss_friend_invite_endpoint(career_id: int, target_player_id: int) -> dict:
    with get_conn() as conn:
        return {"ok": True, **dismiss_friend_invite(conn, career_id, target_player_id)}


@router.post("/friends/{target_player_id}/play-2v2")
def play_2v2_with_friend_endpoint(career_id: int, target_player_id: int) -> dict:
    with get_conn() as conn:
        try:
            sid = create_ranked_series(conn, career_id, mode="2v2", best_of=1, partner_id=target_player_id)
            dismiss_friend_invite(conn, career_id, target_player_id, inbox_status="accepted")
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, "series_id": sid, "mode": "2v2"}


@router.post("/duos/user-legend")
def set_duo_user_legend(career_id: int, req: LegendPickRequest) -> dict:
    """Sets the user's exclusive 2v2 Legend pick (separate from 1v1 main legend!)."""
    with get_conn() as conn:
        try:
            res = set_user_2v2_legend(conn, career_id, req.legend_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/duos/request-partner-legend")
def request_duo_partner_legend(career_id: int, req: LegendPickRequest) -> dict:
    """Asks your 2v2 partner to swap their exclusive 2v2 Legend pick — they can accept or refuse!"""
    with get_conn() as conn:
        try:
            res = request_partner_2v2_legend(conn, career_id, req.legend_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.post("/duos/train-comp")
def train_duo_comp_endpoint(career_id: int) -> dict:
    """Executes 'Treino de Legends (Comp)' to raise specific 2v2 Comp Synergy + Teamplay XP + Legend XP."""
    with get_conn() as conn:
        try:
            res = train_duo_comp_session(conn, career_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.get("/duos/comp-preview")
def preview_duo_comp(career_id: int, legend_a: str, legend_b: str) -> dict:
    """Previews weapon meta tier & synergy for any candidate 2v2 Legend Comp using active Brawlchemist meta."""
    with get_conn() as conn:
        wt, _, _ = get_career_weapon_tiers(conn, career_id)
    return evaluate_comp_synergy(legend_a, legend_b, weapon_tiers=wt)


@router.get("/hub")
def get_career_hub(career_id: int) -> dict:
    with get_conn() as conn:
        career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
        if not career:
            raise HTTPException(status_code=404, detail="Carreira não encontrada")
        user_id = career["user_player_id"]

        contract = conn.execute(
            """
            SELECT ct.*, o.name AS org_name, o.tier AS org_tier, o.color_hex AS org_color
            FROM contracts ct JOIN organizations o ON o.id = ct.organization_id
            WHERE ct.career_id = ? AND ct.player_id = ? AND ct.status = 'active'
            LIMIT 1
            """,
            (career_id, user_id),
        ).fetchone()

        orgs = [
            dict(r)
            for r in conn.execute(
                """
                SELECT o.*, COUNT(p.id) AS roster_size, COALESCE(ROUND(AVG(p.overall), 1), 0) AS avg_ovr
                FROM organizations o
                LEFT JOIN players p ON p.organization_id = o.id
                WHERE o.career_id = ?
                GROUP BY o.id
                ORDER BY o.tier ASC, o.prestige DESC
                """,
                (career_id,),
            ).fetchall()
        ]

        sponsors = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM sponsors WHERE career_id = ? ORDER BY is_active DESC, tier ASC",
                (career_id,),
            ).fetchall()
        ]
        upgrades = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM upgrades WHERE career_id = ? ORDER BY purchased ASC, cost ASC",
                (career_id,),
            ).fetchall()
        ]
        trophies = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM trophies WHERE career_id = ? ORDER BY id DESC", (career_id,)
            ).fetchall()
        ]
        recent_games = [
            dict(r)
            for r in conn.execute(
                """
                SELECT g.*, s.mode, s.round_label, t.name AS tournament_name
                FROM games g
                JOIN series s ON s.id = g.series_id
                LEFT JOIN tournaments t ON t.id = s.tournament_id
                WHERE s.career_id = ? AND s.involves_user = 1
                ORDER BY g.id DESC LIMIT 20
                """,
                (career_id,),
            ).fetchall()
        ]

        user_org = get_user_org_row(conn, career_id)
        sct = int(user_org["scouting_level"] or 1) if user_org else 1
        bootcamp_options = [
            {
                "region": r,
                "cost_3w": compute_bootcamp_cost(career["region"], r, 3, scouting_level=sct, is_org_player=False),
                "cost_5w": compute_bootcamp_cost(career["region"], r, 5, scouting_level=sct, is_org_player=False),
            }
            for r in ALL_REGIONS
            if r != career["region"]
        ]

    return {
        "career": dict(career),
        "active_contract": dict(contract) if contract else None,
        "user_org": dict(user_org) if user_org else None,
        "user_bootcamp": {
            "region": career["bootcamp_region"],
            "weeks_remaining": int(career["bootcamp_weeks_remaining"] or 0),
            "home_region": career["region"],
        },
        "bootcamp_options": bootcamp_options,
        "organizations": orgs,
        "sponsors": sponsors,
        "upgrades": upgrades,
        "trophies": trophies,
        "recent_games": recent_games,
    }


@router.post("/upgrades/{upgrade_id}/buy")
def buy_upgrade_endpoint(career_id: int, upgrade_id: int) -> dict:
    with get_conn() as conn:
        try:
            res = purchase_upgrade(conn, career_id, upgrade_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.get("/inbox")
def get_inbox(career_id: int) -> list[dict]:
    from app.engine.career import _safe_parse_inbox_payload

    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM inbox_messages WHERE career_id = ? ORDER BY CASE WHEN status IN ('unread', 'read') AND category IN ('tournament_invite', 'friend_2v2_invite', 'org_contract_expiring') THEN 0 ELSE 1 END, id DESC LIMIT 80",
            (career_id,),
        ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        d["payload"] = _safe_parse_inbox_payload(d.pop("payload_json", None))
        out.append(d)
    return out


class ZattanaChatRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=600)


class ZattanaActionRequest(BaseModel):
    action: str  # coffee_date | private_sparring | watch_vods | send_gift | confess


class UnlockSecretProtocolRequest(BaseModel):
    player_id: int


class BuySkinRequest(BaseModel):
    skin_id: str


class EquipSkinRequest(BaseModel):
    legend_name: str
    skin_id: Optional[str] = None


@router.get("/skins")
def get_skins_store_endpoint(
    career_id: int,
    category: Optional[str] = Query(default=None),
    legend: Optional[str] = Query(default=None),
    only_unlocked: bool = Query(default=False),
) -> dict:
    with get_conn() as conn:
        try:
            return list_skins_store(conn, career_id, category=category, legend=legend, only_unlocked=only_unlocked)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.post("/skins/buy")
def buy_skin_endpoint(career_id: int, req: BuySkinRequest) -> dict:
    with get_conn() as conn:
        try:
            return buy_skin(conn, career_id, req.skin_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/skins/equip")
def equip_skin_endpoint(career_id: int, req: EquipSkinRequest) -> dict:
    with get_conn() as conn:
        try:
            return equip_skin(conn, career_id, req.legend_name, req.skin_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/relationships/unlock-secret-protocol")
def unlock_secret_protocol_endpoint(career_id: int, req: UnlockSecretProtocolRequest) -> dict:
    with get_conn() as conn:
        return unlock_secret_protocol_for_player(conn, career_id, req.player_id)


@router.get("/relationships/{character_key}")
def get_character_relationship_endpoint(career_id: int, character_key: str) -> dict:
    with get_conn() as conn:
        data = get_character_relationship_summary(conn, career_id, character_key=character_key, mark_read=True)
        if not data:
            raise HTTPException(status_code=404, detail="Relacionamento não encontrado")
        return data


@router.post("/relationships/{character_key}/chat")
def send_character_chat_endpoint(career_id: int, character_key: str, req: ZattanaChatRequest) -> dict:
    with get_conn() as conn:
        try:
            return send_character_chat_message(conn, career_id, req.message, character_key=character_key)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/relationships/{character_key}/action")
def perform_character_action_endpoint(career_id: int, character_key: str, req: ZattanaActionRequest) -> dict:
    with get_conn() as conn:
        try:
            return perform_character_interaction(conn, career_id, req.action, character_key=character_key)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/inbox/{message_id}")
def respond_inbox_endpoint(career_id: int, message_id: int, req: InboxRespondRequest) -> dict:
    with get_conn() as conn:
        try:
            res = respond_inbox_message(conn, career_id, message_id, req.action)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
    return {"ok": True, **res}


@router.get("/awards")
def get_season_awards_endpoint(
    career_id: int,
    split_key: Optional[str] = Query(default=None),
) -> dict:
    """Returns Semi-Annual Top 20 HLTV Awards (all finalized ceremonies + live semester race projection!)."""
    from app.engine.awards import list_career_season_awards
    with get_conn() as conn:
        try:
            return list_career_season_awards(conn, career_id, split_key=split_key)
        except ValueError as exc:
            raise HTTPException(status_code=404, detail=str(exc))


@router.get("/hall-of-fame")
def get_hall_of_fame_endpoint(
    career_id: int,
    category: Optional[str] = Query(default=None),
) -> dict:
    """Returns Career Hall of Fame, Year-by-Year Era Timeline, Retired Legends Wall, Newgens & Rivalries!"""
    from app.engine.longevity import get_hall_of_fame_timeline
    with get_conn() as conn:
        return get_hall_of_fame_timeline(conn, career_id, category=category)


@router.get("/rivalries")
def get_rivalries_endpoint(
    career_id: int,
    only_official: bool = Query(default=False),
) -> dict:
    from app.engine.longevity import list_career_rivalries
    with get_conn() as conn:
        return {"rivalries": list_career_rivalries(conn, career_id, only_official=only_official, limit=25)}


class PressAnswerRequest(BaseModel):
    style: str  # "humble" | "confident" | "trashtalk"


@router.get("/press-conferences/pending")
def get_pending_press_conference_endpoint(career_id: int) -> dict:
    from app.engine.press_conference import get_pending_press_conference
    with get_conn() as conn:
        return {"press_conference": get_pending_press_conference(conn, career_id)}


@router.post("/press-conferences/{pc_id}/answer")
def answer_press_conference_endpoint(career_id: int, pc_id: int, req: PressAnswerRequest) -> dict:
    from app.engine.press_conference import answer_press_conference
    with get_conn() as conn:
        try:
            return answer_press_conference(conn, career_id, pc_id, req.style)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


class CreatorChannelNameRequest(BaseModel):
    channel_name: str


class CreatorVideoRequest(BaseModel):
    content_type: str
    custom_title: Optional[str] = None


class CreatorStreamRequest(BaseModel):
    stream_type: str
    custom_title: Optional[str] = None


class CreatorDiscordRequest(BaseModel):
    discord_name: Optional[str] = None


class CreatorDiscordEventRequest(BaseModel):
    event_type: str


class CreatorUpgradeRequest(BaseModel):
    upgrade_key: str


@router.get("/creator")
def get_creator_dashboard_endpoint(career_id: int) -> dict:
    from app.engine.content_creator import get_creator_dashboard
    with get_conn() as conn:
        try:
            return get_creator_dashboard(conn, career_id)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/creator/channel-name")
def rename_creator_channel_endpoint(career_id: int, req: CreatorChannelNameRequest) -> dict:
    from app.engine.content_creator import rename_creator_channel
    with get_conn() as conn:
        try:
            return rename_creator_channel(conn, career_id, req.channel_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/creator/video")
def publish_youtube_video_endpoint(career_id: int, req: CreatorVideoRequest) -> dict:
    from app.engine.content_creator import publish_youtube_video
    with get_conn() as conn:
        try:
            return publish_youtube_video(conn, career_id, req.content_type, custom_title=req.custom_title)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/creator/stream")
def run_twitch_stream_endpoint(career_id: int, req: CreatorStreamRequest) -> dict:
    from app.engine.content_creator import run_twitch_stream
    with get_conn() as conn:
        try:
            return run_twitch_stream(conn, career_id, req.stream_type, custom_title=req.custom_title)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/creator/discord")
def create_or_upgrade_discord_endpoint(career_id: int, req: CreatorDiscordRequest = CreatorDiscordRequest()) -> dict:
    from app.engine.content_creator import create_or_upgrade_discord
    with get_conn() as conn:
        try:
            return create_or_upgrade_discord(conn, career_id, discord_name=req.discord_name)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/creator/discord/event")
def run_discord_event_endpoint(career_id: int, req: CreatorDiscordEventRequest) -> dict:
    from app.engine.content_creator import run_discord_event
    with get_conn() as conn:
        try:
            return run_discord_event(conn, career_id, req.event_type)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))


@router.post("/creator/upgrade")
def buy_creator_upgrade_endpoint(career_id: int, req: CreatorUpgradeRequest) -> dict:
    from app.engine.content_creator import buy_creator_upgrade
    with get_conn() as conn:
        try:
            return buy_creator_upgrade(conn, career_id, req.upgrade_key)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))
