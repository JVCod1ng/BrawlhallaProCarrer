import React, { useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowLeft,
  ArrowUp,
  Check,
  CheckCircle2,
  Dices,
  ExternalLink,
  FastForward,
  FileUp,
  Flame,
  MapPin,
  Radio,
  RefreshCw,
  RotateCcw,
  ShieldCheck,
  Sparkles,
  Swords,
  X,
  XCircle,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { BotDiffBadge, LegendAvatar, OvrBadge, Panel, PlayerNameTag, TierBadge } from "../components/UiKit";
import type { MatchdayBriefing, MetaData, ParsedReplayData } from "../types";

export function MatchdayPage({
  careerId,
  seriesId,
  meta,
  onBack,
  onOpenSeries,
  onOpenProfile,
  onNotify,
  onSeriesUpdated,
}: {
  careerId: number;
  seriesId: number;
  meta: MetaData;
  onBack: () => void;
  onOpenSeries?: (seriesId: number) => void;
  onOpenProfile?: (playerId: number) => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
  onSeriesUpdated: () => Promise<void>;
}) {
  const [brief, setBrief] = useState<MatchdayBriefing | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  // Live Replay Watcher + Auto-Report
  const [watcherConnected, setWatcherConnected] = useState(false);
  const [autoReport, setAutoReport] = useState<boolean>(() => {
    try {
      const saved = localStorage.getItem("brawl_auto_report_replay");
      return saved === null ? true : saved === "true";
    } catch {
      return true;
    }
  });
  const [recentFiles, setRecentFiles] = useState<Array<{ filename: string; full_path: string; modified_at: string }>>([]);
  const [detectedReplay, setDetectedReplay] = useState<ParsedReplayData | null>(null);

  // Refs to read fresh state inside SSE callback without reconnecting EventSource unnecessarily
  const briefRef = useRef<MatchdayBriefing | null>(null);
  const autoReportRef = useRef<boolean>(autoReport);
  const busyRef = useRef<boolean>(busy);
  briefRef.current = brief;
  autoReportRef.current = autoReport;
  busyRef.current = busy;

  // Game Confirmation Form (pre-filled automatically from .replay or editable for full manual report!)
  const [winnerSide, setWinnerSide] = useState<1 | 2>(1);
  const [mapName, setMapName] = useState("Small Brawlhalla");
  const [stocksLeft, setStocksLeft] = useState(2);
  const [durationSec, setDurationSec] = useState(180);
  const [userLegend, setUserLegend] = useState("");
  const [oppLegend, setOppLegend] = useState("");
  const [manualDmgDealt, setManualDmgDealt] = useState<string>("");
  const [manualDmgTaken, setManualDmgTaken] = useState<string>("");
  const [manualKos, setManualKos] = useState<string>("");
  const [manualFalls, setManualFalls] = useState<string>("");
  const [manualSuicides, setManualSuicides] = useState<string>("0");
  const [source, setSource] = useState<string>("manual");
  const [replayFile, setReplayFile] = useState<string | null>(null);

  function toggleAutoReport() {
    setAutoReport((prev) => {
      const next = !prev;
      try {
        localStorage.setItem("brawl_auto_report_replay", String(next));
      } catch {
        // ignore
      }
      return next;
    });
  }

  async function loadBriefing() {
    setLoading(true);
    try {
      const [b, repStatus] = await Promise.all([
        api.getMatchday(careerId, seriesId),
        api.getReplayStatus(),
      ]);
      setBrief(b);
      setRecentFiles(repStatus.recent_files || []);
      setMapName(b.map_strike?.picked_map || b.room_setup.suggested_map);
      const uSide = b.user_side === 2 ? 2 : 1;
      setWinnerSide(uSide as 1 | 2);

      const uPlayer = [...b.side1.players, ...b.side2.players].find((p) => p.is_user);
      const oPlayer = (uSide === 1 ? b.side2.players : b.side1.players)[0];
      if (uPlayer) setUserLegend(uPlayer.main_legend);
      if (oPlayer) setOppLegend(oPlayer.main_legend);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadBriefing();
  }, [careerId, seriesId]);

  function extractReplayFields(rep: ParsedReplayData, currentBrief: MatchdayBriefing | null) {
    let resolvedWinner: 1 | 2 | null = null;
    let resolvedUserLegend = userLegend;
    let resolvedOppLegend = oppLegend;

    if (currentBrief && (currentBrief.user_side === 1 || currentBrief.user_side === 2)) {
      const uPlayer = [...currentBrief.side1.players, ...currentBrief.side2.players].find((p) => p.is_user);
      const uName = (uPlayer?.name || "").toLowerCase();
      if (rep.winner_names.length > 0) {
        const userWon = rep.winner_names.some(
          (wn) => wn.toLowerCase().includes(uName) || (uName && uName.includes(wn.toLowerCase()))
        );
        // Also check non-bot winner entity as fallback when Steam nick differs from career nick
        const humanEntities = rep.entities.filter((e) => !e.is_bot);
        const humanWon =
          userWon ||
          (humanEntities.length === 1 &&
            rep.winner_names.some((wn) => wn.toLowerCase() === humanEntities[0].name.toLowerCase()));
        resolvedWinner = (humanWon ? currentBrief.user_side : currentBrief.user_side === 1 ? 2 : 1) as 1 | 2;
      }

      const uEnt = rep.entities.find((e) => !e.is_bot || (uName && e.name.toLowerCase().includes(uName)));
      const oEnt = rep.entities.find((e) => e !== uEnt);
      if (uEnt?.legend_name && !uEnt.legend_name.startsWith("Legend #")) resolvedUserLegend = uEnt.legend_name;
      if (oEnt?.legend_name && !oEnt.legend_name.startsWith("Legend #")) resolvedOppLegend = oEnt.legend_name;
    }

    return {
      winner_side: resolvedWinner,
      map_name: rep.map_name || currentBrief?.room_setup.suggested_map || "Small Brawlhalla",
      stocks_remaining: Math.min(3, Math.max(1, rep.winner_stocks_remaining || 1)),
      duration_seconds: Math.max(15, rep.duration_seconds || 180),
      user_legend: resolvedUserLegend,
      opp_legend: resolvedOppLegend,
    };
  }

  function applyReplayToForm(rep: ParsedReplayData, currentBrief: MatchdayBriefing | null = briefRef.current) {
    const parsed = extractReplayFields(rep, currentBrief);
    setDetectedReplay(rep);
    setReplayFile(rep.filename);
    setMapName(parsed.map_name);
    setDurationSec(parsed.duration_seconds);
    setStocksLeft(parsed.stocks_remaining);
    if (parsed.winner_side) setWinnerSide(parsed.winner_side);
    if (parsed.user_legend) setUserLegend(parsed.user_legend);
    if (parsed.opp_legend) setOppLegend(parsed.opp_legend);
    setSource("replay");
    return parsed;
  }

  function announceOutcome(res: any, prefix = "Game") {
    const legTag = res.legend_xp?.leveled_up
      ? ` • ${res.legend_xp.legend_name} subiu p/ Nv. ${res.legend_xp.level}!`
      : "";
    const ptsGained = res.stat_gains?.points_gained
      ? Object.entries(res.stat_gains.points_gained)
          .map(([k, v]) => `+${v} ${k.toUpperCase()}`)
          .join(", ")
      : "";
    const statTag = ptsGained ? ` • UP: ${ptsGained}!` : "";

    const missionTag =
      res.duo_missions_completed && res.duo_missions_completed.length > 0
        ? ` • MISSÃO DO DUO CONCLUÍDA (${res.duo_missions_completed[0].reward})!`
        : "";

    if (res.md10_just_completed) {
      onNotify(
        `MD10 CONCLUÍDA! ELO Oficial Revelado: ${res.revealed_elo_2v2}!${legTag}${statTag}${missionTag}`
      );
      return;
    }
    if (res.md10_1v1_just_completed) {
      onNotify(`MD10 1v1 CONCLUÍDA! Seu Rank Oficial 1v1 foi revelado!${legTag}${statTag}`);
      return;
    }
    if (res.bracket_reset_triggered) {
      onNotify(`BRACKET RESET ATIVADO! A Grand Final vai para a série decisiva!${legTag}`);
      return;
    }
    if (res.series_completed) {
      const delta = res.elo_delta_user;
      const sweepTag = res.sweep_2_0_bonus ? " • VITÓRIA 2-0 MD3 (ELO DOBRADO 2x!)" : "";
      const rematchTag = res.rematch_offered_by_ai ? " • RIVAL PEDIU REVANCHE!" : "";
      const md10Suffix =
        res.md10_games !== null && res.md10_games !== undefined && res.md10_games < 10
          ? ` • MD10: ${res.md10_games}/10`
          : ` • ELO: ${delta >= 0 ? `+${delta}` : delta}`;
      onNotify(`Série finalizada (${res.score1}-${res.score2})!${md10Suffix}${sweepTag}${legTag}${statTag}${missionTag}${rematchTag}`);
    } else {
      onNotify(`${prefix} ${res.game_number} registrado! Placar: ${res.score1}-${res.score2}${legTag}`);
    }
  }

  async function handleRequestRematch() {
    setBusy(true);
    try {
      const res = await api.requestRematch(careerId, seriesId);
      onNotify(res.message, res.accepted ? "ok" : "err");
      await onSeriesUpdated();
      if (res.accepted && res.rematch_series_id && onOpenSeries) {
        onOpenSeries(res.rematch_series_id);
      } else {
        await loadBriefing();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleRespondRematch(accept: boolean) {
    setBusy(true);
    try {
      const res = await api.respondRematch(careerId, seriesId, accept);
      onNotify(res.message, accept ? "ok" : "err");
      await onSeriesUpdated();
      if (accept && res.rematch_series_id && onOpenSeries) {
        onOpenSeries(res.rematch_series_id);
      } else {
        await loadBriefing();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function submitReplayAutomatically(rep: ParsedReplayData) {
    const currentBrief = briefRef.current;
    if (!currentBrief || currentBrief.series.status === "completed" || busyRef.current) return;
    const parsed = applyReplayToForm(rep, currentBrief);
    if (!parsed.winner_side) {
      onNotify(`Replay "${rep.filename}" carregado! Confirme o vencedor e clique em Confirmar.`);
      return;
    }
    setBusy(true);
    try {
      const uIs1 = currentBrief.user_side === 1;
      const res = await api.recordGame(careerId, seriesId, {
        winner_side: parsed.winner_side,
        map_name: parsed.map_name,
        stocks_remaining: parsed.stocks_remaining,
        duration_seconds: parsed.duration_seconds,
        p1_a_legend: uIs1 ? parsed.user_legend : parsed.opp_legend,
        p2_a_legend: uIs1 ? parsed.opp_legend : parsed.user_legend,
        source: "replay",
        replay_file: rep.filename,
      });
      setDetectedReplay(null);
      setReplayFile(null);
      setSource("manual");
      announceOutcome(res, "Auto-Report (.replay) • Game");
      await loadBriefing();
      await onSeriesUpdated();
    } catch (err: any) {
      onNotify(`Falha no auto-report (${err.message}). Os campos foram preenchidos para confirmação manual.`, "err");
    } finally {
      setBusy(false);
    }
  }

  // Live SSE stream from BrawlhallaReplays folder
  useEffect(() => {
    const es = new EventSource("/api/replays/stream");
    es.addEventListener("status", () => setWatcherConnected(true));
    es.addEventListener("replay_detected", (evt) => {
      try {
        const data = JSON.parse((evt as MessageEvent).data);
        if (data?.replay) {
          if (autoReportRef.current) {
            submitReplayAutomatically(data.replay);
          } else {
            applyReplayToForm(data.replay);
            onNotify(`Replay detectado: ${data.replay.filename}! Confira e clique em Confirmar.`);
          }
        }
      } catch {
        // ignore
      }
    });
    es.onerror = () => setWatcherConnected(false);
    return () => es.close();
  }, [careerId, seriesId]);

  async function handleMapStrike(chosenMap?: string, autoRandom = false) {
    setBusy(true);
    try {
      const res = await api.mapStrike(careerId, seriesId, { map_name: chosenMap, auto_random: autoRandom });
      setBrief((prev) => (prev ? { ...prev, map_strike: res.map_strike } : prev));
      if (res.map_strike.picked_map) {
        setMapName(res.map_strike.picked_map);
        onNotify(`Mapa oficial travado: ${res.map_strike.picked_map}!`);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleReplayUpload(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    try {
      const res = await api.parseReplayUpload(file);
      applyReplayToForm(res.replay);
      onNotify(`Replay "${res.replay.filename}" importado e preenchido!`);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      e.target.value = "";
    }
  }

  async function handleParseRecentPath(fullPath: string) {
    try {
      const res = await api.parseReplayPath(fullPath);
      applyReplayToForm(res.replay);
      onNotify(`Replay "${res.replay.filename}" carregado!`);
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  async function handleRecordGame(e: React.FormEvent) {
    e.preventDefault();
    if (!brief) return;
    setBusy(true);
    try {
      const uIs1 = brief.user_side === 1;
      const dmgDealtVal = manualDmgDealt.trim() !== "" ? Number(manualDmgDealt) : undefined;
      const dmgTakenVal = manualDmgTaken.trim() !== "" ? Number(manualDmgTaken) : undefined;
      const kosVal = manualKos.trim() !== "" ? Number(manualKos) : undefined;
      const fallsVal = manualFalls.trim() !== "" ? Number(manualFalls) : undefined;
      const sdVal = manualSuicides.trim() !== "" ? Math.max(0, Number(manualSuicides)) : 0;

      const res = await api.recordGame(careerId, seriesId, {
        winner_side: winnerSide,
        map_name: mapName,
        stocks_remaining: stocksLeft,
        duration_seconds: durationSec,
        p1_a_legend: uIs1 ? userLegend : oppLegend,
        p2_a_legend: uIs1 ? oppLegend : userLegend,
        user_damage_dealt: dmgDealtVal,
        user_damage_taken: dmgTakenVal,
        opp_damage_dealt: dmgTakenVal,
        user_kos: kosVal,
        user_falls: fallsVal,
        user_suicides: sdVal,
        source,
        replay_file: replayFile,
      });

      setDetectedReplay(null);
      setReplayFile(null);
      setManualDmgDealt("");
      setManualDmgTaken("");
      setManualKos("");
      setManualFalls("");
      setManualSuicides("0");
      setSource("manual");
      announceOutcome(res, "Game");
      await loadBriefing();
      await onSeriesUpdated();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleSimulate(all: boolean) {
    setBusy(true);
    try {
      const res = all ? await api.simulateAll(careerId, seriesId) : await api.simulateGame(careerId, seriesId);
      announceOutcome(res, "Simulação • Game");
      await loadBriefing();
      await onSeriesUpdated();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleSwapCrewOrder(side: 1 | 2, idxA: number, idxB: number) {
    if (!brief?.crew_state) return;
    const list = side === 1 ? [...brief.crew_state.side1] : [...brief.crew_state.side2];
    if (idxA < 0 || idxB < 0 || idxA >= list.length || idxB >= list.length) return;
    const tmp = list[idxA];
    list[idxA] = list[idxB];
    list[idxB] = tmp;
    setBusy(true);
    try {
      await api.setCrewOrder(
        careerId,
        seriesId,
        list.map((f) => f.player_id)
      );
      onNotify("Ordem da equipe atualizada para o Crew Battle!");
      await loadBriefing();
    } catch (err: any) {
      onNotify(err.message || "Falha ao reordenar equipe", "err");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !brief) {
    return <div className="p-10 text-center text-[#8fa9c2]">Preparando arena...</div>;
  }

  const { series, is_tournament, map_strike, crew_state, side1, side2, games, h2h, room_setup, user_duo_md10, rematch } = brief;
  const isCompleted = series.status === "completed";
  const isKungFoot = room_setup.game_mode_variant === "kung_foot";
  const isBrawlball = room_setup.game_mode_variant === "brawlball";
  const isTriples = room_setup.game_mode_variant === "triples";
  const isCrewBattle = room_setup.game_mode_variant === "crew_battle" || Boolean(crew_state);
  const legalMaps = isKungFoot
    ? ["Kung Foot Arena"]
    : isBrawlball
      ? ["Brawlball Arena"]
      : series.mode === "2v2"
        ? meta.maps_2v2
        : meta.maps_1v1;
  const side1Names = side1.players.map((p) => p.tagged_name || p.name).join(" & ");
  const side2Names = side2.players.map((p) => p.tagged_name || p.name).join(" & ");
  const oppDisplayName = brief.user_side === 1 ? side2Names : side1Names;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <button onClick={onBack} className="inline-flex items-center gap-2 text-sm text-[#7ae4e7] hover:text-white cursor-pointer">
          <ArrowLeft className="w-4 h-4" /> Voltar ao Painel
        </button>

        <div className="flex items-center gap-2">
          {user_duo_md10 && !user_duo_md10.md10_completed && (
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#2c2410] border border-[#e0a518] px-3 py-1 text-xs text-[#ffd700] font-num">
              <ShieldCheck className="w-3.5 h-3.5" /> MD10 2v2: {user_duo_md10.md10_games}/10
            </span>
          )}
          <span
            className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 text-xs border ${
              watcherConnected
                ? "bg-[#123326] border-[#2fa36b] text-[#73e6b3]"
                : "bg-[#1a2736] border-[#314a63] text-[#8fa9c2]"
            }`}
          >
            <Radio className={`w-3.5 h-3.5 ${watcherConnected ? "animate-pulse" : ""}`} />
            {watcherConnected ? "Leitor .replay Ativo" : "Watcher Offline"}
          </span>
        </div>
      </div>

      {/* Authentic Brawlhalla VS Screen */}
      <div className="relative rounded-xl border-2 border-[#345978] bg-[#162d40] overflow-hidden shadow-2xl">
        {series.tournament_banner && (
          <img
            src={series.tournament_banner}
            alt={series.tournament_name || ""}
            className="absolute inset-0 w-full h-full object-cover opacity-15 pointer-events-none"
          />
        )}
        <div className="relative p-6">
          <div className="flex flex-wrap items-center justify-center gap-2 mb-5">
            <TierBadge tier={series.tournament_tier || "ranked"} />
            {isKungFoot && (
              <span className="rounded bg-[#3d250d] border border-[#f97316] px-2 py-0.5 text-[10px] text-[#fdba74] uppercase">
                Kung Foot 2v2 • 5 Gols
              </span>
            )}
            {isBrawlball && (
              <span className="rounded bg-[#12362a] border border-[#10b981] px-2 py-0.5 text-[10px] text-[#6ee7b7] uppercase">
                Brawlball 2v2 • 5 Gols
              </span>
            )}
            {isTriples && (
              <span className="rounded bg-[#142d47] border border-[#38b6ff] px-2 py-0.5 text-[10px] text-[#7ae4e7] uppercase">
                Eternal Sports Triples
              </span>
            )}
            {isCrewBattle && (
              <span className="rounded bg-[#2a1d47] border border-[#a855f7] px-2 py-0.5 text-[10px] text-[#d8b4fe] uppercase">
                Crew Battle • Sobrevivência (3× 1v1)
              </span>
            )}
            <span className="text-sm text-white uppercase brawl-shadow-sm">
              {series.tournament_name || `Ranked ${series.mode.toUpperCase()}`}
            </span>
            <span className="text-[#7ae4e7]">•</span>
            <span className="text-sm text-[#ffd700] uppercase brawl-shadow-sm">
              {series.round_label} (MD{series.best_of})
            </span>
            {brief.is_lan_stage && (
              <span className="rounded-full bg-gradient-to-r from-[#3a2505] to-[#261a08] border border-[#f59e0b] px-2.5 py-0.5 text-[10px] text-[#ffd700] uppercase font-bold">
                🏟️ Palco Presencial • Fator LAN Ativo
              </span>
            )}
          </div>

          {/* Dynamic Rivalry / Head-to-Head Banner */}
          {brief.rivalry && brief.rivalry.is_official ? (
            <div className="mb-4 rounded-xl border-2 border-[#f97316] bg-gradient-to-r from-[#3b120e] via-[#2b101d] to-[#1a132b] px-4 py-2.5 flex flex-wrap items-center justify-between gap-3 shadow-[0_0_24px_rgba(249,115,22,0.28)]">
              <div className="flex items-center gap-2.5 min-w-0">
                <span className="rounded-lg bg-[#f97316] text-[#110a08] px-2 py-0.5 text-[10px] font-extrabold uppercase tracking-wider shrink-0">
                  🔥 RIVALIDADE OFICIAL
                </span>
                <div className="min-w-0">
                  <div className="text-xs sm:text-sm font-bold text-[#ffd700] uppercase truncate">
                    {brief.rivalry.rivalry_title || "Clássico do Circuito"}
                  </div>
                  <div className="text-[11px] text-[#fed7aa]">
                    Pressão Clutch Ativa • {brief.rivalry.meetings_total} confrontos ({brief.rivalry.camp_meetings} em Camps) • Bônus de Fãs &amp; Rep ao vencer!
                  </div>
                </div>
              </div>
              <div className="rounded-lg bg-[#0c141f]/90 border border-[#f97316]/60 px-3 py-1 font-num text-xs text-white shrink-0">
                H2H: <strong className="text-[#3dd68c]">{brief.rivalry.user_wins}V</strong> –{" "}
                <strong className="text-[#ff6b81]">{brief.rivalry.opp_wins}D</strong>
              </div>
            </div>
          ) : brief.rivalry && brief.rivalry.meetings_total >= 2 ? (
            <div className="mb-4 rounded-lg border border-[#325475] bg-[#0e1e2e]/90 px-3.5 py-2 flex flex-wrap items-center justify-between gap-2 text-xs">
              <span className="text-[#b4c8db]">
                ⚔️ Histórico contra este adversário:{" "}
                <strong className="text-white font-num">{brief.rivalry.meetings_total} confrontos</strong>{" "}
                ({brief.rivalry.camp_meetings} em campeonatos)
              </span>
              <span className="font-num text-[#7ae4e7]">
                H2H: <strong className="text-[#3dd68c]">{brief.rivalry.user_wins}V</strong> –{" "}
                <strong className="text-[#ff6b81]">{brief.rivalry.opp_wins}D</strong>
              </span>
            </div>
          ) : null}

          <div className="grid grid-cols-1 md:grid-cols-11 items-center gap-4">
            {/* Side 1 Card (Blue accent) */}
            <div className="md:col-span-4 space-y-2.5">
              {side1.same_org && (
                <div className="rounded-lg bg-[#13384d] border border-[#38b6ff] px-3 py-1 text-[10px] text-[#7ae4e7] uppercase text-center">
                  Sinergia de ORG Ativa (+2 OVR Bot • Química Acelerada)
                </div>
              )}
              {side1.comp && (
                <div className="rounded-lg bg-[#102233] border border-[#2f5170] px-3 py-1 text-[10px] flex items-center justify-between">
                  <span className="text-[#9cb5cc] uppercase truncate">
                    Comp {series.mode.toUpperCase()}:{" "}
                    <strong className="text-white">
                      {side1.comp.legend_a} + {side1.comp.legend_b}
                      {side1.comp.legend_c ? ` + ${side1.comp.legend_c}` : ""}
                    </strong>
                  </span>
                  <span className="font-num px-1.5 py-0.5 rounded text-[#0c1622] shrink-0" style={{ backgroundColor: side1.comp.color }}>
                    {side1.comp.comp_tier} • {side1.comp.comp_synergy ?? side1.comp.meta_score}
                  </span>
                </div>
              )}
              {side1.players.map((p) => (
                <div
                  key={p.id}
                  className="rounded-xl bg-[#101c29]/95 border-2 border-[#2a4966] border-b-[5px] border-b-[#38b6ff] p-4 flex items-center gap-4 shadow-xl"
                >
                  <LegendAvatar
                    src={p.legend_portrait}
                    name={p.main_legend}
                    size="lg"
                    borderColor={p.is_gold_name ? "#ffd700" : "#38b6ff"}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => onOpenProfile?.(p.id)}
                        title="Abrir Perfil do Jogador"
                        className="text-left min-w-0 hover:underline cursor-pointer"
                      >
                        <PlayerNameTag
                          name={p.tagged_name || p.name}
                          isGoldName={Boolean(p.is_gold_name)}
                          legendLevel={p.main_legend_level}
                          championBadges={p.champion_badges}
                          defaultColorClass="text-[#6ce1ff]"
                          badgeSize="xs"
                          className="text-base uppercase brawl-shadow-sm min-w-0"
                        />
                      </button>
                      <OvrBadge ovr={p.overall} size="sm" />
                    </div>
                    <div className="text-xs text-[#ffd700] uppercase mt-0.5 flex items-center gap-1.5 flex-wrap">
                      <span>{p.main_legend}</span>
                      {p.legend_xp ? (
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-num font-bold normal-case ${
                            p.legend_xp.level >= 100
                              ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                              : "bg-[#143047] border border-[#2f5d80] text-[#7ae4e7]"
                          }`}
                        >
                          Nv.{p.legend_xp.level} (+{p.legend_xp.proficiency_bonus.toFixed(2)})
                        </span>
                      ) : p.main_legend_level ? (
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-num font-bold normal-case ${
                            p.main_legend_level >= 100
                              ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                              : "bg-[#143047] border border-[#2f5d80] text-[#7ae4e7]"
                          }`}
                        >
                          Nv.{p.main_legend_level}
                        </span>
                      ) : null}
                    </div>
                    <div className="flex items-center justify-between gap-2 mt-1.5 text-xs text-[#9cb5cc] font-num">
                      <span className="flex items-center gap-1.5">
                        {p.rank_info && <img src={p.rank_info.icon_url} alt="" className="w-5 h-5 object-contain" />}
                        ELO {p.elo_1v1}
                      </span>
                      {p.is_user ? (
                        <span className="rounded bg-[#38b6ff] text-[#0c1622] px-2 py-0.5 text-[10px] uppercase">VOCÊ</span>
                      ) : (
                        p.bot_setup && <BotDiffBadge difficulty={p.bot_setup.difficulty} />
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>

            {/* Center VS Emblem + Scoreboard */}
            <div className="md:col-span-3 flex flex-col items-center justify-center py-2">
              <img
                src="/assets/sprites/VS.png"
                alt="VS"
                className="w-20 h-20 object-contain drop-shadow-[0_4px_10px_rgba(0,0,0,0.85)]"
              />
              <div className="mt-2 inline-flex items-center gap-4 rounded-xl bg-[#0d1824] border-2 border-[#365a7a] px-6 py-2">
                <span className={`text-4xl font-num brawl-shadow ${series.winner_side === 1 ? "text-[#3dd68c]" : "text-white"}`}>
                  {series.score1}
                </span>
                <span className="text-[#7ae4e7] text-2xl">-</span>
                <span className={`text-4xl font-num brawl-shadow ${series.winner_side === 2 ? "text-[#3dd68c]" : "text-white"}`}>
                  {series.score2}
                </span>
              </div>
              <div className="text-xs text-[#b5cde3] mt-2 font-num">
                H2H: {h2h.user_wins} - {h2h.opp_wins}
              </div>
              {isCompleted && (
                <div className="mt-2 rounded bg-[#143828] border border-[#34a86e] px-3 py-1 text-xs text-[#73e6b3]">
                  Série Finalizada{" "}
                  {user_duo_md10 && !user_duo_md10.md10_completed
                    ? `(MD10 ${user_duo_md10.md10_games}/10)`
                    : series.elo_delta_user
                      ? `(${series.elo_delta_user > 0 ? "+" : ""}${series.elo_delta_user} ELO)`
                      : ""}
                </div>
              )}
            </div>

            {/* Side 2 Card (Red accent) */}
            <div className="md:col-span-4 space-y-2.5">
              {side2.comp && (
                <div className="rounded-lg bg-[#29151d] border border-[#5c2b33] px-3 py-1 text-[10px] flex items-center justify-between">
                  <span className="text-[#d6a9b1] uppercase truncate">
                    Comp {series.mode.toUpperCase()}:{" "}
                    <strong className="text-white">
                      {side2.comp.legend_a} + {side2.comp.legend_b}
                      {side2.comp.legend_c ? ` + ${side2.comp.legend_c}` : ""}
                    </strong>
                  </span>
                  <span className="font-num px-1.5 py-0.5 rounded text-[#0c1622] shrink-0" style={{ backgroundColor: side2.comp.color }}>
                    {side2.comp.comp_tier} • {side2.comp.comp_synergy ?? side2.comp.meta_score}
                  </span>
                </div>
              )}
              {side2.players.map((p) => (
                <div
                  key={p.id}
                  className="rounded-xl bg-[#101c29]/95 border-2 border-[#5c2b33] border-b-[5px] border-b-[#e5484d] p-4 flex items-center gap-4 shadow-xl"
                >
                  <LegendAvatar
                    src={p.legend_portrait}
                    name={p.main_legend}
                    size="lg"
                    borderColor={p.is_gold_name ? "#ffd700" : "#e5484d"}
                  />
                  <div className="min-w-0 flex-1">
                    <div className="flex items-center justify-between gap-2">
                      <button
                        type="button"
                        onClick={() => onOpenProfile?.(p.id)}
                        title="Abrir Perfil do Jogador"
                        className="text-left min-w-0 hover:underline cursor-pointer"
                      >
                        <PlayerNameTag
                          name={p.tagged_name || p.name}
                          isGoldName={Boolean(p.is_gold_name)}
                          legendLevel={p.main_legend_level}
                          championBadges={p.champion_badges}
                          defaultColorClass="text-[#ffb8be]"
                          badgeSize="xs"
                          className="text-base uppercase brawl-shadow-sm min-w-0"
                        />
                      </button>
                      <OvrBadge ovr={p.overall} size="sm" />
                    </div>
                    <div className="text-xs text-[#7ae4e7] uppercase mt-0.5 flex items-center gap-1.5 flex-wrap">
                      <span>{p.main_legend}</span>
                      {p.legend_xp ? (
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-num font-bold normal-case ${
                            p.legend_xp.level >= 100
                              ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                              : "bg-[#143047] border border-[#2f5d80] text-[#ffd700]"
                          }`}
                        >
                          Nv.{p.legend_xp.level} (+{p.legend_xp.proficiency_bonus.toFixed(2)})
                        </span>
                      ) : p.main_legend_level ? (
                        <span
                          className={`rounded px-1.5 py-0.5 text-[10px] font-num font-bold normal-case ${
                            p.main_legend_level >= 100
                              ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                              : "bg-[#143047] border border-[#2f5d80] text-[#7ae4e7]"
                          }`}
                        >
                          Nv.{p.main_legend_level}
                        </span>
                      ) : null}
                    </div>
                    <div className="flex items-center justify-between gap-2 mt-1.5 text-xs text-[#9cb5cc] font-num">
                      <span className="flex items-center gap-1.5">
                        {p.rank_info && <img src={p.rank_info.icon_url} alt="" className="w-5 h-5 object-contain" />}
                        ELO {p.elo_1v1}
                      </span>
                      {p.is_user ? (
                        <span className="rounded bg-[#38b6ff] text-[#0c1622] px-2 py-0.5 text-[10px] uppercase">VOCÊ</span>
                      ) : (
                        p.bot_setup && <BotDiffBadge difficulty={p.bot_setup.difficulty} />
                      )}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>

      {/* 3v3 CREW BATTLE — MODO SOBREVIVÊNCIA (3× 1v1 em sequência mantendo stocks!) */}
      {crew_state && (
        <div className="rounded-2xl border-2 border-[#a855f7] bg-gradient-to-br from-[#1d1130] via-[#121c2c] to-[#1a1026] p-5 shadow-[0_0_32px_rgba(168,85,247,0.22)] space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#3a2657] pb-3">
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <span className="rounded bg-[#a855f7] text-[#11081f] px-2.5 py-0.5 text-[10px] font-extrabold uppercase tracking-wider">
                  ⚔️ CREW BATTLE 3v3 • MODO SOBREVIVÊNCIA
                </span>
                <span className="rounded bg-[#261642] border border-[#c084fc]/50 px-2 py-0.5 text-[10px] font-num font-bold text-[#e9d5ff]">
                  {isCompleted ? "ENCERRADO" : `DUELO 1v1 #${crew_state.bout_number}`}
                </span>
              </div>
              <p className="text-xs text-[#cbb8e6] mt-1">
                3 duelos 1v1 em sequência! O vencedor permanece no palco mantendo exatamente seus stocks restantes contra o próximo adversário.
              </p>
            </div>
            <div className="flex items-center gap-3 font-num text-xs">
              <div className="rounded-lg bg-[#0d1d30] border border-[#38b6ff]/60 px-3 py-1.5 text-center">
                <div className="text-[9px] uppercase text-[#7ae4e7]">Stocks Azul</div>
                <div className="text-base font-bold text-white">{crew_state.stocks_total_1}/9</div>
              </div>
              <div className="rounded-lg bg-[#29131a] border border-[#e5484d]/60 px-3 py-1.5 text-center">
                <div className="text-[9px] uppercase text-[#fda4af]">Stocks Vermelho</div>
                <div className="text-base font-bold text-white">{crew_state.stocks_total_2}/9</div>
              </div>
            </div>
          </div>

          {/* Active 1v1 Confrontation Spotlight */}
          {!isCompleted &&
            crew_state.side1[crew_state.active_idx1] &&
            crew_state.side2[crew_state.active_idx2] && (
              <div className="rounded-xl border-2 border-[#f5b935]/80 bg-[#151220]/95 px-4 py-3 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 min-w-0">
                  <LegendAvatar
                    src={crew_state.side1[crew_state.active_idx1].portrait || undefined}
                    name={crew_state.side1[crew_state.active_idx1].legend}
                    size="sm"
                    borderColor="#38b6ff"
                  />
                  <div className="min-w-0">
                    <div className="text-[10px] uppercase text-[#7ae4e7] font-bold">NO PALCO AGORA (1v1)</div>
                    <div className="text-sm font-bold text-white truncate">
                      {crew_state.side1[crew_state.active_idx1].tagged_name || crew_state.side1[crew_state.active_idx1].name}
                    </div>
                    <div className="text-[11px] font-num text-[#ffd700]">
                      {"❤️".repeat(crew_state.side1[crew_state.active_idx1].stocks)}{" "}
                      ({crew_state.side1[crew_state.active_idx1].stocks} stock{crew_state.side1[crew_state.active_idx1].stocks > 1 ? "s" : ""})
                    </div>
                  </div>
                </div>

                <div className="text-center px-3">
                  <div className="text-xs font-extrabold text-[#ffd700] uppercase">DUELO #{crew_state.bout_number}</div>
                  <div className="text-[10px] text-[#9cb5cc] uppercase">1v1 Sobrevivência</div>
                </div>

                <div className="flex items-center gap-2.5 min-w-0 text-right">
                  <div className="min-w-0">
                    <div className="text-[10px] uppercase text-[#fda4af] font-bold">DESAFIANTE (1v1)</div>
                    <div className="text-sm font-bold text-white truncate">
                      {crew_state.side2[crew_state.active_idx2].tagged_name || crew_state.side2[crew_state.active_idx2].name}
                    </div>
                    <div className="text-[11px] font-num text-[#ffd700]">
                      {"❤️".repeat(crew_state.side2[crew_state.active_idx2].stocks)}{" "}
                      ({crew_state.side2[crew_state.active_idx2].stocks} stock{crew_state.side2[crew_state.active_idx2].stocks > 1 ? "s" : ""})
                    </div>
                  </div>
                  <LegendAvatar
                    src={crew_state.side2[crew_state.active_idx2].portrait || undefined}
                    name={crew_state.side2[crew_state.active_idx2].legend}
                    size="sm"
                    borderColor="#e5484d"
                  />
                </div>
              </div>
            )}

          {/* Two-Side 3-Fighter Survival Lineups */}
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {([1, 2] as const).map((sideNum) => {
              const roster = sideNum === 1 ? crew_state.side1 : crew_state.side2;
              const activeIdx = sideNum === 1 ? crew_state.active_idx1 : crew_state.active_idx2;
              const isUserCrew = brief.user_side === sideNum;
              const roleLabels = ["#1 Titular", "#2 Segundo", "#3 Âncora"];
              return (
                <div
                  key={sideNum}
                  className={`rounded-xl border p-3.5 space-y-2.5 ${
                    sideNum === 1
                      ? "border-[#2b5278] bg-[#0c1926]/90"
                      : "border-[#632933] bg-[#1f1016]/90"
                  }`}
                >
                  <div className="flex items-center justify-between text-[11px] uppercase font-bold">
                    <span className={sideNum === 1 ? "text-[#7ae4e7]" : "text-[#fda4af]"}>
                      {sideNum === 1 ? "Trio Azul" : "Trio Vermelho"} {isUserCrew ? "• SUA EQUIPE" : ""}
                    </span>
                    {isUserCrew && crew_state.can_reorder && !isCompleted && (
                      <span className="text-[10px] text-[#ffd700] normal-case">
                        Ajuste a ordem antes do 1º duelo ↑↓
                      </span>
                    )}
                  </div>

                  {roster.map((f, idx) => {
                    const isFightingNow = !isCompleted && !f.eliminated && idx === activeIdx;
                    return (
                      <div
                        key={f.player_id}
                        className={`rounded-lg border p-2.5 flex items-center justify-between gap-2 transition ${
                          f.eliminated
                            ? "border-[#2a3340] bg-[#0b1017]/70 opacity-50"
                            : isFightingNow
                              ? "border-[#ffd700] bg-[#241d10] shadow-[0_0_12px_rgba(255,215,0,0.2)]"
                              : "border-[#253b52] bg-[#101c2a]"
                        }`}
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <LegendAvatar
                            src={f.portrait || undefined}
                            name={f.legend}
                            size="xs"
                            borderColor={isFightingNow ? "#ffd700" : sideNum === 1 ? "#38b6ff" : "#e5484d"}
                          />
                          <div className="min-w-0">
                            <div className="flex items-center gap-1.5 flex-wrap">
                              <span className="text-[10px] font-num uppercase text-[#8ba5bf]">{roleLabels[idx] || `#${idx + 1}`}</span>
                              <span className={`text-xs font-bold truncate ${f.eliminated ? "line-through text-[#8ba5bf]" : "text-white"}`}>
                                {f.tagged_name || f.name}
                              </span>
                              {f.is_user && (
                                <span className="rounded bg-[#38b6ff] text-[#0b1520] px-1 text-[9px] font-bold">VOCÊ</span>
                              )}
                              {isFightingNow && (
                                <span className="rounded bg-[#ffd700] text-[#111] px-1.5 text-[9px] font-bold uppercase">NO PALCO</span>
                              )}
                            </div>
                            <div className="text-[10px] text-[#9cb5cc] font-num">
                              {f.legend} • OVR {f.overall} {f.kos_earned ? `• ${f.kos_earned} KOs` : ""}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 shrink-0">
                          {f.eliminated ? (
                            <span className="rounded bg-[#3a151b] border border-[#e5484d]/50 px-2 py-0.5 text-[10px] font-bold text-[#ff9aa6]">
                              💀 KO
                            </span>
                          ) : (
                            <div className="flex items-center gap-0.5" title={`${f.stocks}/3 stocks restantes`}>
                              {[1, 2, 3].map((st) => (
                                <span
                                  key={st}
                                  className={`w-3.5 h-3.5 rounded-full border text-[9px] flex items-center justify-center ${
                                    st <= f.stocks
                                      ? "bg-[#e11d48] border-[#fda4af] text-white"
                                      : "bg-[#141d29] border-[#2c3f54] text-transparent"
                                  }`}
                                >
                                  ♥
                                </span>
                              ))}
                            </div>
                          )}

                          {isUserCrew && crew_state.can_reorder && !isCompleted && (
                            <div className="flex flex-col gap-0.5">
                              <button
                                type="button"
                                disabled={busy || idx === 0}
                                onClick={() => handleSwapCrewOrder(sideNum, idx, idx - 1)}
                                className="rounded bg-[#1a2e44] hover:bg-[#274463] p-0.5 text-[#7ae4e7] disabled:opacity-25 cursor-pointer"
                                title="Subir na ordem"
                              >
                                <ArrowUp className="w-3 h-3" />
                              </button>
                              <button
                                type="button"
                                disabled={busy || idx === roster.length - 1}
                                onClick={() => handleSwapCrewOrder(sideNum, idx, idx + 1)}
                                className="rounded bg-[#1a2e44] hover:bg-[#274463] p-0.5 text-[#7ae4e7] disabled:opacity-25 cursor-pointer"
                                title="Descer na ordem"
                              >
                                <ArrowDown className="w-3 h-3" />
                              </button>
                            </div>
                          )}
                        </div>
                      </div>
                    );
                  })}
                </div>
              );
            })}
          </div>

          {/* Bout-by-Bout Survival Relay Log */}
          {crew_state.bouts_log && crew_state.bouts_log.length > 0 && (
            <div className="pt-2 border-t border-[#3a2657] space-y-1.5">
              <div className="text-[10px] uppercase tracking-wider text-[#d8b4fe] font-bold">
                Histórico de Sobrevivência (Duelo a Duelo)
              </div>
              <div className="space-y-1">
                {crew_state.bouts_log.map((b) => (
                  <div
                    key={b.bout}
                    className="rounded-lg bg-[#0d1420]/90 border border-[#2c2542] px-3 py-1.5 text-[11px] flex flex-wrap items-center justify-between gap-2 font-num"
                  >
                    <span className="text-[#cbb8e6]">
                      <strong className="text-[#ffd700]">Duelo #{b.bout}:</strong> {b.p1_name} ({b.p1_start_stocks}❤️) vs{" "}
                      {b.p2_name} ({b.p2_start_stocks}❤️) • <span className="text-[#8ba5bf]">{b.map_name}</span>
                    </span>
                    <span className="text-[#6ee7b7] font-bold">
                      ✓ {b.winner_name} sobreviveu ({b.winner_stocks_left}❤️) • Eliminou {b.eliminated_name}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* RANKED REMATCH BANNER (AI Challenge OR Player Request) */}
      {isCompleted && !is_tournament && rematch && (
        <div
          className={`rounded-xl border-2 p-5 shadow-xl ${
            rematch.ai_offered
              ? "border-[#ffd700] bg-gradient-to-r from-[#2c220d] via-[#1c2b3d] to-[#2c220d]"
              : "border-[#325474] bg-[#10202e]"
          }`}
        >
          {rematch.ai_offered ? (
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <div className="w-11 h-11 rounded-xl bg-[#3d2e0f] border-2 border-[#ffd700] flex items-center justify-center shrink-0">
                  <Flame className="w-6 h-6 text-[#ffd700] animate-pulse" />
                </div>
                <div>
                  <div className="text-base text-[#ffd700] uppercase brawl-shadow-sm">
                    DESAFIO DE REVANCHE RECEBIDO!
                  </div>
                  <div className="text-xs text-[#e6eff7]">
                    <strong>{oppDisplayName}</strong> te chamou para uma <strong>Revanche ({series.mode.toUpperCase()} • MD{series.best_of})</strong> agora mesmo! Você aceita?
                  </div>
                </div>
              </div>
              <div className="flex items-center gap-2.5">
                <button
                  disabled={busy}
                  onClick={() => handleRespondRematch(true)}
                  className="brawl-btn-gold px-5 py-2.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <Check className="w-4 h-4" /> Aceitar Revanche
                </button>
                <button
                  disabled={busy}
                  onClick={() => handleRespondRematch(false)}
                  className="brawl-btn-red px-4 py-2.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <X className="w-4 h-4" /> Recusar
                </button>
              </div>
            </div>
          ) : rematch.rematch_series_id ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="text-xs text-[#73e6b3] flex items-center gap-2">
                <RotateCcw className="w-4 h-4" /> Revanche aceita e criada contra <strong>{oppDisplayName}</strong>!
              </div>
              {onOpenSeries && (
                <button
                  onClick={() => onOpenSeries(rematch.rematch_series_id!)}
                  className="brawl-btn-gold px-4 py-2 text-xs uppercase cursor-pointer"
                >
                  Ir para a Revanche →
                </button>
              )}
            </div>
          ) : rematch.can_request ? (
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <div className="text-sm text-white uppercase flex items-center gap-1.5">
                  <RotateCcw className="w-4 h-4 text-[#7ae4e7]" /> Quer uma Revanche?
                </div>
                <div className="text-xs text-[#9cb5cc]">
                  Chame <strong>{oppDisplayName}</strong> para mais uma MD{series.best_of} Ranked ({series.mode.toUpperCase()})! O rival pode aceitar ou recusar.
                </div>
              </div>
              <button
                disabled={busy}
                onClick={handleRequestRematch}
                className="brawl-btn-blue px-5 py-2.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
              >
                <RotateCcw className="w-4 h-4" /> Chamar para Revanche
              </button>
            </div>
          ) : (
            <div className="text-xs text-[#8fa9c2] flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-[#7ae4e7]" />
              {rematch.status === "declined"
                ? "Revanche encerrada (recusada)."
                : "Limite semanal de jogos Ranked atingido para revanche."}
            </div>
          )}
        </div>
      )}

      {/* Tournament-Only Map Striking (1-2-1 & Counterpicks) — NEVER rendered in Ranked 1v1 or Ranked 2v2! */}
      {!isCompleted && is_tournament && map_strike && (
        <Panel
          title={`Map Striking Oficial — Game ${map_strike.game_number} (${
            map_strike.phase === "strike_1_2_1" ? "1-2-1" : "Counterpick"
          })`}
          subtitle={map_strike.log[map_strike.log.length - 1]}
          action={
            !map_strike.picked_map && (
              <button
                onClick={() => handleMapStrike(undefined, true)}
                disabled={busy}
                className="brawl-btn-slate px-3 py-1.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Dices className="w-3.5 h-3.5 text-[#ffd700]" /> Sortear Mapa
              </button>
            )
          }
        >
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
            {map_strike.pool.map((m) => {
              const banned = map_strike.banned.includes(m);
              const picked = map_strike.picked_map === m;
              const clickable = !banned && !map_strike.picked_map;
              return (
                <button
                  key={m}
                  type="button"
                  disabled={!clickable || busy}
                  onClick={() => handleMapStrike(m)}
                  className={`rounded-lg border-2 p-3 text-center transition ${
                    picked
                      ? "border-[#ffd700] bg-[#362c0e] text-[#ffd700]"
                      : banned
                        ? "border-[#4a2229] bg-[#1a1116] text-[#7a4b52] line-through opacity-60"
                        : "border-[#2f5170] bg-[#10202e] hover:border-[#e5484d] text-white cursor-pointer"
                  }`}
                >
                  <div className="flex justify-center mb-1">
                    {picked ? (
                      <MapPin className="w-5 h-5 text-[#ffd700]" />
                    ) : banned ? (
                      <XCircle className="w-5 h-5 text-[#e5484d]" />
                    ) : (
                      <MapPin className="w-5 h-5 text-[#7ae4e7]" />
                    )}
                  </div>
                  <div className="text-xs leading-tight">{m}</div>
                  <div className="text-[10px] mt-1 uppercase">
                    {picked ? "TRAVADO" : banned ? "BANIDO" : map_strike.user_action === "pick" ? "ESCOLHER" : "BANIR"}
                  </div>
                </button>
              );
            })}
          </div>
        </Panel>
      )}

      {/* Main Matchday Controls */}
      {!isCompleted && (
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          {/* LEFT: Clean Room Briefing + Hybrid Simulation */}
          <div className="lg:col-span-5 space-y-5">
            <Panel
              title="1. Configurar Sala no Brawlhalla"
              subtitle={`Game ${room_setup.next_game_number} de MD${room_setup.best_of}`}
              action={
                <a
                  href={room_setup.steam_uri}
                  className="brawl-btn-blue px-3 py-1.5 text-xs uppercase inline-flex items-center gap-1.5"
                >
                  <ExternalLink className="w-3.5 h-3.5" /> Abrir Steam
                </a>
              }
            >
              <div className="space-y-3">
                <div className="rounded-lg bg-[#0f1c29] border border-[#28435c] p-3 text-xs space-y-1.5">
                  <div className="flex justify-between">
                    <span className="text-[#8ba5bf]">Modo:</span>
                    <span className="text-[#7ae4e7]">{room_setup.mode_label}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#8ba5bf]">Regras:</span>
                    <span className="text-white">{room_setup.rules}</span>
                  </div>
                  <div className="flex justify-between">
                    <span className="text-[#8ba5bf]">Mapa:</span>
                    <span className="text-[#ffd700]">{mapName}</span>
                  </div>
                </div>

                {room_setup.bots.map((b, i) => (
                  <div
                    key={i}
                    className="rounded-lg border-2 border-[#2a4561] bg-[#0f1c29] p-3 flex items-center justify-between gap-3"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      <LegendAvatar src={b.legend_portrait} name={b.legend} size="sm" borderColor={b.difficulty_color} />
                      <div className="min-w-0">
                        <div className="text-[10px] uppercase text-[#8ba5bf]">{b.role}</div>
                        <div className="text-sm text-white truncate">
                          {b.player_name} — <span className="text-[#7ae4e7]">{b.legend}</span>
                        </div>
                        <div className="text-[10px] text-[#7c97b0]">{b.note}</div>
                      </div>
                    </div>
                    <BotDiffBadge difficulty={b.difficulty} />
                  </div>
                ))}
              </div>
            </Panel>

            <Panel title="Simulação Híbrida" subtitle="Simule 1 game ou a série inteira instantaneamente">
              <div className="grid grid-cols-2 gap-3">
                <button
                  onClick={() => handleSimulate(false)}
                  disabled={busy}
                  className="brawl-btn-blue py-2.5 text-xs uppercase flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <Swords className="w-4 h-4" /> Simular Game
                </button>
                <button
                  onClick={() => handleSimulate(true)}
                  disabled={busy}
                  className="brawl-btn-slate py-2.5 text-xs uppercase flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-50"
                >
                  <FastForward className="w-4 h-4 text-[#ffd700]" /> Simular Série
                </button>
              </div>
            </Panel>
          </div>

          {/* RIGHT: Native .replay Reader + Automatic Match Reporting */}
          <div className="lg:col-span-7">
            <Panel
              title="2. Leitor de .replay & Report Automático"
              subtitle="Basta jogar a partida no Brawlhalla — assim que o .replay for salvo, o resultado é lido e reportado automaticamente!"
            >
              {/* Auto-Report Toggle Card */}
              <div className="mb-4 rounded-xl border-2 border-[#2d5170] bg-[#0e1d2b] p-3.5 flex flex-wrap items-center justify-between gap-3">
                <div className="flex items-center gap-3">
                  <div
                    className={`w-10 h-10 rounded-lg flex items-center justify-center border-2 ${
                      autoReport
                        ? "bg-[#123828] border-[#3dd68c] text-[#73e6b3]"
                        : "bg-[#1a2938] border-[#32516e] text-[#8ba5bf]"
                    }`}
                  >
                    <Zap className="w-5 h-5" />
                  </div>
                  <div>
                    <div className="text-sm text-white uppercase">
                      Report Automático ao detectar <code className="text-[#7ae4e7]">.replay</code>
                    </div>
                    <div className="text-[11px] text-[#9cb5cc]">
                      {autoReport
                        ? "Ativado: ao terminar a partida no jogo, vencedor, mapa, stocks e duração são salvos na hora."
                        : "Modo Revisão: preenche os campos automaticamente e aguarda seu clique em Confirmar."}
                    </div>
                  </div>
                </div>
                <button
                  type="button"
                  onClick={toggleAutoReport}
                  className={`px-3.5 py-1.5 rounded-lg text-xs uppercase cursor-pointer border-2 transition ${
                    autoReport
                      ? "bg-[#164a32] border-[#3dd68c] text-[#73e6b3]"
                      : "bg-[#192838] border-[#3a5975] text-[#9cb5cc]"
                  }`}
                >
                  {autoReport ? "AUTO: LIGADO" : "AUTO: DESLIGADO"}
                </button>
              </div>

              {/* Manual .replay Upload + Recent Replays quick-picker */}
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-4">
                <label className="brawl-btn-blue p-3 flex items-center justify-center gap-2.5 cursor-pointer">
                  <FileUp className="w-5 h-5" />
                  <div className="text-left">
                    <div className="text-xs uppercase">Importar .replay Manualmente</div>
                    <div className="text-[10px] opacity-85">Leitura binária nativa do jogo</div>
                  </div>
                  <input type="file" accept=".replay" className="hidden" onChange={handleReplayUpload} />
                </label>

                <button
                  type="button"
                  onClick={loadBriefing}
                  className="brawl-btn-slate p-3 flex items-center justify-center gap-2 cursor-pointer"
                >
                  <RefreshCw className="w-4 h-4 text-[#7ae4e7]" />
                  <div className="text-left">
                    <div className="text-xs uppercase">Atualizar Pasta de Replays</div>
                    <div className="text-[10px] text-[#9bb4cb]">{recentFiles.length} arquivo(s) recente(s)</div>
                  </div>
                </button>
              </div>

              {recentFiles.length > 0 && (
                <div className="mb-4 rounded-lg bg-[#0f1c29] border border-[#253d54] p-2.5">
                  <div className="text-[10px] uppercase text-[#7ae4e7] mb-1.5">
                    Clique em um .replay recente para carregar os dados:
                  </div>
                  <div className="flex flex-wrap gap-1.5">
                    {recentFiles.slice(0, 5).map((f) => (
                      <button
                        type="button"
                        key={f.full_path}
                        onClick={() => handleParseRecentPath(f.full_path)}
                        className="rounded bg-[#1b2e42] hover:bg-[#27425e] border border-[#325170] px-2.5 py-1 text-[11px] text-white cursor-pointer"
                      >
                        {f.filename}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              {detectedReplay && (
                <div className="mb-4 rounded-lg bg-[#152d42] border border-[#38b6ff] p-3 text-xs">
                  <div className="text-[#7ae4e7]">Replay lido: {detectedReplay.filename}</div>
                  <div className="text-white mt-0.5">
                    Mapa: {detectedReplay.map_name} • {detectedReplay.duration_seconds}s • Vencedor:{" "}
                    {detectedReplay.winner_names.join(", ") || "-"} ({detectedReplay.winner_stocks_remaining}-stock)
                  </div>
                </div>
              )}

              {/* Full Manual Report / Confirmation Form (Stocks, DMG, KOs, Falls, Legends!) */}
              <form onSubmit={handleRecordGame} className="space-y-4 border-t border-[#253c54] pt-4">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="text-xs uppercase text-[#ffd700] font-bold">
                    Report Manual / Confirmação de Partida (Game {room_setup.next_game_number})
                  </div>
                  <span className="text-[10px] text-[#8fa9c2]">
                    Preencha Stocks, Dano, KOs e Quedas manualmente ou deixe em branco se preferir
                  </span>
                </div>

                <div className="grid grid-cols-2 gap-3">
                  <button
                    type="button"
                    onClick={() => {
                      setWinnerSide(1);
                      if (source !== "replay") setSource("manual");
                    }}
                    className={`rounded-lg border-2 p-3 text-left transition cursor-pointer ${
                      winnerSide === 1
                        ? "border-[#3dd68c] bg-[#143829] text-white"
                        : "border-[#243b54] bg-[#0f1c29] text-[#8fa9c2]"
                    }`}
                  >
                    <div className="text-[10px] uppercase">Vencedor do Game</div>
                    <div className="text-sm truncate mt-0.5">{side1Names}</div>
                  </button>
                  <button
                    type="button"
                    onClick={() => {
                      setWinnerSide(2);
                      if (source !== "replay") setSource("manual");
                    }}
                    className={`rounded-lg border-2 p-3 text-left transition cursor-pointer ${
                      winnerSide === 2
                        ? "border-[#3dd68c] bg-[#143829] text-white"
                        : "border-[#243b54] bg-[#0f1c29] text-[#8fa9c2]"
                    }`}
                  >
                    <div className="text-[10px] uppercase">Vencedor do Game</div>
                    <div className="text-sm truncate mt-0.5">{side2Names}</div>
                  </button>
                </div>

                <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
                  <div className="col-span-2">
                    <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Mapa</label>
                    <select
                      value={mapName}
                      onChange={(e) => setMapName(e.target.value)}
                      className="w-full rounded border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-2 text-xs text-white"
                    >
                      {legalMaps.map((m) => (
                        <option key={m} value={m}>
                          {m}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Stocks Rest.</label>
                    <select
                      value={stocksLeft}
                      onChange={(e) => setStocksLeft(Number(e.target.value))}
                      className="w-full rounded border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-2 text-xs font-num text-white"
                    >
                      <option value={1}>1-Stock</option>
                      <option value={2}>2-Stock</option>
                      <option value={3}>3-Stock</option>
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Duração (s)</label>
                    <input
                      type="number"
                      min={15}
                      max={900}
                      value={durationSec}
                      onChange={(e) => setDurationSec(Number(e.target.value))}
                      className="w-full rounded border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-2 text-xs font-num text-white"
                    />
                  </div>
                </div>

                {/* Manual Legends Picked */}
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  <div>
                    <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Sua Lenda no Game</label>
                    <select
                      value={userLegend}
                      onChange={(e) => setUserLegend(e.target.value)}
                      className="w-full rounded border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-2 text-xs text-white"
                    >
                      {meta.legends.map((l) => (
                        <option key={l.name} value={l.name}>
                          {l.name}
                        </option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[10px] uppercase text-[#ffb8be] mb-1">Lenda do Rival</label>
                    <select
                      value={oppLegend}
                      onChange={(e) => setOppLegend(e.target.value)}
                      className="w-full rounded border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-2 text-xs text-white"
                    >
                      {meta.legends.map((l) => (
                        <option key={l.name} value={l.name}>
                          {l.name}
                        </option>
                      ))}
                    </select>
                  </div>
                </div>

                {/* Manual Box Score Inputs (DMG Dealt, DMG Taken, KOs, Falls, SD) */}
                <div className="rounded-lg bg-[#0d1926] border border-[#28445e] p-3 space-y-2">
                  <div className="text-[10px] uppercase text-[#7ae4e7] font-bold">
                    Estatísticas Manuais da Partida (Opcional — preenche o Box Score da Série)
                  </div>
                  <div className="grid grid-cols-2 sm:grid-cols-5 gap-2.5">
                    <div>
                      <label className="block text-[10px] uppercase text-[#3dd68c] mb-1">DMG Dado</label>
                      <input
                        type="number"
                        min={0}
                        max={5000}
                        placeholder="Ex: 520"
                        value={manualDmgDealt}
                        onChange={(e) => setManualDmgDealt(e.target.value)}
                        className="w-full rounded border border-[#2a4561] bg-[#102030] px-2 py-1.5 text-xs font-num text-white"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] uppercase text-[#ff9aa6] mb-1">DMG Sofrido</label>
                      <input
                        type="number"
                        min={0}
                        max={5000}
                        placeholder="Ex: 410"
                        value={manualDmgTaken}
                        onChange={(e) => setManualDmgTaken(e.target.value)}
                        className="w-full rounded border border-[#2a4561] bg-[#102030] px-2 py-1.5 text-xs font-num text-white"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] uppercase text-[#ffd700] mb-1">Seus KOs</label>
                      <input
                        type="number"
                        min={0}
                        max={12}
                        placeholder="Ex: 3"
                        value={manualKos}
                        onChange={(e) => setManualKos(e.target.value)}
                        className="w-full rounded border border-[#2a4561] bg-[#102030] px-2 py-1.5 text-xs font-num text-white"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] uppercase text-[#9cb5cc] mb-1">Quedas</label>
                      <input
                        type="number"
                        min={0}
                        max={12}
                        placeholder="Ex: 1"
                        value={manualFalls}
                        onChange={(e) => setManualFalls(e.target.value)}
                        className="w-full rounded border border-[#2a4561] bg-[#102030] px-2 py-1.5 text-xs font-num text-white"
                      />
                    </div>
                    <div>
                      <label className="block text-[10px] uppercase text-[#8fa9c2] mb-1">Suicídios (SD)</label>
                      <input
                        type="number"
                        min={0}
                        max={6}
                        value={manualSuicides}
                        onChange={(e) => setManualSuicides(e.target.value)}
                        className="w-full rounded border border-[#2a4561] bg-[#102030] px-2 py-1.5 text-xs font-num text-white"
                      />
                    </div>
                  </div>
                </div>

                <button
                  type="submit"
                  disabled={busy}
                  className="brawl-btn-gold w-full py-3 text-sm uppercase tracking-wider flex items-center justify-center gap-2 cursor-pointer disabled:opacity-50"
                >
                  <CheckCircle2 className="w-4 h-4" /> Reportar Game {room_setup.next_game_number} ({source === "replay" ? ".replay" : "Manual"})
                </button>
              </form>
            </Panel>
          </div>
        </div>
      )}

      {/* POST-MATCH INDIVIDUAL 2V2 ELO (STRICTLY SHOWN ONLY AFTER 2V2 SERIES COMPLETION!) */}
      {series.mode === "2v2" &&
        isCompleted &&
        brief.post_match_2v2_individual &&
        brief.post_match_2v2_individual.length > 0 && (
          <Panel
            title="ELO Individual 2v2 — Resumo Pós-Partida"
            subtitle="O ELO Individual 2v2 define o matchmaking (média dos dois parceiros) e só é revelado após o encerramento da partida!"
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3">
              {brief.post_match_2v2_individual.map((entry) => (
                <button
                  type="button"
                  key={entry.player_id}
                  onClick={() => onOpenProfile?.(entry.player_id)}
                  className={`rounded-xl border-2 p-3 text-left transition cursor-pointer ${
                    entry.is_user
                      ? "border-[#ffd700] bg-[#242010]"
                      : entry.side === 1
                        ? "border-[#2a5475] bg-[#0f2030]"
                        : "border-[#5c2b33] bg-[#241319]"
                  }`}
                >
                  <div className="flex items-center justify-between gap-2 text-xs">
                    <span className="text-white font-bold truncate">{entry.name}</span>
                    <span
                      className={`rounded px-1.5 py-0.5 text-[9px] uppercase ${
                        entry.side === 1 ? "bg-[#15354f] text-[#7ae4e7]" : "bg-[#451d25] text-[#ffb8be]"
                      }`}
                    >
                      Time {entry.side}
                    </span>
                  </div>
                  <div className="mt-2 flex items-baseline justify-between font-num">
                    <span className="text-xs text-[#8fa9c2]">
                      {entry.elo_before} → <strong className="text-base text-[#d8b4fe]">{entry.elo_after}</strong>
                    </span>
                    <span
                      className={`text-sm font-bold ${
                        entry.delta >= 0 ? "text-[#3dd68c]" : "text-[#ff8787]"
                      }`}
                    >
                      {entry.delta >= 0 ? `+${entry.delta}` : entry.delta}
                    </span>
                  </div>
                </button>
              ))}
            </div>
          </Panel>
        )}

      {/* SERIES BOX SCORE (DMG DEALT / TAKEN + KOs / FALLS TOTAL ACROSS SERIES!) */}
      {brief.series_box_score && brief.series_box_score.length > 0 && (
        <Panel
          title="Estatísticas da Série (DMG Dado / Sofrido & KOs)"
          subtitle="Soma total de dano causado, dano sofrido, KOs e quedas de cada jogador nos games simulados da série"
        >
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-2.5 px-3">Lado</th>
                  <th className="py-2.5 px-3">Jogador</th>
                  <th className="py-2.5 px-3">Lenda</th>
                  <th className="py-2.5 px-3 text-right">DMG Dado</th>
                  <th className="py-2.5 px-3 text-right">DMG Sofrido</th>
                  <th className="py-2.5 px-3 text-right">KOs</th>
                  <th className="py-2.5 px-3 text-right">Quedas</th>
                </tr>
              </thead>
              <tbody>
                {brief.series_box_score.map((row) => (
                  <tr key={row.player_id} className={row.is_user ? "!bg-[#16344d]" : ""}>
                    <td className="py-2.5 px-3">
                      <span
                        className={`rounded px-2 py-0.5 text-[10px] uppercase font-bold ${
                          row.side === 1 ? "bg-[#143752] text-[#7ae4e7]" : "bg-[#451d25] text-[#ffb8be]"
                        }`}
                      >
                        Time {row.side}
                      </span>
                    </td>
                    <td className="py-2.5 px-3">
                      <button
                        type="button"
                        onClick={() => onOpenProfile?.(row.player_id)}
                        className="text-white hover:text-[#ffd700] hover:underline font-bold cursor-pointer"
                      >
                        {row.name}
                      </button>
                      {row.is_user && (
                        <span className="ml-1.5 rounded bg-[#38b6ff] text-[#0c1622] px-1.5 text-[9px] uppercase font-bold">
                          VOCÊ
                        </span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 text-[#cfe4f5]">{row.legend || "-"}</td>
                    <td className="py-2.5 px-3 text-right font-num text-[#3dd68c] font-bold">
                      {Math.round(row.damage_dealt).toLocaleString()}
                    </td>
                    <td className="py-2.5 px-3 text-right font-num text-[#ff9aa6]">
                      {Math.round(row.damage_taken).toLocaleString()}
                    </td>
                    <td className="py-2.5 px-3 text-right font-num text-[#ffd700] font-bold">{row.kos}</td>
                    <td className="py-2.5 px-3 text-right font-num text-[#9cb5cc]">{row.falls}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}

      <Panel title="Histórico de Games da Série" subtitle={`${games.length} game(s) registrado(s)`}>
        {games.length === 0 ? (
          <p className="text-xs text-[#8ba5bf]">Nenhum game registrado ainda.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-2.5 px-3">Game</th>
                  <th className="py-2.5 px-3">Vencedor</th>
                  <th className="py-2.5 px-3">Mapa</th>
                  <th className="py-2.5 px-3">Stocks</th>
                  <th className="py-2.5 px-3">DMG / KOs (Game)</th>
                  <th className="py-2.5 px-3">Duração</th>
                  <th className="py-2.5 px-3">Fonte</th>
                </tr>
              </thead>
              <tbody>
                {games.map((g) => (
                  <tr key={g.id}>
                    <td className="py-2.5 px-3 font-num text-[#7ae4e7]">G{g.game_number}</td>
                    <td className="py-2.5 px-3 text-[#3dd68c]">{g.winner_side === 1 ? side1Names : side2Names}</td>
                    <td className="py-2.5 px-3 text-white">{g.map_name}</td>
                    <td className="py-2.5 px-3 font-num text-[#ffd700]">{g.stocks_remaining}-stock</td>
                    <td className="py-2.5 px-3 font-num text-[11px]">
                      {g.player_stats && g.player_stats.length > 0 ? (
                        <div className="flex flex-wrap gap-x-3 gap-y-0.5">
                          {g.player_stats.map((ps) => (
                            <span key={ps.player_id} className="text-[#cfe4f5]">
                              <strong className={ps.side === 1 ? "text-[#7ae4e7]" : "text-[#ffb8be]"}>
                                {ps.name.split(" | ").pop()}
                              </strong>
                              : <span className="text-[#3dd68c]">{Math.round(ps.damage_dealt)}</span> dmg /{" "}
                              <span className="text-[#ffd700]">{ps.kos} KO</span>
                            </span>
                          ))}
                        </div>
                      ) : g.user_damage_dealt ? (
                        <span className="text-[#cfe4f5]">
                          {Math.round(g.user_damage_dealt)} dmg • {g.user_kos ?? 0} KO
                        </span>
                      ) : (
                        <span className="text-[#6f8ba6]">—</span>
                      )}
                    </td>
                    <td className="py-2.5 px-3 font-num">
                      {Math.floor(g.duration_seconds / 60)}:{String(g.duration_seconds % 60).padStart(2, "0")}
                    </td>
                    <td className="py-2.5 px-3 uppercase text-[10px] text-[#ffd700]">{g.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}
