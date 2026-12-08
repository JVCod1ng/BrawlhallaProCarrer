import React, { useState } from "react";
import {
  AlertTriangle,
  Award,
  CalendarDays,
  ChevronRight,
  Coins,
  Dumbbell,
  Flame,
  Gamepad2,
  Heart,
  Mail,
  MessageCircle,
  Radio,
  SkipForward,
  Sparkles,
  Swords,
  UserPlus,
  Users,
  Video,
  X,
  Zap,
} from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { api } from "../api/client";
import { DuoInteractionsPanel } from "../components/DuoInteractionsPanel";
import { ZattanaChatModal } from "../components/ZattanaChatModal";
import {
  BotDiffBadge,
  LegendAvatar,
  OvrBadge,
  Panel,
  PlayerNameTag,
  RankBanner,
  StatBar,
  TierBadge,
} from "../components/UiKit";
import type { DashboardData } from "../types";

const TRAINING_OPTIONS = [
  { id: "mechanics", title: "Treino Mecânico", desc: "XP diário de Neutral, Punish, Edgeguard + Legend XP", energy: "-18 Energia", icon: Dumbbell },
  { id: "scrims_2v2", title: "Scrims de 2v2", desc: "XP de Teamplay/Neutral + Química com Duo", energy: "-16 Energia", icon: Users },
  { id: "vod_review", title: "VOD Review & Lab", desc: "XP de Mental/Clutch e Edgeguard + Moral", energy: "-10 Energia", icon: Video },
  { id: "rest", title: "Descanso & Reset", desc: "+32 Energia, +8 Moral, +Forma", energy: "Recupera", icon: Sparkles },
];

export function DashboardPage({
  data,
  onReload,
  onOpenMatchday,
  onOpenProfile,
  onNavigate,
  onNotify,
}: {
  data: DashboardData;
  onReload: () => Promise<void>;
  onOpenMatchday: (seriesId: number) => void;
  onOpenProfile?: (playerId: number) => void;
  onNavigate: (tab: string) => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [busy, setBusy] = useState(false);
  const [chatCharKey, setChatCharKey] = useState<string | null>(null);
  const { career, user, active_duo, active_contract, active_series, next_event, schedule, news } = data;
  const upcomingEvents = data.upcoming_events ?? schedule;
  const pendingCampInvites = data.pending_camp_invites ?? [];
  const friends = data.friends ?? [];
  const secretBonds = data.secret_bonds ?? (data.secret_bond ? [data.secret_bond] : []);
  const unreadSecretBonds = secretBonds.filter((b: any) => (b.unread_count ?? 0) > 0);
  const onlineFriends = friends.filter((f) => f.is_online);
  const rankedLimit = career.ranked_matches_limit ?? 20;
  const rankedLeft = Math.max(0, rankedLimit - career.ranked_matches_this_week);

  async function handleTrain(focus: string) {
    setBusy(true);
    try {
      const res = await api.train(career.id, focus);
      const ch = res.changes || {};
      const parts: string[] = [];
      if (ch.points_gained && Object.keys(ch.points_gained).length > 0) {
        parts.push(
          ...Object.entries(ch.points_gained).map(([k, v]) => `UP +${v} ${k.toUpperCase()}!`)
        );
      }
      if (ch.xp_added) {
        parts.push(
          ...Object.entries(ch.xp_added).map(([k, v]) => `+${v} XP ${k}`)
        );
      }
      if (ch.duo_chemistry) parts.push(`+${ch.duo_chemistry} Química`);
      if (ch.fanbase) parts.push(`+${ch.fanbase} Fãs`);
      if (ch.cash) parts.push(`+USD ${ch.cash}`);
      if (ch.energy) parts.push(`Energia ${ch.energy > 0 ? `+${ch.energy}` : ch.energy}`);
      if (ch.legend_xp?.leveled_up) {
        parts.push(`${ch.legend_xp.legend_name} subiu para Nv. ${ch.legend_xp.level}!`);
      }
      onNotify(`Treino concluído! (${parts.join(" • ") || "Progresso salvo"})`);
      await onReload();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleAdvanceDay(payload: { days?: number; skip_to_event?: boolean }) {
    setBusy(true);
    try {
      const res = await api.advanceDay(career.id, payload);
      const orgPart =
        res.org_net && res.org_net !== 0
          ? ` • Caixa ORG: ${res.org_net > 0 ? "+" : ""}USD ${Math.round(res.org_net).toLocaleString()}`
          : "";
      const payPart =
        res.weekly_income > 0 ? ` • Salário/Sponsors: +USD ${Math.round(res.weekly_income).toLocaleString()}` : "";
      if (res.ranked_reset) {
        onNotify(
          `RESET DE RANKED (Split #${res.ranked_reset.split_number} • ${res.ranked_reset.label})! ELO 1v1 ajustado (${res.ranked_reset.old_elo_1v1} → ${res.ranked_reset.new_elo_1v1}) • Nova MD10 iniciada!`
        );
      } else if (res.tournament_invites_sent && res.tournament_invites_sent.length > 0) {
        onNotify(
          `${res.date_label}: ${res.tournament_invites_sent.length} Convite(s) de Campeonato chegaram nos E-mails! Aceite ou Recuse para prosseguir.${orgPart}`
        );
      } else if (res.season_rolled) {
        onNotify(`Feliz Ano Novo! Temporada ${res.season} iniciada em ${res.date_label}!${payPart}${orgPart}`);
      } else {
        onNotify(
          `${res.date_label} (+${res.days_advanced} ${res.days_advanced === 1 ? "dia" : "dias"})${payPart}${orgPart}`
        );
      }
      await onReload();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handlePlayFriend2v2(friendPlayerId: number, friendName: string) {
    setBusy(true);
    try {
      const res = await api.play2v2WithFriend(career.id, friendPlayerId);
      await onReload();
      onNotify(`Lobby Ranked 2v2 iniciado com ${friendName}!`);
      onOpenMatchday(res.series_id);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleDismissFriendInvite(friendPlayerId: number) {
    setBusy(true);
    try {
      await api.dismissFriendInvite(career.id, friendPlayerId);
      await onReload();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleStartRanked(mode: "1v1" | "2v2") {
    setBusy(true);
    try {
      const res = await api.startRanked(career.id, mode, 1);
      await onReload();
      onOpenMatchday(res.series_id);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  const maxLen = Math.max(data.elo_history_1v1.length, data.elo_history_2v2.length);
  const chartData = Array.from({ length: maxLen }, (_, idx) => {
    const h1 = data.elo_history_1v1[idx];
    const h2 = data.elo_history_2v2[idx];
    const label = h1 ? `T${h1.season}S${h1.week}` : h2 ? `T${h2.season}S${h2.week}` : `#${idx + 1}`;
    return { label, elo1v1: h1?.elo_after ?? null, elo2v2: h2?.elo_after ?? null };
  });

  const tournamentPending = active_series.filter((s) => s.tournament_id !== null);
  const rInfo = user.rank_info;

  return (
    <div className="space-y-6">
      {/* Authentic Brawlhalla Ranked Lobby Hero */}
      <div className="rounded-xl border-2 border-[#35637d] bg-gradient-to-b from-[#265468] to-[#173244] p-5 md:p-6 shadow-2xl">
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-center">
          {/* Official Ranked Banner + Elo Chains */}
          <div className="xl:col-span-3 flex flex-col items-center justify-center">
            <RankBanner rankInfo={rInfo} />
            <div className="mt-1 text-center">
              <div className="text-lg uppercase text-white brawl-shadow">
                {user.md10_1v1_completed === false
                  ? `MD10 1V1 (${user.md10_1v1_games ?? 0}/10)`
                  : rInfo
                    ? `${rInfo.tier_pt} ${rInfo.sub_roman}`.trim()
                    : "RANKED 1V1"}
              </div>
              <button
                type="button"
                onClick={() => onOpenProfile?.(user.id)}
                title="Abrir Meu Perfil Oficial"
                className="text-xs text-[#7ae4e7] flex items-center justify-center gap-1 mt-0.5 hover:underline cursor-pointer mx-auto"
              >
                <PlayerNameTag
                  name={user.tagged_name || user.name}
                  isGoldName={Boolean(user.is_gold_name)}
                  legendLevel={user.main_legend_level}
                  championBadges={user.champion_badges}
                  defaultColorClass="text-[#7ae4e7]"
                  badgeSize="xs"
                />
              </button>
              {user.equipped_title && (
                <div className="mt-1 inline-flex items-center gap-1 rounded-full bg-gradient-to-r from-[#3d2c05] via-[#2b2006] to-[#3d2c05] border border-[#f5c52b] px-2.5 py-0.5 text-[10px] text-[#ffd700] uppercase tracking-wider font-bold">
                  ★ {user.equipped_title}
                </div>
              )}
              {user.elo_1v1 >= 2000 && (user.regional_rank_1v1 ?? 999) <= 100 && user.wins_1v1 < 100 && (
                <div className="mt-1 rounded bg-[#2a2310] border border-[#b0861c] px-2 py-0.5 text-[10px] text-[#ffd700] font-num">
                  Valhallan: {user.wins_1v1}/100 vitórias
                </div>
              )}
            </div>
          </div>

          {/* Official Brawlhalla Backmold Stats + Mini Molds */}
          <div className="xl:col-span-5 flex flex-col items-center gap-3">
            <div className="brawl-mold-main w-full max-w-[460px] px-6 py-4">
              <div className="flex items-center justify-between">
                <button
                  type="button"
                  onClick={() => onOpenProfile?.(user.id)}
                  title="Ver Perfil, Troféus & Títulos"
                  className="flex items-center gap-2.5 text-left group cursor-pointer"
                >
                  <LegendAvatar src={user.legend_portrait} name={user.main_legend} size="sm" borderColor="#ffd700" />
                  <div>
                    <div className="text-base uppercase brawl-shadow-sm group-hover:underline">
                      <PlayerNameTag
                        name={user.name}
                        isGoldName={Boolean(user.is_gold_name)}
                        legendLevel={user.main_legend_level}
                        championBadges={user.champion_badges}
                        defaultColorClass="text-white"
                        badgeSize="xs"
                      />
                    </div>
                    <div className="text-[11px] text-[#7ae4e7] flex items-center gap-1.5 flex-wrap">
                      <span>
                        {user.org_name || (active_contract ? active_contract.org_name : "Free Agent")} •{" "}
                        {career.bootcamp_region && (career.bootcamp_weeks_remaining ?? 0) > 0 ? (
                          <span className="text-[#ffd700]">
                            Bootcamp {career.bootcamp_region} ({career.bootcamp_weeks_remaining}s)
                          </span>
                        ) : (
                          user.region
                        )}
                      </span>
                      {user.main_legend_level ? (
                        <span
                          className={`rounded px-1.5 py-[1px] text-[10px] font-num font-bold ${
                            user.main_legend_level >= 100
                              ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                              : "bg-[#143047] border border-[#2f5d80] text-[#7ae4e7]"
                          }`}
                        >
                          {user.main_legend} Nv.{user.main_legend_level}
                        </span>
                      ) : null}
                      {user.career_phase === "prime" && (
                        <span
                          title="NO PRIME: +1.8 poder em partidas e +20% Fanbase em campeonatos!"
                          className="rounded px-1.5 py-[1px] text-[10px] font-bold uppercase bg-gradient-to-r from-[#522806] to-[#3d1706] border border-[#f59e0b] text-[#ffd700] shadow-sm"
                        >
                          🔥 NO PRIME
                        </span>
                      )}
                      {user.career_phase === "slump" && (
                        <span
                          title="EM SLUMP: Descanse no Treino ou troque sua Lenda Principal no Perfil para recuperar a confiança!"
                          className="rounded px-1.5 py-[1px] text-[10px] font-bold uppercase bg-[#132538] border border-[#60a5fa] text-[#93c5fd]"
                        >
                          ❄️ EM SLUMP
                        </span>
                      )}
                      {user.lan_badge && (
                        <span
                          title={`Fator LAN (${user.lan_badge.value}/99): ${user.lan_badge.label} — influencia sua performance em LANs e BCX!`}
                          className="rounded px-1.5 py-[1px] text-[10px] font-num font-bold bg-[#0d1c2b] border border-[#2f5575]"
                          style={{ color: user.lan_badge.color || "#7ae4e7" }}
                        >
                          LAN {user.lan_badge.value}
                        </span>
                      )}
                    </div>
                  </div>
                </button>
                <div className="flex items-center gap-2">
                  <OvrBadge ovr={user.overall} />
                  <span className="text-[11px] text-[#a7c2d9] font-num">POT {user.potential}</span>
                </div>
              </div>

              <div className="brawl-divider my-2.5" />

              <div className="grid grid-cols-3 text-center gap-2">
                <div>
                  <div className="text-[11px] text-[#7ae4e7] uppercase">WINS 1V1</div>
                  <div className="text-3xl text-white font-num brawl-shadow">{user.wins_1v1}</div>
                </div>
                <div>
                  <div className="text-[11px] text-[#7ae4e7] uppercase">ELO RATING</div>
                  <div className="text-3xl text-[#ffd700] font-num brawl-shadow">{user.elo_1v1}</div>
                </div>
                <div>
                  <div className="text-[11px] text-[#7ae4e7] uppercase">BEST ELO</div>
                  <div className="text-2xl text-white font-num brawl-shadow mt-1">
                    {user.md10_1v1_completed === false ? 0 : (user.peak_elo_1v1 ?? user.elo_1v1)}
                  </div>
                </div>
              </div>
            </div>

            <div className="grid grid-cols-2 gap-3 w-full max-w-[460px]">
              <div className="brawl-mold-mini px-4 py-3 text-center">
                <div className="text-[10px] text-[#7ae4e7] uppercase">BEST LEGEND</div>
                <div className="text-base text-white uppercase brawl-shadow-sm truncate">
                  {user.equipped_skin_name || user.main_legend}
                </div>
                <div className="text-[10px] text-[#9eb7cd]">
                  {user.equipped_skin_name ? `${user.main_legend} • ` : ""}
                  {user.weapon1} / {user.weapon2}
                  {user.main_legend_xp ? (
                    <span className="text-[#ffd700] font-num"> • Nv.{user.main_legend_xp.level}</span>
                  ) : null}
                </div>
              </div>
              <div className="brawl-mold-mini px-4 py-3 text-center">
                <div className="text-[10px] text-[#7ae4e7] uppercase">{user.region} RANK / PR</div>
                <div className="text-base text-[#ffd700] font-num brawl-shadow-sm">
                  #{user.regional_rank_1v1} <span className="text-xs text-[#7ae4e7]">• PR #{user.pr_rank_region_1v1 ?? "-"}</span>
                </div>
                <div className="text-[10px] text-[#9eb7cd] font-num">
                  Global #{user.global_rank_1v1} • PR {Math.round(user.pr_score_1v1 ?? 0)} pts
                </div>
              </div>
            </div>
          </div>

          {/* Right: Calendar, Status & Ranked 1v1 Queue */}
          <div className="xl:col-span-4 space-y-3">
            <div className="rounded-xl bg-[#0e1c29]/90 border-2 border-[#2a4863] p-4 space-y-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <div className="text-[10px] text-[#7ae4e7] uppercase flex items-center gap-1.5">
                    <span>Temporada {career.season} • Dia {career.day_of_year ?? 1}/{career.days_in_year ?? 365}</span>
                  </div>
                  <div className="text-lg sm:text-xl text-white uppercase brawl-shadow-sm leading-tight mt-0.5">
                    {career.date_compact || `Semana ${career.week}`}
                  </div>
                  <button
                    onClick={() => onNavigate("calendar")}
                    className="text-[10px] text-[#7ae4e7] hover:text-[#ffd700] underline inline-flex items-center gap-1 mt-0.5 cursor-pointer"
                  >
                    <CalendarDays className="w-3 h-3" /> Abrir Calendário Completo →
                  </button>
                </div>
                <div className="text-right text-xs space-y-1 shrink-0">
                  <div className="flex items-center justify-end gap-1 text-[#ffd700] font-num">
                    <Coins className="w-3.5 h-3.5" /> USD {career.cash.toLocaleString("en-US", { maximumFractionDigits: 0 })}
                  </div>
                  <div className="flex items-center justify-end gap-1 text-[#7ae4e7] font-num">
                    <Flame className="w-3.5 h-3.5 text-orange-400" /> {career.fanbase.toLocaleString()} Fãs
                  </div>
                </div>
              </div>

              <div className="grid grid-cols-2 gap-2 text-xs">
                <div
                  title={
                    career.zattana_org_energy_buff
                      ? `Energia recarrega mais rápido (+${career.daily_energy_recovery ?? 22}/dia — Buff ORG Zattana!)`
                      : `Recuperação diária: +${career.daily_energy_recovery ?? 10}/dia`
                  }
                  className={`rounded bg-[#162738] border px-2.5 py-1.5 flex items-center justify-between ${
                    career.zattana_org_energy_buff ? "border-emerald-400/70" : "border-[#29435c]"
                  }`}
                >
                  <span className="text-[#8ba5bf] flex items-center gap-1">
                    <Zap className="w-3.5 h-3.5 text-emerald-400" /> Energia
                    {career.zattana_org_energy_buff && (
                      <span className="text-[9px] font-bold text-emerald-300 bg-emerald-500/15 border border-emerald-400/40 rounded px-1">
                        +⚡
                      </span>
                    )}
                  </span>
                  <span className="font-num text-white">{career.energy}%</span>
                </div>
                <div className="rounded bg-[#162738] border border-[#29435c] px-2.5 py-1.5 flex items-center justify-between">
                  <span className="text-[#8ba5bf] flex items-center gap-1">
                    <Award className="w-3.5 h-3.5 text-[#ffd700]" /> Rep
                  </span>
                  <span className="font-num text-white">{career.reputation}/100</span>
                </div>
              </div>

              {next_event && (
                <button
                  onClick={() => onNavigate("calendar")}
                  className="relative w-full text-left rounded-lg overflow-hidden border border-[#325270] hover:border-[#ffd700] transition cursor-pointer"
                >
                  {next_event.banner_image && (
                    <img
                      src={next_event.banner_image}
                      alt={next_event.name}
                      className="w-full h-16 object-cover opacity-55"
                    />
                  )}
                  <div className="absolute inset-0 bg-gradient-to-r from-[#0b1622]/95 via-[#0b1622]/75 to-transparent p-2.5 flex items-center justify-between">
                    <div className="min-w-0 pr-2">
                      <div className="text-[10px] text-[#ffd700] uppercase font-num">
                        {next_event.days_until === 0
                          ? "HOJE • DIA DE CAMPEONATO!"
                          : next_event.days_until === 1
                            ? `AMANHÃ • ${next_event.date_label}`
                            : `${next_event.date_label || `SEM ${next_event.week}`} • EM ${next_event.days_until ?? "?"} DIAS`}
                      </div>
                      <div className="text-sm text-white brawl-shadow-sm truncate">{next_event.name}</div>
                    </div>
                    <TierBadge tier={next_event.tier} />
                  </div>
                </button>
              )}

              {pendingCampInvites.length > 0 ? (
                <button
                  onClick={() => onNavigate("inbox")}
                  className="brawl-btn-gold w-full py-3 text-sm uppercase tracking-wider flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Mail className="w-5 h-5" /> Responder Convites Camp ({pendingCampInvites.length})
                </button>
              ) : tournamentPending.length > 0 ? (
                <button
                  onClick={() => onOpenMatchday(tournamentPending[0].id)}
                  className="brawl-btn-gold w-full py-3 text-sm uppercase tracking-wider flex items-center justify-center gap-2 cursor-pointer"
                >
                  <Gamepad2 className="w-5 h-5" /> Jogar Matchday ({tournamentPending.length})
                </button>
              ) : (
                <div className="grid grid-cols-12 gap-2">
                  <button
                    onClick={() => handleAdvanceDay({ days: 1 })}
                    disabled={busy}
                    className="col-span-7 brawl-btn-gold py-2.5 text-xs uppercase tracking-wider flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    Avançar 1 Dia <ChevronRight className="w-4 h-4" />
                  </button>
                  <button
                    onClick={() => handleAdvanceDay({ skip_to_event: true })}
                    disabled={busy}
                    title="Pular dias automaticamente até o próximo Campeonato"
                    className="col-span-5 brawl-btn-slate border-[#ffd700]/50 py-2.5 text-[11px] text-[#ffd700] uppercase flex items-center justify-center gap-1 cursor-pointer disabled:opacity-50"
                  >
                    <SkipForward className="w-3.5 h-3.5" /> Próx. Camp
                  </button>
                </div>
              )}

              {/* Quick Ranked Shortcut */}
              <div className="pt-1 space-y-1.5">
                <div className="flex items-center justify-between text-[10px] text-[#8ba5bf] uppercase">
                  <span>Fila Ranked Diária</span>
                  <button
                    onClick={() => onNavigate("ranked")}
                    className="font-num text-[#7ae4e7] underline cursor-pointer"
                  >
                    {rankedLeft}/{rankedLimit} hoje • Aba Ranked →
                  </button>
                </div>
                <button
                  onClick={() => handleStartRanked("1v1")}
                  disabled={busy || rankedLeft <= 0}
                  className="brawl-btn-blue w-full py-2.5 text-xs uppercase tracking-wide flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                >
                  <Swords className="w-3.5 h-3.5" /> Buscar Partida Ranked 1v1
                </button>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Proactive Secret Chat Unread Notification Banner (Zattana / Unlocked Secret Protocol) */}
      {unreadSecretBonds.length > 0 && (
        <div className="flex flex-wrap gap-3">
          {unreadSecretBonds.map((sb: any) => (
            <button
              key={sb.character_key}
              type="button"
              onClick={() => setChatCharKey(sb.character_key || "zattana")}
              className="flex-1 min-w-[260px] rounded-xl border-2 border-[#c084fc]/80 bg-gradient-to-r from-[#28153b] via-[#1c1733] to-[#132036] px-4 py-3 flex items-center justify-between gap-3 text-left cursor-pointer hover:brightness-110 shadow-[0_0_20px_rgba(168,85,247,0.2)] transition"
            >
              <div className="flex items-center gap-3 min-w-0">
                <div className="relative shrink-0">
                  <LegendAvatar
                    src={sb.legend_portrait}
                    name={sb.name}
                    size="sm"
                    borderColor={sb.is_dating ? "#f43f5e" : "#c084fc"}
                  />
                  <span className="absolute -top-1 -right-1 rounded-full bg-gradient-to-r from-[#ec4899] to-[#a855f7] text-white text-[9px] font-num font-bold px-1.5 py-[1px] shadow">
                    {sb.unread_count}
                  </span>
                </div>
                <div className="min-w-0">
                  <div className="text-xs font-bold text-[#f3e8ff] flex items-center gap-1.5">
                    <MessageCircle className="w-3.5 h-3.5 text-pink-400" />
                    {sb.name} enviou {sb.unread_count > 1 ? `${sb.unread_count} novas mensagens` : "uma nova mensagem"}!
                  </div>
                  <div className="text-[11px] text-[#b9a7d6] truncate">
                    Clique para abrir o Chat Privado ({sb.is_dating ? "Namorada 💖" : `Afinidade ${sb.affinity}/100`})
                  </div>
                </div>
              </div>
              <span className="rounded-lg bg-gradient-to-r from-[#9333ea] to-[#ec4899] px-3 py-1.5 text-[11px] font-bold text-white uppercase shrink-0">
                Responder
              </span>
            </button>
          ))}
        </div>
      )}

      {/* Mandatory Camp Invites Alert */}
      {pendingCampInvites.length > 0 && (
        <div className="rounded-xl border-2 border-[#ffd700] bg-gradient-to-r from-[#2c230f] to-[#1a293a] p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <AlertTriangle className="w-6 h-6 text-[#ffd700] shrink-0" />
            <div>
              <div className="text-sm text-[#ffd700] uppercase brawl-shadow-sm">
                Convite(s) de Campeonato nos E-mails ({pendingCampInvites.length})
              </div>
              <div className="text-xs text-[#ebd89b]">
                Você precisa <strong>Aceitar</strong> ou <strong>Recusar</strong> cada convite de Camp antes de avançar o dia:{" "}
                {pendingCampInvites.map((i) => i.payload?.mode?.toUpperCase() || "CAMP").join(" • ")}
              </div>
            </div>
          </div>
          <button
            onClick={() => onNavigate("inbox")}
            className="brawl-btn-gold px-4 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer"
          >
            <Mail className="w-4 h-4" /> Abrir E-mails
          </button>
        </div>
      )}

      {/* Official Camp Duo Active Interactions / Missions Banner */}
      {data.duo_interactions && (data.duo_interactions.active?.length || 0) > 0 && (
        <DuoInteractionsPanel
          careerId={career.id}
          interactionsData={data.duo_interactions}
          compact
          onResponded={onReload}
          onNotify={onNotify}
          onNavigate={onNavigate}
        />
      )}

      {/* Active Matches Alert */}
      {active_series.length > 0 && (
        <div className="rounded-xl border-2 border-[#e0a518] bg-[#2a2310] p-4 space-y-3">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2 text-[#ffd700] uppercase text-sm tracking-wider brawl-shadow-sm">
              <Radio className="w-4 h-4 animate-pulse" /> Partidas Ativas Aguardando Você ({active_series.length})
            </div>
            <span className="text-xs text-[#e3cf98]">
              Jogue no Brawlhalla (Leitor .replay + Report Automático) ou simule
            </span>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {active_series.map((s) => (
              <div
                key={s.id}
                className="flex items-center justify-between gap-3 rounded-lg bg-[#142230] border-2 border-[#32516e] p-3"
              >
                <div className="flex items-center gap-3 min-w-0">
                  <LegendAvatar src={s.opponent_portrait} name={s.opponent_label || "Rival"} size="sm" borderColor="#e5484d" />
                  <div className="min-w-0">
                    <div className="flex items-center gap-2">
                      <TierBadge tier={s.tournament_tier || "ranked"} />
                      <span className="text-[11px] text-[#7ae4e7] uppercase">
                        {s.mode} • MD{s.best_of}
                      </span>
                    </div>
                    <div className="text-sm text-white truncate mt-0.5">vs {s.opponent_label}</div>
                    <div className="text-[11px] text-[#90aac2]">
                      {s.tournament_name || `Ranked ${s.mode.toUpperCase()}`} • {s.round_label} •{" "}
                      <span className="text-[#ffd700] font-num">
                        {s.score1} - {s.score2}
                      </span>
                    </div>
                  </div>
                </div>
                <button
                  onClick={() => onOpenMatchday(s.id)}
                  className="brawl-btn-gold shrink-0 px-4 py-2 text-xs uppercase cursor-pointer"
                >
                  Jogar
                </button>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Middle Grid: Duo 2v2 (Ranked 2v2 + MD10 + Camps) + Pro Attributes + Weekly Training */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel
          title="Dupla 2v2 & Fila Ranked"
          subtitle={
            active_duo
              ? active_duo.md10_completed
                ? `Química ${active_duo.chemistry}/100 • Rank #${active_duo.rank_2v2 ?? "-"}`
                : `MD10 de Calibragem: ${active_duo.md10_games}/10 jogos`
              : "Sem parceiro ativo"
          }
          className="lg:col-span-4"
          action={
            <button onClick={() => onNavigate("duo")} className="text-xs text-[#7ae4e7] underline cursor-pointer">
              Trocar Duo
            </button>
          }
        >
          {active_duo ? (
            <div className="space-y-3">
              <div className="flex items-center justify-between gap-3">
                <div className="flex items-center gap-3 min-w-0">
                  <LegendAvatar
                    src={active_duo.partner.legend_portrait}
                    name={active_duo.partner.name}
                    size="md"
                    borderColor="#7ae4e7"
                  />
                  <div className="min-w-0">
                    <button
                      type="button"
                      onClick={() => onOpenProfile?.(active_duo.partner.id)}
                      className="text-sm text-white hover:text-[#ffd700] hover:underline truncate block text-left cursor-pointer"
                    >
                      {active_duo.partner.tagged_name || active_duo.partner.name}
                    </button>
                    <div className="text-xs text-[#8fa9c2] truncate">
                      {active_duo.partner.main_legend} • OVR {active_duo.partner.overall}
                    </div>
                    <div className="mt-1 flex flex-wrap items-center gap-1.5">
                      <BotDiffBadge difficulty={active_duo.partner_bot_difficulty.difficulty} />
                      {active_duo.same_org && (
                        <span className="rounded bg-[#13384d] border border-[#38b6ff] px-1.5 py-0.5 text-[9px] text-[#7ae4e7] uppercase">
                          Sinergia ORG (+2 OVR)
                        </span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="text-right shrink-0 flex flex-col items-end">
                  {active_duo.rank_info && (
                    <img
                      src={active_duo.rank_info.icon_url}
                      alt={active_duo.rank_info.tier_pt}
                      className="w-8 h-8 object-contain"
                    />
                  )}
                  <div className="text-[10px] text-[#7ae4e7] uppercase">
                    {active_duo.md10_completed ? "ELO 2V2" : "MD10"}
                  </div>
                  <div className="text-xl text-[#ffd700] font-num">
                    {active_duo.md10_completed ? active_duo.elo_2v2 : "???"}
                  </div>
                </div>
              </div>

              {!active_duo.md10_completed && (
                <div className="rounded-lg bg-[#2a2310] border border-[#b0861c] p-2.5 space-y-1.5">
                  <div className="flex justify-between text-[11px]">
                    <span className="text-[#ffd700] uppercase">Calibragem MD10</span>
                    <span className="font-num text-white">{active_duo.md10_games} / 10</span>
                  </div>
                  <div className="h-2 rounded-full bg-[#101e2b] overflow-hidden">
                    <div
                      className="h-full bg-[#ffd700] transition-all"
                      style={{ width: `${Math.min(100, (active_duo.md10_games / 10) * 100)}%` }}
                    />
                  </div>
                  <div className="text-[10px] text-[#e3cf98]">
                    Jogue 10 partidas 2v2 com esta dupla para revelar o Elo Oficial no Ranking 2v2.
                  </div>
                </div>
              )}

              <StatBar label="Química de Dupla" value={active_duo.chemistry} color="bg-[#7ae4e7]" />

              <div className="text-[11px] text-[#8fa9c2] flex justify-between font-num">
                <span>Recorde: {active_duo.wins}V - {active_duo.losses}D</span>
                <span>Pts Circuito: {active_duo.circuit_points}</span>
              </div>

              {/* Ranked 2v2 Queue Button */}
              <div className="pt-1 border-t border-[#243b54]">
                <button
                  onClick={() => handleStartRanked("2v2")}
                  disabled={busy || rankedLeft <= 0}
                  className="brawl-btn-gold w-full py-2.5 text-xs uppercase tracking-wide flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                >
                  <Users className="w-3.5 h-3.5" />
                  {active_duo.md10_completed ? "Buscar Partida Ranked 2v2" : `Buscar MD10 2v2 (${active_duo.md10_games}/10)`}
                </button>
              </div>
            </div>
          ) : (
            <button onClick={() => onNavigate("duo")} className="brawl-btn-blue w-full py-2.5 text-xs uppercase cursor-pointer">
              Recrutar Parceiro 2v2
            </button>
          )}
        </Panel>

        <Panel title="Atributos do Pro" subtitle={`Forma: ${user.form}/99 • Moral: ${career.morale}/100`} className="lg:col-span-3">
          <div className="space-y-2.5">
            {(
              [
                { key: "neutral", label: "Neutral", val: user.neutral, color: "bg-[#38b6ff]" },
                { key: "punish", label: "Punish", val: user.punish, color: "bg-[#f5c52b]" },
                { key: "edgeguard", label: "Edgeguard", val: user.edgeguard, color: "bg-[#e5484d]" },
                { key: "mental", label: "Mental / Clutch", val: user.mental, color: "bg-[#3dd68c]" },
                { key: "teamplay", label: "Teamplay 2v2", val: user.teamplay, color: "bg-[#a87ffb]" },
              ] as const
            ).map((st) => {
              const xp = user.stat_xp?.[st.key] ?? 0;
              return (
                <div key={st.key}>
                  <StatBar label={st.label} value={st.val} color={st.color} />
                  {xp > 0 && (
                    <div className="mt-0.5 flex items-center justify-between text-[9px] text-[#7c97b0] font-num">
                      <span>Progresso p/ próximo ponto</span>
                      <span className="text-[#7ae4e7]">{Math.round(xp)} / 100 XP</span>
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </Panel>

        <Panel
          title="Rotina Diária"
          subtitle={career.training_done_this_week ? "Treino de hoje concluído! Avance o dia para treinar de novo." : "Escolha 1 atividade hoje (recupera energia ao dormir)"}
          className="lg:col-span-5"
        >
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {TRAINING_OPTIONS.map((opt) => {
              const Icon = opt.icon;
              return (
                <button
                  key={opt.id}
                  disabled={busy || Boolean(career.training_done_this_week)}
                  onClick={() => handleTrain(opt.id)}
                  className="rounded-lg border-2 border-[#274059] bg-[#101e2b] hover:border-[#ffd700] p-3 text-left transition cursor-pointer disabled:opacity-45 disabled:cursor-not-allowed"
                >
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-xs text-white flex items-center gap-1.5">
                      <Icon className="w-4 h-4 text-[#7ae4e7]" /> {opt.title}
                    </span>
                    <span className="text-[10px] font-num text-[#ffd700]">{opt.energy}</span>
                  </div>
                  <div className="text-[11px] text-[#8fa9c2]">{opt.desc}</div>
                </button>
              );
            })}
          </div>
        </Panel>
      </div>

      {/* FACEIT-Style Friends List Panel (Online/Offline Today + 2v2 Invites) */}
      <Panel
        title={`Amigos (${onlineFriends.length} Online / ${friends.length})`}
        subtitle="Amigos concedem +12 Química inicial ao formar dupla e podem te chamar para jogar Ranked 2v2 com ELO separado!"
        action={
          <button
            onClick={() => onNavigate("rankings")}
            className="brawl-btn-slate px-3 py-1 text-[11px] uppercase inline-flex items-center gap-1 cursor-pointer"
          >
            <UserPlus className="w-3.5 h-3.5 text-[#7ae4e7]" /> Adicionar Amigos
          </button>
        }
      >
        {friends.length === 0 ? (
          <div className="rounded-lg border border-dashed border-[#2b4966] bg-[#0d1926] p-4 flex flex-wrap items-center justify-between gap-3">
            <div className="text-xs text-[#9cb5cc]">
              Você ainda não adicionou nenhum amigo! Clique no nome de qualquer jogador no{" "}
              <strong className="text-white">Ranking</strong> ou no <strong className="text-white">Duo Hub</strong> para abrir o perfil e adicionar como amigo.
            </div>
            <button
              onClick={() => onNavigate("rankings")}
              className="brawl-btn-blue px-3.5 py-1.5 text-xs uppercase cursor-pointer"
            >
              Explorar Jogadores
            </button>
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3">
            {friends.map((f) => (
              <div
                key={f.id}
                className={`rounded-xl border-2 p-3 flex flex-col justify-between gap-2.5 transition ${
                  f.wants_2v2_today
                    ? "border-[#ffd700] bg-gradient-to-b from-[#2b230d] to-[#132233] shadow-[0_0_14px_rgba(255,215,0,0.18)]"
                    : f.is_online
                      ? "border-[#2a5c4a] bg-[#0f1f2b]"
                      : "border-[#21364b] bg-[#0d1722] opacity-80"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <button
                    type="button"
                    onClick={() => onOpenProfile?.(f.player_id)}
                    className="flex items-center gap-2.5 min-w-0 text-left group cursor-pointer"
                  >
                    <div className="relative shrink-0">
                      <LegendAvatar
                        src={f.legend_portrait}
                        name={f.main_legend}
                        size="sm"
                        borderColor={f.is_online ? "#3dd68c" : "#4b6278"}
                      />
                      <span
                        title={f.is_online ? "Online hoje" : "Offline hoje"}
                        className={`absolute -bottom-0.5 -right-0.5 w-3 h-3 rounded-full border-2 border-[#0e1a26] ${
                          f.is_online ? "bg-[#3dd68c] shadow-[0_0_6px_#3dd68c]" : "bg-[#64748b]"
                        }`}
                      />
                    </div>
                    <div className="min-w-0">
                      <div className="text-xs text-white group-hover:text-[#ffd700] truncate">
                        <PlayerNameTag
                          name={f.tagged_name || f.name}
                          isGoldName={Boolean(f.is_gold_name)}
                          legendLevel={f.main_legend_level}
                          championBadges={f.champion_badges}
                          showLv100Pill={false}
                          badgeSize="xs"
                        />
                      </div>
                      <div className="text-[10px] text-[#8fa9c2] truncate font-num">
                        {f.main_legend} • {f.region} • ELO {f.elo_1v1}
                      </div>
                      <div className="text-[10px] font-num mt-0.5 flex items-center gap-1.5">
                        <span className={f.is_online ? "text-[#3dd68c] font-bold" : "text-[#7c97b0]"}>
                          {f.is_online ? "● ONLINE" : "○ OFFLINE"}
                        </span>
                        <span className="text-[#7ae4e7]">• Amizade {f.friendship_level}%</span>
                      </div>
                    </div>
                  </button>
                  <OvrBadge ovr={f.overall} size="sm" />
                </div>

                {f.duo_with_user && (
                  <div className="rounded bg-[#0b1622] border border-[#243d54] px-2 py-1 text-[10px] font-num flex items-center justify-between text-[#9cb5cc]">
                    <span>{f.duo_with_user.is_camp_duo ? "Duo de Camps" : "Dupla Ranked"}</span>
                    <span className="text-[#ffd700]">
                      {f.duo_with_user.md10_completed
                        ? `ELO ${f.duo_with_user.elo_2v2}`
                        : `MD10 ${f.duo_with_user.md10_games}/10`}
                    </span>
                  </div>
                )}

                {f.wants_2v2_today && f.same_server !== false ? (
                  <div className="space-y-1.5 pt-1 border-t border-[#4f3d14]">
                    <div className="text-[10px] text-[#ffd700] uppercase font-bold flex items-center gap-1">
                      <Sparkles className="w-3 h-3 animate-pulse" /> Chamou você p/ Ranked 2v2!
                    </div>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={busy || rankedLeft <= 0}
                        onClick={() => handlePlayFriend2v2(f.player_id, f.name)}
                        className="brawl-btn-gold flex-1 py-1.5 text-[11px] uppercase cursor-pointer disabled:opacity-40"
                      >
                        Aceitar 2v2
                      </button>
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleDismissFriendInvite(f.player_id)}
                        title="Recusar convite de hoje"
                        className="brawl-btn-slate px-2 py-1.5 text-rose-400 cursor-pointer"
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                ) : (
                  <div className="flex items-center justify-between gap-2 pt-1.5 border-t border-[#1e3246]">
                    <div className="flex items-center gap-2">
                      <button
                        type="button"
                        onClick={() => onOpenProfile?.(f.player_id)}
                        className="text-[11px] text-[#7ae4e7] hover:underline cursor-pointer"
                      >
                        Ver Perfil
                      </button>
                      {f.is_zattana && (
                        <button
                          type="button"
                          onClick={() => setChatCharKey(f.character_key || "zattana")}
                          title={`Abrir Chat Privado com ${f.name} (Gemini)`}
                          className="rounded bg-gradient-to-r from-[#9333ea] to-[#ec4899] px-2 py-0.5 text-[10px] font-bold text-white inline-flex items-center gap-1 cursor-pointer hover:brightness-110"
                        >
                          {f.is_dating ? <Heart className="w-2.5 h-2.5 fill-white" /> : <MessageCircle className="w-2.5 h-2.5" />}
                          Chat
                          {(f.unread_chat_count ?? 0) > 0 && (
                            <span className="rounded-full bg-white text-[#9333ea] px-1 text-[9px] font-num font-extrabold">
                              {f.unread_chat_count}
                            </span>
                          )}
                        </button>
                      )}
                    </div>
                    {f.same_server === false ? (
                      <span
                        title={`Este jogador está no servidor ${f.effective_region || f.region}. Faça um Bootcamp em ${f.effective_region || f.region} para jogar juntos!`}
                        className="rounded bg-[#1a2433] border border-[#324a63] px-2 py-1 text-[9.5px] font-bold uppercase text-[#8ba5bf]"
                      >
                        Srv {f.effective_region || f.region}
                      </span>
                    ) : (
                      <button
                        type="button"
                        disabled={busy || !f.is_online || rankedLeft <= 0}
                        onClick={() => handlePlayFriend2v2(f.player_id, f.name)}
                        title={f.is_online ? "Jogar Ranked 2v2 com este amigo" : "Amigo offline hoje"}
                        className="brawl-btn-blue px-2.5 py-1 text-[10px] uppercase inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
                      >
                        <Users className="w-3 h-3" /> Chamar 2v2
                      </button>
                    )}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </Panel>

      {/* Bottom: ELO Chart + Tournament Banners Calendar + News */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <Panel title="Evolução de ELO" className="lg:col-span-5">
          <div className="h-56 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={chartData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#243b54" />
                <XAxis dataKey="label" stroke="#7c98b3" fontSize={11} />
                <YAxis stroke="#7c98b3" fontSize={11} domain={["auto", "auto"]} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: "#101e2b",
                    borderColor: "#35587a",
                    borderRadius: "8px",
                    fontSize: "12px",
                  }}
                />
                <Line type="monotone" dataKey="elo1v1" name="1v1 ELO" stroke="#ffd700" strokeWidth={2.5} dot={{ r: 3 }} />
                <Line type="monotone" dataKey="elo2v2" name="2v2 ELO" stroke="#7ae4e7" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Panel>

        <Panel
          title="Próximos Eventos (Calendário Oficial)"
          subtitle="Datas reais do circuito anual • Clique para ver o Calendário completo"
          className="lg:col-span-4"
          action={
            <button onClick={() => onNavigate("calendar")} className="text-xs text-[#7ae4e7] underline cursor-pointer">
              Abrir Calendário
            </button>
          }
        >
          <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
            {upcomingEvents.map((ev) => {
              const isNow = ev.days_until === 0;
              const modeTxt =
                ev.variant === "kung_foot"
                  ? "Kung Foot 2v2"
                  : ev.variant === "brawlball"
                    ? "Brawlball 2v2"
                    : ev.variant === "triples"
                      ? "Triples"
                      : ev.variant === "crew_battle"
                        ? "Crew Battle MD5"
                        : ev.size_1v1 && ev.players_2v2
                          ? `${ev.size_1v1} (1v1) / ${ev.players_2v2} (2v2)`
                          : ev.size_1v1
                            ? `1v1 • ${ev.size_1v1}p`
                            : `2v2 • ${ev.players_2v2 ?? 256}p`;
              return (
                <div
                  key={`${ev.date || ev.week}-${ev.event_key || ev.name}`}
                  onClick={() => onNavigate("calendar")}
                  className={`flex items-center gap-2.5 rounded-lg p-2 border text-xs cursor-pointer transition ${
                    isNow
                      ? "border-[#ffd700] bg-[#2a2410]"
                      : "border-[#243b54] hover:border-[#38b6ff] bg-[#101e2b]"
                  }`}
                >
                  {ev.banner_image && (
                    <img
                      src={ev.banner_image}
                      alt={ev.name}
                      className="w-12 h-9 rounded object-cover shrink-0 border border-[#304d6b]"
                    />
                  )}
                  <div className="min-w-0 flex-1">
                    <div className="text-white truncate">{ev.name}</div>
                    <div className="text-[10px] text-[#8fa9c2] font-num">
                      <span className="text-[#ffd700]">{ev.date_label || `Sem ${ev.week}`}</span> • {modeTxt}
                    </div>
                  </div>
                  <TierBadge tier={ev.tier} />
                </div>
              );
            })}
          </div>
        </Panel>

        <Panel title="Feed do Circuito" className="lg:col-span-3">
          <div className="space-y-2 max-h-56 overflow-y-auto pr-1">
            {news.map((n) => (
              <div key={n.id} className="rounded-lg bg-[#101e2b] border border-[#243b54] p-2.5">
                <div className="flex items-center justify-between text-[10px] text-[#7ae4e7] mb-1">
                  <span>{n.tag}</span>
                  <span className="text-[#6f8ba6]">T{n.season} S{n.week}</span>
                </div>
                <div className="text-xs text-white leading-snug">{n.headline}</div>
                <div className="text-[11px] text-[#8fa9c2] mt-1 leading-snug">{n.summary}</div>
              </div>
            ))}
          </div>
        </Panel>
      </div>
      {chatCharKey && (
        <ZattanaChatModal
          careerId={career.id}
          characterKey={chatCharKey}
          initialName={
            secretBonds.find((b: any) => b.character_key === chatCharKey)?.name ||
            friends.find((f) => f.character_key === chatCharKey)?.name
          }
          initialPortrait={
            secretBonds.find((b: any) => b.character_key === chatCharKey)?.legend_portrait ||
            friends.find((f) => f.character_key === chatCharKey)?.legend_portrait
          }
          onClose={() => setChatCharKey(null)}
          onUpdated={onReload}
          onNotify={onNotify}
        />
      )}
    </div>
  );
}
