import React, { useEffect, useState } from "react";
import {
  Award,
  CheckCircle2,
  Coins,
  Edit3,
  Film,
  Flame,
  Heart,
  MessageSquare,
  Radio,
  Sparkles,
  TrendingUp,
  Tv,
  Users,
  Video,
  Wrench,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { Panel } from "../components/UiKit";

type CreatorSubTab = "studio" | "discord" | "upgrades";

export function ContentPage({
  careerId,
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  onReloadDashboard: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [data, setData] = useState<any | null>(null);
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState(false);
  const [subTab, setSubTab] = useState<CreatorSubTab>("studio");

  const [editingChannel, setEditingChannel] = useState(false);
  const [channelInput, setChannelInput] = useState("");
  const [videoTitle, setVideoTitle] = useState("");
  const [streamTitle, setStreamTitle] = useState("");
  const [discordNameInput, setDiscordNameInput] = useState("");
  const [lastResult, setLastResult] = useState<any | null>(null);

  async function load() {
    try {
      const res = await api.getCreatorDashboard(careerId);
      setData(res);
      setChannelInput(res.profile?.channel_name || "");
      if (!discordNameInput) {
        setDiscordNameInput(res.discord?.name || "");
      }
    } catch (err: any) {
      onNotify(err.message || "Falha ao carregar Hub de Conteúdo", "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [careerId]);

  async function handleRenameChannel(e: React.FormEvent) {
    e.preventDefault();
    if (!channelInput.trim()) return;
    setBusy(true);
    try {
      await api.renameCreatorChannel(careerId, channelInput.trim());
      setEditingChannel(false);
      onNotify("Nome do canal atualizado!");
      await load();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handlePublishVideo(contentType: string) {
    setBusy(true);
    try {
      const res = await api.publishYoutubeVideo(careerId, contentType, videoTitle.trim() || undefined);
      setLastResult(res);
      setVideoTitle("");
      const adsTxt = res.adsense_earned > 0 ? ` • +USD ${res.adsense_earned.toLocaleString()} AdSense` : " (Desbloqueie AdSense com 1.000 inscritos)";
      onNotify(
        `Vídeo publicado! ${Number(res.views).toLocaleString()} views • +${Number(res.subs_gained).toLocaleString()} inscritos${adsTxt}`
      );
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleRunStream(streamType: string) {
    setBusy(true);
    try {
      const res = await api.runTwitchStream(careerId, streamType, streamTitle.trim() || undefined);
      setLastResult(res);
      setStreamTitle("");
      onNotify(
        `Live encerrada! Pico ${Number(res.peak_viewers).toLocaleString()} viewers • +USD ${Number(res.total_earned).toLocaleString()} (Views USD ${res.view_rev_earned} + Donates USD ${res.donates_earned})!`
      );
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleDiscordCreateOrUpgrade() {
    setBusy(true);
    try {
      const res = await api.createOrUpgradeDiscord(careerId, discordNameInput.trim() || undefined);
      if (res.created) {
        onNotify(`Servidor "${res.discord_name}" criado no Discord com ${res.members} membros iniciais!`);
      } else {
        onNotify(`Discord evoluído para Nv.${res.level} (${res.label})! +${res.members_added} novos membros!`);
      }
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleDiscordEvent(eventType: string) {
    setBusy(true);
    try {
      const res = await api.runDiscordEvent(careerId, eventType);
      onNotify(
        `${res.event} concluído! +${res.members_gained} membros no Discord • +${res.fanbase_gained} Fãs${res.subs_gained ? ` • +${res.subs_gained} Subs` : ""}!`
      );
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleBuyUpgrade(upgradeKey: string) {
    setBusy(true);
    try {
      const res = await api.buyCreatorUpgrade(careerId, upgradeKey);
      onNotify(`${res.label} evoluído para Nv.${res.new_level}!`);
      await Promise.all([load(), onReloadDashboard()]);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusy(false);
    }
  }

  if (loading || !data) {
    return <div className="text-center py-12 text-[#7ae4e7]">Carregando Estúdio de Criação de Conteúdo...</div>;
  }

  const p = data.profile;
  const mon = data.monetization;
  const lim = data.limits;
  const disc = data.discord;
  const mults = data.multipliers;
  const totalReach = Number(data.career_fanbase || 0) + Number(p.yt_subs || 0) + Number(p.twitch_followers || 0);
  const ytMonPct = Math.min(100, Math.round((Number(p.yt_subs || 0) / Math.max(1, mon.yt_subs_required)) * 100));

  return (
    <div className="space-y-6">
      {/* Header Banner */}
      <div className="rounded-2xl border-2 border-[#355678] bg-gradient-to-r from-[#1c1026] via-[#132236] to-[#1a1326] p-5 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5 min-w-0">
            <div className="w-12 h-12 rounded-xl bg-gradient-to-br from-[#e11d48] via-[#9333ea] to-[#3b82f6] flex items-center justify-center shadow-lg border border-white/20 shrink-0">
              <Tv className="w-6 h-6 text-white" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                {!editingChannel ? (
                  <>
                    <h1 className="text-xl md:text-2xl font-bold text-white uppercase tracking-wide truncate">
                      {p.channel_name}
                    </h1>
                    <button
                      type="button"
                      onClick={() => setEditingChannel(true)}
                      className="rounded bg-[#1a2c40] border border-[#345475] hover:border-[#7ae4e7] p-1 text-[#7ae4e7] cursor-pointer"
                      title="Renomear Canal"
                    >
                      <Edit3 className="w-3.5 h-3.5" />
                    </button>
                  </>
                ) : (
                  <form onSubmit={handleRenameChannel} className="flex items-center gap-2">
                    <input
                      value={channelInput}
                      onChange={(e) => setChannelInput(e.target.value)}
                      maxLength={36}
                      className="rounded bg-[#0d1824] border border-[#38bdf8] px-2.5 py-1 text-sm text-white"
                    />
                    <button type="submit" disabled={busy} className="brawl-btn-gold px-2.5 py-1 text-[11px] uppercase cursor-pointer">
                      Salvar
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingChannel(false)}
                      className="brawl-btn-slate px-2 py-1 text-[11px] cursor-pointer"
                    >
                      Cancelar
                    </button>
                  </form>
                )}
                <span className="rounded-full bg-[#9333ea]/25 border border-[#c084fc]/50 px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#e9d5ff]">
                  Pro + Content Creator
                </span>
              </div>
              <p className="text-xs text-[#a5bed6] mt-0.5">
                Carreira paralela estilo Pavelski/Sandstorm • YouTube AdSense, Twitch Views + Donates, Discord &amp; Eventos de Fama
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5 font-num">
            <div className="rounded-xl bg-[#0c1622]/90 border border-[#2a4561] px-3.5 py-2 text-center">
              <div className="text-[10px] uppercase text-[#8ba5bf]">Energia</div>
              <div className="text-sm font-bold text-[#38bdf8]">{data.career_energy}%</div>
            </div>
            <div className="rounded-xl bg-[#0c1622]/90 border border-[#2a4561] px-3.5 py-2 text-center">
              <div className="text-[10px] uppercase text-[#8ba5bf]">Passivo / Sem</div>
              <div className="text-sm font-bold text-[#34d399]">
                +USD {Number(mon.est_weekly_total || 0).toLocaleString()}
              </div>
            </div>
            <div className="rounded-xl bg-[#0c1622]/90 border border-[#7c3aed]/60 px-3.5 py-2 text-center">
              <div className="text-[10px] uppercase text-[#d8b4fe]">Bônus Estúdio</div>
              <div className="text-sm font-bold text-[#e9d5ff]">
                +{Math.round((mults.total_video_mult - 1) * 100)}% / +{Math.round((mults.total_stream_mult - 1) * 100)}%
              </div>
            </div>
          </div>
        </div>

        {/* 4 Platform KPI Cards */}
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mt-5">
          {/* YouTube */}
          <div className="rounded-xl border border-[#e11d48]/40 bg-[#1a0f18]/90 p-3.5 space-y-2">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase text-[#fda4af] inline-flex items-center gap-1.5">
                <Video className="w-4 h-4 text-[#f43f5e]" /> YouTube
              </span>
              {mon.yt_monetized ? (
                <span className="rounded bg-[#123828] border border-[#34d399] px-1.5 py-0.5 text-[9px] font-bold uppercase text-[#6ee7b7]">
                  AdSense ON
                </span>
              ) : (
                <span className="rounded bg-[#2b1d12] border border-[#f59e0b]/60 px-1.5 py-0.5 text-[9px] font-num text-[#fde68a]">
                  {ytMonPct}% p/ 1K
                </span>
              )}
            </div>
            <div className="text-2xl font-num font-bold text-white">
              {Number(p.yt_subs || 0).toLocaleString()} <span className="text-xs font-normal text-[#9cb5cc]">inscritos</span>
            </div>
            {!mon.yt_monetized ? (
              <div className="h-1.5 rounded-full bg-[#2b1822] overflow-hidden">
                <div className="h-full bg-gradient-to-r from-[#f43f5e] to-[#f59e0b]" style={{ width: `${ytMonPct}%` }} />
              </div>
            ) : (
              <div className="text-[11px] font-num text-[#6ee7b7]">
                AdSense Total: USD {Math.round(p.yt_adsense_total || 0).toLocaleString()}
              </div>
            )}
            <div className="text-[10px] font-num text-[#8ba5bf]">
              Views totais: {Number(p.yt_total_views || 0).toLocaleString()}
            </div>
          </div>

          {/* Twitch */}
          <div className="rounded-xl border border-[#9333ea]/50 bg-[#171026]/90 p-3.5 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase text-[#d8b4fe] inline-flex items-center gap-1.5">
                <Radio className="w-4 h-4 text-[#a855f7]" /> Twitch / Live
              </span>
              <span className="text-[10px] font-num text-[#c084fc]">~{p.twitch_avg_viewers} avg</span>
            </div>
            <div className="text-2xl font-num font-bold text-white">
              {Number(p.twitch_followers || 0).toLocaleString()} <span className="text-xs font-normal text-[#9cb5cc]">seguidores</span>
            </div>
            <div className="text-[11px] font-num text-[#e9d5ff]">
              Subs Ativos: <strong>{Number(p.twitch_subs || 0).toLocaleString()}</strong> (+USD {Number(mon.est_weekly_twitch_subs || 0).toLocaleString()}/sem)
            </div>
            <div className="text-[10px] font-num text-[#6ee7b7]">
              Receita Views + Donates: USD {Math.round(p.twitch_revenue_total || 0).toLocaleString()}
            </div>
          </div>

          {/* Discord */}
          <div className="rounded-xl border border-[#6366f1]/50 bg-[#11152b]/90 p-3.5 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase text-[#a5b4fc] inline-flex items-center gap-1.5">
                <MessageSquare className="w-4 h-4 text-[#818cf8]" /> Discord
              </span>
              {disc.created ? (
                <span className="rounded bg-[#1e2252] border border-[#818cf8]/60 px-1.5 py-0.5 text-[9px] font-num text-[#c7d2fe]">
                  Nv.{disc.level}/5
                </span>
              ) : (
                <span className="text-[9px] uppercase text-[#8ba5bf]">Não criado</span>
              )}
            </div>
            <div className="text-2xl font-num font-bold text-white">
              {disc.created ? Number(disc.members || 0).toLocaleString() : "—"}
              {disc.created && <span className="text-xs font-normal text-[#9cb5cc] ml-1">membros</span>}
            </div>
            <div className="text-[11px] text-[#c7d2fe] truncate">
              {disc.created ? disc.name : "Crie seu servidor para turbinar donates!"}
            </div>
            <div className="text-[10px] text-[#8ba5bf]">
              {disc.created ? `+${disc.level * 5}% Donates & Retenção de Subs` : "Custo inicial: USD 250"}
            </div>
          </div>

          {/* Reach & Fame Events */}
          <div className="rounded-xl border border-[#f5b935]/40 bg-[#1d190f]/90 p-3.5 space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="text-[11px] font-bold uppercase text-[#ffd700] inline-flex items-center gap-1.5">
                <Sparkles className="w-4 h-4 text-[#f5b935]" /> Alcance &amp; Fama
              </span>
              <span className="text-[10px] font-num text-[#fde68a]">Eventos</span>
            </div>
            <div className="text-2xl font-num font-bold text-white">
              {totalReach.toLocaleString()}
            </div>
            <div className="flex flex-col gap-0.5 text-[10px]">
              <span className={totalReach >= 1200 ? "text-[#6ee7b7]" : "text-[#8ba5bf]"}>
                {totalReach >= 1200 ? "✓" : "○"} Fãs na Ranked mandam Amizade (1.2K+)
              </span>
              <span className={totalReach >= 6000 ? "text-[#ffd700]" : "text-[#8ba5bf]"}>
                {totalReach >= 6000 ? "✓" : "○"} Pros 85+ pedem vaga na ORG (6K+)
              </span>
            </div>
          </div>
        </div>
      </div>

      {/* Latest Action Feedback Card */}
      {lastResult && (
        <div className="rounded-xl border-2 border-[#34d399] bg-gradient-to-r from-[#0e2a21] to-[#112030] p-4 flex flex-wrap items-center justify-between gap-3 shadow-lg">
          <div className="space-y-1">
            <div className="flex items-center gap-2 flex-wrap">
              <span className="rounded bg-[#34d399] text-[#061c14] px-2 py-0.5 text-[10px] font-bold uppercase">
                {lastResult.platform === "youtube" ? "YOUTUBE PUBLICADO" : "LIVE ENCERRADA"}
              </span>
              {lastResult.viral_tag && (
                <span className="rounded bg-[#451a03] border border-[#f59e0b] px-2 py-0.5 text-[10px] font-bold text-[#fde68a]">
                  {lastResult.viral_tag}
                </span>
              )}
              {lastResult.milestones_unlocked?.map((mt: string) => (
                <span key={mt} className="rounded bg-[#3b2c06] border border-[#ffd700] px-2 py-0.5 text-[10px] font-bold text-[#ffd700]">
                  🏅 {mt}
                </span>
              ))}
            </div>
            <div className="text-sm font-bold text-white">{lastResult.title}</div>
            <div className="text-xs text-[#a7f3d0] font-num flex flex-wrap gap-3">
              <span>Views: {Number(lastResult.views || 0).toLocaleString()}</span>
              {lastResult.peak_viewers ? <span>Pico: {Number(lastResult.peak_viewers).toLocaleString()}</span> : null}
              <span>+{Number(lastResult.subs_gained || 0).toLocaleString()} {lastResult.platform === "youtube" ? "Inscritos" : "Subs"}</span>
              {lastResult.followers_gained ? <span>+{Number(lastResult.followers_gained).toLocaleString()} Seguidores</span> : null}
              <span>+{Number(lastResult.fanbase_gained || 0).toLocaleString()} Fãs</span>
              {lastResult.platform === "youtube" ? (
                <span className="text-[#ffd700]">AdSense: +USD {Number(lastResult.adsense_earned || 0).toLocaleString()}</span>
              ) : (
                <span className="text-[#ffd700]">
                  Views: +USD {Number(lastResult.view_rev_earned || 0).toLocaleString()} • Donates: +USD {Number(lastResult.donates_earned || 0).toLocaleString()}
                </span>
              )}
            </div>
          </div>
          <button
            onClick={() => setLastResult(null)}
            className="brawl-btn-slate px-3 py-1 text-[11px] cursor-pointer"
          >
            Fechar
          </button>
        </div>
      )}

      {/* Sub-Navigation */}
      <div className="flex flex-wrap gap-2">
        {(
          [
            { id: "studio", label: "Estúdio YouTube & Twitch", icon: Film },
            { id: "discord", label: `Servidor Discord ${disc.created ? `(${disc.members})` : "(Criar)"}`, icon: MessageSquare },
            { id: "upgrades", label: "Upgrades & Placas", icon: Wrench },
          ] as const
        ).map((t) => {
          const Icon = t.icon;
          const active = subTab === t.id;
          return (
            <button
              key={t.id}
              onClick={() => setSubTab(t.id)}
              className={`px-4 py-2 rounded-xl border text-xs uppercase font-bold inline-flex items-center gap-2 cursor-pointer transition ${
                active
                  ? "bg-[#ffd700] border-[#ffd700] text-[#0c1622]"
                  : "bg-[#111f2e] border-[#29435e] text-[#9cb5cc] hover:text-white hover:border-[#7ae4e7]"
              }`}
            >
              <Icon className="w-4 h-4" />
              {t.label}
            </button>
          );
        })}
      </div>

      {/* TAB 1: STUDIO (YOUTUBE + TWITCH) */}
      {subTab === "studio" && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* YouTube Column */}
          <Panel
            title="Gravar Vídeo — YouTube"
            subtitle={`Limite diário: ${lim.videos_today}/${lim.max_videos_per_day} vídeos hoje • Lenda Principal: ${data.user_main_legend}`}
          >
            <div className="space-y-3">
              <input
                value={videoTitle}
                onChange={(e) => setVideoTitle(e.target.value)}
                placeholder="Título personalizado do vídeo (opcional — vazio gera automático)..."
                maxLength={80}
                className="w-full rounded-lg bg-[#0d1824] border border-[#2a4561] px-3 py-2 text-xs text-white placeholder-[#6f8ba6] focus:border-[#f43f5e] outline-none"
              />

              <div className="space-y-2.5">
                {(data.video_types || []).map((vt: any) => {
                  const disabled = busy || lim.videos_today >= lim.max_videos_per_day || data.career_energy < vt.energy_cost;
                  return (
                    <div
                      key={vt.key}
                      className="rounded-xl border border-[#3a2534] bg-[#14111c] p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:border-[#f43f5e]/60 transition"
                    >
                      <div className="space-y-1 min-w-0">
                        <div className="text-sm font-bold text-white flex items-center gap-2 flex-wrap">
                          <span>{vt.label}</span>
                          <span className="rounded bg-[#2b1521] border border-[#f43f5e]/50 px-1.5 py-0.5 text-[10px] font-num text-[#fda4af]">
                            -{vt.energy_cost}% Energia
                          </span>
                          <span className="rounded bg-[#261f10] border border-[#f59e0b]/40 px-1.5 py-0.5 text-[10px] font-num text-[#fde68a]">
                            Viral {Math.round(vt.viral_chance * 100)}%
                          </span>
                        </div>
                        <p className="text-[11px] text-[#9cb5cc]">{vt.desc}</p>
                      </div>
                      <button
                        disabled={disabled}
                        onClick={() => handlePublishVideo(vt.key)}
                        className="shrink-0 rounded-lg bg-gradient-to-r from-[#e11d48] to-[#be123c] hover:brightness-110 text-white font-bold px-3.5 py-2 text-[11px] uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                      >
                        <Video className="w-3.5 h-3.5" /> Publicar
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          </Panel>

          {/* Twitch Live Column */}
          <Panel
            title="Abrir Live — Twitch"
            subtitle={`Limite diário: ${lim.streams_today}/${lim.max_streams_per_day} live hoje • Receita menor com Views + Donates & Subs!`}
          >
            <div className="space-y-3">
              <input
                value={streamTitle}
                onChange={(e) => setStreamTitle(e.target.value)}
                placeholder="Título da transmissão ao vivo (opcional)..."
                maxLength={80}
                className="w-full rounded-lg bg-[#0d1824] border border-[#2a4561] px-3 py-2 text-xs text-white placeholder-[#6f8ba6] focus:border-[#a855f7] outline-none"
              />

              <div className="space-y-2.5">
                {(data.stream_types || []).map((st: any) => {
                  const disabled = busy || lim.streams_today >= lim.max_streams_per_day || data.career_energy < st.energy_cost;
                  return (
                    <div
                      key={st.key}
                      className="rounded-xl border border-[#35244d] bg-[#131121] p-3.5 flex flex-col sm:flex-row sm:items-center justify-between gap-3 hover:border-[#a855f7]/70 transition"
                    >
                      <div className="space-y-1 min-w-0">
                        <div className="text-sm font-bold text-white flex items-center gap-2 flex-wrap">
                          <span>{st.label}</span>
                          <span className="rounded bg-[#25173d] border border-[#a855f7]/50 px-1.5 py-0.5 text-[10px] font-num text-[#d8b4fe]">
                            -{st.energy_cost}% Energia
                          </span>
                          <span className="rounded bg-[#112e23] border border-[#34d399]/40 px-1.5 py-0.5 text-[10px] font-num text-[#6ee7b7]">
                            Donates {st.donate_mult}x
                          </span>
                        </div>
                        <p className="text-[11px] text-[#9cb5cc]">{st.desc}</p>
                      </div>
                      <button
                        disabled={disabled}
                        onClick={() => handleRunStream(st.key)}
                        className="shrink-0 rounded-lg bg-gradient-to-r from-[#9333ea] to-[#7e22ce] hover:brightness-110 text-white font-bold px-3.5 py-2 text-[11px] uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                      >
                        <Radio className="w-3.5 h-3.5" /> Abrir Live
                      </button>
                    </div>
                  );
                })}
              </div>
            </div>
          </Panel>
        </div>
      )}

      {/* TAB 2: DISCORD SERVER */}
      {subTab === "discord" && (
        <div className="space-y-5">
          {!disc.created ? (
            <Panel
              title="Criar Servidor Oficial no Discord"
              subtitle="Reúna seus inscritos e fãs em uma comunidade própria para multiplicar donates, retenção de subs e fazer eventos!"
            >
              <div className="max-w-xl space-y-4">
                <div className="rounded-xl bg-[#131833] border border-[#6366f1]/50 p-4 text-xs text-[#c7d2fe] space-y-1.5">
                  <div className="font-bold text-white text-sm">Benefícios do Servidor no Discord:</div>
                  <p>• +5% a +25% em Donates &amp; Retenção semanal de Subs na Twitch (Nv. 1 até Nv. 5)</p>
                  <p>• Crescimento automático de membros a cada Live que você fizer</p>
                  <p>• Libera Eventos da Comunidade (Torneios dos Inscritos, Coaching em Call &amp; Watch Parties)</p>
                </div>
                <div className="flex flex-wrap items-center gap-3">
                  <input
                    value={discordNameInput}
                    onChange={(e) => setDiscordNameInput(e.target.value)}
                    placeholder={`Comunidade ${p.channel_name}`}
                    maxLength={42}
                    className="flex-1 min-w-[220px] rounded-lg bg-[#0d1824] border border-[#3a597a] px-3 py-2 text-sm text-white"
                  />
                  <button
                    disabled={busy || data.career_cash < disc.create_cost}
                    onClick={handleDiscordCreateOrUpgrade}
                    className="brawl-btn-gold px-5 py-2.5 text-xs uppercase font-bold cursor-pointer disabled:opacity-40"
                  >
                    Criar Servidor (USD {disc.create_cost})
                  </button>
                </div>
              </div>
            </Panel>
          ) : (
            <div className="grid grid-cols-1 lg:grid-cols-12 gap-5">
              <div className="lg:col-span-5">
                <Panel title={disc.name} subtitle={`Nível ${disc.level}/${disc.max_level} • ${disc.level_label}`}>
                  <div className="space-y-4">
                    <div className="grid grid-cols-2 gap-3 font-num">
                      <div className="rounded-xl bg-[#111730] border border-[#6366f1]/40 p-3 text-center">
                        <div className="text-[10px] uppercase text-[#a5b4fc]">Membros</div>
                        <div className="text-xl font-bold text-white">{Number(disc.members).toLocaleString()}</div>
                      </div>
                      <div className="rounded-xl bg-[#111730] border border-[#6366f1]/40 p-3 text-center">
                        <div className="text-[10px] uppercase text-[#a5b4fc]">Buff Donates</div>
                        <div className="text-xl font-bold text-[#6ee7b7]">+{disc.level * 5}%</div>
                      </div>
                    </div>

                    {disc.next_upgrade_cost ? (
                      <button
                        disabled={busy || data.career_cash < disc.next_upgrade_cost}
                        onClick={handleDiscordCreateOrUpgrade}
                        className="w-full brawl-btn-gold py-2.5 text-xs uppercase font-bold cursor-pointer disabled:opacity-40"
                      >
                        Evoluir para Nv.{disc.level + 1} (USD {Number(disc.next_upgrade_cost).toLocaleString()})
                      </button>
                    ) : (
                      <div className="rounded-lg bg-[#123828] border border-[#34d399] px-3 py-2 text-center text-xs font-bold text-[#6ee7b7]">
                        ✓ Servidor Discord no Nível Máximo (Nv. 5)!
                      </div>
                    )}
                  </div>
                </Panel>
              </div>

              <div className="lg:col-span-7">
                <Panel
                  title="Eventos da Comunidade no Discord"
                  subtitle={lim.discord_event_done_today ? "Você já fez um evento no Discord hoje — avance o dia para o próximo!" : "1 evento por dia para explodir o engajamento da sua comunidade"}
                >
                  <div className="space-y-3">
                    {(disc.events || []).map((ev: any) => {
                      const disabled =
                        busy ||
                        lim.discord_event_done_today ||
                        data.career_cash < ev.cost ||
                        data.career_energy < ev.energy_cost;
                      return (
                        <div
                          key={ev.key}
                          className="rounded-xl border border-[#2a3b68] bg-[#10162b] p-3.5 flex flex-wrap items-center justify-between gap-3"
                        >
                          <div className="space-y-1 min-w-0 flex-1">
                            <div className="text-sm font-bold text-white flex items-center gap-2 flex-wrap">
                              <span>{ev.label}</span>
                              <span className="rounded bg-[#1e2652] px-1.5 py-0.5 text-[10px] font-num text-[#a5b4fc]">
                                -{ev.energy_cost}% Energia
                              </span>
                              {ev.cost > 0 && (
                                <span className="rounded bg-[#2b2210] px-1.5 py-0.5 text-[10px] font-num text-[#ffd700]">
                                  USD {ev.cost}
                                </span>
                              )}
                            </div>
                            <p className="text-[11px] text-[#9cb5cc]">{ev.desc}</p>
                          </div>
                          <button
                            disabled={disabled}
                            onClick={() => handleDiscordEvent(ev.key)}
                            className="rounded-lg bg-[#6366f1] hover:bg-[#4f46e5] text-white font-bold px-3.5 py-2 text-[11px] uppercase cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                          >
                            Realizar
                          </button>
                        </div>
                      );
                    })}
                  </div>
                </Panel>
              </div>
            </div>
          )}
        </div>
      )}

      {/* TAB 3: UPGRADES & MILESTONES */}
      {subTab === "upgrades" && (
        <div className="space-y-6">
          <Panel
            title="Upgrades de Produção & Equipe de Conteúdo"
            subtitle="Invista na sua qualidade de áudio/vídeo, edição e cortes virais para multiplicar ganhos de YouTube e Twitch!"
          >
            <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
              {(data.upgrades || []).map((u: any) => {
                const maxed = u.level >= u.max_level;
                const canAfford = u.next_cost ? data.career_cash >= u.next_cost : false;
                return (
                  <div
                    key={u.key}
                    className="rounded-xl border-2 border-[#29435e] bg-[#0f1c29] p-4 flex flex-col justify-between gap-3"
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <h3 className="text-sm font-bold text-white">{u.label}</h3>
                        <span className="rounded bg-[#1a334c] px-2 py-0.5 text-[11px] font-num font-bold text-[#7ae4e7]">
                          Nv.{u.level}/{u.max_level}
                        </span>
                      </div>
                      <p className="text-xs text-[#9cb5cc]">{u.desc}</p>
                      <div className="h-2 rounded-full bg-[#1a2b3d] overflow-hidden">
                        <div
                          className="h-full bg-gradient-to-r from-[#38bdf8] to-[#ffd700]"
                          style={{ width: `${Math.round((u.level / u.max_level) * 100)}%` }}
                        />
                      </div>
                    </div>
                    {maxed ? (
                      <div className="rounded-lg bg-[#123828] border border-[#34d399] py-2 text-center text-xs font-bold text-[#6ee7b7]">
                        ✓ NÍVEL MÁXIMO
                      </div>
                    ) : (
                      <button
                        disabled={busy || !canAfford}
                        onClick={() => handleBuyUpgrade(u.key)}
                        className="w-full brawl-btn-gold py-2 text-xs uppercase font-bold cursor-pointer disabled:opacity-40"
                      >
                        Evoluir p/ Nv.{u.level + 1} • USD {Number(u.next_cost).toLocaleString()}
                      </button>
                    )}
                  </div>
                );
              })}
            </div>
          </Panel>

          <Panel
            title="Placas & Marcos de Criador"
            subtitle="Marcos importantes concedem bônus em dinheiro, explosão de fãs e eternizam sua marca no Hall da Fama!"
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-3">
              {(data.milestones || []).map((m: any) => (
                <div
                  key={m.key}
                  className={`rounded-xl border-2 p-3.5 flex items-start gap-3 ${
                    m.unlocked
                      ? "border-[#ffd700] bg-[#251f0f]"
                      : "border-[#233950] bg-[#0e1925] opacity-80"
                  }`}
                >
                  <div
                    className={`w-9 h-9 rounded-lg flex items-center justify-center shrink-0 ${
                      m.unlocked ? "bg-[#ffd700] text-[#0c1622]" : "bg-[#1a2c40] text-[#7c97b0]"
                    }`}
                  >
                    {m.unlocked ? <CheckCircle2 className="w-5 h-5" /> : <Award className="w-5 h-5" />}
                  </div>
                  <div className="min-w-0">
                    <div className="text-xs font-bold text-white">{m.title}</div>
                    <div className="text-[11px] font-num text-[#ffd700] mt-0.5">
                      +USD {Number(m.cash_bonus).toLocaleString()} • +{Number(m.fan_bonus).toLocaleString()} Fãs
                    </div>
                    <div className="text-[10px] text-[#8ba5bf] mt-0.5 uppercase">
                      Meta: {Number(m.target).toLocaleString()} {m.platform === "youtube" ? "inscritos YT" : "seguidores Twitch"}
                    </div>
                  </div>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      )}

      {/* Recent Posts / Streams History */}
      <Panel title="Histórico Recente de Vídeos, Lives & Eventos" subtitle="Desempenho detalhado das suas últimas publicações">
        {!data.recent_posts || data.recent_posts.length === 0 ? (
          <p className="text-xs text-[#8ba5bf] text-center py-6">
            Nenhuma publicação ainda! Grave seu primeiro vídeo ou abra uma live acima para iniciar sua carreira de criador.
          </p>
        ) : (
          <div className="space-y-2">
            {data.recent_posts.map((post: any) => (
              <div
                key={post.id}
                className="rounded-lg border border-[#223850] bg-[#0d1824] px-3.5 py-2.5 flex flex-wrap items-center justify-between gap-2 text-xs"
              >
                <div className="flex items-center gap-2.5 min-w-0">
                  <span
                    className={`rounded px-2 py-0.5 text-[10px] font-bold uppercase shrink-0 ${
                      post.platform === "youtube"
                        ? "bg-[#3b121c] text-[#fda4af]"
                        : post.platform === "twitch"
                          ? "bg-[#2a1542] text-[#d8b4fe]"
                          : "bg-[#1a1f47] text-[#a5b4fc]"
                    }`}
                  >
                    {post.platform}
                  </span>
                  <span className="text-white font-semibold truncate">{post.title}</span>
                  {post.viral_tag && (
                    <span className="rounded bg-[#3b2209] border border-[#f59e0b]/60 px-1.5 py-0.5 text-[9px] text-[#fde68a] shrink-0">
                      {post.viral_tag}
                    </span>
                  )}
                </div>
                <div className="flex flex-wrap items-center gap-3 font-num text-[11px] text-[#9cb5cc]">
                  {post.views > 0 && <span>{Number(post.views).toLocaleString()} views</span>}
                  {post.peak_viewers > 0 && post.platform === "twitch" && (
                    <span className="text-[#c084fc]">Pico {Number(post.peak_viewers).toLocaleString()}</span>
                  )}
                  {post.subs_gained > 0 && (
                    <span className="text-[#7ae4e7]">
                      +{Number(post.subs_gained).toLocaleString()} {post.platform === "youtube" ? "inscritos" : "subs"}
                    </span>
                  )}
                  {post.adsense_earned > 0 && (
                    <span className="text-[#34d399] font-bold">+USD {Number(post.adsense_earned).toLocaleString()} AdSense</span>
                  )}
                  {(post.view_rev_earned > 0 || post.donates_earned > 0) && (
                    <span className="text-[#ffd700] font-bold">
                      +USD {Number((post.view_rev_earned || 0) + (post.donates_earned || 0)).toLocaleString()} (V:{post.view_rev_earned} + D:{post.donates_earned})
                    </span>
                  )}
                  <span className="text-[#6f8ba6]">{post.event_date}</span>
                </div>
              </div>
            ))}
          </div>
        )}
      </Panel>
    </div>
  );
}
