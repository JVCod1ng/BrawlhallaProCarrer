export interface LegendXpInfo {
  legend_name: string;
  portrait_url: string;
  xp: number;
  level: number;
  xp_into_level: number;
  xp_to_next: number;
  progress_pct: number;
  games_played: number;
  wins: number;
  proficiency_bonus: number;
}

export interface ChampionBadges {
  bcx_1v1: number;
  bcx_2v2: number;
  midseason_1v1: number;
  midseason_2v2: number;
}

export interface WeaponTierDetail {
  name: string;
  tier: string;
  pick_pct: number;
  win_pct: number;
  games: number;
}

export interface WeaponTierGroup {
  tier: string;
  color: string;
  score: number;
  weapons: string[];
  weapons_detail?: WeaponTierDetail[];
}

export interface CompSynergyInfo {
  legend_a: string;
  legend_b: string;
  legend_c?: string;
  legend_a_portrait: string;
  legend_b_portrait: string;
  legend_c_portrait?: string;
  weapons_a: Array<{ name: string; tier: string; color: string }>;
  weapons_b: Array<{ name: string; tier: string; color: string }>;
  weapons_c?: Array<{ name: string; tier: string; color: string }>;
  meta_score: number;
  comp_tier: string;
  label: string;
  color: string;
  best_pair: string;
  worst_pair: string;
  pairs: Array<{ w1: string; w2: string; delta: number; note: string }>;
  comp_synergy?: number;
  games_played?: number;
  trained_sessions?: number;
}

export interface SavedCompInfo {
  legend_a: string;
  legend_b: string;
  comp_synergy: number;
  games_played: number;
  trained_sessions: number;
  comp_tier: string;
  meta_score: number;
  color: string;
}

export interface RematchInfo {
  eligible: boolean;
  status: string;
  ai_offered: boolean;
  can_request: boolean;
  rematch_series_id: number | null;
  is_rematch: boolean;
}

export interface NextRankedResetInfo {
  date: string;
  date_label: string;
  label: string;
  days_until: number;
}

export interface FriendItem {
  id: number;
  player_id: number;
  name: string;
  tagged_name: string;
  region: string;
  effective_region?: string;
  same_server?: boolean;
  main_legend: string;
  legend_portrait: string;
  overall: number;
  elo_1v1: number;
  org_name?: string | null;
  org_color?: string | null;
  rank_info?: RankTierInfo;
  is_gold_name?: boolean;
  main_legend_level?: number;
  champion_badges?: ChampionBadges;
  friendship_level: number;
  games_played_together: number;
  is_online: boolean;
  is_online_today?: boolean;
  status_text?: string;
  wants_2v2_today: boolean;
  is_zattana?: boolean;
  character_key?: string | null;
  unread_chat_count?: number;
  is_dating?: boolean;
  relationship_stage?: string | null;
  secret_potential_unlocked?: boolean;
  duo_with_user?: {
    id: number;
    elo_2v2: number;
    md10_games: number;
    md10_completed: boolean;
    is_camp_duo: boolean;
    chemistry: number;
  } | null;
}

export interface SeriesBoxScoreEntry {
  player_id: number;
  name: string;
  side: number;
  is_user: boolean;
  legend: string;
  damage_dealt: number;
  damage_taken: number;
  kos: number;
  falls: number;
}

export interface PostMatch2v2IndividualEntry {
  player_id: number;
  name: string;
  side: number;
  is_user: boolean;
  elo_before: number;
  elo_after: number;
  delta: number;
}

export interface SpamRankedMatchItem {
  index: number;
  series_id: number;
  won: boolean;
  opponent_id: number | null;
  opponent_label: string;
  opponent_elo: number;
  opponent_legend: string;
  opponent_portrait: string;
  user_legend: string;
  map_name: string;
  stocks_remaining: number;
  damage_dealt: number;
  damage_taken: number;
  kos: number;
  falls: number;
  elo_delta: number;
  md10_games?: number | null;
  md10_just_completed?: boolean;
  player_stats?: SeriesBoxScoreEntry[];
  post_match_2v2_individual?: PostMatch2v2IndividualEntry[] | null;
  user_ind2_after?: number | null;
  user_ind2_delta?: number | null;
}

export interface SpamRankedSessionResult {
  ok: boolean;
  mode: "1v1" | "2v2" | "3v3";
  team_name?: string | null;
  games_played: number;
  wins: number;
  losses: number;
  elo_before: number;
  elo_after: number;
  total_elo_delta: number;
  ind2_before?: number | null;
  ind2_after?: number | null;
  ind2_delta?: number | null;
  total_damage_dealt: number;
  total_damage_taken: number;
  total_kos: number;
  total_falls: number;
  legend_xp?: LegendXpInfo | null;
  matches: SpamRankedMatchItem[];
}

export interface RankedOverviewData {
  career: {
    id: number;
    season: number;
    week: number;
    current_date?: string;
    date_compact?: string;
    date_long?: string;
    region: string;
    energy: number;
    ranked_matches_this_week: number;
    ranked_matches_limit: number;
    ranked_split?: number;
    md10_1v1_games?: number;
    md10_1v1_completed?: boolean;
    next_ranked_reset?: NextRankedResetInfo;
  };
  user_1v1: {
    id: number;
    name: string;
    tagged_name: string;
    equipped_title?: string | null;
    main_legend: string;
    legend_portrait: string;
    overall: number;
    elo_1v1: number;
    peak_elo_1v1: number;
    wins_1v1: number;
    losses_1v1: number;
    regional_rank_1v1: number;
    global_rank_1v1: number;
    md10_games?: number;
    md10_completed?: boolean;
    rank_info: RankTierInfo;
    main_legend_xp: LegendXpInfo;
    account_level?: number;
    main_legend_level?: number;
    is_gold_name?: boolean;
    champion_badges?: ChampionBadges;
    valhallan_progress: {
      elo: number;
      elo_target: number;
      wins: number;
      wins_target: number;
      regional_rank: number;
      rank_target: number;
      is_valhallan: boolean;
    };
  };
  active_duo: (ActiveDuo & {
    user_legend_2v2?: string;
    partner_legend_2v2?: string;
    user_legend_2v2_xp?: LegendXpInfo;
    comp?: CompSynergyInfo;
    is_camp_duo?: boolean;
  }) | null;
  user_2v2_duos?: Array<
    ActiveDuo & {
      user_legend_2v2?: string;
      partner_legend_2v2?: string;
      user_legend_2v2_xp?: LegendXpInfo;
      comp?: CompSynergyInfo;
      is_camp_duo?: boolean;
    }
  >;
  active_trio?: any | null;
  user_3v3_trios?: any[];
  active_ranked_series: Array<SeriesSummary & { user_side: number; user_won: boolean | null }>;
  legend_xp_list: LegendXpInfo[];
  recent_ranked: Array<
    SeriesSummary & {
      user_side: number;
      user_won: boolean | null;
      is_rematch?: number;
      rematch_status?: string;
      rematch_series_id?: number | null;
      completed_at?: string | null;
    }
  >;
}

export interface LegendInfo {
  hero_id: number;
  name: string;
  weapon1: string;
  weapon2: string;
  strength: number;
  dexterity: number;
  defense: number;
  speed: number;
  portrait_file: string;
  portrait_url: string;
}

export interface RankTierInfo {
  tier: string;
  tier_pt: string;
  sub_roman: string;
  sub_num: number;
  color: string;
  banner_url: string;
  icon_url: string;
  chain_count: number;
}

export interface MetaData {
  legends: LegendInfo[];
  weapons: string[];
  maps_1v1: string[];
  maps_2v2: string[];
  archetypes: string[];
  regions: string[];
  default_replays_dir: string;
  steam_uri: string;
  master_db_players?: number;
  master_db_teams_2v2?: number;
  master_db_synced_at?: string | null;
  app_version?: string;
}

export interface BotDifficultyInfo {
  difficulty: "Easy" | "Medium" | "Hard" | "Extreme" | "Chosen";
  tier_label: string;
  color: string;
  effective_ovr: number;
}

export interface CareerSummary {
  id: number;
  name: string;
  region: string;
  season: number;
  week: number;
  max_weeks: number;
  current_date?: string;
  date_short?: string;
  date_compact?: string;
  date_long?: string;
  day_of_year?: number;
  days_in_year?: number;
  replays_dir: string;
  cash: number;
  fanbase: number;
  reputation: number;
  energy: number;
  daily_energy_recovery?: number;
  zattana_org_energy_buff?: boolean;
  morale: number;
  training_done_this_week: number;
  ranked_matches_this_week: number;
  ranked_matches_limit?: number;
  ranked_split?: number;
  md10_1v1_games?: number;
  md10_1v1_completed?: boolean;
  next_ranked_reset?: NextRankedResetInfo;
  bootcamp_region?: string | null;
  bootcamp_weeks_remaining?: number;
  active_region?: string;
  player_name?: string;
  main_legend?: string;
  legend_portrait?: string;
  rank_info?: RankTierInfo;
  overall?: number;
  potential?: number;
  elo_1v1?: number;
  elo_2v2?: number;
  titles_1v1?: number;
  titles_2v2?: number;
  org_name?: string | null;
  org_color?: string | null;
  updated_at?: string;
}

export interface Player {
  id: number;
  career_id: number;
  organization_id: number | null;
  brawlhalla_id?: number | null;
  org_name?: string | null;
  org_tier?: number | null;
  org_color?: string | null;
  name: string;
  tagged_name?: string;
  is_user: number;
  is_retired_legend: number;
  region: string;
  effective_region?: string;
  same_server?: boolean;
  main_legend: string;
  secondary_legend: string;
  legend_portrait?: string;
  weapon1: string;
  weapon2: string;
  weapon3?: string | null;
  archetype: string;
  overall: number;
  potential: number;
  elo_1v1: number;
  peak_elo_1v1?: number;
  elo_2v2: number;
  peak_elo_2v2?: number;
  api_tier?: string | null;
  circuit_points_1v1: number;
  circuit_points_2v2: number;
  neutral: number;
  punish: number;
  edgeguard: number;
  mental: number;
  teamplay: number;
  form: number;
  wins_1v1: number;
  losses_1v1: number;
  wins_2v2: number;
  losses_2v2: number;
  titles_1v1: number;
  titles_2v2: number;
  earnings: number;
  pr_score_1v1?: number;
  pr_score_2v2?: number;
  pr_rank_region_1v1?: number;
  rank?: number;
  global_rank_1v1?: number;
  regional_rank_1v1?: number;
  total_players?: number;
  bot_difficulty?: BotDifficultyInfo;
  bot_setup?: BotDifficultyInfo;
  rank_info?: RankTierInfo;
  likely_accepts?: boolean;
  interest_score?: number;
  same_org?: boolean;
  bootcamp_region?: string | null;
  bootcamp_weeks_remaining?: number;
  match_legend?: string;
  account_level?: number;
  main_legend_level?: number;
  secondary_legend_level?: number;
  is_gold_name?: boolean;
  champion_badges?: ChampionBadges;
  equipped_title?: string | null;
  equipped_skin_id?: string | null;
  equipped_skin_name?: string | null;
  equipped_skin_category?: string | null;
  equipped_skin_origin?: string | null;
  md10_1v1_games?: number;
  md10_1v1_completed?: boolean;
  main_legend_xp?: LegendXpInfo;
  legend_xp?: LegendXpInfo;
  stat_xp?: {
    neutral: number;
    punish: number;
    edgeguard: number;
    mental: number;
    teamplay: number;
  };
  age?: number;
  is_newgen?: number;
  spawned_year?: number | null;
  lan_factor?: number;
  lan_badge?: {
    label: string;
    short: string;
    color: string;
    value: number;
  };
  career_phase?: "prime" | "normal" | "slump" | string;
  phase_weeks_left?: number;
  career_phase_info?: {
    phase: string;
    label: string;
    emoji: string;
    color: string;
    weeks_left?: number;
  };
}

export interface ActiveDuo {
  id: number;
  team_name: string;
  region?: string;
  chemistry: number;
  elo_2v2: number;
  peak_elo_2v2?: number;
  circuit_points: number;
  wins: number;
  losses: number;
  md10_games: number;
  md10_completed: boolean;
  same_org?: boolean;
  rank_2v2?: number | null;
  rank_info?: RankTierInfo;
  partner: Player;
  partner_bot_difficulty: BotDifficultyInfo;
  chemistry_bot_bonus: number;
  user_legend_2v2?: string;
  partner_legend_2v2?: string;
  user_legend_2v2_xp?: LegendXpInfo;
  comp?: CompSynergyInfo;
  saved_comps?: SavedCompInfo[];
}

export interface UserDuoStatus {
  team_name: string;
  partner_name: string;
  elo_2v2: number;
  peak_elo_2v2: number;
  wins: number;
  losses: number;
  chemistry: number;
  md10_games: number;
  md10_completed: boolean;
  rank_2v2: number | null;
  rank_info: RankTierInfo;
}

export interface Contract {
  id: number;
  organization_id: number;
  org_name: string;
  org_tier: number;
  org_color: string;
  weekly_salary: number;
  signing_bonus: number;
  prize_cut_pct: number;
  training_bonus_pct: number;
  weeks_total: number;
  weeks_remaining: number;
  goal_description: string;
  status: string;
}

export interface Sponsor {
  id: number;
  name: string;
  category: string;
  tier: number;
  weekly_payout: number;
  podium_bonus: number;
  min_fanbase: number;
  weeks_remaining: number;
  is_active: number;
}

export interface Upgrade {
  id: number;
  code: string;
  name: string;
  category: string;
  description: string;
  cost: number;
  effect_type: string;
  effect_value: number;
  purchased: number;
  purchased_week: number | null;
}

export interface SeriesSummary {
  id: number;
  tournament_id: number | null;
  tournament_name?: string | null;
  tournament_tier?: string | null;
  tournament_format?: string | null;
  tournament_banner?: string | null;
  tournament_bracket_size?: number | null;
  mode: "1v1" | "2v2";
  bracket_section: string;
  round_num: number;
  match_order: number;
  round_label: string;
  best_of: number;
  entry1_id?: number | null;
  entry2_id?: number | null;
  entry1_name?: string;
  entry1_seed?: number | null;
  entry1_rank_icon?: string | null;
  entry2_name?: string;
  entry2_seed?: number | null;
  entry2_rank_icon?: string | null;
  score1: number;
  score2: number;
  winner_side: number | null;
  status: string;
  involves_user: number;
  elo_delta_user?: number;
  opponent_label?: string;
  opponent_overall?: number;
  opponent_bot_difficulty?: string;
  opponent_portrait?: string;
}

export interface MapStrikeState {
  game_number: number;
  phase: "strike_1_2_1" | "counterpick";
  pool: string[];
  banned: string[];
  picked_map: string | null;
  turn: string;
  user_action: "strike" | "pick";
  strikes_remaining: number;
  log: string[];
}

export interface GameRecord {
  id: number;
  series_id: number;
  game_number: number;
  map_name: string;
  winner_side: number;
  stocks_remaining: number;
  duration_seconds: number;
  p1_a_legend?: string | null;
  p1_b_legend?: string | null;
  p2_a_legend?: string | null;
  p2_b_legend?: string | null;
  user_damage_dealt?: number | null;
  user_damage_taken?: number | null;
  user_kos?: number | null;
  user_falls?: number | null;
  user_suicides?: number | null;
  opp_damage_dealt?: number | null;
  player_stats?: SeriesBoxScoreEntry[];
  source: string;
  replay_file?: string | null;
  mode?: string;
  round_label?: string;
  tournament_name?: string | null;
}

export interface Tournament {
  id: number;
  season: number;
  week: number;
  event_date?: string | null;
  name: string;
  tier: string;
  mode: "1v1" | "2v2" | "3v3";
  format: "single_elimination" | "double_elimination";
  region: string;
  banner_image?: string | null;
  bracket_size?: number;
  total_players_count?: number;
  prize_pool: number;
  points_pool: number;
  best_of_early: number;
  best_of_finals: number;
  game_mode_variant?: string;
  edition_number?: number;
  series_key?: string | null;
  status: string;
  winner_name?: string | null;
}

export interface RoundSummary {
  section: string;
  round_num: number;
  round_label: string;
  phase_seq?: number;
  match_count: number;
  completed_count: number;
  ready_count?: number;
  pending_count?: number;
  status?: "completed" | "live" | "upcoming";
  user_in_round: boolean;
}

export interface PhaseTimelineItem {
  phase_seq: number;
  label: string;
  match_count: number;
  completed_count: number;
  ready_count: number;
  status: "completed" | "live" | "upcoming";
  user_in_phase: boolean;
}

export interface TournamentBracketResponse {
  tournament: Tournament;
  view: string;
  rounds_summary: RoundSummary[];
  phases_timeline?: PhaseTimelineItem[];
  phase_progress?: {
    current_phase: number;
    total_phases: number;
    current_phase_label: string;
    live_matches_count: number;
    completed_matches_count: number;
    total_matches_count: number;
    progress_pct: number;
    can_advance_phase: boolean;
    user_eliminated: boolean;
    bcx_finals_locked?: boolean;
    bcx_unlock_date?: string | null;
  };
  user_entry: {
    id: number;
    seed: number;
    entry_name: string;
    player_id?: number | null;
    rank_icon?: string | null;
    final_placement: number | null;
    placement_label?: string | null;
    earned_title?: string | null;
    earned_title_color?: string | null;
    prize_won: number;
    points_won: number;
    active_series_id: number | null;
    current_round_label: string | null;
    current_phase_seq?: number | null;
  } | null;
  user_active_series?: {
    series_id: number;
    round_label: string;
    bracket_section: string;
    best_of: number;
    score1: number;
    score2: number;
    user_name: string;
    user_seed: number;
    user_rank_icon?: string | null;
    user_portrait?: string | null;
    opponent_name: string;
    opponent_seed?: number | null;
    opponent_ovr?: number | null;
    opponent_portrait?: string | null;
    opponent_rank_icon?: string | null;
    bcx_locked?: boolean;
    bcx_unlock_date?: string | null;
  } | null;
  podium?: Array<{
    id: number;
    player_id?: number | null;
    entry_name: string;
    seed: number;
    placement: number;
    prize_won: number;
    points_won: number;
    earned_title?: string | null;
    earned_title_color?: string | null;
    legend_portrait?: string | null;
    rank_icon?: string | null;
  }>;
  series: Array<
    SeriesSummary & {
      phase_seq?: number;
      entry1_portrait?: string | null;
      entry2_portrait?: string | null;
      entry1_ovr?: number | null;
      entry2_ovr?: number | null;
    }
  >;
  entries: Array<{
    id: number;
    seed: number;
    player_id?: number | null;
    entry_name: string;
    rank_icon?: string | null;
    legend_portrait?: string | null;
    overall?: number | null;
    final_placement: number | null;
    placement_label?: string;
    earned_title?: string | null;
    earned_title_color?: string | null;
    prize_won: number;
    points_won: number;
  }>;
  total_entries: number;
  entries_page: number;
  entries_page_size: number;
  total_entries_pages: number;
}

export interface ScheduleEvent {
  event_key?: string;
  date?: string;
  date_label?: string;
  date_compact?: string;
  weekday_short?: string;
  month?: number;
  day?: number;
  year?: number;
  days_until?: number;
  is_today?: boolean;
  season: number;
  week: number;
  name: string;
  base_name?: string;
  tier: string;
  variant?: string;
  modes?: string[];
  edition_number?: number;
  series_key?: string;
  format: string;
  scope: string;
  region?: string;
  banner_image?: string;
  size_1v1?: number;
  size_2v2_duos?: number;
  players_2v2?: number;
  prize_1v1: number;
  prize_2v2: number;
  points: number;
  description?: string;
}

export interface CalendarEventModeStatus {
  mode: "1v1" | "2v2";
  status: "scheduled" | "invite_pending" | "in_progress" | "completed" | "declined" | "missed";
  tournament_id: number | null;
  winner_name: string | null;
  user_placement: number | null;
  active_series_id: number | null;
  invite_id: number | null;
}

export interface CalendarEvent extends ScheduleEvent {
  event_key: string;
  date: string;
  date_label: string;
  date_compact: string;
  month: number;
  day: number;
  year: number;
  status: "scheduled" | "invite_pending" | "in_progress" | "completed" | "declined" | "missed";
  days_until: number;
  is_today: boolean;
  tournament_id: number | null;
  active_series_id: number | null;
  winner_name: string | null;
  user_placement: number | null;
  mode_statuses: CalendarEventModeStatus[];
}

export interface CalendarDayCell {
  date: string;
  day: number;
  month: number;
  year: number;
  weekday: number;
  weekday_short: string;
  date_long: string;
  date_short: string;
  in_month: boolean;
  is_today: boolean;
  is_past: boolean;
  is_monday_settlement: boolean;
  in_bootcamp: boolean;
  bootcamp_region: string | null;
  events: CalendarEvent[];
}

export interface CalendarMonthSummary {
  month: number;
  name: string;
  short: string;
  event_count: number;
  has_bcx: boolean;
  has_lan: boolean;
  has_seasonal: boolean;
  has_special: boolean;
  has_org_cup: boolean;
  is_current_month: boolean;
}

export interface CalendarData {
  current_date: string;
  current_date_long: string;
  current_date_compact: string;
  current_year: number;
  current_month: number;
  season: number;
  week: number;
  day_of_year: number;
  days_in_year: number;
  region: string;
  active_region: string;
  bootcamp_region: string | null;
  bootcamp_weeks_remaining: number;
  view_year: number;
  view_month: number;
  view_month_name: string;
  pending_invites_count: number;
  months_summary: CalendarMonthSummary[];
  days: CalendarDayCell[];
  month_events: CalendarEvent[];
  annual_roadmap: CalendarEvent[];
  upcoming_events: ScheduleEvent[];
  roadmap_banner: string;
}

export interface AdvanceDayResult {
  ok: boolean;
  current_date: string;
  date_label: string;
  date_long: string;
  season: number;
  week: number;
  days_advanced: number;
  mondays_settled: number;
  stopped_reason: string;
  season_rolled: boolean;
  weekly_income: number;
  org_net?: number;
  ranked_reset?: {
    split_number: number;
    label: string;
    old_elo_1v1: number;
    new_elo_1v1: number;
  } | null;
  launched_tournaments: number[];
  tournament_invites_sent?: Array<{
    message_id: number;
    mode: string;
    name: string;
    region: string;
    event_date?: string;
  }>;
}

export interface Trophy {
  id: number;
  season: number;
  week: number;
  tournament_name: string;
  mode: string;
  tier: string;
  placement: number;
  partner_name?: string | null;
  prize_won: number;
}

export interface NewsItem {
  id: number;
  season: number;
  week: number;
  event_date?: string | null;
  headline: string;
  summary: string;
  tag: string;
}

export interface InboxMessage {
  id: number;
  season: number;
  week: number;
  event_date?: string | null;
  category: string;
  title: string;
  body: string;
  payload: Record<string, any>;
  status: string;
  expires_week?: number | null;
}

export interface ParsedReplayData {
  filename: string;
  patch_version?: string | null;
  map_name: string;
  starting_stocks: number;
  duration_seconds: number;
  entities: Array<{
    entity_id: number;
    name: string;
    team: number;
    hero_id: number;
    legend_name: string;
    is_bot: boolean;
    deaths: number;
    stocks_remaining: number;
    placement: number | null;
  }>;
  winner_names: string[];
  winner_stocks_remaining: number;
  partial: boolean;
  note?: string | null;
}

export interface PressConferenceData {
  id: number;
  career_id: number;
  tournament_id?: number | null;
  tournament_name: string;
  tier: string;
  placement?: number | null;
  trigger_kind: string;
  rival_id?: number | null;
  rival_name?: string | null;
  question: string;
  options: Array<{
    style: "humble" | "confident" | "trashtalk";
    label: string;
    quote: string;
    effects_hint?: string;
  }>;
  event_date?: string | null;
}

export interface CrewFighterState {
  player_id: number;
  name: string;
  tagged_name?: string;
  region?: string;
  legend: string;
  overall: number;
  stocks: number;
  max_stocks?: number;
  eliminated: boolean;
  kos_earned?: number;
  bouts_won?: number;
  slot?: number;
  portrait?: string | null;
  is_user?: boolean;
}

export interface CrewState {
  mode: "survival_crew_battle";
  bout_number: number;
  side1: CrewFighterState[];
  side2: CrewFighterState[];
  active_idx1: number;
  active_idx2: number;
  stocks_total_1: number;
  stocks_total_2: number;
  can_reorder: boolean;
  bouts_log: Array<{
    bout: number;
    map_name: string;
    p1_id: number;
    p1_name: string;
    p1_legend?: string;
    p1_start_stocks: number;
    p2_id: number;
    p2_name: string;
    p2_legend?: string;
    p2_start_stocks: number;
    winner_side: number;
    winner_name: string;
    winner_stocks_left: number;
    eliminated_name: string;
  }>;
}

export interface DashboardData {
  career: CareerSummary;
  user: Player;
  active_duo: ActiveDuo | null;
  duo_interactions?: any;
  secret_bond?: {
    character_key?: string;
    player_id: number;
    name: string;
    main_legend: string;
    equipped_skin_id?: string | null;
    legend_portrait: string;
    overall: number;
    potential?: number;
    relationship_stage: string;
    affinity: number;
    is_dating: boolean;
    secret_potential_unlocked: boolean;
    org_energy_buff: boolean;
    org_energy_bonus: number;
    unread_count?: number;
  } | null;
  secret_bonds?: Array<{
    character_key: string;
    player_id: number;
    name: string;
    main_legend: string;
    equipped_skin_id?: string | null;
    legend_portrait: string;
    overall: number;
    potential?: number;
    relationship_stage: string;
    affinity: number;
    is_dating: boolean;
    secret_potential_unlocked: boolean;
    org_energy_buff: boolean;
    org_energy_bonus: number;
    unread_count: number;
  }>;
  active_contract: Contract | null;
  active_sponsors: Sponsor[];
  active_series: SeriesSummary[];
  week_tournaments: Tournament[];
  pending_camp_invites?: InboxMessage[];
  legend_xp_list?: LegendXpInfo[];
  schedule: ScheduleEvent[];
  upcoming_events?: ScheduleEvent[];
  next_event: ScheduleEvent | null;
  unread_inbox: number;
  news: NewsItem[];
  elo_history_1v1: Array<{ season: number; week: number; event_date?: string | null; elo_after: number }>;
  elo_history_2v2: Array<{ season: number; week: number; event_date?: string | null; elo_after: number }>;
  trophies: Trophy[];
  friends?: FriendItem[];
  next_ranked_reset?: NextRankedResetInfo;
  pending_press_conference?: PressConferenceData | null;
  watcher: {
    watching: boolean;
    replays_dir: string;
    directory_exists: boolean;
    replay_files_count: number;
  };
}

export interface MatchdayBriefing {
  series: SeriesSummary;
  is_tournament: boolean;
  map_strike: MapStrikeState | null;
  crew_state?: CrewState | null;
  user_side: number;
  user_duo_md10?: {
    team_name: string;
    elo_2v2: number;
    md10_games: number;
    md10_completed: boolean;
  } | null;
  rematch?: RematchInfo;
  side1: { players: Player[]; chemistry: number | null; same_org?: boolean; comp?: CompSynergyInfo | null };
  side2: { players: Player[]; chemistry: number | null; same_org?: boolean; comp?: CompSynergyInfo | null };
  games: GameRecord[];
  series_box_score?: SeriesBoxScoreEntry[];
  post_match_2v2_individual?: PostMatch2v2IndividualEntry[] | null;
  h2h: { user_wins: number; opp_wins: number };
  is_lan_stage?: boolean;
  rivalry?: {
    opponent_id: number;
    meetings_total: number;
    camp_meetings: number;
    user_wins: number;
    opp_wins: number;
    intensity: number;
    is_official: boolean;
    rivalry_title?: string | null;
    last_meeting_date?: string | null;
  } | null;
  room_setup: {
    mode_label: string;
    rules: string;
    game_mode_variant?: string;
    best_of: number;
    next_game_number: number;
    suggested_map: string;
    steam_uri: string;
    bots: Array<{
      role: string;
      team_color: string;
      player_name: string;
      legend: string;
      legend_portrait?: string;
      overall: number;
      difficulty: string;
      difficulty_color: string;
      note: string;
    }>;
  };
}
