"""
Complete 3v3 Trio Engine (Trio 3v3 Hub, 3v3 Comp Synergy, NPC Trio Seeding, 3v3 Rankings,
Standard 3v3 & 3v3 Crew Battle Support).
"""

from __future__ import annotations

from dataclasses import asdict
import math
import random
import sqlite3
from typing import Optional

from app.data.legends import get_legend_info, legend_portrait_url, normalize_legend
from app.data.skins import resolve_player_portrait
from app.engine.difficulty import chemistry_to_bot_modifier, overall_to_bot_difficulty
from app.engine.meta_2v2 import (
    award_legend_xp,
    award_player_stat_xp,
    build_player_prestige_fields,
    evaluate_comp_synergy,
    get_career_weapon_tiers,
    get_legend_proficiency,
    get_weapon_meta_tierlist,
)
from app.engine.ranks import format_tagged_name, rank_info_dict, unranked_rank_info_dict


def resolve_trio_3v3_legends(conn: sqlite3.Connection, trio_row: sqlite3.Row) -> tuple[str, str, str]:
    p1 = conn.execute("SELECT main_legend FROM players WHERE id = ?", (trio_row["player1_id"],)).fetchone()
    p2 = conn.execute("SELECT main_legend FROM players WHERE id = ?", (trio_row["player2_id"],)).fetchone()
    p3 = conn.execute("SELECT main_legend FROM players WHERE id = ?", (trio_row["player3_id"],)).fetchone()
    l1 = trio_row["p1_legend_3v3"] or (p1["main_legend"] if p1 else "Bödvar")
    l2 = trio_row["p2_legend_3v3"] or (p2["main_legend"] if p2 else "Val")
    l3 = trio_row["p3_legend_3v3"] or (p3["main_legend"] if p3 else "Ada")
    return normalize_legend(l1), normalize_legend(l2), normalize_legend(l3)


def evaluate_trio_comp(
    conn: sqlite3.Connection,
    career_id: int,
    legend_a: str,
    legend_b: str,
    legend_c: str,
) -> dict:
    wt, _, _ = get_career_weapon_tiers(conn, career_id)
    la = normalize_legend(legend_a, fallback="Bödvar")
    lb = normalize_legend(legend_b, fallback="Val")
    lc = normalize_legend(legend_c, fallback="Ada")
    ab = evaluate_comp_synergy(la, lb, weapon_tiers=wt)
    ac = evaluate_comp_synergy(la, lc, weapon_tiers=wt)
    bc = evaluate_comp_synergy(lb, lc, weapon_tiers=wt)
    meta_score = max(35, min(99, round((ab["meta_score"] + ac["meta_score"] + bc["meta_score"]) / 3.0)))

    # Bonus for distinct legend picks across all 3 players
    distinct_bonus = 3 if len({la, lb, lc}) == 3 else (-4 if len({la, lb, lc}) == 1 else 0)
    meta_score = max(35, min(99, meta_score + distinct_bonus))

    if meta_score >= 87:
        tier, color, label = "S+", "#ffd700", "Trio Meta S+ (Sinergia de Elite 3v3)"
    elif meta_score >= 80:
        tier, color, label = "S", "#3dd68c", "Trio Meta S (Controle de Mapa & Combos)"
    elif meta_score >= 73:
        tier, color, label = "A", "#38b6ff", "Trio Meta A (Sólido para Triples & Crew)"
    elif meta_score >= 65:
        tier, color, label = "B", "#f59e0b", "Trio Mediano (Requer Química Alta)"
    elif meta_score >= 56:
        tier, color, label = "C", "#f97316", "Trio Fora do Meta (Baixa Sinergia)"
    else:
        tier, color, label = "D", "#ef4444", "Trio Anti-Sinergia (Conflito de Armas)"

    all_pairs = ab["pairs"] + ac["pairs"] + bc["pairs"]
    all_pairs.sort(key=lambda x: x["delta"], reverse=True)
    best = all_pairs[0]
    worst = all_pairs[-1]

    return {
        "legend_a": la,
        "legend_b": lb,
        "legend_c": lc,
        "legend_a_portrait": legend_portrait_url(la),
        "legend_b_portrait": legend_portrait_url(lb),
        "legend_c_portrait": legend_portrait_url(lc),
        "weapons_a": ab["weapons_a"],
        "weapons_b": ab["weapons_b"],
        "weapons_c": ac["weapons_b"],
        "meta_score": meta_score,
        "comp_tier": tier,
        "label": label,
        "color": color,
        "best_pair": f"{best['w1']} + {best['w2']}: {best['note']}",
        "worst_pair": f"{worst['w1']} + {worst['w2']}: {worst['note']}",
    }


def seed_npc_trios_for_career(
    conn: sqlite3.Connection,
    career_id: int,
    rng: Optional[random.Random] = None,
) -> int:
    """Seeds authentic regional NPC 3v3 Trios (ORG squads first + regional pros) + a starter User 3v3 Trio in MD10."""
    rng = rng or random.Random(career_id * 131 + 7)
    career = conn.execute("SELECT user_player_id, region, week FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return 0
    uid = career["user_player_id"]
    user = conn.execute("SELECT id, name, region, overall, elo_1v1 FROM players WHERE id = ?", (uid,)).fetchone()
    if not user:
        return 0

    regions = [
        r[0] for r in conn.execute("SELECT DISTINCT region FROM players WHERE career_id = ?", (career_id,)).fetchall()
    ]
    used_pids: set[int] = {uid}
    trio_tuples: list[tuple] = []

    # 1. ORG-grouped NPC 3v3 Squads first — STRICTLY SAME-REGION teammates ONLY (never mixing BRZ + EU + US-E!)
    org_rows = conn.execute(
        "SELECT id, name, tag FROM organizations WHERE career_id = ? AND is_user_owned = 0",
        (career_id,),
    ).fetchall()
    for org in org_rows:
        members = conn.execute(
            """
            SELECT id, name, region, overall, elo_1v1, elo_2v2, pr_score_1v1
            FROM players
            WHERE career_id = ? AND organization_id = ? AND is_user = 0
            ORDER BY overall DESC, elo_1v1 DESC LIMIT 36
            """,
            (career_id, org["id"]),
        ).fetchall()
        by_reg: dict[str, list[sqlite3.Row]] = {}
        for m in members:
            if m["id"] not in used_pids:
                by_reg.setdefault(str(m["region"]), []).append(m)
        for reg_code, pool in by_reg.items():
            for i in range(0, len(pool) - 2, 3):
                a, b, c = pool[i], pool[i + 1], pool[i + 2]
                used_pids.update([a["id"], b["id"], c["id"]])
                avg_ovr = (int(a["overall"]) + int(b["overall"]) + int(c["overall"])) / 3.0
                avg_elo = max(1180, min(2345, round(1025.0 + avg_ovr * 13.4 + rng.uniform(-25.0, 25.0))))
                avg_pr = round((float(a["pr_score_1v1"] or 0) + float(b["pr_score_1v1"] or 0) + float(c["pr_score_1v1"] or 0)) / 3.0, 1)
                w = rng.randint(14, 65)
                l = rng.randint(6, 40)
                trio_tuples.append(
                    (
                        career_id, a["id"], b["id"], c["id"],
                        f"{org['tag']} Trio ({a['name']}, {b['name']}, {c['name']})",
                        reg_code, rng.randint(76, 95),
                        avg_elo, min(2385, avg_elo + rng.randint(0, 28)),
                        10, 1, w, l, avg_pr, 1, 1, career["week"],
                    )
                )

    # 2. Regional ladder 3v3 depth (~42 NPC trios per region across Valhallan -> Gold)
    for reg in regions:
        reg_players = conn.execute(
            """
            SELECT id, name, region, overall, elo_1v1, pr_score_1v1
            FROM players
            WHERE career_id = ? AND region = ? AND is_user = 0
            ORDER BY elo_1v1 DESC LIMIT 220
            """,
            (career_id, reg),
        ).fetchall()
        avail = [m for m in reg_players if m["id"] not in used_pids]
        for i in range(0, min(126, len(avail) - 2), 3):
            a, b, c = avail[i], avail[i + 1], avail[i + 2]
            used_pids.update([a["id"], b["id"], c["id"]])
            avg_ovr = (int(a["overall"]) + int(b["overall"]) + int(c["overall"])) / 3.0
            avg_elo = max(1150, min(2320, round(1015.0 + avg_ovr * 13.2 + rng.uniform(-30.0, 30.0))))
            avg_pr = round((float(a["pr_score_1v1"] or 0) + float(b["pr_score_1v1"] or 0) + float(c["pr_score_1v1"] or 0)) / 3.0, 1)
            w = rng.randint(8, 45)
            l = rng.randint(6, 38)
            trio_tuples.append(
                (
                    career_id, a["id"], b["id"], c["id"],
                    f"{a['name']} / {b['name']} / {c['name']}",
                    reg, rng.randint(56, 84),
                    avg_elo, min(2360, avg_elo + rng.randint(0, 22)),
                    10, 1, w, l, avg_pr, 1, 1, career["week"],
                )
            )

    if trio_tuples:
        conn.executemany(
            """
            INSERT INTO trios (
                career_id, player1_id, player2_id, player3_id, team_name, region,
                chemistry, elo_3v3, peak_elo_3v3, md10_games, md10_completed,
                wins, losses, pr_score, is_camp_trio, is_active, formed_week
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            trio_tuples,
        )

    # 3. Starter User 3v3 Trio (User + Camp Duo partner + 1 regional peer, starting real MD10 at 1500!)
    existing_u_trio = conn.execute(
        """
        SELECT id FROM trios
        WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
        LIMIT 1
        """,
        (career_id, uid, uid, uid),
    ).fetchone()
    if not existing_u_trio:
        camp_duo = conn.execute(
            """
            SELECT CASE WHEN player1_id = ? THEN player2_id ELSE player1_id END AS pid
            FROM duos
            WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
            ORDER BY is_camp_duo DESC, id DESC LIMIT 1
            """,
            (uid, career_id, uid, uid),
        ).fetchone()
        p1_id = camp_duo["pid"] if camp_duo else None
        peers = conn.execute(
            """
            SELECT id, name FROM players
            WHERE career_id = ? AND is_user = 0 AND region = ? AND id != ?
            ORDER BY ABS(elo_1v1 - ?) ASC LIMIT 5
            """,
            (career_id, user["region"], p1_id or -1, user["elo_1v1"]),
        ).fetchall()
        if p1_id is None and len(peers) >= 2:
            p1_id, p2_id = peers[0]["id"], peers[1]["id"]
        elif p1_id is not None and len(peers) >= 1:
            p2_id = peers[0]["id"]
        else:
            p1_id = p2_id = None

        if p1_id and p2_id:
            n1 = conn.execute("SELECT name FROM players WHERE id = ?", (p1_id,)).fetchone()["name"]
            n2 = conn.execute("SELECT name FROM players WHERE id = ?", (p2_id,)).fetchone()["name"]
            conn.execute(
                """
                INSERT INTO trios (
                    career_id, player1_id, player2_id, player3_id, team_name, region,
                    chemistry, elo_3v3, peak_elo_3v3, md10_games, md10_completed,
                    wins, losses, pr_score, is_camp_trio, is_active, formed_week
                ) VALUES (?, ?, ?, ?, ?, ?, 58, 1500, 0, 0, 0, 0, 0, 0.0, 1, 1, ?)
                """,
                (
                    career_id, uid, p1_id, p2_id,
                    f"{user['name']} / {n1} / {n2}", user["region"], career["week"],
                ),
            )
    return len(trio_tuples)


def _enrich_trio_row(conn: sqlite3.Connection, career_id: int, uid: int, t_row: sqlite3.Row) -> dict:
    pids = [t_row["player1_id"], t_row["player2_id"], t_row["player3_id"]]
    l1, l2, l3 = resolve_trio_3v3_legends(conn, t_row)
    leg_by_pid = {pids[0]: l1, pids[1]: l2, pids[2]: l3}
    u_leg = leg_by_pid.get(uid, l1)

    partner_ids = [pid for pid in pids if pid != uid]
    user_row = conn.execute("SELECT organization_id FROM players WHERE id = ?", (uid,)).fetchone()
    u_org = user_row["organization_id"] if user_row else None

    partners_out = []
    same_org_count = 0
    for pid in partner_ids:
        pr = conn.execute(
            """
            SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
            FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE p.id = ?
            """,
            (pid,),
        ).fetchone()
        if not pr:
            continue
        p_same_org = bool(u_org and u_org == pr["organization_id"])
        if p_same_org:
            same_org_count += 1
        p_leg = leg_by_pid.get(pid, pr["main_legend"])
        pd = dict(pr)
        pd.pop("elo_2v2_individual", None)
        pd.pop("peak_elo_2v2_individual", None)
        pd["legend_3v3"] = p_leg
        pd["legend_portrait"] = resolve_player_portrait(p_leg, pr["equipped_skin_id"])
        pd["tagged_name"] = format_tagged_name(pr["name"], pr["org_name"], pr["org_tag"])
        pd["same_org"] = p_same_org
        pd["bot_difficulty"] = asdict(overall_to_bot_difficulty(pr["overall"], chemistry_to_bot_modifier(t_row["chemistry"], same_org=p_same_org)))
        pd.update(build_player_prestige_fields(conn, pr, active_legend=p_leg))
        partners_out.append(pd)

    md10_done = bool(t_row["md10_completed"])
    rank_3v3 = None
    if md10_done:
        rank_3v3 = conn.execute(
            "SELECT COUNT(*) + 1 FROM trios WHERE career_id = ? AND is_active = 1 AND md10_completed = 1 AND elo_3v3 > ?",
            (career_id, t_row["elo_3v3"]),
        ).fetchone()[0]

    p_legs = [p["legend_3v3"] for p in partners_out]
    comp = evaluate_trio_comp(
        conn, career_id, u_leg,
        p_legs[0] if len(p_legs) > 0 else "Val",
        p_legs[1] if len(p_legs) > 1 else "Ada",
    )
    return {
        **dict(t_row),
        "md10_games": int(t_row["md10_games"] or 0),
        "md10_completed": md10_done,
        "is_camp_trio": bool(t_row["is_camp_trio"]),
        "same_org_count": same_org_count,
        "full_org_trio": same_org_count == 2,
        "rank_3v3": rank_3v3,
        "rank_info": rank_info_dict(t_row["elo_3v3"], t_row["wins"] or 0) if md10_done else unranked_rank_info_dict(),
        "user_legend_3v3": u_leg,
        "user_legend_3v3_xp": get_legend_proficiency(conn, uid, u_leg),
        "partners": partners_out,
        "partner1": partners_out[0] if len(partners_out) > 0 else None,
        "partner2": partners_out[1] if len(partners_out) > 1 else None,
        "comp": comp,
    }


def get_trio_hub_data(
    conn: sqlite3.Connection,
    career_id: int,
    region: Optional[str] = None,
    search: Optional[str] = None,
) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    user = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()

    trio_rows = conn.execute(
        """
        SELECT * FROM trios
        WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
        ORDER BY is_camp_trio DESC, elo_3v3 DESC, id DESC
        """,
        (career_id, uid, uid, uid),
    ).fetchall()
    user_trios = [_enrich_trio_row(conn, career_id, uid, r) for r in trio_rows]
    active_trio = user_trios[0] if user_trios else None

    current_partner_ids = {p["id"] for p in (active_trio["partners"] if active_trio else [])}
    friend_ids = {
        r[0] for r in conn.execute("SELECT player_id FROM friends WHERE career_id = ?", (career_id,)).fetchall()
    }
    camp_duo_row = conn.execute(
        """
        SELECT CASE WHEN player1_id = ? THEN player2_id ELSE player1_id END AS pid
        FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
        ORDER BY is_camp_duo DESC, id DESC LIMIT 1
        """,
        (uid, career_id, uid, uid),
    ).fetchone()
    camp_duo_pid = camp_duo_row["pid"] if camp_duo_row else None

    clauses = ["p.career_id = ?", "p.is_user = 0"]
    params: list = [career_id]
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
        FROM players p LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE {' AND '.join(clauses)}
        ORDER BY CASE WHEN p.organization_id IS NOT NULL AND p.organization_id = ? THEN 0 ELSE 1 END,
                 CASE WHEN p.id = ? THEN 0 ELSE 1 END,
                 CASE WHEN p.region = ? THEN 0 ELSE 1 END,
                 ABS(p.overall - ?) ASC, p.overall DESC
        LIMIT 60
        """,
        params + [user["organization_id"] or -1, camp_duo_pid or -1, user["region"], user["overall"] + 4],
    ).fetchall()

    candidates = []
    for r in rows:
        d = dict(r)
        d.pop("elo_2v2_individual", None)
        d.pop("peak_elo_2v2_individual", None)
        ovr_gap = r["overall"] - user["overall"]
        same_org = bool(user["organization_id"] and user["organization_id"] == r["organization_id"])
        is_friend = r["id"] in friend_ids
        is_camp_duo = r["id"] == camp_duo_pid
        score = 68 - (ovr_gap * 4.2) + (career["reputation"] * 0.45)
        if same_org:
            score += 32
        if is_friend:
            score += 20
        if is_camp_duo:
            score += 35
        if r["region"] == user["region"]:
            score += 10
        if r["is_retired_legend"]:
            score += 12
        d["same_org"] = same_org
        d["is_friend"] = is_friend
        d["is_camp_duo"] = is_camp_duo
        d["in_active_trio"] = r["id"] in current_partner_ids
        d["likely_accepts"] = score >= 42
        d["interest_score"] = max(5, min(100, round(score)))
        d["legend_portrait"] = resolve_player_portrait(r["main_legend"], r["equipped_skin_id"])
        d["tagged_name"] = format_tagged_name(r["name"], r["org_name"], r["org_tag"])
        d.update(build_player_prestige_fields(conn, r))
        candidates.append(d)

    active_tiers, patch_label, _ = get_career_weapon_tiers(conn, career_id)
    return {
        "active_trio": active_trio,
        "user_trios": user_trios,
        "candidates": candidates,
        "weapon_tierlist": get_weapon_meta_tierlist(weapon_tiers=active_tiers, include_brawlchemist=True),
        "meta_patch_label": patch_label,
        "training_done_this_week": bool(career["training_done_this_week"]),
        "energy": int(career["energy"]),
    }


def form_user_trio(
    conn: sqlite3.Connection,
    career_id: int,
    partner1_id: int,
    partner2_id: int,
    role: str = "camp",
) -> dict:
    if partner1_id == partner2_id:
        raise ValueError("Escolha dois parceiros diferentes para formar o Trio 3v3!")
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    if uid in (partner1_id, partner2_id):
        raise ValueError("Selecione dois outros jogadores como parceiros.")

    user = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
    p1 = conn.execute("SELECT * FROM players WHERE id = ? AND career_id = ?", (partner1_id, career_id)).fetchone()
    p2 = conn.execute("SELECT * FROM players WHERE id = ? AND career_id = ?", (partner2_id, career_id)).fetchone()
    if not p1 or not p2:
        raise ValueError("Um ou ambos os parceiros não foram encontrados.")

    from app.engine.season import assert_same_active_server, effective_player_region
    for t_chk in (p1, p2):
        try:
            assert_same_active_server(career, t_chk)
        except ValueError as srv_exc:
            return {
                "accepted": False,
                "same_server_blocked": True,
                "target_region": effective_player_region(t_chk),
                "reason": str(srv_exc),
            }

    friend_ids = {
        r[0] for r in conn.execute("SELECT player_id FROM friends WHERE career_id = ?", (career_id,)).fetchall()
    }
    camp_duo = conn.execute(
        """
        SELECT CASE WHEN player1_id = ? THEN player2_id ELSE player1_id END AS pid
        FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
        ORDER BY is_camp_duo DESC, id DESC LIMIT 1
        """,
        (uid, career_id, uid, uid),
    ).fetchone()
    camp_duo_pid = camp_duo["pid"] if camp_duo else None

    for t in (p1, p2):
        ovr_gap = t["overall"] - user["overall"]
        same_org = bool(user["organization_id"] and user["organization_id"] == t["organization_id"])
        score = 68 - (ovr_gap * 4.2) + (career["reputation"] * 0.45)
        if same_org:
            score += 32
        if t["id"] in friend_ids:
            score += 20
        if t["id"] == camp_duo_pid:
            score += 35
        if t["region"] == user["region"]:
            score += 10
        if t["is_retired_legend"]:
            score += 12
        if role == "ranked":
            score += 12
        if score < 42:
            return {
                "accepted": False,
                "reason": f"{t['name']} ({t['overall']} OVR) recusou o convite de Trio 3v3 por enquanto. Adicione como Amigo ou contrate para sua ORG!",
            }

    # Check if this exact unordered trio already exists!
    target_set = {uid, partner1_id, partner2_id}
    existing = None
    for row in conn.execute(
        "SELECT * FROM trios WHERE career_id = ? AND (player1_id = ? OR player2_id = ? OR player3_id = ?)",
        (career_id, uid, uid, uid),
    ).fetchall():
        if {row["player1_id"], row["player2_id"], row["player3_id"]} == target_set:
            existing = row
            break

    if role == "camp":
        conn.execute(
            "UPDATE trios SET is_camp_trio = 0 WHERE career_id = ? AND (player1_id = ? OR player2_id = ? OR player3_id = ?)",
            (career_id, uid, uid, uid),
        )

    if existing:
        conn.execute(
            "UPDATE trios SET is_active = 1, is_camp_trio = CASE WHEN ? = 'camp' THEN 1 ELSE is_camp_trio END WHERE id = ?",
            (role, existing["id"]),
        )
        return {
            "accepted": True,
            "trio_id": existing["id"],
            "reason": f"Trio {existing['team_name']} reativado com ELO próprio preservado ({existing['elo_3v3']} • {existing['wins']}V-{existing['losses']}D)!",
        }

    same_org_cnt = sum(
        1 for t in (p1, p2) if (user["organization_id"] and user["organization_id"] == t["organization_id"])
    )
    friend_cnt = sum(1 for t in (p1, p2) if t["id"] in friend_ids)
    start_chem = min(96, 54 + same_org_cnt * 14 + friend_cnt * 10)
    team_name = f"{user['name']} / {p1['name']} / {p2['name']}"
    cur = conn.execute(
        """
        INSERT INTO trios (
            career_id, player1_id, player2_id, player3_id, team_name, region,
            chemistry, elo_3v3, peak_elo_3v3, md10_games, md10_completed,
            wins, losses, pr_score, is_camp_trio, is_active, formed_week
        ) VALUES (?, ?, ?, ?, ?, ?, ?, 1500, 0, 0, 0, 0, 0, 0.0, ?, 1, ?)
        """,
        (career_id, uid, p1["id"], p2["id"], team_name, user["region"], start_chem, 1 if role == "camp" else 0, career["week"]),
    )
    return {
        "accepted": True,
        "trio_id": cur.lastrowid,
        "reason": f"Novo Trio 3v3 formado: {team_name}! MD10 real iniciada no 1500 (0/10) • Química inicial: {start_chem}/100!",
    }


def set_trio_legend(conn: sqlite3.Connection, career_id: int, slot: str, legend_name: str) -> dict:
    """Sets user's 3v3 Legend (slot='user') or requests partner1/partner2's 3v3 Legend."""
    career = conn.execute("SELECT user_player_id, reputation FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    trio = conn.execute(
        """
        SELECT * FROM trios
        WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
        ORDER BY is_camp_trio DESC, id DESC LIMIT 1
        """,
        (career_id, uid, uid, uid),
    ).fetchone()
    if not trio:
        raise ValueError("Você precisa de um Trio 3v3 ativo.")

    leg = normalize_legend(legend_name)
    pids = [trio["player1_id"], trio["player2_id"], trio["player3_id"]]
    cols = ["p1_legend_3v3", "p2_legend_3v3", "p3_legend_3v3"]
    partner_slots = [(pids[i], cols[i]) for i in range(3) if pids[i] != uid]
    user_col = cols[pids.index(uid)]

    if slot == "user":
        conn.execute(f"UPDATE trios SET {user_col} = ? WHERE id = ?", (leg, trio["id"]))
        return {"accepted": True, "legend": leg, "reason": f"Seu pick exclusivo de 3v3 agora é {leg}!"}

    idx = 0 if slot == "partner1" else 1
    if idx >= len(partner_slots):
        raise ValueError("Parceiro 3v3 inválido.")
    target_pid, target_col = partner_slots[idx]
    partner = conn.execute("SELECT * FROM players WHERE id = ?", (target_pid,)).fetchone()
    req_info = get_legend_info(leg)
    shared = len({partner["weapon1"], partner["weapon2"]} & {req_info.weapon1, req_info.weapon2})
    score = 100 if leg in (partner["main_legend"], partner["secondary_legend"]) else (35 + shared * 22 + (trio["chemistry"] - 50) * 0.6)
    if score < 50:
        return {
            "accepted": False,
            "reason": f"{partner['name']} preferiu não trocar para {leg} no 3v3. Tente uma lenda com {partner['weapon1']}/{partner['weapon2']}!",
        }
    conn.execute(f"UPDATE trios SET {target_col} = ? WHERE id = ?", (leg, trio["id"]))
    return {"accepted": True, "legend": leg, "reason": f"{partner['name']} aceitou jogar de {leg} no Trio 3v3!"}


def train_trio_comp_session(conn: sqlite3.Connection, career_id: int) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    if career["training_done_this_week"]:
        raise ValueError("Você já realizou seu treino de hoje! Avance o dia para treinar o Trio novamente.")
    if career["energy"] < 15:
        raise ValueError("Energia muito baixa (mínimo 15%). Descanse antes de treinar!")

    uid = career["user_player_id"]
    trio = conn.execute(
        """
        SELECT * FROM trios
        WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)
        ORDER BY is_camp_trio DESC, id DESC LIMIT 1
        """,
        (career_id, uid, uid, uid),
    ).fetchone()
    if not trio:
        raise ValueError("Forme um Trio 3v3 antes de treinar!")

    l1, l2, l3 = resolve_trio_3v3_legends(conn, trio)
    u_leg = l1 if trio["player1_id"] == uid else (l2 if trio["player2_id"] == uid else l3)
    chem_gain = random.randint(4, 7)
    conn.execute("UPDATE trios SET chemistry = MIN(100, chemistry + ?) WHERE id = ?", (chem_gain, trio["id"]))
    stat_res = award_player_stat_xp(conn, uid, {"teamplay": 12.0, "neutral": 6.0})
    leg_xp = award_legend_xp(conn, career_id, uid, u_leg, xp_gain=55, count_game=False, won=False)
    conn.execute("UPDATE careers SET energy = MAX(5, energy - 15), training_done_this_week = 1 WHERE id = ?", (career_id,))
    new_chem = min(100, int(trio["chemistry"]) + chem_gain)
    return {
        "ok": True,
        "chemistry_gain": chem_gain,
        "new_chemistry": new_chem,
        "legend_xp": leg_xp,
        "stat_gains": stat_res,
    }


def get_trios_rankings(
    conn: sqlite3.Connection,
    career_id: int,
    region: Optional[str] = None,
    search: Optional[str] = None,
    sort_by: str = "elo_3v3",
    page: int = 1,
    page_size: int = 50,
) -> dict:
    order_map = {
        "elo_3v3": "t.elo_3v3 DESC, t.peak_elo_3v3 DESC",
        "pr_score": "t.pr_score DESC, t.elo_3v3 DESC",
        "wins": "t.wins DESC, t.elo_3v3 DESC",
        "chemistry": "t.chemistry DESC, t.elo_3v3 DESC",
    }
    order_sql = order_map.get(sort_by, "t.elo_3v3 DESC, t.peak_elo_3v3 DESC")
    clauses = ["t.career_id = ?", "t.is_active = 1", "t.md10_completed = 1"]
    params: list = [career_id]
    if region and region != "ALL":
        clauses.append("t.region = ?")
        params.append(region)
    if search and search.strip():
        like = f"%{search.strip().lower()}%"
        clauses.append(
            "(LOWER(t.team_name) LIKE ? OR LOWER(p1.name) LIKE ? OR LOWER(p2.name) LIKE ? OR LOWER(p3.name) LIKE ?)"
        )
        params.extend([like, like, like, like])
    where = " AND ".join(clauses)
    offset = (page - 1) * page_size

    total = conn.execute(
        f"""
        SELECT COUNT(*) FROM trios t
        JOIN players p1 ON p1.id = t.player1_id
        JOIN players p2 ON p2.id = t.player2_id
        JOIN players p3 ON p3.id = t.player3_id
        WHERE {where}
        """,
        params,
    ).fetchone()[0]

    rows = conn.execute(
        f"""
        SELECT t.*,
               p1.name AS p1_name, p1.overall AS p1_ovr, p1.main_legend AS p1_leg, p1.is_user AS p1_u, o1.name AS p1_org, o1.tag AS p1_tag,
               p2.name AS p2_name, p2.overall AS p2_ovr, p2.main_legend AS p2_leg, p2.is_user AS p2_u, o2.name AS p2_org, o2.tag AS p2_tag,
               p3.name AS p3_name, p3.overall AS p3_ovr, p3.main_legend AS p3_leg, p3.is_user AS p3_u, o3.name AS p3_org, o3.tag AS p3_tag
        FROM trios t
        JOIN players p1 ON p1.id = t.player1_id
        JOIN players p2 ON p2.id = t.player2_id
        JOIN players p3 ON p3.id = t.player3_id
        LEFT JOIN organizations o1 ON o1.id = p1.organization_id
        LEFT JOIN organizations o2 ON o2.id = p2.organization_id
        LEFT JOIN organizations o3 ON o3.id = p3.organization_id
        WHERE {where}
        ORDER BY {order_sql}
        LIMIT ? OFFSET ?
        """,
        params + [page_size, offset],
    ).fetchall()

    out = []
    for idx, r in enumerate(rows, start=offset + 1):
        l1 = r["p1_legend_3v3"] or r["p1_leg"]
        l2 = r["p2_legend_3v3"] or r["p2_leg"]
        l3 = r["p3_legend_3v3"] or r["p3_leg"]
        tot_g = (r["wins"] or 0) + (r["losses"] or 0)
        out.append(
            {
                "id": r["id"],
                "rank": idx,
                "team_name": r["team_name"],
                "region": r["region"],
                "involves_user": bool(r["p1_u"] or r["p2_u"] or r["p3_u"]),
                "players": [
                    {"id": r["player1_id"], "name": format_tagged_name(r["p1_name"], r["p1_org"], r["p1_tag"]), "legend": l1, "portrait": legend_portrait_url(l1), "overall": r["p1_ovr"]},
                    {"id": r["player2_id"], "name": format_tagged_name(r["p2_name"], r["p2_org"], r["p2_tag"]), "legend": l2, "portrait": legend_portrait_url(l2), "overall": r["p2_ovr"]},
                    {"id": r["player3_id"], "name": format_tagged_name(r["p3_name"], r["p3_org"], r["p3_tag"]), "legend": l3, "portrait": legend_portrait_url(l3), "overall": r["p3_ovr"]},
                ],
                "avg_overall": round((r["p1_ovr"] + r["p2_ovr"] + r["p3_ovr"]) / 3.0),
                "elo_3v3": r["elo_3v3"],
                "peak_elo_3v3": r["peak_elo_3v3"],
                "wins": r["wins"],
                "losses": r["losses"],
                "winrate": round((r["wins"] / tot_g) * 100, 1) if tot_g > 0 else 0.0,
                "chemistry": r["chemistry"],
                "pr_score": round(float(r["pr_score"] or 0.0), 1),
                "rank_info": rank_info_dict(r["elo_3v3"], r["wins"] or 0),
            }
        )
    return {
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": max(1, math.ceil(total / page_size)),
        "trios": out,
    }
