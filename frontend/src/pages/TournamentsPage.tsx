import React, { useEffect, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Compass,
  Crown,
  Gamepad2,
  GitBranch,
  Layers,
  ListOrdered,
  Search,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import { Panel, TierBadge } from "../components/UiKit";
import type { ScheduleEvent, SeriesSummary, Tournament, TournamentBracketResponse } from "../types";

type BracketTab = "my_path" | "top16" | "round" | "standings";

export function TournamentsPage({
  careerId,
  onOpenMatchday,
  onNotify,
}: {
  careerId: number;
  onOpenMatchday: (seriesId: number) => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [tournaments, setTournaments] = useState<Tournament[]>([]);
  const [schedule, setSchedule] = useState<ScheduleEvent[]>([]);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<TournamentBracketResponse | null>(null);
  const [modeFilter, setModeFilter] = useState<"ALL" | "1v1" | "2v2">("ALL");

  // Start.gg-style Phase Explorer state
  const [bracketTab, setBracketTab] = useState<BracketTab>("my_path");
  const [selectedPhaseKey, setSelectedPhaseKey] = useState<string>("");
  const [search, setSearch] = useState("");
  const [entriesPage, setEntriesPage] = useState(1);

  async function loadList() {
    try {
      const res = await api.listTournaments(careerId);
      setTournaments(res.tournaments);
      setSchedule(res.schedule);
      if (!selectedId && res.tournaments.length > 0) {
        setSelectedId(res.tournaments[0].id);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  useEffect(() => {
    loadList();
  }, [careerId]);

  useEffect(() => {
    setSelectedPhaseKey("");
    setEntriesPage(1);
    setSearch("");
  }, [selectedId]);

  useEffect(() => {
    if (!selectedId) return;
    const viewParam: "my_path" | "top16" | "round" =
      bracketTab === "standings" ? "top16" : bracketTab;
    let sec: string | undefined;
    let rnum: number | undefined;
    if (viewParam === "round" && selectedPhaseKey) {
      const [s, r] = selectedPhaseKey.split("::");
      sec = s;
      rnum = Number(r);
    }
    api
      .getTournament(careerId, selectedId, {
        view: viewParam,
        section: sec,
        round_num: rnum,
        search: search.trim() || undefined,
        entries_page: entriesPage,
        entries_page_size: 48,
      })
      .then((res) => {
        const rounds = Array.isArray(res?.rounds_summary) ? res.rounds_summary : [];
        const normalized: TournamentBracketResponse = {
          ...res,
          rounds_summary: rounds,
          series: Array.isArray(res?.series) ? res.series : [],
          entries: Array.isArray(res?.entries) ? res.entries : [],
          total_entries: res?.total_entries ?? (Array.isArray(res?.entries) ? res.entries.length : 0),
          entries_page: res?.entries_page ?? 1,
          entries_page_size: res?.entries_page_size ?? 48,
          total_entries_pages: res?.total_entries_pages ?? 1,
          user_entry: res?.user_entry ?? null,
        };
        setDetail(normalized);
        if (!selectedPhaseKey && rounds.length > 0) {
          const userRound = rounds.find((r) => r.user_in_round) || rounds[0];
          setSelectedPhaseKey(`${userRound.section}::${userRound.round_num}`);
        }
      })
      .catch((err) => onNotify(err.message, "err"));
  }, [careerId, selectedId, bracketTab, selectedPhaseKey, search, entriesPage]);

  const visibleTournaments = tournaments.filter((t) => modeFilter === "ALL" || t.mode === modeFilter);

  function groupByRound(list: SeriesSummary[]) {
    const map = new Map<string, SeriesSummary[]>();
    for (const s of list) {
      if (s.status === "skipped") continue;
      const key = `${s.bracket_section}::${s.round_num}::${s.round_label}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key)!.push(s);
    }
    return Array.from(map.entries()).map(([k, items]) => ({
      key: k,
      label: k.split("::")[2],
      items,
    }));
  }

  const winnersSeries = detail?.series.filter((s) => s.bracket_section === "winners") || [];
  const losersSeries = detail?.series.filter((s) => s.bracket_section === "losers") || [];
  const finalsSeries =
    detail?.series.filter((s) => s.bracket_section === "grand_final" || s.bracket_section === "grand_final_reset") || [];

  function renderMatchCard(s: SeriesSummary) {
    const isUser = Boolean(s.involves_user);
    const playable = isUser && (s.status === "ready" || s.status === "in_progress");
    return (
      <div
        key={s.id}
        className={`w-60 rounded-lg border-2 p-2.5 text-xs shadow-md ${
          playable
            ? "border-[#ffd700] bg-[#2c2510]"
            : isUser
              ? "border-[#38b6ff] bg-[#142d42]"
              : "border-[#263f59] bg-[#101e2b]"
        }`}
      >
        <div className="flex items-center justify-between text-[10px] text-[#8ba5bf] mb-1.5">
          <span>
            {s.round_label} • MD{s.best_of}
          </span>
          <span className={playable ? "text-[#ffd700]" : ""}>
            {s.status === "completed" ? "Final" : playable ? "SUA VEZ" : s.status === "ready" ? "Pronto" : "Aguardando"}
          </span>
        </div>

        {[
          { side: 1, name: s.entry1_name || "TBD", seed: s.entry1_seed, icon: s.entry1_rank_icon, score: s.score1 },
          { side: 2, name: s.entry2_name || "TBD", seed: s.entry2_seed, icon: s.entry2_rank_icon, score: s.score2 },
        ].map((row) => {
          const won = s.winner_side === row.side;
          return (
            <div
              key={row.side}
              className={`flex items-center justify-between py-1 px-2 rounded ${
                won ? "bg-[#153a2a] text-[#73e6b3]" : "text-[#d0e2f2]"
              }`}
            >
              <div className="flex items-center gap-1.5 truncate pr-2">
                <span className="text-[10px] font-num text-[#7492ad] w-6 shrink-0">{row.seed ? `#${row.seed}` : ""}</span>
                {row.icon && <img src={row.icon} alt="" className="w-4 h-4 object-contain shrink-0" />}
                <span className="truncate">{row.name}</span>
              </div>
              <span className="font-num">{row.score}</span>
            </div>
          );
        })}

        {playable && (
          <button
            onClick={() => onOpenMatchday(s.id)}
            className="brawl-btn-gold mt-2 w-full flex items-center justify-center gap-1 py-1.5 text-[11px] uppercase cursor-pointer"
          >
            <Gamepad2 className="w-3.5 h-3.5" /> Jogar Matchday
          </button>
        )}
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
            <GitBranch className="w-6 h-6 text-[#7ae4e7]" /> Campeonatos &amp; Fases (Circuito Anual • Seeds por PR)
          </h1>
          <p className="text-xs text-[#9cb5cc]">
            Sábrawldo, Brawltalha, FROSTBYTE, Bearded Brawls, Moose Wars, Galaxy Cup, ORG Cups, Eternal Sports (Brawlball, Triples, Kung Foot, Crews), 4 Seasonals, Midseason LAN e BCX Mundial!
          </p>
        </div>

        <div className="flex rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] p-0.5 text-xs">
          {(["ALL", "1v1", "2v2"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setModeFilter(m)}
              className={`px-3 py-1 rounded uppercase cursor-pointer ${
                modeFilter === m ? "bg-[#38b6ff] text-[#0c1622]" : "text-[#9cb5cc]"
              }`}
            >
              {m === "ALL" ? "Todos" : m}
            </button>
          ))}
        </div>
      </div>

      {visibleTournaments.length === 0 ? (
        <Panel
          title="Calendário Oficial do Circuito Anual (Datas Reais 2026+)"
          subtitle="Avance os dias no Painel ou na aba Calendário e aceite os convites nos E-mails para jogar! Todos os seeds são definidos pelo Power Ranking (PR)."
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
            {schedule.map((ev) => {
              const isKF = ev.variant === "kung_foot";
              const isBB = ev.variant === "brawlball";
              const isTR = ev.variant === "triples";
              const isCB = ev.variant === "crew_battle";
              const has1 = Boolean(ev.size_1v1 && ev.size_1v1 > 0);
              const has2 = Boolean(ev.players_2v2 && ev.players_2v2 > 0);
              return (
                <div
                  key={`${ev.date || ev.week}-${ev.event_key || ev.name}`}
                  className="rounded-xl border-2 border-[#2a4561] bg-[#101e2b] overflow-hidden shadow-lg"
                >
                  {ev.banner_image && (
                    <img src={ev.banner_image} alt={ev.name} className="w-full h-28 object-cover border-b border-[#2a4561]" />
                  )}
                  <div className="p-3 space-y-1.5">
                    <div className="flex items-center justify-between">
                      <span className="font-num text-xs text-[#7ae4e7]">{ev.date_label || `Semana ${ev.week}`}</span>
                      <TierBadge tier={ev.tier} />
                    </div>
                    <div className="text-sm text-white">{ev.name}</div>
                    <div className="text-[11px] text-[#7ae4e7] font-num flex items-center gap-1">
                      <Users className="w-3.5 h-3.5" />
                      {isKF
                        ? `Kung Foot 2v2 • ${ev.players_2v2 ?? 128}p (${ev.size_2v2_duos ?? 64} duplas)`
                        : isBB
                          ? `Brawlball 2v2 • ${ev.players_2v2 ?? 128}p (${ev.size_2v2_duos ?? 64} duplas)`
                          : isTR
                            ? `Triples • ${ev.players_2v2 ?? 128}p`
                            : isCB
                              ? `Crew Battle MD5 • ${ev.size_1v1 ?? 64} competidores`
                              : has1 && has2
                                ? `1v1: ${ev.size_1v1} • 2v2: ${ev.players_2v2} (${ev.size_2v2_duos} duplas)`
                                : has1
                                  ? `Singles 1v1 • ${ev.size_1v1} jogadores`
                                  : `Doubles 2v2 • ${ev.players_2v2} (${ev.size_2v2_duos} duplas)`}
                    </div>
                    <div className="text-[11px] text-[#8ba5bf]">
                      {ev.format === "double_elimination" ? "Double Elimination" : "Single Elimination"} • {ev.points} PR/Circuit pts
                    </div>
                    <div className="text-[11px] font-num text-[#ffd700]">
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
          {/* Tournament Selector Strip */}
          <div className="flex gap-3 overflow-x-auto pb-2">
            {visibleTournaments.map((t) => {
              const active = t.id === selectedId;
              const pCount = t.mode === "2v2" ? (t.bracket_size || 128) * 2 : (t.bracket_size || 128);
              return (
                <button
                  key={t.id}
                  onClick={() => setSelectedId(t.id)}
                  className={`shrink-0 w-64 rounded-xl border-2 overflow-hidden text-left transition cursor-pointer ${
                    active ? "border-[#ffd700] bg-[#1e3347]" : "border-[#274059] bg-[#101e2b] hover:border-[#38b6ff]"
                  }`}
                >
                  {t.banner_image && <img src={t.banner_image} alt={t.name} className="w-full h-16 object-cover" />}
                  <div className="p-2.5">
                    <div className="flex items-center gap-1.5">
                      <TierBadge tier={t.tier} />
                      <span className="text-[11px] uppercase text-[#7ae4e7]">{t.mode}</span>
                      <span className="text-[10px] font-num text-[#ffd700]">{pCount}p</span>
                      <span className="text-[10px] text-[#7c97b0] ml-auto font-num">
                        {t.event_date ? t.event_date.slice(5).split("-").reverse().join("/") : `T${t.season} S${t.week}`}
                      </span>
                    </div>
                    <div className="text-sm text-white mt-1 truncate">{t.name}</div>
                    <div className="text-[11px] text-[#ffd700]">
                      {t.status === "completed" ? `Campeão: ${t.winner_name}` : "Em andamento"}
                    </div>
                  </div>
                </button>
              );
            })}
          </div>

          {detail && (
            <div className="space-y-5">
              {/* Tournament Hero + Your Live Run Status */}
              <div className="brawl-panel p-4 flex flex-wrap items-center justify-between gap-4 bg-[#142739]">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <TierBadge tier={detail.tournament.tier} />
                    <span className="text-lg text-white uppercase brawl-shadow-sm">
                      {detail.tournament.name} — {detail.tournament.mode.toUpperCase()}
                    </span>
                    <span className="rounded bg-[#0f1c29] border border-[#325170] px-2 py-0.5 text-[11px] font-num text-[#ffd700]">
                      {detail.tournament.total_players_count ??
                        (detail.tournament.mode === "2v2"
                          ? (detail.tournament.bracket_size ?? 128) * 2
                          : (detail.tournament.bracket_size ?? 128))}{" "}
                      Players
                      {detail.tournament.mode === "2v2" ? ` (${detail.tournament.bracket_size ?? 128} Duplas)` : ""}
                    </span>
                  </div>
                  <div className="text-xs text-[#9cb5cc] mt-1">
                    {detail.tournament.format === "double_elimination" ? "Double Elimination" : "Single Elimination"} •{" "}
                    {(detail.rounds_summary ?? []).length} Fases • Premiação USD {(detail.tournament.prize_pool ?? 0).toLocaleString()} •{" "}
                    {detail.tournament.points_pool ?? 0} Circuit Points
                  </div>
                </div>

                {detail.user_entry && (
                  <div className="flex items-center gap-3 rounded-lg bg-[#0e1b28] border-2 border-[#325475] px-3.5 py-2">
                    {detail.user_entry.rank_icon && (
                      <img src={detail.user_entry.rank_icon} alt="" className="w-8 h-8 object-contain shrink-0" />
                    )}
                    <div className="text-xs">
                      <div className="text-[#7ae4e7] uppercase text-[10px]">
                        Sua Campanha • Seed #{detail.user_entry.seed}
                      </div>
                      <div className="text-white">
                        {detail.user_entry.final_placement
                          ? `Colocação Final: ${detail.user_entry.final_placement}º Lugar`
                          : detail.user_entry.current_round_label
                            ? `Vivo em: ${detail.user_entry.current_round_label}`
                            : "Aguardando próxima fase"}
                      </div>
                    </div>
                    {detail.user_entry.active_series_id && (
                      <button
                        onClick={() => onOpenMatchday(detail.user_entry!.active_series_id!)}
                        className="brawl-btn-gold px-3.5 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer"
                      >
                        <Gamepad2 className="w-4 h-4" /> Jogar Agora
                      </button>
                    )}
                  </div>
                )}
              </div>

              {/* Start.gg-Style Phase Navigation Tabs */}
              <div className="brawl-panel p-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex flex-wrap gap-1.5 text-xs">
                  {[
                    { id: "my_path", label: "Meu Caminho", icon: Compass },
                    { id: "top16", label: "Top 16 / Finais", icon: Crown },
                    { id: "round", label: `Explorar Fases (${detail.rounds_summary.length})`, icon: Layers },
                    { id: "standings", label: `Classificação (${detail.tournament.bracket_size})`, icon: ListOrdered },
                  ].map((t) => {
                    const Icon = t.icon;
                    return (
                      <button
                        key={t.id}
                        onClick={() => setBracketTab(t.id as BracketTab)}
                        className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg uppercase cursor-pointer border-2 transition ${
                          bracketTab === t.id
                            ? "border-[#ffd700] bg-[#2c2510] text-[#ffd700]"
                            : "border-[#263f59] bg-[#0e1a26] text-[#9cb5cc] hover:border-[#38b6ff]"
                        }`}
                      >
                        <Icon className="w-3.5 h-3.5" /> {t.label}
                      </button>
                    );
                  })}
                </div>

                {/* Search across ALL 1024 entries + Phase selector */}
                <div className="flex flex-wrap items-center gap-2">
                  {bracketTab === "round" && (
                    <select
                      value={selectedPhaseKey}
                      onChange={(e) => setSelectedPhaseKey(e.target.value)}
                      className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-1.5 text-xs text-white"
                    >
                      {detail.rounds_summary.map((r) => {
                        const key = `${r.section}::${r.round_num}`;
                        return (
                          <option key={key} value={key}>
                            {r.user_in_round ? "★ " : ""}
                            {r.round_label} ({r.match_count} jogos)
                          </option>
                        );
                      })}
                    </select>
                  )}

                  <div className="relative w-56">
                    <Search className="w-3.5 h-3.5 text-[#7c97b0] absolute left-2.5 top-2.5" />
                    <input
                      type="text"
                      value={search}
                      onChange={(e) => {
                        setSearch(e.target.value);
                        setEntriesPage(1);
                      }}
                      placeholder="Buscar jogador na chave..."
                      className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] pl-8 pr-2.5 py-1.5 text-xs text-white focus:border-[#38b6ff] focus:outline-none"
                    />
                  </div>
                </div>
              </div>

              {/* TAB 1: Meu Caminho */}
              {bracketTab === "my_path" && (
                <Panel
                  title="Meu Caminho no Campeonato"
                  subtitle="Todas as suas séries disputadas e ativas desde os Pools até o Top 16 / Grand Finals"
                >
                  {detail.series.length === 0 ? (
                    <p className="text-xs text-[#8fa9c2]">Nenhuma série encontrada para este filtro.</p>
                  ) : (
                    <div className="flex flex-wrap gap-4">{detail.series.map(renderMatchCard)}</div>
                  )}
                </Panel>
              )}

              {/* TAB 2: Top 16 / Finals Visual Tree */}
              {bracketTab === "top16" && (
                <Panel
                  title="Chave Final (Top 16 → Grand Finals)"
                  subtitle="Visualização direta das fases decisivas com Winners, Losers e Bracket Reset"
                >
                  <div className="space-y-6">
                    <div>
                      <div className="text-xs uppercase text-[#7ae4e7] mb-3 flex items-center gap-1.5">
                        <Crown className="w-4 h-4 text-[#ffd700]" />{" "}
                        {detail.tournament.format === "double_elimination"
                          ? "Winners Bracket & Grand Finals"
                          : "Chave Principal (Finais)"}
                      </div>
                      <div className="flex gap-5 overflow-x-auto pb-3">
                        {groupByRound(winnersSeries).map((col) => (
                          <div key={col.key} className="space-y-3 shrink-0">
                            <div className="text-[11px] uppercase text-[#9cb5cc] text-center bg-[#0f1c29] py-1 rounded border border-[#263f59]">
                              {col.label}
                            </div>
                            <div className="space-y-3">{col.items.map(renderMatchCard)}</div>
                          </div>
                        ))}
                        {groupByRound(finalsSeries).map((col) => (
                          <div key={col.key} className="space-y-3 shrink-0">
                            <div className="text-[11px] uppercase text-[#ffd700] text-center bg-[#33290e] py-1 rounded border border-[#e0a518]">
                              {col.label}
                            </div>
                            <div className="space-y-3">{col.items.map(renderMatchCard)}</div>
                          </div>
                        ))}
                      </div>
                    </div>

                    {losersSeries.length > 0 && (
                      <div className="border-t-2 border-[#243b54] pt-5">
                        <div className="text-xs uppercase text-[#ff8787] mb-3">Losers Bracket (Top 16)</div>
                        <div className="flex gap-5 overflow-x-auto pb-3">
                          {groupByRound(losersSeries).map((col) => (
                            <div key={col.key} className="space-y-3 shrink-0">
                              <div className="text-[11px] uppercase text-[#ff9aa6] text-center bg-[#2e151a] py-1 rounded border border-[#6e2a34]">
                                {col.label}
                              </div>
                              <div className="space-y-3">{col.items.map(renderMatchCard)}</div>
                            </div>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                </Panel>
              )}

              {/* TAB 3: Explorar Fases (Pools -> Top 64 -> Top 32 -> Finals) */}
              {bracketTab === "round" && (
                <Panel
                  title={
                    search.trim()
                      ? `Resultados da busca "${search.trim()}" (${detail.series.length} séries)`
                      : `Partidas da Fase Selecionada (${detail.series.length} séries)`
                  }
                  subtitle="Navegue por qualquer fase de Pools ou busque qualquer jogador/dupla na chave"
                >
                  {detail.series.length === 0 ? (
                    <p className="text-xs text-[#8fa9c2]">Nenhuma partida encontrada nesta fase.</p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
                      {detail.series.map(renderMatchCard)}
                    </div>
                  )}
                </Panel>
              )}

              {/* TAB 4: Classificação Paginada */}
              {bracketTab === "standings" && (
                <Panel
                  title={`Classificação & Premiação (${detail.total_entries} inscritos)`}
                  subtitle={`Página ${detail.entries_page} de ${detail.total_entries_pages}`}
                >
                  <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-2.5">
                    {detail.entries.map((e) => {
                      const isMe = detail.user_entry?.id === e.id;
                      return (
                        <div
                          key={e.id}
                          className={`rounded-lg border px-3 py-2 flex items-center justify-between text-xs ${
                            isMe
                              ? "border-[#ffd700] bg-[#2a2310]"
                              : "border-[#274059] bg-[#101e2b]"
                          }`}
                        >
                          <div className="flex items-center gap-1.5 truncate pr-2">
                            <span className="font-num text-[#ffd700] shrink-0">
                              {e.final_placement ? `${e.final_placement}º` : `S#${e.seed}`}
                            </span>
                            {e.rank_icon && <img src={e.rank_icon} alt="" className="w-4 h-4 object-contain shrink-0" />}
                            <span className="text-white truncate">{e.entry_name}</span>
                          </div>
                          <div className="text-right shrink-0 font-num text-[11px]">
                            {e.prize_won > 0 && <div className="text-[#3dd68c]">USD {e.prize_won.toLocaleString()}</div>}
                            {e.points_won > 0 && <div className="text-[#7ae4e7]">+{e.points_won} pts</div>}
                          </div>
                        </div>
                      );
                    })}
                  </div>

                  {detail.total_entries_pages > 1 && (
                    <div className="flex items-center justify-between pt-4 mt-4 border-t border-[#243b54] text-xs">
                      <span className="text-[#8ba5bf] font-num">
                        Página {detail.entries_page} de {detail.total_entries_pages}
                      </span>
                      <div className="flex gap-2">
                        <button
                          disabled={entriesPage <= 1}
                          onClick={() => setEntriesPage((p) => Math.max(1, p - 1))}
                          className="brawl-btn-slate px-3 py-1.5 inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
                        >
                          <ChevronLeft className="w-4 h-4" /> Anterior
                        </button>
                        <button
                          disabled={entriesPage >= detail.total_entries_pages}
                          onClick={() => setEntriesPage((p) => Math.min(detail.total_entries_pages, p + 1))}
                          className="brawl-btn-slate px-3 py-1.5 inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
                        >
                          Próxima <ChevronRight className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  )}
                </Panel>
              )}
            </div>
          )}
        </>
      )}
    </div>
  );
}
