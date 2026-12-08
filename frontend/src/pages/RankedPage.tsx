import React, { useEffect, useState } from "react";
import {
  CalendarClock,
  FastForward,
  Radio,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Swords,
  Trophy,
  Users,
  UsersRound,
  X,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { LegendAvatar, OvrBadge, Panel, PlayerNameTag, RankBanner, StatBar } from "../components/UiKit";
import type { RankedOverviewData, SpamRankedSessionResult } from "../types";

export function RankedPage({
  careerId,
  onOpenMatchday,
  onOpenProfile,
  onNavigate,
  onReloadDashboard,
  onNotify,
  onSpamLockChange,
}: {
  careerId: number;
  onOpenMatchday: (seriesId: number) => void;
  onOpenProfile?: (playerId: number) => void;
  onNavigate: (tab: string) => void;
  onReloadDashboard: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
  onSpamLockChange?: (locked: boolean) => void;
}) {
  const [data, setData] = useState<RankedOverviewData | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [spammingMode, setSpammingMode] = useState<"1v1" | "2v2" | "3v3" | null>(null);
  const [selectedPartnerId, setSelectedPartnerId] = useState<number | null>(null);
  const [selectedTrioId, setSelectedTrioId] = useState<number | null>(null);
  const [spamResult, setSpamResult] = useState<SpamRankedSessionResult | null>(null);

  useEffect(() => {
    return () => {
      onSpamLockChange?.(false);
    };
  }, []);

  async function load() {
    try {
      const res = await api.getRankedOverview(careerId);
      setData(res);
      const duosList = res.user_2v2_duos && res.user_2v2_duos.length > 0
        ? res.user_2v2_duos
        : res.active_duo
          ? [res.active_duo]
          : [];
      setSelectedPartnerId((prev) => {
        if (prev && duosList.some((d: any) => d.partner?.id === prev)) return prev;
        return duosList[0]?.partner?.id ?? null;
      });
      const triosList = res.user_3v3_trios && res.user_3v3_trios.length > 0
        ? res.user_3v3_trios
        : res.active_trio
          ? [res.active_trio]
          : [];
      setSelectedTrioId((prev) => {
        if (prev && triosList.some((t: any) => t.id === prev)) return prev;
        return triosList[0]?.id ?? null;
      });
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [careerId]);

  async function handleStartRanked(mode: "1v1" | "2v2" | "3v3") {
    setBusy(true);
    try {
      const pid = mode === "2v2" ? (selectedPartnerId ?? undefined) : undefined;
      const tid = mode === "3v3" ? (selectedTrioId ?? undefined) : undefined;
      const res = await api.startRanked(careerId, mode, 1, pid, tid);
      await onReloadDashboard();
      onOpenMatchday(res.series_id);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleSpamRanked(mode: "1v1" | "2v2" | "3v3", count?: number) {
    if (busy || spammingMode) return;
    setBusy(true);
    setSpammingMode(mode);
    onSpamLockChange?.(true);
    try {
      const pid = mode === "2v2" ? (selectedPartnerId ?? undefined) : undefined;
      const tid = mode === "3v3" ? (selectedTrioId ?? undefined) : undefined;
      const payload: { mode: "1v1" | "2v2" | "3v3"; partner_id?: number; trio_id?: number; count?: number } = {
        mode,
        partner_id: pid,
        trio_id: tid,
      };
      if (count && count > 0) payload.count = count;
      const res = await api.spamRanked(careerId, payload);
      setSpamResult(res);
      const deltaStr = res.total_elo_delta >= 0 ? `+${res.total_elo_delta}` : `${res.total_elo_delta}`;
      const labelPrefix = count ? `Spammar ${res.games_played}x` : "Spammar";
      onNotify(
        `${labelPrefix} Ranked ${mode.toUpperCase()} concluído! ${res.wins}V - ${res.losses}D (${deltaStr} ELO • ${res.total_kos} KOs • ${res.total_damage_dealt.toLocaleString()} DMG)`
      );
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
      setSpammingMode(null);
      onSpamLockChange?.(false);
    }
  }

  if (loading || !data) {
    return <div className="p-10 text-center text-[#8fa9c2]">Carregando Lobby Ranked...</div>;
  }

  const { career, user_1v1, active_duo, active_ranked_series, legend_xp_list, recent_ranked } = data;
  const user2v2Duos =
    data.user_2v2_duos && data.user_2v2_duos.length > 0
      ? data.user_2v2_duos
      : active_duo
        ? [active_duo]
        : [];
  const selectedDuo =
    user2v2Duos.find((d) => d.partner?.id === selectedPartnerId) || user2v2Duos[0] || active_duo;
  const user3v3Trios =
    data.user_3v3_trios && data.user_3v3_trios.length > 0
      ? data.user_3v3_trios
      : data.active_trio
        ? [data.active_trio]
        : [];
  const selectedTrio =
    user3v3Trios.find((t: any) => t.id === selectedTrioId) || user3v3Trios[0] || data.active_trio;

  const limit = career.ranked_matches_limit || 20;
  const left = Math.max(0, limit - career.ranked_matches_this_week);
  const vp = user_1v1.valhallan_progress;
  const md101v1Done = user_1v1.md10_completed !== false;
  const md101v1Games = user_1v1.md10_games ?? 10;
  const nextReset = career.next_ranked_reset;

  return (
    <div className="space-y-6">
      {/* Anti-Exploit Simulation Lock Overlay while Spammar Ranked is running */}
      {spammingMode && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-[#07111a]/85 backdrop-blur-xs p-4">
          <div className="rounded-2xl border-2 border-[#ffd700] bg-[#102030] px-8 py-6 max-w-md w-full text-center space-y-3 shadow-[0_0_40px_rgba(255,215,0,0.28)]">
            <div className="mx-auto w-12 h-12 rounded-full border-4 border-[#38b6ff]/30 border-t-[#ffd700] animate-spin" />
            <div className="text-lg font-bold uppercase text-[#ffd700] tracking-wider">
              Simulando Ranked {spammingMode.toUpperCase()}...
            </div>
            <p className="text-xs text-[#b4c8db]">
              Calculando partidas da sessão no servidor <strong>{career.region}</strong>, atualizando ELO, XP das Lendas e estatísticas.
              A navegação fica travada até a simulação terminar.
            </p>
          </div>
        </div>
      )}

      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
            <Swords className="w-6 h-6 text-[#7ae4e7]" /> Ranked — 1v1, 2v2 &amp; 3v3 Ladder
          </h1>
          <p className="text-xs text-[#9cb5cc]">
            Partidas Ranked autênticas do Brawlhalla com sistema de{" "}
            <span className="text-[#ffd700]">Revanche (+35% ELO bônus ao vencer)</span> • Evolua o XP das suas Lendas e suba no Valhallan ao vivo!
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          {nextReset && (
            <div className="rounded-xl border-2 border-[#325170] bg-[#102030] px-3.5 py-2 text-right">
              <div className="text-[10px] uppercase text-[#ffd700] flex items-center justify-end gap-1">
                <CalendarClock className="w-3.5 h-3.5" /> Split #{career.ranked_split ?? 1} • Reset Semestral
              </div>
              <div className="text-xs font-num text-white">
                {nextReset.label} ({nextReset.date_label}) •{" "}
                <span className="text-[#7ae4e7]">
                  em {(nextReset as any).days_remaining ?? nextReset.days_until ?? 0}d
                </span>
              </div>
            </div>
          )}

          <div className="rounded-xl border-2 border-[#2c4b68] bg-[#0f1d2b] px-4 py-2 text-right">
            <div className="text-[10px] uppercase text-[#7ae4e7]">
              Jogos Ranked Hoje ({career.date_compact || `Sem ${career.week}`})
            </div>
            <div className="text-lg font-num text-white">
              <span className={left > 0 ? "text-[#ffd700]" : "text-[#ff8787]"}>{left}</span> / {limit} restantes
            </div>
          </div>
        </div>
      </div>

      {/* Active Ranked Series Alert */}
      {active_ranked_series.length > 0 && (
        <div className="rounded-xl border-2 border-[#e0a518] bg-[#2a2310] p-4 space-y-2.5">
          <div className="flex items-center gap-2 text-sm text-[#ffd700] uppercase">
            <Radio className="w-4 h-4 animate-pulse" /> Partida Ranked em Andamento ({active_ranked_series.length})
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {active_ranked_series.map((s) => (
              <div
                key={s.id}
                className="flex items-center justify-between gap-3 rounded-lg bg-[#142230] border-2 border-[#355778] p-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <LegendAvatar src={s.opponent_portrait} name={s.opponent_label || "Rival"} size="sm" borderColor="#e5484d" />
                  <div className="min-w-0">
                    <div className="text-xs text-[#7ae4e7] uppercase truncate">{s.round_label}</div>
                    <div className="text-sm text-white truncate">vs {s.opponent_label}</div>
                    <div className="text-[11px] font-num text-[#ffd700]">
                      Placar: {s.score1} - {s.score2}
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => onOpenMatchday(s.id)}
                  className="brawl-btn-gold shrink-0 px-4 py-2 text-xs uppercase cursor-pointer"
                >
                  Continuar
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Dual Queue Arena: Ranked 1v1 & Ranked 2v2 (overflow-hidden + min-w-0 prevents flex overflow!) */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* RANKED 1V1 CARD */}
        <div className="rounded-xl border-2 border-[#35637d] bg-gradient-to-b from-[#234d60] to-[#142a3a] p-5 shadow-2xl flex flex-col justify-between gap-4 overflow-hidden">
          <div className="flex flex-col sm:flex-row items-center gap-5 min-w-0">
            <div className="shrink-0 flex flex-col items-center">
              <RankBanner rankInfo={user_1v1.rank_info} />
              <div className="text-sm uppercase text-white brawl-shadow-sm mt-1">
                {md101v1Done
                  ? `${user_1v1.rank_info.tier_pt} ${user_1v1.rank_info.sub_roman}`.trim()
                  : `MD10 (${md101v1Games}/10)`}
              </div>
            </div>

            <div className="flex-1 min-w-0 w-full space-y-3">
              <div className="flex items-center justify-between gap-2 min-w-0">
                <div className="min-w-0">
                  <div className="text-[10px] uppercase text-[#7ae4e7]">RANKED 1V1 • {career.region}</div>
                  <div className="text-lg uppercase brawl-shadow-sm">
                    <PlayerNameTag
                      name={user_1v1.tagged_name}
                      isGoldName={Boolean(user_1v1.is_gold_name)}
                      legendLevel={user_1v1.main_legend_level}
                      championBadges={user_1v1.champion_badges}
                      defaultColorClass="text-white"
                      badgeSize="xs"
                    />
                  </div>
                </div>
                <div className="shrink-0">
                  <OvrBadge ovr={user_1v1.overall} />
                </div>
              </div>

              <div className="grid grid-cols-3 gap-2 text-center rounded-lg bg-[#0d1a26]/90 border border-[#2c4b68] p-2.5">
                <div className="min-w-0">
                  <div className="text-[10px] text-[#7ae4e7] uppercase">{md101v1Done ? "ELO" : "MD10"}</div>
                  <div className="text-xl font-num text-[#ffd700]">
                    {md101v1Done ? user_1v1.elo_1v1 : `${md101v1Games}/10`}
                  </div>
                </div>
                <div className="min-w-0">
                  <div className="text-[10px] text-[#7ae4e7] uppercase">V - D</div>
                  <div className="text-xl font-num text-white">
                    {user_1v1.wins_1v1}-{user_1v1.losses_1v1}
                  </div>
                </div>
                <div className="min-w-0">
                  <div className="text-[10px] text-[#7ae4e7] uppercase">{career.region}</div>
                  <div className="text-xl font-num text-white">#{user_1v1.regional_rank_1v1}</div>
                </div>
              </div>

              {/* Valhallan Live Tracker */}
              <div className="rounded-lg bg-[#0f1d2b]/90 border border-[#2a4661] p-2.5 text-[11px] space-y-1">
                <div className="flex items-center justify-between gap-2">
                  <span className="text-[#ffd700] uppercase flex items-center gap-1 truncate">
                    <Trophy className="w-3.5 h-3.5 shrink-0" /> Requisitos Valhallan (Ao Vivo)
                  </span>
                  {vp.is_valhallan && (
                    <span className="rounded bg-[#ffd700] text-[#0c1622] px-1.5 py-0.5 text-[9px] uppercase shrink-0">ATIVO</span>
                  )}
                </div>
                <div className="grid grid-cols-3 gap-1.5 font-num text-[10px]">
                  <span className={vp.elo >= vp.elo_target ? "text-[#3dd68c]" : "text-[#9cb5cc]"}>
                    ELO {vp.elo}/{vp.elo_target}
                  </span>
                  <span className={vp.wins >= vp.wins_target ? "text-[#3dd68c]" : "text-[#9cb5cc]"}>
                    Wins {vp.wins}/{vp.wins_target}
                  </span>
                  <span className={vp.regional_rank <= vp.rank_target ? "text-[#3dd68c]" : "text-[#9cb5cc]"}>
                    Top #{vp.regional_rank}/{vp.rank_target}
                  </span>
                </div>
              </div>

              {!md101v1Done && (
                <div className="rounded bg-[#2a2310] border border-[#b0861c] px-2.5 py-1.5 text-[11px] text-[#f2df9f] flex items-center gap-1.5">
                  <ShieldCheck className="w-4 h-4 text-[#ffd700] shrink-0" />
                  <span>Reset de Split! Complete {10 - md101v1Games} jogo(s) 1v1 na MD10 para revelar seu Rank oficial.</span>
                </div>
              )}

              {/* Main 1v1 Legend XP */}
              <div className="rounded-lg bg-[#0d1a26]/90 border border-[#29445e] p-2.5 flex items-center gap-3 min-w-0">
                <LegendAvatar
                  src={user_1v1.main_legend_xp.portrait_url}
                  name={user_1v1.main_legend}
                  size="sm"
                  borderColor="#ffd700"
                />
                <div className="flex-1 min-w-0">
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="text-white truncate">
                      Pick 1v1: <strong className="text-[#ffd700]">{user_1v1.main_legend}</strong>
                    </span>
                    <span className="font-num text-[#7ae4e7] shrink-0">
                      Nv. {user_1v1.main_legend_xp.level} (+{user_1v1.main_legend_xp.proficiency_bonus.toFixed(2)})
                    </span>
                  </div>
                  <div className="h-1.5 rounded-full bg-[#15283a] overflow-hidden mt-1.5">
                    <div
                      className="h-full bg-gradient-to-r from-[#38b6ff] to-[#ffd700]"
                      style={{ width: `${user_1v1.main_legend_xp.progress_pct}%` }}
                    />
                  </div>
                </div>
              </div>
            </div>
          </div>

          <div className="pt-3 border-t border-[#2f5570] flex flex-col gap-2">
            <button
              onClick={() => handleStartRanked("1v1")}
              disabled={busy || left <= 0}
              className="w-full brawl-btn-gold py-3 text-xs sm:text-sm uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
            >
              <Swords className="w-4 h-4" /> Buscar Ranked 1v1
            </button>
            <div className="grid grid-cols-2 gap-2">
              <button
                onClick={() => handleSpamRanked("1v1", Math.min(10, left))}
                disabled={busy || left <= 0}
                title="Simular 10 partidas 1v1 de uma vez (ideal para completar a MD10 em vários modos no mesmo dia!)"
                className="brawl-btn-slate border-[#38b6ff]/70 text-[#7ae4e7] py-2.5 text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
              >
                <Zap className="w-3.5 h-3.5 text-[#38b6ff]" /> Spammar 10
              </button>
              <button
                onClick={() => handleSpamRanked("1v1")}
                disabled={busy || left <= 0}
                title="Simular todo o limite diário restante de 1v1 de uma vez só"
                className="brawl-btn-slate border-[#ffd700]/60 text-[#ffd700] py-2.5 text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
              >
                <FastForward className="w-3.5 h-3.5" /> Spammar ({left})
              </button>
            </div>
          </div>
        </div>

        {/* RANKED 2V2 CARD (Multi-Partner Selector + Separate Team ELOs + Spammar Ranked) */}
        <div className="rounded-xl border-2 border-[#3a5c78] bg-gradient-to-b from-[#1e3f57] to-[#122638] p-5 shadow-2xl flex flex-col justify-between gap-4 overflow-hidden">
          {selectedDuo ? (
            <>
              {/* Multi-Duo Partner Switcher (each pair keeps its own completely separate Team ELO & MD10!) */}
              {user2v2Duos.length > 0 && (
                <div className="rounded-lg bg-[#0c1926]/90 border border-[#2d4e6e] px-3 py-2 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[10px] uppercase text-[#7ae4e7] font-bold">Parceiro Ranked 2v2:</span>
                  <select
                    value={selectedDuo.partner.id}
                    onChange={(e) => setSelectedPartnerId(Number(e.target.value))}
                    className="flex-1 min-w-44 rounded border border-[#325475] bg-[#102131] px-2.5 py-1 text-xs text-white"
                  >
                    {user2v2Duos.map((d) => (
                      <option key={d.id} value={d.partner.id}>
                        {d.partner.tagged_name || d.partner.name} •{" "}
                        {d.is_camp_duo ? "[CAMP DUO]" : "[RANKED]"} •{" "}
                        {d.md10_completed ? `ELO ${d.elo_2v2}` : `MD10 ${d.md10_games}/10`}
                      </option>
                    ))}
                  </select>
                </div>
              )}

              <div className="flex flex-col sm:flex-row items-center gap-5 min-w-0">
                <div className="shrink-0 flex flex-col items-center">
                  <RankBanner rankInfo={selectedDuo.rank_info} />
                  <div className="text-sm uppercase text-white brawl-shadow-sm mt-1">
                    {selectedDuo.md10_completed
                      ? `${selectedDuo.rank_info?.tier_pt} ${selectedDuo.rank_info?.sub_roman}`
                      : `MD10 (${selectedDuo.md10_games}/10)`}
                  </div>
                </div>

                <div className="flex-1 min-w-0 w-full space-y-3">
                  <div className="flex items-center justify-between gap-2 min-w-0">
                    <div className="min-w-0">
                      <div className="text-[10px] uppercase text-[#7ae4e7] flex items-center gap-1.5">
                        <span>RANKED 2V2 • {selectedDuo.is_camp_duo ? "DUPLA DE CAMPS" : "PARCEIRO RANKED"}</span>
                      </div>
                      <button
                        type="button"
                        onClick={() => onOpenProfile?.(selectedDuo.partner.id)}
                        className="text-base text-white hover:text-[#ffd700] hover:underline uppercase truncate brawl-shadow-sm block text-left cursor-pointer"
                      >
                        {selectedDuo.team_name}
                      </button>
                    </div>
                    <button
                      onClick={() => onNavigate("duo")}
                      className="text-[11px] text-[#7ae4e7] underline shrink-0 cursor-pointer"
                    >
                      Comp &amp; Duo
                    </button>
                  </div>

                  <div className="grid grid-cols-3 gap-2 text-center rounded-lg bg-[#0d1a26]/90 border border-[#2c4b68] p-2.5">
                    <div className="min-w-0">
                      <div className="text-[10px] text-[#7ae4e7] uppercase">
                        {selectedDuo.md10_completed ? "ELO DUPLA" : "MD10"}
                      </div>
                      <div className="text-xl font-num text-[#ffd700]">
                        {selectedDuo.md10_completed ? selectedDuo.elo_2v2 : `${selectedDuo.md10_games}/10`}
                      </div>
                    </div>
                    <div className="min-w-0">
                      <div className="text-[10px] text-[#7ae4e7] uppercase">V - D</div>
                      <div className="text-xl font-num text-white">
                        {selectedDuo.wins}-{selectedDuo.losses}
                      </div>
                    </div>
                    <div className="min-w-0">
                      <div className="text-[10px] text-[#7ae4e7] uppercase">QUÍMICA</div>
                      <div className="text-xl font-num text-[#7ae4e7]">{selectedDuo.chemistry}</div>
                    </div>
                  </div>

                  {/* Active 2v2 Comp & Weapon Meta Synergy (fully constrained with min-w-0 + overflow-hidden!) */}
                  {selectedDuo.comp && (
                    <div className="rounded-lg bg-[#0d1a26]/90 border border-[#2e4d69] p-2.5 space-y-2 overflow-hidden">
                      <div className="flex items-center justify-between gap-2 min-w-0">
                        <div className="flex items-center gap-2 min-w-0 flex-1">
                          <LegendAvatar
                            src={selectedDuo.comp.legend_a_portrait}
                            name={selectedDuo.comp.legend_a}
                            size="xs"
                            borderColor="#38b6ff"
                          />
                          <LegendAvatar
                            src={selectedDuo.comp.legend_b_portrait}
                            name={selectedDuo.comp.legend_b}
                            size="xs"
                            borderColor="#ffd700"
                          />
                          <div className="min-w-0 flex-1">
                            <div className="text-xs text-white truncate">
                              Comp: {selectedDuo.user_legend_2v2} + {selectedDuo.partner_legend_2v2}
                            </div>
                            <div className="text-[10px] text-[#9cb5cc] truncate">{selectedDuo.comp.best_pair}</div>
                          </div>
                        </div>
                        <span
                          className="shrink-0 rounded px-2 py-0.5 text-xs font-num text-[#0c1622]"
                          style={{ backgroundColor: selectedDuo.comp.color }}
                        >
                          Tier {selectedDuo.comp.comp_tier}
                        </span>
                      </div>
                      <StatBar
                        label={`Sinergia da Comp (${selectedDuo.comp.comp_synergy ?? 40}/100)`}
                        value={selectedDuo.comp.comp_synergy ?? 40}
                        color="bg-[#ffd700]"
                      />
                    </div>
                  )}

                  {!selectedDuo.md10_completed && (
                    <div className="rounded bg-[#2a2310] border border-[#b0861c] px-2.5 py-1.5 text-[11px] text-[#f2df9f] flex items-center gap-1.5">
                      <ShieldCheck className="w-4 h-4 text-[#ffd700] shrink-0" />
                      <span>MD10 real a partir de 1500 ELO! Complete 10 jogos com esta dupla para revelar o ELO Oficial.</span>
                    </div>
                  )}
                </div>
              </div>

              <div className="pt-3 border-t border-[#2f5570] flex flex-col gap-2">
                <button
                  onClick={() => handleStartRanked("2v2")}
                  disabled={busy || left <= 0}
                  className="w-full brawl-btn-blue py-3 text-xs sm:text-sm uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                >
                  <Users className="w-4 h-4" />
                  {selectedDuo.md10_completed
                    ? "Buscar Ranked 2v2"
                    : `MD10 2v2 (${selectedDuo.md10_games}/10)`}
                </button>
                <div className="grid grid-cols-2 gap-2">
                  <button
                    onClick={() => handleSpamRanked("2v2", Math.min(10, left))}
                    disabled={busy || left <= 0}
                    title="Simular 10 partidas 2v2 com esta dupla (ideal para completar a MD10 rapidamente!)"
                    className="brawl-btn-slate border-[#ffd700]/60 text-[#ffd700] py-2.5 text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                  >
                    <Zap className="w-3.5 h-3.5 text-[#ffd700]" /> Spammar 10
                  </button>
                  <button
                    onClick={() => handleSpamRanked("2v2")}
                    disabled={busy || left <= 0}
                    title="Simular todo o limite diário restante de 2v2 com esta dupla"
                    className="brawl-btn-slate border-[#38b6ff]/60 text-[#7ae4e7] py-2.5 text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                  >
                    <FastForward className="w-3.5 h-3.5" /> Spammar ({left})
                  </button>
                </div>
              </div>
            </>
          ) : (
            <div className="flex-1 flex flex-col items-center justify-center text-center py-10 space-y-3">
              <Users className="w-12 h-12 text-[#7ae4e7] opacity-70" />
              <div className="text-base text-white uppercase">Sem Dupla 2v2 Ativa</div>
              <p className="text-xs text-[#9cb5cc] max-w-sm">
                Recrute um parceiro no Duo Hub ou convide um Amigo para destravar a fila Ranked 2v2, calibragem MD10 e o Treino de Comp!
              </p>
              <button onClick={() => onNavigate("duo")} className="brawl-btn-gold px-5 py-2.5 text-xs uppercase cursor-pointer">
                Ir para Duo 2v2
              </button>
            </div>
          )}
        </div>
      </div>

      {/* RANKED 3V3 TRIO QUEUE CARD */}
      <div className="rounded-xl border-2 border-[#355e7a] bg-gradient-to-r from-[#1a344c] via-[#152840] to-[#1e2140] p-5 shadow-2xl overflow-hidden">
        {selectedTrio ? (
          <div className="flex flex-col lg:flex-row items-center justify-between gap-5">
            <div className="flex flex-col sm:flex-row items-center gap-4 min-w-0 flex-1">
              <div className="shrink-0 flex flex-col items-center">
                <RankBanner rankInfo={selectedTrio.rank_info} />
                <div className="text-xs uppercase text-white brawl-shadow-sm mt-1">
                  {selectedTrio.md10_completed
                    ? `${selectedTrio.rank_info?.tier_pt} ${selectedTrio.rank_info?.sub_roman}`
                    : `MD10 (${selectedTrio.md10_games}/10)`}
                </div>
              </div>

              <div className="flex-1 min-w-0 w-full space-y-2.5">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <div className="text-[10px] uppercase text-[#7ae4e7] flex items-center gap-1.5">
                      <UsersRound className="w-3.5 h-3.5 text-[#ffd700]" /> RANKED 3V3 •{" "}
                      {selectedTrio.is_camp_trio ? "TRIO OFICIAL DE CAMPS" : "TRIO RANKED 3V3"}
                    </div>
                    <div className="text-base text-white uppercase brawl-shadow-sm truncate">
                      {selectedTrio.team_name}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
                    {user3v3Trios.length > 1 && (
                      <select
                        value={selectedTrio.id}
                        onChange={(e) => setSelectedTrioId(Number(e.target.value))}
                        className="rounded border border-[#325475] bg-[#102131] px-2.5 py-1 text-xs text-white"
                      >
                        {user3v3Trios.map((t: any) => (
                          <option key={t.id} value={t.id}>
                            {t.team_name} • {t.md10_completed ? `ELO ${t.elo_3v3}` : `MD10 ${t.md10_games}/10`}
                          </option>
                        ))}
                      </select>
                    )}
                    <button
                      onClick={() => onNavigate("trio")}
                      className="text-[11px] text-[#7ae4e7] underline cursor-pointer"
                    >
                      Gerenciar Trio 3v3
                    </button>
                  </div>
                </div>

                <div className="grid grid-cols-3 sm:grid-cols-4 gap-2 text-center rounded-lg bg-[#0d1a26]/90 border border-[#2c4b68] p-2.5 font-num">
                  <div>
                    <div className="text-[10px] text-[#7ae4e7] uppercase">
                      {selectedTrio.md10_completed ? "ELO 3V3" : "MD10"}
                    </div>
                    <div className="text-lg text-[#ffd700]">
                      {selectedTrio.md10_completed ? selectedTrio.elo_3v3 : `${selectedTrio.md10_games}/10`}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#7ae4e7] uppercase">V - D</div>
                    <div className="text-lg text-white">
                      {selectedTrio.wins}-{selectedTrio.losses}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#7ae4e7] uppercase">QUÍMICA</div>
                    <div className="text-lg text-[#3dd68c]">{selectedTrio.chemistry}</div>
                  </div>
                  {selectedTrio.comp && (
                    <div className="hidden sm:flex flex-col items-center justify-center">
                      <div className="text-[10px] text-[#7ae4e7] uppercase">COMP 3V3</div>
                      <span
                        className="rounded px-2 py-0.5 text-xs text-[#0c1622] font-bold"
                        style={{ backgroundColor: selectedTrio.comp.color }}
                      >
                        Tier {selectedTrio.comp.comp_tier}
                      </span>
                    </div>
                  )}
                </div>
              </div>
            </div>

            <div className="w-full lg:w-72 shrink-0 flex flex-col gap-2">
              <button
                onClick={() => handleStartRanked("3v3")}
                disabled={busy || left <= 0}
                className="brawl-btn-gold py-3 text-xs sm:text-sm uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
              >
                <UsersRound className="w-4 h-4" />
                {selectedTrio.md10_completed ? "Buscar Ranked 3v3" : `MD10 3v3 (${selectedTrio.md10_games}/10)`}
              </button>
              <div className="grid grid-cols-2 gap-2">
                <button
                  onClick={() => handleSpamRanked("3v3", Math.min(10, left))}
                  disabled={busy || left <= 0}
                  title="Simular 10 partidas 3v3 (ideal para completar a MD10 rapidamente!)"
                  className="brawl-btn-slate border-[#ffd700]/60 text-[#ffd700] py-2.5 text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                >
                  <Zap className="w-3.5 h-3.5 text-[#ffd700]" /> Spammar 10
                </button>
                <button
                  onClick={() => handleSpamRanked("3v3")}
                  disabled={busy || left <= 0}
                  className="brawl-btn-slate border-[#38b6ff]/60 text-[#7ae4e7] py-2.5 text-xs uppercase tracking-wider flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                >
                  <FastForward className="w-3.5 h-3.5" /> Spammar ({left})
                </button>
              </div>
            </div>
          </div>
        ) : (
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <UsersRound className="w-8 h-8 text-[#7ae4e7]" />
              <div>
                <div className="text-sm text-white uppercase font-bold">Ranked 3v3 (Triples)</div>
                <div className="text-xs text-[#9cb5cc]">Monte seu Trio na aba Trio 3v3 para liberar a fila Ranked 3v3!</div>
              </div>
            </div>
            <button onClick={() => onNavigate("trio")} className="brawl-btn-gold px-4 py-2 text-xs uppercase cursor-pointer">
              Ir para Trio 3v3
            </button>
          </div>
        )}
      </div>

      {/* SPAMMAR RANKED RESULTS LIST PANEL */}
      {spamResult && (
        <Panel
          title={`Resultados — Spammar Ranked ${spamResult.mode.toUpperCase()} (${spamResult.games_played} partidas)`}
          subtitle={
            spamResult.team_name
              ? `Dupla: ${spamResult.team_name} • Matchmaking por média de ELO Individual 2v2 (mostrado abaixo apenas pós-partida!)`
              : "Simulação completa do seu limite diário com DMG, KOs e variação de ELO!"
          }
          action={
            <button
              onClick={() => setSpamResult(null)}
              className="brawl-btn-slate px-2.5 py-1 text-xs inline-flex items-center gap-1 cursor-pointer"
            >
              <X className="w-3.5 h-3.5" /> Fechar
            </button>
          }
        >
          {/* Totals Bar */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5 mb-4 text-center font-num">
            <div className="rounded-lg bg-[#0d1a26] border border-[#2a4561] p-2.5">
              <div className="text-[10px] uppercase text-[#7ae4e7]">Placar Sessão</div>
              <div className="text-lg text-white">
                <span className="text-[#3dd68c]">{spamResult.wins}V</span> -{" "}
                <span className="text-[#ff8787]">{spamResult.losses}D</span>
              </div>
            </div>
            <div className="rounded-lg bg-[#0d1a26] border border-[#2a4561] p-2.5">
              <div className="text-[10px] uppercase text-[#7ae4e7]">
                {spamResult.mode === "3v3" ? "ELO Trio 3v3" : spamResult.mode === "2v2" ? "ELO Dupla" : "ELO 1v1"}
              </div>
              <div className="text-base text-white">
                {spamResult.elo_before} → <span className="text-[#ffd700]">{spamResult.elo_after}</span>{" "}
                <span className={spamResult.total_elo_delta >= 0 ? "text-[#3dd68c]" : "text-[#ff8787]"}>
                  ({spamResult.total_elo_delta >= 0 ? `+${spamResult.total_elo_delta}` : spamResult.total_elo_delta})
                </span>
              </div>
            </div>
            {spamResult.mode === "2v2" && spamResult.ind2_after !== null && spamResult.ind2_after !== undefined ? (
              <div className="rounded-lg bg-[#162338] border border-[#6c5ce7] p-2.5">
                <div className="text-[10px] uppercase text-[#d8b4fe]">ELO Individual 2v2 (Pós)</div>
                <div className="text-base text-white">
                  {spamResult.ind2_before} → <span className="text-[#d8b4fe]">{spamResult.ind2_after}</span>{" "}
                  <span className={(spamResult.ind2_delta ?? 0) >= 0 ? "text-[#3dd68c]" : "text-[#ff8787]"}>
                    ({(spamResult.ind2_delta ?? 0) >= 0 ? `+${spamResult.ind2_delta}` : spamResult.ind2_delta})
                  </span>
                </div>
              </div>
            ) : (
              <div className="rounded-lg bg-[#0d1a26] border border-[#2a4561] p-2.5">
                <div className="text-[10px] uppercase text-[#7ae4e7]">Winrate</div>
                <div className="text-lg text-[#ffd700]">
                  {spamResult.games_played > 0
                    ? `${Math.round((spamResult.wins / spamResult.games_played) * 100)}%`
                    : "0%"}
                </div>
              </div>
            )}
            <div className="rounded-lg bg-[#0d1a26] border border-[#2a4561] p-2.5">
              <div className="text-[10px] uppercase text-[#7ae4e7]">DMG Dado / Sofrido</div>
              <div className="text-sm text-white mt-0.5">
                <span className="text-[#3dd68c]">{spamResult.total_damage_dealt.toLocaleString()}</span> /{" "}
                <span className="text-[#ff9aa6]">{spamResult.total_damage_taken.toLocaleString()}</span>
              </div>
            </div>
            <div className="rounded-lg bg-[#0d1a26] border border-[#2a4561] p-2.5">
              <div className="text-[10px] uppercase text-[#7ae4e7]">KOs / Quedas</div>
              <div className="text-lg text-white">
                <span className="text-[#ffd700]">{spamResult.total_kos}</span> / {spamResult.total_falls}
              </div>
            </div>
          </div>

          {/* Match-by-Match Scrollable List */}
          <div className="max-h-96 overflow-y-auto pr-1 space-y-1.5">
            {spamResult.matches.map((m) => (
              <div
                key={m.series_id}
                className={`flex flex-wrap items-center justify-between gap-2 rounded-lg border px-3 py-2 text-xs ${
                  m.won
                    ? "border-[#255c42] bg-[#0e241c]"
                    : "border-[#5c252f] bg-[#241016]"
                }`}
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span className="font-num text-[10px] text-[#8fa9c2] w-6">#{m.index}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] font-num font-bold uppercase ${
                      m.won ? "bg-[#153a2a] text-[#73e6b3]" : "bg-[#3d171f] text-[#ff9aa6]"
                    }`}
                  >
                    {m.won ? "V" : "D"}
                  </span>
                  <LegendAvatar src={m.opponent_portrait} name={m.opponent_legend} size="xs" />
                  <div className="min-w-0">
                    <div className="flex items-center gap-1.5 flex-wrap">
                      <span className="text-[#9cb5cc]">vs</span>
                      {m.opponent_id ? (
                        <button
                          type="button"
                          onClick={() => onOpenProfile?.(m.opponent_id!)}
                          className="text-white hover:text-[#ffd700] hover:underline truncate cursor-pointer"
                        >
                          {m.opponent_label}
                        </button>
                      ) : (
                        <span className="text-white truncate">{m.opponent_label}</span>
                      )}
                      {m.md10_just_completed && (
                        <span className="rounded bg-[#ffd700] text-[#0c1622] px-1.5 text-[9px] font-bold uppercase">
                          MD10 CONCLUÍDA!
                        </span>
                      )}
                    </div>
                    <div className="text-[10px] text-[#8fa9c2] truncate">
                      {m.map_name} • {m.stocks_remaining}-stock • {m.user_legend} vs {m.opponent_legend}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-3 font-num text-[11px] shrink-0">
                  <span title="DMG Dado / Sofrido" className="text-[#cfe4f5]">
                    DMG <strong className="text-[#3dd68c]">{m.damage_dealt}</strong>/
                    <span className="text-[#ff9aa6]">{m.damage_taken}</span>
                  </span>
                  <span title="KOs / Quedas" className="text-[#ffd700]">
                    {m.kos} KO
                  </span>
                  <span className={m.elo_delta >= 0 ? "text-[#3dd68c] font-bold" : "text-[#ff8787] font-bold"}>
                    {m.elo_delta >= 0 ? `+${m.elo_delta}` : m.elo_delta} ELO
                  </span>
                  {spamResult.mode === "2v2" && m.user_ind2_after !== null && m.user_ind2_after !== undefined && (
                    <span className="rounded bg-[#221a3b] border border-[#7c5ce6] px-1.5 py-0.5 text-[10px] text-[#d8b4fe]">
                      Ind {m.user_ind2_after} ({(m.user_ind2_delta ?? 0) >= 0 ? `+${m.user_ind2_delta}` : m.user_ind2_delta})
                    </span>
                  )}
                  <button
                    type="button"
                    onClick={() => onOpenMatchday(m.series_id)}
                    className="text-[10px] text-[#7ae4e7] hover:underline cursor-pointer"
                  >
                    Detalhes
                  </button>
                </div>
              </div>
            ))}
          </div>
        </Panel>
      )}

      {/* Legend XP & Proficiency Grid */}
      <Panel
        title="Proficiência de Lendas (Legend XP)"
        subtitle="Jogar partidas 1v1, 2v2 e treinos sobe o Nível de cada Lenda, concedendo um bônus sutil de proficiência em jogo"
      >
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
          {legend_xp_list.map((lx) => (
            <div
              key={lx.legend_name}
              className="rounded-xl border-2 border-[#26415a] bg-[#0f1d2b] p-3 flex items-center gap-3 min-w-0"
            >
              <LegendAvatar src={lx.portrait_url} name={lx.legend_name} size="sm" borderColor="#38b6ff" />
              <div className="flex-1 min-w-0">
                <div className="flex items-center justify-between gap-1">
                  <span className="text-sm text-white truncate">{lx.legend_name}</span>
                  <span className="rounded bg-[#1a334a] px-1.5 py-0.5 text-[10px] font-num text-[#ffd700] shrink-0">
                    Nv. {lx.level}
                  </span>
                </div>
                <div className="h-1.5 rounded-full bg-[#182c3f] overflow-hidden my-1.5">
                  <div
                    className="h-full bg-gradient-to-r from-[#38b6ff] to-[#ffd700]"
                    style={{ width: `${lx.progress_pct}%` }}
                  />
                </div>
                <div className="flex items-center justify-between text-[10px] text-[#90aac2] font-num">
                  <span className="flex items-center gap-0.5 text-[#7ae4e7]">
                    <Sparkles className="w-3 h-3" /> +{lx.proficiency_bonus.toFixed(2)} bônus
                  </span>
                  <span>
                    {lx.wins}V / {lx.games_played}J
                  </span>
                </div>
              </div>
            </div>
          ))}
        </div>
      </Panel>

      {/* Recent Ranked Match History */}
      <Panel
        title="Histórico Recente de Ranked"
        subtitle={`${recent_ranked.length} partida(s) Ranked concluída(s) • Clique em qualquer partida para ver detalhes ou pedir revanche`}
      >
        {recent_ranked.length === 0 ? (
          <p className="text-xs text-[#8fa9c2] text-center py-6">
            Nenhuma partida Ranked jogada ainda. Entre na fila 1v1 ou 2v2 acima!
          </p>
        ) : (
          <div className="space-y-2">
            {recent_ranked.map((s) => (
              <div
                key={s.id}
                onClick={() => onOpenMatchday(s.id)}
                className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-[#243d54] hover:border-[#38b6ff] bg-[#0f1c29] px-3.5 py-2.5 cursor-pointer transition"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] uppercase font-num shrink-0 ${
                      s.user_won ? "bg-[#153a2a] text-[#73e6b3]" : "bg-[#3d171f] text-[#ff9aa6]"
                    }`}
                  >
                    {s.user_won ? "VITÓRIA" : "DERROTA"}
                  </span>
                  <LegendAvatar src={s.opponent_portrait} name={s.opponent_label || "Rival"} size="xs" />
                  <div className="min-w-0">
                    <div className="text-xs text-white flex items-center gap-1.5">
                      <span className="truncate">vs {s.opponent_label}</span>
                      {s.is_rematch ? (
                        <span className="inline-flex items-center gap-0.5 rounded bg-[#2a2310] border border-[#b0861c] px-1.5 py-0.5 text-[9px] text-[#ffd700] uppercase shrink-0">
                          <RotateCcw className="w-2.5 h-2.5" /> Revanche
                        </span>
                      ) : null}
                    </div>
                    <div className="text-[10px] text-[#8fa9c2] truncate">
                      {s.mode.toUpperCase()} • {s.round_label}
                    </div>
                  </div>
                </div>

                <div className="flex items-center gap-4 text-xs font-num shrink-0">
                  <span className="text-white text-sm">
                    {s.score1} - {s.score2}
                  </span>
                  <span className={(s.elo_delta_user ?? 0) >= 0 ? "text-[#3dd68c]" : "text-[#ff8787]"}>
                    {(s.elo_delta_user ?? 0) >= 0 ? `+${s.elo_delta_user ?? 0}` : s.elo_delta_user} ELO
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
