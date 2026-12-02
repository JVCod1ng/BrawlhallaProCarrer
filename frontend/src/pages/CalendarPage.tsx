import React, { useEffect, useMemo, useState } from "react";
import {
  CalendarDays,
  CheckCircle2,
  ChevronLeft,
  ChevronRight,
  Coins,
  FastForward,
  Gamepad2,
  GitBranch,
  Globe2,
  LayoutGrid,
  List,
  Mail,
  Plane,
  Play,
  SkipForward,
  Sparkles,
  Trophy,
  Users,
  XCircle,
} from "lucide-react";
import { api } from "../api/client";
import { Panel, TierBadge } from "../components/UiKit";
import type { CalendarData, CalendarDayCell, CalendarEvent } from "../types";

const WEEKDAY_HEADERS = ["DOM", "SEG", "TER", "QUA", "QUI", "SEX", "SÁB"];

const TIER_CHIP_STYLES: Record<string, string> = {
  bcx: "bg-gradient-to-r from-[#ffd700] to-[#f59e0b] text-[#0c1622] border-[#fff3a1] font-bold",
  lan: "bg-[#3d2b0d] text-[#ffd700] border-[#e0a518]",
  seasonal: "bg-[#11314d] text-[#7ae4e7] border-[#38b6ff]",
  org_cup: "bg-[#3b2010] text-[#ffb370] border-[#f97316]",
  special: "bg-[#14362a] text-[#6ee7b7] border-[#10b981]",
  community: "bg-[#172c40] text-[#c7e4f7] border-[#365f82]",
};

const VARIANT_LABELS: Record<string, string> = {
  brawlball: "Brawlball 2v2 • Brawlball Arena",
  triples: "Eternal Sports Triples • Equipes",
  kung_foot: "Kung Foot 2v2 • Kung Foot Arena",
  crew_battle: "Crew Battle • Crew Stock MD5",
  standard: "Competitivo Oficial",
};

const STATUS_META: Record<
  CalendarEvent["status"],
  { label: string; cls: string }
> = {
  scheduled: { label: "Agendado", cls: "bg-[#16293b] text-[#9cb5cc] border-[#2e4d69]" },
  invite_pending: { label: "Convite nos E-mails", cls: "bg-[#382b0c] text-[#ffd700] border-[#ffd700]" },
  in_progress: { label: "Em Andamento", cls: "bg-[#12364d] text-[#7ae4e7] border-[#38b6ff]" },
  completed: { label: "Concluído", cls: "bg-[#133827] text-[#6ee7b7] border-[#22c55e]" },
  declined: { label: "Recusado", cls: "bg-[#3a161d] text-[#ff9aa6] border-[#e5484d]" },
  missed: { label: "Encerrado", cls: "bg-[#1a2530] text-[#7b93ab] border-[#2a3b4d]" },
};

function formatDaysDelta(daysUntil: number): string {
  if (daysUntil === 0) return "HOJE";
  if (daysUntil === 1) return "AMANHÃ";
  if (daysUntil > 1) return `EM ${daysUntil} DIAS`;
  if (daysUntil === -1) return "ONTEM";
  return `HÁ ${Math.abs(daysUntil)} DIAS`;
}

export function CalendarPage({
  careerId,
  onReloadDashboard,
  onOpenMatchday,
  onNavigate,
  onNotify,
}: {
  careerId: number;
  onReloadDashboard: () => Promise<void>;
  onOpenMatchday: (seriesId: number) => void;
  onNavigate: (tab: string) => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [data, setData] = useState<CalendarData | null>(null);
  const [viewYear, setViewYear] = useState<number | undefined>(undefined);
  const [viewMonth, setViewMonth] = useState<number | undefined>(undefined);
  const [selectedDate, setSelectedDate] = useState<string | null>(null);
  const [viewMode, setViewMode] = useState<"month" | "roadmap">("month");
  const [showRoadmapPoster, setShowRoadmapPoster] = useState(false);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  async function loadCalendar(y?: number, m?: number, focusDate?: string) {
    try {
      const res = await api.getCalendar(careerId, y, m);
      setData(res);
      setViewYear(res.view_year);
      setViewMonth(res.view_month);
      if (focusDate) {
        setSelectedDate(focusDate);
      } else if (!selectedDate || !res.days.some((d) => d.date === selectedDate)) {
        const todayInView = res.days.find((d) => d.is_today);
        const firstEventInMonth = res.days.find((d) => d.in_month && d.events.length > 0);
        const firstInMonth = res.days.find((d) => d.in_month);
        setSelectedDate(todayInView?.date || firstEventInMonth?.date || firstInMonth?.date || res.current_date);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    setSelectedDate(null);
    loadCalendar(undefined, undefined);
  }, [careerId]);

  function handleChangeMonth(delta: number) {
    if (!data) return;
    let ny = data.view_year;
    let nm = data.view_month + delta;
    if (nm < 1) {
      nm = 12;
      ny = Math.max(2026, ny - 1);
    } else if (nm > 12) {
      nm = 1;
      ny += 1;
    }
    setSelectedDate(null);
    loadCalendar(ny, nm);
  }

  function handleJumpToDate(isoDate: string) {
    const [yStr, mStr] = isoDate.split("-");
    const y = Number(yStr);
    const m = Number(mStr);
    setViewMode("month");
    loadCalendar(y, m, isoDate);
  }

  async function handleAdvance(payload: { days?: number; skip_to_event?: boolean; target_date?: string }) {
    setBusy(true);
    try {
      const res = await api.advanceDay(careerId, payload);
      const orgPart =
        res.org_net && res.org_net !== 0
          ? ` • Caixa ORG: ${res.org_net > 0 ? "+" : ""}USD ${Math.round(res.org_net).toLocaleString()}`
          : "";
      const payPart =
        res.weekly_income > 0 ? ` • Salário/Sponsors: +USD ${Math.round(res.weekly_income).toLocaleString()}` : "";

      if (res.tournament_invites_sent && res.tournament_invites_sent.length > 0) {
        const names = [...new Set(res.tournament_invites_sent.map((i) => i.name))].join(", ");
        onNotify(
          `Dia de Campeonato (${res.date_label})! Convite(s) para ${names} nos E-mails — Aceite ou Recuse!${orgPart}`
        );
      } else if (res.season_rolled) {
        onNotify(`Feliz Ano Novo! Temporada ${res.season} aberta em ${res.date_label}!${payPart}${orgPart}`);
      } else {
        onNotify(
          `${res.date_label} (+${res.days_advanced} ${res.days_advanced === 1 ? "dia" : "dias"})${payPart}${orgPart}`
        );
      }

      const [nyStr, nmStr] = res.current_date.split("-");
      await Promise.all([
        onReloadDashboard(),
        loadCalendar(Number(nyStr), Number(nmStr), res.current_date),
      ]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  const selectedDay: CalendarDayCell | null = useMemo(() => {
    if (!data) return null;
    return data.days.find((d) => d.date === selectedDate) || data.days.find((d) => d.is_today) || data.days[0] || null;
  }, [data, selectedDate]);

  const roadmapByMonth = useMemo(() => {
    if (!data) return [];
    const grouped = new Map<number, CalendarEvent[]>();
    for (const ev of data.annual_roadmap) {
      if (!grouped.has(ev.month)) grouped.set(ev.month, []);
      grouped.get(ev.month)!.push(ev);
    }
    return data.months_summary.map((ms) => ({
      ...ms,
      events: grouped.get(ms.month) || [],
    }));
  }, [data]);

  if (loading || !data) {
    return <div className="p-10 text-center text-[#8fa9c2]">Carregando Calendário Oficial...</div>;
  }

  const yearPct = Math.min(100, Math.round((data.day_of_year / data.days_in_year) * 100));
  const nextEv = data.upcoming_events[0] || null;

  return (
    <div className="space-y-5">
      {/* Official Brawlhalla Calendar Command Header */}
      <div className="rounded-xl border-2 border-[#35637d] bg-gradient-to-r from-[#1d4256] via-[#152d40] to-[#0f1d2b] p-5 shadow-2xl">
        <div className="flex flex-col xl:flex-row xl:items-center justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2 text-[11px] uppercase tracking-wider text-[#7ae4e7]">
              <span className="inline-flex items-center gap-1 rounded bg-[#0d1c29] border border-[#2f5473] px-2 py-0.5 text-[#ffd700] font-num">
                <CalendarDays className="w-3.5 h-3.5" /> TEMPORADA {data.season} ({data.current_year})
              </span>
              <span className="font-num text-[#b8d2e8]">
                Dia {data.day_of_year} / {data.days_in_year} ({yearPct}%)
              </span>
              <span className="rounded bg-[#0d1c29] border border-[#2a4863] px-2 py-0.5">
                Servidor: <strong className="text-white">{data.active_region}</strong>
              </span>
              {data.bootcamp_region && data.bootcamp_weeks_remaining > 0 && (
                <span className="inline-flex items-center gap-1 rounded bg-[#2d240f] border border-[#ffd700] px-2 py-0.5 text-[#ffd700]">
                  <Plane className="w-3 h-3" /> Bootcamp {data.bootcamp_region} ({data.bootcamp_weeks_remaining} sem)
                </span>
              )}
            </div>

            <h1 className="text-2xl md:text-3xl text-white uppercase brawl-shadow">
              {data.current_date_long}
            </h1>

            <div className="flex flex-wrap items-center gap-3 text-xs text-[#9cb5cc]">
              <span className="inline-flex items-center gap-1">
                <Coins className="w-3.5 h-3.5 text-[#ffd700]" /> Segundas-feiras: Fechamento de Salários, ORG &amp; Mercado
              </span>
              {nextEv && (
                <button
                  onClick={() => nextEv.date && handleJumpToDate(nextEv.date)}
                  className="inline-flex items-center gap-1 text-[#7ae4e7] hover:text-[#ffd700] underline cursor-pointer"
                >
                  <Trophy className="w-3.5 h-3.5" />
                  Próximo Camp: {nextEv.name} ({nextEv.date_label} • {formatDaysDelta(nextEv.days_until ?? 0)})
                </button>
              )}
            </div>
          </div>

          {/* Primary Daily Controls */}
          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {data.pending_invites_count > 0 ? (
              <button
                onClick={() => onNavigate("inbox")}
                className="brawl-btn-gold px-4 py-2.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer"
              >
                <Mail className="w-4 h-4" /> Responder Convites ({data.pending_invites_count})
              </button>
            ) : (
              <>
                <button
                  disabled={busy}
                  onClick={() => handleAdvance({ days: 1 })}
                  className="brawl-btn-gold px-4 py-2.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-45"
                >
                  <Play className="w-3.5 h-3.5 fill-current" /> Avançar 1 Dia
                </button>
                <button
                  disabled={busy}
                  onClick={() => handleAdvance({ days: 7 })}
                  className="brawl-btn-blue px-3.5 py-2.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-45"
                >
                  <FastForward className="w-3.5 h-3.5" /> +7 Dias
                </button>
                <button
                  disabled={busy}
                  onClick={() => handleAdvance({ skip_to_event: true })}
                  className="brawl-btn-slate border-[#ffd700]/60 px-3.5 py-2.5 text-xs uppercase inline-flex items-center gap-1.5 text-[#ffd700] cursor-pointer disabled:opacity-45"
                >
                  <SkipForward className="w-3.5 h-3.5" /> Pular p/ Próximo Camp
                </button>
              </>
            )}

            <div className="flex rounded-lg border-2 border-[#2a4561] bg-[#0c1722] p-0.5 text-xs ml-auto sm:ml-0">
              <button
                onClick={() => setViewMode("month")}
                className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded uppercase cursor-pointer ${
                  viewMode === "month" ? "bg-[#38b6ff] text-[#0c1622]" : "text-[#9cb5cc]"
                }`}
              >
                <LayoutGrid className="w-3.5 h-3.5" /> Mensal
              </button>
              <button
                onClick={() => setViewMode("roadmap")}
                className={`inline-flex items-center gap-1 px-2.5 py-1.5 rounded uppercase cursor-pointer ${
                  viewMode === "roadmap" ? "bg-[#ffd700] text-[#0c1622]" : "text-[#9cb5cc]"
                }`}
              >
                <List className="w-3.5 h-3.5" /> Roadmap Anual
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Month & Year Navigation Bar */}
      <div className="brawl-panel p-3 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <button
              onClick={() => handleChangeMonth(-1)}
              className="brawl-btn-slate p-1.5 cursor-pointer"
              title="Mês anterior"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <div className="min-w-44 text-center">
              <span className="text-lg text-white uppercase brawl-shadow-sm">
                {viewMode === "month" ? `${data.view_month_name} ${data.view_year}` : `Circuito Completo ${data.view_year}`}
              </span>
            </div>
            <button
              onClick={() => handleChangeMonth(1)}
              className="brawl-btn-slate p-1.5 cursor-pointer"
              title="Próximo mês"
            >
              <ChevronRight className="w-4 h-4" />
            </button>

            <button
              onClick={() => handleJumpToDate(data.current_date)}
              className="ml-1 rounded-lg border border-[#38b6ff] bg-[#122b40] hover:bg-[#1a3c59] px-2.5 py-1 text-[11px] uppercase text-[#7ae4e7] cursor-pointer"
            >
              Ir para Hoje
            </button>
          </div>

          {/* Year Quick Switcher + Legend Key */}
          <div className="flex flex-wrap items-center gap-3 text-[10px] uppercase">
            <div className="flex items-center gap-1.5">
              {[data.current_year, data.current_year + 1].map((yr) => (
                <button
                  key={yr}
                  onClick={() => loadCalendar(yr, viewMode === "month" ? data.view_month : 1)}
                  className={`px-2.5 py-1 rounded border font-num cursor-pointer ${
                    data.view_year === yr
                      ? "border-[#ffd700] bg-[#2c2410] text-[#ffd700]"
                      : "border-[#274059] bg-[#0e1a26] text-[#9cb5cc]"
                  }`}
                >
                  {yr}
                </button>
              ))}
            </div>

            <div className="hidden md:flex items-center gap-2.5 text-[#9cb5cc]">
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#ffd700]" /> BCX / LAN
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#38b6ff]" /> Seasonal
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#10b981]" /> Especial
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#f97316]" /> ORG Cup
              </span>
              <span className="inline-flex items-center gap-1">
                <span className="w-2.5 h-2.5 rounded-full bg-[#60a5fa]/60" /> Comunidade
              </span>
            </div>
          </div>
        </div>

        {/* 12 Month Pills */}
        <div className="grid grid-cols-4 sm:grid-cols-6 lg:grid-cols-12 gap-1.5">
          {data.months_summary.map((ms) => {
            const active = viewMode === "month" && ms.month === data.view_month;
            return (
              <button
                key={ms.month}
                onClick={() => {
                  setViewMode("month");
                  setSelectedDate(null);
                  loadCalendar(data.view_year, ms.month);
                }}
                className={`rounded-lg border px-2 py-1.5 text-left transition cursor-pointer ${
                  active
                    ? "border-[#ffd700] bg-[#2a2310] text-[#ffd700]"
                    : ms.is_current_month
                      ? "border-[#38b6ff] bg-[#132c42] text-white"
                      : "border-[#243b54] bg-[#0e1a26] text-[#9cb5cc] hover:border-[#38b6ff]"
                }`}
              >
                <div className="flex items-center justify-between text-[11px] uppercase">
                  <span>{ms.short}</span>
                  <span className="font-num text-[10px] opacity-80">{ms.event_count}</span>
                </div>
                <div className="flex items-center gap-1 mt-1 h-2">
                  {(ms.has_bcx || ms.has_lan) && <span className="w-2 h-2 rounded-full bg-[#ffd700]" title="Major LAN / BCX" />}
                  {ms.has_seasonal && <span className="w-2 h-2 rounded-full bg-[#38b6ff]" title="Seasonal Oficial" />}
                  {ms.has_special && <span className="w-2 h-2 rounded-full bg-[#10b981]" title="Eternal Sports Especial" />}
                  {ms.has_org_cup && <span className="w-2 h-2 rounded-full bg-[#f97316]" title="ORG Invitational" />}
                </div>
              </button>
            );
          })}
        </div>
      </div>

      {/* VIEW 1: MONTHLY INTERACTIVE CALENDAR GRID + DAY INSPECTOR */}
      {viewMode === "month" ? (
        <div className="grid grid-cols-1 xl:grid-cols-12 gap-5 items-start">
          {/* Left 8 cols: Authentic 7-Column Calendar Grid */}
          <div className="xl:col-span-8 brawl-panel p-3.5">
            <div className="grid grid-cols-7 gap-1.5 mb-1.5">
              {WEEKDAY_HEADERS.map((wd, i) => (
                <div
                  key={wd}
                  className={`text-center text-[11px] uppercase py-1.5 rounded bg-[#0d1925] border border-[#223950] ${
                    i === 0 || i === 6 ? "text-[#ffd700]" : "text-[#7ae4e7]"
                  }`}
                >
                  {wd}
                </div>
              ))}
            </div>

            <div className="grid grid-cols-7 gap-1.5">
              {data.days.map((cell) => {
                const isSelected = selectedDay?.date === cell.date;
                const hasEvents = cell.events.length > 0;
                const hasMajor = cell.events.some((e) => e.tier === "bcx" || e.tier === "lan" || e.tier === "seasonal");

                return (
                  <button
                    key={cell.date}
                    type="button"
                    onClick={() => setSelectedDate(cell.date)}
                    className={`min-h-[96px] sm:min-h-[108px] rounded-lg border-2 p-1.5 text-left flex flex-col justify-between transition cursor-pointer ${
                      cell.is_today
                        ? "border-[#ffd700] bg-gradient-to-b from-[#2e2610] to-[#172636] shadow-lg"
                        : isSelected
                          ? "border-[#38b6ff] bg-[#162f46]"
                          : !cell.in_month
                            ? "border-[#162433] bg-[#0a131c]/60 opacity-45 hover:opacity-75"
                            : cell.is_past
                              ? "border-[#1d3145] bg-[#0d1823] opacity-75 hover:opacity-100"
                              : hasMajor
                                ? "border-[#3a6387] bg-[#122436] hover:border-[#ffd700]"
                                : "border-[#223950] bg-[#0f1d2b] hover:border-[#38b6ff]"
                    }`}
                  >
                    {/* Top row: Day number + Today / Monday / Bootcamp markers */}
                    <div className="flex items-center justify-between gap-1 w-full">
                      <span
                        className={`text-xs font-num px-1.5 py-0.5 rounded ${
                          cell.is_today
                            ? "bg-[#ffd700] text-[#0c1622] font-bold"
                            : cell.in_month
                              ? "text-white"
                              : "text-[#6c869e]"
                        }`}
                      >
                        {cell.day}
                      </span>

                      <div className="flex items-center gap-1">
                        {cell.in_bootcamp && cell.in_month && (
                          <span title={`Bootcamp em ${cell.bootcamp_region}`}>
                            <Plane className="w-3 h-3 text-[#7ae4e7]" />
                          </span>
                        )}
                        {cell.is_monday_settlement && cell.in_month && (
                          <span title="Segunda: Fechamento Semanal (Salários, ORG & Mercado)">
                            <Coins className="w-3 h-3 text-[#ffd700]/80" />
                          </span>
                        )}
                      </div>
                    </div>

                    {/* Event Chips */}
                    <div className="space-y-1 mt-1 w-full">
                      {hasEvents ? (
                        cell.events.map((ev) => {
                          const chipStyle = TIER_CHIP_STYLES[ev.tier] || TIER_CHIP_STYLES.community;
                          return (
                            <div
                              key={ev.event_key}
                              className={`rounded border px-1.5 py-0.5 text-[10px] leading-tight truncate flex items-center justify-between gap-1 ${chipStyle}`}
                              title={`${ev.name} (${ev.modes?.join("/")})`}
                            >
                              <span className="truncate">{ev.base_name || ev.name}</span>
                              {ev.status === "completed" && <CheckCircle2 className="w-2.5 h-2.5 shrink-0 text-[#4ade80]" />}
                              {ev.status === "invite_pending" && <span className="w-2 h-2 rounded-full bg-[#ffd700] animate-pulse shrink-0" />}
                              {ev.status === "in_progress" && <span className="w-2 h-2 rounded-full bg-[#38b6ff] animate-pulse shrink-0" />}
                              {ev.status === "declined" && <XCircle className="w-2.5 h-2.5 shrink-0 text-[#ff8787]" />}
                            </div>
                          );
                        })
                      ) : cell.is_today ? (
                        <div className="text-[9px] uppercase text-[#ffd700] font-num px-1">HOJE</div>
                      ) : null}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right 4 cols: Interactive Day Inspector + Upcoming Events */}
          <div className="xl:col-span-4 space-y-4">
            {selectedDay && (
              <div className="brawl-panel p-4 space-y-4 border-[#325778]">
                <div className="flex items-start justify-between gap-2 border-b border-[#243d54] pb-3">
                  <div>
                    <div className="text-[10px] uppercase text-[#7ae4e7]">Dia Selecionado</div>
                    <h2 className="text-base text-white uppercase brawl-shadow-sm leading-snug">
                      {selectedDay.date_long}
                    </h2>
                  </div>
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] font-num uppercase shrink-0 ${
                      selectedDay.is_today
                        ? "bg-[#ffd700] text-[#0c1622] font-bold"
                        : selectedDay.is_past
                          ? "bg-[#1a2a3a] text-[#8ba5bf]"
                          : "bg-[#12324a] text-[#7ae4e7] border border-[#38b6ff]"
                    }`}
                  >
                    {selectedDay.is_today
                      ? "HOJE"
                      : formatDaysDelta(
                          Math.round(
                            (new Date(`${selectedDay.date}T12:00:00`).getTime() -
                              new Date(`${data.current_date}T12:00:00`).getTime()) /
                              86400000
                          )
                        )}
                  </span>
                </div>

                {/* Day Markers (Monday Settlement / Bootcamp) */}
                {(selectedDay.is_monday_settlement || selectedDay.in_bootcamp) && (
                  <div className="space-y-1.5 text-[11px]">
                    {selectedDay.is_monday_settlement && (
                      <div className="rounded-lg bg-[#241f0e] border border-[#8c6d1b] px-3 py-2 text-[#f2df9f] flex items-center gap-2">
                        <Coins className="w-4 h-4 text-[#ffd700] shrink-0" />
                        <span>
                          <strong>Segunda-feira de Fechamento:</strong> pagamento de salários, patrocinadores, caixa semanal da ORG e rodada completa do mercado!
                        </span>
                      </div>
                    )}
                    {selectedDay.in_bootcamp && (
                      <div className="rounded-lg bg-[#112d40] border border-[#38b6ff] px-3 py-2 text-[#bae6fd] flex items-center gap-2">
                        <Plane className="w-4 h-4 text-[#7ae4e7] shrink-0" />
                        <span>
                          <strong>Bootcamp Ativo ({selectedDay.bootcamp_region}):</strong> você disputa os camps regionais de {selectedDay.bootcamp_region} com +20% de treino!
                        </span>
                      </div>
                    )}
                  </div>
                )}

                {/* Events on Selected Day */}
                {selectedDay.events.length > 0 ? (
                  <div className="space-y-3">
                    {selectedDay.events.map((ev) => {
                      const stMeta = STATUS_META[ev.status] || STATUS_META.scheduled;
                      const totalPrize = (ev.prize_1v1 || 0) + (ev.prize_2v2 || 0);
                      return (
                        <div
                          key={ev.event_key}
                          className="rounded-xl border-2 border-[#315575] bg-[#0e1b28] overflow-hidden shadow-lg"
                        >
                          {ev.banner_image && (
                            <div className="relative h-32 w-full overflow-hidden border-b border-[#294863]">
                              <img
                                src={ev.banner_image}
                                alt={ev.name}
                                className="w-full h-full object-cover"
                              />
                              <div className="absolute inset-0 bg-gradient-to-t from-[#0b1622] via-[#0b1622]/30 to-transparent" />
                              <div className="absolute top-2 left-2 flex items-center gap-1.5">
                                <TierBadge tier={ev.tier} />
                                <span className={`rounded border px-2 py-0.5 text-[10px] uppercase ${stMeta.cls}`}>
                                  {stMeta.label}
                                </span>
                              </div>
                              <div className="absolute bottom-2 left-3 right-3">
                                <div className="text-sm text-white uppercase brawl-shadow leading-tight">
                                  {ev.name}
                                </div>
                              </div>
                            </div>
                          )}

                          <div className="p-3.5 space-y-2.5 text-xs">
                            {ev.description && (
                              <p className="text-[11px] text-[#b4cce0] leading-relaxed">{ev.description}</p>
                            )}

                            <div className="grid grid-cols-2 gap-2 font-num text-[11px]">
                              <div className="rounded bg-[#142536] border border-[#26425c] px-2.5 py-1.5">
                                <div className="text-[9px] uppercase text-[#7ae4e7]">Modos &amp; Chave</div>
                                <div className="text-white">
                                  {(ev.modes || []).map((m) => m.toUpperCase()).join(" + ")} •{" "}
                                  {ev.size_1v1 ? `${ev.size_1v1}p` : `${ev.players_2v2}p`}
                                </div>
                              </div>
                              <div className="rounded bg-[#142536] border border-[#26425c] px-2.5 py-1.5">
                                <div className="text-[9px] uppercase text-[#7ae4e7]">Premiação Total</div>
                                <div className="text-[#ffd700]">USD {totalPrize.toLocaleString()}</div>
                              </div>
                              <div className="rounded bg-[#142536] border border-[#26425c] px-2.5 py-1.5">
                                <div className="text-[9px] uppercase text-[#7ae4e7]">Formato &amp; Região</div>
                                <div className="text-white flex items-center gap-1">
                                  <Globe2 className="w-3 h-3 text-[#7ae4e7]" />
                                  {ev.region || data.active_region} • {ev.format === "double_elimination" ? "DE" : "SE"}
                                </div>
                              </div>
                              <div className="rounded bg-[#142536] border border-[#26425c] px-2.5 py-1.5">
                                <div className="text-[9px] uppercase text-[#7ae4e7]">Circuit / PR</div>
                                <div className="text-[#7ae4e7]">+{ev.points} pts</div>
                              </div>
                            </div>

                            {ev.variant && ev.variant !== "standard" && (
                              <div className="rounded bg-[#123327] border border-[#1f7553] px-2.5 py-1.5 text-[11px] text-[#7bf0be] flex items-center gap-1.5">
                                <Sparkles className="w-3.5 h-3.5 shrink-0" />
                                <span>{VARIANT_LABELS[ev.variant] || ev.variant}</span>
                              </div>
                            )}

                            {/* Live Tournament Results / Actions */}
                            {ev.winner_name && (
                              <div className="rounded bg-[#26200d] border border-[#b0861c] px-2.5 py-1.5 text-[11px] text-[#ffd700] flex items-center justify-between">
                                <span className="inline-flex items-center gap-1">
                                  <Trophy className="w-3.5 h-3.5" /> Campeão: <strong>{ev.winner_name}</strong>
                                </span>
                                {ev.user_placement && (
                                  <span className="font-num text-white">Você: {ev.user_placement}º</span>
                                )}
                              </div>
                            )}

                            <div className="flex flex-wrap gap-2 pt-1">
                              {ev.status === "invite_pending" && (
                                <button
                                  onClick={() => onNavigate("inbox")}
                                  className="brawl-btn-gold flex-1 py-2 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer"
                                >
                                  <Mail className="w-3.5 h-3.5" /> Responder Convite
                                </button>
                              )}
                              {ev.active_series_id && (
                                <button
                                  onClick={() => onOpenMatchday(ev.active_series_id!)}
                                  className="brawl-btn-gold flex-1 py-2 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer"
                                >
                                  <Gamepad2 className="w-3.5 h-3.5" /> Jogar Matchday
                                </button>
                              )}
                              {ev.tournament_id && (
                                <button
                                  onClick={() => onNavigate("tournaments")}
                                  className="brawl-btn-blue flex-1 py-2 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer"
                                >
                                  <GitBranch className="w-3.5 h-3.5" /> Abrir Chave
                                </button>
                              )}
                            </div>
                          </div>
                        </div>
                      );
                    })}
                  </div>
                ) : (
                  <div className="rounded-xl border border-dashed border-[#2b4966] bg-[#0c1824] p-5 text-center space-y-2">
                    <CalendarDays className="w-8 h-8 text-[#5c7c99] mx-auto" />
                    <div className="text-xs text-white uppercase">Dia Livre de Treino &amp; Ranked</div>
                    <p className="text-[11px] text-[#8fa9c2]">
                      Sem campeonatos agendados nesta data. Aproveite para fazer sua rotina diária no Painel, subir na Ranked 1v1/2v2 ou treinar sua Comp!
                    </p>
                  </div>
                )}

                {/* Simulate straight to selected future date */}
                {!selectedDay.is_past && !selectedDay.is_today && data.pending_invites_count === 0 && (
                  <button
                    disabled={busy}
                    onClick={() => handleAdvance({ target_date: selectedDay.date })}
                    className="brawl-btn-blue w-full py-2.5 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-45"
                  >
                    <FastForward className="w-4 h-4" /> Simular até {selectedDay.date_short}
                  </button>
                )}
              </div>
            )}

            {/* Next Upcoming Events Quick List */}
            <Panel title="Próximos Torneios" subtitle="Clique para ir à data no calendário">
              <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                {data.upcoming_events.map((ev) => (
                  <button
                    key={`${ev.date}-${ev.event_key}`}
                    onClick={() => ev.date && handleJumpToDate(ev.date)}
                    className="w-full flex items-center gap-2.5 rounded-lg border border-[#243b54] hover:border-[#ffd700] bg-[#0e1b28] p-2 text-left transition cursor-pointer"
                  >
                    {ev.banner_image && (
                      <img
                        src={ev.banner_image}
                        alt={ev.name}
                        className="w-12 h-9 rounded object-cover shrink-0 border border-[#304f6e]"
                      />
                    )}
                    <div className="min-w-0 flex-1">
                      <div className="text-xs text-white truncate">{ev.name}</div>
                      <div className="text-[10px] font-num text-[#7ae4e7]">
                        {ev.date_compact} • <span className="text-[#ffd700]">{formatDaysDelta(ev.days_until ?? 0)}</span>
                      </div>
                    </div>
                    <TierBadge tier={ev.tier} />
                  </button>
                ))}
              </div>
            </Panel>
          </div>
        </div>
      ) : (
        /* VIEW 2: 12-MONTH ANNUAL ROADMAP (YEAR IN A GLANCE) */
        <div className="space-y-5">
          <div className="brawl-panel p-4 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div>
                <h2 className="text-lg text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
                  <Trophy className="w-5 h-5" /> Roadmap Anual Oficial — Temporada {data.view_year} ({data.active_region})
                </h2>
                <p className="text-xs text-[#9cb5cc]">
                  Todos os 4 Seasonals (Winter, Spring, Summer, Autumn), Midseason LAN, BCX Mundial, 4 Etapas Eternal Sports Especiais, ORG Invitationals e Circuito Comunitário.
                </p>
              </div>
              <button
                onClick={() => setShowRoadmapPoster((v) => !v)}
                className="brawl-btn-slate px-3 py-1.5 text-xs uppercase cursor-pointer"
              >
                {showRoadmapPoster ? "Ocultar Poster Oficial '26" : "Ver Poster Oficial '26"}
              </button>
            </div>

            {showRoadmapPoster && (
              <div className="rounded-xl overflow-hidden border-2 border-[#35637d] bg-[#0a1520]">
                <img
                  src={data.roadmap_banner}
                  alt="Brawlhalla Esports 2026 Year in a Glance"
                  className="w-full max-h-[420px] object-contain mx-auto"
                />
              </div>
            )}
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {roadmapByMonth.map((m) => (
              <div
                key={m.month}
                className={`rounded-xl border-2 p-4 space-y-3 ${
                  m.is_current_month
                    ? "border-[#ffd700] bg-gradient-to-b from-[#232010] to-[#101e2b]"
                    : "border-[#274059] bg-[#101e2b]"
                }`}
              >
                <div className="flex items-center justify-between border-b border-[#243d54] pb-2">
                  <div className="text-base text-white uppercase brawl-shadow-sm flex items-center gap-2">
                    <span>{m.name}</span>
                    {m.is_current_month && (
                      <span className="rounded bg-[#ffd700] text-[#0c1622] px-1.5 py-0.5 text-[9px] font-bold">
                        ATUAL
                      </span>
                    )}
                  </div>
                  <span className="text-[11px] font-num text-[#7ae4e7]">{m.events.length} eventos</span>
                </div>

                <div className="space-y-2">
                  {m.events.map((ev) => {
                    const stMeta = STATUS_META[ev.status] || STATUS_META.scheduled;
                    return (
                      <button
                        key={ev.event_key}
                        onClick={() => handleJumpToDate(ev.date)}
                        className="w-full rounded-lg border border-[#253f59] hover:border-[#38b6ff] bg-[#0d1925] p-2 flex items-center gap-2.5 text-left transition cursor-pointer"
                      >
                        {ev.banner_image && (
                          <img
                            src={ev.banner_image}
                            alt={ev.name}
                            className="w-14 h-10 rounded object-cover shrink-0 border border-[#315070]"
                          />
                        )}
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center gap-1.5">
                            <span className="text-[10px] font-num text-[#ffd700] shrink-0">
                              {String(ev.day).padStart(2, "0")}/{String(ev.month).padStart(2, "0")}
                            </span>
                            <span className="text-xs text-white truncate">{ev.name}</span>
                          </div>
                          <div className="flex items-center gap-1.5 mt-0.5 text-[10px] text-[#8fa9c2] font-num">
                            <Users className="w-3 h-3 text-[#7ae4e7]" />
                            <span>{(ev.modes || []).join("/")}</span>
                            <span>•</span>
                            <span className={`rounded border px-1 py-0 text-[9px] ${stMeta.cls}`}>{stMeta.label}</span>
                          </div>
                        </div>
                        <TierBadge tier={ev.tier} />
                      </button>
                    );
                  })}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
