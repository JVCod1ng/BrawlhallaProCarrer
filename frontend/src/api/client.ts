import type {
  AdvanceDayResult,
  CalendarData,
  CareerSummary,
  CompSynergyInfo,
  DashboardData,
  InboxMessage,
  MapStrikeState,
  MatchdayBriefing,
  MetaData,
  ParsedReplayData,
  Player,
  RankedOverviewData,
  ScheduleEvent,
  Tournament,
  TournamentBracketResponse,
  UserDuoStatus,
  WeaponTierGroup,
} from "../types";

async function req<T>(url: string, options?: RequestInit): Promise<T> {
  const fetchOpts: RequestInit = {
    headers: options?.body instanceof FormData ? undefined : { "Content-Type": "application/json" },
    ...options,
  };
  const startedAt = Date.now();
  let res: Response;
  try {
    res = await fetch(url, fetchOpts);
  } catch (firstErr: any) {
    // Chromium/Edge WebView2 throws TypeError("Failed to fetch") if an idle HTTP/1.1 keep-alive
    // socket was closed right as a request was dispatched. If it failed fast (<2s), safely retry once!
    const elapsedMs = Date.now() - startedAt;
    const isNetworkErr = firstErr instanceof TypeError;
    if (isNetworkErr && elapsedMs < 2000) {
      await new Promise((r) => setTimeout(r, 350));
      try {
        res = await fetch(url, fetchOpts);
      } catch (retryErr: any) {
        let serverAlive = false;
        try {
          const hc = await fetch("/api/health", { cache: "no-store" });
          serverAlive = hc.ok;
        } catch {
          serverAlive = false;
        }
        if (!serverAlive) {
          throw new Error(
            "Conexão perdida com o servidor local do jogo. Verifique se o antivírus/Windows Defender não bloqueou o ProBrawlhallaCareer.exe e consulte data/app.log."
          );
        }
        throw new Error(
          `Falha de conexão local (${retryErr?.message || "Failed to fetch"}). Tente novamente ou consulte data/app.log.`
        );
      }
    } else {
      let serverAlive = false;
      try {
        const hc = await fetch("/api/health", { cache: "no-store" });
        serverAlive = hc.ok;
      } catch {
        serverAlive = false;
      }
      if (!serverAlive) {
        throw new Error(
          "O servidor local do jogo encerrou ou perdeu conexão durante a operação. Verifique data/app.log."
        );
      }
      throw firstErr;
    }
  }
  if (!res.ok) {
    let msg = `Erro HTTP ${res.status}`;
    try {
      const err = await res.json();
      msg = err.detail || msg;
    } catch {
      // ignore
    }
    throw new Error(msg);
  }
  return res.json();
}

export const api = {
  getMeta: () => req<MetaData>("/api/meta"),

  listCareers: () => req<CareerSummary[]>("/api/careers"),
  createCareer: (payload: {
    player_name: string;
    region: string;
    main_legend: string;
    archetype: string;
    starting_tier: string;
    replays_dir?: string;
  }) => req<{ career_id: number; career: CareerSummary }>("/api/careers", { method: "POST", body: JSON.stringify(payload) }),
  deleteCareer: (id: number) => req<{ deleted: number }>(`/api/careers/${id}`, { method: "DELETE" }),
  updateSettings: (
    id: number,
    payload: { replays_dir?: string; main_legend?: string; secondary_legend?: string }
  ) => req(`/api/careers/${id}/settings`, { method: "PATCH", body: JSON.stringify(payload) }),

  getDashboard: (id: number) => req<DashboardData>(`/api/careers/${id}/dashboard`),
  getCalendar: (id: number, year?: number, month?: number) => {
    const sp = new URLSearchParams();
    if (year) sp.set("year", String(year));
    if (month) sp.set("month", String(month));
    const qs = sp.toString();
    return req<CalendarData>(`/api/careers/${id}/calendar${qs ? `?${qs}` : ""}`);
  },
  train: (id: number, focus: string) =>
    req<{ ok: boolean; focus: string; changes: Record<string, any> }>(`/api/careers/${id}/train`, {
      method: "POST",
      body: JSON.stringify({ focus }),
    }),
  advanceDay: (
    id: number,
    payload: { days?: number; skip_to_event?: boolean; target_date?: string } = { days: 1 }
  ) =>
    req<AdvanceDayResult>(`/api/careers/${id}/advance-day`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  advanceWeek: (id: number) =>
    req<AdvanceDayResult>(`/api/careers/${id}/advance-week`, { method: "POST" }),

  importExcel: (id: number, file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ ok: boolean; imported: number; updated: number; orgs_created: number; total_parsed: number }>(
      `/api/careers/${id}/import-excel`,
      { method: "POST", body: fd }
    );
  },

  listTournaments: (id: number) =>
    req<{ tournaments: Tournament[]; schedule: ScheduleEvent[]; current_season: number; current_week: number }>(
      `/api/careers/${id}/tournaments`
    ),
  getTournament: (
    cid: number,
    tid: number,
    params?: {
      view?: "my_path" | "top16" | "round" | "live_phase" | "all";
      section?: string;
      round_num?: number;
      search?: string;
      entries_page?: number;
      entries_page_size?: number;
    }
  ) => {
    const sp = new URLSearchParams();
    if (params?.view) sp.set("view", params.view);
    if (params?.section) sp.set("section", params.section);
    if (params?.round_num !== undefined) sp.set("round_num", String(params.round_num));
    if (params?.search) sp.set("search", params.search);
    if (params?.entries_page) sp.set("entries_page", String(params.entries_page));
    if (params?.entries_page_size) sp.set("entries_page_size", String(params.entries_page_size));
    const qs = sp.toString();
    return req<TournamentBracketResponse>(`/api/careers/${cid}/tournaments/${tid}${qs ? `?${qs}` : ""}`);
  },
  advanceTournamentPhase: (cid: number, tid: number) =>
    req<{ ok: boolean; simulated_series: number; tournament_completed: boolean }>(
      `/api/careers/${cid}/tournaments/${tid}/advance-phase`,
      { method: "POST" }
    ),
  simulateTournamentRest: (cid: number, tid: number) =>
    req<{ ok: boolean; simulated_series: number; tournament_completed: boolean }>(
      `/api/careers/${cid}/tournaments/${tid}/simulate-rest`,
      { method: "POST" }
    ),
  getRankedOverview: (cid: number) => req<any>(`/api/careers/${cid}/ranked/overview`),
  startRanked: (cid: number, mode: "1v1" | "2v2" | "3v3" = "1v1", best_of: 1 | 3 = 1, partner_id?: number, trio_id?: number) =>
    req<{ series_id: number; mode: string }>(`/api/careers/${cid}/ranked`, {
      method: "POST",
      body: JSON.stringify({ mode, best_of, partner_id, trio_id }),
    }),
  spamRanked: (cid: number, payload: { mode: "1v1" | "2v2" | "3v3"; partner_id?: number; trio_id?: number; count?: number }) =>
    req<any>(`/api/careers/${cid}/ranked/spam`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  requestRematch: (cid: number, sid: number) =>
    req<{ ok: boolean; accepted: boolean; rematch_series_id: number | null; message: string }>(
      `/api/careers/${cid}/series/${sid}/rematch/request`,
      { method: "POST" }
    ),
  respondRematch: (cid: number, sid: number, accept: boolean) =>
    req<{ ok: boolean; accepted: boolean; rematch_series_id: number | null; message: string }>(
      `/api/careers/${cid}/series/${sid}/rematch/respond`,
      { method: "POST", body: JSON.stringify({ accept }) }
    ),

  getMatchday: (cid: number, sid: number) => req<MatchdayBriefing>(`/api/careers/${cid}/series/${sid}`),
  mapStrike: (cid: number, sid: number, payload: { map_name?: string; auto_random?: boolean }) =>
    req<{ ok: boolean; map_strike: MapStrikeState }>(`/api/careers/${cid}/series/${sid}/map-strike`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  simulateGame: (cid: number, sid: number) =>
    req<any>(`/api/careers/${cid}/series/${sid}/simulate-game`, { method: "POST" }),
  simulateAll: (cid: number, sid: number) =>
    req<any>(`/api/careers/${cid}/series/${sid}/simulate-all`, { method: "POST" }),
  recordGame: (cid: number, sid: number, payload: Record<string, any>) =>
    req<any>(`/api/careers/${cid}/series/${sid}/record-game`, { method: "POST", body: JSON.stringify(payload) }),

  getRankings: (
    cid: number,
    params: {
      region?: string;
      tier?: string;
      search?: string;
      retired_only?: boolean;
      newgen_only?: boolean;
      sort_by?: string;
      sort_by_2v2?: string;
      page?: number;
      page_size?: number;
    }
  ) => {
    const sp = new URLSearchParams();
    if (params.region) sp.set("region", params.region);
    if (params.tier) sp.set("tier", params.tier);
    if (params.search) sp.set("search", params.search);
    if (params.retired_only) sp.set("retired_only", "true");
    if (params.newgen_only) sp.set("newgen_only", "true");
    if (params.sort_by) sp.set("sort_by", params.sort_by);
    if (params.sort_by_2v2) sp.set("sort_by_2v2", params.sort_by_2v2);
    if (params.page) sp.set("page", String(params.page));
    if (params.page_size) sp.set("page_size", String(params.page_size));
    return req<{
      page: number;
      page_size: number;
      total_1v1: number;
      total_pages_1v1: number;
      total_2v2: number;
      total_pages_2v2: number;
      players_1v1: Player[];
      duos_2v2: any[];
      user_duo_status: UserDuoStatus | null;
    }>(`/api/careers/${cid}/rankings?${sp.toString()}`);
  },
  getHallOfFame: (cid: number, category?: string) => {
    const qs = category && category !== "ALL" ? `?category=${encodeURIComponent(category)}` : "";
    return req<any>(`/api/careers/${cid}/hall-of-fame${qs}`);
  },
  getRivalries: (cid: number, onlyOfficial = false) =>
    req<any>(`/api/careers/${cid}/rivalries?only_official=${onlyOfficial ? "true" : "false"}`),
  getOrgsRanking: (cid: number, params: { region?: string; search?: string } = {}) => {
    const sp = new URLSearchParams();
    if (params.region) sp.set("region", params.region);
    if (params.search) sp.set("search", params.search);
    const qs = sp.toString();
    return req<{ total: number; orgs: any[] }>(`/api/careers/${cid}/rankings/orgs${qs ? `?${qs}` : ""}`);
  },
  getMasteryRanking: (
    cid: number,
    params: { legend?: string; region?: string; search?: string; page?: number; page_size?: number } = {}
  ) => {
    const sp = new URLSearchParams();
    if (params.legend) sp.set("legend", params.legend);
    if (params.region) sp.set("region", params.region);
    if (params.search) sp.set("search", params.search);
    if (params.page) sp.set("page", String(params.page));
    if (params.page_size) sp.set("page_size", String(params.page_size));
    const qs = sp.toString();
    return req<{
      page: number;
      page_size: number;
      total: number;
      total_pages: number;
      legend_filter: string;
      all_legends: string[];
      entries: any[];
    }>(`/api/careers/${cid}/rankings/mastery${qs ? `?${qs}` : ""}`);
  },
  getTriosRanking: (
    cid: number,
    params: { region?: string; search?: string; sort_by?: string; page?: number; page_size?: number } = {}
  ) => {
    const sp = new URLSearchParams();
    if (params.region) sp.set("region", params.region);
    if (params.search) sp.set("search", params.search);
    if (params.sort_by) sp.set("sort_by", params.sort_by);
    if (params.page) sp.set("page", String(params.page));
    if (params.page_size) sp.set("page_size", String(params.page_size));
    const qs = sp.toString();
    return req<{
      page: number;
      page_size: number;
      total: number;
      total_pages: number;
      trios: any[];
    }>(`/api/careers/${cid}/rankings/trios${qs ? `?${qs}` : ""}`);
  },

  // Trio 3v3 Hub & Official Duo Interactions
  getTrioHub: (cid: number, params: { region?: string; search?: string } = {}) => {
    const sp = new URLSearchParams();
    if (params.region) sp.set("region", params.region);
    if (params.search) sp.set("search", params.search);
    const qs = sp.toString();
    return req<any>(`/api/careers/${cid}/trios${qs ? `?${qs}` : ""}`);
  },
  formUserTrio: (cid: number, payload: { partner1_id: number; partner2_id: number; role?: "camp" | "ranked" }) =>
    req<{ accepted: boolean; trio_id?: number; reason: string }>(`/api/careers/${cid}/trios/form`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  setTrioLegend: (cid: number, slot: "user" | "partner1" | "partner2", legend_name: string) =>
    req<{ accepted: boolean; legend?: string; reason: string }>(`/api/careers/${cid}/trios/legend`, {
      method: "POST",
      body: JSON.stringify({ slot, legend_name }),
    }),
  trainTrioComp: (cid: number) =>
    req<any>(`/api/careers/${cid}/trios/train-comp`, { method: "POST" }),
  getDuoInteractions: (cid: number) => req<any>(`/api/careers/${cid}/duos/interactions`),
  respondDuoInteraction: (cid: number, interaction_id: number, choice: string) =>
    req<{ ok: boolean; interaction_id: number; status: string; summary: string }>(
      `/api/careers/${cid}/duos/interactions/${interaction_id}/respond`,
      { method: "POST", body: JSON.stringify({ choice }) }
    ),

  getDuoHub: (cid: number, params: { region?: string; search?: string }) => {
    const sp = new URLSearchParams();
    if (params.region) sp.set("region", params.region);
    if (params.search) sp.set("search", params.search);
    return req<{
      active_duo: any;
      user_duos?: any[];
      duo_interactions?: any;
      candidates: Player[];
      weapon_tierlist: WeaponTierGroup[];
      meta_patch_label?: string;
      last_meta_patch_date?: string | null;
      brawlchemist_fetched_at?: string | null;
      top_meta_legends?: string[];
      training_done_this_week: boolean;
      energy: number;
    }>(`/api/careers/${cid}/duos?${sp.toString()}`);
  },
  refreshBrawlchemistMeta: (cid: number) =>
    req<{
      ok: boolean;
      patch_label: string;
      changes: string[];
      top_meta_legends: string[];
      pros_shifted: number;
    }>(`/api/careers/${cid}/meta/refresh-brawlchemist`, { method: "POST" }),
  inviteDuo: (cid: number, target_player_id: number, role: "camp" | "ranked" = "camp") =>
    req<{ accepted: boolean; reason: string; partner_name?: string; starting_chemistry?: number; role?: string }>(
      `/api/careers/${cid}/duos/invite`,
      { method: "POST", body: JSON.stringify({ target_player_id, role }) }
    ),

  // Player Profiles (User + ALL NPCs), Official Titles & FACEIT Friends System
  getPlayerProfile: (cid: number, player_id: number) =>
    req<any>(`/api/careers/${cid}/players/${player_id}/profile`),
  equipTitle: (cid: number, title_text: string | null) =>
    req<{ ok: boolean; equipped_title: string | null; message: string }>(`/api/careers/${cid}/profile/equip-title`, {
      method: "POST",
      body: JSON.stringify({ title_text }),
    }),
  applyHackTools: (
    cid: number,
    payload: {
      overall?: number;
      potential?: number;
      neutral?: number;
      punish?: number;
      edgeguard?: number;
      mental?: number;
      teamplay?: number;
      elo_1v1?: number;
      elo_2v2?: number;
      wins_1v1?: number;
      main_legend_level?: number;
      cash?: number;
      fanbase?: number;
      energy?: number;
      reputation?: number;
    }
  ) =>
    req<{ ok: boolean; message: string }>(`/api/careers/${cid}/profile/hacktools`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  getFriends: (cid: number) => req<{ friends: any[] }>(`/api/careers/${cid}/friends`),
  addFriend: (cid: number, target_player_id: number) =>
    req<{ accepted: boolean; reason: string }>(`/api/careers/${cid}/friends/add`, {
      method: "POST",
      body: JSON.stringify({ target_player_id }),
    }),
  removeFriend: (cid: number, target_player_id: number) =>
    req<{ ok: boolean; removed: number }>(`/api/careers/${cid}/friends/${target_player_id}`, {
      method: "DELETE",
    }),
  dismissFriendInvite: (cid: number, target_player_id: number) =>
    req<{ ok: boolean; dismissed: number }>(`/api/careers/${cid}/friends/${target_player_id}/dismiss`, {
      method: "POST",
    }),
  play2v2WithFriend: (cid: number, target_player_id: number) =>
    req<{ ok: boolean; series_id: number; mode: string }>(`/api/careers/${cid}/friends/${target_player_id}/play-2v2`, {
      method: "POST",
    }),
  setUser2v2Legend: (cid: number, legend_name: string) =>
    req<{ ok: boolean; user_legend_2v2: string; partner_legend_2v2: string; comp: CompSynergyInfo }>(
      `/api/careers/${cid}/duos/user-legend`,
      { method: "POST", body: JSON.stringify({ legend_name }) }
    ),
  requestPartner2v2Legend: (cid: number, legend_name: string) =>
    req<{ ok: boolean; accepted: boolean; reason: string; partner_legend_2v2?: string; comp?: CompSynergyInfo }>(
      `/api/careers/${cid}/duos/request-partner-legend`,
      { method: "POST", body: JSON.stringify({ legend_name }) }
    ),
  trainDuoComp: (cid: number) =>
    req<{
      ok: boolean;
      user_legend_2v2: string;
      partner_legend_2v2: string;
      comp_synergy_gain: number;
      new_comp_synergy: number;
      duo_chemistry_gain: number;
      stat_gains: any;
      legend_xp: any;
    }>(`/api/careers/${cid}/duos/train-comp`, { method: "POST" }),
  previewComp: (cid: number, legend_a: string, legend_b: string) =>
    req<CompSynergyInfo>(
      `/api/careers/${cid}/duos/comp-preview?legend_a=${encodeURIComponent(legend_a)}&legend_b=${encodeURIComponent(legend_b)}`
    ),

  getCareerHub: (cid: number) => req<any>(`/api/careers/${cid}/hub`),
  buyUpgrade: (cid: number, uid: number) =>
    req<{ ok: boolean; purchased: string; new_overall: number }>(`/api/careers/${cid}/upgrades/${uid}/buy`, {
      method: "POST",
    }),

  getInbox: (cid: number) => req<InboxMessage[]>(`/api/careers/${cid}/inbox`),
  respondInbox: (cid: number, mid: number, action: "read" | "accept" | "decline") =>
    req<{ ok: boolean; status: string; category?: string; tournament_id?: number; mode?: string }>(
      `/api/careers/${cid}/inbox/${mid}`,
      {
        method: "POST",
        body: JSON.stringify({ action }),
      }
    ),

  // Native .replay Parser & Live Watcher
  getReplayStatus: () => req<any>("/api/replays/status"),
  parseReplayPath: (full_path: string) =>
    req<{ ok: boolean; replay: ParsedReplayData }>("/api/replays/parse-path", {
      method: "POST",
      body: JSON.stringify({ full_path }),
    }),
  parseReplayUpload: (file: File) => {
    const fd = new FormData();
    fd.append("file", file);
    return req<{ ok: boolean; replay: ParsedReplayData }>("/api/replays/parse-upload", {
      method: "POST",
      body: fd,
    });
  },

  // Own Esports ORG & International Bootcamps
  getOrgDashboard: (cid: number, params?: { recruit_region?: string; recruit_search?: string }) => {
    const sp = new URLSearchParams();
    if (params?.recruit_region) sp.set("recruit_region", params.recruit_region);
    if (params?.recruit_search) sp.set("recruit_search", params.recruit_search);
    const qs = sp.toString();
    return req<any>(`/api/careers/${cid}/org${qs ? `?${qs}` : ""}`);
  },
  createOrg: (cid: number, payload: { name: string; tag: string; color_hex: string; region?: string }) =>
    req<any>(`/api/careers/${cid}/org/create`, { method: "POST", body: JSON.stringify(payload) }),
  updateOrgColor: (cid: number, color_hex: string) =>
    req<{ ok: boolean; organization_id: number; color_hex: string }>(`/api/careers/${cid}/org/color`, {
      method: "PATCH",
      body: JSON.stringify({ color_hex }),
    }),
  upgradeOrgStructure: (cid: number, pillar: string) =>
    req<any>(`/api/careers/${cid}/org/upgrade`, { method: "POST", body: JSON.stringify({ pillar }) }),
  signOrgPlayer: (cid: number, payload: { target_player_id: number; prize_cut_pct: number; weeks_total: number }) =>
    req<any>(`/api/careers/${cid}/org/sign`, { method: "POST", body: JSON.stringify(payload) }),
  releaseOrgPlayer: (cid: number, target_player_id: number) =>
    req<any>(`/api/careers/${cid}/org/release`, { method: "POST", body: JSON.stringify({ target_player_id }) }),
  bookOrgBootcamp: (cid: number, payload: { target_region: string; weeks: number; player_id?: number }) =>
    req<any>(`/api/careers/${cid}/org/bootcamp`, { method: "POST", body: JSON.stringify(payload) }),
  bookUserBootcamp: (cid: number, payload: { target_region: string; weeks: number }) =>
    req<any>(`/api/careers/${cid}/bootcamp`, { method: "POST", body: JSON.stringify(payload) }),
  cancelUserBootcamp: (cid: number) =>
    req<any>(`/api/careers/${cid}/bootcamp`, { method: "DELETE" }),

  // ORGs Increased Controls (Renewal, Goals, Camp Enrollment, Main Change, Duo Trials)
  renewOrgPlayer: (cid: number, payload: { target_player_id: number; weeks_total?: number; prize_cut_pct?: number }) =>
    req<any>(`/api/careers/${cid}/org/renew`, { method: "POST", body: JSON.stringify(payload) }),
  setOrgPlayerGoal: (cid: number, payload: { target_player_id: number; goal_type: "camp_top" | "monthly_elo"; target_value: number }) =>
    req<any>(`/api/careers/${cid}/org/goals`, { method: "POST", body: JSON.stringify(payload) }),
  toggleOrgCampEnrollment: (cid: number, payload: { target_player_id: number; enrolled: boolean }) =>
    req<any>(`/api/careers/${cid}/org/camp-enrollment`, { method: "POST", body: JSON.stringify(payload) }),
  requestOrgPlayerMain: (cid: number, payload: { target_player_id: number; mode: "1v1" | "2v2"; requested_legend: string }) =>
    req<any>(`/api/careers/${cid}/org/request-main`, { method: "POST", body: JSON.stringify(payload) }),
  requestOrgDuoTrial: (cid: number, payload: { player1_id: number; player2_id: number; goal_type: "camp_top" | "elo"; goal_target: number }) =>
    req<any>(`/api/careers/${cid}/org/duo-trials`, { method: "POST", body: JSON.stringify(payload) }),
  cancelOrgDuoTrial: (cid: number, trial_id: number) =>
    req<any>(`/api/careers/${cid}/org/duo-trials/${trial_id}`, { method: "DELETE" }),
  renameOrgMember: (cid: number, target_player_id: number, new_name: string) =>
    req<{ ok: boolean; player_id: number; old_name: string; new_name: string; tagged_name: string }>(
      `/api/careers/${cid}/org/rename-member`,
      { method: "PATCH", body: JSON.stringify({ target_player_id, new_name }) }
    ),

  // Crossovers & Legendary/Mythic Skins Store (Unlocked at Legend Lv. 50)
  getSkinsStore: (
    cid: number,
    params?: { category?: string; legend?: string; only_unlocked?: boolean }
  ) => {
    const sp = new URLSearchParams();
    if (params?.category && params.category !== "all") sp.set("category", params.category);
    if (params?.legend) sp.set("legend", params.legend);
    if (params?.only_unlocked) sp.set("only_unlocked", "true");
    const qs = sp.toString();
    return req<any>(`/api/careers/${cid}/skins${qs ? `?${qs}` : ""}`);
  },
  buySkin: (cid: number, skin_id: string) =>
    req<{
      ok: boolean;
      skin_id: string;
      name: string;
      legend_name: string;
      category: string;
      equipped_on_main: boolean;
      new_cash: number;
      message: string;
    }>(`/api/careers/${cid}/skins/buy`, {
      method: "POST",
      body: JSON.stringify({ skin_id }),
    }),
  equipSkin: (cid: number, legend_name: string, skin_id: string | null) =>
    req<{ ok: boolean; legend_name: string; skin_id: string | null; message: string }>(
      `/api/careers/${cid}/skins/equip`,
      {
        method: "POST",
        body: JSON.stringify({ legend_name, skin_id }),
      }
    ),

  // Secret Relationships (Zattana & Hidden Secret Protocol) + Gemini-Powered Chat
  unlockSecretProtocol: (cid: number, player_id: number) =>
    req<{
      activated: boolean;
      newly_activated?: boolean;
      character_key?: string;
      player_id?: number;
      name?: string;
      message?: string;
      relationship?: any;
    }>(`/api/careers/${cid}/relationships/unlock-secret-protocol`, {
      method: "POST",
      body: JSON.stringify({ player_id }),
    }),
  getCharacterRelationship: (cid: number, characterKey = "zattana") =>
    req<any>(`/api/careers/${cid}/relationships/${encodeURIComponent(characterKey)}`),
  sendCharacterChat: (cid: number, message: string, characterKey = "zattana") =>
    req<any>(`/api/careers/${cid}/relationships/${encodeURIComponent(characterKey)}/chat`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  performCharacterAction: (
    cid: number,
    action: "coffee_date" | "private_sparring" | "watch_vods" | "send_gift" | "confess",
    characterKey = "zattana"
  ) =>
    req<any>(`/api/careers/${cid}/relationships/${encodeURIComponent(characterKey)}/action`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  getZattanaRelationship: (cid: number) => req<any>(`/api/careers/${cid}/relationships/zattana`),
  sendZattanaChat: (cid: number, message: string) =>
    req<any>(`/api/careers/${cid}/relationships/zattana/chat`, {
      method: "POST",
      body: JSON.stringify({ message }),
    }),
  performZattanaAction: (
    cid: number,
    action: "coffee_date" | "private_sparring" | "watch_vods" | "send_gift" | "confess"
  ) =>
    req<any>(`/api/careers/${cid}/relationships/zattana/action`, {
      method: "POST",
      body: JSON.stringify({ action }),
    }),
  getGeminiConfig: () =>
    req<{
      configured: boolean;
      model: string;
      source: string;
      key_hint: string | null;
      available_models?: { id: string; label: string }[];
      last_error?: string | null;
      last_model_used?: string | null;
    }>("/api/ai/gemini-config"),
  saveGeminiConfig: (payload: { api_key?: string | null; model?: string | null }) =>
    req<{
      ok: boolean;
      configured: boolean;
      model: string;
      source: string;
      key_hint: string | null;
      available_models?: { id: string; label: string }[];
      last_error?: string | null;
    }>("/api/ai/gemini-config", { method: "POST", body: JSON.stringify(payload) }),
  testGeminiConfig: (payload?: { api_key?: string | null; model?: string | null }) =>
    req<{
      ok: boolean;
      configured: boolean;
      model: string;
      latency_ms: number;
      sample_reply: string | null;
      error: string | null;
    }>("/api/ai/gemini-test", { method: "POST", body: JSON.stringify(payload || {}) }),

  // Semi-Annual Top 20 HLTV Awards (Ceremonies + Live Semester Race)
  getSeasonAwards: (cid: number, splitKey?: string) => {
    const qs = splitKey ? `?split_key=${encodeURIComponent(splitKey)}` : "";
    return req<any>(`/api/careers/${cid}/awards${qs}`);
  },

  // Survival Crew Battle 3v3 Lineup Order
  setCrewOrder: (cid: number, sid: number, player_ids: number[]) =>
    req<{ ok: boolean; crew_state: any }>(`/api/careers/${cid}/series/${sid}/crew-order`, {
      method: "POST",
      body: JSON.stringify({ player_ids }),
    }),

  // Post-Tournament Stage Press Conferences & Trash Talk
  getPendingPressConference: (cid: number) =>
    req<{ press_conference: any }>(`/api/careers/${cid}/press-conferences/pending`),
  answerPressConference: (cid: number, pc_id: number, style: "humble" | "confident" | "trashtalk") =>
    req<any>(`/api/careers/${cid}/press-conferences/${pc_id}/answer`, {
      method: "POST",
      body: JSON.stringify({ style }),
    }),

  // Content Creation Hub (YouTube, Twitch, Discord, Upgrades)
  getCreatorDashboard: (cid: number) => req<any>(`/api/careers/${cid}/creator`),
  renameCreatorChannel: (cid: number, channel_name: string) =>
    req<{ ok: boolean; channel_name: string }>(`/api/careers/${cid}/creator/channel-name`, {
      method: "POST",
      body: JSON.stringify({ channel_name }),
    }),
  publishYoutubeVideo: (cid: number, content_type: string, custom_title?: string) =>
    req<any>(`/api/careers/${cid}/creator/video`, {
      method: "POST",
      body: JSON.stringify({ content_type, custom_title: custom_title || undefined }),
    }),
  runTwitchStream: (cid: number, stream_type: string, custom_title?: string) =>
    req<any>(`/api/careers/${cid}/creator/stream`, {
      method: "POST",
      body: JSON.stringify({ stream_type, custom_title: custom_title || undefined }),
    }),
  createOrUpgradeDiscord: (cid: number, discord_name?: string) =>
    req<any>(`/api/careers/${cid}/creator/discord`, {
      method: "POST",
      body: JSON.stringify({ discord_name: discord_name || undefined }),
    }),
  runDiscordEvent: (cid: number, event_type: string) =>
    req<any>(`/api/careers/${cid}/creator/discord/event`, {
      method: "POST",
      body: JSON.stringify({ event_type }),
    }),
  buyCreatorUpgrade: (cid: number, upgrade_key: string) =>
    req<any>(`/api/careers/${cid}/creator/upgrade`, {
      method: "POST",
      body: JSON.stringify({ upgrade_key }),
    }),

  // Official Brawlhalla Public API Database Sync & Save-Safe GitHub Auto-Updater
  getDatabaseStatus: () => req<any>("/api/database/status"),
  syncOfficialDatabase: () => req<any>("/api/database/sync-official", { method: "POST" }),
  getUpdaterStatus: () => req<any>("/api/updater/status"),
  checkUpdates: (repo?: string) =>
    req<any>(`/api/updater/check${repo ? `?repo=${encodeURIComponent(repo)}` : ""}`, { method: "POST" }),
  saveUpdaterConfig: (github_repo: string) =>
    req<any>("/api/updater/config", { method: "POST", body: JSON.stringify({ github_repo }) }),
  backupSaves: () => req<any>("/api/updater/backup", { method: "POST" }),
  applyUpdate: (download_url: string) =>
    req<any>("/api/updater/apply", { method: "POST", body: JSON.stringify({ download_url }) }),

  // Discord Rich Presence (non-blocking — never interrupts gameplay)
  getDiscordStatus: () => req<any>("/api/discord/status"),
  updateDiscordPresence: (payload: {
    career_id: number | null;
    tab: string;
    series_id?: number | null;
  }) =>
    fetch("/api/discord/presence", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }).catch(() => undefined),
};
