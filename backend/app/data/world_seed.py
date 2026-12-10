"""
Creates and seeds a complete career world from the 45,000+ real live Brawlhalla API
master cache (5,000 players + 250 real 2v2 teams per region across 9 regions)
with 2026 PR Overalls, IRIS + curated orgs, and MD10 on user's 2v2 duo!
"""

from datetime import datetime
import json
import random
import sqlite3
from typing import Optional

from app.config import DEFAULT_REPLAYS_DIR
from app.data.api_sync import load_master_cache
from app.data.legends import LEGENDS, get_legend_info, normalize_legend
from app.data.top_legends import (
    build_fallback_top5,
    normalize_top_legends_pool,
    xp_for_legend_level,
)
from app.data.pr_2026 import (
    KITSUNE_BH_ID,
    KITSUNE_NAME,
    KITSUNE_POTENTIAL,
    SECRET_PRODIGY_BH_ID,
    SECRET_PRODIGY_MAIN_LEGEND,
    SECRET_PRODIGY_NAME,
    SECRET_PRODIGY_POTENTIAL,
    SECRET_PRODIGY_SECONDARY_LEGEND,
    get_historical_major_titles,
    match_pr_profile,
)
from app.data.pro_enrichment import _estimate_fallback_levels, sanitize_player_name
from app.data.real_players import (
    REAL_ORGS,
    REAL_PLAYERS,
    SPONSOR_CATALOG,
    UPGRADE_CATALOG,
    OrgSeed,
    overall_to_elo,
)

ARCHETYPE_MODIFIERS: dict[str, dict[str, int]] = {
    "Rushdown": {"neutral": 1, "punish": 4, "edgeguard": 2, "mental": -1, "teamplay": 0},
    "Defensive": {"neutral": 4, "punish": 0, "edgeguard": 1, "mental": 3, "teamplay": 1},
    "Edgeguard": {"neutral": 0, "punish": 2, "edgeguard": 5, "mental": 0, "teamplay": 1},
    "2v2 Setup": {"neutral": 1, "punish": 1, "edgeguard": 0, "mental": 1, "teamplay": 5},
    "All-Rounder": {"neutral": 2, "punish": 2, "edgeguard": 2, "mental": 2, "teamplay": 2},
}

ARCHETYPES = list(ARCHETYPE_MODIFIERS.keys())

EXTRA_ORGS = [
    OrgSeed("IRIS", 1, "GLOBAL", 95, 2050.0, 26, 12, "#f43f5e"),
    OrgSeed("p2 Esports", 1, "SEA", 89, 1700.0, 22, 14, "#22c55e"),
]


def _build_secondary_map() -> dict[str, list[str]]:
    by_leg: dict[str, list[str]] = {}
    for leg in LEGENDS:
        shared = [
            o.name
            for o in LEGENDS
            if o.name != leg.name
            and (o.weapon1 in (leg.weapon1, leg.weapon2) or o.weapon2 in (leg.weapon1, leg.weapon2))
        ]
        by_leg[leg.name] = shared or ["Val"]
    return by_leg


SECONDARY_MAP = _build_secondary_map()


def create_new_career(
    conn: sqlite3.Connection,
    player_name: str,
    region: str = "BRZ",
    main_legend: str = "Mordex",
    archetype: str = "All-Rounder",
    starting_tier: str = "gold",
    replays_dir: Optional[str] = None,
    seed: Optional[int] = None,
    use_master_cache: bool = True,
) -> int:
    rng = random.Random(seed)
    now = datetime.now().isoformat(timespec="seconds")
    canonical_legend = normalize_legend(main_legend, fallback="Mordex")
    leg_info = get_legend_info(canonical_legend)
    arch = archetype if archetype in ARCHETYPE_MODIFIERS else "All-Rounder"
    rep_dir = replays_dir.strip() if replays_dir and replays_dir.strip() else str(DEFAULT_REPLAYS_DIR)

    tier_map = {
        "silver": (55, 97, 1260, 800.0, 120, 6),
        "gold": (64, 97, 1510, 1400.0, 260, 12),
        "rookie": (64, 97, 1510, 1400.0, 260, 12),
        "platinum": (70, 98, 1780, 2200.0, 480, 20),
        "prodigy": (70, 98, 1780, 2200.0, 480, 20),
        "diamond": (75, 98, 2060, 3200.0, 750, 30),
        "challenger": (75, 98, 2060, 3200.0, 750, 30),
    }
    start_ovr, start_pot, start_elo, start_cash, start_fanbase, start_rep = tier_map.get(
        starting_tier.lower(), tier_map["gold"]
    )

    cur = conn.execute(
        """
        INSERT INTO careers (
            name, region, season, week, max_weeks, career_date, replays_dir,
            cash, fanbase, reputation, energy, morale,
            training_done_this_week, ranked_matches_this_week, created_at, updated_at
        ) VALUES (?, ?, 1, 1, 52, '2026-01-05', ?, ?, ?, ?, 100, 80, 0, 0, ?, ?)
        """,
        (
            f"{player_name} — {region}",
            region,
            rep_dir,
            start_cash,
            start_fanbase,
            start_rep,
            now,
            now,
        ),
    )
    career_id = cur.lastrowid

    # 1. Seed organizations (including IRIS & p2 Esports!)
    org_map: dict[str, int] = {}
    for org in list(REAL_ORGS) + EXTRA_ORGS:
        c = conn.execute(
            """
            INSERT INTO organizations (
                career_id, name, tier, region, prestige, weekly_salary_base,
                training_bonus_pct, prize_cut_pct, color_hex, is_originals
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                career_id, org.name, org.tier, org.region, org.prestige,
                org.weekly_salary_base, org.training_bonus_pct, org.prize_cut_pct,
                org.color_hex, int(org.is_originals),
            ),
        )
        org_map[org.name] = c.lastrowid

    # 2. Create User Pro Player
    mods = ARCHETYPE_MODIFIERS[arch]
    user_acc_lv_map = {"silver": 18, "gold": 32, "rookie": 32, "platinum": 54, "prodigy": 54, "diamond": 76, "challenger": 76}
    user_acc_lv = user_acc_lv_map.get(starting_tier.lower(), 32)
    user_cur = conn.execute(
        """
        INSERT INTO players (
            career_id, organization_id, brawlhalla_id, name, is_user, is_retired_legend,
            region, main_legend, secondary_legend, weapon1, weapon2,
            archetype, overall, potential, elo_1v1, peak_elo_1v1, elo_2v2, peak_elo_2v2,
            api_tier, stats_enriched,
            neutral, punish, edgeguard, mental, teamplay, form,
            account_level, main_legend_level, secondary_legend_level
        ) VALUES (?, NULL, NULL, ?, 1, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, 1, ?, ?, ?, ?, ?, 80, ?, 1, 1)
        """,
        (
            career_id,
            player_name.strip(),
            region,
            canonical_legend,
            rng.choice(SECONDARY_MAP[canonical_legend]),
            leg_info.weapon1,
            leg_info.weapon2,
            arch,
            start_ovr,
            start_pot,
            start_elo,
            start_elo,
            start_elo,
            start_elo,
            max(45, min(99, start_ovr + mods["neutral"])),
            max(45, min(99, start_ovr + mods["punish"])),
            max(45, min(99, start_ovr + mods["edgeguard"])),
            max(45, min(99, start_ovr + mods["mental"])),
            max(45, min(99, start_ovr + mods["teamplay"])),
            user_acc_lv,
        ),
    )
    user_player_id = user_cur.lastrowid
    conn.execute("UPDATE careers SET user_player_id = ? WHERE id = ?", (user_player_id, career_id))

    for mode in ("1v1", "2v2"):
        conn.execute(
            """
            INSERT INTO elo_history (career_id, player_id, mode, season, week, event_date, elo_before, elo_after, recorded_at)
            VALUES (?, ?, ?, 1, 1, '2026-01-05', ?, ?, ?)
            """,
            (career_id, user_player_id, mode, start_elo, start_elo, now),
        )

    # 3. Bulk-seed NPC Players (~45,000 from master cache!)
    cache = load_master_cache() if use_master_cache else None
    player_tuples: list[tuple] = []
    seen_bh_ids: set[int] = set()
    legend_names = [leg.name for leg in LEGENDS]

    if cache and len(cache.get("players", [])) > 300:
        for p in cache["players"]:
            bh_id = p.get("brawlhalla_id")
            if bh_id is not None:
                bh_int = int(bh_id)
                if bh_int in seen_bh_ids:
                    continue
                seen_bh_ids.add(bh_int)
            else:
                bh_int = None
            is_secret_prodigy = bool(bh_int == SECRET_PRODIGY_BH_ID)
            is_kitsune = bool(bh_int == KITSUNE_BH_ID)
            clean_name = (
                SECRET_PRODIGY_NAME
                if is_secret_prodigy
                else (KITSUNE_NAME if is_kitsune else sanitize_player_name(p.get("name"), bh_int))
            )
            leg = (
                SECRET_PRODIGY_MAIN_LEGEND
                if is_secret_prodigy
                else normalize_legend(p.get("main_legend"), fallback="Bödvar")
            )
            linfo = get_legend_info(leg)
            sec = (
                SECRET_PRODIGY_SECONDARY_LEGEND
                if is_secret_prodigy
                else normalize_legend(p.get("secondary_legend"), fallback=rng.choice(SECONDARY_MAP[leg]))
            )
            ovr = int(p.get("overall") or 65)
            pot = (
                max(ovr, SECRET_PRODIGY_POTENTIAL)
                if is_secret_prodigy
                else (
                    max(ovr, KITSUNE_POTENTIAL)
                    if is_kitsune
                    else max(ovr, int(p.get("potential") or ovr))
                )
            )
            rating = int(p.get("rating") or overall_to_elo(ovr))
            peak = max(rating, int(p.get("peak_rating") or rating))
            elo2 = max(900, rating + rng.randint(-45, 45))
            org_id = org_map.get(p.get("org")) if p.get("org") else None
            if p.get("is_retired_legend") and "The Originals" in org_map:
                org_id = org_map["The Originals"]
            npc_arch = ARCHETYPES[ovr % len(ARCHETYPES)]
            am = ARCHETYPE_MODIFIERS[npc_arch]

            est_acc, est_mlv, est_slv = _estimate_fallback_levels(rating, int(p.get("wins") or 0), int(p.get("losses") or 0))
            acc_lv = int(p.get("account_level") or est_acc)
            main_lv = int(p.get("main_legend_level") or est_mlv)
            sec_lv = int(p.get("secondary_legend_level") or est_slv)
            bcx1 = int(p.get("bcx_titles_1v1") or 0)
            bcx2 = int(p.get("bcx_titles_2v2") or 0)
            ms1 = int(p.get("midseason_titles_1v1") or 0)
            ms2 = int(p.get("midseason_titles_2v2") or 0)
            seed_num = bh_int if bh_int is not None else (len(player_tuples) + 17)
            ml_xp_seed = xp_for_legend_level(main_lv) + ((abs(seed_num * 37) % 120) if main_lv < 100 else 0)
            raw_top5 = p.get("top_legends")
            if isinstance(raw_top5, list) and len(raw_top5) >= 5:
                # Fast path: master_rankings.json already holds validated Top-5 entries!
                top_leg_json = json.dumps(raw_top5, ensure_ascii=False, separators=(",", ":"))
            else:
                norm_top5 = normalize_top_legends_pool(
                    raw_top5, leg, main_lv, ml_xp_seed,
                    secondary_legend=sec, secondary_level=sec_lv, overall=ovr, seed_val=seed_num,
                )
                top_leg_json = json.dumps(norm_top5, ensure_ascii=False, separators=(",", ":"))

            player_tuples.append(
                (
                    career_id, org_id, bh_int, clean_name, 0, int(bool(p.get("is_retired_legend"))),
                    p["region"], leg, sec, linfo.weapon1, linfo.weapon2, None,
                    npc_arch, ovr, pot, rating, peak, elo2, elo2,
                    p.get("tier"), 1 if is_secret_prodigy else int(bool(p.get("stats_enriched"))),
                    max(45, min(99, ovr + am["neutral"])),
                    max(45, min(99, ovr + am["punish"])),
                    max(45, min(99, ovr + am["edgeguard"])),
                    max(45, min(99, ovr + am["mental"])),
                    max(45, min(99, ovr + am["teamplay"])),
                    rng.randint(68, 86),
                    int(p.get("wins") or 0),
                    int(p.get("losses") or 0),
                    acc_lv, main_lv, sec_lv, ml_xp_seed, top_leg_json, bcx1, bcx2, ms1, ms2,
                )
            )

        # Ensure EVERY player from the real 2v2 teams leaderboard exists so ZERO real 2v2 teams get dropped!
        for t in cache.get("teams_2v2", []):
            for pid_k, name_k in (("p1_id", "p1_name"), ("p2_id", "p2_name")):
                bh = int(t[pid_k])
                if bh not in seen_bh_ids:
                    seen_bh_ids.add(bh)
                    uname = sanitize_player_name(t[name_k], bh)
                    pr = match_pr_profile(uname, region=t["region"], brawlhalla_id=bh, rating=int(t["rating"]))
                    leg = normalize_legend(pr.main_legend if pr else legend_names[bh % len(legend_names)])
                    linfo = get_legend_info(leg)
                    ovr = pr.overall if pr else max(62, min(85, round(60 + (t["rating"] - 1400) / 45)))
                    pot = pr.potential if pr else min(92, ovr + 3)
                    org_id = org_map.get(pr.org) if (pr and pr.org) else None
                    est_acc, est_mlv, est_slv = _estimate_fallback_levels(int(t["rating"]), int(t.get("wins") or 0), int(t.get("losses") or 0), is_pr=bool(pr))
                    sec_l = rng.choice(SECONDARY_MAP[leg])
                    ml_xp_seed = xp_for_legend_level(est_mlv) + ((abs(bh * 37) % 120) if est_mlv < 100 else 0)
                    top_leg_json = json.dumps(
                        build_fallback_top5(leg, est_mlv, secondary_legend=sec_l, secondary_level=est_slv, overall=ovr, seed_val=bh, main_xp=ml_xp_seed),
                        ensure_ascii=False, separators=(",", ":"),
                    )
                    player_tuples.append(
                        (
                            career_id, org_id, bh, uname, 0, 0,
                            t["region"], leg, sec_l, linfo.weapon1, linfo.weapon2, None,
                            "2v2 Setup", ovr, pot, max(1200, t["rating"] - 80), max(1200, t["peak_rating"] - 60),
                            t["rating"], t["peak_rating"], t.get("tier"), 0,
                            ovr, ovr, ovr, ovr, min(99, ovr + 3), 76,
                            int(t.get("wins") or 0), int(t.get("losses") or 0),
                            est_acc, est_mlv, est_slv, ml_xp_seed, top_leg_json,
                            pr.bcx_1v1 if pr else 0, pr.bcx_2v2 if pr else 0,
                            pr.midseason_1v1 if pr else 0, pr.midseason_2v2 if pr else 0,
                        )
                    )
    else:
        for p in REAL_PLAYERS:
            pr = match_pr_profile(p.name, region=p.region, rating=2600 if p.overall >= 85 else 1800)
            leg = normalize_legend(pr.main_legend if pr else p.legend, fallback="Teros")
            linfo = get_legend_info(leg)
            w1 = p.weapons[0] if len(p.weapons) > 0 else linfo.weapon1
            w2 = p.weapons[1] if len(p.weapons) > 1 else linfo.weapon2
            w3 = p.weapons[2] if len(p.weapons) > 2 else None
            ovr = pr.overall if pr else (70 if p.is_retired_legend else min(p.overall, 85))
            pot = pr.potential if pr else rng.randint(p.pot_min, p.pot_max)
            npc_arch = rng.choice(ARCHETYPES)
            am = ARCHETYPE_MODIFIERS[npc_arch]
            base_elo = overall_to_elo(ovr)
            elo1 = base_elo + rng.randint(-15, 15)
            elo2 = base_elo + rng.randint(-35, 35)
            org_name = (pr.org if pr and pr.org else None) or p.org
            org_id = org_map.get(org_name) if org_name else None
            hist = get_historical_major_titles(p.name, region=p.region, overall=ovr)
            est_acc, est_mlv, est_slv = _estimate_fallback_levels(elo1, 80, 30, is_pr=bool(pr or p.is_retired_legend))
            if pr and pr.overall >= 94:
                est_acc, est_mlv = 100, 100
            sec_l = rng.choice(SECONDARY_MAP[leg])
            seed_num = (pr.brawlhalla_id if (pr and pr.brawlhalla_id) else (len(player_tuples) + 101))
            ml_xp_seed = xp_for_legend_level(est_mlv) + ((abs(seed_num * 37) % 120) if est_mlv < 100 else 0)
            top_leg_json = json.dumps(
                build_fallback_top5(leg, est_mlv, secondary_legend=sec_l, secondary_level=est_slv, overall=ovr, seed_val=seed_num, main_xp=ml_xp_seed),
                ensure_ascii=False, separators=(",", ":"),
            )

            player_tuples.append(
                (
                    career_id, org_id, pr.brawlhalla_id if pr else None, p.name, 0, int(p.is_retired_legend),
                    p.region, leg, sec_l, w1, w2, w3,
                    npc_arch, ovr, pot, elo1, elo1 + 15, elo2, elo2 + 15,
                    "Valhallan" if elo1 >= 2400 else ("Diamond" if elo1 >= 2000 else "Platinum 3"),
                    1,
                    max(45, min(99, ovr + am["neutral"])),
                    max(45, min(99, ovr + am["punish"])),
                    max(45, min(99, ovr + am["edgeguard"])),
                    max(45, min(99, ovr + am["mental"])),
                    max(45, min(99, ovr + am["teamplay"])),
                    rng.randint(68, 88),
                    rng.randint(25, 140),
                    rng.randint(10, 75),
                    est_acc, est_mlv, est_slv, ml_xp_seed, top_leg_json,
                    pr.bcx_1v1 if pr else hist["bcx_1v1"],
                    pr.bcx_2v2 if pr else hist["bcx_2v2"],
                    pr.midseason_1v1 if pr else hist["midseason_1v1"],
                    pr.midseason_2v2 if pr else hist["midseason_2v2"],
                )
            )

    conn.executemany(
        """
        INSERT INTO players (
            career_id, organization_id, brawlhalla_id, name, is_user, is_retired_legend,
            region, main_legend, secondary_legend, weapon1, weapon2, weapon3,
            archetype, overall, potential, elo_1v1, peak_elo_1v1, elo_2v2, peak_elo_2v2,
            api_tier, stats_enriched,
            neutral, punish, edgeguard, mental, teamplay, form, wins_1v1, losses_1v1,
            account_level, main_legend_level, secondary_legend_level, main_legend_xp, top_legends_json,
            bcx_titles_1v1, bcx_titles_2v2, midseason_titles_1v1, midseason_titles_2v2
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        player_tuples,
    )

    # 4. Seed ALL Real 2v2 Teams (from API leaderboard + extra regional pairings for large 2v2 brackets!)
    duo_tuples: list[tuple] = []
    seen_pairs: set[tuple[int, int]] = set()
    used_single_pair: set[int] = {user_player_id}

    if cache and cache.get("teams_2v2"):
        bh_to_pid: dict[int, tuple[int, str, str]] = {
            r["brawlhalla_id"]: (r["id"], r["name"], r["region"])
            for r in conn.execute(
                "SELECT id, brawlhalla_id, name, region FROM players WHERE career_id = ? AND brawlhalla_id IS NOT NULL",
                (career_id,),
            ).fetchall()
        }
        for t in cache["teams_2v2"]:
            a = bh_to_pid.get(int(t["p1_id"]))
            b = bh_to_pid.get(int(t["p2_id"]))
            if not a or not b or a[0] == b[0]:
                continue
            # Strictly same-region NPC duos ONLY (never pair cross-server players!)
            if a[2] != b[2]:
                continue
            pair = (min(a[0], b[0]), max(a[0], b[0]))
            if pair in seen_pairs:
                continue
            seen_pairs.add(pair)
            used_single_pair.add(a[0])
            used_single_pair.add(b[0])
            rating = int(t["rating"])
            peak = max(rating, int(t.get("peak_rating") or rating))
            duo_reg = a[2]
            duo_tuples.append(
                (
                    career_id, a[0], b[0], f"{a[1]} & {b[1]}", duo_reg,
                    rng.randint(68, 95), rating, peak, t.get("tier"),
                    10, 1, int(t.get("wins") or 0), int(t.get("losses") or 0), 1, 1,
                )
            )

    # Ensure every region has rich 2v2 depth across Diamond/Platinum/Gold/Silver (~160+ extra duos per region)
    regions_present = [
        r[0] for r in conn.execute("SELECT DISTINCT region FROM players WHERE career_id = ?", (career_id,)).fetchall()
    ]
    for reg in regions_present:
        reg_players = conn.execute(
            """
            SELECT id, name, elo_2v2, api_tier FROM players
            WHERE career_id = ? AND region = ? AND is_user = 0
            ORDER BY elo_1v1 DESC LIMIT 600
            """,
            (career_id, reg),
        ).fetchall()
        avail = [r for r in reg_players if r["id"] not in used_single_pair]
        for i in range(0, min(320, len(avail) - 1), 2):
            a, b = avail[i], avail[i + 1]
            used_single_pair.add(a["id"])
            used_single_pair.add(b["id"])
            avg_e = round((a["elo_2v2"] + b["elo_2v2"]) / 2)
            duo_tuples.append(
                (
                    career_id, a["id"], b["id"], f"{a['name']} & {b['name']}", reg,
                    rng.randint(54, 82), avg_e, avg_e + rng.randint(0, 25), a["api_tier"],
                    10, 1, rng.randint(8, 55), rng.randint(5, 45), 1, 1,
                )
            )

    if duo_tuples:
        conn.executemany(
            """
            INSERT INTO duos (
                career_id, player1_id, player2_id, team_name, region,
                chemistry, elo_2v2, peak_elo_2v2, api_tier,
                md10_games, md10_completed, wins, losses, is_active, formed_week
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            duo_tuples,
        )

    # User's starting 2v2 Duo starts UNRANKED in real MD10 (0/10 starting at 1500 ELO!)
    peer = conn.execute(
        """
        SELECT id, name, elo_2v2 FROM players
        WHERE career_id = ? AND is_user = 0 AND region = ?
        ORDER BY ABS(elo_1v1 - ?) ASC LIMIT 1
        """,
        (career_id, region, start_elo),
    ).fetchone()
    if peer:
        conn.execute(
            """
            INSERT INTO duos (
                career_id, player1_id, player2_id, team_name, region,
                chemistry, elo_2v2, peak_elo_2v2, api_tier,
                md10_games, md10_completed, wins, losses, is_camp_duo, is_active, formed_week
            ) VALUES (?, ?, ?, ?, ?, 55, 1500, 0, NULL, 0, 0, 0, 0, 1, 1, 1)
            """,
            (
                career_id, user_player_id, peer["id"],
                f"{player_name.strip()} & {peer['name']}", region,
            ),
        )

    # Backfill every player's Individual 2v2 ELO, realistic 3v3 ELO (scarce >2350!), realistic age & LAN factor!
    conn.execute(
        """
        UPDATE players
        SET elo_2v2_individual = CASE WHEN elo_2v2 > 0 AND elo_2v2 != 1700 THEN elo_2v2 ELSE MAX(1150, MIN(3100, elo_1v1 - 25)) END,
            peak_elo_2v2_individual = CASE WHEN peak_elo_2v2 > 0 AND peak_elo_2v2 != 1700 THEN peak_elo_2v2 ELSE MAX(1150, MIN(3100, peak_elo_1v1 - 25)) END,
            peak_overall = CASE
                WHEN is_retired_legend = 1 THEN MAX(COALESCE(peak_overall, 0), overall, potential, 95)
                ELSE MAX(COALESCE(peak_overall, 0), overall)
            END,
            is_retired = CASE WHEN is_retired_legend = 1 THEN 1 ELSE COALESCE(is_retired, 0) END,
            elo_3v3 = CASE
                WHEN is_user = 1 THEN 1500
                ELSE MAX(1150, MIN(2360, CAST(ROUND(1040 + overall * 13.4) AS INTEGER)))
            END,
            peak_elo_3v3 = CASE
                WHEN is_user = 1 THEN 0
                ELSE MAX(1150, MIN(2385, CAST(ROUND(1060 + overall * 13.5) AS INTEGER)))
            END,
            main_legend_xp = CASE
                WHEN is_user = 1 OR main_legend_level <= 1 THEN 0
                WHEN main_legend_xp > 0 THEN main_legend_xp
                ELSE CAST(ROUND(140.0 * POWER(main_legend_level - 1, 1.62)) AS INTEGER) + (ABS(id * 37) % 120)
            END,
            age = CASE
                WHEN is_user = 1 THEN 17
                WHEN is_retired_legend = 1 THEN 27 + (ABS(id * 13) % 6)
                WHEN (bcx_titles_1v1 + bcx_titles_2v2 + midseason_titles_1v1 + midseason_titles_2v2) > 0 THEN 21 + (ABS(id * 17) % 6)
                WHEN overall >= 88 THEN 18 + (ABS(id * 19) % 8)
                ELSE 16 + (ABS(id * 23) % 10)
            END,
            lan_factor = CASE
                WHEN is_user = 1 THEN 76
                WHEN (bcx_titles_1v1 + bcx_titles_2v2) > 0 THEN MIN(99, 89 + (ABS(id * 11) % 9))
                WHEN (midseason_titles_1v1 + midseason_titles_2v2) > 0 THEN MIN(96, 84 + (ABS(id * 13) % 9))
                WHEN is_retired_legend = 1 THEN 84 + (ABS(id * 7) % 10)
                ELSE MAX(54, MIN(92, 60 + ((overall - 60) / 2) + (ABS(id * 29) % 21) - 8))
            END
        WHERE career_id = ?
        """,
        (career_id,),
    )

    # 5. Seed Sponsors & Upgrades
    conn.executemany(
        "INSERT INTO sponsors (career_id, name, category, tier, weekly_payout, podium_bonus, min_fanbase) VALUES (?, ?, ?, ?, ?, ?, ?)",
        [(career_id, sp["name"], sp["category"], sp["tier"], sp["weekly_payout"], sp["podium_bonus"], sp["min_fanbase"]) for sp in SPONSOR_CATALOG],
    )
    conn.executemany(
        "INSERT INTO upgrades (career_id, code, name, category, description, cost, effect_type, effect_value) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        [(career_id, u["code"], u["name"], u["category"], u["description"], u["cost"], u["effect_type"], u["effect_value"]) for u in UPGRADE_CATALOG],
    )

    # 6. Seed realistic historical pro earnings, initial Power Ranking (PR), Official Titles, NPC 3v3 Trios, Secret Characters & Hall of Fame!
    from app.engine.longevity import seed_initial_hall_of_fame
    from app.engine.profiles import seed_historical_official_titles
    from app.engine.relationships import ensure_zattana_in_career
    from app.engine.trios import seed_npc_trios_for_career
    from app.engine.world_sim import recalculate_world_pr, seed_initial_pro_earnings

    ensure_zattana_in_career(conn, career_id)
    seed_initial_pro_earnings(conn, career_id, rng=rng)
    seed_npc_trios_for_career(conn, career_id, rng=rng)
    recalculate_world_pr(conn, career_id)
    seed_historical_official_titles(conn, career_id)
    seed_initial_hall_of_fame(conn, career_id)

    total_seeded = len(player_tuples) + 1
    conn.execute(
        """
        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
        VALUES (?, 1, 1, '2026-01-05', 'tournament', ?, ?, '{}', 'unread', ?)
        """,
        (
            career_id,
            f"Bem-vindo ao Pro Brawlhalla Career ({region})!",
            (
                f"{player_name}, sua carreira começou em 05 de Janeiro de 2026 com {total_seeded:,} jogadores reais e {len(duo_tuples):,} duplas 2v2! "
                f"Acompanhe o Calendário Oficial Diário (365 dias/ano) com datas reais da Temporada 2026: "
                f"Sábrawldo, Brawltalha, FROSTBYTE, Galaxy Cup, Moose Wars, Torneios de ORG, Eternal Sports (Brawlball, Triples, Kung Foot, Crews), "
                f"os 4 Seasonals (Winter, Spring, Summer, Autumn), Midseason LAN e o BCX Mundial!"
            ),
            now,
        ),
    )

    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, 1, 1, '2026-01-05', ?, ?, 'CIRCUIT', ?)
        """,
        (
            career_id,
            f"Temporada 2026 aberta — {player_name} estreia no servidor {region}",
            f"Calendário diário oficial com {total_seeded:,} jogadores, Power Rankings 2026 calibrados e circuito completo até o BCX em Novembro!",
            now,
        ),
    )

    return career_id
