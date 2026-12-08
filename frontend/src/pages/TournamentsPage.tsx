import React, { useEffect, useMemo, useState } from "react";
import {
  Award,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Clock,
  Crown,
  FastForward,
  Gamepad2,
  GitBranch,
  Layers,
  LayoutGrid,
  ListOrdered,
  Play,
  Radio,
  Search,
  Sparkles,
  Swords,
  Trophy,
  Users,
  ZoomIn,
  ZoomOut,
} from "lucide-react";
import { api } from "../api/client";
import { Panel, TierBadge } from "../components/UiKit";
import type {
  PhaseTimelineItem,
  RoundSummary,
  ScheduleEvent,
  SeriesSummary,
  Tournament,
  TournamentBracketResponse,
} from "../types";

type CmTab = "overview" | "bracket" | "matches" | "standings";

type EnrichedSeries = SeriesSummary & {
  phase_seq?: number;
  entry1_portrait?: string | null;
  entry2_portrait?: string | null;
  entry1_ovr?: number | null;
  entry2_ovr?: number | null;
};

export function TournamentsPage({
  careerId,
  onOpenMatchday,
  onOpenProfile,
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  onOpenMatchday: (seriesId: number) => void;
  onOpenProfile?: (playerId: number) => void;
  onReloadDashboard?: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [tournaments, setTournaments] = useState<Tournament[]>([]);
  const [schedule, setSchedule] = useState<ScheduleEvent[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<TournamentBracketResponse | null>(null);
  const [myPathSeries, setMyPathSeries] = useState<EnrichedSeries[]>([]);
  const [modeFilter, setModeFilter] = useState<"ALL" | "1v1" | "2v2" | "3v3">("ALL");

  // Challengermode Navigation State
  const [cmTab, setCmTab] = useState<CmTab>("overview");
  const [matchesMode, setMatchesMode] = useState<"live_phase" | "round">("live_phase");
  const [selectedRoundKey, setSelectedRoundKey] = useState<string>("");
  const [bracketSubView, setBracketSubView] = useState<"top16" | "my_path">("top16");
  const [bracketZoom, setBracketZoom] = useState<number>(100);
  const [search, setSearch] = useState("");
  const [entriesPage, setEntriesPage] = useState(1);
  const [busyPhase, setBusyPhase] = useState(false);

  async function loadList(keepSelection = true) {
    try {
      const res = await api.listTournaments(careerId);
      setTournaments(res.tournaments);
      setSchedule(res.schedule);
      if ((!keepSelection || !selectedId) && res.tournaments.length > 0) {
        const liveFirst = res.tournaments.find((t) => t.status === "in_progress") || res.tournaments[0];
        setSelectedId(liveFirst.id);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  useEffect(() => {
    loadList(false);
  }, [careerId]);

  useEffect(() => {
    setSelectedRoundKey("");
    setEntriesPage(1);
    setSearch("");
    setMatchesMode("live_phase");
  }, [selectedId]);

  async function loadTournamentDetail() {
    if (!selectedId) return;
    let viewParam: "my_path" | "top16" | "round" | "live_phase" = "live_phase";
    let sec: string | undefined;
    let rnum: number | undefined;

    if (search.trim()) {
      viewParam = "round";
    } else if (cmTab === "overview") {
      viewParam = "live_phase";
    } else if (cmTab === "bracket") {
      viewParam = bracketSubView;
    } else if (cmTab === "matches") {
      if (matchesMode === "live_phase") {
        viewParam = "live_phase";
      } else {
        viewParam = "round";
        if (selectedRoundKey) {
          const [s, r] = selectedRoundKey.split("::");
          sec = s;
          rnum = Number(r);
        }
      }
    } else {
      viewParam = "top16";
    }

    try {
      const [res, pathRes] = await Promise.all([
        api.getTournament(careerId, selectedId, {
          view: viewParam,
          section: sec,
          round_num: rnum,
          search: search.trim() || undefined,
          entries_page: entriesPage,
          entries_page_size: 40,
        }),
        cmTab === "overview"
          ? api.getTournament(careerId, selectedId, { view: "my_path", entries_page_size: 10 })
          : Promise.resolve(null),
      ]);

      const rounds = Array.isArray(res?.rounds_summary) ? res.rounds_summary : [];
      const normalized: TournamentBracketResponse = {
        ...res,
        rounds_summary: rounds,
        phases_timeline: Array.isArray(res?.phases_timeline) ? res.phases_timeline : [],
        series: Array.isArray(res?.series) ? res.series : [],
        entries: Array.isArray(res?.entries) ? res.entries : [],
        podium: Array.isArray(res?.podium) ? res.podium : [],
        total_entries: res?.total_entries ?? (Array.isArray(res?.entries) ? res.entries.length : 0),
        entries_page: res?.entries_page ?? 1,
        entries_page_size: res?.entries_page_size ?? 40,
        total_entries_pages: res?.total_entries_pages ?? 1,
        user_entry: res?.user_entry ?? null,
      };
      setDetail(normalized);
      if (pathRes && Array.isArray(pathRes.series)) {
        setMyPathSeries(pathRes.series);
      }
      if (!selectedRoundKey && rounds.length > 0) {
        const liveR = rounds.find((r) => r.status === "live") || rounds.find((r) => r.user_in_round) || rounds[0];
        setSelectedRoundKey(`${liveR.section}::${liveR.round_num}`);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  useEffect(() => {
    loadTournamentDetail();
  }, [careerId, selectedId, cmTab, matchesMode, selectedRoundKey, bracketSubView, search, entriesPage]);

  async function handleAdvanceOnePhase() {
    if (!selectedId) return;
    setBusyPhase(true);
    try {
      const res = await api.advanceTournamentPhase(careerId, selectedId);
      if (res.tournament_completed) {
        onNotify(`Campeonato finalizado! (${res.simulated_series} partidas concluídas nesta fase)`);
      } else {
        onNotify(`Fase avançada! ${res.simulated_series} partidas resolvidas sincronamente.`);
      }
      await loadList(true);
      await loadTournamentDetail();
      if (onReloadDashboard) await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyPhase(false);
    }
  }

  async function handleSimulateRest() {
    if (!selectedId) return;
    setBusyPhase(true);
    try {
      const res = await api.simulateTournamentRest(careerId, selectedId);
      onNotify(`Restante do campeonato simulado (${res.simulated_series} partidas)! Campeão coroado.`);
      await loadList(true);
      await loadTournamentDetail();
      if (onReloadDashboard) await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyPhase(false);
    }
  }

  const visibleTournaments = useMemo(
    () => tournaments.filter((t) => modeFilter === "ALL" || t.mode === modeFilter),
    [tournaments, modeFilter]
  );

  function groupByRound(list: EnrichedSeries[]) {
    const map = new Map<string, { key: string; label: string; section: string; roundNum: number; items: EnrichedSeries[] }>();
    for (const s of list) {
      if (s.status === "skipped") continue;
      const key = `${s.bracket_section}::${s.round_num}::${s.round_label}`;
      if (!map.has(key)) {
        map.set(key, { key, label: s.round_label, section: s.bracket_section, roundNum: s.round_num, items: [] });
      }
      map.get(key)!.items.push(s);
    }
    return Array.from(map.values());
  }

  const winnersSeries = useMemo(
    () => (detail?.series || []).filter((s) => s.bracket_section === "winners"),
    [detail]
  );
  const losersSeries = useMemo(
    () => (detail?.series || []).filter((s) => s.bracket_section === "losers"),
    [detail]
  );
  const finalsSeries = useMemo(
    () => (detail?.series || []).filter((s) => s.bracket_section === "grand_final" || s.bracket_section === "grand_final_reset"),
    [detail]
  );

  function jumpToPhase(phase: PhaseTimelineItem) {
    if (!detail) return;
    const roundInPhase = detail.rounds_summary.find((r) => r.phase_seq === phase.phase_seq);
    if (phase.status === "live") {
      setMatchesMode("live_phase");
    } else if (roundInPhase) {
      setMatchesMode("round");
      setSelectedRoundKey(`${roundInPhase.section}::${roundInPhase.round_num}`);
    }
    setCmTab("matches");
  }

  function renderCmMatchCard(s: EnrichedSeries, compact = false) {
    const isUser = Boolean(s.involves_user);
    const playable = isUser && (s.status === "ready" || s.status === "in_progress");
    const isLive = s.status === "ready" || s.status === "in_progress";
    const isDone = s.status === "completed";
    const isPending = s.status === "pending";

    const rows = [
      {
        side: 1,
        name: s.entry1_name || "A definir",
        seed: s.entry1_seed,
        icon: s.entry1_rank_icon,
        score: s.score1,
        isTbd: !s.entry1_id,
      },
      {
        side: 2,
        name: s.entry2_name || "A definir",
        seed: s.entry2_seed,
        icon: s.entry2_rank_icon,
        score: s.score2,
        isTbd: !s.entry2_id,
      },
    ];

    return (
      <div
        key={s.id}
        className={`${compact ? "w-[238px]" : "w-full"} rounded-lg border overflow-hidden transition shadow-md ${
          playable
            ? "border-[#f5b935] bg-[#1a1810] shadow-[0_0_16px_rgba(245,185,53,0.18)]"
            : isUser
              ? "border-[#38bdf8]/80 bg-[#102030]"
              : isLive
                ? "border-[#10b981]/50 bg-[#0f1b24]"
                : "border-[#223245] bg-[#0e1620]"
        }`}
      >
        {/* Challengermode Micro Match Header */}
        <div className="px-2.5 py-1 bg-[#0a1018]/90 border-b border-[#1c2a3a] flex items-center justify-between text-[10px]">
          <span className="text-[#8ba5bf] font-medium truncate">
            {s.round_label} • <span className="font-num text-[#c7d9ea]">MD{s.best_of}</span>
          </span>
          {playable ? (
            <span className="inline-flex items-center gap-1 rounded bg-[#f5b935] text-[#0c1219] px-1.5 py-0.2 font-bold uppercase text-[9px]">
              <Radio className="w-2.5 h-2.5 animate-pulse" /> SUA VEZ
            </span>
          ) : isLive ? (
            <span className="inline-flex items-center gap-1 text-[#10b981] font-bold uppercase text-[9px]">
              <span className="w-1.5 h-1.5 rounded-full bg-[#10b981] animate-pulse" /> AO VIVO
            </span>
          ) : isDone ? (
            <span className="text-[#647e99] uppercase text-[9px] font-semibold">FINAL</span>
          ) : (
            <span className="text-[#4c6580] uppercase text-[9px]">EM BREVE</span>
          )}
        </div>

        {/* Two Competitor Rows */}
        <div className="divide-y divide-[#1a2838]">
          {rows.map((row) => {
            const won = isDone && s.winner_side === row.side;
            const lost = isDone && s.winner_side !== null && s.winner_side !== row.side;
            return (
              <div
                key={row.side}
                className={`flex items-center justify-between h-8 px-2 text-xs transition ${
                  won
                    ? "bg-[#102b22] border-l-[3px] border-l-[#10b981]"
                    : lost
                      ? "bg-[#0c131c]/70 opacity-60 border-l-[3px] border-l-transparent"
                      : "border-l-[3px] border-l-transparent"
                }`}
              >
                <div className="flex items-center gap-1.5 min-w-0 pr-2">
                  <span className="text-[10px] font-num text-[#5f7a96] w-6 shrink-0 text-right">
                    {row.seed ? `#${row.seed}` : "—"}
                  </span>
                  {row.icon ? (
                    <img src={row.icon} alt="" className="w-3.5 h-3.5 object-contain shrink-0" />
                  ) : (
                    <span className="w-3.5 h-3.5 rounded-full bg-[#1a2838] shrink-0" />
                  )}
                  <span
                    className={`truncate ${
                      row.isTbd
                        ? "italic text-[#536c87] text-[11px]"
                        : won
                          ? "text-[#ecfdf5] font-semibold"
                          : "text-[#d0e2f2]"
                    }`}
                  >
                    {row.name}
                  </span>
                </div>
                <div
                  className={`w-6 h-5 rounded flex items-center justify-center font-num text-[11px] font-bold shrink-0 ${
                    won
                      ? "bg-[#10b981]/25 text-[#34d399]"
                      : isPending
                        ? "bg-[#131f2d] text-[#4b647d]"
                        : "bg-[#162333] text-[#9cb5cc]"
                  }`}
                >
                  {isPending ? "–" : row.score}
                </div>
              </div>
            );
          })}
        </div>

        {playable && (
          <div className="p-1.5 bg-[#121922] border-t border-[#2a3b4f]">
            <button
              onClick={() => onOpenMatchday(s.id)}
              className="w-full rounded bg-gradient-to-r from-[#f5b935] to-[#e09b16] hover:brightness-110 text-[#0c1219] font-bold py-1 text-[10px] uppercase tracking-wider inline-flex items-center justify-center gap-1 cursor-pointer transition"
            >
              <Gamepad2 className="w-3.5 h-3.5" /> Entrar no Lobby
            </button>
          </div>
        )}
      </div>
    );
  }

  const pp = detail?.phase_progress;
  const isOfficialCamp = detail ? ["seasonal", "lan", "bcx"].includes(detail.tournament.tier) : false;
  const isBcx = detail?.tournament.tier === "bcx";

  return (
    <div className="space-y-5 min-w-0 max-w-full overflow-x-hidden">
      {/* Top Challengermode Bar: Platform Header + Mode Switcher */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#10b981] to-[#0284c7] flex items-center justify-center shadow-lg border border-white/15">
            <Trophy className="w-5 h-5 text-white" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <h1 className="text-xl md:text-2xl text-white font-bold uppercase tracking-wide">
                Arena de Campeonatos
              </h1>
              <span className="rounded-full bg-[#10b981]/15 border border-[#10b981]/40 px-2 py-0.5 text-[10px] font-bold uppercase text-[#34d399] tracking-wider">
                Circuito Oficial
              </span>
            </div>
            <p className="text-xs text-[#8ba5bf]">
              Progressão sincronizada fase a fase • Seeds por Power Ranking • Double Elimination oficial
            </p>
          </div>
        </div>

        <div className="flex rounded-lg border border-[#243447] bg-[#0c121a] p-0.5 text-xs">
          {(["ALL", "1v1", "2v2", "3v3"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setModeFilter(m)}
              className={`px-3 py-1.5 rounded-md uppercase font-semibold cursor-pointer transition ${
                modeFilter === m
                  ? "bg-[#10b981] text-[#09131a]"
                  : "text-[#8ba5bf] hover:text-white"
              }`}
            >
              {m === "ALL" ? "Todos" : m}
            </button>
          ))}
        </div>
      </div>

      {visibleTournaments.length === 0 ? (
        <Panel
          title="Próximos Torneios do Circuito Oficial"
          subtitle="Avance os dias no Calendário e aceite os convites nos E-mails para competir!"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {schedule.slice(0, 12).map((ev) => {
              const has1 = Boolean(ev.size_1v1 && ev.size_1v1 > 0);
              const has2 = Boolean(ev.players_2v2 && ev.players_2v2 > 0);
              return (
                <div
                  key={`${ev.date || ev.week}-${ev.event_key || ev.name}`}
                  className="rounded-xl border border-[#223245] bg-[#0e1620] overflow-hidden shadow-lg hover:border-[#10b981]/60 transition"
                >
                  {ev.banner_image && (
                    <div className="relative h-28">
                      <img src={ev.banner_image} alt={ev.name} className="w-full h-full object-cover" />
                      <div className="absolute inset-0 bg-gradient-to-t from-[#0e1620] via-transparent to-transparent" />
                      <div className="absolute top-2 left-2">
                        <TierBadge tier={ev.tier} />
                      </div>
                      <span className="absolute top-2 right-2 rounded bg-[#0c121a]/85 border border-[#2a3f57] px-2 py-0.5 text-[10px] font-num text-[#7ae4e7]">
                        {ev.date_label || `Sem ${ev.week}`}
                      </span>
                    </div>
                  )}
                  <div className="p-3.5 space-y-1.5">
                    <div className="text-sm font-bold text-white leading-tight">{ev.name}</div>
                    <div className="text-[11px] text-[#8ba5bf] flex items-center gap-1.5">
                      <Users className="w-3.5 h-3.5 text-[#10b981]" />
                      {ev.format === "double_elimination" ? "Double Elim" : "Single Elim"} • {ev.points} PR pts
                    </div>
                    <div className="text-[11px] font-num text-[#f5b935] font-semibold">
                      {has1 && has2
                        ? `1v1: USD ${(ev.prize_1v1 ?? 0).toLocaleString()} • 2v2: USD ${(ev.prize_2v2 ?? 0).toLocaleString()}`
                        : `Premiação: USD ${((ev.prize_1v1 || 0) + (ev.prize_2v2 || 0)).toLocaleString()}`}
                    </div>
                  </div>
                </div>
              );
            })}
          </div>
        </Panel>
      ) : (
        <>
          {/* Challengermode Tournament Selector Rail */}
          <div className="flex gap-3 overflow-x-auto pb-1.5">
            {visibleTournaments.map((t) => {
              const active = t.id === selectedId;
              const isLive = t.status === "in_progress";
              const pCount =
                t.mode === "3v3"
                  ? (t.bracket_size || 32) * 3
                  : t.mode === "2v2"
                    ? (t.bracket_size || 128) * 2
                    : (t.bracket_size || 128);
              return (
                <button
                  key={t.id}
                  onClick={() => setSelectedId(t.id)}
                  className={`shrink-0 w-64 rounded-xl border overflow-hidden text-left transition cursor-pointer ${
                    active
                      ? "border-[#10b981] bg-[#13202e] shadow-[0_0_18px_rgba(16,185,129,0.2)]"
                      : "border-[#223245] bg-[#0e1620] hover:border-[#3b5775]"
                  }`}
                >
                  <div className="relative h-14 overflow-hidden">
                    {t.banner_image && (
                      <img src={t.banner_image} alt={t.name} className="w-full h-full object-cover opacity-75" />
                    )}
                    <div className="absolute inset-0 bg-gradient-to-t from-[#0e1620] via-[#0e1620]/40 to-transparent" />
                    <div className="absolute top-1.5 left-2 flex items-center gap-1.5">
                      {isLive ? (
                        <span className="inline-flex items-center gap-1 rounded bg-[#0c2e22]/95 border border-[#10b981] px-1.5 py-0.5 text-[9px] font-bold uppercase text-[#34d399]">
                          <span className="w-1.5 h-1.5 rounded-full bg-[#10b981] animate-pulse" /> AO VIVO
                        </span>
                      ) : (
                        <span className="rounded bg-[#111b27]/90 border border-[#2a3f57] px-1.5 py-0.5 text-[9px] font-bold uppercase text-[#8ba5bf]">
                          FINALIZADO
                        </span>
                      )}
                      <span className="rounded bg-[#0c121a]/90 px-1.5 py-0.5 text-[9px] font-num font-bold uppercase text-[#38bdf8]">
                        {t.mode}
                      </span>
                    </div>
                    <span className="absolute top-1.5 right-2 text-[10px] font-num text-[#c7d9ea] bg-[#0c121a]/80 px-1.5 py-0.5 rounded">
                      {t.event_date ? t.event_date.slice(5).split("-").reverse().join("/") : `T${t.season} S${t.week}`}
                    </span>
                  </div>
                  <div className="px-3 py-2">
                    <div className="text-xs font-bold text-white truncate">{t.name}</div>
                    <div className="flex items-center justify-between text-[10px] mt-1">
                      <span className="text-[#8ba5bf] font-num">{pCount} players</span>
                      <span className={`truncate max-w-[140px] ${isLive ? "text-[#34d399]" : "text-[#f5b935]"}`}>
                        {t.status === "completed" ? `🏆 ${t.winner_name}` : "Chave em andamento"}
                      </span>
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          {detail && (
            <div className="space-y-4">
              {/* CHALLENGERMODE HERO BANNER */}
              <div className="relative rounded-2xl border border-[#24364b] bg-[#0d141e] overflow-hidden shadow-2xl">
                {/* Background Cover */}
                {detail.tournament.banner_image && (
                  <img
                    src={detail.tournament.banner_image}
                    alt={detail.tournament.name}
                    className="absolute inset-0 w-full h-full object-cover opacity-20 scale-105"
                  />
                )}
                <div className="absolute inset-0 bg-gradient-to-r from-[#0a1018] via-[#0d1623]/92 to-[#0a1018]/95" />

                <div className="relative p-5 md:p-6 space-y-5">
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-center">
                    {/* Left: Event Identity & Key Metrics */}
                    <div className="lg:col-span-7 space-y-3">
                      <div className="flex flex-wrap items-center gap-2">
                        {detail.tournament.status === "in_progress" ? (
                          <span className="inline-flex items-center gap-1.5 rounded-full bg-[#0d2e23] border border-[#10b981] px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#34d399]">
                            <span className="w-2 h-2 rounded-full bg-[#10b981] animate-pulse" />
                            AO VIVO • FASE {pp?.current_phase ?? 1}/{pp?.total_phases ?? 1}
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#152233] border border-[#34506e] px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#9cb5cc]">
                            <CheckCircle2 className="w-3 h-3 text-[#10b981]" /> TORNEIO FINALIZADO
                          </span>
                        )}
                        <TierBadge tier={detail.tournament.tier} />
                        <span className="rounded bg-[#132030] border border-[#273d56] px-2 py-0.5 text-[10px] font-bold uppercase text-[#38bdf8]">
                          {detail.tournament.mode.toUpperCase()} • {detail.tournament.region}
                        </span>
                        <span className="rounded bg-[#132030] border border-[#273d56] px-2 py-0.5 text-[10px] text-[#9cb5cc]">
                          {detail.tournament.format === "double_elimination" ? "Double Elimination" : "Single Elimination"}
                        </span>
                      </div>

                      <h2 className="text-2xl md:text-3xl font-bold text-white tracking-tight">
                        {detail.tournament.name}
                      </h2>

                      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 pt-1">
                        <div className="rounded-xl bg-[#0a111a]/80 border border-[#1e2f42] px-3 py-2">
                          <div className="text-[10px] uppercase text-[#6c86a3]">Premiação</div>
                          <div className="text-sm font-num font-bold text-[#f5b935]">
                            USD {(detail.tournament.prize_pool ?? 0).toLocaleString()}
                          </div>
                        </div>
                        <div className="rounded-xl bg-[#0a111a]/80 border border-[#1e2f42] px-3 py-2">
                          <div className="text-[10px] uppercase text-[#6c86a3]">Inscritos</div>
                          <div className="text-sm font-num font-bold text-white">
                            {detail.tournament.total_players_count ?? detail.tournament.bracket_size} Players
                          </div>
                        </div>
                        <div className="rounded-xl bg-[#0a111a]/80 border border-[#1e2f42] px-3 py-2">
                          <div className="text-[10px] uppercase text-[#6c86a3]">Circuit Points</div>
                          <div className="text-sm font-num font-bold text-[#38bdf8]">
                            {detail.tournament.points_pool ?? 0} PR pts
                          </div>
                        </div>
                        <div className="rounded-xl bg-[#0a111a]/80 border border-[#1e2f42] px-3 py-2">
                          <div className="text-[10px] uppercase text-[#6c86a3]">Formato Séries</div>
                          <div className="text-sm font-num font-bold text-[#34d399]">
                            MD{detail.tournament.best_of_early} / MD{detail.tournament.best_of_finals}
                          </div>
                        </div>
                      </div>
                    </div>

                    {/* Right: Challengermode Match Lobby / Spectator Phase Controls */}
                    <div className="lg:col-span-5">
                      {detail.user_active_series?.bcx_locked ? (
                        <div className="rounded-xl border-2 border-[#f5b935] bg-gradient-to-br from-[#29200c] via-[#171d29] to-[#0f1622] p-4 space-y-2.5 shadow-xl">
                          <div className="flex items-center justify-between gap-2">
                            <span className="inline-flex items-center gap-1.5 text-[11px] font-bold uppercase text-[#ffd700] tracking-wider">
                              🏟️ CHAMPIONSHIP SUNDAY (BCX)
                            </span>
                            <span className="rounded bg-[#3b2c06] border border-[#f5c52b] px-2 py-0.5 text-[10px] font-num text-[#fde68a]">
                              {detail.user_active_series.round_label}
                            </span>
                          </div>
                          <p className="text-xs text-[#ecd99c] leading-relaxed">
                            Você garantiu vaga na reta final do Mundial! Como na BCX oficial, as finais{" "}
                            <strong>(Top 4 de 2v2 e Top 8 de 1v1)</strong> acontecem juntas no{" "}
                            <strong className="text-white">Domingo ({detail.user_active_series.bcx_unlock_date || pp?.bcx_unlock_date})</strong>.
                            Avance o dia no Painel/Calendário para destravar o palco principal!
                          </p>
                        </div>
                      ) : detail.user_active_series ? (
                        <div className="rounded-xl border-2 border-[#f5b935] bg-gradient-to-br from-[#1d190f] via-[#121c29] to-[#0d1520] p-4 space-y-3 shadow-xl">
                          <div className="flex items-center justify-between">
                            <span className="inline-flex items-center gap-1.5 text-[10px] font-bold uppercase text-[#f5b935] tracking-wider">
                              <Radio className="w-3.5 h-3.5 animate-pulse" /> LOBBY DA SUA PARTIDA
                            </span>
                            <span className="rounded bg-[#0b121b] border border-[#2a4059] px-2 py-0.5 text-[10px] font-num text-[#38bdf8]">
                              {detail.user_active_series.round_label} • MD{detail.user_active_series.best_of}
                            </span>
                          </div>

                          <div className="grid grid-cols-11 items-center gap-2 bg-[#0a1018]/80 rounded-lg border border-[#213347] p-2.5">
                            <div className="col-span-5 flex items-center gap-2 min-w-0">
                              {detail.user_active_series.user_rank_icon && (
                                <img src={detail.user_active_series.user_rank_icon} alt="" className="w-6 h-6 object-contain shrink-0" />
                              )}
                              <div className="min-w-0">
                                <div className="text-xs font-bold text-white truncate">{detail.user_active_series.user_name}</div>
                                <div className="text-[10px] font-num text-[#7ae4e7]">Seed #{detail.user_active_series.user_seed}</div>
                              </div>
                            </div>
                            <div className="col-span-1 text-center text-xs font-bold text-[#f5b935]">VS</div>
                            <div className="col-span-5 flex items-center justify-end gap-2 min-w-0 text-right">
                              <div className="min-w-0">
                                <div className="text-xs font-bold text-white truncate">{detail.user_active_series.opponent_name}</div>
                                <div className="text-[10px] font-num text-[#9cb5cc]">
                                  {detail.user_active_series.opponent_seed ? `Seed #${detail.user_active_series.opponent_seed}` : "Adversário"}
                                  {detail.user_active_series.opponent_ovr ? ` • ${detail.user_active_series.opponent_ovr} OVR` : ""}
                                </div>
                              </div>
                              {detail.user_active_series.opponent_rank_icon && (
                                <img src={detail.user_active_series.opponent_rank_icon} alt="" className="w-6 h-6 object-contain shrink-0" />
                              )}
                            </div>
                          </div>

                          <button
                            onClick={() => onOpenMatchday(detail.user_active_series!.series_id)}
                            className="w-full rounded-lg bg-gradient-to-r from-[#10b981] to-[#059669] hover:brightness-110 text-[#05140e] font-bold py-2.5 text-xs uppercase tracking-wider inline-flex items-center justify-center gap-2 cursor-pointer shadow-lg transition"
                          >
                            <Gamepad2 className="w-4 h-4" /> Jogar Partida Agora
                          </button>
                        </div>
                      ) : detail.tournament.status === "in_progress" && pp?.can_advance_phase ? (
                        <div className="rounded-xl border border-[#2a4561] bg-[#0c1622]/95 p-4 space-y-3">
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-bold uppercase text-[#38bdf8]">
                              Modo Espectador • Fase {pp.current_phase}/{pp.total_phases}
                            </span>
                            {detail.user_entry?.placement_label && (
                              <span className="rounded bg-[#1e2d3f] px-2 py-0.5 text-[10px] font-num text-[#f5b935]">
                                Sua posição: {detail.user_entry.placement_label}
                              </span>
                            )}
                          </div>
                          <p className="text-xs text-[#9cb5cc]">
                            Acompanhe o restante do torneio acontecendo <strong className="text-white">fase por fase</strong> ou simule direto até a coroação do campeão:
                          </p>
                          <div className="grid grid-cols-2 gap-2">
                            <button
                              disabled={busyPhase}
                              onClick={handleAdvanceOnePhase}
                              className="rounded-lg bg-[#10b981] hover:bg-[#0ea371] text-[#05140e] font-bold py-2 px-3 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                            >
                              <Play className="w-3.5 h-3.5 fill-current" /> +1 Fase
                            </button>
                            <button
                              disabled={busyPhase}
                              onClick={handleSimulateRest}
                              className="rounded-lg border border-[#325170] bg-[#142233] hover:border-[#38bdf8] text-white font-bold py-2 px-3 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                            >
                              <FastForward className="w-3.5 h-3.5 text-[#38bdf8]" /> Até o Final
                            </button>
                          </div>
                        </div>
                      ) : detail.tournament.status === "in_progress" && pp?.bcx_finals_locked && !pp?.can_advance_phase ? (
                        <div className="rounded-xl border-2 border-[#f5b935]/80 bg-[#211b0e] p-4 space-y-2">
                          <div className="text-[11px] font-bold uppercase text-[#ffd700]">
                            🏟️ Aguardando Championship Sunday ({pp.bcx_unlock_date})
                          </div>
                          <p className="text-xs text-[#ecd99c]">
                            A etapa classificatória de hoje foi concluída! Avance o calendário até o <strong>Domingo do Mundial</strong> para liberar o Top 4 (2v2) e o Top 8 (1v1) da BCX.
                          </p>
                        </div>
                      ) : (
                        <div className="rounded-xl border border-[#263d54] bg-[#0c1622]/90 p-4 space-y-2.5">
                          <div className="flex items-center justify-between">
                            <span className="text-[11px] font-bold uppercase text-[#f5b935] flex items-center gap-1.5">
                              <Crown className="w-4 h-4" /> Resumo da Campanha
                            </span>
                            {detail.user_entry && (
                              <span className="text-[10px] font-num text-[#7ae4e7]">Seed #{detail.user_entry.seed}</span>
                            )}
                          </div>
                          {detail.user_entry ? (
                            <div className="space-y-1.5">
                              <div className="text-base font-bold text-white">
                                Colocação Final:{" "}
                                <span className="text-[#f5b935]">
                                  {detail.user_entry.placement_label || `${detail.user_entry.final_placement}º`}
                                </span>
                              </div>
                              {detail.user_entry.earned_title && (
                                <div
                                  className="inline-flex items-center gap-1.5 rounded-md border px-2.5 py-1 text-[11px] font-bold uppercase"
                                  style={{
                                    borderColor: detail.user_entry.earned_title_color || "#f5b935",
                                    color: detail.user_entry.earned_title_color || "#f5b935",
                                    backgroundColor: "rgba(245, 185, 53, 0.1)",
                                  }}
                                >
                                  <Sparkles className="w-3.5 h-3.5" /> {detail.user_entry.earned_title}
                                </div>
                              )}
                              <div className="text-xs font-num text-[#9cb5cc] flex items-center gap-3">
                                {detail.user_entry.prize_won > 0 && (
                                  <span className="text-[#34d399]">+USD {detail.user_entry.prize_won.toLocaleString()}</span>
                                )}
                                {detail.user_entry.points_won > 0 && (
                                  <span className="text-[#38bdf8]">+{detail.user_entry.points_won} PR pts</span>
                                )}
                              </div>
                            </div>
                          ) : (
                            <div className="text-xs text-[#9cb5cc]">
                              Você não participou deste torneio. Campeão:{" "}
                              <strong className="text-[#f5b935]">{detail.tournament.winner_name || "Em andamento"}</strong>
                            </div>
                          )}
                        </div>
                      )}
                    </div>
                  </div>

                  {/* Synchronous Phase Progress Bar */}
                  {pp && (
                    <div className="pt-2 border-t border-[#1e2f42]/80 space-y-1.5">
                      <div className="flex flex-wrap items-center justify-between text-[11px] gap-2">
                        <span className="text-[#9cb5cc] flex items-center gap-1.5">
                          <Clock className="w-3.5 h-3.5 text-[#10b981]" />
                          Fase Atual: <strong className="text-white">{pp.current_phase_label}</strong>
                          {pp.live_matches_count > 0 && (
                            <span className="text-[#34d399] font-num">({pp.live_matches_count} jogos ao vivo agora)</span>
                          )}
                        </span>
                        <span className="font-num text-[#7ae4e7]">
                          {pp.completed_matches_count}/{pp.total_matches_count} séries ({pp.progress_pct}%)
                        </span>
                      </div>
                      <div className="h-2 rounded-full bg-[#152232] overflow-hidden">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-[#10b981] via-[#38bdf8] to-[#f5b935] transition-all duration-500"
                          style={{ width: `${pp.progress_pct}%` }}
                        />
                      </div>
                    </div>
                  )}
                </div>

                {/* CHALLENGERMODE SUB-NAV BAR */}
                <div className="relative bg-[#0a1018]/95 border-t border-[#1e2f42] px-4 flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-1 overflow-x-auto">
                    {(
                      [
                        { id: "overview", label: "Visão Geral", icon: LayoutGrid },
                        { id: "bracket", label: "Chaveamento", icon: GitBranch },
                        { id: "matches", label: "Partidas & Fases", icon: Swords },
                        { id: "standings", label: `Classificação (${detail.tournament.bracket_size})`, icon: ListOrdered },
                      ] as const
                    ).map((t) => {
                      const Icon = t.icon;
                      const active = cmTab === t.id;
                      return (
                        <button
                          key={t.id}
                          onClick={() => setCmTab(t.id)}
                          className={`relative px-4 py-3 text-xs font-bold uppercase tracking-wider inline-flex items-center gap-1.5 cursor-pointer transition border-b-2 ${
                            active
                              ? "border-[#10b981] text-white"
                              : "border-transparent text-[#7c97b0] hover:text-[#d0e2f2]"
                          }`}
                        >
                          <Icon className={`w-3.5 h-3.5 ${active ? "text-[#10b981]" : ""}`} />
                          {t.label}
                        </button>
                      );
                    })}
                  </div>

                  {/* Global Search Box inside Tournament */}
                  <div className="relative w-56 py-1.5">
                    <Search className="w-3.5 h-3.5 text-[#6c86a3] absolute left-2.5 top-3.5" />
                    <input
                      type="text"
                      value={search}
                      onChange={(e) => {
                        setSearch(e.target.value);
                        setEntriesPage(1);
                        if (e.target.value.trim() && cmTab === "overview") {
                          setCmTab("matches");
                        }
                      }}
                      placeholder="Buscar jogador na chave..."
                      className="w-full rounded-lg border border-[#24364b] bg-[#0e1620] pl-8 pr-2.5 py-1.5 text-xs text-white placeholder-[#56708a] focus:border-[#10b981] focus:outline-none"
                    />
                  </div>
                </div>
              </div>

              {/* ==================== TAB 1: VISÃO GERAL (OVERVIEW) ==================== */}
              {cmTab === "overview" && (
                <div className="space-y-5">
                  {/* Podium Showcase (if completed) */}
                  {detail.podium && detail.podium.length > 0 && (
                    <div className="rounded-xl border border-[#24364b] bg-[#0e1620] p-5">
                      <div className="text-xs font-bold uppercase tracking-wider text-[#f5b935] mb-3 flex items-center gap-1.5">
                        <Trophy className="w-4 h-4" /> Pódio Oficial do Campeonato
                      </div>
                      <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
                        {detail.podium.map((pod) => {
                          const border =
                            pod.placement === 1
                              ? "border-[#f5b935] bg-gradient-to-b from-[#26200d] to-[#111924]"
                              : pod.placement === 2
                                ? "border-[#94a3b8] bg-gradient-to-b from-[#1e2631] to-[#111924]"
                                : "border-[#b45309] bg-gradient-to-b from-[#24180f] to-[#111924]";
                          return (
                            <div key={pod.id} className={`rounded-xl border-2 p-4 flex items-center gap-3 ${border}`}>
                              <div className="w-10 h-10 rounded-xl bg-[#0a1018] border border-white/15 flex items-center justify-center font-num font-bold text-lg text-[#f5b935] shrink-0">
                                {pod.placement}º
                              </div>
                              <div className="min-w-0 flex-1">
                                <button
                                  type="button"
                                  disabled={!pod.player_id || !onOpenProfile}
                                  onClick={() => pod.player_id && onOpenProfile?.(pod.player_id)}
                                  className="text-sm font-bold text-white truncate hover:text-[#f5b935] hover:underline text-left block w-full cursor-pointer disabled:cursor-default"
                                >
                                  {pod.entry_name}
                                </button>
                                <div className="text-[11px] font-num text-[#34d399]">
                                  USD {pod.prize_won.toLocaleString()} • +{pod.points_won} pts
                                </div>
                                {pod.earned_title && (
                                  <div
                                    className="text-[10px] font-bold uppercase mt-0.5 truncate"
                                    style={{ color: pod.earned_title_color || "#f5b935" }}
                                  >
                                    ★ {pod.earned_title}
                                  </div>
                                )}
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Synchronous Phases Stepper */}
                  {detail.phases_timeline && detail.phases_timeline.length > 0 && (
                    <div className="rounded-xl border border-[#24364b] bg-[#0e1620] p-4 space-y-3">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <div>
                          <h3 className="text-xs font-bold uppercase tracking-wider text-white flex items-center gap-1.5">
                            <Layers className="w-4 h-4 text-[#10b981]" /> Progressão Sincronizada das Fases
                          </h3>
                          <p className="text-[11px] text-[#7c97b0]">
                            As partidas acontecem fase a fase acompanhando a sua rodada — clique em qualquer fase para inspecionar!
                          </p>
                        </div>
                      </div>
                      <div className="flex gap-2 overflow-x-auto pb-2">
                        {detail.phases_timeline.map((ph) => {
                          const isLive = ph.status === "live";
                          const isDone = ph.status === "completed";
                          return (
                            <button
                              key={ph.phase_seq}
                              onClick={() => jumpToPhase(ph)}
                              className={`shrink-0 rounded-xl border px-3 py-2 text-left transition cursor-pointer min-w-[155px] ${
                                isLive
                                  ? "border-[#10b981] bg-[#0f2922] shadow-[0_0_12px_rgba(16,185,129,0.2)]"
                                  : isDone
                                    ? "border-[#253a50] bg-[#121e2b] hover:border-[#38bdf8]"
                                    : "border-[#1c2a3a] bg-[#0b1119] opacity-65 hover:opacity-100"
                              }`}
                            >
                              <div className="flex items-center justify-between gap-2 text-[10px]">
                                <span className="font-num font-bold text-[#7ae4e7]">FASE {ph.phase_seq}</span>
                                {isLive ? (
                                  <span className="text-[#34d399] font-bold flex items-center gap-1">
                                    <span className="w-1.5 h-1.5 rounded-full bg-[#10b981] animate-pulse" /> AO VIVO
                                  </span>
                                ) : isDone ? (
                                  <CheckCircle2 className="w-3.5 h-3.5 text-[#10b981]" />
                                ) : (
                                  <span className="text-[#56708a]">Aguardando</span>
                                )}
                              </div>
                              <div className="text-[11px] font-bold text-white truncate mt-1" title={ph.label}>
                                {ph.label}
                              </div>
                              <div className="text-[10px] font-num text-[#8ba5bf] mt-0.5 flex items-center justify-between">
                                <span>
                                  {ph.completed_count}/{ph.match_count} jogos
                                </span>
                                {ph.user_in_phase && <span className="text-[#f5b935] font-bold">★ VOCÊ</span>}
                              </div>
                            </button>
                          );
                        })}
                      </div>
                    </div>
                  )}

                  {/* Bottom Split: My Path + Official Titles & Live Phase Preview */}
                  <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
                    <div className="lg:col-span-7 rounded-xl border border-[#24364b] bg-[#0e1620] p-4 space-y-3">
                      <div className="flex items-center justify-between">
                        <h3 className="text-xs font-bold uppercase tracking-wider text-[#f5b935] flex items-center gap-1.5">
                          <Swords className="w-4 h-4" /> Meu Caminho na Chave ({myPathSeries.length})
                        </h3>
                        <button
                          onClick={() => {
                            setBracketSubView("top16");
                            setCmTab("bracket");
                          }}
                          className="text-[11px] text-[#38bdf8] hover:underline cursor-pointer"
                        >
                          Ver Chaveamento →
                        </button>
                      </div>
                      {myPathSeries.length === 0 ? (
                        <p className="text-xs text-[#7c97b0] py-4">
                          Você não está inscrito neste torneio. Use a aba Chaveamento ou Partidas para acompanhar!
                        </p>
                      ) : (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          {myPathSeries.map((s) => renderCmMatchCard(s, false))}
                        </div>
                      )}
                    </div>

                    <div className="lg:col-span-5 space-y-4">
                      {/* Official Titles Eligibility Box */}
                      <div className="rounded-xl border border-[#24364b] bg-[#0e1620] p-4 space-y-2.5">
                        <h3 className="text-xs font-bold uppercase tracking-wider text-[#38bdf8] flex items-center gap-1.5">
                          <Award className="w-4 h-4 text-[#f5b935]" /> Recompensas &amp; Títulos Oficiais
                        </h3>
                        {isOfficialCamp ? (
                          <div className="space-y-2 text-xs">
                            <div className="rounded-lg bg-[#1a1810] border border-[#f5b935]/50 p-2.5 flex items-center justify-between">
                              <span className="text-[#f5b935] font-bold">1º Lugar (Campeão)</span>
                              <span className="font-bold text-white uppercase text-[11px]">
                                {isBcx ? "BCX World Champion" : "Winner 'XX"}
                              </span>
                            </div>
                            <div className="rounded-lg bg-[#132030] border border-[#38bdf8]/40 p-2.5 flex items-center justify-between">
                              <span className="text-[#38bdf8] font-bold">
                                {isBcx ? "Top 2 ao Top 32" : "Top 2 ao Top 8"}
                              </span>
                              <span className="font-bold text-white uppercase text-[11px]">
                                {isBcx ? "BCX Finalist 'XX" : "Finalist 'XX"}
                              </span>
                            </div>
                            <p className="text-[11px] text-[#8ba5bf]">
                              Títulos conquistados aqui podem ser equipados direto na sua tela de Perfil!
                            </p>
                          </div>
                        ) : (
                          <p className="text-xs text-[#8ba5bf]">
                            Este é um torneio comunitário/especial: distribui <strong className="text-[#34d399]">Premiação em USD</strong> e{" "}
                            <strong className="text-[#38bdf8]">Circuit / PR Points</strong>. Títulos Oficiais equipáveis são exclusivos dos Seasonals, Midseason LAN e BCX.
                          </p>
                        )}
                      </div>

                      {/* Live Phase Preview */}
                      <div className="rounded-xl border border-[#24364b] bg-[#0e1620] p-4 space-y-3">
                        <div className="flex items-center justify-between">
                          <h3 className="text-xs font-bold uppercase tracking-wider text-[#34d399] flex items-center gap-1.5">
                            <Radio className="w-3.5 h-3.5 animate-pulse" /> Acontecendo Agora ({detail.series.length})
                          </h3>
                          <button
                            onClick={() => {
                              setMatchesMode("live_phase");
                              setCmTab("matches");
                            }}
                            className="text-[11px] text-[#34d399] hover:underline cursor-pointer"
                          >
                            Ver todas →
                          </button>
                        </div>
                        <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                          {detail.series.slice(0, 5).map((s) => renderCmMatchCard(s, false))}
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
              )}

              {/* ==================== TAB 2: CHAVEAMENTO (CHALLENGERMODE BRACKET TREE) ==================== */}
              {cmTab === "bracket" && (
                <div className="rounded-xl border border-[#24364b] bg-[#0b121b] overflow-hidden shadow-2xl">
                  {/* Bracket Toolbar */}
                  <div className="px-4 py-3 bg-[#0f1824] border-b border-[#1f3045] flex flex-wrap items-center justify-between gap-3">
                    <div className="flex items-center gap-2">
                      <button
                        onClick={() => setBracketSubView("top16")}
                        className={`px-3 py-1.5 rounded-lg text-xs font-bold uppercase cursor-pointer border transition ${
                          bracketSubView === "top16"
                            ? "border-[#10b981] bg-[#0f2922] text-[#34d399]"
                            : "border-[#24364b] bg-[#0c141e] text-[#8ba5bf] hover:text-white"
                        }`}
                      >
                        Chave Final (Top 16 → GF)
                      </button>
                      <button
                        onClick={() => setBracketSubView("my_path")}
                        className={`px-3 py-1.5 rounded-lg text-xs font-bold uppercase cursor-pointer border transition ${
                          bracketSubView === "my_path"
                            ? "border-[#f5b935] bg-[#26200d] text-[#f5b935]"
                            : "border-[#24364b] bg-[#0c141e] text-[#8ba5bf] hover:text-white"
                        }`}
                      >
                        Meu Caminho
                      </button>
                    </div>

                    <div className="flex items-center gap-3 text-[11px] text-[#8ba5bf]">
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-full bg-[#10b981]" /> Ao Vivo
                      </span>
                      <span className="inline-flex items-center gap-1">
                        <span className="w-2 h-2 rounded-full bg-[#f5b935]" /> Sua Partida
                      </span>
                      <div className="flex items-center gap-1 rounded-lg border border-[#24364b] bg-[#0c141e] px-1.5 py-0.5">
                        <button
                          onClick={() => setBracketZoom((z) => Math.max(75, z - 10))}
                          className="p-1 hover:text-white cursor-pointer"
                          title="Diminuir zoom"
                        >
                          <ZoomOut className="w-3.5 h-3.5" />
                        </button>
                        <span className="font-num text-[10px] w-8 text-center text-white">{bracketZoom}%</span>
                        <button
                          onClick={() => setBracketZoom((z) => Math.min(110, z + 10))}
                          className="p-1 hover:text-white cursor-pointer"
                          title="Aumentar zoom"
                        >
                          <ZoomIn className="w-3.5 h-3.5" />
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Visual Tree Canvas */}
                  <div className="p-5 overflow-x-auto bg-[radial-gradient(#1a2838_1px,transparent_1px)] [background-size:20px_20px]">
                    <div
                      style={{
                        transform: `scale(${bracketZoom / 100})`,
                        transformOrigin: "top left",
                      }}
                      className="space-y-8 min-w-max"
                    >
                      {/* UPPER / WINNERS BRACKET + GRAND FINALS */}
                      <div>
                        <div className="flex items-center gap-2 mb-4">
                          <span className="w-2 h-5 rounded-full bg-[#10b981]" />
                          <span className="text-xs font-bold uppercase tracking-wider text-white">
                            {detail.tournament.format === "double_elimination"
                              ? "Upper Bracket (Winners) & Grand Finals"
                              : "Chave Principal (Finais)"}
                          </span>
                        </div>
                        <div className="flex items-stretch gap-7">
                          {groupByRound(winnersSeries).map((col, colIdx) => (
                            <div key={col.key} className="flex flex-col shrink-0">
                              <div className="mb-3 rounded-lg bg-[#111c29] border border-[#23354a] px-3 py-1.5 text-center">
                                <div className="text-[11px] font-bold uppercase text-white">{col.label}</div>
                                <div className="text-[9px] text-[#6c86a3] font-num">{col.items.length} partidas</div>
                              </div>
                              <div
                                className="flex-1 flex flex-col justify-around gap-3 relative"
                                style={{ paddingTop: colIdx > 0 ? `${Math.min(40, colIdx * 12)}px` : 0 }}
                              >
                                {col.items.map((s) => (
                                  <div key={s.id} className="relative flex items-center">
                                    {renderCmMatchCard(s, true)}
                                    <div className="w-7 h-px bg-[#2b425c] shrink-0" />
                                  </div>
                                ))}
                              </div>
                            </div>
                          ))}

                          {groupByRound(finalsSeries).map((col) => (
                            <div key={col.key} className="flex flex-col shrink-0">
                              <div className="mb-3 rounded-lg bg-gradient-to-r from-[#2c230d] to-[#1f190a] border border-[#f5b935] px-3 py-1.5 text-center">
                                <div className="text-[11px] font-bold uppercase text-[#f5b935] flex items-center justify-center gap-1">
                                  <Crown className="w-3.5 h-3.5" /> {col.label}
                                </div>
                                <div className="text-[9px] text-[#d6ba6f] font-num">MD{detail.tournament.best_of_finals}</div>
                              </div>
                              <div className="flex-1 flex flex-col justify-around gap-4">
                                {col.items.map((s) => renderCmMatchCard(s, true))}
                              </div>
                            </div>
                          ))}
                        </div>
                      </div>

                      {/* LOWER / LOSERS BRACKET */}
                      {losersSeries.length > 0 && (
                        <div className="pt-6 border-t border-[#1e2f42]">
                          <div className="flex items-center gap-2 mb-4">
                            <span className="w-2 h-5 rounded-full bg-[#f43f5e]" />
                            <span className="text-xs font-bold uppercase tracking-wider text-[#fda4af]">
                              Lower Bracket (Losers — Eliminação)
                            </span>
                          </div>
                          <div className="flex items-stretch gap-7">
                            {groupByRound(losersSeries).map((col) => (
                              <div key={col.key} className="flex flex-col shrink-0">
                                <div className="mb-3 rounded-lg bg-[#1d1118] border border-[#522432] px-3 py-1.5 text-center">
                                  <div className="text-[11px] font-bold uppercase text-[#fda4af]">{col.label}</div>
                                  <div className="text-[9px] text-[#9e6472] font-num">{col.items.length} partidas</div>
                                </div>
                                <div className="flex-1 flex flex-col justify-around gap-3">
                                  {col.items.map((s) => (
                                    <div key={s.id} className="flex items-center">
                                      {renderCmMatchCard(s, true)}
                                      <div className="w-7 h-px bg-[#4a2633] shrink-0" />
                                    </div>
                                  ))}
                                </div>
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              )}

              {/* ==================== TAB 3: PARTIDAS & FASES (LIVE PHASE + ROUND EXPLORER) ==================== */}
              {cmTab === "matches" && (
                <div className="rounded-xl border border-[#24364b] bg-[#0e1620] p-4 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#1e2f42] pb-3">
                    <div className="flex flex-wrap items-center gap-2">
                      <button
                        onClick={() => {
                          setSearch("");
                          setMatchesMode("live_phase");
                        }}
                        className={`px-3 py-1.5 rounded-lg text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer border transition ${
                          matchesMode === "live_phase" && !search.trim()
                            ? "border-[#10b981] bg-[#0f2922] text-[#34d399]"
                            : "border-[#24364b] bg-[#0b121a] text-[#8ba5bf] hover:text-white"
                        }`}
                      >
                        <Radio className="w-3.5 h-3.5" /> Fase Atual ({pp?.current_phase_label || "Ao Vivo"})
                      </button>

                      <select
                        value={matchesMode === "round" ? selectedRoundKey : ""}
                        onChange={(e) => {
                          if (!e.target.value) return;
                          setSearch("");
                          setSelectedRoundKey(e.target.value);
                          setMatchesMode("round");
                        }}
                        className="rounded-lg border border-[#24364b] bg-[#0b121a] px-3 py-1.5 text-xs text-white focus:border-[#10b981] focus:outline-none"
                      >
                        <option value="" disabled>
                          Selecionar Rodada Específica...
                        </option>
                        {detail.rounds_summary.map((r: RoundSummary) => {
                          const key = `${r.section}::${r.round_num}`;
                          const badge = r.status === "live" ? "● " : r.status === "completed" ? "✓ " : "⏳ ";
                          return (
                            <option key={key} value={key}>
                              {badge}
                              {r.user_in_round ? "★ " : ""}
                              F{r.phase_seq ?? "?"} • {r.round_label} ({r.completed_count}/{r.match_count})
                            </option>
                          );
                        })}
                      </select>
                    </div>

                    <div className="text-xs font-num text-[#8ba5bf]">
                      {search.trim()
                        ? `${detail.series.length} partidas para "${search.trim()}"`
                        : `${detail.series.length} partidas exibidas`}
                    </div>
                  </div>

                  {detail.series.length === 0 ? (
                    <div className="py-10 text-center text-xs text-[#7c97b0]">
                      Nenhuma partida encontrada para este filtro.
                    </div>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
                      {detail.series.map((s) => renderCmMatchCard(s, false))}
                    </div>
                  )}
                </div>
              )}

              {/* ==================== TAB 4: CLASSIFICAÇÃO (CHALLENGERMODE STANDINGS TABLE) ==================== */}
              {cmTab === "standings" && (
                <div className="rounded-xl border border-[#24364b] bg-[#0e1620] overflow-hidden shadow-xl">
                  <div className="px-4 py-3 bg-[#111c28] border-b border-[#1f3045] flex flex-wrap items-center justify-between gap-2">
                    <div>
                      <h3 className="text-xs font-bold uppercase tracking-wider text-white">
                        Classificação Oficial &amp; Premiação ({detail.total_entries} competidores)
                      </h3>
                      <p className="text-[11px] text-[#7c97b0]">
                        Colocações exatas de Double Elimination (1º, 2º, 3º, 4º, 5º-6º, 7º-8º, 9º-12º, 13º-16º...)
                      </p>
                    </div>
                    <span className="text-xs font-num text-[#7ae4e7]">
                      Página {detail.entries_page} de {detail.total_entries_pages}
                    </span>
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-[#0a111a] text-[10px] uppercase tracking-wider text-[#6c86a3] border-b border-[#1d2d40]">
                        <tr>
                          <th className="py-2.5 px-4 w-24">Posição</th>
                          <th className="py-2.5 px-3 w-16">Seed</th>
                          <th className="py-2.5 px-3">Competidor</th>
                          <th className="py-2.5 px-3">Status</th>
                          {isOfficialCamp && <th className="py-2.5 px-3">Título Oficial</th>}
                          <th className="py-2.5 px-3 text-right">Circuit Pts</th>
                          <th className="py-2.5 px-4 text-right">Premiação</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-[#172434]">
                        {detail.entries.map((e) => {
                          const isMe = detail.user_entry?.id === e.id;
                          const alive = e.final_placement === null;
                          const plColor =
                            e.final_placement === 1
                              ? "text-[#f5b935] font-bold"
                              : e.final_placement === 2
                                ? "text-[#e2e8f0] font-bold"
                                : e.final_placement === 3
                                  ? "text-[#fb923c] font-bold"
                                  : e.final_placement && e.final_placement <= 8
                                    ? "text-[#38bdf8] font-bold"
                                    : "text-[#9cb5cc]";
                          return (
                            <tr
                              key={e.id}
                              className={`transition ${
                                isMe
                                  ? "bg-[#24200e] hover:bg-[#2c2711]"
                                  : "hover:bg-[#13202e]"
                              }`}
                            >
                              <td className={`py-2.5 px-4 font-num ${plColor}`}>
                                {alive ? (
                                  <span className="text-[#34d399] font-bold">● Vivo</span>
                                ) : (
                                  e.placement_label || `${e.final_placement}º`
                                )}
                              </td>
                              <td className="py-2.5 px-3 font-num text-[#6c86a3]">#{e.seed}</td>
                              <td className="py-2.5 px-3">
                                <div className="flex items-center gap-2">
                                  {e.rank_icon && (
                                    <img src={e.rank_icon} alt="" className="w-4 h-4 object-contain shrink-0" />
                                  )}
                                  {e.player_id && onOpenProfile ? (
                                    <button
                                      type="button"
                                      onClick={() => onOpenProfile(e.player_id!)}
                                      className={`font-semibold hover:underline cursor-pointer ${
                                        isMe ? "text-[#f5b935]" : "text-white hover:text-[#38bdf8]"
                                      }`}
                                    >
                                      {e.entry_name}
                                    </button>
                                  ) : (
                                    <span className={isMe ? "text-[#f5b935] font-semibold" : "text-white"}>
                                      {e.entry_name}
                                    </span>
                                  )}
                                  {isMe && (
                                    <span className="rounded bg-[#f5b935] text-[#0b121b] px-1.5 text-[9px] font-bold uppercase">
                                      VOCÊ
                                    </span>
                                  )}
                                </div>
                              </td>
                              <td className="py-2.5 px-3">
                                {alive ? (
                                  <span className="rounded-full bg-[#0d2e23] border border-[#10b981]/50 px-2 py-0.5 text-[10px] text-[#34d399] font-semibold">
                                    Na Chave
                                  </span>
                                ) : e.final_placement === 1 ? (
                                  <span className="rounded-full bg-[#2e240b] border border-[#f5b935]/60 px-2 py-0.5 text-[10px] text-[#f5b935] font-bold">
                                    Campeão
                                  </span>
                                ) : (
                                  <span className="text-[10px] text-[#6c86a3]">Eliminado</span>
                                )}
                              </td>
                              {isOfficialCamp && (
                                <td className="py-2.5 px-3">
                                  {e.earned_title ? (
                                    <span
                                      className="inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-bold uppercase"
                                      style={{
                                        borderColor: `${e.earned_title_color || "#f5b935"}66`,
                                        color: e.earned_title_color || "#f5b935",
                                        backgroundColor: `${e.earned_title_color || "#f5b935"}14`,
                                      }}
                                    >
                                      <Sparkles className="w-2.5 h-2.5" /> {e.earned_title}
                                    </span>
                                  ) : (
                                    <span className="text-[#4a627a]">—</span>
                                  )}
                                </td>
                              )}
                              <td className="py-2.5 px-3 text-right font-num text-[#38bdf8]">
                                {e.points_won > 0 ? `+${e.points_won} pts` : "—"}
                              </td>
                              <td className="py-2.5 px-4 text-right font-num font-bold text-[#34d399]">
                                {e.prize_won > 0 ? `USD ${e.prize_won.toLocaleString()}` : "—"}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>

                  {detail.total_entries_pages > 1 && (
                    <div className="px-4 py-3 bg-[#0b121b] border-t border-[#1f3045] flex items-center justify-between text-xs">
                      <span className="text-[#7c97b0] font-num">
                        Página {detail.entries_page} de {detail.total_entries_pages}
                      </span>
                      <div className="flex gap-2">
                        <button
                          disabled={entriesPage <= 1}
                          onClick={() => setEntriesPage((p) => Math.max(1, p - 1))}
                          className="rounded-lg border border-[#24364b] bg-[#121e2b] hover:border-[#38bdf8] px-3 py-1.5 text-white inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
                        >
                          <ChevronLeft className="w-4 h-4" /> Anterior
                        </button>
                        <button
                          disabled={entriesPage >= detail.total_entries_pages}
                          onClick={() => setEntriesPage((p) => Math.min(detail.total_entries_pages, p + 1))}
                          className="rounded-lg border border-[#24364b] bg-[#121e2b] hover:border-[#38bdf8] px-3 py-1.5 text-white inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
                        >
                          Próxima <ChevronRight className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
