import React, { useEffect, useState } from "react";
import {
  Briefcase,
  Building2,
  CalendarDays,
  GitBranch,
  Inbox,
  LayoutDashboard,
  LogOut,
  Swords,
  Trophy,
  Tv,
  Users,
  UsersRound,
} from "lucide-react";
import { api } from "./api/client";
import { PressConferenceModal } from "./components/PressConferenceModal";
import { LegendAvatar } from "./components/UiKit";
import { CalendarPage } from "./pages/CalendarPage";
import { CareerHubPage } from "./pages/CareerHubPage";
import { CareerSelectPage } from "./pages/CareerSelectPage";
import { ContentPage } from "./pages/ContentPage";
import { DashboardPage } from "./pages/DashboardPage";
import { DuoHubPage } from "./pages/DuoHubPage";
import { InboxPage } from "./pages/InboxPage";
import { MatchdayPage } from "./pages/MatchdayPage";
import { OrgHubPage } from "./pages/OrgHubPage";
import { PlayerProfilePage } from "./pages/PlayerProfilePage";
import { RankedPage } from "./pages/RankedPage";
import { RankingsPage } from "./pages/RankingsPage";
import { TournamentsPage } from "./pages/TournamentsPage";
import { TrioHubPage } from "./pages/TrioHubPage";
import type { CareerSummary, DashboardData, MetaData } from "./types";

type TabKey =
  | "dashboard"
  | "calendar"
  | "ranked"
  | "tournaments"
  | "rankings"
  | "duo"
  | "trio"
  | "org"
  | "content"
  | "hub"
  | "inbox"
  | "matchday"
  | "profile";

class PageErrorBoundary extends React.Component<
  { children: React.ReactNode; resetKey: string; onReset: () => void },
  { error: Error | null }
> {
  constructor(props: { children: React.ReactNode; resetKey: string; onReset: () => void }) {
    super(props);
    this.state = { error: null };
  }
  static getDerivedStateFromError(error: Error) {
    return { error };
  }
  componentDidUpdate(prevProps: { resetKey: string }) {
    if (prevProps.resetKey !== this.props.resetKey && this.state.error) {
      this.setState({ error: null });
    }
  }
  render() {
    if (this.state.error) {
      return (
        <div className="brawl-panel p-6 max-w-xl mx-auto my-8 space-y-3 border-[#e5484d]">
          <h2 className="text-lg text-[#ffd700] uppercase">Erro ao renderizar tela</h2>
          <p className="text-xs text-[#ffd4d6] font-mono break-all">{this.state.error.message}</p>
          <p className="text-xs text-[#9cb5cc]">
            Dica: se você acabou de atualizar o projeto, reinicie pelo <code>start.bat</code> para carregar o backend novo.
          </p>
          <button
            onClick={() => {
              this.setState({ error: null });
              this.props.onReset();
            }}
            className="brawl-btn-gold px-4 py-2 text-xs uppercase cursor-pointer"
          >
            Voltar ao Painel
          </button>
        </div>
      );
    }
    return this.props.children;
  }
}

export default function App() {
  const [meta, setMeta] = useState<MetaData | null>(null);
  const [careers, setCareers] = useState<CareerSummary[]>([]);
  const [activeCareerId, setActiveCareerId] = useState<number | null>(null);
  const [dashboard, setDashboard] = useState<DashboardData | null>(null);
  const [tab, setTab] = useState<TabKey>("dashboard");
  const [matchdaySeriesId, setMatchdaySeriesId] = useState<number | null>(null);
  const [profilePlayerId, setProfilePlayerId] = useState<number | null>(null);
  const [profileInitialSubTab, setProfileInitialSubTab] = useState<"overview" | "picks" | "skins">("overview");
  const [profileReturnTab, setProfileReturnTab] = useState<TabKey>("dashboard");
  const [spamLocked, setSpamLocked] = useState(false);
  const [toast, setToast] = useState<{ msg: string; kind: "ok" | "err" } | null>(null);

  function safeSetTab(next: TabKey) {
    if (spamLocked) {
      notify("Aguarde a simulação do Spammar Ranked terminar antes de trocar de aba!", "err");
      return;
    }
    setTab(next);
  }

  function openProfile(pid: number, subTab: "overview" | "picks" | "skins" = "overview") {
    if (spamLocked) {
      notify("Aguarde a simulação do Spammar Ranked terminar antes de abrir perfis!", "err");
      return;
    }
    if (tab !== "profile") {
      setProfileReturnTab(tab);
    }
    setProfileInitialSubTab(subTab);
    setProfilePlayerId(pid);
    setTab("profile");
  }

  function notify(msg: string, kind: "ok" | "err" = "ok") {
    setToast({ msg, kind });
    setTimeout(() => {
      setToast((curr) => (curr?.msg === msg ? null : curr));
    }, 4500);
  }

  async function loadBoot() {
    try {
      const [m, list] = await Promise.all([api.getMeta(), api.listCareers()]);
      setMeta(m);
      setCareers(list);
    } catch (err: any) {
      notify(err.message || "Falha ao conectar com o servidor", "err");
    }
  }

  async function loadDashboard(cid: number) {
    try {
      const d = await api.getDashboard(cid);
      setDashboard(d);
    } catch (err: any) {
      notify(err.message, "err");
    }
  }

  useEffect(() => {
    loadBoot();
  }, []);

  useEffect(() => {
    if (activeCareerId !== null) {
      loadDashboard(activeCareerId);
    }
  }, [activeCareerId]);

  useEffect(() => {
    if (activeCareerId === null) {
      api.updateDiscordPresence({ career_id: null, tab: "menu", series_id: null });
      return;
    }
    api.updateDiscordPresence({
      career_id: activeCareerId,
      tab,
      series_id: tab === "matchday" ? matchdaySeriesId : null,
    });
  }, [
    activeCareerId,
    tab,
    matchdaySeriesId,
    dashboard?.user?.elo_1v1,
    dashboard?.user?.overall,
    dashboard?.user?.main_legend,
    dashboard?.user?.main_legend_level,
    dashboard?.user?.tagged_name,
    dashboard?.user?.org_name,
    dashboard?.career?.date_compact,
    dashboard?.career?.bootcamp_region,
  ]);

  if (!meta) {
    return (
      <div className="min-h-screen flex items-center justify-center text-[#7ae4e7]">
        Carregando Pro Brawlhalla Career...
      </div>
    );
  }

  const toastEl = toast && (
    <div
      className={`fixed bottom-5 right-5 z-50 max-w-md rounded-lg border-2 px-4 py-3 text-sm shadow-2xl ${
        toast.kind === "err"
          ? "border-[#e5484d] bg-[#2e1418] text-[#ffd4d6]"
          : "border-[#38b6ff] bg-[#102436] text-[#e6f7ff]"
      }`}
    >
      {toast.msg}
    </div>
  );

  if (activeCareerId === null || !dashboard) {
    return (
      <>
        <CareerSelectPage
          careers={careers}
          meta={meta}
          onSelectCareer={(id) => {
            setActiveCareerId(id);
            setTab("dashboard");
          }}
          onRefresh={loadBoot}
          onNotify={notify}
        />
        {toastEl}
      </>
    );
  }

  const rankedActiveCount = dashboard.active_series.filter((s) => s.tournament_id === null).length;
  const campActiveCount = dashboard.active_series.filter((s) => s.tournament_id !== null).length;
  const pendingInvitesCount = dashboard.pending_camp_invites?.length || 0;
  const inboxBadge = Math.max(dashboard.unread_inbox || 0, pendingInvitesCount) || undefined;
  const duoInteractionBadge =
    (dashboard.duo_interactions?.active || []).filter((i: any) => i.status === "pending" || i.status === "active")
      .length || undefined;

  const navItems: Array<{ key: TabKey; label: string; icon: any; badge?: number }> = [
    { key: "dashboard", label: "Painel", icon: LayoutDashboard },
    { key: "calendar", label: "Calendário", icon: CalendarDays },
    { key: "ranked", label: "Ranked", icon: Swords, badge: rankedActiveCount || undefined },
    { key: "tournaments", label: "Camps", icon: GitBranch, badge: campActiveCount || undefined },
    { key: "rankings", label: "Ranking", icon: Trophy },
    { key: "duo", label: "Duo 2v2", icon: Users, badge: duoInteractionBadge },
    { key: "trio", label: "Trio 3v3", icon: UsersRound },
    { key: "org", label: "ORG", icon: Building2 },
    { key: "content", label: "Conteúdo", icon: Tv },
    { key: "hub", label: "Loja", icon: Briefcase },
    { key: "inbox", label: "E-mails", icon: Inbox, badge: inboxBadge },
  ];

  return (
    <div className="min-h-screen flex flex-col">
      {/* Authentic Pro Brawlhalla Navbar (fits all 11 tabs cleanly without horizontal clipping!) */}
      <header className="sticky top-0 z-30 border-b-2 border-[#274059] bg-[#121e2b]">
        <div className="max-w-[1440px] mx-auto px-2 h-14 flex items-center justify-between gap-1.5">
          <nav className="flex items-center h-full gap-0.5 overflow-x-auto no-scrollbar">
            {navItems.map((item) => {
              const Icon = item.icon;
              const active = tab === item.key;
              return (
                <button
                  key={item.key}
                  disabled={spamLocked && item.key !== "ranked"}
                  onClick={() => safeSetTab(item.key)}
                  title={spamLocked && item.key !== "ranked" ? "Aguarde a simulação Ranked terminar" : item.label}
                  className={`relative shrink-0 h-full inline-flex items-center gap-1 px-1.5 xl:px-2 text-[10.5px] uppercase tracking-tight border-b-4 transition ${
                    spamLocked && item.key !== "ranked"
                      ? "opacity-40 cursor-not-allowed border-transparent text-[#6f8ba6]"
                      : active
                        ? "border-[#ffd700] text-[#ffd700] bg-[#1a2d40] cursor-pointer"
                        : "border-transparent text-[#7ae4e7] hover:text-white hover:bg-[#182838] cursor-pointer"
                  }`}
                >
                  <Icon className="w-3.5 h-3.5 shrink-0" />
                  <span className="hidden lg:inline whitespace-nowrap">{item.label}</span>
                  {item.badge ? (
                    <span className="ml-0.5 rounded-full bg-[#ffd700] text-[#111c29] px-1 text-[9.5px] font-bold">
                      {item.badge}
                    </span>
                  ) : null}
                </button>
              );
            })}
          </nav>

          {/* Right: Player Profile Strip with Official Legend Avatar + Daily Date + Saves */}
          <div className="flex items-center gap-1.5 shrink-0">
            <button
              onClick={() => openProfile(dashboard.user.id)}
              title="Abrir Meu Perfil de Jogador"
              className={`flex items-center gap-1.5 rounded-lg px-2 py-1 transition cursor-pointer border ${
                tab === "profile" && profilePlayerId === dashboard.user.id
                  ? "bg-[#223952] border-[#ffd700] shadow-[0_0_12px_rgba(255,215,0,0.3)]"
                  : "bg-[#18293a] border-[#2c4863] hover:border-[#ffd700]"
              }`}
            >
              <LegendAvatar src={dashboard.user.legend_portrait} name={dashboard.user.main_legend} size="xs" borderColor="#ffd700" />
              <div className="hidden sm:block text-left leading-tight">
                <div className="text-[11px] text-white truncate max-w-[110px] flex items-center gap-1">
                  <span className="truncate">{dashboard.user.tagged_name || dashboard.user.name}</span>
                </div>
                <div className="text-[10px] text-[#ffd700] font-num whitespace-nowrap">
                  {dashboard.career.date_short || `T${dashboard.career.season} S${dashboard.career.week}`} • USD {Math.round(dashboard.career.cash).toLocaleString()}
                </div>
              </div>
            </button>

            <button
              disabled={spamLocked}
              onClick={() => {
                if (spamLocked) return;
                setActiveCareerId(null);
                setDashboard(null);
                loadBoot();
              }}
              title={spamLocked ? "Aguarde a simulação Ranked terminar" : "Trocar de Save"}
              className="brawl-btn-slate inline-flex items-center gap-1 px-2 py-1.5 text-[11px] uppercase cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <LogOut className="w-3.5 h-3.5" />
              <span className="hidden xl:inline">Saves</span>
            </button>
          </div>
        </div>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">
        <PageErrorBoundary resetKey={`${tab}-${activeCareerId}-${matchdaySeriesId}-${profilePlayerId}`} onReset={() => setTab("dashboard")}>
        {tab === "dashboard" && (
          <DashboardPage
            data={dashboard}
            onReload={() => loadDashboard(activeCareerId)}
            onOpenMatchday={(sid) => {
              setMatchdaySeriesId(sid);
              setTab("matchday");
            }}
            onOpenProfile={openProfile}
            onNavigate={(t) => setTab(t as TabKey)}
            onNotify={notify}
          />
        )}

        {tab === "profile" && profilePlayerId !== null && (
          <PlayerProfilePage
            careerId={activeCareerId}
            playerId={profilePlayerId}
            meta={meta}
            initialSubTab={profileInitialSubTab}
            onBack={() => setTab(profileReturnTab === "profile" ? "dashboard" : profileReturnTab)}
            onOpenPlayerProfile={openProfile}
            onOpenMatchday={(sid) => {
              setMatchdaySeriesId(sid);
              setTab("matchday");
            }}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNotify={notify}
          />
        )}

        {tab === "calendar" && (
          <CalendarPage
            careerId={activeCareerId}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onOpenMatchday={(sid) => {
              setMatchdaySeriesId(sid);
              setTab("matchday");
            }}
            onNavigate={(t) => setTab(t as TabKey)}
            onNotify={notify}
          />
        )}

        {tab === "ranked" && (
          <RankedPage
            careerId={activeCareerId}
            onOpenMatchday={(sid) => {
              setMatchdaySeriesId(sid);
              setTab("matchday");
            }}
            onOpenProfile={openProfile}
            onNavigate={(t) => safeSetTab(t as TabKey)}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNotify={notify}
            onSpamLockChange={setSpamLocked}
          />
        )}

        {tab === "matchday" && matchdaySeriesId !== null && (
          <MatchdayPage
            careerId={activeCareerId}
            seriesId={matchdaySeriesId}
            meta={meta}
            onBack={() => setTab("dashboard")}
            onOpenSeries={(sid) => {
              setMatchdaySeriesId(sid);
              setTab("matchday");
            }}
            onOpenProfile={openProfile}
            onNotify={notify}
            onSeriesUpdated={() => loadDashboard(activeCareerId)}
          />
        )}

        {tab === "tournaments" && (
          <TournamentsPage
            careerId={activeCareerId}
            onOpenMatchday={(sid) => {
              setMatchdaySeriesId(sid);
              setTab("matchday");
            }}
            onOpenProfile={openProfile}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNotify={notify}
          />
        )}

        {tab === "rankings" && (
          <RankingsPage
            careerId={activeCareerId}
            meta={meta}
            onOpenProfile={openProfile}
            onNotify={notify}
            onDatabaseUpdated={() => loadDashboard(activeCareerId)}
          />
        )}

        {tab === "duo" && (
          <DuoHubPage
            careerId={activeCareerId}
            meta={meta}
            onOpenProfile={openProfile}
            onNavigate={(t) => setTab(t as TabKey)}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNotify={notify}
          />
        )}

        {tab === "trio" && (
          <TrioHubPage
            careerId={activeCareerId}
            meta={meta}
            onOpenProfile={openProfile}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNotify={notify}
          />
        )}

        {tab === "org" && (
          <OrgHubPage
            careerId={activeCareerId}
            meta={meta}
            userName={dashboard.user.name}
            onOpenProfile={openProfile}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNotify={notify}
          />
        )}

        {tab === "content" && (
          <ContentPage
            careerId={activeCareerId}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNotify={notify}
          />
        )}

        {tab === "hub" && (
          <CareerHubPage
            careerId={activeCareerId}
            meta={meta}
            userMainLegend={dashboard.user.main_legend}
            userSecondaryLegend={dashboard.user.secondary_legend}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onNavigate={(t) => setTab(t as TabKey)}
            onOpenMyProfile={(sub) => openProfile(dashboard.user.id, sub)}
            onNotify={notify}
          />
        )}

        {tab === "inbox" && (
          <InboxPage
            careerId={activeCareerId}
            onReloadDashboard={() => loadDashboard(activeCareerId)}
            onOpenMatchday={(sid) => {
              setMatchdaySeriesId(sid);
              setTab("matchday");
            }}
            onNavigate={(t) => setTab(t as TabKey)}
            onNotify={notify}
          />
        )}
        </PageErrorBoundary>
      </main>

      {dashboard.pending_press_conference && (
        <PressConferenceModal
          careerId={activeCareerId}
          conference={dashboard.pending_press_conference}
          onCompleted={() => loadDashboard(activeCareerId)}
          onNotify={notify}
        />
      )}

      {toastEl}
    </div>
  );
}
