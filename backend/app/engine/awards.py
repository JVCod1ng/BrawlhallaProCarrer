"""
Semi-Annual "Top 20 HLTV" Awards Engine (v0.17.0):
  - Runs at the close of every 6-month competitive split (Post-Midseason Jun 16 & Post-BCX Nov 18),
    captured BEFORE the Ranked Split Reset clears Peak ELOs & W-L stats!
  - Crowns:
      1) Top 20 Best Players of the Semester (`award_type = 'top20'`, ranks 1..20 with HLTV-style Rating 1.00..1.60)
      2) Breakout Star / Revelação do Semestre (`award_type = 'breakout'`)
      3) Best 2v2 Duo of the Semester (`award_type = 'best_duo'`)
  - Also exposes a Live Semester Projection ("Corrida ao Top 20") before the first ceremony completes!
"""

from __future__ import annotations

from datetime import datetime
import math
import sqlite3
from typing import Optional

from app.data.skins import resolve_player_portrait
from app.engine.ranks import format_tagged_name

TIER_HLTV_WEIGHT: dict[str, float] = {
    "bcx": 2.65,
    "lan": 2.05,
    "seasonal": 1.45,
    "org_cup": 0.90,
    "community": 0.68,
    "open": 0.65,
    "special": 0.45,
}


def _placement_points(pl: int) -> float:
    if pl <= 1:
        return 100.0
    if pl == 2:
        return 72.0
    if pl == 3:
        return 56.0
    if pl == 4:
        return 44.0
    if pl <= 6:
        return 34.0
    if pl <= 8:
        return 26.0
    if pl <= 12:
        return 16.0
    if pl <= 16:
        return 10.0
    if pl <= 32:
        return 5.0
    return 0.0


def _split_date_bounds(year: int, half: int) -> tuple[str, str]:
    if half == 1:
        return f"{year}-01-01", f"{year}-06-16"
    return f"{year}-06-17", f"{year}-12-31"


def _compute_semester_candidates(
    conn: sqlite3.Connection,
    career_id: int,
    start_iso: str,
    end_iso: str,
) -> tuple[list[dict], Optional[dict], Optional[dict]]:
    """
    Computes ranked Top-20 candidates, Breakout Star, and Best 2v2 Duo from live DB state
    within `[start_iso, end_iso]`. Does not mutate DB so it can power BOTH live projections
    and finalized end-of-semester ceremonies!
    """
    # 1. Aggregate semester tournament results per player (1v1, 2v2, 3v3)
    te_rows = conn.execute(
        """
        SELECT te.player_id, te.duo_id, te.trio_id, te.final_placement, te.prize_won,
               t.name AS t_name, t.tier, t.mode, t.event_date,
               d.player1_id AS d_p1, d.player2_id AS d_p2,
               tr.player1_id AS tr_p1, tr.player2_id AS tr_p2, tr.player3_id AS tr_p3
        FROM tournament_entries te
        JOIN tournaments t ON t.id = te.tournament_id
        LEFT JOIN duos d ON d.id = te.duo_id
        LEFT JOIN trios tr ON tr.id = te.trio_id
        WHERE t.career_id = ? AND t.status = 'completed'
          AND te.final_placement IS NOT NULL AND te.final_placement <= 32
          AND COALESCE(t.event_date, '') >= ? AND COALESCE(t.event_date, '') <= ?
        """,
        (career_id, start_iso, end_iso),
    ).fetchall()

    camp_stats: dict[int, dict] = {}
    duo_camp_pts: dict[int, dict] = {}

    def _get_cs(pid: int) -> dict:
        return camp_stats.setdefault(
            int(pid),
            {
                "pts": 0.0,
                "titles": 0,
                "bcx_titles": 0,
                "lan_titles": 0,
                "seasonal_titles": 0,
                "minor_titles": 0,
                "top8": 0,
                "events": 0,
                "sets_w": 0,
                "sets_l": 0,
                "games_w": 0,
                "games_l": 0,
                "best_label": "",
                "best_weight": -1.0,
            },
        )

    def _rec_camp(pid: Optional[int], tier: str, pl: int, t_name: str, mode: str) -> None:
        if not pid:
            return
        st = _get_cs(int(pid))
        w = TIER_HLTV_WEIGHT.get(tier, 0.65)
        pts = _placement_points(pl) * w * (1.0 if mode == "1v1" else (0.88 if mode == "2v2" else 0.72))
        st["pts"] += pts
        st["events"] += 1
        if pl == 1:
            st["titles"] += 1
            if tier == "bcx":
                st["bcx_titles"] += 1
            elif tier == "lan":
                st["lan_titles"] += 1
            elif tier == "seasonal":
                st["seasonal_titles"] += 1
            else:
                st["minor_titles"] += 1
        if pl <= 8:
            st["top8"] += 1
        if pts > st["best_weight"]:
            st["best_weight"] = pts
            st["best_label"] = f"Campeão {t_name}" if pl == 1 else f"#{pl} {t_name}"

    for r in te_rows:
        pl = int(r["final_placement"])
        tier = str(r["tier"] or "community")
        t_name = str(r["t_name"] or "Camp")
        mode = str(r["mode"] or "1v1")
        if r["player_id"]:
            _rec_camp(r["player_id"], tier, pl, t_name, mode)
        if r["duo_id"]:
            _rec_camp(r["d_p1"], tier, pl, t_name, "2v2")
            _rec_camp(r["d_p2"], tier, pl, t_name, "2v2")
            dst = duo_camp_pts.setdefault(
                int(r["duo_id"]),
                {"pts": 0.0, "titles": 0, "bcx_titles": 0, "lan_titles": 0, "top8": 0, "best_label": "", "best_w": -1.0},
            )
            dpts = _placement_points(pl) * TIER_HLTV_WEIGHT.get(tier, 0.65)
            dst["pts"] += dpts
            if pl == 1:
                dst["titles"] += 1
                if tier == "bcx":
                    dst["bcx_titles"] += 1
                elif tier == "lan":
                    dst["lan_titles"] += 1
            if pl <= 8:
                dst["top8"] += 1
            if dpts > dst["best_w"]:
                dst["best_w"] = dpts
                dst["best_label"] = f"Campeões {t_name}" if pl == 1 else f"#{pl} {t_name}"
        if r["trio_id"]:
            _rec_camp(r["tr_p1"], tier, pl, t_name, "3v3")
            _rec_camp(r["tr_p2"], tier, pl, t_name, "3v3")
            _rec_camp(r["tr_p3"], tier, pl, t_name, "3v3")

    # 1b. Aggregate REAL semester tournament set & game dominance (actual scores from `series`!)
    s_rows = conn.execute(
        """
        SELECT s.score1, s.score2, s.winner_side,
               s.p1_a_id, s.p1_b_id, s.p1_c_id,
               s.p2_a_id, s.p2_b_id, s.p2_c_id
        FROM series s
        JOIN tournaments t ON t.id = s.tournament_id
        WHERE t.career_id = ? AND t.status = 'completed' AND s.status = 'completed'
          AND s.winner_side IN (1, 2)
          AND COALESCE(t.event_date, '') >= ? AND COALESCE(t.event_date, '') <= ?
        """,
        (career_id, start_iso, end_iso),
    ).fetchall()
    for sr in s_rows:
        sc1 = max(0, int(sr["score1"] or 0))
        sc2 = max(0, int(sr["score2"] or 0))
        w_side = int(sr["winner_side"])
        for pid in (sr["p1_a_id"], sr["p1_b_id"], sr["p1_c_id"]):
            if pid and int(pid) in camp_stats:
                st = camp_stats[int(pid)]
                if w_side == 1:
                    st["sets_w"] += 1
                else:
                    st["sets_l"] += 1
                st["games_w"] += sc1
                st["games_l"] += sc2
        for pid in (sr["p2_a_id"], sr["p2_b_id"], sr["p2_c_id"]):
            if pid and int(pid) in camp_stats:
                st = camp_stats[int(pid)]
                if w_side == 2:
                    st["sets_w"] += 1
                else:
                    st["sets_l"] += 1
                st["games_w"] += sc2
                st["games_l"] += sc1

    # 2. Fetch candidate pool: User + Top 220 global players by PR/OVR/Peak + all semester Top-8 players
    pool_ids = set(camp_stats.keys())
    top_rows = conn.execute(
        """
        SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.career_id = ?
          AND (
              p.is_user = 1
              OR p.overall >= 85
              OR p.id IN (
                  SELECT id FROM players WHERE career_id = ?
                  ORDER BY (pr_score_1v1 + pr_score_2v2 * 0.55) DESC LIMIT 220
              )
          )
        """,
        (career_id, career_id),
    ).fetchall()
    by_id: dict[int, sqlite3.Row] = {int(r["id"]): r for r in top_rows}

    missing_ids = [pid for pid in pool_ids if pid not in by_id]
    if missing_ids:
        ph = ",".join("?" * len(missing_ids))
        for r in conn.execute(
            f"""
            SELECT p.*, o.name AS org_name, o.tag AS org_tag, o.color_hex AS org_color
            FROM players p
            LEFT JOIN organizations o ON o.id = p.organization_id
            WHERE p.id IN ({ph})
            """,
            missing_ids,
        ).fetchall():
            by_id[int(r["id"])] = r

    # Active peak 2v2 duo ELO per player
    duo_peaks: dict[int, int] = {}
    for dr in conn.execute(
        """
        SELECT player1_id, player2_id, MAX(elo_2v2, peak_elo_2v2) AS pk
        FROM duos WHERE career_id = ? AND is_active = 1
        """,
        (career_id,),
    ).fetchall():
        pk = int(dr["pk"] or 0)
        for pid_col in ("player1_id", "player2_id"):
            pid_v = int(dr[pid_col])
            if pk > duo_peaks.get(pid_v, 0):
                duo_peaks[pid_v] = pk

    scored: list[dict] = []
    for pid, p in by_id.items():
        if (int(p["is_retired_legend"] or 0) == 1 or int(p["is_retired"] or 0) == 1) and pid not in camp_stats and int(p["overall"] or 70) < 82:
            continue
        cs = camp_stats.get(
            pid,
            {
                "pts": 0.0,
                "titles": 0,
                "bcx_titles": 0,
                "lan_titles": 0,
                "seasonal_titles": 0,
                "minor_titles": 0,
                "top8": 0,
                "events": 0,
                "sets_w": 0,
                "sets_l": 0,
                "games_w": 0,
                "games_l": 0,
                "best_label": "",
            },
        )
        peak1 = max(int(p["elo_1v1"] or 0), int(p["peak_elo_1v1"] or 0))
        peak2 = max(int(p["elo_2v2"] or 0), int(p["peak_elo_2v2"] or 0), duo_peaks.get(pid, 0))
        ovr = int(p["overall"] or 70)
        pr1 = float(p["pr_score_1v1"] or 0.0)
        pr2 = float(p["pr_score_2v2"] or 0.0)
        pr_rec = float(p["pr_recent_1v1"] or 0.0) + float(p["pr_recent_2v2"] or 0.0) * 0.75
        w1, l1 = int(p["wins_1v1"] or 0), int(p["losses_1v1"] or 0)
        tot1 = w1 + l1

        # REAL Absolute Performance-Based HLTV Rating (NO artificial min..max rescaling, NO fixed #1=1.57!):
        #   - Pillar 1: Semester tournament placements, major/official titles & Top-8 consistency
        #   - Pillar 2: Real tournament game winrate (Bayesian-shrunk) + Ranked 1v1 efficiency
        #   - Pillar 3: Peak competitive ELO (capped at 3050 to block inflation) & recent PR momentum
        #   - Pillar 4: Pro skill baseline (OVR)
        camp_pts_contrib = 0.068 * math.log1p(max(0.0, cs["pts"]) / 160.0)
        title_contrib = min(
            0.095,
            cs["bcx_titles"] * 0.034
            + cs["lan_titles"] * 0.024
            + cs["seasonal_titles"] * 0.012
            + cs["minor_titles"] * 0.005,
        )
        top8_contrib = min(0.030, cs["top8"] * 0.005)

        cg_tot = cs["games_w"] + cs["games_l"]
        camp_gwr = (cs["games_w"] + 5.2) / (cg_tot + 10.0) if cg_tot > 0 else 0.52
        camp_wr_contrib = (camp_gwr - 0.52) * 0.20

        rk_wr = (w1 + 13.75) / (tot1 + 25.0) if tot1 > 0 else 0.55
        rk_wr_contrib = (rk_wr - 0.55) * 0.18

        eff_p1 = min(3050, max(1500, peak1))
        eff_p2 = min(3050, max(1500, peak2))
        elo_contrib = (
            max(0.0, (eff_p1 - 1800) / 1200.0) * 0.120
            + max(0.0, (eff_p2 - 1800) / 1200.0) * 0.038
        )
        pr_contrib = (
            0.024 * math.log1p(max(0.0, pr_rec) / 300.0)
            + 0.045 * math.log1p(max(0.0, pr1 + pr2 * 0.35) / 650.0)
        )
        ovr_contrib = max(0.0, (ovr - 72)) * 0.0042

        rating_exact = (
            0.91
            + camp_pts_contrib
            + title_contrib
            + top8_contrib
            + camp_wr_contrib
            + rk_wr_contrib
            + elo_contrib
            + pr_contrib
            + ovr_contrib
        )
        rating_exact = max(0.75, min(1.80, rating_exact))
        rating_score = round(rating_exact, 2)

        parts: list[str] = []
        if cs["titles"] > 0:
            parts.append(f"{cs['titles']} título{'s' if cs['titles'] > 1 else ''}")
        if cs["top8"] > 0:
            parts.append(f"{cs['top8']}x Top 8")
        if cs["best_label"]:
            parts.append(cs["best_label"])
        parts.append(f"Peak {peak1} ELO")
        highlight = " • ".join(parts[:3])

        scored.append(
            {
                "player_id": pid,
                "is_user": bool(p["is_user"]),
                "player_name": p["name"],
                "tagged_name": format_tagged_name(p["name"], p["org_name"], p["org_tag"]),
                "region": p["region"],
                "org_name": p["org_name"],
                "org_tag": p["org_tag"],
                "org_color": p["org_color"],
                "main_legend": p["main_legend"],
                "equipped_skin_id": p["equipped_skin_id"],
                "portrait": resolve_player_portrait(p["main_legend"], p["equipped_skin_id"]),
                "overall": ovr,
                "peak_elo_1v1": peak1,
                "peak_elo_2v2": peak2,
                "titles_won": int(cs["titles"]),
                "top8_finishes": int(cs["top8"]),
                "bcx_hist": int(p["bcx_titles_1v1"] or 0) + int(p["bcx_titles_2v2"] or 0),
                "camp_pts": float(cs["pts"]),
                "rating_exact": rating_exact,
                "rating_score": rating_score,
                "highlight_text": highlight,
            }
        )

    # STRICTLY MONOTONIC ranking by displayed HLTV Rating (guarantees a lower Rating NEVER ranks above a higher Rating!)
    scored.sort(
        key=lambda x: (
            x["rating_score"],
            x["rating_exact"],
            x["camp_pts"],
            x["titles_won"],
            x["peak_elo_1v1"],
        ),
        reverse=True,
    )
    top20 = scored[:20]
    for idx, item in enumerate(top20, start=1):
        item["rank_num"] = idx

    # 3. Breakout Star (Revelação do Semestre): highest non-BCX-champ rising player (OVR <= 89 or User outside top 3)
    breakout_pool = [
        s for s in scored[:80]
        if (s["overall"] <= 89 and s["bcx_hist"] == 0) or (s["is_user"] and s["overall"] <= 91)
    ]
    breakout: Optional[dict] = None
    if breakout_pool:
        b = dict(breakout_pool[0])
        b["rank_num"] = 1
        b["highlight_text"] = f"Revelação ({b['overall']} OVR) • {b['highlight_text']}"
        breakout = b

    # 4. Best 2v2 Duo of the Semester (same authentic absolute HLTV-style Rating math!)
    duo_rows = conn.execute(
        """
        SELECT d.*,
               p1.name AS p1_name, p1.overall AS p1_ovr, p1.main_legend AS p1_leg, p1.equipped_skin_id AS p1_skin,
               o1.name AS p1_org_name, o1.tag AS p1_org_tag,
               p2.name AS p2_name, p2.overall AS p2_ovr, p2.main_legend AS p2_leg, p2.equipped_skin_id AS p2_skin,
               o2.name AS p2_org_name, o2.tag AS p2_org_tag
        FROM duos d
        JOIN players p1 ON p1.id = d.player1_id
        JOIN players p2 ON p2.id = d.player2_id
        LEFT JOIN organizations o1 ON o1.id = p1.organization_id
        LEFT JOIN organizations o2 ON o2.id = p2.organization_id
        WHERE d.career_id = ? AND d.is_active = 1 AND d.md10_completed = 1
        ORDER BY (d.pr_score + d.elo_2v2 * 0.45) DESC
        LIMIT 80
        """,
        (career_id,),
    ).fetchall()
    best_duo: Optional[dict] = None
    best_duo_key: tuple = (-1.0, -1.0, -1.0)
    for d in duo_rows:
        did = int(d["id"])
        dc = duo_camp_pts.get(did, {"pts": 0.0, "titles": 0, "bcx_titles": 0, "lan_titles": 0, "top8": 0, "best_label": ""})
        pk2 = max(int(d["elo_2v2"] or 0), int(d["peak_elo_2v2"] or 0))
        avg_ovr = round((int(d["p1_ovr"] or 75) + int(d["p2_ovr"] or 75)) / 2.0)
        dw, dl = int(d["wins"] or 0), int(d["losses"] or 0)
        dwr = (dw + 11.0) / (dw + dl + 20.0) if (dw + dl) > 0 else 0.55
        d_rating_exact = (
            0.88
            + 0.112 * math.log1p(max(0.0, dc["pts"]) / 130.0)
            + min(0.11, dc.get("bcx_titles", 0) * 0.042 + dc.get("lan_titles", 0) * 0.028 + max(0, dc["titles"] - dc.get("bcx_titles", 0) - dc.get("lan_titles", 0)) * 0.015)
            + min(0.036, dc["top8"] * 0.006)
            + (dwr - 0.55) * 0.15
            + max(0.0, (min(3050, max(1500, pk2)) - 1900) / 1150.0) * 0.095
            + 0.028 * math.log1p(max(0.0, float(d["pr_score"] or 0.0)) / 850.0)
            + max(0.0, (avg_ovr - 75)) * 0.0024
        )
        d_rating_exact = max(0.80, min(1.78, d_rating_exact))
        d_rating = round(d_rating_exact, 2)
        cand_key = (d_rating, d_rating_exact, float(dc["pts"]))
        if cand_key > best_duo_key:
            best_duo_key = cand_key
            n1 = format_tagged_name(d["p1_name"], d["p1_org_name"], d["p1_org_tag"])
            n2 = format_tagged_name(d["p2_name"], d["p2_org_name"], d["p2_org_tag"])
            hl_parts = []
            if dc["titles"] > 0:
                hl_parts.append(f"{dc['titles']} título{'s' if dc['titles'] > 1 else ''} 2v2")
            if dc["best_label"]:
                hl_parts.append(dc["best_label"])
            hl_parts.append(f"Peak {pk2} ELO 2v2")
            best_duo = {
                "player_id": int(d["player1_id"]),
                "partner_id": int(d["player2_id"]),
                "player_name": f"{d['p1_name']} & {d['p2_name']}",
                "tagged_name": f"{n1} & {n2}",
                "region": d["region"],
                "org_name": d["p1_org_name"] if (d["p1_org_name"] and d["p1_org_name"] == d["p2_org_name"]) else None,
                "org_tag": d["p1_org_tag"] if (d["p1_org_tag"] and d["p1_org_tag"] == d["p2_org_tag"]) else None,
                "main_legend": d["p1_legend_2v2"] or d["p1_leg"],
                "equipped_skin_id": d["p1_skin"],
                "portrait": resolve_player_portrait(d["p1_legend_2v2"] or d["p1_leg"], d["p1_skin"]),
                "partner_portrait": resolve_player_portrait(d["p2_legend_2v2"] or d["p2_leg"], d["p2_skin"]),
                "overall": avg_ovr,
                "peak_elo_1v1": pk2,
                "peak_elo_2v2": pk2,
                "titles_won": int(dc["titles"]),
                "top8_finishes": int(dc["top8"]),
                "rank_num": 1,
                "rating_score": d_rating,
                "highlight_text": " • ".join(hl_parts[:3]),
            }

    return top20, breakout, best_duo


def generate_semester_hltv_awards(
    conn: sqlite3.Connection,
    career_id: int,
    split_key: str,
    iso_date: str,
    season: int,
    week: int,
    now: str,
) -> dict:
    """
    Finalizes and persists the Semi-Annual Top 20 HLTV Ceremony into `season_awards`!
    MUST be called BEFORE `perform_ranked_split_reset` wipes Peak ELO & W-L stats!
    """
    already = conn.execute(
        "SELECT 1 FROM season_awards WHERE career_id = ? AND split_key = ? LIMIT 1",
        (career_id, split_key),
    ).fetchone()
    if already:
        return {"already_generated": True, "split_key": split_key}

    yr = int(str(iso_date)[:4]) if (iso_date and str(iso_date)[:4].isdigit()) else (2025 + int(season or 1))
    half = 1 if ("midseason" in split_key or int(str(iso_date)[5:7]) <= 7) else 2
    split_label = f"{'1º Semestre' if half == 1 else '2º Semestre'} {yr} ({'Winter → Midseason' if half == 1 else 'Summer → BCX'})"
    start_iso, end_iso = _split_date_bounds(yr, half)

    top20, breakout, best_duo = _compute_semester_candidates(conn, career_id, start_iso, end_iso)
    if not top20:
        return {"generated": False, "split_key": split_key}

    inserts: list[tuple] = []
    for item in top20:
        inserts.append(
            (
                career_id, split_key, split_label, yr, half, "top20", item["rank_num"],
                item["player_id"], None, item["player_name"], item["region"],
                item["org_name"], item["org_tag"], item["main_legend"], item["equipped_skin_id"],
                item["overall"], item["peak_elo_1v1"], item["peak_elo_2v2"],
                item["titles_won"], item["top8_finishes"], item["rating_score"], item["highlight_text"], now,
            )
        )
    if breakout:
        inserts.append(
            (
                career_id, split_key, split_label, yr, half, "breakout", 1,
                breakout["player_id"], None, breakout["player_name"], breakout["region"],
                breakout["org_name"], breakout["org_tag"], breakout["main_legend"], breakout["equipped_skin_id"],
                breakout["overall"], breakout["peak_elo_1v1"], breakout["peak_elo_2v2"],
                breakout["titles_won"], breakout["top8_finishes"], breakout["rating_score"], breakout["highlight_text"], now,
            )
        )
    if best_duo:
        inserts.append(
            (
                career_id, split_key, split_label, yr, half, "best_duo", 1,
                best_duo["player_id"], best_duo["partner_id"], best_duo["player_name"], best_duo["region"],
                best_duo["org_name"], best_duo["org_tag"], best_duo["main_legend"], best_duo["equipped_skin_id"],
                best_duo["overall"], best_duo["peak_elo_1v1"], best_duo["peak_elo_2v2"],
                best_duo["titles_won"], best_duo["top8_finishes"], best_duo["rating_score"], best_duo["highlight_text"], now,
            )
        )

    conn.executemany(
        """
        INSERT INTO season_awards (
            career_id, split_key, split_label, year, half, award_type, rank_num,
            player_id, partner_id, player_name, region, org_name, org_tag,
            main_legend, equipped_skin_id, overall, peak_elo_1v1, peak_elo_2v2,
            titles_won, top8_finishes, rating_score, highlight_text, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        inserts,
    )
    conn.execute(
        "UPDATE careers SET last_awards_split_key = ? WHERE id = ?",
        (split_key, career_id),
    )

    mvp = top20[0]
    podium_txt = " • ".join(f"#{x['rank_num']} {x['player_name']} ({x['rating_score']:.2f})" for x in top20[:3])
    user_entry = next((x for x in top20 if x["is_user"]), None)

    # Record permanent Hall of Fame entries for the #1 MVP (and User if Top 20!)
    from app.engine.longevity import record_hall_of_fame_milestone
    record_hall_of_fame_milestone(
        conn,
        career_id,
        year=yr,
        event_date=iso_date,
        category="hltv_mvp",
        title=f"#1 MVP Semestral (HLTV): {mvp['player_name']} ({split_label})",
        subtitle=f"Rating {mvp['rating_score']:.2f} • {mvp['highlight_text']} • Pódio: {podium_txt}",
        player_id=mvp["player_id"],
        player_name=mvp["player_name"],
        region=mvp["region"],
        dedup_key=f"mvp_{split_key}",
        now=now,
    )
    if user_entry:
        record_hall_of_fame_milestone(
            conn,
            career_id,
            year=yr,
            event_date=iso_date,
            category="user_milestone",
            title=f"Top {user_entry['rank_num']} do Mundo (HLTV) — {split_label}",
            subtitle=f"{user_entry['player_name']} entrou no Top 20 Semestral com Rating {user_entry['rating_score']:.2f} ({user_entry['highlight_text']})!",
            player_id=user_entry["player_id"],
            player_name=user_entry["player_name"],
            region=user_entry["region"],
            dedup_key=f"u_top20_{split_key}",
            now=now,
        )

    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'AWARDS', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"PRÊMIO TOP 20 ({split_label}): {mvp['player_name']} é eleito o #1 do Semestre!",
            f"Pódio HLTV Rating: {podium_txt}."
            + (f" Revelação: {breakout['player_name']}." if breakout else "")
            + (f" Melhor Dupla 2v2: {best_duo['player_name']}." if best_duo else ""),
            now,
        ),
    )

    user_note = (
        f"\n\n🏆 VOCÊ ENTROU NO TOP 20! Você terminou em #{user_entry['rank_num']} do Mundo no {split_label} "
        f"(Rating {user_entry['rating_score']:.2f} • {user_entry['highlight_text']})!"
        if user_entry
        else "\n\nContinue acumulando Tops em campeonatos e Peak ELO alto para conquistar seu lugar no Top 20 do próximo semestre!"
    )
    conn.execute(
        """
        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
        VALUES (?, ?, ?, ?, 'news', ?, ?, '{}', 'unread', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"Cerimônia Top 20 Semestral (HLTV) — {split_label}",
            (
                f"Os 20 melhores jogadores do {split_label} foram coroados oficialmente!\n\n"
                f"• Pódio Global: {podium_txt}\n"
                + (f"• Revelação do Semestre: {breakout['player_name']} ({breakout['region']})\n" if breakout else "")
                + (f"• Melhor Dupla 2v2: {best_duo['player_name']} ({best_duo['region']})\n" if best_duo else "")
                + f"{user_note}\n\nConfira a lista completa na aba Ranking → Top 20 (HLTV)!"
            ),
            now,
        ),
    )
    return {
        "generated": True,
        "split_key": split_key,
        "split_label": split_label,
        "mvp_name": mvp["player_name"],
        "mvp_rating": mvp["rating_score"],
        "user_rank": user_entry["rank_num"] if user_entry else None,
        "count": len(top20),
    }


def list_career_season_awards(
    conn: sqlite3.Connection,
    career_id: int,
    split_key: Optional[str] = None,
) -> dict:
    """
    Returns all finalized Semi-Annual Top 20 HLTV ceremonies + the selected split's full Top 20, Breakout & Best Duo.
    Also provides a real-time Live Semester Projection (`is_live_projection=True`) when `split_key == 'live'`
    or when no split ceremony has completed yet!
    """
    career = conn.execute("SELECT career_date, season, user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = int(career["user_player_id"] or -1)
    c_date = str(career["career_date"] or "2026-01-05")
    yr = int(c_date[:4]) if len(c_date) >= 4 and c_date[:4].isdigit() else (2025 + int(career["season"] or 1))
    m_val = int(c_date[5:7]) if len(c_date) >= 7 and c_date[5:7].isdigit() else 1
    live_half = 1 if (m_val < 6 or (m_val == 6 and int(c_date[8:10] or "1") <= 15)) else 2
    live_label = f"Corrida Ao Vivo • {'1º Semestre' if live_half == 1 else '2º Semestre'} {yr}"

    split_rows = conn.execute(
        """
        SELECT split_key, split_label, year, half, MAX(created_at) AS created_at
        FROM season_awards
        WHERE career_id = ?
        GROUP BY split_key, split_label, year, half
        ORDER BY year DESC, half DESC
        """,
        (career_id,),
    ).fetchall()
    splits = [
        {
            "split_key": r["split_key"],
            "split_label": r["split_label"],
            "year": int(r["year"]),
            "half": int(r["half"]),
            "is_live": False,
        }
        for r in split_rows
    ]
    splits.insert(0, {"split_key": "live", "split_label": live_label, "year": yr, "half": live_half, "is_live": True})

    # Default to the most recent finalized ceremony if any exists; otherwise live projection!
    if split_key is None:
        chosen_key = split_rows[0]["split_key"] if split_rows else "live"
    else:
        chosen_key = split_key

    if chosen_key == "live":
        s_iso, e_iso = _split_date_bounds(yr, live_half)
        top20, breakout, best_duo = _compute_semester_candidates(conn, career_id, s_iso, e_iso)
        return {
            "selected_split_key": "live",
            "selected_split_label": live_label,
            "is_live_projection": True,
            "splits": splits,
            "top20": top20,
            "breakout": breakout,
            "best_duo": best_duo,
        }

    rows = conn.execute(
        """
        SELECT * FROM season_awards
        WHERE career_id = ? AND split_key = ?
        ORDER BY CASE award_type WHEN 'top20' THEN 0 WHEN 'breakout' THEN 1 ELSE 2 END, rank_num ASC
        """,
        (career_id, chosen_key),
    ).fetchall()

    top20_out: list[dict] = []
    breakout_out: Optional[dict] = None
    best_duo_out: Optional[dict] = None
    sel_label = chosen_key

    for r in rows:
        sel_label = r["split_label"]
        entry = {
            "id": r["id"],
            "rank_num": int(r["rank_num"]),
            "player_id": r["player_id"],
            "partner_id": r["partner_id"],
            "is_user": bool(r["player_id"] and int(r["player_id"]) == uid),
            "player_name": r["player_name"],
            "tagged_name": format_tagged_name(r["player_name"], r["org_name"], r["org_tag"]),
            "region": r["region"],
            "org_name": r["org_name"],
            "org_tag": r["org_tag"],
            "main_legend": r["main_legend"],
            "portrait": resolve_player_portrait(r["main_legend"], r["equipped_skin_id"]),
            "overall": int(r["overall"]),
            "peak_elo_1v1": int(r["peak_elo_1v1"]),
            "peak_elo_2v2": int(r["peak_elo_2v2"]),
            "titles_won": int(r["titles_won"]),
            "top8_finishes": int(r["top8_finishes"]),
            "rating_score": round(float(r["rating_score"]), 2),
            "highlight_text": r["highlight_text"],
            "split_label": r["split_label"],
            "year": int(r["year"]),
            "half": int(r["half"]),
        }
        if r["award_type"] == "top20":
            top20_out.append(entry)
        elif r["award_type"] == "breakout":
            breakout_out = entry
        elif r["award_type"] == "best_duo":
            best_duo_out = entry

    return {
        "selected_split_key": chosen_key,
        "selected_split_label": sel_label,
        "is_live_projection": False,
        "splits": splits,
        "top20": top20_out,
        "breakout": breakout_out,
        "best_duo": best_duo_out,
    }


def get_player_hltv_awards(conn: sqlite3.Connection, career_id: int, player_id: int) -> list[dict]:
    """Returns all permanent Semi-Annual Top 20 HLTV awards won by `player_id` for their Player Profile!"""
    rows = conn.execute(
        """
        SELECT * FROM season_awards
        WHERE career_id = ? AND (player_id = ? OR partner_id = ?)
        ORDER BY year DESC, half DESC, CASE award_type WHEN 'top20' THEN 0 WHEN 'breakout' THEN 1 ELSE 2 END, rank_num ASC
        """,
        (career_id, player_id, player_id),
    ).fetchall()
    out: list[dict] = []
    for r in rows:
        half_short = f"{r['half']}º Sem '{str(r['year'])[-2:]}"
        if r["award_type"] == "top20":
            badge = f"#{r['rank_num']} MVP ({half_short})" if int(r["rank_num"]) == 1 else f"#{r['rank_num']} Top 20 ({half_short})"
            color = "#ffd700" if int(r["rank_num"]) == 1 else ("#38bdf8" if int(r["rank_num"]) <= 5 else "#c084fc")
        elif r["award_type"] == "breakout":
            badge = f"Revelação ({half_short})"
            color = "#34d399"
        else:
            badge = f"Melhor Dupla 2v2 ({half_short})"
            color = "#f59e0b"
        out.append(
            {
                "id": r["id"],
                "split_key": r["split_key"],
                "split_label": r["split_label"],
                "award_type": r["award_type"],
                "rank_num": int(r["rank_num"]),
                "rating_score": round(float(r["rating_score"]), 2),
                "badge_label": badge,
                "color_hex": color,
                "highlight_text": r["highlight_text"],
            }
        )
    return out
