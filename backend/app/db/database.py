from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path
import sqlite3
from typing import Iterator, Optional

from app.config import BUNDLE_DIR, DB_PATH, IS_FROZEN
from app.data.legends import get_legend_info
from app.data.pr_2026 import (
    SECRET_PRODIGY_BH_ID,
    SECRET_PRODIGY_MAIN_LEGEND,
    SECRET_PRODIGY_POTENTIAL,
    SECRET_PRODIGY_SECONDARY_LEGEND,
)
from app.data.real_players import UPGRADE_CATALOG

SCHEMA_PATH = (BUNDLE_DIR / "app" / "db" / "schema.sql") if IS_FROZEN else (Path(__file__).resolve().parent / "schema.sql")

MIGRATIONS = [
    ("careers", "bootcamp_region", "ALTER TABLE careers ADD COLUMN bootcamp_region TEXT DEFAULT NULL"),
    ("careers", "bootcamp_weeks_remaining", "ALTER TABLE careers ADD COLUMN bootcamp_weeks_remaining INTEGER NOT NULL DEFAULT 0"),
    ("careers", "career_date", "ALTER TABLE careers ADD COLUMN career_date TEXT NOT NULL DEFAULT ''"),
    ("tournaments", "event_date", "ALTER TABLE tournaments ADD COLUMN event_date TEXT DEFAULT NULL"),
    ("inbox_messages", "event_date", "ALTER TABLE inbox_messages ADD COLUMN event_date TEXT DEFAULT NULL"),
    ("news_feed", "event_date", "ALTER TABLE news_feed ADD COLUMN event_date TEXT DEFAULT NULL"),
    ("elo_history", "event_date", "ALTER TABLE elo_history ADD COLUMN event_date TEXT DEFAULT NULL"),
    ("trophies", "event_date", "ALTER TABLE trophies ADD COLUMN event_date TEXT DEFAULT NULL"),
    ("org_finance_logs", "event_date", "ALTER TABLE org_finance_logs ADD COLUMN event_date TEXT DEFAULT NULL"),
    ("organizations", "tag", "ALTER TABLE organizations ADD COLUMN tag TEXT DEFAULT NULL"),
    ("organizations", "is_user_owned", "ALTER TABLE organizations ADD COLUMN is_user_owned INTEGER NOT NULL DEFAULT 0"),
    ("organizations", "facility_level", "ALTER TABLE organizations ADD COLUMN facility_level INTEGER NOT NULL DEFAULT 1"),
    ("organizations", "coaching_level", "ALTER TABLE organizations ADD COLUMN coaching_level INTEGER NOT NULL DEFAULT 1"),
    ("organizations", "marketing_level", "ALTER TABLE organizations ADD COLUMN marketing_level INTEGER NOT NULL DEFAULT 1"),
    ("organizations", "scouting_level", "ALTER TABLE organizations ADD COLUMN scouting_level INTEGER NOT NULL DEFAULT 1"),
    ("organizations", "tax_rate_pct", "ALTER TABLE organizations ADD COLUMN tax_rate_pct INTEGER NOT NULL DEFAULT 18"),
    ("players", "brawlhalla_id", "ALTER TABLE players ADD COLUMN brawlhalla_id INTEGER"),
    ("players", "peak_elo_1v1", "ALTER TABLE players ADD COLUMN peak_elo_1v1 INTEGER NOT NULL DEFAULT 1700"),
    ("players", "peak_elo_2v2", "ALTER TABLE players ADD COLUMN peak_elo_2v2 INTEGER NOT NULL DEFAULT 1700"),
    ("players", "api_tier", "ALTER TABLE players ADD COLUMN api_tier TEXT DEFAULT NULL"),
    ("players", "stats_enriched", "ALTER TABLE players ADD COLUMN stats_enriched INTEGER NOT NULL DEFAULT 0"),
    ("players", "bootcamp_region", "ALTER TABLE players ADD COLUMN bootcamp_region TEXT DEFAULT NULL"),
    ("players", "bootcamp_weeks_remaining", "ALTER TABLE players ADD COLUMN bootcamp_weeks_remaining INTEGER NOT NULL DEFAULT 0"),
    ("players", "xp_neutral", "ALTER TABLE players ADD COLUMN xp_neutral REAL NOT NULL DEFAULT 0.0"),
    ("players", "xp_punish", "ALTER TABLE players ADD COLUMN xp_punish REAL NOT NULL DEFAULT 0.0"),
    ("players", "xp_edgeguard", "ALTER TABLE players ADD COLUMN xp_edgeguard REAL NOT NULL DEFAULT 0.0"),
    ("players", "xp_mental", "ALTER TABLE players ADD COLUMN xp_mental REAL NOT NULL DEFAULT 0.0"),
    ("players", "xp_teamplay", "ALTER TABLE players ADD COLUMN xp_teamplay REAL NOT NULL DEFAULT 0.0"),
    ("players", "pr_score_1v1", "ALTER TABLE players ADD COLUMN pr_score_1v1 REAL NOT NULL DEFAULT 0.0"),
    ("players", "pr_score_2v2", "ALTER TABLE players ADD COLUMN pr_score_2v2 REAL NOT NULL DEFAULT 0.0"),
    ("players", "pr_recent_1v1", "ALTER TABLE players ADD COLUMN pr_recent_1v1 REAL NOT NULL DEFAULT 0.0"),
    ("players", "pr_recent_2v2", "ALTER TABLE players ADD COLUMN pr_recent_2v2 REAL NOT NULL DEFAULT 0.0"),
    ("duos", "region", "ALTER TABLE duos ADD COLUMN region TEXT NOT NULL DEFAULT 'BRZ'"),
    ("duos", "p1_legend_2v2", "ALTER TABLE duos ADD COLUMN p1_legend_2v2 TEXT DEFAULT NULL"),
    ("duos", "p2_legend_2v2", "ALTER TABLE duos ADD COLUMN p2_legend_2v2 TEXT DEFAULT NULL"),
    ("duos", "peak_elo_2v2", "ALTER TABLE duos ADD COLUMN peak_elo_2v2 INTEGER NOT NULL DEFAULT 1700"),
    ("duos", "api_tier", "ALTER TABLE duos ADD COLUMN api_tier TEXT DEFAULT NULL"),
    ("duos", "md10_games", "ALTER TABLE duos ADD COLUMN md10_games INTEGER NOT NULL DEFAULT 10"),
    ("duos", "md10_completed", "ALTER TABLE duos ADD COLUMN md10_completed INTEGER NOT NULL DEFAULT 1"),
    ("duos", "pr_score", "ALTER TABLE duos ADD COLUMN pr_score REAL NOT NULL DEFAULT 0.0"),
    ("duos", "pr_recent", "ALTER TABLE duos ADD COLUMN pr_recent REAL NOT NULL DEFAULT 0.0"),
    ("tournaments", "banner_image", "ALTER TABLE tournaments ADD COLUMN banner_image TEXT DEFAULT '/assets/camps/brawltalha2.jpg'"),
    ("tournaments", "bracket_size", "ALTER TABLE tournaments ADD COLUMN bracket_size INTEGER NOT NULL DEFAULT 128"),
    ("tournaments", "game_mode_variant", "ALTER TABLE tournaments ADD COLUMN game_mode_variant TEXT NOT NULL DEFAULT 'standard'"),
    ("tournaments", "edition_number", "ALTER TABLE tournaments ADD COLUMN edition_number INTEGER NOT NULL DEFAULT 1"),
    ("tournaments", "series_key", "ALTER TABLE tournaments ADD COLUMN series_key TEXT DEFAULT NULL"),
    ("series", "map_strike_json", "ALTER TABLE series ADD COLUMN map_strike_json TEXT DEFAULT NULL"),
    ("series", "rematch_status", "ALTER TABLE series ADD COLUMN rematch_status TEXT NOT NULL DEFAULT 'none'"),
    ("series", "rematch_series_id", "ALTER TABLE series ADD COLUMN rematch_series_id INTEGER DEFAULT NULL"),
    ("series", "is_rematch", "ALTER TABLE series ADD COLUMN is_rematch INTEGER NOT NULL DEFAULT 0"),
    ("org_finance_logs", "merch_revenue", "ALTER TABLE org_finance_logs ADD COLUMN merch_revenue REAL NOT NULL DEFAULT 0.0"),
    ("careers", "meta_overrides_json", "ALTER TABLE careers ADD COLUMN meta_overrides_json TEXT DEFAULT NULL"),
    ("careers", "meta_patch_label", "ALTER TABLE careers ADD COLUMN meta_patch_label TEXT NOT NULL DEFAULT 'Meta Oficial 2026 (Brawlchemist)'"),
    ("careers", "last_meta_patch_date", "ALTER TABLE careers ADD COLUMN last_meta_patch_date TEXT DEFAULT NULL"),
    ("players", "account_level", "ALTER TABLE players ADD COLUMN account_level INTEGER NOT NULL DEFAULT 35"),
    ("players", "main_legend_level", "ALTER TABLE players ADD COLUMN main_legend_level INTEGER NOT NULL DEFAULT 15"),
    ("players", "secondary_legend_level", "ALTER TABLE players ADD COLUMN secondary_legend_level INTEGER NOT NULL DEFAULT 10"),
    ("players", "bcx_titles_1v1", "ALTER TABLE players ADD COLUMN bcx_titles_1v1 INTEGER NOT NULL DEFAULT 0"),
    ("players", "bcx_titles_2v2", "ALTER TABLE players ADD COLUMN bcx_titles_2v2 INTEGER NOT NULL DEFAULT 0"),
    ("players", "midseason_titles_1v1", "ALTER TABLE players ADD COLUMN midseason_titles_1v1 INTEGER NOT NULL DEFAULT 0"),
    ("players", "midseason_titles_2v2", "ALTER TABLE players ADD COLUMN midseason_titles_2v2 INTEGER NOT NULL DEFAULT 0"),
    ("duos", "trial_status", "ALTER TABLE duos ADD COLUMN trial_status TEXT NOT NULL DEFAULT 'none'"),
    ("contracts", "org_revenue_generated", "ALTER TABLE contracts ADD COLUMN org_revenue_generated REAL NOT NULL DEFAULT 0.0"),
    ("contracts", "org_cost_paid", "ALTER TABLE contracts ADD COLUMN org_cost_paid REAL NOT NULL DEFAULT 0.0"),
    ("contracts", "camp_auto_enroll", "ALTER TABLE contracts ADD COLUMN camp_auto_enroll INTEGER NOT NULL DEFAULT 1"),
    ("contracts", "renewal_alert_sent", "ALTER TABLE contracts ADD COLUMN renewal_alert_sent INTEGER NOT NULL DEFAULT 0"),
    ("contracts", "potential_growth_org", "ALTER TABLE contracts ADD COLUMN potential_growth_org INTEGER NOT NULL DEFAULT 0"),
    ("careers", "ranked_split", "ALTER TABLE careers ADD COLUMN ranked_split INTEGER NOT NULL DEFAULT 1"),
    ("careers", "last_ranked_reset_key", "ALTER TABLE careers ADD COLUMN last_ranked_reset_key TEXT DEFAULT NULL"),
    ("careers", "md10_1v1_games", "ALTER TABLE careers ADD COLUMN md10_1v1_games INTEGER NOT NULL DEFAULT 10"),
    ("careers", "md10_1v1_completed", "ALTER TABLE careers ADD COLUMN md10_1v1_completed INTEGER NOT NULL DEFAULT 1"),
    ("players", "elo_2v2_individual", "ALTER TABLE players ADD COLUMN elo_2v2_individual INTEGER NOT NULL DEFAULT 1500"),
    ("players", "peak_elo_2v2_individual", "ALTER TABLE players ADD COLUMN peak_elo_2v2_individual INTEGER NOT NULL DEFAULT 1500"),
    ("players", "equipped_title", "ALTER TABLE players ADD COLUMN equipped_title TEXT DEFAULT NULL"),
    ("duos", "is_camp_duo", "ALTER TABLE duos ADD COLUMN is_camp_duo INTEGER NOT NULL DEFAULT 1"),
    ("series", "post_match_2v2_ind_json", "ALTER TABLE series ADD COLUMN post_match_2v2_ind_json TEXT DEFAULT NULL"),
    ("games", "player_stats_json", "ALTER TABLE games ADD COLUMN player_stats_json TEXT DEFAULT NULL"),
    ("players", "elo_3v3", "ALTER TABLE players ADD COLUMN elo_3v3 INTEGER NOT NULL DEFAULT 1500"),
    ("players", "peak_elo_3v3", "ALTER TABLE players ADD COLUMN peak_elo_3v3 INTEGER NOT NULL DEFAULT 1500"),
    ("players", "wins_3v3", "ALTER TABLE players ADD COLUMN wins_3v3 INTEGER NOT NULL DEFAULT 0"),
    ("players", "losses_3v3", "ALTER TABLE players ADD COLUMN losses_3v3 INTEGER NOT NULL DEFAULT 0"),
    ("players", "titles_3v3", "ALTER TABLE players ADD COLUMN titles_3v3 INTEGER NOT NULL DEFAULT 0"),
    ("players", "circuit_points_3v3", "ALTER TABLE players ADD COLUMN circuit_points_3v3 INTEGER NOT NULL DEFAULT 0"),
    ("players", "pr_score_3v3", "ALTER TABLE players ADD COLUMN pr_score_3v3 REAL NOT NULL DEFAULT 0.0"),
    ("players", "main_legend_xp", "ALTER TABLE players ADD COLUMN main_legend_xp INTEGER NOT NULL DEFAULT 0"),
    ("tournament_entries", "trio_id", "ALTER TABLE tournament_entries ADD COLUMN trio_id INTEGER DEFAULT NULL"),
    ("series", "p1_c_id", "ALTER TABLE series ADD COLUMN p1_c_id INTEGER DEFAULT NULL"),
    ("series", "p2_c_id", "ALTER TABLE series ADD COLUMN p2_c_id INTEGER DEFAULT NULL"),
    ("games", "p1_c_legend", "ALTER TABLE games ADD COLUMN p1_c_legend TEXT DEFAULT NULL"),
    ("games", "p2_c_legend", "ALTER TABLE games ADD COLUMN p2_c_legend TEXT DEFAULT NULL"),
    ("trios", "pr_recent", "ALTER TABLE trios ADD COLUMN pr_recent REAL NOT NULL DEFAULT 0.0"),
    ("players", "equipped_skin_id", "ALTER TABLE players ADD COLUMN equipped_skin_id TEXT DEFAULT NULL"),
    ("character_relationships", "first_met_date", "ALTER TABLE character_relationships ADD COLUMN first_met_date TEXT DEFAULT NULL"),
    ("character_relationships", "last_gift_date", "ALTER TABLE character_relationships ADD COLUMN last_gift_date TEXT DEFAULT NULL"),
    ("character_relationships", "last_proactive_date", "ALTER TABLE character_relationships ADD COLUMN last_proactive_date TEXT DEFAULT NULL"),
    ("character_relationships", "duo_games_progress", "ALTER TABLE character_relationships ADD COLUMN duo_games_progress INTEGER NOT NULL DEFAULT 0"),
    ("character_relationships", "base_overall", "ALTER TABLE character_relationships ADD COLUMN base_overall INTEGER NOT NULL DEFAULT 76"),
    ("character_relationships", "base_potential", "ALTER TABLE character_relationships ADD COLUMN base_potential INTEGER NOT NULL DEFAULT 79"),
    ("character_chat_messages", "is_read", "ALTER TABLE character_chat_messages ADD COLUMN is_read INTEGER NOT NULL DEFAULT 1"),
]


def _run_migrations(conn: sqlite3.Connection) -> None:
    added_cols: set[tuple[str, str]] = set()
    for table, col, sql in MIGRATIONS:
        cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
        if col not in cols:
            conn.execute(sql)
            added_cols.add((table, col))

    conn.execute("CREATE INDEX IF NOT EXISTS idx_players_career_bhid ON players(career_id, brawlhalla_id);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_players_career_pr1 ON players(career_id, pr_score_1v1 DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_players_career_earnings ON players(career_id, earnings DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_duos_career_elo ON duos(career_id, is_active, elo_2v2 DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_duos_career_pr ON duos(career_id, is_active, pr_score DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_duos_career_region ON duos(career_id, is_active, region, elo_2v2 DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_players_bootcamp ON players(career_id, bootcamp_region, bootcamp_weeks_remaining);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tournaments_series_key ON tournaments(career_id, series_key);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_tournaments_career_date ON tournaments(career_id, event_date);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_players_legend_xp ON players(career_id, main_legend, main_legend_xp DESC);")

    # Self-healing #1: fix duos.region for NPC duos created before the region column existed
    conn.execute(
        """
        UPDATE duos
        SET region = (SELECT p.region FROM players p WHERE p.id = duos.player1_id)
        WHERE player1_id IS NOT NULL
          AND (SELECT p.is_user FROM players p WHERE p.id = duos.player1_id) = 0
          AND (SELECT p.is_user FROM players p WHERE p.id = duos.player2_id) = 0
          AND region != (SELECT p.region FROM players p WHERE p.id = duos.player1_id)
        """
    )

    # Self-healing #2: lock ALL "The Originals" legends (is_retired_legend = 1) back to The Originals org
    conn.execute(
        """
        UPDATE players
        SET organization_id = (
            SELECT o.id FROM organizations o
            WHERE o.career_id = players.career_id AND o.is_originals = 1
            LIMIT 1
        )
        WHERE is_retired_legend = 1
          AND (
            organization_id IS NULL
            OR organization_id != COALESCE(
                (SELECT o.id FROM organizations o WHERE o.career_id = players.career_id AND o.is_originals = 1 LIMIT 1),
                -1
            )
          )
        """
    )

    # Self-healing #3: apply hidden prodigy potential=91 & real legends to player 101304040 on existing saves
    sec_info = get_legend_info(SECRET_PRODIGY_MAIN_LEGEND)
    conn.execute(
        """
        UPDATE players
        SET potential = MAX(potential, ?),
            main_legend = ?,
            secondary_legend = ?,
            weapon1 = ?,
            weapon2 = ?,
            stats_enriched = 1
        WHERE brawlhalla_id = ?
        """,
        (
            SECRET_PRODIGY_POTENTIAL,
            SECRET_PRODIGY_MAIN_LEGEND,
            SECRET_PRODIGY_SECONDARY_LEGEND,
            sec_info.weapon1,
            sec_info.weapon2,
            SECRET_PRODIGY_BH_ID,
        ),
    )

    # Self-healing #4: insert any new UPGRADE_CATALOG items into existing careers seamlessly
    career_ids = [r[0] for r in conn.execute("SELECT id FROM careers").fetchall()]
    if career_ids:
        rows_to_insert = [
            (cid, u["code"], u["name"], u["category"], u["description"], u["cost"], u["effect_type"], u["effect_value"])
            for cid in career_ids
            for u in UPGRADE_CATALOG
        ]
        conn.executemany(
            """
            INSERT OR IGNORE INTO upgrades (career_id, code, name, category, description, cost, effect_type, effect_value)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows_to_insert,
        )

    # Self-healing #5 & #6 (v7/v8): upgrade to full 52-week / 365-day Daily Calendar,
    # rebalance legacy ORG salaries/taxes, backfill current_date & event_date, PR scores & pro earnings!
    conn.execute("UPDATE careers SET max_weeks = 52 WHERE max_weeks < 52")
    conn.execute("UPDATE organizations SET tax_rate_pct = 12 WHERE is_user_owned = 1 AND tax_rate_pct > 12")

    def _legacy_sw_to_iso(season_val: int, week_val: int) -> str:
        yr = 2025 + max(1, int(season_val or 1))
        jan1 = date(yr, 1, 1)
        first_monday = jan1 + timedelta(days=(7 - jan1.weekday()) % 7)
        target_d = first_monday + timedelta(days=max(0, int(week_val or 1) - 1) * 7)
        return min(date(yr, 12, 31), target_d).isoformat()

    legacy_careers = conn.execute(
        "SELECT id, season, week, career_date FROM careers WHERE career_date IS NULL OR career_date = ''"
    ).fetchall()
    for lc in legacy_careers:
        lc_id, lc_s, lc_w = lc[0], lc[1], lc[2]
        iso = _legacy_sw_to_iso(lc_s, lc_w)
        conn.execute("UPDATE careers SET career_date = ? WHERE id = ?", (iso, lc_id))

    for tbl in ("tournaments", "inbox_messages", "news_feed", "elo_history", "trophies", "org_finance_logs"):
        missing = conn.execute(
            f"SELECT id, season, week FROM {tbl} WHERE event_date IS NULL"
        ).fetchall()
        if missing:
            conn.executemany(
                f"UPDATE {tbl} SET event_date = ? WHERE id = ?",
                [(_legacy_sw_to_iso(r[1], r[2]), r[0]) for r in missing],
            )
    if career_ids:
        from app.engine.org_manager import estimate_player_contract_terms
        from app.engine.world_sim import recalculate_world_pr, seed_initial_pro_earnings

        # Rebalance legacy bloated salaries on active contracts in user-owned ORGs
        old_contracts = conn.execute(
            """
            SELECT ct.id, ct.weekly_salary, p.overall, p.potential
            FROM contracts ct
            JOIN organizations o ON o.id = ct.organization_id
            JOIN players p ON p.id = ct.player_id
            WHERE o.is_user_owned = 1 AND ct.status = 'active' AND p.is_user = 0
            """
        ).fetchall()
        for oc in old_contracts:
            oc_id, oc_sal, oc_ovr, oc_pot = oc[0], oc[1], oc[2], oc[3]
            fair = estimate_player_contract_terms(int(oc_ovr), int(oc_pot))["weekly_salary"]
            if float(oc_sal) > fair * 1.15:
                conn.execute("UPDATE contracts SET weekly_salary = ? WHERE id = ?", (fair, oc_id))

        for cid in career_ids:
            max_pr = conn.execute(
                "SELECT COALESCE(MAX(pr_score_1v1), 0) FROM players WHERE career_id = ?", (cid,)
            ).fetchone()[0]
            max_npc_earn = conn.execute(
                "SELECT COALESCE(MAX(earnings), 0) FROM players WHERE career_id = ? AND is_user = 0", (cid,)
            ).fetchone()[0]
            if max_npc_earn <= 0:
                seed_initial_pro_earnings(conn, cid)
            if max_pr <= 0:
                recalculate_world_pr(conn, cid)

            # Self-healing #7 (v9): Eliminate cross-server/alt-nick clones, demote impersonators,
            # apply real Account/Legend Levels (Lv.100 Golden Names!) and historical BCX/Midseason Champion Icons!
            has_dupes = conn.execute(
                """
                SELECT 1 FROM players
                WHERE career_id = ? AND brawlhalla_id IS NOT NULL
                GROUP BY brawlhalla_id HAVING COUNT(*) > 1 LIMIT 1
                """,
                (cid,),
            ).fetchone()
            max_major = conn.execute(
                "SELECT COALESCE(MAX(bcx_titles_1v1 + bcx_titles_2v2), 0) FROM players WHERE career_id = ?",
                (cid,),
            ).fetchone()[0]
            has_impersonator = conn.execute(
                """
                SELECT 1 FROM players
                WHERE career_id = ? AND is_user = 0 AND elo_1v1 < 2000 AND overall >= 88
                LIMIT 1
                """,
                (cid,),
            ).fetchone()
            # v10 check: refresh if 'i think' smurf still exists OR yüz doesn't have his 2026 recent main Ember yet!
            has_v10_stale = conn.execute(
                """
                SELECT 1 FROM players
                WHERE career_id = ? AND is_user = 0 AND (
                    brawlhalla_id = 133116115
                    OR (brawlhalla_id = 5989758 AND main_legend != 'Ember')
                )
                LIMIT 1
                """,
                (cid,),
            ).fetchone()
            if has_dupes or max_major == 0 or has_impersonator or has_v10_stale:
                from app.data.pro_enrichment import clean_existing_career_duplicates_and_enrich
                clean_existing_career_duplicates_and_enrich(conn, cid)

            # Self-healing #8 (v11): Backfill Individual 2v2 ELO from real 2v2/1v1 ELO & seed historical Official Titles!
            if ("players", "elo_2v2_individual") in added_cols or conn.execute(
                "SELECT COUNT(*) FROM players WHERE career_id = ? AND elo_2v2_individual = 1500 AND elo_1v1 > 1700",
                (cid,),
            ).fetchone()[0] > 50:
                conn.execute(
                    """
                    UPDATE players
                    SET elo_2v2_individual = CASE
                            WHEN elo_2v2 > 0 AND elo_2v2 != 1700 THEN elo_2v2
                            ELSE MAX(1150, MIN(3100, elo_1v1 - 25))
                        END,
                        peak_elo_2v2_individual = MAX(
                            peak_elo_2v2_individual,
                            CASE
                                WHEN peak_elo_2v2 > 0 AND peak_elo_2v2 != 1700 THEN peak_elo_2v2
                                ELSE MAX(1150, MIN(3100, peak_elo_1v1 - 25))
                            END
                        )
                    WHERE career_id = ?
                    """,
                    (cid,),
                )

            has_titles = conn.execute(
                "SELECT 1 FROM player_titles WHERE career_id = ? LIMIT 1", (cid,)
            ).fetchone()
            from app.engine.profiles import (
                backfill_user_official_titles_from_trophies,
                seed_historical_official_titles,
            )
            if not has_titles:
                seed_historical_official_titles(conn, cid)
            else:
                backfill_user_official_titles_from_trophies(conn, cid)

            # Self-healing #9: Custom override for player 86845023 -> Kitsune>"< (Potential 84)
            from app.data.pr_2026 import KITSUNE_BH_ID, KITSUNE_NAME, KITSUNE_POTENTIAL
            conn.execute(
                """
                UPDATE players
                SET name = ?, potential = MAX(potential, ?)
                WHERE career_id = ? AND brawlhalla_id = ? AND (name != ? OR potential < ?)
                """,
                (KITSUNE_NAME, KITSUNE_POTENTIAL, cid, KITSUNE_BH_ID, KITSUNE_NAME, KITSUNE_POTENTIAL),
            )
            conn.execute(
                """
                UPDATE duos
                SET team_name = REPLACE(team_name, 'Upekkha>"<', ?)
                WHERE career_id = ? AND team_name LIKE '%Upekkha>"<%'
                """,
                (KITSUNE_NAME, cid),
            )

            # Self-healing #10 (v12): Backfill main_legend_xp, elo_3v3, and NPC 3v3 Trios on existing saves!
            if ("players", "main_legend_xp") in added_cols or conn.execute(
                "SELECT COUNT(*) FROM players WHERE career_id = ? AND main_legend_xp = 0 AND main_legend_level > 1",
                (cid,),
            ).fetchone()[0] > 50:
                conn.execute(
                    """
                    UPDATE players
                    SET main_legend_xp = CASE
                        WHEN main_legend_level <= 1 THEN 0
                        ELSE CAST(ROUND(140.0 * POWER(main_legend_level - 1, 1.62)) AS INTEGER) + (ABS(id * 37) % 120)
                    END
                    WHERE career_id = ? AND main_legend_xp = 0 AND main_legend_level > 1
                    """,
                    (cid,),
                )
            if ("players", "elo_3v3") in added_cols or conn.execute(
                "SELECT COUNT(*) FROM players WHERE career_id = ? AND elo_3v3 = 1500 AND elo_1v1 > 1800",
                (cid,),
            ).fetchone()[0] > 50:
                conn.execute(
                    """
                    UPDATE players
                    SET elo_3v3 = MAX(1150, MIN(3050, CAST(ROUND((elo_1v1 + elo_2v2) / 2.0) AS INTEGER))),
                        peak_elo_3v3 = MAX(1150, MIN(3050, CAST(ROUND((peak_elo_1v1 + peak_elo_2v2) / 2.0) AS INTEGER)))
                    WHERE career_id = ? AND is_user = 0
                    """,
                    (cid,),
                )
            has_trios = conn.execute("SELECT 1 FROM trios WHERE career_id = ? LIMIT 1", (cid,)).fetchone()
            if not has_trios:
                from app.engine.trios import seed_npc_trios_for_career
                seed_npc_trios_for_career(conn, cid)

            # Self-healing #11 (v13): Normalize legacy Top 4/Top 8/Semifinalist titles -> Finalist & seed secret character Zattana!
            from app.engine.profiles import normalize_legacy_official_titles
            from app.engine.relationships import ensure_zattana_in_career
            normalize_legacy_official_titles(conn, cid)
            ensure_zattana_in_career(conn, cid)

            # Self-healing #12 (v0.16.1):
            #   a) Repair any corrupted friend_2v2_invite payload_json (from nicknames containing double quotes like `4nto ama Kit>"<`)
            #      and expire past-date unanswered friend_2v2_invite messages so stuck invites clear cleanly!
            #   b) Resync user's players.main_legend_xp & main_legend_level from player_legend_xp to eliminate stale Lv.100 XP carryover!
            import json as _json
            import re as _re

            c_meta = conn.execute(
                "SELECT career_date, user_player_id FROM careers WHERE id = ?", (cid,)
            ).fetchone()
            c_date = (c_meta["career_date"] if c_meta else None) or "2026-01-05"
            c_uid = int(c_meta["user_player_id"]) if c_meta else 0

            bad_msgs = conn.execute(
                "SELECT id, category, payload_json, event_date, status FROM inbox_messages WHERE career_id = ? AND category = 'friend_2v2_invite'",
                (cid,),
            ).fetchall()
            for bm in bad_msgs:
                raw_p = str(bm["payload_json"] or "")
                try:
                    _json.loads(raw_p or "{}")
                except Exception:
                    m_id = _re.search(r'"friend_player_id"\s*:\s*(\d+)', raw_p)
                    if m_id:
                        f_pid = int(m_id.group(1))
                        fn_row = conn.execute("SELECT name FROM players WHERE id = ?", (f_pid,)).fetchone()
                        f_name = str(fn_row["name"]) if fn_row else "Amigo"
                        fixed_json = _json.dumps({"friend_player_id": f_pid, "friend_name": f_name}, ensure_ascii=False)
                        conn.execute("UPDATE inbox_messages SET payload_json = ? WHERE id = ?", (fixed_json, bm["id"]))
                    else:
                        conn.execute(
                            "UPDATE inbox_messages SET payload_json = '{}', status = 'expired' WHERE id = ?",
                            (bm["id"],),
                        )
            conn.execute(
                """
                UPDATE inbox_messages
                SET status = 'expired'
                WHERE career_id = ? AND category = 'friend_2v2_invite'
                  AND status IN ('unread', 'read')
                  AND COALESCE(event_date, '') < ?
                """,
                (cid, c_date),
            )

            if c_uid > 0:
                has_u_xp = conn.execute(
                    "SELECT 1 FROM player_legend_xp WHERE player_id = ? LIMIT 1", (c_uid,)
                ).fetchone()
                if has_u_xp:
                    u_leg_row = conn.execute("SELECT main_legend FROM players WHERE id = ?", (c_uid,)).fetchone()
                    if u_leg_row:
                        from app.data.legends import normalize_legend
                        u_ml = normalize_legend(u_leg_row["main_legend"])
                        u_xp_row = conn.execute(
                            "SELECT level, xp FROM player_legend_xp WHERE player_id = ? AND legend_name = ?",
                            (c_uid, u_ml),
                        ).fetchone()
                        sync_lv = max(1, int(u_xp_row["level"])) if u_xp_row else 1
                        sync_xp = max(0, int(u_xp_row["xp"])) if u_xp_row else 0
                        conn.execute(
                            "UPDATE players SET main_legend_level = ?, main_legend_xp = ? WHERE id = ?",
                            (sync_lv, sync_xp, c_uid),
                        )


def init_db(db_path: Optional[Path] = None) -> None:
    target = Path(db_path) if db_path is not None else DB_PATH
    target.parent.mkdir(parents=True, exist_ok=True)
    # Save-safe automatic pre-migration backup on the main DB whenever schema upgrades are pending!
    if db_path is None and target.exists() and target.stat().st_size > 16384:
        try:
            chk = sqlite3.connect(str(target), timeout=10.0)
            p_cols = {r[1] for r in chk.execute("PRAGMA table_info(players)").fetchall()}
            has_char_rel = chk.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='character_relationships'"
            ).fetchone()
            has_player_skins = chk.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='player_skins'"
            ).fetchone()
            chk.close()
            if (
                "elo_2v2_individual" not in p_cols
                or "equipped_title" not in p_cols
                or "equipped_skin_id" not in p_cols
                or "elo_3v3" not in p_cols
                or "main_legend_xp" not in p_cols
                or not has_char_rel
                or not has_player_skins
            ):
                from app.updater import backup_save_database
                from app.version import APP_VERSION
                backup_save_database(reason=f"pre_v{APP_VERSION}")
        except Exception:
            pass
    schema_sql = SCHEMA_PATH.read_text(encoding="utf-8")
    conn = sqlite3.connect(target)
    conn.row_factory = sqlite3.Row
    try:
        conn.executescript(schema_sql)
        _run_migrations(conn)
        conn.commit()
    finally:
        conn.close()


@contextmanager
def get_conn(db_path: Optional[Path] = None) -> Iterator[sqlite3.Connection]:
    target = Path(db_path) if db_path is not None else DB_PATH
    conn = sqlite3.connect(target, timeout=30.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
