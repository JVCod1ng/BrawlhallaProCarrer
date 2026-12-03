import React, { useEffect, useMemo, useState } from "react";
import {
  CheckCircle2,
  CloudDownload,
  Database,
  ExternalLink,
  FolderOpen,
  HardDriveDownload,
  Play,
  Plus,
  RefreshCw,
  Shield,
  Trash2,
  Trophy,
} from "lucide-react";
import { api } from "../api/client";
import { LegendAvatar, LegendPipBars, OvrBadge } from "../components/UiKit";
import type { CareerSummary, MetaData } from "../types";

const ARCHETYPE_DESC: Record<string, string> = {
  Rushdown: "Pressão constante e punish pesado (+4 Punish, +2 Edgeguard)",
  Defensive: "Neutral seguro e leitura paciente (+4 Neutral, +3 Mental)",
  Edgeguard: "Especialista off-stage e gimps (+5 Edgeguard, +2 Punish)",
  "2v2 Setup": "Mestre em team combos 2v2 (+5 Teamplay)",
  "All-Rounder": "Equilibrado em todos os fundamentos (+2 em tudo)",
};

const START_TIERS = [
  {
    id: "silver",
    title: "Prata III",
    sub: "1260 ELO • 55 OVR",
    banner: "/assets/ranks/RankedBannerSilver3.png",
  },
  {
    id: "gold",
    title: "Ouro III",
    sub: "1510 ELO • 64 OVR",
    banner: "/assets/ranks/RankedBannerGold.png",
  },
  {
    id: "platinum",
    title: "Platina II",
    sub: "1780 ELO • 70 OVR",
    banner: "/assets/ranks/RankedBannerPlatinum2.png",
  },
  {
    id: "diamond",
    title: "Diamante",
    sub: "2060 ELO • 75 OVR",
    banner: "/assets/ranks/RankedBannerDiamond.png",
  },
];

export function CareerSelectPage({
  careers,
  meta,
  onSelectCareer,
  onRefresh,
  onNotify,
}: {
  careers: CareerSummary[];
  meta: MetaData;
  onSelectCareer: (id: number) => void;
  onRefresh: () => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [playerName, setPlayerName] = useState("");
  const [region, setRegion] = useState("BRZ");
  const [mainLegend, setMainLegend] = useState("Mordex");
  const [legendSearch, setLegendSearch] = useState("");
  const [archetype, setArchetype] = useState("Rushdown");
  const [startingTier, setStartingTier] = useState("gold");
  const [replaysDir, setReplaysDir] = useState(meta.default_replays_dir);
  const [submitting, setSubmitting] = useState(false);

  // Save-Safe Auto-Updater (GitHub Releases + WAL-safe Backups)
  const [updaterStatus, setUpdaterStatus] = useState<any>(null);
  const [repoInput, setRepoInput] = useState("");
  const [checkResult, setCheckResult] = useState<any>(null);
  const [updaterBusy, setUpdaterBusy] = useState(false);

  async function loadUpdaterStatus() {
    try {
      const st = await api.getUpdaterStatus();
      setUpdaterStatus(st);
      setRepoInput(st.github_repo || "");
    } catch {
      // ignore if endpoint unavailable
    }
  }

  useEffect(() => {
    loadUpdaterStatus();
  }, []);

  async function handleSaveRepo() {
    setUpdaterBusy(true);
    try {
      const res = await api.saveUpdaterConfig(repoInput);
      onNotify(
        res.github_repo
          ? `Repositório GitHub salvo: ${res.github_repo}`
          : "Repositório GitHub removido."
      );
      await loadUpdaterStatus();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setUpdaterBusy(false);
    }
  }

  async function handleCheckUpdates() {
    setUpdaterBusy(true);
    try {
      const res = await api.checkUpdates(repoInput.trim() || undefined);
      setCheckResult(res);
      onNotify(res.message || "Verificação concluída!", res.update_available ? "ok" : "ok");
      await loadUpdaterStatus();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setUpdaterBusy(false);
    }
  }

  async function handleBackupSaves() {
    setUpdaterBusy(true);
    try {
      const res = await api.backupSaves();
      onNotify(`Backup seguro criado em data/backups/${res.backup.filename} (${res.backup.size_mb} MB)!`);
      await loadUpdaterStatus();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setUpdaterBusy(false);
    }
  }

  async function handleApplyUpdate(downloadUrl: string) {
    if (
      !window.confirm(
        "O jogo criará um backup automático do seu save (data/valhalla_career.db), baixará a nova versão do GitHub e reiniciará mantendo 100% dos seus saves. Continuar?"
      )
    ) {
      return;
    }
    setUpdaterBusy(true);
    try {
      const res = await api.applyUpdate(downloadUrl);
      onNotify(res.message || "Atualização aplicada! Reiniciando...");
    } catch (err: any) {
      onNotify(err.message, "err");
      setUpdaterBusy(false);
    }
  }

  const filteredLegends = useMemo(() => {
    const q = legendSearch.trim().toLowerCase();
    if (!q) return meta.legends;
    return meta.legends.filter(
      (l) =>
        l.name.toLowerCase().includes(q) ||
        l.weapon1.toLowerCase().includes(q) ||
        l.weapon2.toLowerCase().includes(q)
    );
  }, [meta.legends, legendSearch]);

  const selectedLegend = meta.legends.find((l) => l.name === mainLegend) || meta.legends[0];

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault();
    if (playerName.trim().length < 2) {
      onNotify("Digite seu Nick do Brawlhalla (mínimo 2 caracteres).", "err");
      return;
    }
    setSubmitting(true);
    try {
      const res = await api.createCareer({
        player_name: playerName.trim(),
        region,
        main_legend: mainLegend,
        archetype,
        starting_tier: startingTier,
        replays_dir: replaysDir,
      });
      onNotify(`Carreira iniciada! Bem-vindo ao servidor ${region}, ${playerName.trim()}!`);
      onRefresh();
      onSelectCareer(res.career_id);
    } catch (err: any) {
      onNotify(err.message || "Erro ao criar carreira", "err");
    } finally {
      setSubmitting(false);
    }
  }

  async function handleDelete(id: number, name: string) {
    if (!window.confirm(`Excluir permanentemente o save "${name}"?`)) return;
    try {
      await api.deleteCareer(id);
      onNotify("Save excluído.");
      onRefresh();
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  return (
    <div className="min-h-screen px-4 py-8 md:px-8 max-w-7xl mx-auto">
      {/* Authentic Brawlhalla Top Banner */}
      <div className="brawl-panel p-6 mb-8 flex flex-col md:flex-row md:items-center justify-between gap-4 bg-[#172c40]">
        <div>
          <div className="text-xs text-[#7ae4e7] uppercase tracking-widest mb-1">
            Modo Carreira Be a Pro • Ranked 1v1 &amp; 2v2 (MD10) • Camps até 1024/2048 Players
          </div>
          <h1 className="text-4xl md:text-5xl text-white uppercase tracking-wide brawl-shadow">
            PRO <span className="text-[#ffd700]">BRAWLHALLA</span> CAREER
          </h1>
          <p className="text-xs text-[#a5bfd6] mt-1.5 max-w-2xl">
            Construa sua carreira competitiva contra milhares de jogadores e duplas reais da API oficial do Brawlhalla, Overalls calibrados pelo PR 2026 e as lendas da{" "}
            <span className="text-[#ffd700]">The Originals</span> — jogando direto no Brawlhalla com leitor automático de <code className="text-[#7ae4e7]">.replay</code> ou simulando.
          </p>
        </div>

        <div className="shrink-0 rounded-lg bg-[#0f1c29] border-2 border-[#2a4661] px-4 py-3 text-right">
          <div className="text-[11px] uppercase text-[#7ae4e7] flex items-center justify-end gap-1.5">
            <Database className="w-3.5 h-3.5" /> Base Oficial Sincronizada
          </div>
          <div className="text-2xl text-[#ffd700] font-num brawl-shadow-sm">
            {meta.master_db_players ? meta.master_db_players.toLocaleString("pt-BR") : "45.000+"} Jogadores
          </div>
          <div className="text-[10px] text-[#7ae4e7] font-num">
            {meta.master_db_teams_2v2 ? `${meta.master_db_teams_2v2.toLocaleString("pt-BR")} Duplas 2v2 Reais • ` : ""}
            {meta.legends.length} Lendas Oficiais
          </div>
          <div className="mt-1 inline-flex items-center gap-1 rounded bg-[#142d42] border border-[#325778] px-2 py-0.5 text-[10px] font-num text-[#3dd68c]">
            v{updaterStatus?.current_version || meta.app_version || "0.13.0-alpha"}
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-7 items-start">
        {/* Left: Saved Careers */}
        <div className="lg:col-span-5 space-y-4">
          <h2 className="text-xl text-[#ffd700] uppercase tracking-wide brawl-shadow-sm flex items-center gap-2">
            <Trophy className="w-5 h-5" /> Carreiras Salvas ({careers.length})
          </h2>

          {careers.length === 0 ? (
            <div className="brawl-panel p-8 text-center">
              <img
                src="/assets/ranks/RankedBannerUnranked.png"
                alt="Unranked"
                className="w-20 h-28 mx-auto object-contain opacity-80 mb-3"
              />
              <p className="text-white text-base">Nenhuma carreira salva ainda</p>
              <p className="text-xs text-[#8ba5bf] mt-1">
                Crie seu pro player no formulário para começar sua subida até o Valhallan e o BCX!
              </p>
            </div>
          ) : (
            <div className="space-y-3">
              {careers.map((c) => (
                <div
                  key={c.id}
                  className="brawl-panel p-4 hover:border-[#38b6ff] transition"
                >
                  <div className="flex items-center justify-between gap-3">
                    <div className="flex items-center gap-3">
                      <LegendAvatar src={c.legend_portrait} name={c.main_legend || "Legend"} size="md" />
                      <div>
                        <div className="flex items-center gap-2">
                          <h3 className="text-lg text-white brawl-shadow-sm">{c.player_name || c.name}</h3>
                          <span className="rounded bg-[#0f1c29] border border-[#325170] px-1.5 py-0.5 text-[10px] text-[#7ae4e7]">
                            {c.region}
                          </span>
                        </div>
                        <p className="text-xs text-[#9cb5cc]">
                          {c.main_legend} • {c.org_name || "Free Agent"}
                        </p>
                      </div>
                    </div>
                    <div className="flex items-center gap-2">
                      {c.rank_info && (
                        <img
                          src={c.rank_info.icon_url}
                          alt={c.rank_info.tier_pt}
                          className="w-9 h-9 object-contain"
                        />
                      )}
                      <OvrBadge ovr={c.overall ?? 64} size="md" />
                      <button
                        onClick={() => handleDelete(c.id, c.player_name || c.name)}
                        title="Excluir save"
                        className="text-slate-500 hover:text-rose-400 p-1.5 rounded hover:bg-rose-500/10 cursor-pointer"
                      >
                        <Trash2 className="w-4 h-4" />
                      </button>
                    </div>
                  </div>

                  <div className="grid grid-cols-3 gap-2 mt-3 text-center">
                    <div className="rounded bg-[#0f1b27] border border-[#243b54] py-1.5 px-2">
                      <div className="text-[10px] uppercase text-[#7ae4e7]">Data Atual</div>
                      <div className="font-num text-xs text-white">
                        {c.date_short || `T${c.season} • Sem ${c.week}`}
                      </div>
                    </div>
                    <div className="rounded bg-[#0f1b27] border border-[#243b54] py-1.5 px-2">
                      <div className="text-[10px] uppercase text-[#7ae4e7]">ELO 1v1</div>
                      <div className="font-num text-xs text-[#ffd700]">{c.elo_1v1}</div>
                    </div>
                    <div className="rounded bg-[#0f1b27] border border-[#243b54] py-1.5 px-2">
                      <div className="text-[10px] uppercase text-[#7ae4e7]">Títulos</div>
                      <div className="font-num text-xs text-white">
                        {(c.titles_1v1 || 0) + (c.titles_2v2 || 0)}
                      </div>
                    </div>
                  </div>

                  <button
                    onClick={() => onSelectCareer(c.id)}
                    className="brawl-btn-blue mt-3 w-full flex items-center justify-center gap-2 py-2.5 text-sm uppercase tracking-wider cursor-pointer"
                  >
                    <Play className="w-4 h-4 fill-current" /> Continuar Carreira
                  </button>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Right: New Pro Creator */}
        <form onSubmit={handleCreate} className="lg:col-span-7 brawl-panel p-6 space-y-5">
          <div className="flex items-center gap-2 border-b border-[#253c54] pb-3">
            <Plus className="w-5 h-5 text-[#ffd700]" />
            <h2 className="text-xl text-[#7ae4e7] uppercase tracking-wide brawl-shadow-sm">
              Nova Carreira (Be a Pro)
            </h2>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-xs uppercase tracking-wider text-[#7ae4e7] mb-1.5">
                Seu Nick no Brawlhalla
              </label>
              <input
                type="text"
                value={playerName}
                onChange={(e) => setPlayerName(e.target.value)}
                placeholder="Ex: Vitor"
                className="w-full rounded-lg border-2 border-[#2c4763] bg-[#0e1a26] px-3.5 py-2.5 text-sm text-white focus:border-[#38b6ff] focus:outline-none"
                required
              />
            </div>

            <div>
              <label className="block text-xs uppercase tracking-wider text-[#7ae4e7] mb-1.5">
                Servidor Oficial
              </label>
              <select
                value={region}
                onChange={(e) => setRegion(e.target.value)}
                className="w-full rounded-lg border-2 border-[#2c4763] bg-[#0e1a26] px-3.5 py-2.5 text-sm text-white focus:border-[#38b6ff] focus:outline-none"
              >
                {meta.regions.map((r) => (
                  <option key={r} value={r}>
                    {r}
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Selected Legend Spotlight + Real 4-Stat Pip Bars */}
          {selectedLegend && (
            <div className="rounded-lg bg-[#0f1c29] border-2 border-[#2a4561] p-3.5 flex flex-col sm:flex-row items-center gap-4">
              <LegendAvatar src={selectedLegend.portrait_url} name={selectedLegend.name} size="lg" borderColor="#ffd700" />
              <div className="flex-1 w-full">
                <div className="flex items-center justify-between mb-1">
                  <div className="text-lg text-[#ffd700] uppercase brawl-shadow-sm">{selectedLegend.name}</div>
                  <div className="text-xs text-[#7ae4e7]">
                    {selectedLegend.weapon1} &amp; {selectedLegend.weapon2}
                  </div>
                </div>
                <LegendPipBars
                  strength={selectedLegend.strength}
                  dexterity={selectedLegend.dexterity}
                  defense={selectedLegend.defense}
                  speed={selectedLegend.speed}
                />
              </div>
            </div>
          )}

          {/* Legend Portrait Grid */}
          <div className="space-y-2">
            <div className="flex items-center justify-between gap-2">
              <label className="text-xs uppercase tracking-wider text-[#7ae4e7]">
                Escolha sua Lenda Principal ({meta.legends.length} disponíveis)
              </label>
              <input
                type="text"
                value={legendSearch}
                onChange={(e) => setLegendSearch(e.target.value)}
                placeholder="Buscar lenda ou arma..."
                className="rounded border border-[#2c4763] bg-[#0e1a26] px-2.5 py-1 text-xs text-white focus:border-[#38b6ff] focus:outline-none w-48"
              />
            </div>
            <div className="grid grid-cols-4 sm:grid-cols-6 md:grid-cols-7 gap-2 max-h-48 overflow-y-auto pr-1">
              {filteredLegends.map((leg) => {
                const active = leg.name === mainLegend;
                return (
                  <button
                    type="button"
                    key={leg.hero_id}
                    onClick={() => setMainLegend(leg.name)}
                    title={`${leg.name} (${leg.weapon1} / ${leg.weapon2})`}
                    className={`rounded-lg border-2 p-1.5 flex flex-col items-center transition cursor-pointer ${
                      active
                        ? "border-[#ffd700] bg-[#2a3f57]"
                        : "border-[#23384d] bg-[#0f1c29] hover:border-[#38b6ff]"
                    }`}
                  >
                    <img
                      src={leg.portrait_url}
                      alt={leg.name}
                      onError={(e) => {
                        (e.currentTarget as HTMLImageElement).src = "/assets/legends/default.png";
                      }}
                      className="w-10 h-10 rounded-full object-cover bg-[#09121b]"
                    />
                    <span className="text-[10px] text-white truncate w-full text-center mt-1">{leg.name}</span>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Starting Rank Tier with Official Banners */}
          <div>
            <label className="block text-xs uppercase tracking-wider text-[#7ae4e7] mb-2">
              Elo Inicial da Carreira
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5">
              {START_TIERS.map((t) => (
                <button
                  type="button"
                  key={t.id}
                  onClick={() => setStartingTier(t.id)}
                  className={`rounded-lg border-2 p-2.5 flex flex-col items-center text-center transition cursor-pointer ${
                    startingTier === t.id
                      ? "border-[#ffd700] bg-[#223952]"
                      : "border-[#23384d] bg-[#0f1c29] hover:border-[#38b6ff]"
                  }`}
                >
                  <img src={t.banner} alt={t.title} className="w-10 h-14 object-contain mb-1" />
                  <div className="text-xs text-white">{t.title}</div>
                  <div className="text-[10px] text-[#9bb4cb] font-num">{t.sub}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Playstyle Archetype */}
          <div>
            <label className="block text-xs uppercase tracking-wider text-[#7ae4e7] mb-2">
              Estilo de Jogo
            </label>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-2">
              {meta.archetypes.map((arch) => (
                <button
                  type="button"
                  key={arch}
                  onClick={() => setArchetype(arch)}
                  className={`rounded-lg border-2 p-2.5 text-left transition cursor-pointer ${
                    archetype === arch
                      ? "border-[#38b6ff] bg-[#1d3954] text-white"
                      : "border-[#23384d] bg-[#0f1c29] text-[#b4c8db] hover:border-[#3b5d7d]"
                  }`}
                >
                  <div className="text-xs flex items-center gap-1.5 text-white">
                    <Shield className="w-3.5 h-3.5 text-[#7ae4e7]" /> {arch}
                  </div>
                  <div className="text-[10px] text-[#8fa9c2] mt-0.5 leading-snug">{ARCHETYPE_DESC[arch]}</div>
                </button>
              ))}
            </div>
          </div>

          {/* Replays Dir */}
          <div>
            <label className="block text-xs uppercase tracking-wider text-[#7ae4e7] mb-1.5 flex items-center gap-1.5">
              <FolderOpen className="w-3.5 h-3.5" /> Pasta de Replays (BrawlhallaReplays)
            </label>
            <input
              type="text"
              value={replaysDir}
              onChange={(e) => setReplaysDir(e.target.value)}
              className="w-full rounded-lg border-2 border-[#2c4763] bg-[#0e1a26] px-3 py-2 text-xs text-[#cde0f2]"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="brawl-btn-gold w-full py-3.5 text-base uppercase tracking-wider cursor-pointer disabled:opacity-50"
          >
            {submitting
              ? `Gerando Mundo (${meta.master_db_players ? meta.master_db_players.toLocaleString("pt-BR") : "45.000+"} Jogadores)...`
              : "Iniciar Jornada em Valhalla"}
          </button>
        </form>
      </div>

      {/* Save-Safe Auto-Updater & Backup Strip (GitHub Releases) */}
      <div className="mt-8 brawl-panel p-5 bg-[#101e2b] border-[#2d4d6e] space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="text-sm text-[#ffd700] uppercase tracking-wider flex items-center gap-2">
              <CloudDownload className="w-4 h-4 text-[#7ae4e7]" />
              Atualizações (GitHub Releases) &amp; Backup Seguro de Saves
            </h3>
            <p className="text-[11px] text-[#9cb5cc] mt-0.5">
              Versão instalada:{" "}
              <strong className="text-white font-num">
                v{updaterStatus?.current_version || meta.app_version || "0.13.0-alpha"}
              </strong>{" "}
              • Ao atualizar, apenas o executável é substituído e sua pasta{" "}
              <code className="text-[#7ae4e7]">data/valhalla_career.db</code> recebe backup automático em{" "}
              <code className="text-[#7ae4e7]">data/backups/</code>!
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={updaterBusy}
              onClick={handleBackupSaves}
              className="brawl-btn-slate px-3 py-1.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-45"
            >
              <HardDriveDownload className="w-3.5 h-3.5 text-[#3dd68c]" /> Backup Save (
              {updaterStatus?.backups?.length ?? 0})
            </button>
            <button
              type="button"
              disabled={updaterBusy}
              onClick={handleCheckUpdates}
              className="brawl-btn-blue px-3.5 py-1.5 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-45"
            >
              <RefreshCw className={`w-3.5 h-3.5 ${updaterBusy ? "animate-spin" : ""}`} /> Verificar Atualizações
            </button>
          </div>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={repoInput}
            onChange={(e) => setRepoInput(e.target.value)}
            placeholder="Repositório GitHub (ex: usuario/ProBrawlhallaCareer ou link do GitHub)"
            className="flex-1 min-w-64 rounded-lg border-2 border-[#2a4561] bg-[#0c1622] px-3 py-1.5 text-xs text-white focus:border-[#38b6ff] focus:outline-none"
          />
          <button
            type="button"
            disabled={updaterBusy}
            onClick={handleSaveRepo}
            className="brawl-btn-slate px-3 py-1.5 text-xs uppercase cursor-pointer disabled:opacity-45"
          >
            Salvar Repo
          </button>
        </div>

        {checkResult && (
          <div
            className={`rounded-xl border-2 p-3.5 text-xs space-y-2 ${
              checkResult.update_available
                ? "border-[#ffd700] bg-gradient-to-r from-[#2b220d] to-[#132538]"
                : "border-[#2a5440] bg-[#0e221b]"
            }`}
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                {checkResult.update_available ? (
                  <CloudDownload className="w-4 h-4 text-[#ffd700]" />
                ) : (
                  <CheckCircle2 className="w-4 h-4 text-[#3dd68c]" />
                )}
                <span className="text-white font-bold">{checkResult.message}</span>
              </div>
              <div className="flex flex-wrap items-center gap-2">
                {checkResult.release_url && (
                  <a
                    href={checkResult.release_url}
                    target="_blank"
                    rel="noreferrer"
                    className="brawl-btn-slate px-3 py-1 text-[11px] uppercase inline-flex items-center gap-1"
                  >
                    <ExternalLink className="w-3 h-3" /> Ver no GitHub
                  </a>
                )}
                {checkResult.update_available && checkResult.download_url && (
                  <button
                    type="button"
                    disabled={updaterBusy}
                    onClick={() => handleApplyUpdate(checkResult.download_url)}
                    className="brawl-btn-gold px-3.5 py-1.5 text-[11px] uppercase inline-flex items-center gap-1 cursor-pointer disabled:opacity-45"
                  >
                    <CloudDownload className="w-3.5 h-3.5" /> Atualizar Agora
                    {checkResult.asset_size_mb ? ` (${checkResult.asset_size_mb} MB)` : ""}
                  </button>
                )}
              </div>
            </div>
            {checkResult.release_notes && (
              <pre className="whitespace-pre-wrap text-[11px] text-[#c7d9ea] bg-[#0b1622] border border-[#243d54] rounded-lg p-2.5 max-h-36 overflow-y-auto font-sans">
                {checkResult.release_notes}
              </pre>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
