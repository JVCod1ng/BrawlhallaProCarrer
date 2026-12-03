import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  Dumbbell,
  Handshake,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Swords,
  UsersRound,
} from "lucide-react";
import { api } from "../api/client";
import { BotDiffBadge, LegendAvatar, OvrBadge, Panel, PlayerNameTag, StatBar } from "../components/UiKit";
import type { MetaData } from "../types";

export function TrioHubPage({
  careerId,
  meta,
  onOpenProfile,
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  meta: MetaData;
  onOpenProfile?: (playerId: number) => void;
  onReloadDashboard: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [activeTrio, setActiveTrio] = useState<any>(null);
  const [userTrios, setUserTrios] = useState<any[]>([]);
  const [candidates, setCandidates] = useState<any[]>([]);
  const [region, setRegion] = useState("ALL");
  const [search, setSearch] = useState("");
  const [trainingDone, setTrainingDone] = useState(false);
  const [energy, setEnergy] = useState(100);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);

  // Two partner selection slots for forming/swapping a 3v3 Trio
  const [slot1Id, setSlot1Id] = useState<number | null>(null);
  const [slot2Id, setSlot2Id] = useState<number | null>(null);

  // Exclusive 3v3 Legend Pick selectors
  const [userLeg3, setUserLeg3] = useState("");
  const [p1Leg3, setP1Leg3] = useState("");
  const [p2Leg3, setP2Leg3] = useState("");

  async function load() {
    try {
      const res = await api.getTrioHub(careerId, {
        region: region === "ALL" ? undefined : region,
        search,
      });
      setActiveTrio(res.active_trio);
      setUserTrios(res.user_trios || []);
      setCandidates(res.candidates || []);
      setTrainingDone(Boolean(res.training_done_this_week));
      setEnergy(res.energy ?? 100);
      if (res.active_trio) {
        setUserLeg3(res.active_trio.user_legend_3v3 || "");
        setP1Leg3(res.active_trio.partner1?.legend_3v3 || res.active_trio.partner1?.main_legend || "");
        setP2Leg3(res.active_trio.partner2?.legend_3v3 || res.active_trio.partner2?.main_legend || "");
        setSlot1Id((prev) => prev ?? res.active_trio.partner1?.id ?? null);
        setSlot2Id((prev) => prev ?? res.active_trio.partner2?.id ?? null);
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

  async function handleFormTrio(role: "camp" | "ranked") {
    if (!slot1Id || !slot2Id) {
      onNotify("Selecione 2 parceiros diferentes na lista abaixo para formar o Trio 3v3!", "err");
      return;
    }
    if (slot1Id === slot2Id) {
      onNotify("Os 2 parceiros precisam ser jogadores diferentes!", "err");
      return;
    }
    setBusy(true);
    try {
      const res = await api.formUserTrio(careerId, { partner1_id: slot1Id, partner2_id: slot2Id, role });
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        await Promise.all([load(), onReloadDashboard()]);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleSwitchExistingTrio(trio: any) {
    if (!trio.partner1?.id || !trio.partner2?.id) return;
    setBusy(true);
    try {
      const res = await api.formUserTrio(careerId, {
        partner1_id: trio.partner1.id,
        partner2_id: trio.partner2.id,
        role: "camp",
      });
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted) {
        setSlot1Id(trio.partner1.id);
        setSlot2Id(trio.partner2.id);
        await Promise.all([load(), onReloadDashboard()]);
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleSetLegend(slot: "user" | "partner1" | "partner2", leg: string) {
    if (!leg) return;
    setBusy(true);
    try {
      const res = await api.setTrioLegend(careerId, slot, leg);
      onNotify(res.reason, res.accepted ? "ok" : "err");
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleTrainTrio() {
    setBusy(true);
    try {
      const res = await api.trainTrioComp(careerId);
      const legUp = res.legend_xp?.leveled_up ? ` • ${res.legend_xp.legend_name} subiu p/ Nv.${res.legend_xp.level}!` : "";
      onNotify(`Treino 3v3 concluído! +${res.chemistry_gain} Química (agora ${res.new_chemistry}/100)${legUp}`);
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  const slot1Obj = candidates.find((c) => c.id === slot1Id) || activeTrio?.partners?.find((p: any) => p.id === slot1Id);
  const slot2Obj = candidates.find((c) => c.id === slot2Id) || activeTrio?.partners?.find((p: any) => p.id === slot2Id);

  const md10Done = Boolean(activeTrio?.md10_completed);
  const md10Games = Number(activeTrio?.md10_games ?? 0);
  const comp = activeTrio?.comp;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
          <UsersRound className="w-6 h-6 text-[#7ae4e7]" /> Trio 3v3 — Esquadrão Triples &amp; Crew Battle
        </h1>
        <p className="text-xs text-[#9cb5cc]">
          Monte seu Trio oficial de <span className="text-[#ffd700]">3v3 Padrão</span> e{" "}
          <span className="text-[#d8b4fe]">3v3 Crew Battle</span>! Defina picks exclusivos de 3v3, treine a sinergia do esquadrão e dispute a fila Ranked 3v3 com MD10 real a partir de 1500!
        </p>
      </div>

      {/* Active Trio 3v3 Overview */}
      <Panel
        title="Seu Trio 3v3 Oficial (Camps Triples & Crew Battle)"
        subtitle={
          loading
            ? "Carregando dados do seu Trio 3v3..."
            : activeTrio
              ? md10Done
                ? `Trio Calibrado • Rank 3v3 #${activeTrio.rank_3v3 ?? "-"} • ELO ${activeTrio.elo_3v3}`
                : `Em Calibragem MD10 (${md10Games}/10) • Jogue 10 partidas Ranked 3v3 ou Camps 3v3 para revelar seu ELO Oficial!`
              : "Sem Trio 3v3 ativo — selecione 2 parceiros abaixo!"
        }
      >
        {loading ? (
          <p className="text-xs text-[#8fa9c2] py-4">Carregando Trio 3v3...</p>
        ) : activeTrio ? (
          <div className="space-y-5">
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
              {/* Partners Cards */}
              <div className="lg:col-span-7 grid grid-cols-1 sm:grid-cols-2 gap-3">
                {[activeTrio.partner1, activeTrio.partner2].filter(Boolean).map((pt: any, idx: number) => (
                  <div
                    key={pt.id}
                    className="rounded-xl border-2 border-[#2a4966] bg-[#0e1c29] p-3.5 flex items-center gap-3"
                  >
                    <LegendAvatar
                      src={pt.legend_portrait}
                      name={pt.legend_3v3 || pt.main_legend}
                      size="md"
                      borderColor={idx === 0 ? "#ffd700" : "#38b6ff"}
                    />
                    <div className="min-w-0 flex-1">
                      <div className="text-[10px] uppercase text-[#7ae4e7]">Parceiro #{idx + 1}</div>
                      <button
                        type="button"
                        onClick={() => onOpenProfile?.(pt.id)}
                        className="text-left hover:underline cursor-pointer"
                      >
                        <PlayerNameTag
                          name={pt.tagged_name || pt.name}
                          isGoldName={Boolean(pt.is_gold_name)}
                          legendLevel={pt.main_legend_level}
                          championBadges={pt.champion_badges}
                          badgeSize="xs"
                        />
                      </button>
                      <div className="text-[11px] text-[#9cb5cc] mt-0.5 flex items-center gap-1.5 flex-wrap">
                        <span>Pick 3v3: <strong className="text-[#ffd700]">{pt.legend_3v3}</strong></span>
                        <OvrBadge ovr={pt.overall} size="sm" />
                      </div>
                      <div className="mt-1.5 flex flex-wrap gap-1.5">
                        {pt.bot_difficulty && <BotDiffBadge difficulty={pt.bot_difficulty.difficulty} />}
                        {pt.same_org && (
                          <span className="rounded bg-[#13384d] border border-[#38b6ff] px-1.5 py-0.5 text-[9px] text-[#7ae4e7] uppercase">
                            ORG+
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>

              {/* Trio Stats Box */}
              <div className="lg:col-span-5 space-y-3">
                <div className="grid grid-cols-3 gap-2 text-center rounded-xl bg-[#0d1a26] border-2 border-[#2a4661] p-3 font-num">
                  <div>
                    <div className="text-[10px] text-[#7ae4e7] uppercase">{md10Done ? "ELO 3v3" : "MD10"}</div>
                    <div className="text-2xl text-[#ffd700]">{md10Done ? activeTrio.elo_3v3 : `${md10Games}/10`}</div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#7ae4e7] uppercase">V - D</div>
                    <div className="text-2xl text-white">
                      {activeTrio.wins}-{activeTrio.losses}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#7ae4e7] uppercase">QUÍMICA</div>
                    <div className="text-2xl text-[#3dd68c]">{activeTrio.chemistry}</div>
                  </div>
                </div>

                <StatBar label={`Química do Trio (${activeTrio.chemistry}/100)`} value={activeTrio.chemistry} color="bg-[#3dd68c]" />

                {activeTrio.full_org_trio && (
                  <div className="rounded-lg bg-[#12334a] border border-[#38b6ff] px-3 py-1.5 text-[11px] text-[#7ae4e7] flex items-center gap-1.5">
                    <Sparkles className="w-4 h-4 text-[#ffd700] shrink-0" />
                    <strong>FULL ORG TRIO!</strong> Todos os 3 jogadores são da mesma ORG (+3.2 Poder em 3v3 &amp; Crew Battle!).
                  </div>
                )}

                {!md10Done && (
                  <div className="rounded-lg bg-[#2a2310] border border-[#b0861c] px-3 py-1.5 text-[11px] text-[#f2df9f] flex items-center gap-1.5">
                    <ShieldCheck className="w-4 h-4 text-[#ffd700] shrink-0" />
                    Complete <strong>{10 - md10Games} jogo(s)</strong> na Ranked 3v3 ou Camps 3v3 para revelar o ELO Oficial!
                  </div>
                )}
              </div>
            </div>

            {/* 3v3 Comp Synergy & Exclusive 3v3 Picks */}
            {comp && (
              <div className="rounded-xl border-2 border-[#2d4e6e] bg-[#0e1c2a] p-4 space-y-4">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div className="flex items-center gap-3">
                    <div className="flex -space-x-2">
                      <LegendAvatar src={comp.legend_a_portrait} name={comp.legend_a} size="sm" borderColor="#38b6ff" />
                      <LegendAvatar src={comp.legend_b_portrait} name={comp.legend_b} size="sm" borderColor="#ffd700" />
                      <LegendAvatar src={comp.legend_c_portrait || comp.legend_b_portrait} name={comp.legend_c || "Ada"} size="sm" borderColor="#a855f7" />
                    </div>
                    <div>
                      <div className="text-sm text-white uppercase">
                        Comp 3v3: <strong className="text-[#ffd700]">{comp.legend_a} + {comp.legend_b} + {comp.legend_c}</strong>
                      </div>
                      <div className="text-[11px] text-[#9cb5cc]">{comp.label} • Melhor par: {comp.best_pair}</div>
                    </div>
                  </div>

                  <div className="flex items-center gap-2.5">
                    <span
                      className="rounded-lg px-3 py-1 text-sm font-num font-bold text-[#0c1622]"
                      style={{ backgroundColor: comp.color }}
                    >
                      Tier {comp.comp_tier} ({comp.meta_score}/100)
                    </span>
                    <button
                      type="button"
                      disabled={busy || trainingDone || energy < 15}
                      onClick={handleTrainTrio}
                      className="brawl-btn-gold px-4 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
                    >
                      <Dumbbell className="w-3.5 h-3.5" />
                      {trainingDone ? "Treino Feito Hoje" : "Treinar Comp 3v3 (-15 Energia)"}
                    </button>
                  </div>
                </div>

                {/* 3 Legend Pick Selectors */}
                <div className="grid grid-cols-1 md:grid-cols-3 gap-3 pt-2 border-t border-[#20384f]">
                  <div className="space-y-1">
                    <label className="text-[10px] uppercase text-[#7ae4e7] block">Seu Pick Exclusivo 3v3</label>
                    <div className="flex gap-1.5">
                      <select
                        value={userLeg3}
                        onChange={(e) => setUserLeg3(e.target.value)}
                        className="flex-1 rounded-lg border border-[#2d4e6e] bg-[#0a1520] px-2.5 py-1.5 text-xs text-white"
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
                        onClick={() => handleSetLegend("user", userLeg3)}
                        className="brawl-btn-blue px-3 py-1.5 text-[11px] uppercase cursor-pointer"
                      >
                        Usar
                      </button>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <label className="text-[10px] uppercase text-[#ffd700] block">
                      Pedir Pick 3v3 — {activeTrio.partner1?.name || "Parceiro 1"}
                    </label>
                    <div className="flex gap-1.5">
                      <select
                        value={p1Leg3}
                        onChange={(e) => setP1Leg3(e.target.value)}
                        className="flex-1 rounded-lg border border-[#2d4e6e] bg-[#0a1520] px-2.5 py-1.5 text-xs text-white"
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
                        onClick={() => handleSetLegend("partner1", p1Leg3)}
                        className="brawl-btn-slate px-3 py-1.5 text-[11px] uppercase cursor-pointer"
                      >
                        Pedir
                      </button>
                    </div>
                  </div>

                  <div className="space-y-1">
                    <label className="text-[10px] uppercase text-[#d8b4fe] block">
                      Pedir Pick 3v3 — {activeTrio.partner2?.name || "Parceiro 2"}
                    </label>
                    <div className="flex gap-1.5">
                      <select
                        value={p2Leg3}
                        onChange={(e) => setP2Leg3(e.target.value)}
                        className="flex-1 rounded-lg border border-[#2d4e6e] bg-[#0a1520] px-2.5 py-1.5 text-xs text-white"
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
                        onClick={() => handleSetLegend("partner2", p2Leg3)}
                        className="brawl-btn-slate px-3 py-1.5 text-[11px] uppercase cursor-pointer"
                      >
                        Pedir
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}
          </div>
        ) : (
          <p className="text-xs text-[#9cb5cc] py-3">
            Selecione 2 jogadores na seção abaixo para fundar seu primeiro Trio 3v3!
          </p>
        )}
      </Panel>

      {/* All User Trios Switcher (Separate ELOs!) */}
      {userTrios.length > 1 && (
        <Panel
          title={`Seus Trios 3v3 Ativos (${userTrios.length})`}
          subtitle="Cada combinação de Trio mantém seu próprio ELO 3v3, histórico V-D e MD10 independentes!"
        >
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {userTrios.map((tr) => (
              <div
                key={tr.id}
                className={`rounded-xl border-2 p-3 flex items-center justify-between gap-2 ${
                  tr.is_camp_trio ? "border-[#ffd700] bg-[#242010]" : "border-[#27425c] bg-[#0e1b29]"
                }`}
              >
                <div className="min-w-0">
                  <div className="text-xs text-white font-bold truncate flex items-center gap-1.5">
                    <span className="truncate">{tr.team_name}</span>
                    {tr.is_camp_trio && (
                      <span className="rounded bg-[#ffd700] text-[#0c1622] px-1.5 text-[9px] uppercase shrink-0">
                        CAMPS
                      </span>
                    )}
                  </div>
                  <div className="text-[11px] font-num text-[#9cb5cc] mt-0.5">
                    {tr.md10_completed ? (
                      <>
                        ELO <strong className="text-[#ffd700]">{tr.elo_3v3}</strong>
                      </>
                    ) : (
                      <span className="text-[#f8ce46]">MD10 {tr.md10_games}/10</span>
                    )}{" "}
                    • {tr.wins}V-{tr.losses}D • Quím {tr.chemistry}
                  </div>
                </div>
                {!tr.is_camp_trio && (
                  <button
                    type="button"
                    disabled={busy}
                    onClick={() => handleSwitchExistingTrio(tr)}
                    className="brawl-btn-slate px-2.5 py-1.5 text-[10px] uppercase shrink-0 cursor-pointer"
                  >
                    Tornar Oficial
                  </button>
                )}
              </div>
            ))}
          </div>
        </Panel>
      )}

      {/* Build / Swap Trio 3v3 Roster */}
      <Panel
        title="Montar ou Trocar Trio 3v3"
        subtitle="Escolha Parceiro #1 e Parceiro #2 abaixo — membros da sua ORG, seu Duo Oficial e Amigos aceitam muito mais fácil!"
      >
        {/* Selected Pair Staging Bar */}
        <div className="rounded-xl border-2 border-[#355a7c] bg-[#0d1c2b] p-4 mb-4 flex flex-wrap items-center justify-between gap-4">
          <div className="flex flex-wrap items-center gap-4">
            <div className="rounded-lg bg-[#14283c] border border-[#ffd700]/60 px-3 py-2 min-w-44">
              <div className="text-[10px] uppercase text-[#ffd700]">Vaga Parceiro #1</div>
              <div className="text-xs text-white font-bold mt-0.5 truncate">
                {slot1Obj ? slot1Obj.tagged_name || slot1Obj.name : "Selecione abaixo..."}
              </div>
            </div>
            <div className="rounded-lg bg-[#14283c] border border-[#38b6ff]/60 px-3 py-2 min-w-44">
              <div className="text-[10px] uppercase text-[#7ae4e7]">Vaga Parceiro #2</div>
              <div className="text-xs text-white font-bold mt-0.5 truncate">
                {slot2Obj ? slot2Obj.tagged_name || slot2Obj.name : "Selecione abaixo..."}
              </div>
            </div>
          </div>

          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              disabled={busy || !slot1Id || !slot2Id}
              onClick={() => handleFormTrio("camp")}
              className="brawl-btn-gold px-4 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
            >
              <Send className="w-3.5 h-3.5" /> Formar Trio Oficial (Camps)
            </button>
            <button
              type="button"
              disabled={busy || !slot1Id || !slot2Id}
              onClick={() => handleFormTrio("ranked")}
              className="brawl-btn-blue px-4 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
            >
              <Swords className="w-3.5 h-3.5" /> Trio Secundário (Ranked 3v3)
            </button>
          </div>
        </div>

        {/* Filter Bar */}
        <div className="flex flex-wrap gap-3 mb-4">
          <div className="relative flex-1 min-w-48">
            <Search className="w-4 h-4 text-[#7c97b0] absolute left-3 top-2.5" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar jogador ou lenda..."
              className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] pl-9 pr-3 py-2 text-xs text-white focus:border-[#38b6ff] focus:outline-none"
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

        {/* Candidates Grid */}
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3 max-h-[520px] overflow-y-auto pr-1">
          {candidates.map((c) => {
            const isS1 = slot1Id === c.id;
            const isS2 = slot2Id === c.id;
            return (
              <div
                key={c.id}
                className={`rounded-xl border-2 p-3 flex flex-col justify-between gap-2.5 ${
                  isS1
                    ? "border-[#ffd700] bg-[#242010]"
                    : isS2
                      ? "border-[#38b6ff] bg-[#10263a]"
                      : "border-[#253f59] bg-[#0e1a27]"
                }`}
              >
                <div className="flex items-center justify-between gap-2 min-w-0">
                  <div className="flex items-center gap-2.5 min-w-0 flex-1 overflow-hidden">
                    <LegendAvatar src={c.legend_portrait} name={c.main_legend} size="sm" />
                    <div className="min-w-0 flex-1 overflow-hidden">
                      <button
                        type="button"
                        onClick={() => onOpenProfile?.(c.id)}
                        className="text-left hover:underline cursor-pointer block max-w-full truncate"
                      >
                        <PlayerNameTag
                          name={c.tagged_name || c.name}
                          isGoldName={Boolean(c.is_gold_name)}
                          legendLevel={c.main_legend_level}
                          championBadges={c.champion_badges}
                          badgeSize="xs"
                          className="truncate max-w-full"
                        />
                      </button>
                      <div className="text-[10px] text-[#9cb5cc] flex items-center gap-1.5 flex-wrap">
                        <span>{c.main_legend}</span>
                        <span className="text-[#7ae4e7] font-num">• {c.region}</span>
                        {c.same_org && <span className="text-[#38b6ff] font-bold">• ORG</span>}
                        {c.is_camp_duo && <span className="text-[#ffd700] font-bold">• SEU DUO</span>}
                        {c.is_friend && <span className="text-[#3dd68c] font-bold">• AMIGO</span>}
                      </div>
                    </div>
                  </div>
                  <OvrBadge ovr={c.overall} size="sm" />
                </div>

                <div className="flex items-center justify-between gap-1.5 text-[10px]">
                  <span className="text-[#9cb5cc] font-num">
                    Interesse:{" "}
                    <strong className={c.likely_accepts ? "text-[#3dd68c]" : "text-[#ff8787]"}>
                      {c.interest_score}%
                    </strong>
                  </span>
                  <div className="flex gap-1.5">
                    <button
                      type="button"
                      onClick={() => {
                        if (slot2Id === c.id) setSlot2Id(null);
                        setSlot1Id(isS1 ? null : c.id);
                      }}
                      className={`rounded px-2 py-1 uppercase cursor-pointer border text-[10px] inline-flex items-center gap-1 ${
                        isS1
                          ? "bg-[#ffd700] text-[#0c1622] border-[#ffd700] font-bold"
                          : "bg-[#142536] text-[#ffd700] border-[#4c451e] hover:border-[#ffd700]"
                      }`}
                    >
                      {isS1 ? <CheckCircle2 className="w-3 h-3" /> : <Handshake className="w-3 h-3" />} Vaga #1
                    </button>
                    <button
                      type="button"
                      onClick={() => {
                        if (slot1Id === c.id) setSlot1Id(null);
                        setSlot2Id(isS2 ? null : c.id);
                      }}
                      className={`rounded px-2 py-1 uppercase cursor-pointer border text-[10px] inline-flex items-center gap-1 ${
                        isS2
                          ? "bg-[#38b6ff] text-[#0c1622] border-[#38b6ff] font-bold"
                          : "bg-[#142536] text-[#7ae4e7] border-[#264a6b] hover:border-[#38b6ff]"
                      }`}
                    >
                      {isS2 ? <CheckCircle2 className="w-3 h-3" /> : <Handshake className="w-3 h-3" />} Vaga #2
                    </button>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      </Panel>
    </div>
  );
}
