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
from app.data.real_players import DEPRECATED_UPGRADE_CODES, UPGRADE_CATALOG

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
    ("careers", "last_meta_split_key", "ALTER TABLE careers ADD COLUMN last_meta_split_key TEXT DEFAULT NULL"),
    ("careers", "last_awards_split_key", "ALTER TABLE careers ADD COLUMN last_awards_split_key TEXT DEFAULT NULL"),
    ("careers", "last_generation_year", "ALTER TABLE careers ADD COLUMN last_generation_year INTEGER DEFAULT NULL"),
    ("careers", "last_shuffle_year", "ALTER TABLE careers ADD COLUMN last_shuffle_year INTEGER DEFAULT NULL"),
    ("players", "top_legends_json", "ALTER TABLE players ADD COLUMN top_legends_json TEXT DEFAULT NULL"),
    ("players", "age", "ALTER TABLE players ADD COLUMN age INTEGER NOT NULL DEFAULT 19"),
    ("players", "is_newgen", "ALTER TABLE players ADD COLUMN is_newgen INTEGER NOT NULL DEFAULT 0"),
    ("players", "spawned_year", "ALTER TABLE players ADD COLUMN spawned_year INTEGER DEFAULT NULL"),
    ("players", "career_phase", "ALTER TABLE players ADD COLUMN career_phase TEXT NOT NULL DEFAULT 'normal'"),
    ("players", "phase_weeks_left", "ALTER TABLE players ADD COLUMN phase_weeks_left INTEGER NOT NULL DEFAULT 0"),
    ("players", "lan_factor", "ALTER TABLE players ADD COLUMN lan_factor INTEGER NOT NULL DEFAULT 75"),
    ("series", "crew_state_json", "ALTER TABLE series ADD COLUMN crew_state_json TEXT DEFAULT NULL"),
    ("tournaments", "bcx_stage", "ALTER TABLE tournaments ADD COLUMN bcx_stage TEXT DEFAULT NULL"),
    ("tournaments", "bcx_unlock_date", "ALTER TABLE tournaments ADD COLUMN bcx_unlock_date TEXT DEFAULT NULL"),
    ("organizations", "academy_level", "ALTER TABLE organizations ADD COLUMN academy_level INTEGER NOT NULL DEFAULT 1"),
    ("organizations", "media_level", "ALTER TABLE organizations ADD COLUMN media_level INTEGER NOT NULL DEFAULT 1"),
    ("organizations", "is_super_org", "ALTER TABLE organizations ADD COLUMN is_super_org INTEGER NOT NULL DEFAULT 0"),
    ("organizations", "is_defunct", "ALTER TABLE organizations ADD COLUMN is_defunct INTEGER NOT NULL DEFAULT 0"),
    ("careers", "last_org_economy_date", "ALTER TABLE careers ADD COLUMN last_org_economy_date TEXT DEFAULT NULL"),
    ("players", "is_retired", "ALTER TABLE players ADD COLUMN is_retired INTEGER NOT NULL DEFAULT 0"),
    ("players", "peak_overall", "ALTER TABLE players ADD COLUMN peak_overall INTEGER NOT NULL DEFAULT 0"),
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
    conn.execute("CREATE INDEX IF NOT EXISTS idx_season_awards_split ON season_awards(career_id, split_key, award_type, rank_num);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_season_awards_player ON season_awards(career_id, player_id, id DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_rivalries_career ON rivalries(career_id, is_official DESC, intensity DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_hall_of_fame_career ON career_hall_of_fame(career_id, year DESC, id DESC);")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_players_newgen ON players(career_id, is_newgen, overall DESC);")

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

    # Self-healing #4: sync personal Shop UPGRADE_CATALOG (clean unpurchased deprecated conflicting items,
    # refresh unpurchased labels/costs, and insert all new personal upgrades while keeping purchased legacy items intact!)
    career_ids = [r[0] for r in conn.execute("SELECT id FROM careers").fetchall()]
    if career_ids:
        if DEPRECATED_UPGRADE_CODES:
            ph = ",".join("?" for _ in DEPRECATED_UPGRADE_CODES)
            conn.execute(
                f"DELETE FROM upgrades WHERE purchased = 0 AND code IN ({ph})",
                DEPRECATED_UPGRADE_CODES,
            )
        for u in UPGRADE_CATALOG:
            conn.execute(
                """
                UPDATE upgrades
                SET name = ?, category = ?, description = ?, cost = ?, effect_type = ?, effect_value = ?
                WHERE code = ? AND purchased = 0
                """,
                (u["name"], u["category"], u["description"], u["cost"], u["effect_type"], u["effect_value"], u["code"]),
            )
            conn.execute(
                """
                UPDATE upgrades
                SET name = ?, category = ?, description = ?
                WHERE code = ? AND purchased = 1
                """,
                (u["name"], u["category"], u["description"], u["code"]),
            )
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

            # Self-healing #7 (v9/v10): Eliminate cross-server/alt-nick clones & deleted smurf ID 133116115.
            # IMPORTANT (v0.17.0): NEVER trigger enrichment just because an 88+ OVR player is <2000 ELO
            # (that happens naturally after every 6-month Ranked Split Reset and previously wiped ORG OVR/POT!).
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
            has_v10_stale = conn.execute(
                """
                SELECT 1 FROM players
                WHERE career_id = ? AND is_user = 0 AND brawlhalla_id = 133116115
                LIMIT 1
                """,
                (cid,),
            ).fetchone()
            if has_dupes or max_major == 0 or has_v10_stale:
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

            # Self-healing #13 (v0.17.0):
            #   a) Restore ORG members' lost Dynamic Potential / OVR if a prior post-reset enrichment wiped them!
            #   b) Backfill validated Top-5 Legend Mastery (`players.top_legends_json`) for existing saves!
            org_grown_rows = conn.execute(
                """
                SELECT ct.player_id, ct.potential_growth_org, p.brawlhalla_id, p.overall, p.potential,
                       p.neutral, p.punish, p.edgeguard, p.mental, p.teamplay
                FROM contracts ct
                JOIN organizations o ON o.id = ct.organization_id
                JOIN players p ON p.id = ct.player_id
                WHERE ct.career_id = ? AND o.is_user_owned = 1 AND ct.status = 'active'
                  AND p.is_user = 0 AND COALESCE(ct.potential_growth_org, 0) > 0
                """,
                (cid,),
            ).fetchall()

            master_by_bhid: dict[int, dict] | None = None
            if org_grown_rows or conn.execute(
                "SELECT 1 FROM players WHERE career_id = ? AND is_user = 0 AND (top_legends_json IS NULL OR top_legends_json = '') LIMIT 1",
                (cid,),
            ).fetchone():
                from app.data.api_sync import load_master_cache
                mc = load_master_cache()
                master_by_bhid = {}
                if mc and mc.get("players"):
                    for mp in mc["players"]:
                        mbh = mp.get("brawlhalla_id")
                        if mbh is not None:
                            master_by_bhid[int(mbh)] = mp

            if org_grown_rows and master_by_bhid is not None:
                for gr in org_grown_rows:
                    growth = int(gr["potential_growth_org"] or 0)
                    bh = int(gr["brawlhalla_id"]) if gr["brawlhalla_id"] is not None else None
                    mp = master_by_bhid.get(bh) if bh is not None else None
                    base_pot = int(mp.get("potential") or gr["potential"]) if mp else int(gr["potential"])
                    base_ovr = int(mp.get("overall") or gr["overall"]) if mp else int(gr["overall"])
                    expected_min_pot = min(99, max(base_pot, int(gr["potential"])) + growth) if int(gr["potential"]) <= base_pot + 1 else int(gr["potential"])
                    if int(gr["potential"]) < expected_min_pot:
                        restored_ovr = min(
                            expected_min_pot,
                            max(int(gr["overall"]), base_ovr + max(1, round(growth * 0.72))),
                        )
                        ovr_lift = max(0, restored_ovr - int(gr["overall"]))
                        conn.execute(
                            """
                            UPDATE players
                            SET potential = MAX(potential, ?),
                                overall = MAX(overall, ?),
                                neutral = MIN(99, MAX(neutral, neutral + ?)),
                                punish = MIN(99, MAX(punish, punish + ?)),
                                edgeguard = MIN(99, MAX(edgeguard, edgeguard + ?)),
                                mental = MIN(99, MAX(mental, mental + ?)),
                                teamplay = MIN(99, MAX(teamplay, teamplay + ?))
                            WHERE id = ?
                            """,
                            (
                                expected_min_pot, restored_ovr,
                                ovr_lift, ovr_lift, ovr_lift, ovr_lift, ovr_lift,
                                gr["player_id"],
                            ),
                        )

            missing_top5 = conn.execute(
                """
                SELECT id, brawlhalla_id, main_legend, main_legend_level, COALESCE(main_legend_xp, 0) AS main_xp,
                       secondary_legend, secondary_legend_level, overall
                FROM players
                WHERE career_id = ? AND is_user = 0 AND (top_legends_json IS NULL OR top_legends_json = '')
                """,
                (cid,),
            ).fetchall()
            if missing_top5:
                from app.data.top_legends import normalize_top_legends_pool
                top5_updates: list[tuple[str, int]] = []
                for mr in missing_top5:
                    bh = int(mr["brawlhalla_id"]) if mr["brawlhalla_id"] is not None else None
                    mp = (master_by_bhid or {}).get(bh) if bh is not None else None
                    raw_pool = mp.get("top_legends") if mp else None
                    pool = normalize_top_legends_pool(
                        raw_pool,
                        mr["main_legend"],
                        int(mr["main_legend_level"] or 15),
                        int(mr["main_xp"] or 0),
                        secondary_legend=mr["secondary_legend"],
                        secondary_level=int(mr["secondary_legend_level"] or 10),
                        overall=int(mr["overall"] or 70),
                        seed_val=bh if bh is not None else int(mr["id"]),
                    )
                    top5_updates.append((_json.dumps(pool, ensure_ascii=False, separators=(",", ":")), mr["id"]))
                if top5_updates:
                    conn.executemany("UPDATE players SET top_legends_json = ? WHERE id = ?", top5_updates)

            # Self-healing #14 (v0.17.0 Fase 2): Calibrate realistic Age & LAN Factor + initial Hall of Fame entry on existing saves!
            if ("players", "lan_factor") in added_cols or conn.execute(
                "SELECT COUNT(*) FROM players WHERE career_id = ? AND is_user = 0 AND age = 19 AND lan_factor = 75",
                (cid,),
            ).fetchone()[0] > 200:
                conn.execute(
                    """
                    UPDATE players
                    SET age = CASE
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
                    (cid,),
                )

            has_hof = conn.execute("SELECT 1 FROM career_hall_of_fame WHERE career_id = ? LIMIT 1", (cid,)).fetchone()
            if not has_hof:
                from app.engine.longevity import seed_initial_hall_of_fame
                seed_initial_hall_of_fame(conn, cid)

        # Self-healing #15: Reorganize old fictional sponsors into real Streamer/Esports brands (preserving active deals!)
        from app.data.real_players import SPONSOR_CATALOG
        old_to_new = {
            "HyperPulse Peripherals": "HyperX",
            "Valkyrie Energy": "G FUEL",
            "Aegis Pro Chairs": "Elgato",
            "NordicFiber 10G": "NordVPN",
            "Asgard Hardware": "Corsair",
            "Odin Apparel": "Red Bull",
        }
        for c_r in conn.execute("SELECT id FROM careers").fetchall():
            cid = c_r["id"]
            existing_sp = {
                r["name"]: r["id"]
                for r in conn.execute("SELECT id, name FROM sponsors WHERE career_id = ?", (cid,)).fetchall()
            }
            for old_nm, new_nm in old_to_new.items():
                if old_nm in existing_sp and new_nm not in existing_sp:
                    cat_row = next((s for s in SPONSOR_CATALOG if s["name"] == new_nm), None)
                    if cat_row:
                        conn.execute(
                            """
                            UPDATE sponsors
                            SET name = ?, category = ?, tier = ?, weekly_payout = ?, podium_bonus = ?, min_fanbase = ?
                            WHERE id = ?
                            """,
                            (
                                cat_row["name"], cat_row["category"], cat_row["tier"],
                                cat_row["weekly_payout"], cat_row["podium_bonus"], cat_row["min_fanbase"],
                                existing_sp[old_nm],
                            ),
                        )
                        existing_sp[new_nm] = existing_sp.pop(old_nm)
            for sp_cat in SPONSOR_CATALOG:
                if sp_cat["name"] not in existing_sp:
                    conn.execute(
                        """
                        INSERT INTO sponsors (career_id, name, category, tier, weekly_payout, podium_bonus, min_fanbase, weeks_remaining, is_active)
                        VALUES (?, ?, ?, ?, ?, ?, ?, 0, 0)
                        """,
                        (
                            cid, sp_cat["name"], sp_cat["category"], sp_cat["tier"],
                            sp_cat["weekly_payout"], sp_cat["podium_bonus"], sp_cat["min_fanbase"],
                        ),
                    )

        # Self-healing #16:
        #   a) Purge Ranked-only rivalries (rivalries are strictly Camp-exclusive now!)
        #   b) Sanitize any overflowed creator profiles from pre-fix exponential multipliers (>5M subs)
        #   c) Inject & sync Ranked Beasts (Clan 2481209) + 5 Priority Corehalla profiles on existing saves!
        conn.execute("DELETE FROM rivalries WHERE COALESCE(camp_meetings, 0) <= 0")

        overflow_cps = conn.execute(
            "SELECT career_id FROM creator_profiles WHERE yt_subs > 5000000"
        ).fetchall()
        for ocp in overflow_cps:
            ocid = ocp["career_id"]
            conn.execute(
                """
                UPDATE creator_profiles
                SET yt_subs = MIN(yt_subs, 1850000),
                    yt_total_views = MIN(yt_total_views, 95000000),
                    yt_adsense_total = MIN(yt_adsense_total, 250000.0),
                    twitch_followers = MIN(twitch_followers, 450000),
                    twitch_subs = MIN(twitch_subs, 6500),
                    twitch_avg_viewers = MIN(twitch_avg_viewers, 8000),
                    discord_members = MIN(discord_members, 120000)
                WHERE career_id = ?
                """,
                (ocid,),
            )
            conn.execute(
                """
                UPDATE careers
                SET fanbase = MIN(fanbase, 1500000),
                    cash = CASE WHEN cash > 25000000 THEN 2500000.0 ELSE cash END
                WHERE id = ?
                """,
                (ocid,),
            )

        from app.data.ranked_beasts_roster import RANKED_BEASTS_PROFILES
        import json as _json

        all_cids = [r["id"] for r in conn.execute("SELECT id FROM careers").fetchall()]
        for cid in all_cids:
            existing_rb = {
                int(r["brawlhalla_id"]): r
                for r in conn.execute(
                    f"""
                    SELECT id, brawlhalla_id, name, main_legend, overall, potential
                    FROM players
                    WHERE career_id = ? AND is_user = 0 AND brawlhalla_id IN ({','.join(str(p['brawlhalla_id']) for p in RANKED_BEASTS_PROFILES)})
                    """,
                    (cid,),
                ).fetchall()
            }
            for rp in RANKED_BEASTS_PROFILES:
                bid = int(rp["brawlhalla_id"])
                linfo = get_legend_info(rp["main_legend"])
                top5_json = _json.dumps(rp["top_legends"], ensure_ascii=False, separators=(",", ":"))
                if bid in existing_rb:
                    if rp.get("priority"):
                        ex_row = existing_rb[bid]
                        needs_identity_sync = (
                            str(ex_row["name"]) != str(rp["name"])
                            or str(ex_row["main_legend"]) != str(rp["main_legend"])
                        )
                        if needs_identity_sync:
                            conn.execute(
                                """
                                UPDATE players
                                SET name = ?,
                                    main_legend = ?,
                                    secondary_legend = ?,
                                    weapon1 = ?,
                                    weapon2 = ?,
                                    overall = MAX(overall, ?),
                                    potential = MAX(potential, ?),
                                    account_level = MAX(account_level, ?),
                                    main_legend_level = ?,
                                    secondary_legend_level = ?,
                                    main_legend_xp = ?,
                                    top_legends_json = ?,
                                    stats_enriched = 1
                                WHERE id = ?
                                """,
                                (
                                    rp["name"],
                                    rp["main_legend"],
                                    rp["secondary_legend"],
                                    linfo.weapon1,
                                    linfo.weapon2,
                                    int(rp["overall"]),
                                    int(rp["potential"]),
                                    int(rp["account_level"]),
                                    int(rp["main_legend_level"]),
                                    int(rp["secondary_legend_level"]),
                                    int(rp["main_legend_xp"]),
                                    top5_json,
                                    ex_row["id"],
                                ),
                            )
                        else:
                            conn.execute(
                                """
                                UPDATE players
                                SET overall = MAX(overall, ?),
                                    potential = MAX(potential, ?),
                                    account_level = MAX(account_level, ?)
                                WHERE id = ?
                                """,
                                (
                                    int(rp["overall"]),
                                    int(rp["potential"]),
                                    int(rp["account_level"]),
                                    ex_row["id"],
                                ),
                            )
                else:
                    ovr_v = int(rp["overall"])
                    rat_v = int(rp["rating"])
                    pk_v = int(rp["peak_rating"])
                    conn.execute(
                        """
                        INSERT INTO players (
                            career_id, organization_id, brawlhalla_id, name, is_user, is_retired_legend,
                            region, main_legend, secondary_legend, weapon1, weapon2,
                            archetype, overall, potential, elo_1v1, peak_elo_1v1, elo_2v2, peak_elo_2v2,
                            elo_2v2_individual, peak_elo_2v2_individual, elo_3v3, peak_elo_3v3,
                            api_tier, stats_enriched,
                            neutral, punish, edgeguard, mental, teamplay, form,
                            wins_1v1, losses_1v1,
                            account_level, main_legend_level, secondary_legend_level, main_legend_xp, top_legends_json
                        ) VALUES (?, NULL, ?, ?, 0, 0, ?, ?, ?, ?, ?, 'All-Rounder',
                                  ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1,
                                  ?, ?, ?, ?, ?, 78, ?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            cid, bid, rp["name"], rp["region"],
                            rp["main_legend"], rp["secondary_legend"], linfo.weapon1, linfo.weapon2,
                            ovr_v, int(rp["potential"]), rat_v, pk_v, rat_v, pk_v,
                            rat_v, pk_v, min(2150, rat_v), min(2150, pk_v), rp["tier"],
                            ovr_v, ovr_v, ovr_v, ovr_v, ovr_v,
                            int(rp["wins"]), int(rp["losses"]),
                            int(rp["account_level"]), int(rp["main_legend_level"]),
                            int(rp["secondary_legend_level"]), int(rp["main_legend_xp"]), top5_json,
                        ),
                    )

        # 17) Deduplicate Michael Kaiser (26868453) & LGN | CaueNinja2807 (120922465) — verified same person!
        from app.data.pro_enrichment import _repoint_and_delete_player
        for cid in career_ids:
            pair = conn.execute(
                """
                SELECT p.*, COALESCE(o.is_user_owned, 0) AS in_user_org
                FROM players p
                LEFT JOIN organizations o ON o.id = p.organization_id
                WHERE p.career_id = ? AND p.is_user = 0 AND p.brawlhalla_id IN (26868453, 120922465)
                """,
                (cid,),
            ).fetchall()
            if len(pair) >= 2:
                pair_sorted = sorted(
                    pair,
                    key=lambda r: (
                        int(r["in_user_org"] or 0),
                        1 if int(r["brawlhalla_id"]) == 120922465 else 0,
                        int(r["overall"] or 0),
                        int(r["elo_1v1"] or 0),
                    ),
                    reverse=True,
                )
                keep = pair_sorted[0]
                for drop in pair_sorted[1:]:
                    # Merge best stats, Tezca Lv.100 & earnings onto keeper before repointing & deleting alt
                    best_top = (
                        drop["top_legends_json"]
                        if int(drop["main_legend_level"] or 0) > int(keep["main_legend_level"] or 0) and drop["top_legends_json"]
                        else keep["top_legends_json"]
                    )
                    keep_name = keep["name"] if int(keep["in_user_org"] or 0) else "LGN | CaueNinja2807"
                    conn.execute(
                        """
                        UPDATE players
                        SET brawlhalla_id = 120922465,
                            name = ?,
                            overall = MAX(overall, ?),
                            potential = MAX(potential, ?),
                            elo_1v1 = MAX(elo_1v1, ?),
                            peak_elo_1v1 = MAX(peak_elo_1v1, ?),
                            elo_2v2 = MAX(elo_2v2, ?),
                            peak_elo_2v2 = MAX(peak_elo_2v2, ?),
                            account_level = MAX(account_level, ?),
                            main_legend = 'Tezca',
                            main_legend_level = MAX(main_legend_level, ?),
                            main_legend_xp = MAX(COALESCE(main_legend_xp, 0), ?),
                            earnings = MAX(earnings, ?),
                            titles_1v1 = MAX(titles_1v1, ?),
                            titles_2v2 = MAX(titles_2v2, ?),
                            top_legends_json = COALESCE(?, top_legends_json)
                        WHERE id = ?
                        """,
                        (
                            keep_name,
                            int(drop["overall"] or 0),
                            int(drop["potential"] or 0),
                            int(drop["elo_1v1"] or 0),
                            int(drop["peak_elo_1v1"] or 0),
                            int(drop["elo_2v2"] or 0),
                            int(drop["peak_elo_2v2"] or 0),
                            int(drop["account_level"] or 1),
                            int(drop["main_legend_level"] or 1),
                            int(drop["main_legend_xp"] or 0),
                            float(drop["earnings"] or 0.0),
                            int(drop["titles_1v1"] or 0),
                            int(drop["titles_2v2"] or 0),
                            best_top,
                            keep["id"],
                        ),
                    )
                    _repoint_and_delete_player(conn, int(drop["id"]), int(keep["id"]))
                # Refresh any affected duo names
                conn.execute(
                    """
                    UPDATE duos
                    SET team_name = (
                        SELECT p1.name || ' & ' || p2.name
                        FROM players p1 JOIN players p2 ON p2.id = duos.player2_id
                        WHERE p1.id = duos.player1_id
                    )
                    WHERE career_id = ? AND (player1_id = ? OR player2_id = ?)
                    """,
                    (cid, keep["id"], keep["id"]),
                )
            elif len(pair) == 1 and int(pair[0]["brawlhalla_id"]) == 26868453:
                only = pair[0]
                if not int(only["in_user_org"] or 0):
                    conn.execute(
                        "UPDATE players SET brawlhalla_id = 120922465, name = 'LGN | CaueNinja2807' WHERE id = ?",
                        (only["id"],),
                    )

        # 18a) Deactivate any cross-region NPC-only Duos & Trios (e.g., Global ORG teammates from different servers!)
        #      NEVER touches the user's own duos/trios!
        conn.execute(
            """
            UPDATE duos
            SET is_active = 0
            WHERE is_active = 1
              AND id IN (
                  SELECT d.id
                  FROM duos d
                  JOIN players p1 ON p1.id = d.player1_id
                  JOIN players p2 ON p2.id = d.player2_id
                  WHERE p1.is_user = 0 AND p2.is_user = 0
                    AND (CASE WHEN p1.bootcamp_region IS NOT NULL AND COALESCE(p1.bootcamp_weeks_remaining, 0) > 0 THEN p1.bootcamp_region ELSE p1.region END)
                     != (CASE WHEN p2.bootcamp_region IS NOT NULL AND COALESCE(p2.bootcamp_weeks_remaining, 0) > 0 THEN p2.bootcamp_region ELSE p2.region END)
              )
            """
        )
        conn.execute(
            """
            UPDATE trios
            SET is_active = 0
            WHERE is_active = 1
              AND id IN (
                  SELECT t.id
                  FROM trios t
                  JOIN players p1 ON p1.id = t.player1_id
                  JOIN players p2 ON p2.id = t.player2_id
                  JOIN players p3 ON p3.id = t.player3_id
                  WHERE p1.is_user = 0 AND p2.is_user = 0 AND p3.is_user = 0
                    AND (
                        (CASE WHEN p1.bootcamp_region IS NOT NULL AND COALESCE(p1.bootcamp_weeks_remaining, 0) > 0 THEN p1.bootcamp_region ELSE p1.region END)
                     != (CASE WHEN p2.bootcamp_region IS NOT NULL AND COALESCE(p2.bootcamp_weeks_remaining, 0) > 0 THEN p2.bootcamp_region ELSE p2.region END)
                     OR (CASE WHEN p1.bootcamp_region IS NOT NULL AND COALESCE(p1.bootcamp_weeks_remaining, 0) > 0 THEN p1.bootcamp_region ELSE p1.region END)
                     != (CASE WHEN p3.bootcamp_region IS NOT NULL AND COALESCE(p3.bootcamp_weeks_remaining, 0) > 0 THEN p3.bootcamp_region ELSE p3.region END)
                    )
              )
            """
        )

        # 18b) Sanitize NPC ELOs inflated by v0.17.0 linear target formula (e.g. OVR 72-79 sitting at 2400-2650!).
        #      NEVER touches is_user = 1!
        from app.engine.world_sim import ovr_elo_ceiling, ovr_to_target_elo, recalculate_world_pr
        healed_cids: set[int] = set()
        inflated_npcs = conn.execute(
            """
            SELECT id, career_id, overall, elo_1v1, peak_elo_1v1,
                   COALESCE(elo_2v2_individual, elo_1v1) AS e2,
                   COALESCE(peak_elo_2v2_individual, peak_elo_1v1) AS p2
            FROM players
            WHERE is_user = 0 AND elo_1v1 > 1800
            """
        ).fetchall()
        p_fix_batch: list[tuple] = []
        for r in inflated_npcs:
            ovr_v = int(r["overall"] or 70)
            cap_v = ovr_elo_ceiling(ovr_v)
            cur_e = int(r["elo_1v1"] or 1500)
            cur_p = int(r["peak_elo_1v1"] or cur_e)
            cur_e2 = int(r["e2"] or cur_e)
            cur_p2 = int(r["p2"] or cur_e2)
            if cur_e > cap_v or cur_e2 > cap_v or cur_p > cap_v + 70:
                base_t = ovr_to_target_elo(ovr_v, form=75.0)
                jitter = ((int(r["id"]) * 37) % 91) - 45
                fixed_e = min(cap_v, max(1000, round(base_t + jitter))) if cur_e > cap_v else cur_e
                fixed_p = min(cap_v + 45, max(fixed_e, cur_p)) if cur_p > cap_v + 70 else max(cur_p, fixed_e)
                fixed_e2 = min(cap_v - 10, max(1000, round(base_t - 20 + jitter))) if cur_e2 > cap_v else cur_e2
                fixed_p2 = min(cap_v + 35, max(fixed_e2, cur_p2)) if cur_p2 > cap_v + 70 else max(cur_p2, fixed_e2)
                p_fix_batch.append((fixed_e, fixed_p, fixed_e2, fixed_p2, r["id"]))
                healed_cids.add(int(r["career_id"]))
        if p_fix_batch:
            conn.executemany(
                """
                UPDATE players
                SET elo_1v1 = ?, peak_elo_1v1 = ?, elo_2v2_individual = ?, peak_elo_2v2_individual = ?
                WHERE id = ?
                """,
                p_fix_batch,
            )

        inflated_duos = conn.execute(
            """
            SELECT d.id, d.career_id, d.elo_2v2, d.peak_elo_2v2, p1.overall AS o1, p2.overall AS o2
            FROM duos d
            JOIN players p1 ON p1.id = d.player1_id
            JOIN players p2 ON p2.id = d.player2_id
            WHERE p1.is_user = 0 AND p2.is_user = 0 AND d.elo_2v2 > 1800
            """
        ).fetchall()
        d_fix_batch: list[tuple] = []
        for d in inflated_duos:
            avg_o = (int(d["o1"] or 70) + int(d["o2"] or 70)) / 2.0
            d_cap = ovr_elo_ceiling(avg_o) + 5
            cur_e = int(d["elo_2v2"] or 1500)
            cur_p = int(d["peak_elo_2v2"] or cur_e)
            if cur_e > d_cap or cur_p > d_cap + 70:
                base_d = ovr_to_target_elo(avg_o, form=75.0) - 15.0
                jitter = ((int(d["id"]) * 29) % 81) - 40
                fe = min(d_cap, max(1000, round(base_d + jitter))) if cur_e > d_cap else cur_e
                fp = min(d_cap + 45, max(fe, cur_p)) if cur_p > d_cap + 70 else max(cur_p, fe)
                d_fix_batch.append((fe, fp, d["id"]))
                healed_cids.add(int(d["career_id"]))
        if d_fix_batch:
            conn.executemany("UPDATE duos SET elo_2v2 = ?, peak_elo_2v2 = ? WHERE id = ?", d_fix_batch)

        for hcid in healed_cids:
            recalculate_world_pr(conn, hcid)

        # Self-healing #19 (v0.17.3):
        # 19a) Backfill `peak_overall` & `is_retired` retrocompatibly on every save.
        conn.execute("UPDATE players SET peak_overall = MAX(COALESCE(peak_overall, 0), overall)")
        conn.execute("UPDATE players SET is_retired = 1 WHERE is_retired_legend = 1 AND COALESCE(is_retired, 0) = 0")
        orig_seed_names = ("kreutzburg", "kylar alice", "tiger", "maltimum", "eggsoup", "ldz")
        ph_orig = ",".join("?" for _ in orig_seed_names)
        conn.execute(
            f"""
            UPDATE players
            SET peak_overall = MAX(COALESCE(peak_overall, 0), potential, 95)
            WHERE is_retired_legend = 1 AND LOWER(name) IN ({ph_orig})
            """,
            orig_seed_names,
        )

        # 19b) Only seeded Originals or retired pros who reached 95+ OVR belong in Legends / The Originals!
        #      Demote any non-95+ retired NPC from earlier saves out of Legends cleanly while keeping them retired.
        demoted = conn.execute(
            f"""
            SELECT id FROM players
            WHERE is_user = 0 AND is_retired_legend = 1
              AND LOWER(name) NOT IN ({ph_orig})
              AND MAX(COALESCE(peak_overall, 0), overall) < 95
            """,
            orig_seed_names,
        ).fetchall()
        if demoted:
            dem_ids = [int(r["id"]) for r in demoted]
            ph_dem = ",".join("?" for _ in dem_ids)
            conn.execute(
                f"""
                UPDATE players
                SET is_retired = 1,
                    is_retired_legend = 0,
                    organization_id = CASE
                        WHEN organization_id IN (SELECT id FROM organizations WHERE is_originals = 1) THEN NULL
                        ELSE organization_id
                    END
                WHERE id IN ({ph_dem})
                """,
                dem_ids,
            )
            conn.execute(
                f"DELETE FROM career_hall_of_fame WHERE category = 'retirement' AND player_id IN ({ph_dem})",
                dem_ids,
            )

        # 19c) Repair any legacy inverted Top-20 HLTV ceremonies (e.g. rating 1.20 ranked above 1.23) strictly by rating_score DESC!
        award_splits = conn.execute(
            "SELECT DISTINCT career_id, split_key FROM season_awards WHERE award_type = 'top20'"
        ).fetchall()
        for sp in award_splits:
            aw_rows = conn.execute(
                """
                SELECT id, rank_num, rating_score, titles_won, peak_elo_1v1
                FROM season_awards
                WHERE career_id = ? AND split_key = ? AND award_type = 'top20'
                ORDER BY rank_num ASC
                """,
                (sp["career_id"], sp["split_key"]),
            ).fetchall()
            if len(aw_rows) >= 2:
                ratings_seq = [round(float(r["rating_score"] or 0.0), 2) for r in aw_rows]
                if any(ratings_seq[i] < ratings_seq[i + 1] for i in range(len(ratings_seq) - 1)):
                    reordered = sorted(
                        aw_rows,
                        key=lambda r: (
                            round(float(r["rating_score"] or 0.0), 2),
                            int(r["titles_won"] or 0),
                            int(r["peak_elo_1v1"] or 0),
                            -int(r["rank_num"] or 99),
                        ),
                        reverse=True,
                    )
                    conn.executemany(
                        "UPDATE season_awards SET rank_num = ? WHERE id = ?",
                        [(idx, r["id"]) for idx, r in enumerate(reordered, start=1)],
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
            has_season_awards = chk.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='season_awards'"
            ).fetchone()
            has_rivalries = chk.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='rivalries'"
            ).fetchone()
            has_hof = chk.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='career_hall_of_fame'"
            ).fetchone()
            has_creator = chk.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='creator_profiles'"
            ).fetchone()
            chk.close()
            if (
                "elo_2v2_individual" not in p_cols
                or "equipped_title" not in p_cols
                or "equipped_skin_id" not in p_cols
                or "elo_3v3" not in p_cols
                or "main_legend_xp" not in p_cols
                or "top_legends_json" not in p_cols
                or "lan_factor" not in p_cols
                or "peak_overall" not in p_cols
                or "is_retired" not in p_cols
                or not has_char_rel
                or not has_player_skins
                or not has_season_awards
                or not has_rivalries
                or not has_hof
                or not has_creator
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
