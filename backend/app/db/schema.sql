PRAGMA foreign_keys = ON;
PRAGMA journal_mode = WAL;

CREATE TABLE IF NOT EXISTS careers (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    name                    TEXT NOT NULL,
    user_player_id          INTEGER,
    region                  TEXT NOT NULL DEFAULT 'BRZ',
    season                  INTEGER NOT NULL DEFAULT 1,
    week                    INTEGER NOT NULL DEFAULT 1,
    max_weeks               INTEGER NOT NULL DEFAULT 52,
    career_date             TEXT NOT NULL DEFAULT '2026-01-05',
    replays_dir             TEXT NOT NULL,
    cash                    REAL NOT NULL DEFAULT 1500.0,
    fanbase                 INTEGER NOT NULL DEFAULT 250,
    reputation              INTEGER NOT NULL DEFAULT 10,
    energy                  INTEGER NOT NULL DEFAULT 100,
    morale                  INTEGER NOT NULL DEFAULT 75,
    training_done_this_week INTEGER NOT NULL DEFAULT 0,
    ranked_matches_this_week INTEGER NOT NULL DEFAULT 0,
    bootcamp_region         TEXT DEFAULT NULL,
    bootcamp_weeks_remaining INTEGER NOT NULL DEFAULT 0,
    meta_overrides_json     TEXT DEFAULT NULL,
    meta_patch_label        TEXT NOT NULL DEFAULT 'Meta Oficial 2026 (Brawlchemist)',
    last_meta_patch_date    TEXT DEFAULT NULL,
    ranked_split            INTEGER NOT NULL DEFAULT 1,
    last_ranked_reset_key   TEXT DEFAULT NULL,
    last_meta_split_key     TEXT DEFAULT NULL,
    last_awards_split_key   TEXT DEFAULT NULL,
    last_generation_year    INTEGER DEFAULT NULL,
    last_shuffle_year       INTEGER DEFAULT NULL,
    md10_1v1_games          INTEGER NOT NULL DEFAULT 10,
    md10_1v1_completed      INTEGER NOT NULL DEFAULT 1,
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS organizations (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    name                TEXT NOT NULL,
    tag                 TEXT DEFAULT NULL,
    tier                INTEGER NOT NULL DEFAULT 3,
    region              TEXT NOT NULL DEFAULT 'GLOBAL',
    prestige            INTEGER NOT NULL DEFAULT 50,
    weekly_salary_base  REAL NOT NULL DEFAULT 300.0,
    training_bonus_pct  INTEGER NOT NULL DEFAULT 5,
    prize_cut_pct       INTEGER NOT NULL DEFAULT 15,
    color_hex           TEXT NOT NULL DEFAULT '#38bdf8',
    is_originals        INTEGER NOT NULL DEFAULT 0,
    is_user_owned       INTEGER NOT NULL DEFAULT 0,
    facility_level      INTEGER NOT NULL DEFAULT 1,
    coaching_level      INTEGER NOT NULL DEFAULT 1,
    marketing_level     INTEGER NOT NULL DEFAULT 1,
    scouting_level      INTEGER NOT NULL DEFAULT 1,
    tax_rate_pct        INTEGER NOT NULL DEFAULT 18,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    UNIQUE (career_id, name)
);

CREATE TABLE IF NOT EXISTS players (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    organization_id     INTEGER,
    brawlhalla_id       INTEGER,
    name                TEXT NOT NULL,
    is_user             INTEGER NOT NULL DEFAULT 0,
    is_retired          INTEGER NOT NULL DEFAULT 0,
    is_retired_legend   INTEGER NOT NULL DEFAULT 0,
    region              TEXT NOT NULL DEFAULT 'BRZ',
    main_legend         TEXT NOT NULL DEFAULT 'Bödvar',
    secondary_legend    TEXT NOT NULL DEFAULT 'Val',
    weapon1             TEXT NOT NULL DEFAULT 'Sword',
    weapon2             TEXT NOT NULL DEFAULT 'Hammer',
    weapon3             TEXT DEFAULT NULL,
    archetype           TEXT NOT NULL DEFAULT 'All-Rounder',
    overall             INTEGER NOT NULL DEFAULT 70,
    peak_overall        INTEGER NOT NULL DEFAULT 70,
    potential           INTEGER NOT NULL DEFAULT 75,
    elo_1v1             INTEGER NOT NULL DEFAULT 1700,
    peak_elo_1v1        INTEGER NOT NULL DEFAULT 1700,
    elo_2v2             INTEGER NOT NULL DEFAULT 1700,
    peak_elo_2v2        INTEGER NOT NULL DEFAULT 1700,
    elo_2v2_individual  INTEGER NOT NULL DEFAULT 1500,
    peak_elo_2v2_individual INTEGER NOT NULL DEFAULT 1500,
    elo_3v3             INTEGER NOT NULL DEFAULT 1500,
    peak_elo_3v3        INTEGER NOT NULL DEFAULT 1500,
    wins_3v3            INTEGER NOT NULL DEFAULT 0,
    losses_3v3          INTEGER NOT NULL DEFAULT 0,
    titles_3v3          INTEGER NOT NULL DEFAULT 0,
    circuit_points_3v3  INTEGER NOT NULL DEFAULT 0,
    pr_score_3v3        REAL NOT NULL DEFAULT 0.0,
    main_legend_xp      INTEGER NOT NULL DEFAULT 0,
    top_legends_json    TEXT DEFAULT NULL,
    equipped_title      TEXT DEFAULT NULL,
    equipped_skin_id    TEXT DEFAULT NULL,
    api_tier            TEXT DEFAULT NULL,
    stats_enriched      INTEGER NOT NULL DEFAULT 0,
    circuit_points_1v1  INTEGER NOT NULL DEFAULT 0,
    circuit_points_2v2  INTEGER NOT NULL DEFAULT 0,
    neutral             INTEGER NOT NULL DEFAULT 70,
    punish              INTEGER NOT NULL DEFAULT 70,
    edgeguard           INTEGER NOT NULL DEFAULT 70,
    mental              INTEGER NOT NULL DEFAULT 70,
    teamplay            INTEGER NOT NULL DEFAULT 70,
    form                INTEGER NOT NULL DEFAULT 75,
    wins_1v1            INTEGER NOT NULL DEFAULT 0,
    losses_1v1          INTEGER NOT NULL DEFAULT 0,
    wins_2v2            INTEGER NOT NULL DEFAULT 0,
    losses_2v2          INTEGER NOT NULL DEFAULT 0,
    titles_1v1          INTEGER NOT NULL DEFAULT 0,
    titles_2v2          INTEGER NOT NULL DEFAULT 0,
    earnings            REAL NOT NULL DEFAULT 0.0,
    bootcamp_region     TEXT DEFAULT NULL,
    bootcamp_weeks_remaining INTEGER NOT NULL DEFAULT 0,
    xp_neutral          REAL NOT NULL DEFAULT 0.0,
    xp_punish           REAL NOT NULL DEFAULT 0.0,
    xp_edgeguard        REAL NOT NULL DEFAULT 0.0,
    xp_mental           REAL NOT NULL DEFAULT 0.0,
    xp_teamplay         REAL NOT NULL DEFAULT 0.0,
    pr_score_1v1        REAL NOT NULL DEFAULT 0.0,
    pr_score_2v2        REAL NOT NULL DEFAULT 0.0,
    pr_recent_1v1       REAL NOT NULL DEFAULT 0.0,
    pr_recent_2v2       REAL NOT NULL DEFAULT 0.0,
    account_level       INTEGER NOT NULL DEFAULT 35,
    main_legend_level   INTEGER NOT NULL DEFAULT 15,
    secondary_legend_level INTEGER NOT NULL DEFAULT 10,
    bcx_titles_1v1      INTEGER NOT NULL DEFAULT 0,
    bcx_titles_2v2      INTEGER NOT NULL DEFAULT 0,
    midseason_titles_1v1 INTEGER NOT NULL DEFAULT 0,
    midseason_titles_2v2 INTEGER NOT NULL DEFAULT 0,
    age                 INTEGER NOT NULL DEFAULT 19,
    is_newgen           INTEGER NOT NULL DEFAULT 0,
    spawned_year        INTEGER DEFAULT NULL,
    career_phase        TEXT NOT NULL DEFAULT 'normal',
    phase_weeks_left    INTEGER NOT NULL DEFAULT 0,
    lan_factor          INTEGER NOT NULL DEFAULT 75,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (organization_id) REFERENCES organizations(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS duos (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    player1_id          INTEGER NOT NULL,
    player2_id          INTEGER NOT NULL,
    team_name           TEXT NOT NULL,
    region              TEXT NOT NULL DEFAULT 'BRZ',
    p1_legend_2v2       TEXT DEFAULT NULL,
    p2_legend_2v2       TEXT DEFAULT NULL,
    chemistry           INTEGER NOT NULL DEFAULT 50,
    elo_2v2             INTEGER NOT NULL DEFAULT 1700,
    peak_elo_2v2        INTEGER NOT NULL DEFAULT 1700,
    api_tier            TEXT DEFAULT NULL,
    md10_games          INTEGER NOT NULL DEFAULT 10,
    md10_completed      INTEGER NOT NULL DEFAULT 1,
    circuit_points      INTEGER NOT NULL DEFAULT 0,
    wins                INTEGER NOT NULL DEFAULT 0,
    losses              INTEGER NOT NULL DEFAULT 0,
    pr_score            REAL NOT NULL DEFAULT 0.0,
    pr_recent           REAL NOT NULL DEFAULT 0.0,
    trial_status        TEXT NOT NULL DEFAULT 'none',
    is_camp_duo         INTEGER NOT NULL DEFAULT 1,
    is_active           INTEGER NOT NULL DEFAULT 1,
    formed_week         INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player1_id) REFERENCES players(id) ON DELETE CASCADE,
    FOREIGN KEY (player2_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS contracts (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id               INTEGER NOT NULL,
    player_id               INTEGER NOT NULL,
    organization_id         INTEGER NOT NULL,
    weekly_salary           REAL NOT NULL,
    signing_bonus           REAL NOT NULL DEFAULT 0.0,
    prize_cut_pct           INTEGER NOT NULL DEFAULT 15,
    training_bonus_pct      INTEGER NOT NULL DEFAULT 10,
    weeks_total             INTEGER NOT NULL DEFAULT 12,
    weeks_remaining         INTEGER NOT NULL DEFAULT 12,
    goal_description        TEXT NOT NULL DEFAULT '',
    status                  TEXT NOT NULL DEFAULT 'active',
    org_revenue_generated   REAL NOT NULL DEFAULT 0.0,
    org_cost_paid           REAL NOT NULL DEFAULT 0.0,
    camp_auto_enroll        INTEGER NOT NULL DEFAULT 1,
    renewal_alert_sent      INTEGER NOT NULL DEFAULT 0,
    potential_growth_org    INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE,
    FOREIGN KEY (organization_id) REFERENCES organizations(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS sponsors (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,
    tier                INTEGER NOT NULL DEFAULT 1,
    weekly_payout       REAL NOT NULL,
    podium_bonus        REAL NOT NULL DEFAULT 0.0,
    min_fanbase         INTEGER NOT NULL DEFAULT 500,
    weeks_remaining     INTEGER NOT NULL DEFAULT 0,
    is_active           INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS upgrades (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    code                TEXT NOT NULL,
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,
    description         TEXT NOT NULL,
    cost                REAL NOT NULL,
    effect_type         TEXT NOT NULL,
    effect_value        REAL NOT NULL,
    purchased           INTEGER NOT NULL DEFAULT 0,
    purchased_week      INTEGER,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    UNIQUE (career_id, code)
);

CREATE TABLE IF NOT EXISTS tournaments (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    season              INTEGER NOT NULL,
    week                INTEGER NOT NULL,
    event_date          TEXT DEFAULT NULL,
    name                TEXT NOT NULL,
    tier                TEXT NOT NULL,
    mode                TEXT NOT NULL,
    format              TEXT NOT NULL,
    region              TEXT NOT NULL DEFAULT 'GLOBAL',
    banner_image        TEXT DEFAULT '/assets/camps/brawltalha2.jpg',
    bracket_size        INTEGER NOT NULL DEFAULT 128,
    prize_pool          REAL NOT NULL DEFAULT 2500.0,
    points_pool         INTEGER NOT NULL DEFAULT 200,
    best_of_early       INTEGER NOT NULL DEFAULT 3,
    best_of_finals      INTEGER NOT NULL DEFAULT 5,
    game_mode_variant   TEXT NOT NULL DEFAULT 'standard',
    edition_number      INTEGER NOT NULL DEFAULT 1,
    series_key          TEXT DEFAULT NULL,
    status              TEXT NOT NULL DEFAULT 'upcoming',
    winner_entry_id     INTEGER,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS tournament_entries (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_id       INTEGER NOT NULL,
    seed                INTEGER NOT NULL,
    player_id           INTEGER,
    duo_id              INTEGER,
    trio_id             INTEGER,
    entry_name          TEXT NOT NULL,
    final_placement     INTEGER,
    prize_won           REAL NOT NULL DEFAULT 0.0,
    points_won          INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE SET NULL,
    FOREIGN KEY (duo_id) REFERENCES duos(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS series (
    id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    tournament_id           INTEGER,
    career_id               INTEGER NOT NULL,
    mode                    TEXT NOT NULL,
    bracket_section         TEXT NOT NULL DEFAULT 'winners',
    round_num               INTEGER NOT NULL DEFAULT 1,
    match_order             INTEGER NOT NULL DEFAULT 1,
    round_label             TEXT NOT NULL DEFAULT 'Round 1',
    best_of                 INTEGER NOT NULL DEFAULT 3,
    entry1_id               INTEGER,
    entry2_id               INTEGER,
    p1_a_id                 INTEGER,
    p1_b_id                 INTEGER,
    p1_c_id                 INTEGER,
    p2_a_id                 INTEGER,
    p2_b_id                 INTEGER,
    p2_c_id                 INTEGER,
    score1                  INTEGER NOT NULL DEFAULT 0,
    score2                  INTEGER NOT NULL DEFAULT 0,
    winner_side             INTEGER,
    status                  TEXT NOT NULL DEFAULT 'pending',
    next_winner_series_id   INTEGER,
    next_winner_slot        INTEGER,
    next_loser_series_id    INTEGER,
    next_loser_slot         INTEGER,
    involves_user           INTEGER NOT NULL DEFAULT 0,
    elo_delta_user          INTEGER DEFAULT 0,
    map_strike_json         TEXT DEFAULT NULL,
    rematch_status          TEXT NOT NULL DEFAULT 'none',
    rematch_series_id       INTEGER DEFAULT NULL,
    is_rematch              INTEGER NOT NULL DEFAULT 0,
    post_match_2v2_ind_json TEXT DEFAULT NULL,
    completed_at            TEXT,
    FOREIGN KEY (tournament_id) REFERENCES tournaments(id) ON DELETE CASCADE,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (entry1_id) REFERENCES tournament_entries(id) ON DELETE SET NULL,
    FOREIGN KEY (entry2_id) REFERENCES tournament_entries(id) ON DELETE SET NULL
);

CREATE TABLE IF NOT EXISTS games (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    series_id           INTEGER NOT NULL,
    game_number         INTEGER NOT NULL,
    map_name            TEXT NOT NULL DEFAULT 'Small Brawlhalla',
    winner_side         INTEGER NOT NULL,
    stocks_remaining    INTEGER NOT NULL DEFAULT 1,
    duration_seconds    INTEGER NOT NULL DEFAULT 165,
    p1_a_legend         TEXT,
    p1_b_legend         TEXT,
    p1_c_legend         TEXT,
    p2_a_legend         TEXT,
    p2_b_legend         TEXT,
    p2_c_legend         TEXT,
    user_damage_dealt   REAL,
    user_damage_taken   REAL,
    user_kos            INTEGER,
    user_falls          INTEGER,
    user_suicides       INTEGER DEFAULT 0,
    opp_damage_dealt    REAL,
    player_stats_json   TEXT DEFAULT NULL,
    source              TEXT NOT NULL DEFAULT 'simulated',
    replay_file         TEXT,
    screenshot_file     TEXT,
    created_at          TEXT NOT NULL,
    FOREIGN KEY (series_id) REFERENCES series(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS elo_history (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id       INTEGER NOT NULL,
    player_id       INTEGER NOT NULL,
    mode            TEXT NOT NULL,
    season          INTEGER NOT NULL,
    week            INTEGER NOT NULL,
    event_date      TEXT DEFAULT NULL,
    elo_before      INTEGER NOT NULL,
    elo_after       INTEGER NOT NULL,
    series_id       INTEGER,
    recorded_at     TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS inbox_messages (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id       INTEGER NOT NULL,
    season          INTEGER NOT NULL,
    week            INTEGER NOT NULL,
    event_date      TEXT DEFAULT NULL,
    category        TEXT NOT NULL,
    title           TEXT NOT NULL,
    body            TEXT NOT NULL,
    payload_json    TEXT NOT NULL DEFAULT '{}',
    status          TEXT NOT NULL DEFAULT 'unread',
    expires_week    INTEGER,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS news_feed (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id       INTEGER NOT NULL,
    season          INTEGER NOT NULL,
    week            INTEGER NOT NULL,
    event_date      TEXT DEFAULT NULL,
    headline        TEXT NOT NULL,
    summary         TEXT NOT NULL,
    tag             TEXT NOT NULL DEFAULT 'CIRCUIT',
    created_at      TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS trophies (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id       INTEGER NOT NULL,
    season          INTEGER NOT NULL,
    week            INTEGER NOT NULL,
    event_date      TEXT DEFAULT NULL,
    tournament_name TEXT NOT NULL,
    mode            TEXT NOT NULL,
    tier            TEXT NOT NULL,
    placement       INTEGER NOT NULL,
    partner_name    TEXT,
    prize_won       REAL NOT NULL DEFAULT 0.0,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS org_finance_logs (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id         INTEGER NOT NULL,
    organization_id   INTEGER NOT NULL,
    season            INTEGER NOT NULL,
    week              INTEGER NOT NULL,
    event_date        TEXT DEFAULT NULL,
    sponsor_revenue   REAL NOT NULL DEFAULT 0.0,
    merch_revenue     REAL NOT NULL DEFAULT 0.0,
    prize_cut_revenue REAL NOT NULL DEFAULT 0.0,
    salary_expense    REAL NOT NULL DEFAULT 0.0,
    upkeep_expense    REAL NOT NULL DEFAULT 0.0,
    tax_expense       REAL NOT NULL DEFAULT 0.0,
    travel_expense    REAL NOT NULL DEFAULT 0.0,
    net_cashflow      REAL NOT NULL DEFAULT 0.0,
    note              TEXT NOT NULL DEFAULT '',
    created_at        TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (organization_id) REFERENCES organizations(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_org_finance_logs_org ON org_finance_logs(career_id, organization_id, id DESC);

CREATE TABLE IF NOT EXISTS org_player_goals (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id         INTEGER NOT NULL,
    organization_id   INTEGER NOT NULL,
    player_id         INTEGER NOT NULL,
    goal_type         TEXT NOT NULL,
    target_value      INTEGER NOT NULL,
    deadline_date     TEXT NOT NULL,
    status            TEXT NOT NULL DEFAULT 'active',
    progress_value    INTEGER NOT NULL DEFAULT 0,
    bonus_cash        REAL NOT NULL DEFAULT 0.0,
    created_at        TEXT NOT NULL,
    resolved_at       TEXT DEFAULT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (organization_id) REFERENCES organizations(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS org_duo_trials (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id            INTEGER NOT NULL,
    organization_id      INTEGER NOT NULL,
    duo_id               INTEGER NOT NULL,
    player1_id           INTEGER NOT NULL,
    player2_id           INTEGER NOT NULL,
    status               TEXT NOT NULL DEFAULT 'trial',
    goal_type            TEXT NOT NULL DEFAULT 'camp_top',
    goal_target          INTEGER NOT NULL DEFAULT 8,
    camps_played         INTEGER NOT NULL DEFAULT 0,
    best_camp_placement  INTEGER DEFAULT NULL,
    ranked_games_played  INTEGER NOT NULL DEFAULT 0,
    start_date           TEXT NOT NULL,
    resolved_date        TEXT DEFAULT NULL,
    created_at           TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (organization_id) REFERENCES organizations(id) ON DELETE CASCADE,
    FOREIGN KEY (duo_id) REFERENCES duos(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS org_player_camp_results (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id         INTEGER NOT NULL,
    organization_id   INTEGER NOT NULL,
    player_id         INTEGER NOT NULL,
    tournament_name   TEXT NOT NULL,
    mode              TEXT NOT NULL DEFAULT '1v1',
    region            TEXT NOT NULL DEFAULT 'BRZ',
    event_date        TEXT NOT NULL,
    placement         INTEGER NOT NULL,
    prize_gross       REAL NOT NULL DEFAULT 0.0,
    org_cut_earned    REAL NOT NULL DEFAULT 0.0,
    created_at        TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (organization_id) REFERENCES organizations(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_org_player_goals_org ON org_player_goals(career_id, organization_id, status);
CREATE INDEX IF NOT EXISTS idx_org_duo_trials_org ON org_duo_trials(career_id, organization_id, status);
CREATE INDEX IF NOT EXISTS idx_org_camp_results_player ON org_player_camp_results(career_id, player_id, id DESC);

CREATE TABLE IF NOT EXISTS duo_comp_mastery (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id        INTEGER NOT NULL,
    duo_id           INTEGER NOT NULL,
    legend_a         TEXT NOT NULL,
    legend_b         TEXT NOT NULL,
    comp_synergy     INTEGER NOT NULL DEFAULT 40,
    games_played     INTEGER NOT NULL DEFAULT 0,
    trained_sessions INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (duo_id) REFERENCES duos(id) ON DELETE CASCADE,
    UNIQUE (duo_id, legend_a, legend_b)
);

CREATE TABLE IF NOT EXISTS player_legend_xp (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id    INTEGER NOT NULL,
    player_id    INTEGER NOT NULL,
    legend_name  TEXT NOT NULL,
    xp           INTEGER NOT NULL DEFAULT 0,
    level        INTEGER NOT NULL DEFAULT 1,
    games_played INTEGER NOT NULL DEFAULT 0,
    wins         INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE,
    UNIQUE (player_id, legend_name)
);

CREATE INDEX IF NOT EXISTS idx_duo_comp_mastery_duo ON duo_comp_mastery(duo_id);
CREATE INDEX IF NOT EXISTS idx_player_legend_xp_player ON player_legend_xp(player_id, xp DESC);

CREATE TABLE IF NOT EXISTS player_titles (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id       INTEGER NOT NULL,
    player_id       INTEGER NOT NULL,
    title_text      TEXT NOT NULL,
    tier            TEXT NOT NULL,
    tournament_name TEXT NOT NULL,
    mode            TEXT NOT NULL DEFAULT '1v1',
    placement       INTEGER NOT NULL,
    year            INTEGER NOT NULL,
    color_hex       TEXT NOT NULL DEFAULT '#ffd700',
    awarded_date    TEXT DEFAULT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS friends (
    id                    INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id             INTEGER NOT NULL,
    player_id             INTEGER NOT NULL,
    friendship_level      INTEGER NOT NULL DEFAULT 1,
    games_played_together INTEGER NOT NULL DEFAULT 0,
    is_online_today       INTEGER NOT NULL DEFAULT 0,
    status_text           TEXT NOT NULL DEFAULT 'Offline',
    online_refreshed_date TEXT DEFAULT NULL,
    wants_2v2_today       INTEGER NOT NULL DEFAULT 0,
    invite_dismissed_date TEXT DEFAULT NULL,
    added_date            TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE,
    UNIQUE (career_id, player_id)
);

CREATE INDEX IF NOT EXISTS idx_player_titles_player ON player_titles(career_id, player_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_friends_career ON friends(career_id, is_online_today DESC);

CREATE TABLE IF NOT EXISTS trios (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    player1_id          INTEGER NOT NULL,
    player2_id          INTEGER NOT NULL,
    player3_id          INTEGER NOT NULL,
    team_name           TEXT NOT NULL,
    region              TEXT NOT NULL DEFAULT 'BRZ',
    p1_legend_3v3       TEXT DEFAULT NULL,
    p2_legend_3v3       TEXT DEFAULT NULL,
    p3_legend_3v3       TEXT DEFAULT NULL,
    chemistry           INTEGER NOT NULL DEFAULT 55,
    elo_3v3             INTEGER NOT NULL DEFAULT 1500,
    peak_elo_3v3        INTEGER NOT NULL DEFAULT 1500,
    md10_games          INTEGER NOT NULL DEFAULT 10,
    md10_completed      INTEGER NOT NULL DEFAULT 1,
    circuit_points      INTEGER NOT NULL DEFAULT 0,
    wins                INTEGER NOT NULL DEFAULT 0,
    losses              INTEGER NOT NULL DEFAULT 0,
    pr_score            REAL NOT NULL DEFAULT 0.0,
    pr_recent           REAL NOT NULL DEFAULT 0.0,
    is_camp_trio        INTEGER NOT NULL DEFAULT 1,
    is_active           INTEGER NOT NULL DEFAULT 1,
    formed_week         INTEGER NOT NULL DEFAULT 1,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player1_id) REFERENCES players(id) ON DELETE CASCADE,
    FOREIGN KEY (player2_id) REFERENCES players(id) ON DELETE CASCADE,
    FOREIGN KEY (player3_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS duo_interactions (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id           INTEGER NOT NULL,
    duo_id              INTEGER NOT NULL,
    partner_id          INTEGER NOT NULL,
    interaction_type    TEXT NOT NULL,
    mood                TEXT NOT NULL DEFAULT 'focused',
    title               TEXT NOT NULL,
    message             TEXT NOT NULL,
    mission_label       TEXT DEFAULT NULL,
    progress_current    INTEGER NOT NULL DEFAULT 0,
    progress_target     INTEGER NOT NULL DEFAULT 0,
    status              TEXT NOT NULL DEFAULT 'pending',
    payload_json        TEXT NOT NULL DEFAULT '{}',
    event_date          TEXT NOT NULL,
    created_at          TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (duo_id) REFERENCES duos(id) ON DELETE CASCADE,
    FOREIGN KEY (partner_id) REFERENCES players(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_trios_career ON trios(career_id, is_active, elo_3v3 DESC);
CREATE INDEX IF NOT EXISTS idx_trios_region ON trios(career_id, is_active, region, elo_3v3 DESC);
CREATE INDEX IF NOT EXISTS idx_duo_interactions_career ON duo_interactions(career_id, status, id DESC);

CREATE TABLE IF NOT EXISTS character_relationships (
    id                        INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id                 INTEGER NOT NULL,
    player_id                 INTEGER NOT NULL,
    character_key             TEXT NOT NULL,
    relationship_stage        TEXT NOT NULL DEFAULT 'stranger',
    affinity                  INTEGER NOT NULL DEFAULT 5,
    secret_potential_unlocked INTEGER NOT NULL DEFAULT 0,
    is_dating                 INTEGER NOT NULL DEFAULT 0,
    dating_since_date         TEXT DEFAULT NULL,
    last_interaction_date     TEXT DEFAULT NULL,
    first_met_date            TEXT DEFAULT NULL,
    last_gift_date            TEXT DEFAULT NULL,
    last_proactive_date       TEXT DEFAULT NULL,
    duo_games_progress        INTEGER NOT NULL DEFAULT 0,
    base_overall              INTEGER NOT NULL DEFAULT 76,
    base_potential            INTEGER NOT NULL DEFAULT 79,
    memories_json             TEXT NOT NULL DEFAULT '[]',
    created_at                TEXT NOT NULL,
    updated_at                TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE,
    UNIQUE (career_id, character_key)
);

CREATE TABLE IF NOT EXISTS character_chat_messages (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id        INTEGER NOT NULL,
    relationship_id  INTEGER NOT NULL,
    sender           TEXT NOT NULL,
    content          TEXT NOT NULL,
    powered_by       TEXT NOT NULL DEFAULT 'local',
    is_read          INTEGER NOT NULL DEFAULT 1,
    event_date       TEXT DEFAULT NULL,
    created_at       TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (relationship_id) REFERENCES character_relationships(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS player_skins (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id    INTEGER NOT NULL,
    player_id    INTEGER NOT NULL,
    skin_id      TEXT NOT NULL,
    legend_name  TEXT NOT NULL,
    is_equipped  INTEGER NOT NULL DEFAULT 0,
    purchased_at TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE CASCADE,
    UNIQUE (career_id, player_id, skin_id)
);

CREATE INDEX IF NOT EXISTS idx_char_rel_career ON character_relationships(career_id, character_key);
CREATE INDEX IF NOT EXISTS idx_char_chat_rel ON character_chat_messages(relationship_id, id DESC);
CREATE INDEX IF NOT EXISTS idx_player_skins_player ON player_skins(career_id, player_id, legend_name);

CREATE TABLE IF NOT EXISTS season_awards (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id        INTEGER NOT NULL,
    split_key        TEXT NOT NULL,
    split_label      TEXT NOT NULL,
    year             INTEGER NOT NULL,
    half             INTEGER NOT NULL DEFAULT 1,
    award_type       TEXT NOT NULL DEFAULT 'top20',
    rank_num         INTEGER NOT NULL DEFAULT 1,
    player_id        INTEGER,
    partner_id       INTEGER DEFAULT NULL,
    player_name      TEXT NOT NULL,
    region           TEXT NOT NULL DEFAULT 'BRZ',
    org_name         TEXT DEFAULT NULL,
    org_tag          TEXT DEFAULT NULL,
    main_legend      TEXT NOT NULL DEFAULT 'Bödvar',
    equipped_skin_id TEXT DEFAULT NULL,
    overall          INTEGER NOT NULL DEFAULT 75,
    peak_elo_1v1     INTEGER NOT NULL DEFAULT 1500,
    peak_elo_2v2     INTEGER NOT NULL DEFAULT 1500,
    titles_won       INTEGER NOT NULL DEFAULT 0,
    top8_finishes    INTEGER NOT NULL DEFAULT 0,
    rating_score     REAL NOT NULL DEFAULT 1.00,
    highlight_text   TEXT NOT NULL DEFAULT '',
    created_at       TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (player_id) REFERENCES players(id) ON DELETE SET NULL
);

CREATE INDEX IF NOT EXISTS idx_season_awards_split ON season_awards(career_id, split_key, award_type, rank_num);
CREATE INDEX IF NOT EXISTS idx_season_awards_player ON season_awards(career_id, player_id, id DESC);

CREATE TABLE IF NOT EXISTS rivalries (
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id         INTEGER NOT NULL,
    opponent_id       INTEGER NOT NULL,
    mode              TEXT NOT NULL DEFAULT '1v1',
    meetings_total    INTEGER NOT NULL DEFAULT 0,
    camp_meetings     INTEGER NOT NULL DEFAULT 0,
    decisive_meetings INTEGER NOT NULL DEFAULT 0,
    user_wins         INTEGER NOT NULL DEFAULT 0,
    opp_wins          INTEGER NOT NULL DEFAULT 0,
    intensity         INTEGER NOT NULL DEFAULT 0,
    is_official       INTEGER NOT NULL DEFAULT 0,
    rivalry_title     TEXT DEFAULT NULL,
    last_meeting_date TEXT DEFAULT NULL,
    created_at        TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE,
    FOREIGN KEY (opponent_id) REFERENCES players(id) ON DELETE CASCADE,
    UNIQUE (career_id, opponent_id, mode)
);

CREATE TABLE IF NOT EXISTS career_hall_of_fame (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id    INTEGER NOT NULL,
    year         INTEGER NOT NULL,
    event_date   TEXT NOT NULL,
    category     TEXT NOT NULL,
    title        TEXT NOT NULL,
    subtitle     TEXT NOT NULL DEFAULT '',
    player_id    INTEGER DEFAULT NULL,
    player_name  TEXT DEFAULT NULL,
    region       TEXT DEFAULT NULL,
    meta_era     TEXT DEFAULT NULL,
    extra_json   TEXT NOT NULL DEFAULT '{}',
    created_at   TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS press_conferences (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id       INTEGER NOT NULL,
    tournament_id   INTEGER DEFAULT NULL,
    tournament_name TEXT NOT NULL,
    placement       INTEGER NOT NULL DEFAULT 1,
    rival_id        INTEGER DEFAULT NULL,
    rival_name      TEXT DEFAULT NULL,
    question        TEXT NOT NULL,
    options_json    TEXT NOT NULL DEFAULT '[]',
    chosen_style    TEXT DEFAULT NULL,
    outcome_text    TEXT DEFAULT NULL,
    event_date      TEXT NOT NULL,
    created_at      TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS creator_profiles (
    career_id               INTEGER PRIMARY KEY,
    channel_name            TEXT NOT NULL DEFAULT '',
    yt_subs                 INTEGER NOT NULL DEFAULT 0,
    yt_total_views          INTEGER NOT NULL DEFAULT 0,
    yt_monetized            INTEGER NOT NULL DEFAULT 0,
    yt_adsense_total        REAL NOT NULL DEFAULT 0.0,
    twitch_followers        INTEGER NOT NULL DEFAULT 0,
    twitch_subs             INTEGER NOT NULL DEFAULT 0,
    twitch_avg_viewers      INTEGER NOT NULL DEFAULT 0,
    twitch_revenue_total    REAL NOT NULL DEFAULT 0.0,
    discord_created         INTEGER NOT NULL DEFAULT 0,
    discord_name            TEXT DEFAULT NULL,
    discord_members         INTEGER NOT NULL DEFAULT 0,
    discord_level           INTEGER NOT NULL DEFAULT 1,
    discord_last_event_date TEXT DEFAULT NULL,
    mic_cam_level           INTEGER NOT NULL DEFAULT 1,
    editor_level            INTEGER NOT NULL DEFAULT 0,
    clips_level             INTEGER NOT NULL DEFAULT 0,
    videos_today            INTEGER NOT NULL DEFAULT 0,
    streams_today           INTEGER NOT NULL DEFAULT 0,
    last_action_date        TEXT DEFAULT NULL,
    milestones_json         TEXT NOT NULL DEFAULT '[]',
    created_at              TEXT NOT NULL,
    updated_at              TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS creator_posts (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    career_id        INTEGER NOT NULL,
    platform         TEXT NOT NULL,
    content_type     TEXT NOT NULL,
    title            TEXT NOT NULL,
    views            INTEGER NOT NULL DEFAULT 0,
    peak_viewers     INTEGER NOT NULL DEFAULT 0,
    subs_gained      INTEGER NOT NULL DEFAULT 0,
    followers_gained INTEGER NOT NULL DEFAULT 0,
    adsense_earned   REAL NOT NULL DEFAULT 0.0,
    view_rev_earned  REAL NOT NULL DEFAULT 0.0,
    donates_earned   REAL NOT NULL DEFAULT 0.0,
    viral_tag        TEXT DEFAULT NULL,
    event_date       TEXT NOT NULL,
    created_at       TEXT NOT NULL,
    FOREIGN KEY (career_id) REFERENCES careers(id) ON DELETE CASCADE
);

CREATE INDEX IF NOT EXISTS idx_rivalries_career ON rivalries(career_id, is_official DESC, intensity DESC);
CREATE INDEX IF NOT EXISTS idx_hall_of_fame_career ON career_hall_of_fame(career_id, year DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_press_conf_career ON press_conferences(career_id, chosen_style, id DESC);
CREATE INDEX IF NOT EXISTS idx_creator_posts_career ON creator_posts(career_id, id DESC);

CREATE INDEX IF NOT EXISTS idx_players_career_elo1 ON players(career_id, elo_1v1 DESC);
CREATE INDEX IF NOT EXISTS idx_players_career_region_elo ON players(career_id, region, elo_1v1 DESC);
CREATE INDEX IF NOT EXISTS idx_players_career_name ON players(career_id, name);
CREATE INDEX IF NOT EXISTS idx_duos_career ON duos(career_id, is_active);
CREATE INDEX IF NOT EXISTS idx_tournaments_career_week ON tournaments(career_id, season, week);
CREATE INDEX IF NOT EXISTS idx_series_tournament ON series(tournament_id);
CREATE INDEX IF NOT EXISTS idx_series_career_user ON series(career_id, involves_user, status);
CREATE INDEX IF NOT EXISTS idx_games_series ON games(series_id);
CREATE INDEX IF NOT EXISTS idx_elo_history_player ON elo_history(player_id, mode);
CREATE INDEX IF NOT EXISTS idx_inbox_career ON inbox_messages(career_id, status);
