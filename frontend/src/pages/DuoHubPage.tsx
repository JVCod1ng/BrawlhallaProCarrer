import React, { useEffect, useState } from "react";
import {
  AlertTriangle,
  Crown,
  Dumbbell,
  Handshake,
  RefreshCw,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Swords,
  Users,
} from "lucide-react";
import { api } from "../api/client";
import { DuoInteractionsPanel } from "../components/DuoInteractionsPanel";
import { BotDiffBadge, LegendAvatar, OvrBadge, Panel, PlayerNameTag, StatBar } from "../components/UiKit";
import type { CompSynergyInfo, MetaData, Player, WeaponTierGroup } from "../types";

export function DuoHubPage({
  careerId,
  meta,
  onOpenProfile,
  onNavigate,
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  meta: MetaData;
  onOpenProfile?: (playerId: number) => void;
  onNavigate?: (tab: string) => void;
  onReloadDashboard: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [activeDuo, setActiveDuo] = useState<any>(null);
  const [userDuos, setUserDuos] = useState<any[]>([]);
  const [duoInteractions, setDuoInteractions] = useState<any>(null);
  const [weaponTierlist, setWeaponTierlist] = useState<WeaponTierGroup[]>([]);
  const [metaPatchLabel, setMetaPatchLabel] = useState<string>("Meta Oficial 2026 (Brawlchemist)");
  const [brawlchemistAt, setBrawlchemistAt] = useState<string | null>(null);
  const [topMetaLegends, setTopMetaLegends] = useState<string[]>([]);
  const [syncingMeta, setSyncingMeta] = useState(false);
  const [trainingDone, setTrainingDone] = useState(false);
  const [energy, setEnergy] = useState(100);
  const [loading, setLoading] = useState(true);
  const [candidates, setCandidates] = useState<Player[]>([]);
  const [region, setRegion] = useState("ALL");
  const [search, setSearch] = useState("");
  const [invitingId, setInvitingId] = useState<number | null>(null);

  // Exclusive 2v2 Pick & Partner Pick Request controls
  const [userPick2v2, setUserPick2v2] = useState("");
  const [partnerPickReq, setPartnerPickReq] = useState("");
  const [previewComp, setPreviewComp] = useState<CompSynergyInfo | null>(null);
  const [compBusy, setCompBusy] = useState(false);

  async function load() {
    try {
      const res = await api.getDuoHub(careerId, {
        region: region === "ALL" ? undefined : region,
        search,
      });
      setActiveDuo(res.active_duo);
      setUserDuos(res.user_duos || []);
      setDuoInteractions(res.duo_interactions || null);
      setCandidates(res.candidates);
      setWeaponTierlist(res.weapon_tierlist || []);
      if (res.meta_patch_label) setMetaPatchLabel(res.meta_patch_label);
      setBrawlchemistAt(res.brawlchemist_fetched_at ?? null);
      setTopMetaLegends(res.top_meta_legends || []);
      setTrainingDone(Boolean(res.training_done_this_week));
      setEnergy(res.energy ?? 100);
      if (res.active_duo) {
        setUserPick2v2(res.active_duo.user_legend_2v2 || "");
        setPartnerPickReq(res.active_duo.partner_legend_2v2 || res.active_duo.partner?.main_legend || "");
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [careerId, region, search]);

  useEffect(() => {
    if (!activeDuo || !userPick2v2 || !partnerPickReq) {
      setPreviewComp(null);
      return;
    }
    if (
      userPick2v2 === activeDuo.user_legend_2v2 &&
      partnerPickReq === activeDuo.partner_legend_2v2
    ) {
      setPreviewComp(null);
      return;
    }
    let cancelled = false;
    api
      .previewComp(careerId, userPick2v2, partnerPickReq)
      .then((info) => {
        if (!cancelled) setPreviewComp(info);
      })
      .catch(() => {
        if (!cancelled) setPreviewComp(null);
      });
    return () => {
      cancelled = true;
    };
  }, [careerId, userPick2v2, partnerPickReq, activeDuo?.user_legend_2v2, activeDuo?.partner_legend_2v2]);

  async function handleInvite(targetId: number, role: "camp" | "ranked" = "camp") {
    setInvitingId(targetId);
    try {
      const res = await api.inviteDuo(careerId, targetId, role);
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        await load();
        await onReloadDashboard();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setInvitingId(null);
    }
  }

  async function handleSetUser2v2Pick(leg: string) {
    setUserPick2v2(leg);
    setCompBusy(true);
    try {
      const res = await api.setUser2v2Legend(careerId, leg);
      onNotify(
        `Pick exclusivo 2v2 atualizado para ${res.user_legend_2v2}! Comp: Tier ${res.comp.comp_tier} (${res.comp.label}).`
      );
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setCompBusy(false);
    }
  }

  async function handleRequestPartnerPick() {
    if (!partnerPickReq) return;
    setCompBusy(true);
    try {
      const res = await api.requestPartner2v2Legend(careerId, partnerPickReq);
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        await load();
        await onReloadDashboard();
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setCompBusy(false);
    }
  }

  async function handleRefreshBrawlchemistMeta() {
    setSyncingMeta(true);
    try {
      const res = await api.refreshBrawlchemistMeta(careerId);
      const diffTxt = res.changes.length > 0 ? res.changes.slice(0, 4).join(", ") : "Tiers calibrados com Brawlchemist";
      onNotify(`Meta 2v2 atualizado via Brawlchemist! ${diffTxt} • ${res.pros_shifted} pros ajustaram seus picks.`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setSyncingMeta(false);
    }
  }

  async function handleTrainComp() {
    setCompBusy(true);
    try {
      const res = await api.trainDuoComp(careerId);
      const legUp = res.legend_xp?.leveled_up
        ? ` • ${res.legend_xp.legend_name} subiu p/ Nv.${res.legend_xp.level}!`
        : "";
      onNotify(
        `Treino de Comp concluído! ${res.user_legend_2v2} + ${res.partner_legend_2v2}: +${res.comp_synergy_gain} Sinergia Comp (agora ${res.new_comp_synergy}/100) • +${res.duo_chemistry_gain} Química${legUp}`
      );
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setCompBusy(false);
    }
  }

  const md10Done = Boolean(activeDuo?.md10_completed);
  const md10Games = Number(activeDuo?.md10_games ?? 0);
  const activeComp: CompSynergyInfo | null = activeDuo?.comp || null;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
          <Users className="w-6 h-6 text-[#7ae4e7]" /> Duo Hub — Parceiro, Comp 2v2 &amp; Meta de Armas
        </h1>
        <p className="text-xs text-[#9cb5cc]">
          Defina seu pick exclusivo de 2v2, solicite o pick do seu parceiro, treine a{" "}
          <span className="text-[#ffd700]">Sinergia da Comp</span> seguindo o Meta de Armas 2v2 (S → D) e suba na MD10 / Ranked 2v2!
        </p>
      </div>

      {/* Official Camp Duo Live Interactions & Missions (MD3 0/3, Angry/Happy Camp, Title Celebration, New Comp, Test Pick!) */}
      {activeDuo && (
        <DuoInteractionsPanel
          careerId={careerId}
          interactionsData={duoInteractions}
          onResponded={async () => {
            await Promise.all([load(), onReloadDashboard()]);
          }}
          onNotify={onNotify}
          onNavigate={onNavigate}
        />
      )}

      {/* Active Duo Overview */}
      <Panel
        title="Sua Dupla 2v2 Atual"
        subtitle={
          loading
            ? "Carregando dados da sua dupla..."
            : activeDuo
              ? md10Done
                ? `Dupla Calibrada • Rank #${activeDuo.rank_2v2 ?? "-"} • Química + Sinergia de Comp somam nos jogos 2v2`
                : `Em Calibragem MD10 (${md10Games}/10) • Complete 10 jogos 2v2 para revelar o ELO Oficial no Ranking`
              : "Sem parceiro ativo"
        }
      >
        {loading ? (
          <p className="text-xs text-[#8fa9c2] py-4">Carregando sua dupla 2v2...</p>
        ) : activeDuo ? (
          <div className="space-y-4">
            <div className="grid grid-cols-1 md:grid-cols-12 gap-5 items-center">
              <div className="md:col-span-5 flex items-center gap-4">
                <LegendAvatar
                  src={activeComp?.legend_b_portrait || activeDuo.partner.legend_portrait}
                  name={activeDuo.partner_legend_2v2 || activeDuo.partner.main_legend}
                  size="lg"
                  borderColor="#ffd700"
                />
                <div>
                  <div className="text-lg text-white flex items-center gap-2 flex-wrap">
                    <button
                      type="button"
                      onClick={() => onOpenProfile?.(activeDuo.partner.id)}
                      className="hover:underline cursor-pointer text-left"
                    >
                      <PlayerNameTag
                        name={activeDuo.partner.tagged_name || activeDuo.partner.name}
                        isGoldName={Boolean(activeDuo.partner.is_gold_name)}
                        legendLevel={activeDuo.partner.main_legend_level}
                        championBadges={activeDuo.partner.champion_badges}
                        badgeSize="xs"
                      />
                    </button>
                    <OvrBadge ovr={activeDuo.partner.overall} size="sm" />
                  </div>
                  <div className="text-xs text-[#9cb5cc] mt-0.5">
                    Pick 2v2: <strong className="text-[#ffd700]">{activeDuo.partner_legend_2v2 || activeDuo.partner.main_legend}</strong>{" "}
                    • Main 1v1: {activeDuo.partner.main_legend} • {activeDuo.partner.region}
                  </div>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    <BotDiffBadge difficulty={activeDuo.partner_bot_difficulty.difficulty} />
                    {activeDuo.same_org && (
                      <span className="rounded bg-[#13384d] border border-[#38b6ff] px-2 py-0.5 text-[10px] text-[#7ae4e7] uppercase">
                        Sinergia de ORG (+2 OVR • Química Acelerada)
                      </span>
                    )}
                    {activeDuo.chemistry_bot_bonus !== 0 && (
                      <span className="text-[11px] text-[#7ae4e7]">
                        ({activeDuo.chemistry_bot_bonus > 0 ? "+" : ""}
                        {activeDuo.chemistry_bot_bonus} OVR Total)
                      </span>
                    )}
                  </div>
                </div>
              </div>

              <div className="md:col-span-4 space-y-2.5">
                <StatBar label="Química Geral da Dupla" value={activeDuo.chemistry} color="bg-[#7ae4e7]" />
                {activeComp && (
                  <StatBar
                    label={`Sinergia da Comp (${activeDuo.user_legend_2v2} + ${activeDuo.partner_legend_2v2})`}
                    value={activeComp.comp_synergy ?? 40}
                    color="bg-[#ffd700]"
                  />
                )}
                {!md10Done && (
                  <div>
                    <div className="flex justify-between text-[11px] mb-1">
                      <span className="text-[#ffd700] uppercase">Progresso MD10</span>
                      <span className="font-num text-white">{md10Games} / 10</span>
                    </div>
                    <div className="h-2 rounded-full bg-[#0e1a26] border border-[#2a4561] overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-[#f5be2c] to-[#ffd700] transition-all"
                        style={{ width: `${Math.min(100, (md10Games / 10) * 100)}%` }}
                      />
                    </div>
                  </div>
                )}
              </div>

              <div className="md:col-span-3 grid grid-cols-2 gap-2 text-center">
                <div className="rounded-lg bg-[#0f1c29] border border-[#274059] p-2.5 flex flex-col items-center justify-center">
                  {activeDuo.rank_info && (
                    <img
                      src={activeDuo.rank_info.icon_url}
                      alt={activeDuo.rank_info.tier_pt}
                      className="w-8 h-8 object-contain mb-1"
                    />
                  )}
                  <div className="text-[10px] uppercase text-[#7ae4e7]">
                    {md10Done ? "ELO 2V2" : "MD10"}
                  </div>
                  <div className="text-lg font-num text-[#ffd700]">
                    {md10Done ? activeDuo.elo_2v2 : "???"}
                  </div>
                </div>
                <div className="rounded-lg bg-[#0f1c29] border border-[#274059] p-2.5 flex flex-col items-center justify-center">
                  <div className="text-[10px] uppercase text-[#7ae4e7]">V-D</div>
                  <div className="text-lg font-num text-white">
                    {activeDuo.wins}-{activeDuo.losses}
                  </div>
                  <div className="text-[10px] text-[#8fa9c2] mt-1 font-num">
                    {md10Done ? `Rank #${activeDuo.rank_2v2 ?? "-"}` : `${10 - md10Games} rest.`}
                  </div>
                </div>
              </div>
            </div>

            <div className="rounded-lg bg-[#2a2310] border border-[#a8821d] px-3.5 py-2 text-xs text-[#f2df9f] flex items-center gap-2">
              {md10Done ? (
                <>
                  <AlertTriangle className="w-4 h-4 text-[#ffd700] shrink-0" />
                  <span>
                    Cada dupla mantém seu <strong>ELO 2v2 totalmente separado</strong>! Você pode adicionar{" "}
                    <strong>Parceiros Extras p/ Ranked 2v2</strong> sem perder o ELO do seu Duo de Camps (novas duplas começam a <strong>MD10 real no 1500</strong>).
                  </span>
                </>
              ) : (
                <>
                  <ShieldCheck className="w-4 h-4 text-[#7ae4e7] shrink-0" />
                  <span>
                    Sua dupla está na <strong>MD10 real a partir de 1500 ({md10Games}/10)</strong>! Jogue na aba <strong>Ranked</strong> ou em Camps 2v2 para revelar o ELO Oficial.
                  </span>
                </>
              )}
            </div>

            {userDuos.length > 1 && (
              <div className="pt-2 border-t border-[#243d55] space-y-2">
                <div className="text-[11px] uppercase text-[#7ae4e7] font-bold">
                  Todas as suas Duplas 2v2 com ELO Separado ({userDuos.length})
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-2.5">
                  {userDuos.map((ud) => {
                    const pid = ud.partner?.id ?? ud.partner_id;
                    const pPortrait = ud.partner?.legend_portrait ?? ud.partner_portrait;
                    const pLegend = ud.partner?.main_legend ?? "Legend";
                    const pName = ud.partner?.tagged_name || ud.partner?.name || ud.partner_name || ud.team_name;
                    return (
                    <div
                      key={ud.id}
                      className={`rounded-lg border p-2.5 flex items-center justify-between gap-2 text-xs ${
                        ud.is_camp_duo
                          ? "border-[#ffd700]/70 bg-[#211d10]"
                          : "border-[#2a4561] bg-[#0e1b28]"
                      }`}
                    >
                      <button
                        type="button"
                        onClick={() => pid && onOpenProfile?.(pid)}
                        className="flex items-center gap-2 min-w-0 text-left group cursor-pointer"
                      >
                        <LegendAvatar src={pPortrait} name={pLegend} size="xs" />
                        <div className="min-w-0">
                          <div className="text-white group-hover:text-[#ffd700] truncate font-bold">
                            {pName}
                          </div>
                          <div className="text-[10px] text-[#8fa9c2] font-num">
                            {ud.is_camp_duo ? "Duo de Camps" : "Parceiro Ranked"} • Quím {ud.chemistry} • {ud.wins}V-{ud.losses}D
                          </div>
                        </div>
                      </button>
                      <div className="text-right shrink-0 font-num">
                        <div className="text-sm text-[#ffd700] font-bold">
                          {ud.md10_completed ? ud.elo_2v2 : `MD10 ${ud.md10_games}/10`}
                        </div>
                        {!ud.is_camp_duo && pid && (
                          <button
                            type="button"
                            disabled={invitingId === pid}
                            onClick={() => handleInvite(pid, "camp")}
                            className="text-[10px] text-[#7ae4e7] hover:underline cursor-pointer"
                          >
                            Promover p/ Camps
                          </button>
                        )}
                      </div>
                    </div>
                  );
                  })}
                </div>
              </div>
            )}
          </div>
        ) : (
          <p className="text-sm text-[#8fa9c2]">Você está sem parceiro 2v2. Envie um convite abaixo!</p>
        )}
      </Panel>

      {/* NEW: Exclusive 2v2 Picks + Comp Synergy Analysis + Treino de Legends (Comp) */}
      {activeDuo && activeComp && (
        <Panel
          title="Treino de Legends (Comp 2v2) & Picks Exclusivos"
          subtitle="Seu pick de 2v2 é independente do seu main de 1v1 • Combinações de armas Meta S/A (ex: Spear + Blasters) rendem muito mais sinergia do que anti-sinergias (ex: Scythe + Rocket Lance)"
          action={
            <button
              disabled={compBusy || trainingDone || energy < 15}
              onClick={handleTrainComp}
              className="brawl-btn-gold px-4 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-45"
            >
              <Dumbbell className="w-4 h-4" />
              {trainingDone ? "Treino Diário Concluído" : "Treinar Comp (-15 Energia)"}
            </button>
          }
        >
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
            {/* Left: User 2v2 Pick + Request Partner Pick */}
            <div className="lg:col-span-6 space-y-4">
              {/* User Exclusive 2v2 Legend */}
              <div className="rounded-xl border-2 border-[#2a4b69] bg-[#0f1d2b] p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-[#7ae4e7] uppercase">1. Seu Pick Exclusivo para 2v2</span>
                  {activeDuo.user_legend_2v2_xp && (
                    <span className="text-[11px] font-num text-[#ffd700] flex items-center gap-1">
                      <Sparkles className="w-3 h-3" /> Nv. {activeDuo.user_legend_2v2_xp.level} (+
                      {activeDuo.user_legend_2v2_xp.proficiency_bonus.toFixed(2)})
                    </span>
                  )}
                </div>
                <div className="flex items-center gap-3">
                  <LegendAvatar
                    src={activeComp.legend_a_portrait}
                    name={activeComp.legend_a}
                    size="sm"
                    borderColor="#38b6ff"
                  />
                  <select
                    disabled={compBusy}
                    value={userPick2v2}
                    onChange={(e) => handleSetUser2v2Pick(e.target.value)}
                    className="flex-1 rounded-lg border-2 border-[#2a4561] bg-[#0c1622] px-3 py-2 text-xs text-white"
                  >
                    {meta.legends.map((l) => (
                      <option key={l.name} value={l.name}>
                        {l.name} ({l.weapon1} / {l.weapon2})
                      </option>
                    ))}
                  </select>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {activeComp.weapons_a.map((w) => (
                    <span
                      key={w.name}
                      className="rounded px-2 py-0.5 text-[10px] font-bold text-[#0c1622]"
                      style={{ backgroundColor: w.color }}
                    >
                      {w.name} • Tier {w.tier}
                    </span>
                  ))}
                </div>
              </div>

              {/* Request Partner Pick */}
              <div className="rounded-xl border-2 border-[#2a4b69] bg-[#0f1d2b] p-3.5 space-y-2.5">
                <div className="flex items-center justify-between">
                  <span className="text-xs text-[#ffd700] uppercase">
                    2. Solicitar Pick 2v2 para {activeDuo.partner.name}
                  </span>
                  <span className="text-[10px] text-[#8fa9c2]">Pode aceitar ou recusar</span>
                </div>
                <div className="flex items-center gap-2.5">
                  <LegendAvatar
                    src={activeComp.legend_b_portrait}
                    name={activeComp.legend_b}
                    size="sm"
                    borderColor="#ffd700"
                  />
                  <select
                    disabled={compBusy}
                    value={partnerPickReq}
                    onChange={(e) => setPartnerPickReq(e.target.value)}
                    className="flex-1 rounded-lg border-2 border-[#2a4561] bg-[#0c1622] px-3 py-2 text-xs text-white"
                  >
                    {meta.legends.map((l) => (
                      <option key={l.name} value={l.name}>
                        {l.name} ({l.weapon1} / {l.weapon2})
                      </option>
                    ))}
                  </select>
                  <button
                    disabled={compBusy || partnerPickReq === activeDuo.partner_legend_2v2}
                    onClick={handleRequestPartnerPick}
                    className="brawl-btn-blue shrink-0 px-3.5 py-2 text-xs uppercase inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
                  >
                    <Send className="w-3.5 h-3.5" /> Pedir
                  </button>
                </div>
                <div className="flex flex-wrap gap-1.5">
                  {activeComp.weapons_b.map((w) => (
                    <span
                      key={w.name}
                      className="rounded px-2 py-0.5 text-[10px] font-bold text-[#0c1622]"
                      style={{ backgroundColor: w.color }}
                    >
                      {w.name} • Tier {w.tier}
                    </span>
                  ))}
                </div>
                {previewComp && (
                  <div className="rounded-lg bg-[#16283a] border border-[#385d80] px-3 py-2 text-[11px] flex items-center justify-between gap-2">
                    <span className="text-[#c5d9eb]">
                      Prévia {previewComp.legend_a} + {previewComp.legend_b}: <strong>{previewComp.label}</strong>
                    </span>
                    <span
                      className="rounded px-2 py-0.5 text-[10px] font-num text-[#0c1622] shrink-0"
                      style={{ backgroundColor: previewComp.color }}
                    >
                      Tier {previewComp.comp_tier} ({previewComp.meta_score})
                    </span>
                  </div>
                )}
              </div>
            </div>

            {/* Right: Comp Synergy Breakdown & Saved Comps */}
            <div className="lg:col-span-6 space-y-3">
              <div className="rounded-xl border-2 border-[#355978] bg-gradient-to-br from-[#132638] to-[#0d1926] p-4 space-y-3">
                <div className="flex items-center justify-between gap-3">
                  <div>
                    <div className="text-[10px] uppercase text-[#7ae4e7]">COMP 2V2 ATIVA</div>
                    <div className="text-lg text-white uppercase brawl-shadow-sm">
                      {activeComp.legend_a} + {activeComp.legend_b}
                    </div>
                    <div className="text-xs text-[#b8cee0]">{activeComp.label}</div>
                  </div>
                  <div className="text-center shrink-0">
                    <div
                      className="w-14 h-14 rounded-xl flex flex-col items-center justify-center text-[#0c1622] shadow-lg"
                      style={{ backgroundColor: activeComp.color }}
                    >
                      <span className="text-2xl font-num leading-none">{activeComp.comp_tier}</span>
                      <span className="text-[9px] font-num uppercase">META {activeComp.meta_score}</span>
                    </div>
                  </div>
                </div>

                <StatBar
                  label={`Sinergia desta Comp (Treinos: ${activeComp.trained_sessions ?? 0} • Jogos: ${activeComp.games_played ?? 0})`}
                  value={activeComp.comp_synergy ?? 40}
                  color="bg-[#ffd700]"
                />

                <div className="space-y-1.5 text-[11px]">
                  <div className="rounded bg-[#123325] border border-[#2a7a56] px-2.5 py-1.5 text-[#88f0be]">
                    <strong>Melhor Par:</strong> {activeComp.best_pair}
                  </div>
                  <div className="rounded bg-[#2b1a1c] border border-[#6e3038] px-2.5 py-1.5 text-[#ffb3ba]">
                    <strong>Ponto Fraco:</strong> {activeComp.worst_pair}
                  </div>
                </div>

                {/* Saved / Practiced Comps for this Duo */}
                {activeDuo.saved_comps && activeDuo.saved_comps.length > 0 && (
                  <div className="pt-2 border-t border-[#243d55]">
                    <div className="text-[10px] uppercase text-[#8fa9c2] mb-1.5">
                      Comps já treinadas/jogadas com {activeDuo.partner.name}:
                    </div>
                    <div className="flex flex-wrap gap-1.5">
                      {activeDuo.saved_comps.map((sc: any) => (
                        <span
                          key={`${sc.legend_a}-${sc.legend_b}`}
                          className="rounded-lg bg-[#0d1926] border border-[#2a4661] px-2.5 py-1 text-[10px] text-white inline-flex items-center gap-1.5 font-num"
                        >
                          <span
                            className="w-2 h-2 rounded-full"
                            style={{ backgroundColor: sc.color }}
                          />
                          {sc.legend_a} + {sc.legend_b} • Sin. {sc.comp_synergy}/100
                        </span>
                      ))}
                    </div>
                  </div>
                )}
              </div>
            </div>
          </div>
        </Panel>
      )}

      {/* Official 2v2 Weapon Meta Tier List (S -> D) powered by Brawlchemist */}
      {weaponTierlist.length > 0 && (
        <Panel
          title="Meta 2v2 — Tier List Dinâmica de Armas (Brawlchemist)"
          subtitle={`${metaPatchLabel}${brawlchemistAt ? ` • Base Brawlchemist: ${brawlchemistAt.slice(0, 10)}` : ""} • Atualiza automaticamente em Patches Sazonais e altera os picks dos Pros!`}
          action={
            <button
              disabled={syncingMeta}
              onClick={handleRefreshBrawlchemistMeta}
              className="brawl-btn-blue px-3.5 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${syncingMeta ? "animate-spin" : ""}`} />
              {syncingMeta ? "Sincronizando..." : "Sincronizar Meta (Brawlchemist)"}
            </button>
          }
        >
          <div className="space-y-2">
            {weaponTierlist.map((row) => {
              const details = row.weapons_detail && row.weapons_detail.length > 0
                ? row.weapons_detail
                : row.weapons.map((w) => ({ name: w, tier: row.tier, pick_pct: 0, win_pct: 0, games: 0 }));
              return (
                <div
                  key={row.tier}
                  className="flex items-stretch rounded-lg overflow-hidden border border-[#27415a] bg-[#0e1a26]"
                >
                  <div
                    className="w-12 shrink-0 flex items-center justify-center text-lg font-num text-[#0c1622] font-bold"
                    style={{ backgroundColor: row.color }}
                  >
                    {row.tier}
                  </div>
                  <div className="flex flex-wrap items-center gap-2 p-2.5 flex-1">
                    {details.map((w) => (
                      <span
                        key={w.name}
                        className="rounded-md bg-[#16283a] border border-[#2f5170] px-2.5 py-1 text-xs text-white inline-flex items-center gap-1.5"
                      >
                        <Swords className="w-3 h-3" style={{ color: row.color }} />
                        <span>{w.name}</span>
                        {w.win_pct > 0 && (
                          <span className="text-[10px] font-num text-[#7ae4e7] border-l border-[#2a4561] pl-1.5">
                            {w.win_pct.toFixed(1)}% WR
                            {w.pick_pct > 0 ? <span className="text-[#8fa9c2]"> • {w.pick_pct.toFixed(1)}%P</span> : null}
                          </span>
                        )}
                      </span>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
          {topMetaLegends.length > 0 && (
            <div className="mt-3 pt-3 border-t border-[#243d55] flex flex-wrap items-center gap-1.5 text-[11px]">
              <span className="text-[#ffd700] uppercase mr-1">Picks dos Pros em Alta (Brawlchemist):</span>
              {topMetaLegends.map((leg) => (
                <span
                  key={leg}
                  className="rounded bg-[#132638] border border-[#2e4d6b] px-2 py-0.5 text-[#dbe9f5]"
                >
                  {leg}
                </span>
              ))}
            </div>
          )}
        </Panel>
      )}

      {/* Recruit New Partner */}
      <Panel
        title="Recrutar Novo Parceiro 2v2"
        subtitle="Trocar de parceiro inicia uma nova MD10 (0/10) • Lendas da The Originals adoram mentorar novos talentos!"
      >
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="relative flex-1 min-w-52">
            <Search className="w-4 h-4 text-[#7c97b0] absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar jogador ou lenda (ex: LDZ, eggsoup, yüz, Kyna)..."
              className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] pl-9 pr-3 py-2 text-xs text-white"
            />
          </div>
          <select
            value={region}
            onChange={(e) => setRegion(e.target.value)}
            className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
          >
            <option value="ALL">Todas Regiões</option>
            {meta.regions.map((r) => (
              <option key={r} value={r}>
                {r}
              </option>
            ))}
          </select>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {candidates.map((p) => (
            <div
              key={p.id}
              className="rounded-xl border-2 border-[#263f59] bg-[#101e2b] p-3.5 flex flex-col justify-between gap-3"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="flex items-center gap-2.5 min-w-0">
                  <LegendAvatar src={p.legend_portrait} name={p.main_legend} size="sm" />
                  <div className="min-w-0">
                    <button
                      type="button"
                      onClick={() => onOpenProfile?.(p.id)}
                      className="text-sm text-white hover:text-[#ffd700] hover:underline truncate flex items-center gap-1 cursor-pointer text-left"
                    >
                      {p.tagged_name || p.name}
                      {p.is_retired_legend ? <Crown className="w-3.5 h-3.5 text-[#ffd700] shrink-0" /> : null}
                    </button>
                    <div className="text-[11px] text-[#9cb5cc] truncate">
                      {p.main_legend} • {p.region}
                    </div>
                    <div className="text-[10px] text-[#7492ad] flex items-center gap-1.5">
                      <span>{p.org_name || "Free Agent"}</span>
                      {p.same_org && (
                        <span className="rounded bg-[#13384d] border border-[#38b6ff] px-1.5 py-0.2 text-[9px] text-[#7ae4e7] uppercase">
                          Mesma ORG (+18 Quím)
                        </span>
                      )}
                    </div>
                  </div>
                </div>
                <div className="text-right shrink-0">
                  <OvrBadge ovr={p.overall} size="sm" />
                  <div className="text-[10px] font-num text-[#8ba5bf] mt-1">POT {p.potential}</div>
                </div>
              </div>

              <div className="flex flex-wrap items-center justify-between gap-2 pt-2 border-t border-[#22384e]">
                <span className={`text-[11px] ${p.likely_accepts ? "text-[#3dd68c]" : "text-[#ff8787]"}`}>
                  Interesse: {p.interest_score}%
                </span>
                <div className="flex items-center gap-1.5">
                  <button
                    disabled={invitingId === p.id}
                    onClick={() => handleInvite(p.id, "ranked")}
                    title="Adicionar como Parceiro extra para Ranked 2v2 (ELO separado, começa MD10 no 1500)"
                    className="brawl-btn-slate px-2.5 py-1 text-[10px] uppercase cursor-pointer disabled:opacity-50"
                  >
                    + Ranked 2v2
                  </button>
                  <button
                    disabled={invitingId === p.id}
                    onClick={() => handleInvite(p.id, "camp")}
                    title="Definir como Duo Oficial para Campeonatos 2v2"
                    className="brawl-btn-blue inline-flex items-center gap-1 px-2.5 py-1 text-[10px] uppercase cursor-pointer disabled:opacity-50"
                  >
                    <Handshake className="w-3 h-3" /> Duo Camps
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      </Panel>
    </div>
  );
}
