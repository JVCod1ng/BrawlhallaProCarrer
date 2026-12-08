import React, { useEffect, useRef, useState } from "react";
import {
  ArrowLeft,
  Award,
  Building2,
  Check,
  Coins,
  Crown,
  Flame,
  Heart,
  Lock,
  Medal,
  MessageCircle,
  ShieldCheck,
  ShoppingBag,
  Sparkles,
  Swords,
  Terminal,
  Trophy,
  UserCheck,
  UserMinus,
  UserPlus,
  Users,
  X,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { ProfilePicksSection } from "../components/ProfilePicksSection";
import { SkinsStoreSection } from "../components/SkinsStoreSection";
import { LegendAvatar, OvrBadge, Panel, PlayerNameTag, RankBanner, StatBar } from "../components/UiKit";
import { ZattanaChatModal } from "../components/ZattanaChatModal";
import type { MetaData } from "../types";

function TrophyMedallion({ iconKind, placement }: { iconKind: string; placement: number }) {
  const styles: Record<string, { bg: string; border: string; iconColor: string; label: string }> = {
    bcx_gold: {
      bg: "from-[#4a3704] via-[#2b1f02] to-[#1a1302]",
      border: "border-[#ffd700]",
      iconColor: "text-[#ffd700]",
      label: "BCX",
    },
    bcx_podium: {
      bg: "from-[#3a2c12] to-[#1c160b]",
      border: "border-[#f59e0b]",
      iconColor: "text-[#fbbf24]",
      label: "BCX",
    },
    midseason_gold: {
      bg: "from-[#0b394a] via-[#0d2738] to-[#0a1926]",
      border: "border-[#38e8ff]",
      iconColor: "text-[#38e8ff]",
      label: "LAN",
    },
    midseason_podium: {
      bg: "from-[#122e42] to-[#0c1c29]",
      border: "border-[#38b6ff]",
      iconColor: "text-[#7ae4e7]",
      label: "LAN",
    },
    seasonal_gold: {
      bg: "from-[#38204a] via-[#221433] to-[#130d21]",
      border: "border-[#c084fc]",
      iconColor: "text-[#f8ce46]",
      label: "PRO",
    },
    seasonal_podium: {
      bg: "from-[#271b38] to-[#141024]",
      border: "border-[#8b5cf6]",
      iconColor: "text-[#d8b4fe]",
      label: "PRO",
    },
    community_gold: {
      bg: "from-[#123828] to-[#0c2119]",
      border: "border-[#34d399]",
      iconColor: "text-[#6ee7b7]",
      label: "CUP",
    },
    community_podium: {
      bg: "from-[#1a2c3d] to-[#101c29]",
      border: "border-[#3b5b7a]",
      iconColor: "text-[#9cb5cc]",
      label: "CUP",
    },
  };
  const st = styles[iconKind] || styles.community_podium;
  const IconComp = placement === 1 ? Trophy : placement === 2 ? Award : Medal;

  return (
    <div
      className={`w-12 h-12 rounded-xl border-2 bg-gradient-to-b ${st.bg} ${st.border} flex flex-col items-center justify-center shrink-0 shadow-lg`}
    >
      <IconComp className={`w-5 h-5 ${st.iconColor}`} />
      <span className="text-[9px] font-num font-bold text-white leading-none mt-0.5">
        #{placement} {st.label}
      </span>
    </div>
  );
}

export function PlayerProfilePage({
  careerId,
  playerId,
  meta,
  initialSubTab = "overview",
  onBack,
  onOpenPlayerProfile,
  onOpenMatchday,
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  playerId: number;
  meta: MetaData;
  initialSubTab?: "overview" | "picks" | "skins";
  onBack: () => void;
  onOpenPlayerProfile: (pid: number) => void;
  onOpenMatchday: (seriesId: number) => void;
  onReloadDashboard: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [zattanaChatOpen, setZattanaChatOpen] = useState(false);
  const [profileTab, setProfileTab] = useState<"overview" | "picks" | "skins">(initialSubTab);
  const [skinsLegendFilter, setSkinsLegendFilter] = useState("");
  const [secretConfirmInfo, setSecretConfirmInfo] = useState<{
    name: string;
    portrait: string;
    newlyActivated: boolean;
    characterKey: string;
  } | null>(null);
  const [regenFoundInfo, setRegenFoundInfo] = useState<{
    name: string;
    region: string;
    portrait: string;
    legend: string;
  } | null>(null);

  useEffect(() => {
    setProfileTab(initialSubTab);
  }, [initialSubTab, playerId]);

  // Secret HackTools (on own avatar 7x) OR Secret Protocol Easter Egg (on 4nto's avatar 7x!)
  const secretClickCount = useRef(0);
  const secretClickTimer = useRef<any>(null);
  const [hackOpen, setHackOpen] = useState(false);
  const [hkOverall, setHkOverall] = useState(90);
  const [hkPotential, setHkPotential] = useState(99);
  const [hkElo1v1, setHkElo1v1] = useState(2500);
  const [hkElo2v2, setHkElo2v2] = useState(2500);
  const [hkWins1v1, setHkWins1v1] = useState(100);
  const [hkLegendLv, setHkLegendLv] = useState(100);
  const [hkCash, setHkCash] = useState(100000);
  const [hkFanbase, setHkFanbase] = useState(50000);
  const [hkEnergy, setHkEnergy] = useState(100);
  const [hkRep, setHkRep] = useState(90);

  async function handleSecretAvatarClick() {
    if (!data?.player) return;
    if (secretClickTimer.current) clearTimeout(secretClickTimer.current);
    secretClickCount.current += 1;
    if (secretClickCount.current >= 7) {
      secretClickCount.current = 0;
      if (data.player.is_user) {
        const p = data.player;
        const cs = data.career_stats || {};
        const firstDuo = data.duos?.[0];
        setHkOverall(Number(p.overall ?? 85));
        setHkPotential(Number(p.potential ?? 95));
        setHkElo1v1(Number(p.elo_1v1 ?? 2000));
        setHkElo2v2(Number(firstDuo?.elo_2v2 ?? 2000));
        setHkWins1v1(Number(p.wins_1v1 ?? 0));
        setHkLegendLv(Number(p.main_legend_level ?? 15));
        setHkCash(Math.round(Number(cs.cash ?? 0)));
        setHkFanbase(Number(cs.fanbase ?? 0));
        setHkEnergy(Number(cs.energy ?? 100));
        setHkRep(Number(cs.reputation ?? 50));
        setHackOpen(true);
        onNotify("HackTools Secreto Desbloqueado!");
      } else {
        try {
          const res = await api.unlockSecretProtocol(careerId, data.player.id);
          if (res?.activated) {
            setSecretConfirmInfo({
              name: res.name || data.player.name,
              portrait: data.player.legend_portrait,
              newlyActivated: Boolean(res.newly_activated),
              characterKey: res.character_key || "4nto",
            });
            onNotify(res.message || "✨ Protocolo Secreto ativado!");
            await load(true);
            await onReloadDashboard();
          }
        } catch {
          // Silently ignore on regular NPCs
        }
      }
      return;
    }
    secretClickTimer.current = setTimeout(() => {
      secretClickCount.current = 0;
    }, 5000);
  }

  async function handleSaveHackTools(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    try {
      const res = await api.applyHackTools(careerId, {
        overall: hkOverall,
        potential: Math.max(hkOverall, hkPotential),
        elo_1v1: hkElo1v1,
        elo_2v2: hkElo2v2,
        wins_1v1: hkWins1v1,
        main_legend_level: hkLegendLv,
        cash: hkCash,
        fanbase: hkFanbase,
        energy: hkEnergy,
        reputation: hkRep,
      });
      onNotify(res.message || "HackTools aplicado!");
      setHackOpen(false);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function load(silent = false) {
    if (!silent) setLoading(true);
    try {
      const res = await api.getPlayerProfile(careerId, playerId);
      setData(res);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      if (!silent) setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [careerId, playerId]);

  async function handleEquipTitle(titleText: string | null) {
    setBusy(true);
    try {
      const res = await api.equipTitle(careerId, titleText);
      onNotify(res.message);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleAddFriend() {
    setBusy(true);
    try {
      const res: any = await api.addFriend(careerId, playerId);
      onNotify(res.reason, res.accepted ? "ok" : "err");
      if (res.accepted && res.found_regen && data?.player) {
        setRegenFoundInfo({
          name: data.player.name,
          region: data.player.region,
          portrait: data.player.legend_portrait,
          legend: data.player.main_legend,
        });
      }
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleRemoveFriend() {
    setBusy(true);
    try {
      await api.removeFriend(careerId, playerId);
      onNotify("Jogador removido da sua lista de amigos.");
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleInviteDuo(role: "camp" | "ranked") {
    setBusy(true);
    try {
      const res = await api.inviteDuo(careerId, playerId, role);
      onNotify(res.reason, res.accepted ? "ok" : "err");
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleInviteOrg() {
    setBusy(true);
    try {
      const res = await api.signOrgPlayer(careerId, {
        target_player_id: playerId,
        prize_cut_pct: 15,
        weeks_total: 16,
      });
      onNotify(res.reason, res.accepted ? "ok" : "err");
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handlePlay2v2Now() {
    setBusy(true);
    try {
      const res = await api.play2v2WithFriend(careerId, playerId);
      await onReloadDashboard();
      onOpenMatchday(res.series_id);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !data) {
    return <div className="p-10 text-center text-[#8fa9c2]">Carregando Perfil do Jogador...</div>;
  }

  const {
    player: p,
    skins_summary: skinsSummary,
    duos = [],
    trophies = [],
    official_titles = [],
    legend_mastery = [],
    recent_matches = [],
    relationship: rel,
    secret_relationship: secretRel,
    partner_romance: partnerRomance,
    rivalry_h2h: rivalryH2h,
    rivalries = [],
  } = data;

  return (
    <div className="space-y-6">
      {/* Top Navigation */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          onClick={onBack}
          className="brawl-btn-slate px-3.5 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer"
        >
          <ArrowLeft className="w-4 h-4 text-[#7ae4e7]" /> Voltar
        </button>

        {p.is_user ? (
          <span className="rounded-lg bg-[#2c2410] border border-[#ffd700] px-3 py-1.5 text-xs text-[#ffd700] uppercase inline-flex items-center gap-1.5">
            <Crown className="w-4 h-4" /> Seu Perfil Oficial
          </span>
        ) : (
          <span className="rounded-lg bg-[#13293d] border border-[#2f5275] px-3 py-1.5 text-xs text-[#7ae4e7] uppercase">
            Perfil Competitivo • {p.region}
          </span>
        )}
      </div>

      {/* Hero Profile Banner */}
      <div className="rounded-xl border-2 border-[#35637d] bg-gradient-to-br from-[#1b3a4f] via-[#132638] to-[#0f1c2b] p-5 md:p-6 shadow-2xl">
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-center">
          {/* Avatar + Name + Equipped Title + ORG */}
          <div className="lg:col-span-7 flex flex-col sm:flex-row items-center sm:items-start gap-5">
            <div
              onClick={handleSecretAvatarClick}
              className="relative shrink-0 select-none"
            >
              <LegendAvatar
                src={p.legend_portrait}
                name={p.main_legend}
                size="xl"
                borderColor={p.is_gold_name ? "#f8ce46" : p.org_color || "#38b6ff"}
              />
              {p.main_legend_level ? (
                <span
                  className={`absolute -bottom-1.5 left-1/2 -translate-x-1/2 rounded-md px-2 py-0.5 text-[10px] font-num font-bold shadow-lg whitespace-nowrap ${
                    p.main_legend_level >= 100
                      ? "bg-[#3b2c06] border-2 border-[#f8ce46] text-[#f8ce46]"
                      : "bg-[#102438] border border-[#38b6ff] text-[#7ae4e7]"
                  }`}
                >
                  {p.main_legend} Nv.{p.main_legend_level}
                </span>
              ) : null}
            </div>

            <div className="min-w-0 flex-1 text-center sm:text-left space-y-2">
              <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2">
                <PlayerNameTag
                  name={p.tagged_name || p.name}
                  isGoldName={Boolean(p.is_gold_name)}
                  legendLevel={p.main_legend_level}
                  championBadges={p.champion_badges}
                  isRetired={Boolean(p.is_retired_legend)}
                  badgeSize="md"
                  className="text-2xl uppercase brawl-shadow"
                />
                <OvrBadge ovr={p.overall} />
                <span className="text-xs font-num text-[#9cb5cc]">POT {p.potential}</span>
              </div>

              {/* Equipped Official Brawlhalla Circuit Title */}
              {p.equipped_title ? (
                <div className="inline-flex items-center gap-1.5 rounded-lg bg-gradient-to-r from-[#3b2c06] via-[#2b2006] to-[#1a1508] border border-[#f8ce46] px-3 py-1 text-xs uppercase tracking-wider text-[#f8ce46] font-bold shadow">
                  <Sparkles className="w-3.5 h-3.5 text-[#ffd700]" />
                  {p.equipped_title}
                </div>
              ) : p.is_user ? (
                <div className="text-[11px] text-[#8ba5bf] italic">
                  Nenhum Título Oficial equipado — conquiste Top 8 em Camps Oficiais para equipar abaixo!
                </div>
              ) : null}

              <div className="flex flex-wrap items-center justify-center sm:justify-start gap-2 text-xs">
                {(() => {
                  const rawHex = (p.org_color || "#7ae4e7").replace("#", "");
                  let isDarkHex = false;
                  if (rawHex.length === 6) {
                    const r = parseInt(rawHex.slice(0, 2), 16);
                    const g = parseInt(rawHex.slice(2, 4), 16);
                    const b = parseInt(rawHex.slice(4, 6), 16);
                    isDarkHex = (0.299 * r + 0.587 * g + 0.114 * b) < 95;
                  }
                  return (
                    <span
                      className="rounded-md bg-[#0e1b28] border border-[#2c4a66] px-2.5 py-1 font-bold inline-flex items-center gap-1.5"
                      style={{ color: isDarkHex ? "#e6f2ff" : p.org_color || "#7ae4e7" }}
                    >
                      <span
                        className="w-2.5 h-2.5 rounded-full border border-white/40 shrink-0"
                        style={{ backgroundColor: p.org_color || "#7ae4e7" }}
                      />
                      {p.org_name || "Free Agent"}
                    </span>
                  );
                })()}
                <span className="rounded-md bg-[#0e1b28] border border-[#2c4a66] px-2.5 py-1 text-[#7ae4e7] font-num">
                  Servidor: {p.region}
                  {p.bootcamp_region && p.bootcamp_weeks_remaining > 0 ? ` (Bootcamp ${p.bootcamp_region})` : ""}
                </span>
                <span className="rounded-md bg-[#0e1b28] border border-[#2c4a66] px-2.5 py-1 text-[#cfe4f5]">
                  {p.archetype} • {p.weapon1} / {p.weapon2}
                </span>
                <span className="rounded-md bg-[#0e1b28] border border-[#2c4a66] px-2.5 py-1 text-[#b4c8db] font-num">
                  {p.age || 19} anos
                </span>
                {p.career_phase === "prime" && (
                  <span
                    title="NO PRIME: +1.8 poder em partidas e +20% Fanbase em campeonatos!"
                    className="rounded-md bg-gradient-to-r from-[#522806] to-[#3d1706] border border-[#f59e0b] px-2.5 py-1 text-[#ffd700] font-bold uppercase"
                  >
                    🔥 NO PRIME
                  </span>
                )}
                {p.career_phase === "slump" && (
                  <span
                    title={
                      p.is_user
                        ? "EM SLUMP: Descanse no Treino ou troque sua Lenda Principal para recuperar a confiança!"
                        : "EM SLUMP: Jogador passando por uma má fase momentânea."
                    }
                    className="rounded-md bg-[#132538] border border-[#60a5fa] px-2.5 py-1 text-[#93c5fd] font-bold uppercase"
                  >
                    ❄️ EM SLUMP
                  </span>
                )}
                {p.lan_badge && (
                  <span
                    title={`Fator LAN (${p.lan_badge.value}/99): influencia performance em palcos presenciais (Midseason LAN e BCX)!`}
                    className="rounded-md bg-[#0e1b28] border border-[#355470] px-2.5 py-1 font-bold font-num inline-flex items-center gap-1"
                    style={{ color: p.lan_badge.color || "#7ae4e7" }}
                  >
                    🏟️ {p.lan_badge.label} ({p.lan_badge.value})
                  </span>
                )}
                {p.equipped_skin_name && (
                  <span
                    className={`rounded-md border px-2.5 py-1 font-bold inline-flex items-center gap-1 ${
                      p.equipped_skin_category === "metadev"
                        ? "bg-[#0b2f2e] border-teal-300 text-teal-200"
                        : p.equipped_skin_category === "mythic"
                          ? "bg-[#2c1238] border-fuchsia-400 text-fuchsia-200"
                          : p.equipped_skin_category === "battle_pass"
                            ? "bg-[#2e230d] border-amber-400 text-amber-200"
                            : "bg-[#0d283d] border-cyan-400 text-cyan-200"
                    }`}
                  >
                    <Sparkles className="w-3 h-3" />
                    {p.equipped_skin_category === "crossover"
                      ? `Crossover: ${p.equipped_skin_name}`
                      : p.equipped_skin_name}
                    {p.equipped_skin_origin ? ` (${p.equipped_skin_origin})` : ""}
                  </span>
                )}
                {partnerRomance && (
                  <button
                    type="button"
                    onClick={() => onOpenPlayerProfile(partnerRomance.player_id)}
                    className="rounded-md bg-rose-950/70 border border-rose-400/70 px-2.5 py-1 text-rose-200 font-bold inline-flex items-center gap-1.5 hover:brightness-110 cursor-pointer"
                  >
                    <Heart className="w-3 h-3 fill-rose-400 text-rose-400" /> Namorando {partnerRomance.name}
                  </button>
                )}
                {secretRel?.is_dating && (
                  <span className="rounded-md bg-rose-950/70 border border-rose-400 px-2.5 py-1 text-rose-200 font-bold inline-flex items-center gap-1.5">
                    <Heart className="w-3 h-3 fill-rose-400 text-rose-400" /> Namorada
                  </span>
                )}
                {secretRel?.secret_potential_unlocked && (
                  <span className="rounded-md bg-[#2a1c42] border border-[#c084fc] px-2.5 py-1 text-[#e9d5ff] font-bold inline-flex items-center gap-1">
                    <Sparkles className="w-3 h-3 text-[#f5b935]" />
                    {secretRel.target_overall && p.overall < secretRel.target_overall
                      ? `Potencial Oculto (${p.overall} → ${secretRel.target_overall} OVR gradual)`
                      : "Potencial Oculto (Acompanha seu OVR)"}
                  </span>
                )}
                {secretRel?.in_user_org && (
                  <span className="rounded-md bg-[#0e2e23] border border-[#10b981] px-2.5 py-1 text-[#6ee7b7] font-bold inline-flex items-center gap-1">
                    <Zap className="w-3 h-3 text-[#34d399]" /> ORG Buff: Energia +{secretRel.org_energy_bonus}/dia
                  </span>
                )}
                {secretRel?.character_key === "4nto" && (
                  <span className="rounded-md bg-[#2b143d] border border-[#ec4899]/80 px-2.5 py-1 text-pink-200 font-bold inline-flex items-center gap-1">
                    <ShieldCheck className="w-3 h-3 text-pink-400" /> Protocolo Secreto Ativo
                  </span>
                )}
              </div>

              {/* Out-of-Server Warning Banner (Bootcamp required to play together!) */}
              {!p.is_user && rel && rel.same_active_server === false && (
                <div className="mt-2 rounded-lg border border-amber-400/70 bg-amber-950/45 px-3 py-2 text-[11px] text-amber-200 flex items-start gap-2">
                  <Lock className="w-3.5 h-3.5 text-amber-400 shrink-0 mt-0.5" />
                  <span>
                    Este jogador pertence ao servidor <strong className="text-[#ffd700]">{rel.player_active_server}</strong> (você está em{" "}
                    <strong>{rel.user_active_server}</strong>). Para jogar com ele, você precisa estar lá — faça um{" "}
                    <strong>Bootcamp em {rel.player_active_server}</strong> na aba ORG!
                  </span>
                </div>
              )}

              {/* NPC Social & Competitive Action Bar */}
              {!p.is_user && rel && (
                <div className="pt-2 flex flex-wrap items-center justify-center sm:justify-start gap-2">
                  {/* Add / Remove Friend */}
                  {rel.is_friend ? (
                    <>
                      <span
                        className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1.5 text-[11px] font-bold border ${
                          rel.is_online_today
                            ? "bg-[#113627] border-[#34d399] text-[#6ee7b7]"
                            : "bg-[#1a2430] border-[#394b5e] text-[#9cb5cc]"
                        }`}
                      >
                        <span
                          className={`w-2 h-2 rounded-full ${
                            rel.is_online_today ? "bg-[#34d399] animate-pulse" : "bg-[#64748b]"
                          }`}
                        />
                        {rel.status_text} (Nv.{rel.friendship_level})
                      </span>
                      <button
                        disabled={busy}
                        onClick={handlePlay2v2Now}
                        className="brawl-btn-gold px-3 py-1.5 text-[11px] uppercase inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
                      >
                        <Swords className="w-3.5 h-3.5" /> Jogar Ranked 2v2
                      </button>
                      <button
                        disabled={busy}
                        onClick={handleRemoveFriend}
                        title="Remover amigo"
                        className="brawl-btn-slate px-2.5 py-1.5 text-[11px] text-rose-300 inline-flex items-center gap-1 cursor-pointer"
                      >
                        <UserMinus className="w-3.5 h-3.5" />
                      </button>
                    </>
                  ) : (
                    <button
                      disabled={busy}
                      onClick={handleAddFriend}
                      className="brawl-btn-blue px-3.5 py-1.5 text-[11px] uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
                    >
                      <UserPlus className="w-3.5 h-3.5" /> Adicionar Amigo (+12 Sinergia 2v2)
                    </button>
                  )}

                  {/* Form Camp Duo / Add Extra Ranked 2v2 Partner */}
                  {!rel.is_camp_duo_with_user && (
                    <button
                      disabled={busy}
                      onClick={() => handleInviteDuo("camp")}
                      className="brawl-btn-gold px-3 py-1.5 text-[11px] uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
                    >
                      <Users className="w-3.5 h-3.5" /> Formar Duo p/ Camps
                    </button>
                  )}
                  {!rel.is_ranked_partner_with_user && (
                    <button
                      disabled={busy}
                      onClick={() => handleInviteDuo("ranked")}
                      className="brawl-btn-slate px-3 py-1.5 text-[11px] uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
                    >
                      <UserCheck className="w-3.5 h-3.5 text-[#7ae4e7]" /> + Parceiro Ranked 2v2
                    </button>
                  )}

                  {/* Invite to User's ORG */}
                  {rel.user_owns_org && (
                    rel.in_user_org ? (
                      <span className="rounded-lg bg-[#123628] border border-[#34d399] px-2.5 py-1.5 text-[11px] text-[#6ee7b7] font-bold">
                        ✓ Membro da {rel.user_org_name}
                      </span>
                    ) : rel.locked_originals ? (
                      <span className="rounded-lg bg-[#33290e] border border-[#e0a518] px-2.5 py-1.5 text-[11px] text-[#ffd700] inline-flex items-center gap-1">
                        <Lock className="w-3.5 h-3.5" /> The Originals (Intransferível)
                      </span>
                    ) : (
                      <button
                        disabled={busy}
                        onClick={handleInviteOrg}
                        className="brawl-btn-slate border-[#ffd700] px-3 py-1.5 text-[11px] uppercase text-[#ffd700] inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
                      >
                        <Building2 className="w-3.5 h-3.5" /> Convidar p/ ORG (USD {Math.round(rel.org_total_upfront).toLocaleString()})
                      </button>
                    )
                  )}

                  {/* Secret Character Chat (Zattana / Unlocked Secret Protocol — Powered with Gemini!) */}
                  {secretRel?.can_chat && (
                    <button
                      type="button"
                      onClick={() => setZattanaChatOpen(true)}
                      className="rounded-lg bg-gradient-to-r from-[#9333ea] to-[#ec4899] hover:brightness-110 border border-pink-300/40 px-3.5 py-1.5 text-[11px] font-bold uppercase text-white inline-flex items-center gap-1.5 cursor-pointer shadow-lg transition"
                    >
                      <MessageCircle className="w-3.5 h-3.5" />
                      {secretRel.is_dating ? "Chat 💖 (Gemini)" : "Conversar (Gemini ✨)"}
                      {(secretRel.unread_count ?? 0) > 0 && (
                        <span className="ml-0.5 rounded-full bg-white text-[#9333ea] px-1.5 py-[1px] text-[10px] font-num font-extrabold">
                          {secretRel.unread_count}
                        </span>
                      )}
                    </button>
                  )}
                </div>
              )}
            </div>
          </div>

          {/* Right: Rank Banner + Core KPIs */}
          <div className="lg:col-span-5 flex flex-col sm:flex-row items-center gap-4">
            <div className="shrink-0 flex flex-col items-center">
              <RankBanner rankInfo={p.rank_info} />
              <div className="text-xs uppercase text-white mt-1 brawl-shadow-sm">
                {p.is_user && !p.md10_1v1_completed
                  ? `MD10 1v1 (${p.md10_1v1_games}/10)`
                  : `${p.rank_info?.tier_pt || ""} ${p.rank_info?.sub_roman || ""}`.trim()}
              </div>
            </div>

            <div className="flex-1 w-full grid grid-cols-2 gap-2.5 font-num">
              <div className="rounded-lg bg-[#0c1824] border border-[#2a4561] p-2.5">
                <div className="text-[10px] text-[#7ae4e7] uppercase">ELO 1v1 / Peak</div>
                <div className="text-lg text-[#ffd700] font-bold">
                  {p.elo_1v1} <span className="text-xs text-[#7c97b0]">/ {p.peak_elo_1v1}</span>
                </div>
                <div className="text-[10px] text-[#9cb5cc]">
                  {p.wins_1v1}V-{p.losses_1v1}D ({p.winrate_1v1}%)
                </div>
              </div>

              <div className="rounded-lg bg-[#0c1824] border border-[#2a4561] p-2.5">
                <div className="text-[10px] text-[#7ae4e7] uppercase">Top Atual</div>
                <div className="text-lg text-white font-bold">#{p.regional_rank_1v1} {p.region}</div>
                <div className="text-[10px] text-[#9cb5cc]">Global #{p.global_rank_1v1}</div>
              </div>

              <div className="rounded-lg bg-[#0c1824] border border-[#6e3cb8] p-2.5">
                <div className="text-[10px] text-[#d8b4fe] uppercase flex items-center gap-1">
                  <Flame className="w-3 h-3" /> Power Ranking
                </div>
                <div className="text-lg text-[#d8b4fe] font-bold">{Math.round(p.pr_score_1v1)} pts</div>
                <div className="text-[10px] text-[#b4a0d6]">PR #{p.pr_rank_region_1v1} {p.region}</div>
              </div>

              <div className="rounded-lg bg-[#0c1824] border border-[#2fa36b] p-2.5">
                <div className="text-[10px] text-[#73e6b3] uppercase flex items-center gap-1">
                  <Coins className="w-3 h-3" /> Earnings
                </div>
                <div className="text-lg text-[#3dd68c] font-bold">USD {Math.round(p.earnings || 0).toLocaleString("en-US")}</div>
                <div className="text-[10px] text-[#9cb5cc]">
                  {p.titles_1v1 + p.titles_2v2} Título(s) ({p.titles_1v1} / {p.titles_2v2})
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* User Profile Sub-Tabs: Overview | Visual Picks | Crossovers & Skins Store */}
      {p.is_user && (
        <div className="flex flex-wrap items-center gap-2 rounded-xl border-2 border-[#294563] bg-[#0f1c2a] p-1.5">
          <button
            type="button"
            onClick={() => setProfileTab("overview")}
            className={`flex-1 min-w-[160px] rounded-lg px-3.5 py-2.5 text-xs font-bold uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer transition ${
              profileTab === "overview"
                ? "bg-gradient-to-r from-[#d97706] to-[#f59e0b] text-[#09121c] shadow"
                : "text-[#9cb5cc] hover:text-white hover:bg-[#17293c]"
            }`}
          >
            <Trophy className="w-4 h-4" /> Visão Geral &amp; Troféus
          </button>
          <button
            type="button"
            onClick={() => setProfileTab("picks")}
            className={`flex-1 min-w-[180px] rounded-lg px-3.5 py-2.5 text-xs font-bold uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer transition ${
              profileTab === "picks"
                ? "bg-gradient-to-r from-[#0284c7] to-[#38bdf8] text-[#061421] shadow"
                : "text-[#9cb5cc] hover:text-white hover:bg-[#17293c]"
            }`}
          >
            <Swords className="w-4 h-4" /> Meus Picks ({p.main_legend} / {p.secondary_legend})
          </button>
          <button
            type="button"
            onClick={() => setProfileTab("skins")}
            className={`flex-1 min-w-[200px] rounded-lg px-3.5 py-2.5 text-xs font-bold uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer transition ${
              profileTab === "skins"
                ? "bg-gradient-to-r from-[#7c3aed] to-[#ec4899] text-white shadow"
                : "text-[#9cb5cc] hover:text-white hover:bg-[#17293c]"
            }`}
          >
            <ShoppingBag className="w-4 h-4" /> Loja de Skins &amp; Crossovers
            {skinsSummary && (
              <span
                className={`ml-1 rounded-full px-2 py-0.5 text-[10px] font-num font-extrabold ${
                  profileTab === "skins"
                    ? "bg-white/20 text-white"
                    : skinsSummary.unlocked_skins_count > 0
                      ? "bg-[#123828] border border-[#34d399] text-[#6ee7b7]"
                      : "bg-[#1a2b3d] text-[#7ae4e7]"
                }`}
              >
                {skinsSummary.unlocked_skins_count > 0
                  ? `${skinsSummary.unlocked_skins_count} Nv.50+`
                  : `${skinsSummary.total_skins}`}
              </span>
            )}
          </button>
        </div>
      )}

      {/* User Visual Legend Picks Tab */}
      {p.is_user && profileTab === "picks" && (
        <ProfilePicksSection
          careerId={careerId}
          meta={meta}
          currentMain={p.main_legend}
          currentSecondary={p.secondary_legend}
          equippedSkinPortrait={p.legend_portrait}
          equippedSkinName={p.equipped_skin_name}
          legendLevels={skinsSummary?.legend_levels || {}}
          onSaved={async () => {
            await load(true);
            await onReloadDashboard();
          }}
          onOpenSkinsForLegend={(legName) => {
            setSkinsLegendFilter(legName);
            setProfileTab("skins");
          }}
          onNotify={onNotify}
        />
      )}

      {/* User Crossovers & Skins Store Tab (directly inside Player Profile!) */}
      {p.is_user && profileTab === "skins" && (
        <SkinsStoreSection
          careerId={careerId}
          initialLegendFilter={skinsLegendFilter}
          onReloadDashboard={async () => {
            await load(true);
            await onReloadDashboard();
          }}
          onNotify={onNotify}
        />
      )}

      {/* Main Content Grid: Official Titles + Trophies + Duos + Attributes */}
      {(!p.is_user || profileTab === "overview") && (
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
        {/* Left 7 cols: Official Titles & Trophy Cabinet */}
        <div className="lg:col-span-7 space-y-6">
          {/* Semi-Annual Top 20 HLTV Awards Strip */}
          {Array.isArray(data?.hltv_awards) && data.hltv_awards.length > 0 && (
            <Panel
              title={`Prêmios Top 20 Semestral • HLTV (${data.hltv_awards.length})`}
              subtitle="Honrarias semestrais conquistadas com base em torneios, Peak ELO e consistência"
            >
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {data.hltv_awards.map((aw: any) => (
                  <div
                    key={aw.id}
                    className="rounded-xl border-2 p-3 flex items-center justify-between gap-2.5 bg-[#101c2a]"
                    style={{ borderColor: aw.color_hex || "#ffd700" }}
                  >
                    <div className="min-w-0">
                      <div
                        className="text-xs font-bold uppercase tracking-wide flex items-center gap-1.5"
                        style={{ color: aw.color_hex || "#ffd700" }}
                      >
                        <Trophy className="w-3.5 h-3.5 shrink-0" />
                        <span className="truncate">{aw.badge_label}</span>
                      </div>
                      <div className="text-[10px] text-[#9cb5cc] mt-0.5 truncate" title={aw.highlight_text}>
                        {aw.highlight_text}
                      </div>
                    </div>
                    <div className="shrink-0 rounded-lg bg-[#0a131d] border border-[#2d4c6b] px-2.5 py-1 text-center font-num">
                      <div className="text-[9px] text-[#7ae4e7] uppercase">Rating</div>
                      <div className="text-sm font-bold text-[#ffd700]">{Number(aw.rating_score || 1).toFixed(2)}</div>
                    </div>
                  </div>
                ))}
              </div>
            </Panel>
          )}

          {/* Official Brawlhalla Circuit Titles */}
          <Panel
            title={`Títulos Oficiais do Circuito (${official_titles.length})`}
            subtitle={
              p.is_user
                ? "Conquistados exclusivamente em Camps Oficiais (Seasonals, Midseason LAN e BCX). Clique para equipar no seu perfil!"
                : "Títulos oficiais conquistados em campeonatos do circuito oficial do Brawlhalla."
            }
          >
            {official_titles.length === 0 ? (
              <div className="rounded-lg bg-[#0f1c29] border border-[#233a50] p-4 text-xs text-[#8ba5bf] text-center">
                Nenhum Título Oficial desbloqueado ainda. Chegue ao <strong>Top 8</strong> em Seasonals/Midseason (Winner #1, Finalist #2–#8) ou <strong>Top 32 na BCX</strong> (World Champion #1, Finalist #2–#32)!
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                {official_titles.map((ot: any) => {
                  const isEquipped = p.equipped_title === ot.title_text;
                  return (
                    <div
                      key={ot.id}
                      className={`rounded-xl border-2 p-3 flex items-center justify-between gap-2.5 transition ${
                        isEquipped
                          ? "border-[#ffd700] bg-[#2a220c]"
                          : "border-[#253d56] bg-[#0f1c29]"
                      }`}
                    >
                      <div className="min-w-0">
                        <div
                          className="text-xs font-bold uppercase tracking-wide flex items-center gap-1.5"
                          style={{ color: ot.color_hex || "#f8ce46" }}
                        >
                          <Sparkles className="w-3.5 h-3.5 shrink-0" />
                          <span className="truncate">{ot.title_text}</span>
                        </div>
                        <div className="text-[10px] text-[#8ba5bf] mt-0.5 truncate">
                          #{ot.placement} • {ot.tournament_name} ({ot.mode.toUpperCase()})
                        </div>
                      </div>
                      {p.is_user && (
                        <button
                          disabled={busy}
                          onClick={() => handleEquipTitle(isEquipped ? null : ot.title_text)}
                          className={`shrink-0 px-2.5 py-1 rounded text-[10px] uppercase font-bold cursor-pointer transition ${
                            isEquipped
                              ? "bg-[#123828] border border-[#34d399] text-[#6ee7b7] hover:bg-[#3d1c24] hover:border-[#e5484d] hover:text-[#ff9aa6]"
                              : "brawl-btn-gold"
                          }`}
                        >
                          {isEquipped ? (
                            <span className="inline-flex items-center gap-1">
                              <Check className="w-3 h-3" /> Equipado
                            </span>
                          ) : (
                            "Equipar"
                          )}
                        </button>
                      )}
                    </div>
                  );
                })}
              </div>
            )}
          </Panel>

          {/* Trophy Cabinet with Custom Tier Icons */}
          <Panel
            title={`Sala de Troféus (${trophies.length})`}
            subtitle="Pódios conquistados em campeonatos 1v1 e 2v2 (Ouro, Prata e Bronze)"
          >
            {trophies.length === 0 ? (
              <div className="rounded-lg bg-[#0f1c29] border border-[#233a50] p-4 text-xs text-[#8ba5bf] text-center">
                Nenhum troféu conquistado na carreira ainda. Dispute campeonatos para subir ao pódio!
              </div>
            ) : (
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 max-h-[380px] overflow-y-auto pr-1">
                {trophies.map((tr: any) => (
                  <div
                    key={tr.id}
                    className="rounded-xl border border-[#28445f] bg-[#0e1b28] p-3 flex items-center gap-3"
                  >
                    <TrophyMedallion iconKind={tr.icon_kind} placement={tr.placement} />
                    <div className="min-w-0 flex-1">
                      <div className="text-xs text-white font-bold truncate" title={tr.tournament_name}>
                        {tr.tournament_name}
                      </div>
                      <div className="text-[10px] text-[#7ae4e7] font-num mt-0.5">
                        {tr.placement}º Lugar • {String(tr.mode).toUpperCase()} • {tr.event_date}
                      </div>
                      <div className="text-[10px] text-[#9cb5cc] mt-0.5 flex items-center justify-between gap-2">
                        <span className="truncate">{tr.partner_name ? `c/ ${tr.partner_name}` : tr.tier.toUpperCase()}</span>
                        {tr.prize_won > 0 && (
                          <span className="text-[#3dd68c] font-num shrink-0">+USD {Math.round(tr.prize_won).toLocaleString()}</span>
                        )}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>
        </div>

        {/* Right 5 cols: Active 2v2 Duos + Attributes + Legend Mastery + Recent Matches */}
        <div className="lg:col-span-5 space-y-6">
          {/* Active 2v2 Duos */}
          <Panel
            title={`Duplas 2v2 Ativas (${duos.length})`}
            subtitle="Cada dupla mantém seu próprio ELO 2v2 e histórico independentes"
          >
            {duos.length === 0 ? (
              <p className="text-xs text-[#8ba5bf]">Nenhuma dupla 2v2 ativa no momento.</p>
            ) : (
              <div className="space-y-2.5">
                {duos.map((d: any) => (
                  <div
                    key={d.id}
                    className={`rounded-xl border-2 p-3 flex items-center justify-between gap-2.5 ${
                      d.is_camp_duo ? "border-[#ffd700]/70 bg-[#1e1d12]" : "border-[#263f59] bg-[#0f1c29]"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <LegendAvatar src={d.partner_portrait} name={d.partner_legend} size="sm" />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <button
                            onClick={() => onOpenPlayerProfile(d.partner_id)}
                            className="text-xs text-white hover:text-[#ffd700] hover:underline font-bold truncate cursor-pointer"
                          >
                            c/ {d.partner_tagged_name || d.partner_name}
                          </button>
                          {d.is_camp_duo && (
                            <span className="rounded bg-[#ffd700] text-[#0c1622] px-1.5 text-[9px] font-bold uppercase">
                              CAMP DUO
                            </span>
                          )}
                          {d.same_org && (
                            <span className="rounded bg-[#13384d] border border-[#38b6ff] text-[#7ae4e7] px-1 text-[9px]">
                              ORG+
                            </span>
                          )}
                          {d.trial_status === "trial" && (
                            <span className="rounded bg-[#3b2c06] text-[#f8ce46] px-1 text-[9px] uppercase">EM TESTE</span>
                          )}
                          {d.trial_status === "official" && (
                            <span className="rounded bg-[#123828] text-[#6ee7b7] px-1 text-[9px] uppercase">OFICIAL</span>
                          )}
                        </div>
                        <div className="text-[10px] text-[#9cb5cc] font-num mt-0.5">
                          {d.wins}V-{d.losses}D • Química {d.chemistry}/100 • OVR {d.partner_overall}
                        </div>
                      </div>
                    </div>

                    <div className="text-right shrink-0 font-num">
                      {d.md10_completed ? (
                        <div className="text-sm text-[#ffd700] font-bold">{d.elo_2v2}</div>
                      ) : (
                        <div className="text-xs text-[#f8ce46] font-bold">MD10 {d.md10_games}/10</div>
                      )}
                      <div className="text-[10px] text-[#7c97b0]">Peak {d.peak_elo_2v2}</div>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </Panel>

          {/* Head-to-Head / Dynamic Rivalries Panel */}
          {!p.is_user && rivalryH2h && (
            <Panel
              title={
                rivalryH2h.is_official
                  ? `🔥 Rivalidade Oficial — ${rivalryH2h.rivalry_title || "Clássico do Circuito"}`
                  : "⚔️ Histórico Head-to-Head (Você vs Jogador)"
              }
              subtitle={
                rivalryH2h.is_official
                  ? "Pressão Clutch ativa nas partidas • Vitórias em Camps rendem +25% Fãs e +2 Reputação"
                  : "Enfrente em 3 Camps decisivos ou 6 partidas totais para oficializar uma Rivalidade"
              }
            >
              <div className="space-y-3">
                <div className="grid grid-cols-3 gap-2 text-center rounded-xl bg-[#0d1926] border border-[#29445e] p-3 font-num">
                  <div>
                    <div className="text-[10px] uppercase text-[#7ae4e7]">Suas Vitórias</div>
                    <div className="text-2xl font-bold text-[#3dd68c]">{rivalryH2h.user_wins}</div>
                  </div>
                  <div className="flex flex-col items-center justify-center">
                    <div className="text-[10px] uppercase text-[#8ba5bf]">Confrontos</div>
                    <div className="text-lg font-bold text-[#ffd700]">{rivalryH2h.meetings_total}</div>
                    <div className="text-[10px] text-[#9cb5cc]">{rivalryH2h.camp_meetings} em Camp</div>
                  </div>
                  <div>
                    <div className="text-[10px] uppercase text-[#f9a8d4]">Vitórias dele</div>
                    <div className="text-2xl font-bold text-[#ff6b81]">{rivalryH2h.opp_wins}</div>
                  </div>
                </div>
                <StatBar
                  label={`Intensidade da Rivalidade (${rivalryH2h.intensity}/100)`}
                  value={rivalryH2h.intensity || 0}
                  color={rivalryH2h.is_official ? "bg-[#f97316]" : "bg-[#38b6ff]"}
                />
              </div>
            </Panel>
          )}

          {p.is_user && Array.isArray(rivalries) && rivalries.length > 0 && (
            <Panel
              title={`⚔️ Rivalidades & Head-to-Head (${rivalries.length})`}
              subtitle="Seus maiores confrontos diretos ao longo da carreira"
            >
              <div className="space-y-2 max-h-64 overflow-y-auto pr-1">
                {rivalries.map((rv: any) => (
                  <button
                    key={rv.opponent_id}
                    type="button"
                    onClick={() => onOpenPlayerProfile(rv.opponent_id)}
                    className={`w-full text-left rounded-xl border p-2.5 flex items-center justify-between gap-2.5 cursor-pointer transition hover:brightness-110 ${
                      rv.is_official
                        ? "border-[#f97316] bg-gradient-to-r from-[#2c120e] to-[#121c2c]"
                        : "border-[#253e57] bg-[#0f1c29]"
                    }`}
                  >
                    <div className="flex items-center gap-2.5 min-w-0">
                      <LegendAvatar
                        src={rv.portrait}
                        name={rv.main_legend}
                        size="xs"
                        borderColor={rv.is_official ? "#f97316" : "#38b6ff"}
                      />
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="text-xs font-bold text-white truncate">
                            {rv.tagged_name || rv.name}
                          </span>
                          {rv.is_official && (
                            <span className="rounded bg-[#f97316] text-[#110a08] px-1.5 text-[9px] font-extrabold uppercase">
                              🔥 OFICIAL
                            </span>
                          )}
                        </div>
                        <div className="text-[10px] text-[#9cb5cc] truncate">
                          {rv.rivalry_title || `${rv.region} • ${rv.meetings_total} confrontos (${rv.camp_meetings} Camp)`}
                        </div>
                      </div>
                    </div>
                    <div className="text-right shrink-0 font-num text-xs">
                      <span className="text-[#3dd68c] font-bold">{rv.user_wins}V</span>
                      <span className="text-[#6f8ba6]"> – </span>
                      <span className="text-[#ff6b81] font-bold">{rv.opp_wins}D</span>
                    </div>
                  </button>
                ))}
              </div>
            </Panel>
          )}

          {/* Attributes & Legend Mastery */}
          <Panel title="Atributos & Lendas Principais">
            <div className="space-y-2.5">
              <StatBar label="Neutral" value={p.neutral} />
              <StatBar label="Punish" value={p.punish} />
              <StatBar label="Edgeguard" value={p.edgeguard} />
              <StatBar label="Mental" value={p.mental} />
              <StatBar label="Teamplay" value={p.teamplay} />
              <StatBar
                label={`Fator LAN (${p.lan_badge?.short || "Presencial"})`}
                value={p.lan_factor ?? 75}
                color="bg-[#f59e0b]"
              />
            </div>

            {legend_mastery.length > 0 && (
              <div className="mt-4 pt-3 border-t border-[#223950]">
                <div className="flex items-center justify-between gap-2 mb-2.5">
                  <span className="text-[10px] uppercase text-[#7ae4e7] font-bold">
                    Top {Math.min(5, legend_mastery.length)} Maestria de Lendas (XP ao vivo)
                  </span>
                  <span className="text-[10px] text-[#7c97b0]">Evolui conforme joga</span>
                </div>
                <div className="space-y-2">
                  {legend_mastery.slice(0, 6).map((lm: any, idx: number) => {
                    const isLv100 = Number(lm.level || 1) >= 100;
                    const prog = typeof lm.progress_pct === "number" ? lm.progress_pct : isLv100 ? 100 : 45;
                    const isMain = Boolean(lm.is_main || lm.legend_name === p.main_legend);
                    return (
                      <div
                        key={lm.legend_name}
                        className={`rounded-lg border px-2.5 py-2 flex items-center gap-2.5 text-xs ${
                          isMain
                            ? "bg-[#122638] border-[#38b6ff]/70"
                            : "bg-[#0d1926] border-[#253e57]"
                        }`}
                      >
                        <span className="font-num text-[10px] text-[#6f8ba6] w-4 shrink-0">#{idx + 1}</span>
                        <LegendAvatar
                          src={lm.portrait_url}
                          name={lm.legend_name}
                          size="xs"
                          borderColor={isLv100 ? "#f8ce46" : isMain ? "#38b6ff" : "#304f6b"}
                        />
                        <div className="flex-1 min-w-0">
                          <div className="flex items-center justify-between gap-2">
                            <div className="flex items-center gap-1.5 min-w-0">
                              <span className={`font-semibold truncate ${isLv100 ? "text-[#f8ce46]" : "text-white"}`}>
                                {lm.legend_name}
                              </span>
                              {isMain && (
                                <span className="rounded bg-[#38b6ff]/20 border border-[#38b6ff]/60 text-[#7ae4e7] px-1 text-[9px] uppercase shrink-0">
                                  Main
                                </span>
                              )}
                              {lm.weapon1 && lm.weapon2 && (
                                <span className="text-[10px] text-[#7c97b0] hidden sm:inline truncate">
                                  {lm.weapon1} / {lm.weapon2}
                                </span>
                              )}
                            </div>
                            <span
                              className={`font-num text-[11px] font-bold shrink-0 ${
                                isLv100 ? "text-[#f8ce46]" : "text-[#7ae4e7]"
                              }`}
                            >
                              Nv.{lm.level}
                            </span>
                          </div>
                          <div className="mt-1 flex items-center gap-2">
                            <div className="flex-1 h-1.5 rounded-full bg-[#15283a] overflow-hidden">
                              <div
                                className={`h-full rounded-full ${
                                  isLv100
                                    ? "bg-gradient-to-r from-[#f59e0b] to-[#ffd700]"
                                    : "bg-gradient-to-r from-[#38b6ff] to-[#7ae4e7]"
                                }`}
                                style={{ width: `${Math.max(4, Math.min(100, prog))}%` }}
                              />
                            </div>
                            {typeof lm.xp === "number" && lm.xp > 0 && (
                              <span className="font-num text-[9px] text-[#7c97b0] shrink-0">
                                {lm.xp.toLocaleString("pt-BR")} XP
                              </span>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })}
                </div>
              </div>
            )}
          </Panel>

          {/* Recent Matches */}
          {recent_matches.length > 0 && (
            <Panel title="Últimas Partidas">
              <div className="space-y-1.5 max-h-56 overflow-y-auto pr-1">
                {recent_matches.map((m: any) => (
                  <div
                    key={m.series_id}
                    className="rounded-lg bg-[#0f1c29] border border-[#22384e] px-3 py-2 flex items-center justify-between gap-2 text-xs"
                  >
                    <div className="min-w-0">
                      <div className="text-white truncate">vs {m.opponent_label}</div>
                      <div className="text-[10px] text-[#7c97b0] truncate">
                        {m.label} ({m.mode.toUpperCase()})
                      </div>
                    </div>
                    <span
                      className={`rounded px-2 py-0.5 font-num text-xs font-bold shrink-0 ${
                        m.won ? "bg-[#123828] text-[#6ee7b7]" : "bg-[#38161d] text-[#ff9aa6]"
                      }`}
                    >
                      {m.won ? "V" : "D"} {m.score}
                    </span>
                  </div>
                ))}
              </div>
            </Panel>
          )}
        </div>
      </div>
      )}

      {/* SECRET HACKTOOLS MODAL (Unlocked by clicking 7x on your avatar photo!) */}
      {hackOpen && p.is_user && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs">
          <div className="w-full max-w-lg rounded-2xl border-2 border-[#34d399] bg-[#091520] shadow-[0_0_40px_rgba(52,211,153,0.28)] overflow-hidden">
            <div className="flex items-center justify-between px-5 py-3.5 bg-[#0e2420] border-b border-[#1f5c4a]">
              <div className="flex items-center gap-2 text-[#6ee7b7] font-mono text-sm font-bold uppercase tracking-wider">
                <Terminal className="w-4 h-4" /> HACKTOOLS // DEV OVERRIDE
              </div>
              <button
                type="button"
                onClick={() => setHackOpen(false)}
                className="text-[#9cb5cc] hover:text-white cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <form onSubmit={handleSaveHackTools} className="p-5 space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2 text-[11px] font-mono text-[#88c4b0]">
                <span>Alvo: {p.name} ({p.main_legend})</span>
                <div className="flex gap-1.5">
                  <button
                    type="button"
                    onClick={() => {
                      setHkOverall(99);
                      setHkPotential(99);
                      setHkElo1v1(3000);
                      setHkElo2v2(3000);
                      setHkWins1v1(150);
                      setHkLegendLv(100);
                      setHkCash(5000000);
                      setHkFanbase(500000);
                      setHkEnergy(100);
                      setHkRep(100);
                    }}
                    className="rounded bg-[#123828] border border-[#34d399] px-2 py-0.5 text-[10px] text-[#6ee7b7] hover:brightness-110 cursor-pointer"
                  >
                    GOD MODE (99 / Lv.100)
                  </button>
                </div>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs font-num">
                <div>
                  <label className="block text-[10px] uppercase text-[#6ee7b7] mb-1">Overall (1-99)</label>
                  <input
                    type="number"
                    min={1}
                    max={99}
                    value={hkOverall}
                    onChange={(e) => setHkOverall(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#6ee7b7] mb-1">Potencial (1-99)</label>
                  <input
                    type="number"
                    min={1}
                    max={99}
                    value={hkPotential}
                    onChange={(e) => setHkPotential(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#ffd700] mb-1">Nv. Lenda (1-100)</label>
                  <input
                    type="number"
                    min={1}
                    max={100}
                    value={hkLegendLv}
                    onChange={(e) => setHkLegendLv(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-[#ffd700]"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">ELO 1v1</label>
                  <input
                    type="number"
                    min={800}
                    max={4000}
                    value={hkElo1v1}
                    onChange={(e) => setHkElo1v1(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">ELO 2v2 (Duo)</label>
                  <input
                    type="number"
                    min={800}
                    max={4000}
                    value={hkElo2v2}
                    onChange={(e) => setHkElo2v2(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1">Vitórias 1v1</label>
                  <input
                    type="number"
                    min={0}
                    max={9999}
                    value={hkWins1v1}
                    onChange={(e) => setHkWins1v1(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#ffd700] mb-1">Dinheiro (USD)</label>
                  <input
                    type="number"
                    min={0}
                    max={99999999}
                    value={hkCash}
                    onChange={(e) => setHkCash(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-[#ffd700]"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#9cb5cc] mb-1">Fãs</label>
                  <input
                    type="number"
                    min={0}
                    max={99999999}
                    value={hkFanbase}
                    onChange={(e) => setHkFanbase(Number(e.target.value))}
                    className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2.5 py-1.5 text-white"
                  />
                </div>
                <div>
                  <label className="block text-[10px] uppercase text-[#9cb5cc] mb-1">Energia / Rep</label>
                  <div className="grid grid-cols-2 gap-1.5">
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={hkEnergy}
                      onChange={(e) => setHkEnergy(Number(e.target.value))}
                      title="Energia (0-100)"
                      className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2 py-1.5 text-white"
                    />
                    <input
                      type="number"
                      min={0}
                      max={100}
                      value={hkRep}
                      onChange={(e) => setHkRep(Number(e.target.value))}
                      title="Reputação (0-100)"
                      className="w-full rounded-lg border border-[#2a594d] bg-[#0d1d29] px-2 py-1.5 text-white"
                    />
                  </div>
                </div>
              </div>

              <div className="flex items-center justify-end gap-2 pt-3 border-t border-[#1e4038]">
                <button
                  type="button"
                  onClick={() => setHackOpen(false)}
                  className="brawl-btn-slate px-4 py-2 text-xs uppercase cursor-pointer"
                >
                  Cancelar
                </button>
                <button
                  type="submit"
                  disabled={busy}
                  className="rounded-lg bg-gradient-to-b from-[#34d399] to-[#059669] border-2 border-[#6ee7b7] px-5 py-2 text-xs font-bold text-[#042118] uppercase tracking-wider cursor-pointer disabled:opacity-45"
                >
                  Aplicar HackTools
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* SECRET PROTOCOL CONFIRMATION MODAL (Appears on screen when clicking 7x on 4nto's photo!) */}
      {secretConfirmInfo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-2xl border-2 border-[#ec4899] bg-gradient-to-b from-[#241236] via-[#15142a] to-[#0b111d] shadow-[0_0_55px_rgba(236,72,153,0.38)] overflow-hidden">
            <div className="px-5 py-3.5 bg-gradient-to-r from-[#3a154d] via-[#2b1742] to-[#1b1b36] border-b border-pink-400/30 flex items-center justify-between">
              <div className="flex items-center gap-2 text-pink-300 text-xs font-extrabold uppercase tracking-wider">
                <Sparkles className="w-4 h-4 text-[#ffd700]" />
                {secretConfirmInfo.newlyActivated ? "Protocolo Secreto Ativado!" : "Protocolo Secreto Ativo!"}
              </div>
              <button
                type="button"
                onClick={() => setSecretConfirmInfo(null)}
                className="text-[#b4a7cc] hover:text-white cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>

            <div className="p-5 space-y-4 text-center">
              <div className="flex flex-col items-center gap-2">
                <div className="relative">
                  <LegendAvatar
                    src={secretConfirmInfo.portrait}
                    name={secretConfirmInfo.name}
                    size="xl"
                    borderColor="#ec4899"
                  />
                  <span className="absolute -bottom-1 -right-1 w-7 h-7 rounded-full bg-gradient-to-r from-emerald-400 to-teal-400 border-2 border-[#15142a] flex items-center justify-center shadow-lg">
                    <Check className="w-4 h-4 text-[#052318] stroke-[3]" />
                  </span>
                </div>
                <h3 className="text-lg font-extrabold text-white mt-1">
                  Protocolo funcionando em <span className="text-pink-300">{secretConfirmInfo.name}</span>! ✨
                </h3>
                <p className="text-xs text-[#c4b5dd]">
                  {secretConfirmInfo.newlyActivated
                    ? `Todo o protocolo secreto foi desbloqueado com sucesso para ${secretConfirmInfo.name} neste save.`
                    : `O protocolo secreto já está ativo e funcionando perfeitamente para ${secretConfirmInfo.name}!`}
                </p>
              </div>

              <div className="rounded-xl bg-[#0f1324] border border-[#3a2859] p-3.5 text-left space-y-2 text-xs text-[#e2d8f5]">
                <div className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Chat Privado (Gemini AI + Persona)</strong> liberado no perfil</span>
                </div>
                <div className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Potencial Oculto Gradual</strong> ao formar dupla 2v2</span>
                </div>
                <div className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Sistema de Afinidade &amp; Namoro</strong> + conversas proativas</span>
                </div>
                <div className="flex items-center gap-2">
                  <Check className="w-4 h-4 text-emerald-400 shrink-0" />
                  <span><strong>Buff de Energia na ORG</strong> (+12/dia &amp; Descanso +45)</span>
                </div>
              </div>

              <div className="flex items-center gap-2 pt-1">
                <button
                  type="button"
                  onClick={() => setSecretConfirmInfo(null)}
                  className="brawl-btn-slate flex-1 py-2.5 text-xs uppercase cursor-pointer"
                >
                  Fechar
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setSecretConfirmInfo(null);
                    setZattanaChatOpen(true);
                  }}
                  className="flex-1 rounded-lg bg-gradient-to-r from-[#9333ea] to-[#ec4899] hover:brightness-110 border border-pink-300/40 py-2.5 text-xs font-bold uppercase text-white inline-flex items-center justify-center gap-1.5 cursor-pointer shadow-lg"
                >
                  <MessageCircle className="w-4 h-4" /> Abrir Chat
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {regenFoundInfo && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/75 p-4 backdrop-blur-xs">
          <div className="w-full max-w-md rounded-2xl border-2 border-[#38bdf8] bg-gradient-to-b from-[#0d2236] via-[#0c1828] to-[#08111c] shadow-[0_0_45px_rgba(56,189,248,0.35)] overflow-hidden">
            <div className="px-5 py-3.5 bg-gradient-to-r from-[#0e3452] to-[#172245] border-b border-[#38bdf8]/40 flex items-center justify-between">
              <div className="flex items-center gap-2 text-[#7ae4e7] text-xs font-extrabold uppercase tracking-wider">
                <Sparkles className="w-4 h-4 text-[#ffd700]" /> Descoberta Rara no Circuito
              </div>
              <button
                type="button"
                onClick={() => setRegenFoundInfo(null)}
                className="text-[#9cb5cc] hover:text-white cursor-pointer"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="p-6 text-center space-y-4">
              <div className="flex justify-center">
                <LegendAvatar
                  src={regenFoundInfo.portrait}
                  name={regenFoundInfo.legend}
                  size="lg"
                  borderColor="#ffd700"
                />
              </div>
              <div className="space-y-1.5">
                <div className="text-lg font-extrabold text-[#ffd700] uppercase tracking-wide">
                  ✨ Você encontrou um Regen!
                </div>
                <p className="text-xs text-[#cfe4f5] leading-relaxed">
                  <strong className="text-white">{regenFoundInfo.name}</strong> ({regenFoundInfo.region} • Main{" "}
                  <strong className="text-[#7ae4e7]">{regenFoundInfo.legend}</strong>) é um raro talento gerado pela nova geração do circuito!
                </p>
              </div>
              <button
                type="button"
                onClick={() => setRegenFoundInfo(null)}
                className="w-full brawl-btn-gold py-2.5 text-xs uppercase cursor-pointer"
              >
                Incrível! Continuar
              </button>
            </div>
          </div>
        </div>
      )}

      {zattanaChatOpen && (
        <ZattanaChatModal
          careerId={careerId}
          characterKey={secretRel?.character_key || "zattana"}
          initialName={p.name}
          initialPortrait={p.legend_portrait}
          onClose={() => setZattanaChatOpen(false)}
          onUpdated={async () => {
            await load(true);
            await onReloadDashboard();
          }}
          onNotify={onNotify}
        />
      )}
    </div>
  );
}
