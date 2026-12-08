import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  ArrowUpCircle,
  Award,
  Building2,
  CalendarCheck,
  CheckCircle2,
  ChevronDown,
  ChevronUp,
  Coins,
  Crown,
  Flame,
  Globe,
  Lock,
  Palette,
  Pencil,
  Plane,
  RefreshCw,
  Search,
  Shield,
  SlidersHorizontal,
  Sparkles,
  Swords,
  Target,
  TrendingDown,
  TrendingUp,
  Trophy,
  UserMinus,
  UserPlus,
  Users,
  X,
} from "lucide-react";
import { api } from "../api/client";
import { LegendAvatar, OvrBadge, Panel, PlayerNameTag } from "../components/UiKit";
import type { MetaData } from "../types";

const COLOR_SWATCHES = [
  "#ffd700", // Ouro Valhalla
  "#f59e0b", // Âmbar Imperial
  "#f97316", // Laranja Fênix
  "#ef4444", // Vermelho Carmesim
  "#f43f5e", // Rosa Rubi
  "#ec4899", // Magenta Neon
  "#d946ef", // Orquídea
  "#a855f7", // Roxo Real
  "#8b5cf6", // Violeta Astral
  "#6366f1", // Índigo
  "#3b82f6", // Azul Safira
  "#38b6ff", // Azul Brawlhalla
  "#06b6d4", // Ciano Glacial
  "#14b8a6", // Turquesa
  "#10b981", // Esmeralda
  "#22c55e", // Verde Tóxico
  "#84cc16", // Lima
  "#fb7185", // Coral
  "#cbd5e1", // Prata Titânio
  "#ffffff", // Branco Puro
];

export function OrgHubPage({
  careerId,
  meta,
  userName,
  onOpenProfile,
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  meta: MetaData;
  userName: string;
  onOpenProfile?: (playerId: number) => void;
  onReloadDashboard: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  // Foundation form
  const [orgName, setOrgName] = useState("");
  const [orgTag, setOrgTag] = useState("");
  const [orgColor, setOrgColor] = useState("#ffd700");
  const [orgRegion, setOrgRegion] = useState("BRZ");
  const [showColorEditor, setShowColorEditor] = useState(false);
  const [editColor, setEditColor] = useState("#ffd700");

  // Recruiting filters & contract terms
  const [recRegion, setRecRegion] = useState("ALL");
  const [recSearch, setRecSearch] = useState("");
  const [prizeCut, setPrizeCut] = useState(15);
  const [contractWeeks, setContractWeeks] = useState(16);

  // Bootcamp travel selector for ORG players
  const [travelRegion, setTravelRegion] = useState("US-E");
  const [travelWeeks, setTravelWeeks] = useState(4);

  // ORGs Increased per-player management drawer state
  const [managingId, setManagingId] = useState<number | null>(null);
  const [goalType, setGoalType] = useState<"camp_top" | "monthly_elo">("camp_top");
  const [goalTarget, setGoalTarget] = useState<number>(8);
  const [mainMode, setMainMode] = useState<"1v1" | "2v2">("1v1");
  const [reqLegend, setReqLegend] = useState<string>(meta.legends[0]?.name || "Ada");
  const [renewWeeks, setRenewWeeks] = useState<number>(16);
  const [renameNick, setRenameNick] = useState<string>("");

  // ORGs Increased Duo Trials form state
  const [trialP1, setTrialP1] = useState<string>("");
  const [trialP2, setTrialP2] = useState<string>("");
  const [trialGoalType, setTrialGoalType] = useState<"camp_top" | "elo">("camp_top");
  const [trialGoalTarget, setTrialGoalTarget] = useState<number>(8);

  async function load() {
    try {
      const res = await api.getOrgDashboard(careerId, {
        recruit_region: recRegion === "ALL" ? undefined : recRegion,
        recruit_search: recSearch,
      });
      setData(res);
      if (res?.org?.color_hex) setEditColor(res.org.color_hex);
      if (res?.roster?.length >= 2 && !trialP1 && !trialP2) {
        setTrialP1(String(res.roster[0].id));
        setTrialP2(String(res.roster[1].id));
      }
      if (res?.user_bootcamp?.home_region && res.user_bootcamp.home_region === travelRegion) {
        setTravelRegion(res.user_bootcamp.home_region === "US-E" ? "EU" : "US-E");
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [careerId, recRegion, recSearch]);

  function stripOldTagFromNick(raw: string): string {
    const trimmed = (raw || "").trim();
    // Strip common clan tag prefixes like "TAG | Nick", "[TAG] Nick", "TAG // Nick", "TAG • Nick"
    const pipeIdx = trimmed.lastIndexOf("|");
    if (pipeIdx >= 0 && pipeIdx < trimmed.length - 2) {
      return trimmed.slice(pipeIdx + 1).trim();
    }
    const bracketMatch = trimmed.match(/^\[[^\]]+\]\s*(.+)$/);
    if (bracketMatch && bracketMatch[1].trim().length >= 2) {
      return bracketMatch[1].trim();
    }
    const bulletIdx = trimmed.lastIndexOf("•");
    if (bulletIdx >= 0 && bulletIdx < trimmed.length - 2) {
      return trimmed.slice(bulletIdx + 1).trim();
    }
    const slashIdx = trimmed.lastIndexOf("//");
    if (slashIdx >= 0 && slashIdx < trimmed.length - 3) {
      return trimmed.slice(slashIdx + 2).trim();
    }
    return trimmed;
  }

  async function handleRenameMember(playerId: number, customName?: string) {
    const targetName = (customName ?? renameNick).trim();
    if (targetName.length < 2) {
      onNotify("Digite um nick com pelo menos 2 caracteres!", "err");
      return;
    }
    setBusy(true);
    try {
      const res = await api.renameOrgMember(careerId, playerId, targetName);
      onNotify(`Nick atualizado: "${res.old_name}" → "${res.new_name}" (Exibido como: ${res.tagged_name})`);
      setRenameNick(res.new_name);
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateOrg(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.createOrg(careerId, {
        name: orgName,
        tag: orgTag,
        color_hex: orgColor,
        region: orgRegion,
      });
      onNotify(`ORG fundada com sucesso! Bem-vindo à ${res.name} [${res.tag}]!`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleUpdateOrgColor(newHex: string) {
    setEditColor(newHex);
    setBusy(true);
    try {
      await api.updateOrgColor(careerId, newHex);
      onNotify(`Cor oficial da ORG atualizada para ${newHex.toUpperCase()}!`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleUpgrade(pillar: string) {
    setBusy(true);
    try {
      const res = await api.upgradeOrgStructure(careerId, pillar);
      onNotify(`${res.label} evoluída para Nível ${res.new_level}! Prestígio: ${res.new_prestige}`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleSign(playerId: number) {
    setBusy(true);
    try {
      const res = await api.signOrgPlayer(careerId, {
        target_player_id: playerId,
        prize_cut_pct: prizeCut,
        weeks_total: contractWeeks,
      });
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        await load();
        await onReloadDashboard();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleRelease(playerId: number, name: string) {
    if (!window.confirm(`Dispensar ${name} do elenco da sua ORG?`)) return;
    setBusy(true);
    try {
      await api.releaseOrgPlayer(careerId, playerId);
      onNotify(`${name} foi dispensado da ORG.`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleOrgBootcamp(playerId?: number) {
    setBusy(true);
    try {
      const res = await api.bookOrgBootcamp(careerId, {
        target_region: travelRegion,
        weeks: travelWeeks,
        player_id: playerId,
      });
      onNotify(
        `Bootcamp pago! ${res.sent_count} jogador(es) enviado(s) para ${res.target_region} por ${res.weeks} semanas (USD ${res.cost.toLocaleString()}).`
      );
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleRenew(playerId: number, weeks: number, cutPct: number) {
    setBusy(true);
    try {
      const res = await api.renewOrgPlayer(careerId, {
        target_player_id: playerId,
        weeks_total: weeks,
        prize_cut_pct: cutPct,
      });
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        await load();
        await onReloadDashboard();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleToggleEnroll(playerId: number, nextEnrolled: boolean) {
    setBusy(true);
    try {
      const res = await api.toggleOrgCampEnrollment(careerId, {
        target_player_id: playerId,
        enrolled: nextEnrolled,
      });
      onNotify(res.message);
      await load();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleSetGoal(playerId: number) {
    setBusy(true);
    try {
      const res = await api.setOrgPlayerGoal(careerId, {
        target_player_id: playerId,
        goal_type: goalType,
        target_value: goalTarget,
      });
      onNotify(res.message);
      await load();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleRequestMain(playerId: number) {
    setBusy(true);
    try {
      const res = await api.requestOrgPlayerMain(careerId, {
        target_player_id: playerId,
        mode: mainMode,
        requested_legend: reqLegend,
      });
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        await load();
        await onReloadDashboard();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleCreateDuoTrial(e: React.FormEvent) {
    e.preventDefault();
    if (!trialP1 || !trialP2) return;
    setBusy(true);
    try {
      const res = await api.requestOrgDuoTrial(careerId, {
        player1_id: Number(trialP1),
        player2_id: Number(trialP2),
        goal_type: trialGoalType,
        goal_target: trialGoalTarget,
      });
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        await load();
        await onReloadDashboard();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleCancelTrial(trialId: number) {
    if (!window.confirm("Encerrar este período de testes de dupla?")) return;
    setBusy(true);
    try {
      await api.cancelOrgDuoTrial(careerId, trialId);
      onNotify("Teste de dupla encerrado.");
      await load();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !data) {
    return <div className="p-8 text-[#8ba5bf]">Carregando central da Organização...</div>;
  }

  // ===================== FOUNDATION SCREEN (NOT YET OWNED) =====================
  if (!data.has_org) {
    const canAfford = data.cash >= data.foundation_cost;
    return (
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
              <Building2 className="w-6 h-6 text-[#7ae4e7]" /> Fundar Minha Própria ORG de Esports
            </h1>
            <p className="text-xs text-[#9cb5cc]">
              Invista seus earnings para criar sua organização oficial no circuito, montar elenco, gerenciar estrutura, salários, tributos e financiar bootcamps internacionais!
            </p>
          </div>
          <div className="rounded-lg bg-[#2e250e] border-2 border-[#e0a518] px-4 py-2 font-num text-sm text-[#ffd700]">
            Seu Saldo: USD {Math.round(data.cash).toLocaleString("en-US")}
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <form onSubmit={handleCreateOrg} className="lg:col-span-7 brawl-panel p-6 space-y-5">
            <div className="flex items-center justify-between border-b border-[#253c54] pb-3">
              <div>
                <h2 className="text-lg text-[#7ae4e7] uppercase">Registro Oficial da Organização</h2>
                <p className="text-xs text-[#8ba5bf]">Capital inicial obrigatório: USD {data.foundation_cost.toLocaleString()}</p>
              </div>
              <span className="rounded-lg bg-[#2c2410] border-2 border-[#ffd700] px-3 py-1.5 font-num text-sm text-[#ffd700]">
                USD {data.foundation_cost.toLocaleString()}
              </span>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              <div className="sm:col-span-2">
                <label className="block text-[11px] uppercase text-[#7ae4e7] mb-1">Nome da ORG</label>
                <input
                  type="text"
                  required
                  minLength={3}
                  maxLength={28}
                  value={orgName}
                  onChange={(e) => setOrgName(e.target.value)}
                  placeholder="Ex: Valhalla Titans Esports"
                  className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-sm text-white"
                />
              </div>
              <div>
                <label className="block text-[11px] uppercase text-[#7ae4e7] mb-1">TAG (2-5 letras)</label>
                <input
                  type="text"
                  required
                  minLength={2}
                  maxLength={5}
                  value={orgTag}
                  onChange={(e) => setOrgTag(e.target.value.toUpperCase())}
                  placeholder="VTX"
                  className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-sm font-num uppercase text-[#ffd700]"
                />
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <div>
                <label className="block text-[11px] uppercase text-[#7ae4e7] mb-1">Região Sede</label>
                <select
                  value={orgRegion}
                  onChange={(e) => setOrgRegion(e.target.value)}
                  className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
                >
                  {meta.regions.map((r) => (
                    <option key={r} value={r}>
                      {r}
                    </option>
                  ))}
                </select>
              </div>

              <div>
                <label className="block text-[11px] uppercase text-[#7ae4e7] mb-1">
                  Cor Oficial ({COLOR_SWATCHES.length} Paletas + Personalizada)
                </label>
                <div className="flex flex-wrap items-center gap-1.5 pt-1">
                  {COLOR_SWATCHES.map((hex) => (
                    <button
                      type="button"
                      key={hex}
                      title={hex.toUpperCase()}
                      onClick={() => setOrgColor(hex)}
                      style={{ backgroundColor: hex }}
                      className={`w-6 h-6 rounded-full border-2 cursor-pointer transition ${
                        orgColor.toLowerCase() === hex.toLowerCase()
                          ? "border-white scale-115 ring-2 ring-[#7ae4e7]"
                          : "border-[#0e1a26] opacity-80 hover:opacity-100"
                      }`}
                    />
                  ))}
                  <label
                    title="Escolher qualquer cor personalizada (Hex)"
                    className="inline-flex items-center gap-1 rounded-md border border-[#3a5c7d] bg-[#0e1a26] px-2 py-1 text-[10px] text-[#cfe4f5] cursor-pointer hover:border-[#ffd700]"
                  >
                    <Palette className="w-3.5 h-3.5 text-[#ffd700]" />
                    <span className="font-num">{orgColor.toUpperCase()}</span>
                    <input
                      type="color"
                      value={orgColor}
                      onChange={(e) => setOrgColor(e.target.value)}
                      className="sr-only"
                    />
                  </label>
                </div>
              </div>
            </div>

            {/* Live Tag Preview */}
            <div className="rounded-xl bg-[#0e1b28] border-2 border-[#2a4661] p-4 flex items-center justify-between">
              <div>
                <div className="text-[10px] uppercase text-[#8ba5bf]">Prévia da Tag nos Rankings &amp; VS Screen</div>
                <div className="text-xl mt-0.5 brawl-shadow-sm" style={{ color: orgColor }}>
                  {(orgTag || "TAG").toUpperCase()} | {userName}
                </div>
              </div>
              <Shield className="w-9 h-9" style={{ color: orgColor }} />
            </div>

            <button
              type="submit"
              disabled={busy || !canAfford}
              className="brawl-btn-gold w-full py-3.5 text-sm uppercase tracking-wider cursor-pointer disabled:opacity-40"
            >
              {canAfford
                ? `Fundar Organização (USD ${data.foundation_cost.toLocaleString()})`
                : `Faltam USD ${Math.ceil(data.foundation_cost - data.cash).toLocaleString()} para Fundar`}
            </button>
          </form>

          <Panel
            title="Como Funciona sua ORG"
            subtitle="Sistema financeiro rotativo, elenco e benefícios competitivos"
            className="lg:col-span-5"
          >
            <div className="space-y-3 text-xs text-[#c7d9ea]">
              <div className="rounded-lg bg-[#0f1c29] border border-[#263f59] p-3">
                <div className="text-[#ffd700] uppercase mb-1">1. Custos Rotativos Balanceados</div>
                <p>
                  Cada nível de <strong>Estrutura</strong> (Sede, Staff, Marketing, Scouting), a{" "}
                  <strong>Folha Salarial</strong> escalável até 12 pros e <strong>12% de Tributos sobre a Receita</strong>{" "}
                  são liquidados automaticamente toda semana.
                </p>
              </div>
              <div className="rounded-lg bg-[#0f1c29] border border-[#263f59] p-3">
                <div className="text-[#3dd68c] uppercase mb-1">2. Múltiplas Receitas da ORG</div>
                <p>
                  Receba semanalmente de <strong>Patrocinadores Corporativos</strong> +{" "}
                  <strong>Merchandising &amp; Mídia do Elenco</strong> (cada jogador contratado gera receita extra de camisas e conteúdo!) +{" "}
                  <strong>10% a 25% das premiações</strong> que seus contratados ganharem em Camps!
                </p>
              </div>
              <div className="rounded-lg bg-[#0f1c29] border border-[#263f59] p-3">
                <div className="text-[#7ae4e7] uppercase mb-1">3. Sinergia de Dupla &amp; Bootcamps</div>
                <p>
                  Duos da mesma ORG recebem <strong>+18 Química inicial</strong>, <strong>+2 OVR extra no Bot</strong> e
                  química acelerada! Você também pode <strong>pagar viagens/bootcamps</strong> para enviar seus jogadores
                  aos camps regionais de outros servidores.
                </p>
              </div>
              <div className="rounded-lg bg-[#2a2310] border border-[#b0861c] p-3 text-[#f2df9f]">
                <Lock className="w-3.5 h-3.5 inline mr-1 text-[#ffd700]" />
                As lendas da <strong>The Originals</strong> são intransferíveis e permanecem fiéis à sua organização original.
              </div>
            </div>
          </Panel>
        </div>
      </div>
    );
  }

  // ===================== OWNED ORG EXECUTIVE MANAGEMENT =====================
  const {
    org,
    pillars,
    finances,
    roster,
    finance_logs,
    recruit_candidates,
    total_roster_roi,
    next_upcoming_camp,
    duo_trials = [],
    org_duos = [],
  } = data;
  const npcRoster = roster.filter((p: any) => !p.is_user);
  const netPos = finances.projected_net >= 0;
  const roiNet = Number(total_roster_roi?.net ?? 0);
  const roiPos = roiNet >= 0;
  const expiringCount = npcRoster.filter((p: any) => p.contract_expiring_soon).length;

  return (
    <div className="space-y-6">
      {/* Executive ORG Header */}
      <div className="rounded-xl border-2 border-[#35637d] bg-gradient-to-r from-[#172f44] via-[#132536] to-[#1a2b3d] p-5 flex flex-wrap items-center justify-between gap-4 shadow-xl">
        <div className="flex items-center gap-4">
          <div
            className="w-14 h-14 rounded-xl border-2 flex items-center justify-center text-xl font-num brawl-shadow"
            style={{ borderColor: org.color_hex, color: org.color_hex, backgroundColor: "#0e1a26" }}
          >
            {org.tag}
          </div>
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="text-2xl uppercase brawl-shadow-sm" style={{ color: org.color_hex }}>
                {org.name}
              </h1>
              <span className="rounded bg-[#0f1c29] border border-[#325170] px-2 py-0.5 text-[10px] text-[#7ae4e7] uppercase">
                Tier {org.tier} • {org.region}
              </span>
              <span className="rounded bg-[#2c2410] border border-[#e0a518] px-2 py-0.5 text-[10px] font-num text-[#ffd700]">
                Prestígio {org.prestige}/99
              </span>
              <button
                type="button"
                onClick={() => setShowColorEditor((v) => !v)}
                className="rounded bg-[#0f1c29] border border-[#3b5b7a] hover:border-[#ffd700] px-2 py-0.5 text-[10px] text-[#d6e9fa] uppercase inline-flex items-center gap-1 cursor-pointer"
              >
                <Palette className="w-3 h-3" style={{ color: org.color_hex }} /> Alterar Cor
              </button>
            </div>
            <div className="text-xs text-[#9cb5cc] mt-0.5 flex flex-wrap items-center gap-x-2 gap-y-1">
              <span>
                Elenco: <strong className="text-white font-num">{finances.roster_count}/{finances.roster_cap}</strong> •
                Bônus de Treino: <strong className="text-[#3dd68c] font-num">+{org.training_bonus_pct}%</strong> •
                Sinergia de ORG ativa para todos os duos internos!
              </span>
              {data.zattana_energy_buff?.active && (
                <span className="rounded bg-[#0f2e24] border border-[#10b981] px-2 py-0.5 text-[10px] font-bold text-[#6ee7b7]">
                  ⚡ Buff Secreto (Zattana): Energia +{data.zattana_energy_buff.daily_bonus}/dia
                </span>
              )}
            </div>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="rounded-lg bg-[#0f1c29] border-2 border-[#2a4661] px-4 py-2 text-right">
            <div className="text-[10px] uppercase text-[#7ae4e7]">Caixa Total</div>
            <div className="text-lg font-num text-[#ffd700] flex items-center gap-1">
              <Coins className="w-4 h-4" /> USD {Math.round(data.cash).toLocaleString("en-US")}
            </div>
          </div>
          <div
            className={`rounded-lg border-2 px-4 py-2 text-right ${
              roiPos ? "bg-[#112e29] border-[#2fa36b]" : "bg-[#241b17] border-[#b45309]"
            }`}
            title="Retorno acumulado (Cortes de prêmios + Merch/Mídia) menos custos pagos (Luvas + Salários + Bootcamps)"
          >
            <div className="text-[10px] uppercase text-[#c7d9ea]">ROI do Elenco</div>
            <div className={`text-lg font-num ${roiPos ? "text-[#3dd68c]" : "text-[#ffb86c]"}`}>
              {roiPos ? "+" : ""}USD {Math.round(roiNet).toLocaleString("en-US")}
            </div>
          </div>
          <div
            className={`rounded-lg border-2 px-4 py-2 text-right ${
              netPos ? "bg-[#123326] border-[#2fa36b]" : "bg-[#2e151a] border-[#e5484d]"
            }`}
          >
            <div className="text-[10px] uppercase text-[#c7d9ea]">Fluxo Projetado / Sem</div>
            <div
              className={`text-lg font-num flex items-center justify-end gap-1 ${
                netPos ? "text-[#73e6b3]" : "text-[#ff8787]"
              }`}
            >
              {netPos ? <TrendingUp className="w-4 h-4" /> : <TrendingDown className="w-4 h-4" />}
              {netPos ? "+" : ""}USD {Math.round(finances.projected_net).toLocaleString("en-US")}
            </div>
          </div>
        </div>

        {showColorEditor && (
          <div className="w-full pt-3 mt-1 border-t border-[#294762] flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap items-center gap-1.5">
              <span className="text-[11px] uppercase text-[#7ae4e7] mr-1">Paleta Oficial da ORG:</span>
              {COLOR_SWATCHES.map((hex) => (
                <button
                  type="button"
                  key={hex}
                  disabled={busy}
                  title={hex.toUpperCase()}
                  onClick={() => handleUpdateOrgColor(hex)}
                  style={{ backgroundColor: hex }}
                  className={`w-6 h-6 rounded-full border-2 cursor-pointer transition ${
                    org.color_hex?.toLowerCase() === hex.toLowerCase()
                      ? "border-white scale-115 ring-2 ring-[#7ae4e7]"
                      : "border-[#0e1a26] opacity-80 hover:opacity-100"
                  }`}
                />
              ))}
            </div>
            <div className="flex items-center gap-2">
              <label className="inline-flex items-center gap-1.5 rounded-md border border-[#3a5c7d] bg-[#0e1a26] px-2.5 py-1 text-[11px] text-white cursor-pointer">
                <Palette className="w-3.5 h-3.5 text-[#ffd700]" />
                <span className="font-num">{editColor.toUpperCase()}</span>
                <input
                  type="color"
                  value={editColor}
                  onChange={(e) => setEditColor(e.target.value)}
                  className="w-5 h-5 bg-transparent border-0 cursor-pointer"
                />
              </label>
              <button
                type="button"
                disabled={busy || editColor.toLowerCase() === org.color_hex?.toLowerCase()}
                onClick={() => handleUpdateOrgColor(editColor)}
                className="brawl-btn-gold px-3 py-1 text-[11px] uppercase cursor-pointer disabled:opacity-40"
              >
                Aplicar Cor
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Weekly Recurring P&L Breakdown */}
      <div className="grid grid-cols-2 lg:grid-cols-5 gap-3">
        <div className="brawl-panel p-3.5 border-[#2fa36b]">
          <div className="text-[10px] uppercase text-[#73e6b3]">Sponsors Corporativos</div>
          <div className="text-xl font-num text-[#3dd68c] mt-1">
            +USD {Math.round(finances.sponsor_revenue).toLocaleString()}
          </div>
          <div className="text-[10px] text-[#8fa9c2] mt-0.5">Escala com Marketing &amp; Prestígio</div>
        </div>
        <div className="brawl-panel p-3.5 border-[#38b6ff]">
          <div className="text-[10px] uppercase text-[#7ae4e7]">Merch &amp; Mídia do Elenco</div>
          <div className="text-xl font-num text-[#6ce1ff] mt-1">
            +USD {Math.round(finances.merch_revenue ?? 0).toLocaleString()}
          </div>
          <div className="text-[10px] text-[#8fa9c2] mt-0.5">+ Corte de prêmios nos Camps</div>
        </div>
        <div className="brawl-panel p-3.5">
          <div className="text-[10px] uppercase text-[#7ae4e7]">Folha Salarial / Sem</div>
          <div className="text-xl font-num text-[#ff8787] mt-1">
            -USD {Math.round(finances.salary_expense).toLocaleString()}
          </div>
          <div className="text-[10px] text-[#8fa9c2] mt-0.5">{npcRoster.length} pro(s) contratado(s)</div>
        </div>
        <div className="brawl-panel p-3.5">
          <div className="text-[10px] uppercase text-[#7ae4e7]">Manutenção Estrutura</div>
          <div className="text-xl font-num text-[#ffb86c] mt-1">
            -USD {Math.round(finances.upkeep_expense).toLocaleString()}
          </div>
          <div className="text-[10px] text-[#8fa9c2] mt-0.5">Sede, Staff, Mkt &amp; Scouting</div>
        </div>
        <div className="brawl-panel p-3.5">
          <div className="text-[10px] uppercase text-[#ffd700]">Tributos ({finances.tax_rate_pct}%) / Sem</div>
          <div className="text-xl font-num text-[#ff8787] mt-1">
            -USD {Math.round(finances.tax_expense).toLocaleString()}
          </div>
          <div className="text-[10px] text-[#8fa9c2] mt-0.5">Imposto sobre receita bruta</div>
        </div>
      </div>

      {/* Structure Upgrades (6 Pillars: Core up to Nv.8 / 24 Pros + Academy & Media Studio) */}
      <Panel
        title="Estrutura da Organização (6 Pilares • até Nv. 8 / 24 Vagas)"
        subtitle="Evolua sua estrutura para desbloquear até 24 vagas no elenco, Academy de jovens talentos e Estúdio de Mídia para multiplicar seu canal!"
      >
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {pillars.map((p: any) => {
            const maxLvl = Number(p.max_level || 5);
            const maxed = p.level >= maxLvl;
            return (
              <div key={p.key} className="rounded-xl border-2 border-[#2a4561] bg-[#101e2b] p-4 flex flex-col justify-between gap-3">
                <div>
                  <div className="flex items-center justify-between">
                    <span className="text-xs uppercase text-[#ffd700]">Nv. {p.level} / {maxLvl}</span>
                    <span className="text-[10px] font-num text-[#ff9aa6]">
                      -USD {p.current_upkeep.toLocaleString()}/sem
                    </span>
                  </div>
                  <div className="text-sm text-white mt-1">{p.label}</div>
                  <p className="text-[11px] text-[#9cb5cc] mt-1 leading-snug">{p.desc}</p>
                  <div className="flex gap-1 mt-2.5">
                    {Array.from({ length: maxLvl }, (_, idx) => idx + 1).map((lv) => (
                      <div
                        key={lv}
                        className={`h-2 flex-1 rounded-sm ${lv <= p.level ? "bg-[#ffd700]" : "bg-[#1d3145]"}`}
                      />
                    ))}
                  </div>
                </div>

                {maxed ? (
                  <div className="rounded-lg bg-[#143828] border border-[#34a86e] py-2 text-center text-xs text-[#73e6b3] uppercase">
                    Nível Máximo
                  </div>
                ) : (
                  <div className="space-y-1">
                    <div className="text-[10px] text-[#8ba5bf] text-center font-num">
                      Próx. manutenção: USD {p.next_upkeep.toLocaleString()}/sem
                    </div>
                    <button
                      disabled={busy || data.cash < p.next_cost}
                      onClick={() => handleUpgrade(p.key)}
                      className="brawl-btn-gold w-full py-2 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-35"
                    >
                      <ArrowUpCircle className="w-3.5 h-3.5" /> Evoluir (USD {p.next_cost.toLocaleString()})
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Panel>

      {/* Roster + Position Tracking + Per-Player ROI + Goals + Camp Enrollment + Main Requests */}
      <Panel
        title={`Elenco da ${org.name} (${finances.roster_count}/${finances.roster_cap})`}
        subtitle="Rastreie posições ao vivo, lucro líquido sobre cada jogador, metas, inscrições em Camps, renovações e pedidos de mudança de Main!"
      >
        {/* Next Upcoming Camp & Expiring Contracts Alert Strip */}
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2.5 rounded-xl bg-[#0c1824] border border-[#2a4a68] px-3.5 py-2.5 text-xs">
          <div className="flex items-center gap-2 text-[#cfe4f5]">
            <CalendarCheck className="w-4 h-4 text-[#ffd700] shrink-0" />
            {next_upcoming_camp ? (
              <span>
                Próximo Camp:{" "}
                <strong className="text-white">{next_upcoming_camp.name}</strong>{" "}
                <span className="text-[#7ae4e7] font-num">({next_upcoming_camp.date_label || next_upcoming_camp.date})</span>{" "}
                • Verifique abaixo quais jogadores estão <strong className="text-[#3dd68c]">INSCRITOS</strong>!
              </span>
            ) : (
              <span>Verifique o status de inscrição em Camps de cada jogador abaixo.</span>
            )}
          </div>
          {expiringCount > 0 && (
            <span className="inline-flex items-center gap-1 rounded-md bg-[#3b2c06] border border-[#f5c52b] px-2.5 py-1 text-[11px] text-[#f8ce46] font-bold">
              <AlertTriangle className="w-3.5 h-3.5" /> {expiringCount} contrato(s) expirando em breve!
            </span>
          )}
        </div>

        {/* Batch / Individual Bootcamp Bar */}
        <div className="mb-4 rounded-xl bg-[#0e1b28] border-2 border-[#2a4a68] p-3.5 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <Plane className="w-5 h-5 text-[#7ae4e7]" />
            <div>
              <div className="text-xs text-white uppercase">Viagem / Bootcamp Pago para Jogadores da ORG</div>
              <div className="text-[11px] text-[#9cb5cc]">
                Escolha o servidor destino e duração para enviar individualmente ou o elenco inteiro de uma vez.
              </div>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <select
              value={travelRegion}
              onChange={(e) => setTravelRegion(e.target.value)}
              className="rounded-lg border-2 border-[#2a4561] bg-[#101e2b] px-2.5 py-1.5 text-xs text-white"
            >
              {meta.regions.map((r) => (
                <option key={r} value={r}>
                  Destino: {r}
                </option>
              ))}
            </select>
            <select
              value={travelWeeks}
              onChange={(e) => setTravelWeeks(Number(e.target.value))}
              className="rounded-lg border-2 border-[#2a4561] bg-[#101e2b] px-2.5 py-1.5 text-xs font-num text-white"
            >
              <option value={3}>3 Semanas</option>
              <option value={4}>4 Semanas</option>
              <option value={6}>6 Semanas</option>
            </select>
            <button
              disabled={busy || npcRoster.length === 0}
              onClick={() => handleOrgBootcamp(undefined)}
              className="brawl-btn-blue px-3.5 py-1.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-35"
            >
              <Globe className="w-3.5 h-3.5" /> Enviar Elenco Todo ({npcRoster.length})
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-2 gap-4 items-start">
          {roster.map((p: any) => {
            const isManaging = managingId === p.id;
            const pNet = Number(p.org_net_profit ?? 0);
            const pNetPos = pNet >= 0;
            const totalG = Number(p.wins_1v1 || 0) + Number(p.losses_1v1 || 0);
            const wr = totalG > 0 ? Math.round((Number(p.wins_1v1 || 0) / totalG) * 100) : 0;

            return (
              <div
                key={p.id}
                className={`rounded-xl border-2 p-4 flex flex-col gap-3 ${
                  p.is_user
                    ? "border-[#ffd700] bg-[#242010]"
                    : p.contract_expiring_soon
                      ? "border-[#f59e0b] bg-[#1c1a12]"
                      : "border-[#263f59] bg-[#101e2b]"
                }`}
              >
                {/* Top Row: Identity + Legend Level + OVR / Dynamic Potential */}
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-3 min-w-0">
                    <LegendAvatar
                      src={p.legend_portrait}
                      name={p.main_legend}
                      size="md"
                      borderColor={p.is_gold_name ? "#f8ce46" : org.color_hex}
                    />
                    <div className="min-w-0">
                      <div className="text-sm text-white flex items-center gap-1.5 flex-wrap">
                        <button
                          type="button"
                          onClick={() => onOpenProfile?.(p.id)}
                          title="Abrir Perfil do Jogador"
                          className="hover:underline cursor-pointer text-left"
                        >
                          <PlayerNameTag
                            name={p.tagged_name}
                            isGoldName={Boolean(p.is_gold_name)}
                            legendLevel={p.main_legend_level}
                            championBadges={p.champion_badges}
                            badgeSize="xs"
                          />
                        </button>
                        {p.is_user ? (
                          <span className="rounded bg-[#ffd700] text-[#0c1622] px-1.5 text-[9px] uppercase font-bold">
                            FUNDADOR
                          </span>
                        ) : null}
                      </div>
                      <div className="text-[11px] text-[#cfe4f5] flex items-center gap-1.5 flex-wrap mt-0.5">
                        <span>{p.main_legend}</span>
                        {p.main_legend_level ? (
                          <span
                            className={`rounded px-1.5 py-[1px] font-num text-[10px] font-bold ${
                              p.main_legend_level >= 100
                                ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                                : "bg-[#143047] border border-[#2d5778] text-[#7ae4e7]"
                            }`}
                          >
                            Nv.{p.main_legend_level}
                          </span>
                        ) : null}
                        {p.active_2v2_legend && p.active_2v2_legend !== p.main_legend && (
                          <span className="text-[10px] text-[#9cb5cc]">(2v2: {p.active_2v2_legend})</span>
                        )}
                        <span className="text-[#7ae4e7] font-num">• {p.region}</span>
                      </div>
                      {p.bootcamp_region && p.bootcamp_weeks_remaining > 0 && (
                        <div className="mt-1 inline-flex items-center gap-1 rounded bg-[#143752] border border-[#38b6ff] px-2 py-0.5 text-[10px] text-[#7ae4e7]">
                          <Plane className="w-3 h-3" /> Bootcamp: {p.bootcamp_region} ({p.bootcamp_weeks_remaining}s)
                        </div>
                      )}
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <OvrBadge ovr={p.overall} size="sm" />
                    <div className="text-[10px] font-num text-[#8ba5bf] mt-0.5">POT {p.potential}</div>
                    {Number(p.potential_growth_org || 0) > 0 && (
                      <div
                        title="Potencial Dinâmico desbloqueado pela estrutura e metas da ORG!"
                        className="mt-0.5 inline-flex items-center gap-0.5 rounded bg-[#123828] border border-[#34d399] px-1.5 py-[1px] text-[9px] font-num text-[#6ee7b7]"
                      >
                        <Sparkles className="w-2.5 h-2.5" /> +{p.potential_growth_org} POT
                      </div>
                    )}
                  </div>
                </div>

                {/* Live Position Tracking Bar */}
                <div className="grid grid-cols-4 gap-1.5 rounded-lg bg-[#0b1622] border border-[#21384f] px-2.5 py-2 text-center font-num">
                  <div>
                    <div className="text-[9px] uppercase text-[#7c97b0]">Rank {p.region}</div>
                    <div className="text-xs text-[#7ae4e7] font-bold">#{p.regional_rank_1v1}</div>
                  </div>
                  <div>
                    <div className="text-[9px] uppercase text-[#7c97b0]">PR {p.region}</div>
                    <div className="text-xs text-[#d8b4fe] font-bold">#{p.pr_rank_region_1v1}</div>
                  </div>
                  <div>
                    <div className="text-[9px] uppercase text-[#7c97b0]">Global</div>
                    <div className="text-xs text-white font-bold">#{p.global_rank_1v1}</div>
                  </div>
                  <div>
                    <div className="text-[9px] uppercase text-[#7c97b0]">ELO 1v1 ({wr}%)</div>
                    <div className="text-xs text-[#ffd700] font-bold">{p.elo_1v1}</div>
                  </div>
                </div>

                {/* Active 2v2 Partner & Camp Enrollment Verification Row */}
                <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                  <div className="flex items-center gap-1.5 flex-wrap">
                    <span
                      className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[10px] font-bold ${
                        p.camp_ready
                          ? "bg-[#123628] border border-[#2fa36b] text-[#73e6b3]"
                          : "bg-[#252e3a] border border-[#4a5c70] text-[#9cb5cc]"
                      }`}
                    >
                      <CheckCircle2 className="w-3 h-3" /> {p.camp_eligibility_label}
                    </span>
                    {p.active_duo_partner && (
                      <span className="rounded bg-[#13293d] border border-[#2d5375] px-2 py-0.5 text-[10px] text-[#cfe4f5]">
                        2v2: <strong>{p.active_duo_partner}</strong>
                        {p.active_duo_trial_status === "trial" && (
                          <span className="ml-1 text-[#f8ce46]">(EM TESTE)</span>
                        )}
                        {p.active_duo_trial_status === "official" && (
                          <span className="ml-1 text-[#6ee7b7]">(OFICIAL)</span>
                        )}
                      </span>
                    )}
                  </div>
                  {!p.is_user && (
                    <button
                      type="button"
                      disabled={busy}
                      onClick={() => handleToggleEnroll(p.id, !p.camp_auto_enroll)}
                      className={`rounded px-2 py-0.5 text-[10px] uppercase cursor-pointer border transition ${
                        p.camp_auto_enroll
                          ? "bg-[#1c2b3b] border-[#3c5c7a] text-[#cfe4f5] hover:border-[#f59e0b]"
                          : "bg-[#123628] border-[#34d399] text-[#6ee7b7] hover:brightness-110"
                      }`}
                    >
                      {p.camp_auto_enroll ? "Poupar de Camps" : "Inscrever em Camps"}
                    </button>
                  )}
                </div>

                {/* Per-Player ROI ("Ganho sobre Jogador") */}
                {!p.is_user && (
                  <div className="rounded-lg bg-[#0d1a26] border border-[#223b54] px-3 py-2 flex flex-wrap items-center justify-between gap-2 text-[11px] font-num">
                    <div>
                      <span className="text-[#8ba5bf] uppercase text-[9px] block">Ganho sobre Jogador (ROI)</span>
                      <span className="text-[#3dd68c]">+USD {Math.round(p.org_revenue_generated || 0).toLocaleString()}</span>
                      <span className="text-[#6f8ba6]"> / </span>
                      <span className="text-[#ff8787]">-USD {Math.round(p.org_cost_paid || 0).toLocaleString()}</span>
                      <span className="text-[#7c97b0] text-[10px] ml-1.5">
                        (Merch ~+${Math.round(p.est_weekly_merch || 0)}/s)
                      </span>
                    </div>
                    <div
                      className={`rounded px-2 py-0.5 font-bold ${
                        pNetPos
                          ? "bg-[#123628] text-[#6ee7b7] border border-[#2fa36b]"
                          : "bg-[#2e171c] text-[#ff9aa6] border border-[#7c2d3a]"
                      }`}
                    >
                      {pNetPos ? "+" : ""}USD {Math.round(pNet).toLocaleString()}
                    </div>
                  </div>
                )}

                {/* Active Goals & Recent Camp Placements Chips */}
                {(p.goals?.length > 0 || p.recent_camp_results?.length > 0) && (
                  <div className="space-y-1.5 text-[10px]">
                    {p.goals?.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5">
                        {p.goals.slice(0, 2).map((g: any) => (
                          <span
                            key={g.id}
                            className={`inline-flex items-center gap-1 rounded px-2 py-0.5 font-num border ${
                              g.status === "achieved"
                                ? "bg-[#123628] border-[#34d399] text-[#6ee7b7]"
                                : g.status === "failed"
                                  ? "bg-[#36151c] border-[#e5484d] text-[#ff9aa6]"
                                  : "bg-[#13293d] border-[#38b6ff] text-[#b9e6ff]"
                            }`}
                          >
                            <Target className="w-3 h-3" />
                            {g.goal_type === "camp_top"
                              ? `Meta Camp: Top ${g.target_value}${g.progress_value ? ` (Melhor #${g.progress_value})` : ""}`
                              : `Meta Mês: ${g.target_value} ELO (Atual ${p.elo_1v1})`}
                            {g.status === "achieved" ? " ✓" : g.status === "failed" ? " ✗" : ""}
                          </span>
                        ))}
                      </div>
                    )}
                    {p.recent_camp_results?.length > 0 && (
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-[#7c97b0] uppercase">Últimos Camps:</span>
                        {p.recent_camp_results.slice(0, 3).map((cr: any) => (
                          <span
                            key={cr.id}
                            title={`${cr.tournament_name} (${cr.mode.toUpperCase()}) • ${cr.event_date || ""}`}
                            className="rounded bg-[#0d1824] border border-[#2a4561] px-1.5 py-0.5 font-num text-[#cfe4f5]"
                          >
                            <strong className={cr.placement <= 3 ? "text-[#ffd700]" : "text-white"}>#{cr.placement}</strong>{" "}
                            {String(cr.tournament_name).slice(0, 14)}
                            {cr.org_cut_earned > 0 && (
                              <span className="text-[#3dd68c] ml-1">+${Math.round(cr.org_cut_earned)}</span>
                            )}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                )}

                {/* Contract Footer + Action Buttons */}
                {!p.is_user && (
                  <div className="space-y-2 pt-2 border-t border-[#22384e]">
                    <div className="flex flex-wrap justify-between items-center gap-2 text-[11px] font-num text-[#9cb5cc]">
                      <span>
                        Salário: <strong className="text-[#ff9aa6]">USD {Math.round(p.weekly_salary || 0)}/s</strong>
                      </span>
                      <span>
                        Corte: <strong className="text-[#3dd68c]">{p.prize_cut_pct}%</strong>
                      </span>
                      <span className={p.contract_expiring_soon ? "text-[#f8ce46] font-bold" : ""}>
                        {p.contract_expiring_soon ? "⚠ " : ""}
                        {p.contract_weeks} sem restantes
                      </span>
                    </div>

                    <div className="flex flex-wrap gap-2">
                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => {
                          if (isManaging) {
                            setManagingId(null);
                          } else {
                            setManagingId(p.id);
                            setReqLegend(p.main_legend);
                            setRenameNick(p.name || "");
                            setGoalType("camp_top");
                            setGoalTarget(8);
                          }
                        }}
                        className="brawl-btn-slate flex-1 py-1.5 text-[11px] uppercase inline-flex items-center justify-center gap-1 cursor-pointer"
                      >
                        <SlidersHorizontal className="w-3.5 h-3.5 text-[#7ae4e7]" />
                        Gerenciar
                        {isManaging ? <ChevronUp className="w-3.5 h-3.5" /> : <ChevronDown className="w-3.5 h-3.5" />}
                      </button>

                      {p.contract_expiring_soon && (
                        <button
                          type="button"
                          disabled={busy}
                          onClick={() => handleRenew(p.id, 16, p.prize_cut_pct || 15)}
                          className="brawl-btn-gold px-3 py-1.5 text-[11px] uppercase inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
                        >
                          <RefreshCw className="w-3 h-3" /> Renovar +16s
                        </button>
                      )}

                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleOrgBootcamp(p.id)}
                        className="brawl-btn-blue px-3 py-1.5 text-[11px] uppercase inline-flex items-center justify-center gap-1 cursor-pointer disabled:opacity-40"
                      >
                        <Plane className="w-3 h-3" /> {travelRegion}
                      </button>

                      <button
                        type="button"
                        disabled={busy}
                        onClick={() => handleRelease(p.id, p.name)}
                        title="Dispensar jogador"
                        className="brawl-btn-slate px-2.5 py-1.5 text-rose-400 cursor-pointer"
                      >
                        <UserMinus className="w-3.5 h-3.5" />
                      </button>
                    </div>

                    {/* Expandable Executive Player Management Drawer */}
                    {isManaging && (
                      <div className="mt-2 rounded-xl bg-[#0a1520] border-2 border-[#2d4e6e] p-3 space-y-3 text-xs">
                        {/* 1. Set Goal */}
                        <div className="space-y-1.5">
                          <div className="text-[10px] uppercase text-[#7ae4e7] flex items-center gap-1">
                            <Target className="w-3.5 h-3.5 text-[#ffd700]" /> Definir Meta Individual (Bônus +1 POT Dinâmico ao cumprir!)
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            <select
                              value={goalType}
                              onChange={(e) => {
                                const gt = e.target.value as "camp_top" | "monthly_elo";
                                setGoalType(gt);
                                setGoalTarget(gt === "camp_top" ? 8 : Math.min(3200, Number(p.elo_1v1 || 2000) + 120));
                              }}
                              className="rounded border border-[#2d4b68] bg-[#101e2b] px-2 py-1 text-[11px] text-white"
                            >
                              <option value="camp_top">Meta de Top em Camp</option>
                              <option value="monthly_elo">Meta de ELO no Mês</option>
                            </select>
                            {goalType === "camp_top" ? (
                              <select
                                value={goalTarget}
                                onChange={(e) => setGoalTarget(Number(e.target.value))}
                                className="rounded border border-[#2d4b68] bg-[#101e2b] px-2 py-1 text-[11px] font-num text-[#ffd700]"
                              >
                                <option value={1}>Campeão (Top 1)</option>
                                <option value={2}>Finalista (Top 2)</option>
                                <option value={3}>Pódio (Top 3)</option>
                                <option value={4}>Top 4</option>
                                <option value={8}>Top 8</option>
                                <option value={16}>Top 16</option>
                              </select>
                            ) : (
                              <input
                                type="number"
                                min={1400}
                                max={3300}
                                step={20}
                                value={goalTarget}
                                onChange={(e) => setGoalTarget(Number(e.target.value))}
                                className="w-24 rounded border border-[#2d4b68] bg-[#101e2b] px-2 py-1 text-[11px] font-num text-[#ffd700]"
                              />
                            )}
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => handleSetGoal(p.id)}
                              className="brawl-btn-gold px-2.5 py-1 text-[10px] uppercase cursor-pointer"
                            >
                              Salvar Meta
                            </button>
                          </div>
                        </div>

                        {/* 2. Request Main Change (1v1 / 2v2) */}
                        <div className="space-y-1.5 pt-2 border-t border-[#1e344a]">
                          <div className="text-[10px] uppercase text-[#7ae4e7] flex items-center gap-1">
                            <Swords className="w-3.5 h-3.5 text-[#38b6ff]" /> Pedir Mudança de Main (1v1 ou 2v2)
                          </div>
                          <div className="flex flex-wrap gap-1.5">
                            <select
                              value={mainMode}
                              onChange={(e) => setMainMode(e.target.value as "1v1" | "2v2")}
                              className="rounded border border-[#2d4b68] bg-[#101e2b] px-2 py-1 text-[11px] text-white"
                            >
                              <option value="1v1">Main 1v1</option>
                              <option value="2v2">Pick 2v2</option>
                            </select>
                            <select
                              value={reqLegend}
                              onChange={(e) => setReqLegend(e.target.value)}
                              className="flex-1 min-w-28 rounded border border-[#2d4b68] bg-[#101e2b] px-2 py-1 text-[11px] text-white"
                            >
                              {meta.legends.map((l) => (
                                <option key={l.name} value={l.name}>
                                  {l.name} ({l.weapon1}/{l.weapon2})
                                </option>
                              ))}
                            </select>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => handleRequestMain(p.id)}
                              className="brawl-btn-blue px-2.5 py-1 text-[10px] uppercase cursor-pointer"
                            >
                              Solicitar
                            </button>
                          </div>
                        </div>

                        {/* 3. Renew Contract */}
                        <div className="space-y-1.5 pt-2 border-t border-[#1e344a]">
                          <div className="text-[10px] uppercase text-[#7ae4e7] flex items-center gap-1">
                            <RefreshCw className="w-3.5 h-3.5 text-[#3dd68c]" /> Renovação de Contrato
                          </div>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <select
                              value={renewWeeks}
                              onChange={(e) => setRenewWeeks(Number(e.target.value))}
                              className="rounded border border-[#2d4b68] bg-[#101e2b] px-2 py-1 text-[11px] font-num text-white"
                            >
                              <option value={12}>+12 Semanas</option>
                              <option value={16}>+16 Semanas</option>
                              <option value={24}>+24 Semanas</option>
                            </select>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => handleRenew(p.id, renewWeeks, p.prize_cut_pct || 15)}
                              className="brawl-btn-gold px-3 py-1 text-[10px] uppercase cursor-pointer"
                            >
                              Renovar Contrato
                            </button>
                          </div>
                        </div>

                        {/* 3b. Rename Member Nick (Strip old clan TAG!) */}
                        <div className="space-y-1.5 pt-2 border-t border-[#1e344a]">
                          <div className="text-[10px] uppercase text-[#7ae4e7] flex items-center gap-1">
                            <Pencil className="w-3.5 h-3.5 text-[#ffd700]" /> Mudar Nick do Membro (Remover TAG de guilda antiga)
                          </div>
                          <div className="flex flex-wrap items-center gap-1.5">
                            <input
                              type="text"
                              maxLength={32}
                              value={renameNick}
                              onChange={(e) => setRenameNick(e.target.value)}
                              placeholder="Novo nick sem TAG antiga..."
                              className="flex-1 min-w-36 rounded border border-[#2d4b68] bg-[#101e2b] px-2.5 py-1 text-[11px] text-white focus:border-[#ffd700] focus:outline-none"
                            />
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => setRenameNick(stripOldTagFromNick(renameNick || p.name))}
                              title="Remove automaticamente prefixos como 'OLD | Nick' ou '[TAG] Nick'"
                              className="brawl-btn-slate px-2.5 py-1 text-[10px] uppercase cursor-pointer"
                            >
                              Limpar TAG Antiga
                            </button>
                            <button
                              type="button"
                              disabled={busy}
                              onClick={() => handleRenameMember(p.id)}
                              className="brawl-btn-gold px-3 py-1 text-[10px] uppercase cursor-pointer"
                            >
                              Salvar Nick
                            </button>
                          </div>
                        </div>

                        {/* 4. Full Recent Camps History */}
                        {p.recent_camp_results?.length > 0 && (
                          <div className="space-y-1 pt-2 border-t border-[#1e344a]">
                            <div className="text-[10px] uppercase text-[#7ae4e7] flex items-center gap-1">
                              <Trophy className="w-3.5 h-3.5 text-[#ffd700]" /> Histórico Recente em Camps
                            </div>
                            <div className="space-y-1">
                              {p.recent_camp_results.map((cr: any) => (
                                <div
                                  key={cr.id}
                                  className="flex items-center justify-between text-[11px] font-num bg-[#101e2b] rounded px-2 py-1"
                                >
                                  <span className="truncate">
                                    <strong className={cr.placement <= 3 ? "text-[#ffd700]" : "text-white"}>
                                      #{cr.placement}
                                    </strong>{" "}
                                    {cr.tournament_name} ({cr.mode.toUpperCase()})
                                  </span>
                                  <span className="text-[#3dd68c] shrink-0 ml-2">
                                    Corte +USD {Math.round(cr.org_cut_earned || 0)}
                                  </span>
                                </div>
                              ))}
                            </div>
                          </div>
                        )}
                      </div>
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </Panel>

      {/* ORG Duo Formation & Trial System ("EM TESTE" -> "DUO OFICIAL") */}
      <Panel
        title="Duplas da ORG & Período de Testes (Trials)"
        subtitle="Monte duplas entre membros da sua ORG! Eles jogam Ranked 2v2 e no mínimo 1 Camp juntos em status EM TESTE — se baterem a meta, viram DUO OFICIAL (+12 Química permanente)!"
      >
        <form
          onSubmit={handleCreateDuoTrial}
          className="mb-4 rounded-xl bg-[#0e1b28] border-2 border-[#2a4a68] p-3.5 flex flex-wrap items-end gap-3"
        >
          <div className="min-w-36 flex-1">
            <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Jogador 1 (ORG)</label>
            <select
              value={trialP1}
              onChange={(e) => setTrialP1(e.target.value)}
              className="w-full rounded-lg border-2 border-[#2a4561] bg-[#101e2b] px-2.5 py-1.5 text-xs text-white"
            >
              <option value="">Selecione...</option>
              {roster.map((p: any) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.overall} OVR • {p.bootcamp_region || p.region})
                </option>
              ))}
            </select>
          </div>

          <div className="min-w-36 flex-1">
            <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Jogador 2 (ORG)</label>
            <select
              value={trialP2}
              onChange={(e) => setTrialP2(e.target.value)}
              className="w-full rounded-lg border-2 border-[#2a4561] bg-[#101e2b] px-2.5 py-1.5 text-xs text-white"
            >
              <option value="">Selecione...</option>
              {roster.map((p: any) => (
                <option key={p.id} value={p.id}>
                  {p.name} ({p.overall} OVR • {p.bootcamp_region || p.region})
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Critério de Oficialização</label>
            <select
              value={trialGoalType}
              onChange={(e) => {
                const gt = e.target.value as "camp_top" | "elo";
                setTrialGoalType(gt);
                setTrialGoalTarget(gt === "camp_top" ? 8 : 2300);
              }}
              className="rounded-lg border-2 border-[#2a4561] bg-[#101e2b] px-2.5 py-1.5 text-xs text-white"
            >
              <option value="camp_top">Classificação em Camp 2v2</option>
              <option value="elo">Meta de ELO 2v2 (+1 Camp)</option>
            </select>
          </div>

          <div>
            <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Meta Alvo</label>
            {trialGoalType === "camp_top" ? (
              <select
                value={trialGoalTarget}
                onChange={(e) => setTrialGoalTarget(Number(e.target.value))}
                className="rounded-lg border-2 border-[#2a4561] bg-[#101e2b] px-2.5 py-1.5 text-xs font-num text-[#ffd700]"
              >
                <option value={1}>Top 1 (Campeão)</option>
                <option value={3}>Top 3 (Pódio)</option>
                <option value={4}>Top 4</option>
                <option value={8}>Top 8</option>
                <option value={16}>Top 16</option>
              </select>
            ) : (
              <input
                type="number"
                min={1600}
                max={3200}
                step={25}
                value={trialGoalTarget}
                onChange={(e) => setTrialGoalTarget(Number(e.target.value))}
                className="w-24 rounded-lg border-2 border-[#2a4561] bg-[#101e2b] px-2.5 py-1.5 text-xs font-num text-[#ffd700]"
              />
            )}
          </div>

          <button
            type="submit"
            disabled={busy || roster.length < 2 || !trialP1 || !trialP2 || trialP1 === trialP2}
            className="brawl-btn-gold px-4 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
          >
            <Users className="w-4 h-4" /> Formar Dupla (EM TESTE)
          </button>
        </form>

        {duo_trials.length === 0 && org_duos.length === 0 ? (
          <p className="text-xs text-[#8ba5bf] text-center py-4">
            Nenhuma dupla interna em teste ou oficial ainda. Use o formulário acima para testar uma dupla do seu elenco!
          </p>
        ) : (
          <div className="space-y-3">
            {duo_trials.length > 0 && (
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {duo_trials.map((tr: any) => {
                  const isTrial = tr.status === "trial";
                  const isOfficial = tr.status === "official";
                  return (
                    <div
                      key={tr.id}
                      className={`rounded-xl border-2 p-3.5 space-y-2.5 ${
                        isOfficial
                          ? "border-[#34d399] bg-[#102b22]"
                          : isTrial
                            ? "border-[#f5c52b] bg-[#211d10]"
                            : "border-[#3c4a59] bg-[#111b26] opacity-75"
                      }`}
                    >
                      <div className="flex items-start justify-between gap-2">
                        <div className="flex items-center gap-2">
                          <LegendAvatar src={tr.p1_portrait} name={tr.p1_legend_2v2} size="xs" />
                          <LegendAvatar src={tr.p2_portrait} name={tr.p2_legend_2v2} size="xs" />
                          <div>
                            <div className="text-sm text-white font-bold">{tr.team_name}</div>
                            <div className="text-[10px] text-[#9cb5cc]">
                              {tr.p1_legend_2v2} + {tr.p2_legend_2v2} • OVR {tr.p1_ovr}+{tr.p2_ovr}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-1.5">
                          <span
                            className={`rounded px-2 py-0.5 text-[10px] uppercase font-bold ${
                              isOfficial
                                ? "bg-[#123828] border border-[#34d399] text-[#6ee7b7]"
                                : isTrial
                                  ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                                  : "bg-[#2c1920] border border-[#7c2d3a] text-[#ff9aa6]"
                            }`}
                          >
                            {isOfficial ? "DUO OFICIAL" : isTrial ? "EM TESTE" : "ENCERRADO"}
                          </span>
                          {isTrial && (
                            <button
                              type="button"
                              disabled={busy}
                              title="Cancelar teste"
                              onClick={() => handleCancelTrial(tr.id)}
                              className="rounded p-1 bg-[#26161c] text-rose-400 hover:bg-[#3d1c26] cursor-pointer"
                            >
                              <X className="w-3.5 h-3.5" />
                            </button>
                          )}
                        </div>
                      </div>

                      <div className="grid grid-cols-4 gap-1.5 rounded-lg bg-[#0b1520] border border-[#223952] px-2.5 py-1.5 text-center font-num text-[11px]">
                        <div>
                          <div className="text-[9px] text-[#7c97b0]">META</div>
                          <div className="text-[#ffd700] font-bold">
                            {tr.goal_type === "camp_top" ? `Top ${tr.goal_target}` : `ELO ${tr.goal_target}`}
                          </div>
                        </div>
                        <div>
                          <div className="text-[9px] text-[#7c97b0]">CAMPS</div>
                          <div className="text-white font-bold">
                            {tr.camps_played}/1+ {tr.best_camp_placement ? `(#${tr.best_camp_placement})` : ""}
                          </div>
                        </div>
                        <div>
                          <div className="text-[9px] text-[#7c97b0]">ELO 2v2</div>
                          <div className="text-[#7ae4e7] font-bold">{tr.elo_2v2}</div>
                        </div>
                        <div>
                          <div className="text-[9px] text-[#7c97b0]">QUÍMICA</div>
                          <div className="text-[#3dd68c] font-bold">{tr.chemistry}/100</div>
                        </div>
                      </div>

                      <div className="text-[10px] text-[#9cb5cc] font-num flex justify-between">
                        <span>Ranked 2v2 no teste: {tr.ranked_games_played} jogos ({tr.duo_wins}V-{tr.duo_losses}D)</span>
                        <span>Início: {tr.start_date}</span>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}

            {org_duos.length > 0 && (
              <div className="pt-2 border-t border-[#22384e]">
                <div className="text-[11px] uppercase text-[#7ae4e7] mb-2 flex items-center gap-1.5">
                  <Flame className="w-3.5 h-3.5 text-[#ffd700]" /> Duplas Ativas da {org.name} (Sinergia ORG+ Ativa)
                </div>
                <div className="flex flex-wrap gap-2">
                  {org_duos.map((od: any) => (
                    <div
                      key={od.id}
                      className="rounded-lg bg-[#0e1b28] border border-[#2c4e70] px-3 py-1.5 text-xs flex items-center gap-2 font-num"
                    >
                      <span className="text-white font-bold">{od.team_name}</span>
                      <span className="text-[#ffd700]">ELO {od.elo_2v2}</span>
                      <span className="text-[#3dd68c]">Quím {od.chemistry}</span>
                      {od.trial_status === "official" && (
                        <span className="rounded bg-[#123828] px-1.5 py-0.5 text-[9px] text-[#6ee7b7] uppercase">
                          Oficial
                        </span>
                      )}
                      {od.trial_status === "trial" && (
                        <span className="rounded bg-[#3b2c06] px-1.5 py-0.5 text-[9px] text-[#f8ce46] uppercase">
                          Teste
                        </span>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </Panel>

      {/* Market + Financial Ledger */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        <Panel
          title="Mercado de Transferências (Contratar Pro Players)"
          subtitle="Contrate estrelas para disputar camps, gerar corte de premiação e ativar Sinergia de ORG no 2v2!"
          className="lg:col-span-8"
        >
          <div className="flex flex-wrap gap-2.5 mb-4">
            <div className="relative flex-1 min-w-44">
              <Search className="w-4 h-4 text-[#7c97b0] absolute left-3 top-2.5" />
              <input
                type="text"
                value={recSearch}
                onChange={(e) => setRecSearch(e.target.value)}
                placeholder="Buscar pro player ou lenda..."
                className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] pl-9 pr-3 py-1.5 text-xs text-white"
              />
            </div>
            <select
              value={recRegion}
              onChange={(e) => setRecRegion(e.target.value)}
              className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-1.5 text-xs text-white"
            >
              <option value="ALL">Todas Regiões</option>
              {meta.regions.map((r) => (
                <option key={r} value={r}>
                  {r}
                </option>
              ))}
            </select>
            <select
              value={prizeCut}
              onChange={(e) => setPrizeCut(Number(e.target.value))}
              className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-1.5 text-xs font-num text-[#ffd700]"
            >
              <option value={10}>Corte Prêmio: 10%</option>
              <option value={15}>Corte Prêmio: 15%</option>
              <option value={20}>Corte Prêmio: 20%</option>
              <option value={25}>Corte Prêmio: 25%</option>
            </select>
            <select
              value={contractWeeks}
              onChange={(e) => setContractWeeks(Number(e.target.value))}
              className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-2.5 py-1.5 text-xs font-num text-white"
            >
              <option value={12}>12 Semanas</option>
              <option value={16}>16 Semanas</option>
              <option value={24}>24 Semanas</option>
            </select>
          </div>

          <div className="grid grid-cols-1 md:grid-cols-2 gap-3 max-h-[480px] overflow-y-auto pr-1">
            {recruit_candidates.map((p: any) => (
              <div
                key={p.id}
                className={`rounded-xl border-2 p-3 flex flex-col justify-between gap-2.5 ${
                  p.locked_originals ? "border-[#a8821d] bg-[#241f0f]" : "border-[#263f59] bg-[#101e2b]"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <div className="flex items-center gap-2.5 min-w-0">
                    <LegendAvatar src={p.legend_portrait} name={p.main_legend} size="sm" />
                    <div className="min-w-0">
                      <div className="text-xs text-white flex items-center gap-1 flex-wrap">
                        <button
                          type="button"
                          onClick={() => onOpenProfile?.(p.id)}
                          title="Abrir Perfil do Jogador"
                          className="hover:underline cursor-pointer text-left"
                        >
                          <PlayerNameTag
                            name={p.tagged_name}
                            isGoldName={Boolean(p.is_gold_name)}
                            legendLevel={p.main_legend_level}
                            championBadges={p.champion_badges}
                            isRetired={Boolean(p.locked_originals)}
                            badgeSize="xs"
                          />
                        </button>
                        {p.locked_originals && <Crown className="w-3.5 h-3.5 text-[#ffd700] shrink-0" />}
                      </div>
                      <div className="text-[11px] text-[#9cb5cc] truncate">
                        {p.main_legend} • {p.region} • ELO {p.elo_1v1}
                      </div>
                      <div className="text-[10px] text-[#7492ad]">
                        {p.org_name || "Free Agent"}
                      </div>
                    </div>
                  </div>
                  <div className="text-right shrink-0">
                    <OvrBadge ovr={p.overall} size="sm" />
                    <div className="text-[10px] font-num text-[#8ba5bf] mt-0.5">POT {p.potential}</div>
                  </div>
                </div>

                {p.locked_originals ? (
                  <div className="rounded bg-[#33290e] border border-[#e0a518] px-2.5 py-1.5 text-[11px] text-[#ffd700] flex items-center justify-center gap-1.5">
                    <Lock className="w-3.5 h-3.5" /> The Originals (Intransferível)
                  </div>
                ) : (
                  <div className="flex items-center justify-between gap-2 pt-2 border-t border-[#22384e]">
                    <div className="text-[10px] font-num text-[#9cb5cc] leading-tight">
                      <div>Salário: <span className="text-[#ffd700]">USD {p.weekly_salary.toLocaleString()}/s</span></div>
                      <div>Entrada: USD {p.total_upfront.toLocaleString()}</div>
                    </div>
                    <button
                      disabled={busy || data.cash < p.total_upfront}
                      onClick={() => handleSign(p.id)}
                      className="brawl-btn-gold px-3 py-1.5 text-[11px] uppercase inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
                    >
                      <UserPlus className="w-3.5 h-3.5" /> Contratar
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </Panel>

        <Panel
          title="Extrato Financeiro da ORG"
          subtitle="Histórico de patrocínios, folha, manutenção, tributos e viagens"
          className="lg:col-span-4"
        >
          <div className="space-y-2 max-h-[520px] overflow-y-auto pr-1">
            {finance_logs.length === 0 ? (
              <p className="text-xs text-[#8ba5bf]">Nenhum lançamento ainda.</p>
            ) : (
              finance_logs.map((l: any) => {
                const pos = l.net_cashflow >= 0;
                return (
                  <div key={l.id} className="rounded-lg border border-[#243b54] bg-[#0f1c29] p-2.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[10px] font-num text-[#7ae4e7]">T{l.season} S{l.week}</span>
                      <span className={`font-num ${pos ? "text-[#3dd68c]" : "text-[#ff8787]"}`}>
                        {pos ? "+" : ""}USD {Math.round(l.net_cashflow).toLocaleString()}
                      </span>
                    </div>
                    <div className="text-[11px] text-white mt-0.5">{l.note}</div>
                    {(l.sponsor_revenue > 0 || l.merch_revenue > 0 || l.tax_expense > 0) && (
                      <div className="text-[10px] text-[#8ba5bf] font-num mt-1">
                        Sp +{Math.round(l.sponsor_revenue || 0)} • Merch +{Math.round(l.merch_revenue || 0)} • Pr +
                        {Math.round(l.prize_cut_revenue || 0)} • Folha -{Math.round(l.salary_expense || 0)} • Estr -
                        {Math.round(l.upkeep_expense || 0)} • Trib -{Math.round(l.tax_expense || 0)}
                      </div>
                    )}
                  </div>
                );
              })
            )}
          </div>
        </Panel>
      </div>
    </div>
  );
}
