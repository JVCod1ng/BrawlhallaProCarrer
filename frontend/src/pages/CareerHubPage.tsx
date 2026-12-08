import React, { useEffect, useMemo, useState } from "react";
import {
  Award,
  Brain,
  Briefcase,
  Car,
  Check,
  Cpu,
  Crosshair,
  Crown,
  Flame,
  FolderOpen,
  Globe,
  HeartPulse,
  Home,
  Keyboard,
  Monitor,
  Plane,
  Settings,
  Shirt,
  ShoppingBag,
  Sparkles,
  Users,
  Wifi,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { SkinsStoreSection } from "../components/SkinsStoreSection";
import { Panel } from "../components/UiKit";
import type { MetaData } from "../types";

type HubTab = "upgrades" | "skins" | "contracts";
type CategoryFilter = "all" | "Setup" | "Performance" | "Elite" | "Estilo de Vida";

const CATEGORY_STYLE: Record<
  string,
  {
    border: string;
    bg: string;
    badge: string;
    iconBg: string;
    accent: string;
    label: string;
  }
> = {
  Setup: {
    border: "border-[#38bdf8]/65",
    bg: "from-[#0d2236] via-[#101c2b] to-[#0b1420]",
    badge: "bg-sky-500/15 border-sky-400/50 text-sky-300",
    iconBg: "bg-sky-500/15 border-sky-400/40 text-sky-300",
    accent: "#38bdf8",
    label: "Setup & Hardware",
  },
  Performance: {
    border: "border-[#34d399]/65",
    bg: "from-[#0d261f] via-[#101d27] to-[#0b1420]",
    badge: "bg-emerald-500/15 border-emerald-400/50 text-emerald-300",
    iconBg: "bg-emerald-500/15 border-emerald-400/40 text-emerald-300",
    accent: "#34d399",
    label: "Performance",
  },
  Elite: {
    border: "border-[#c084fc]/65",
    bg: "from-[#221436] via-[#14192b] to-[#0b1420]",
    badge: "bg-purple-500/15 border-purple-400/50 text-purple-300",
    iconBg: "bg-purple-500/15 border-purple-400/40 text-purple-300",
    accent: "#c084fc",
    label: "Elite Competitiva",
  },
  "Estilo de Vida": {
    border: "border-[#f5b935]/70",
    bg: "from-[#2b210d] via-[#1a1a26] to-[#0b1420]",
    badge: "bg-amber-500/15 border-amber-400/55 text-amber-300",
    iconBg: "bg-amber-500/15 border-amber-400/45 text-amber-300",
    accent: "#f5b935",
    label: "Estilo de Vida",
  },
};

const UPGRADE_META: Record<string, { icon: any; perks: string[] }> = {
  keyboard_rapid_trigger: {
    icon: Keyboard,
    perks: ["+15% Treino Mecânico", "+12% XP Lenda (Treino)"],
  },
  monitor_240hz: {
    icon: Monitor,
    perks: ["+2 Neutral", "+2 Edgeguard"],
  },
  fiber_routing_rig: {
    icon: Wifi,
    perks: ["+2 Punish", "+1 Neutral", "+12% XP Lenda (Jogos)"],
  },
  ergonomic_chair_setup: {
    icon: HeartPulse,
    perks: ["-2 Energia/Treino", "+2 Energia/Dia", "+6 Descanso"],
  },
  sports_psychologist: {
    icon: Brain,
    perks: ["+3 Mental", "+4 Fator LAN", "+3 Energia/Dia"],
  },
  duo_analyst_2v2: {
    icon: Users,
    perks: ["+2 Teamplay", "+35% Química 2v2"],
  },
  matchup_data_analyst: {
    icon: Crosshair,
    perks: ["+3 Edgeguard", "+2 Punish"],
  },
  lan_travel_concierge: {
    icon: Plane,
    perks: ["+8 Fator LAN", "+2 Mental", "+2 Neutral"],
  },
  pro_reflex_academy: {
    icon: Zap,
    perks: ["+3 Neut/Pun/Edge", "+1 Potencial (até 99)"],
  },
  custom_pro_jersey: {
    icon: Shirt,
    perks: ["+1.500 Fãs", "+5 Reputação", "+5 Moral"],
  },
  luxury_penthouse: {
    icon: Home,
    perks: ["+2 Todos Atributos", "+5 Energia/Dia", "+2.500 Fãs"],
  },
  supercar_collector: {
    icon: Car,
    perks: ["+12.000 Fãs", "+15 Reputação", "+6 Fator LAN"],
  },
};

function getCategoryStyle(category: string) {
  return (
    CATEGORY_STYLE[category] || {
      border: "border-[#3b5570]",
      bg: "from-[#152436] via-[#101c2b] to-[#0b1420]",
      badge: "bg-slate-500/15 border-slate-400/40 text-slate-300",
      iconBg: "bg-slate-500/15 border-slate-400/35 text-slate-300",
      accent: "#94a3b8",
      label: category || "Legado",
    }
  );
}

export function CareerHubPage({
  careerId,
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  meta: MetaData;
  userMainLegend: string;
  userSecondaryLegend: string;
  onReloadDashboard: () => Promise<void>;
  onNavigate?: (tab: string) => void;
  onOpenMyProfile?: (subTab: "overview" | "picks" | "skins") => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [hub, setHub] = useState<any>(null);
  const [hubTab, setHubTab] = useState<HubTab>("upgrades");
  const [catFilter, setCatFilter] = useState<CategoryFilter>("all");
  const [showReplayConfig, setShowReplayConfig] = useState(false);
  const [replaysDir, setReplaysDir] = useState("");
  const [bootRegion, setBootRegion] = useState("US-E");
  const [bootWeeks, setBootWeeks] = useState<3 | 5>(3);
  const [busyBoot, setBusyBoot] = useState(false);
  const [buyingId, setBuyingId] = useState<number | null>(null);

  async function load() {
    try {
      const data = await api.getCareerHub(careerId);
      setHub(data);
      setReplaysDir(data.career.replays_dir || "");
      if (data.bootcamp_options?.length > 0 && !data.bootcamp_options.some((o: any) => o.region === bootRegion)) {
        setBootRegion(data.bootcamp_options[0].region);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  useEffect(() => {
    load();
  }, [careerId]);

  async function handleBuy(upgradeId: number) {
    setBuyingId(upgradeId);
    try {
      const res = await api.buyUpgrade(careerId, upgradeId);
      onNotify(`Item adquirido: ${res.purchased}! Overall atual: ${res.new_overall}`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBuyingId(null);
    }
  }

  async function handleSaveSettings(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.updateSettings(careerId, {
        replays_dir: replaysDir,
      });
      onNotify("Pasta BrawlhallaReplays salva!");
      setShowReplayConfig(false);
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  async function handleBookBootcamp() {
    setBusyBoot(true);
    try {
      const res = await api.bookUserBootcamp(careerId, { target_region: bootRegion, weeks: bootWeeks });
      onNotify(
        `Bootcamp em ${res.bootcamp_region} confirmado (${res.weeks} semanas)! Você agora disputa os camps regionais de ${res.bootcamp_region}!`
      );
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyBoot(false);
    }
  }

  async function handleCancelBootcamp() {
    setBusyBoot(true);
    try {
      const res = await api.cancelUserBootcamp(careerId);
      onNotify(`Você retornou para sua região natal (${res.returned_to}).`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyBoot(false);
    }
  }

  const allUpgrades: any[] = hub?.upgrades || [];
  const filteredUpgrades = useMemo(() => {
    const order: Record<string, number> = { Setup: 0, Performance: 1, Elite: 2, "Estilo de Vida": 3 };
    const list = allUpgrades.filter((u) => {
      if (catFilter === "all") return true;
      return u.category === catFilter;
    });
    return [...list].sort((a, b) => {
      if (Boolean(a.purchased) !== Boolean(b.purchased)) return a.purchased ? 1 : -1;
      const oa = order[a.category] ?? 9;
      const ob = order[b.category] ?? 9;
      if (oa !== ob) return oa - ob;
      return Number(a.cost) - Number(b.cost);
    });
  }, [allUpgrades, catFilter]);

  if (!hub) return <div className="p-8 text-[#8ba5bf]">Carregando Pro Shop...</div>;

  const { career, active_contract, user_bootcamp, bootcamp_options, sponsors } = hub;
  const selectedBootOpt = (bootcamp_options || []).find((o: any) => o.region === bootRegion) || bootcamp_options?.[0];
  const selectedBootCost = selectedBootOpt ? (bootWeeks === 5 ? selectedBootOpt.cost_5w : selectedBootOpt.cost_3w) : 4500;
  const inBootcamp = Boolean(user_bootcamp?.region && user_bootcamp?.weeks_remaining > 0);
  const ownedCount = allUpgrades.filter((u) => u.purchased).length;
  const totalCount = allUpgrades.length;
  const completionPct = totalCount > 0 ? Math.round((ownedCount / totalCount) * 100) : 0;

  return (
    <div className="space-y-5">
      {/* Sleek Pro Shop Hero Strip */}
      <div className="rounded-2xl border-2 border-[#2a4966] bg-gradient-to-r from-[#0e1f33] via-[#121e33] to-[#1d1930] p-4 sm:p-5 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-bold text-[#ffd700] uppercase tracking-wide brawl-shadow-sm flex items-center gap-2.5">
              <ShoppingBag className="w-6 h-6 text-[#38bdf8]" /> Pro Shop &amp; Coleção
            </h1>
            <p className="text-xs text-[#9cb5cc] mt-0.5">
              Equipamentos pessoais, preparo de palco, estilo de vida, Skins/Metadevs e viagens de Bootcamp.
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <div className="rounded-xl bg-[#2c220c] border-2 border-[#e0a518] px-4 py-2 font-num text-sm font-bold text-[#ffd700] shadow">
              USD {Number(career.cash || 0).toLocaleString("en-US", { maximumFractionDigits: 0 })}
            </div>
            <button
              type="button"
              onClick={() => setShowReplayConfig((v) => !v)}
              title="Configurar pasta BrawlhallaReplays"
              className={`rounded-xl border-2 px-3 py-2 text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer transition ${
                showReplayConfig
                  ? "bg-[#1a3450] border-[#38bdf8] text-white"
                  : "bg-[#0e1b29] border-[#2a4561] text-[#8ba5bf] hover:text-white hover:border-[#38bdf8]"
              }`}
            >
              <FolderOpen className="w-3.5 h-3.5 text-[#7ae4e7]" /> Replays
            </button>
          </div>
        </div>

        {/* Navigation Sub-Tabs */}
        <div className="mt-4 pt-3 border-t border-[#223a54] flex flex-wrap items-center justify-between gap-3">
          <div className="inline-flex flex-wrap rounded-xl bg-[#0a1420] border border-[#243d57] p-1 gap-1">
            <button
              type="button"
              onClick={() => setHubTab("upgrades")}
              className={`rounded-lg px-3.5 py-2 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer transition ${
                hubTab === "upgrades"
                  ? "bg-gradient-to-r from-[#d97706] to-[#f59e0b] text-[#09121c] shadow"
                  : "text-[#9cb5cc] hover:text-white hover:bg-[#142436]"
              }`}
            >
              <ShoppingBag className="w-3.5 h-3.5" /> Loja Pessoal ({ownedCount}/{totalCount})
            </button>
            <button
              type="button"
              onClick={() => setHubTab("skins")}
              className={`rounded-lg px-3.5 py-2 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer transition ${
                hubTab === "skins"
                  ? "bg-gradient-to-r from-[#2563eb] to-[#7c3aed] text-white shadow"
                  : "text-[#9cb5cc] hover:text-white hover:bg-[#142436]"
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" /> Skins, Crossovers &amp; Metadevs
            </button>
            <button
              type="button"
              onClick={() => setHubTab("contracts")}
              className={`rounded-lg px-3.5 py-2 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer transition ${
                hubTab === "contracts"
                  ? "bg-gradient-to-r from-[#0284c7] to-[#06b6d4] text-[#06131f] shadow"
                  : "text-[#9cb5cc] hover:text-white hover:bg-[#142436]"
              }`}
            >
              <Globe className="w-3.5 h-3.5" /> Bootcamp &amp; Contratos
              {inBootcamp && (
                <span className="ml-1 rounded bg-[#072638] px-1.5 py-[1px] text-[9px] text-[#7ae4e7]">
                  {user_bootcamp.region}
                </span>
              )}
            </button>
          </div>

          {hubTab === "upgrades" && (
            <div className="flex items-center gap-2.5 text-xs">
              <span className="text-[#8ba5bf] uppercase text-[10px] font-bold">Progresso do Setup</span>
              <div className="w-28 h-2 rounded-full bg-[#09121c] border border-[#243d57] overflow-hidden">
                <div
                  className="h-full bg-gradient-to-r from-[#38bdf8] via-[#34d399] to-[#ffd700] transition-all"
                  style={{ width: `${completionPct}%` }}
                />
              </div>
              <span className="font-num text-[#ffd700] font-bold">{completionPct}%</span>
            </div>
          )}
        </div>

        {/* Collapsible Replay Folder Bar (only when toggled!) */}
        {showReplayConfig && (
          <form
            onSubmit={handleSaveSettings}
            className="mt-3 pt-3 border-t border-[#223a54] flex flex-wrap items-center gap-2.5"
          >
            <label className="text-[11px] uppercase text-[#7ae4e7] font-bold inline-flex items-center gap-1.5">
              <Settings className="w-3.5 h-3.5" /> Pasta BrawlhallaReplays:
            </label>
            <input
              type="text"
              value={replaysDir}
              onChange={(e) => setReplaysDir(e.target.value)}
              placeholder="C:\Users\...\BrawlhallaReplays"
              className="flex-1 min-w-[240px] rounded-lg border border-[#2a4561] bg-[#0a1420] px-3 py-1.5 text-xs text-white focus:border-[#38bdf8] focus:outline-none"
            />
            <button type="submit" className="brawl-btn-blue px-3.5 py-1.5 text-xs uppercase cursor-pointer">
              Salvar
            </button>
          </form>
        )}
      </div>

      {/* TAB 1: PERSONAL PRO SHOP UPGRADES */}
      {hubTab === "upgrades" && (
        <div className="space-y-4">
          {/* Category Filter Pills */}
          <div className="flex flex-wrap items-center gap-2">
            {(
              [
                ["all", "Todos os Itens", ShoppingBag],
                ["Setup", "Setup & Hardware", Cpu],
                ["Performance", "Performance", HeartPulse],
                ["Elite", "Elite Competitiva", Flame],
                ["Estilo de Vida", "Estilo de Vida", Crown],
              ] as const
            ).map(([key, label, IconComp]) => {
              const count =
                key === "all"
                  ? allUpgrades.length
                  : allUpgrades.filter((u) => u.category === key).length;
              const active = catFilter === key;
              return (
                <button
                  key={key}
                  type="button"
                  onClick={() => setCatFilter(key)}
                  className={`rounded-xl border px-3.5 py-2 text-xs font-bold inline-flex items-center gap-1.5 cursor-pointer transition ${
                    active
                      ? "bg-[#1a3350] border-[#ffd700] text-[#ffd700] shadow"
                      : "bg-[#0e1b29] border-[#263f59] text-[#9cb5cc] hover:text-white hover:border-[#38bdf8]"
                  }`}
                >
                  <IconComp className="w-3.5 h-3.5" />
                  <span>{label}</span>
                  <span className="font-num text-[10px] opacity-75">({count})</span>
                </button>
              );
            })}
            <span className="ml-auto text-[11px] text-[#7c97b0] hidden md:inline">
              Itens 100% pessoais — upgrades de ORG e Estúdio ficam nas abas ORG e Conteúdo.
            </span>
          </div>

          {/* Cards Grid */}
          <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
            {filteredUpgrades.map((u: any) => {
              const st = getCategoryStyle(u.category);
              const metaInfo = UPGRADE_META[u.code] || { icon: Award, perks: [] };
              const IconComp = metaInfo.icon;
              const canAfford = Number(career.cash || 0) >= Number(u.cost || 0);
              const isLegacy = !UPGRADE_META[u.code];

              return (
                <div
                  key={u.id}
                  className={`rounded-2xl border-2 bg-gradient-to-b ${st.bg} p-4 flex flex-col justify-between gap-3.5 shadow-lg transition hover:brightness-105 ${
                    u.purchased
                      ? "border-[#34d399]/80 shadow-[0_0_18px_rgba(52,211,153,0.12)]"
                      : st.border
                  }`}
                >
                  <div className="space-y-3">
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-3 min-w-0">
                        <div
                          className={`w-11 h-11 rounded-xl border flex items-center justify-center shrink-0 ${
                            u.purchased
                              ? "bg-emerald-500/20 border-emerald-400/60 text-emerald-300"
                              : st.iconBg
                          }`}
                        >
                          <IconComp className="w-5 h-5" />
                        </div>
                        <div className="min-w-0">
                          <div className="flex items-center gap-1.5 flex-wrap">
                            <span className={`rounded-md border px-1.5 py-[1px] text-[9px] font-bold uppercase ${st.badge}`}>
                              {isLegacy ? "Legado" : st.label}
                            </span>
                            {u.purchased ? (
                              <span className="rounded-md bg-emerald-500/20 border border-emerald-400/60 px-1.5 py-[1px] text-[9px] font-bold uppercase text-emerald-300 inline-flex items-center gap-0.5">
                                <Check className="w-2.5 h-2.5" /> Adquirido
                              </span>
                            ) : null}
                          </div>
                          <h3 className="text-sm font-bold text-white leading-snug mt-1">{u.name}</h3>
                        </div>
                      </div>
                    </div>

                    <p className="text-xs text-[#adc4d9] leading-relaxed">{u.description}</p>

                    {metaInfo.perks.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {metaInfo.perks.map((perk) => (
                          <span
                            key={perk}
                            className="rounded-lg bg-[#09131f]/90 border border-[#26415c] px-2 py-0.5 text-[10px] font-bold text-[#7ae4e7]"
                          >
                            {perk}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>

                  {u.purchased ? (
                    <div className="rounded-xl bg-[#0e2a20] border border-[#2d7a59] py-2 text-center text-[11px] font-bold uppercase text-[#6ee7b7] inline-flex items-center justify-center gap-1.5">
                      <Check className="w-3.5 h-3.5" /> Equipado na Carreira
                    </div>
                  ) : (
                    <button
                      type="button"
                      disabled={!canAfford || buyingId === u.id}
                      onClick={() => handleBuy(u.id)}
                      className="brawl-btn-gold w-full py-2 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-35 disabled:cursor-not-allowed"
                    >
                      <ShoppingBag className="w-3.5 h-3.5" />
                      {buyingId === u.id
                        ? "Comprando..."
                        : `Comprar — USD ${Number(u.cost).toLocaleString("en-US")}`}
                    </button>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* TAB 2: SKINS, CROSSOVERS & METADEVS */}
      {hubTab === "skins" && (
        <SkinsStoreSection
          careerId={careerId}
          onReloadDashboard={async () => {
            await load();
            await onReloadDashboard();
          }}
          onNotify={onNotify}
        />
      )}

      {/* TAB 3: INTERNATIONAL BOOTCAMP, CONTRACT & SPONSORS */}
      {hubTab === "contracts" && (
        <div className="space-y-6">
          <Panel
            title="Viagem & Bootcamp Internacional (Solo)"
            subtitle="Viaje para outro servidor para disputar Ranked, Campeonatos e jogar com parceiros daquela região (+20% Treino)!"
          >
            {inBootcamp ? (
              <div className="rounded-xl bg-[#13334c] border-2 border-[#38b6ff] p-4 flex flex-wrap items-center justify-between gap-4">
                <div className="flex items-center gap-3">
                  <Plane className="w-8 h-8 text-[#7ae4e7]" />
                  <div>
                    <div className="text-sm font-bold text-[#ffd700] uppercase">
                      Bootcamp Ativo: Servidor {user_bootcamp.region} ({user_bootcamp.weeks_remaining} semanas restantes)
                    </div>
                    <div className="text-xs text-[#d0e5f7] mt-0.5">
                      Seus próximos jogos Ranked, Duos e Campeonatos acontecem em <strong>{user_bootcamp.region}</strong> com +20% de bônus nos treinos!
                    </div>
                  </div>
                </div>
                <button
                  disabled={busyBoot}
                  onClick={handleCancelBootcamp}
                  className="brawl-btn-slate px-4 py-2 text-xs uppercase cursor-pointer"
                >
                  Voltar para {user_bootcamp.home_region}
                </button>
              </div>
            ) : (
              <div className="flex flex-wrap items-end gap-3">
                <div className="flex-1 min-w-48">
                  <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Servidor Destino</label>
                  <select
                    value={bootRegion}
                    onChange={(e) => setBootRegion(e.target.value)}
                    className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
                  >
                    {(bootcamp_options || []).map((opt: any) => (
                      <option key={opt.region} value={opt.region}>
                        {opt.region} (3 sem: USD {opt.cost_3w.toLocaleString()} • 5 sem: USD {opt.cost_5w.toLocaleString()})
                      </option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Duração</label>
                  <select
                    value={bootWeeks}
                    onChange={(e) => setBootWeeks(Number(e.target.value) as 3 | 5)}
                    className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs font-num text-white"
                  >
                    <option value={3}>3 Semanas</option>
                    <option value={5}>5 Semanas</option>
                  </select>
                </div>
                <button
                  disabled={busyBoot || career.cash < selectedBootCost}
                  onClick={handleBookBootcamp}
                  className="brawl-btn-blue px-4 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-35"
                >
                  <Globe className="w-4 h-4" /> Embarcar para {bootRegion} (USD {selectedBootCost.toLocaleString()})
                </button>
              </div>
            )}
          </Panel>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <Panel title="Contrato com Organização" subtitle="Propostas chegam nos E-mails conforme você sobe no ranking">
              {active_contract ? (
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div>
                      <div className="text-xl font-bold" style={{ color: active_contract.org_color }}>
                        {active_contract.org_name}
                      </div>
                      <div className="text-xs text-[#9cb5cc]">
                        Tier {active_contract.org_tier} • Restam {active_contract.weeks_remaining}/{active_contract.weeks_total} semanas
                      </div>
                    </div>
                    <span className="rounded bg-[#153a2a] border border-[#34a86e] px-3 py-1 text-xs font-bold text-[#73e6b3]">
                      ATIVO
                    </span>
                  </div>
                  <div className="grid grid-cols-3 gap-2 text-center text-xs">
                    <div className="rounded-lg bg-[#0f1c29] border border-[#253c54] p-2.5">
                      <div className="text-[10px] text-[#7ae4e7] uppercase">Salário/Sem</div>
                      <div className="font-num font-bold text-[#ffd700]">USD {active_contract.weekly_salary}</div>
                    </div>
                    <div className="rounded-lg bg-[#0f1c29] border border-[#253c54] p-2.5">
                      <div className="text-[10px] text-[#7ae4e7] uppercase">Bônus Treino</div>
                      <div className="font-num font-bold text-white">+{active_contract.training_bonus_pct}%</div>
                    </div>
                    <div className="rounded-lg bg-[#0f1c29] border border-[#253c54] p-2.5">
                      <div className="text-[10px] text-[#7ae4e7] uppercase">Corte Prêmio</div>
                      <div className="font-num font-bold text-white">{active_contract.prize_cut_pct}%</div>
                    </div>
                  </div>
                  <div className="text-xs text-[#c7d9ea] bg-[#0f1c29] rounded-lg p-2.5 border border-[#253c54]">
                    Meta da Org: <span className="text-[#ffd700] font-bold">{active_contract.goal_description}</span>
                  </div>
                </div>
              ) : (
                <div className="rounded-xl border border-dashed border-[#2b4661] bg-[#0d1926] p-5 text-center space-y-1.5">
                  <Briefcase className="w-7 h-7 mx-auto text-[#7ae4e7] opacity-60" />
                  <div className="text-xs font-bold text-white uppercase">Free Agent</div>
                  <p className="text-xs text-[#9cb5cc]">
                    100% das premiações são suas. Dispute campeonatos e avance semanas para receber propostas ou funde sua própria ORG!
                  </p>
                </div>
              )}
            </Panel>

            <Panel title="Patrocinadores Pessoais" subtitle={`Fanbase atual: ${Number(career.fanbase || 0).toLocaleString()} fãs`}>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {(sponsors || []).map((sp: any) => (
                  <div
                    key={sp.id}
                    className={`rounded-xl border-2 p-3 text-xs transition ${
                      sp.is_active
                        ? "border-[#34a86e] bg-[#133325]"
                        : "border-[#253c54] bg-[#0f1c29] opacity-85"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-white font-bold truncate">{sp.name}</span>
                      {sp.is_active ? (
                        <span className="rounded bg-emerald-500/20 px-1.5 py-[1px] text-[10px] font-bold text-[#73e6b3] shrink-0">
                          {sp.weeks_remaining}s
                        </span>
                      ) : (
                        <span className="text-[10px] text-[#7c97b0] shrink-0">
                          {Number(sp.min_fanbase).toLocaleString()} fãs
                        </span>
                      )}
                    </div>
                    <div className="text-[11px] text-[#8ba5bf] mt-0.5">{sp.category}</div>
                    <div className="font-num text-[11px] font-bold text-[#ffd700] mt-1.5">
                      USD {sp.weekly_payout}/sem • Pódio +USD {sp.podium_bonus}
                    </div>
                  </div>
                ))}
              </div>
            </Panel>
          </div>
        </div>
      )}
    </div>
  );
}
