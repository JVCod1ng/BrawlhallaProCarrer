import React, { useEffect, useRef, useState } from "react";
import {
  Building2,
  ChevronLeft,
  ChevronRight,
  Coins,
  Crown,
  FileSpreadsheet,
  Flame,
  RefreshCw,
  Search,
  ShieldCheck,
  Sparkles,
  Trophy,
  UsersRound,
} from "lucide-react";
import { api } from "../api/client";
import { ChampionBadgesRow, LegendAvatar, OvrBadge, Panel, PlayerNameTag } from "../components/UiKit";
import type { MetaData, Player, UserDuoStatus } from "../types";

type RankingTab = "1v1" | "2v2" | "3v3" | "pr" | "orgs" | "mastery" | "awards" | "hall" | "earnings";

export function RankingsPage({
  careerId,
  meta,
  onOpenProfile,
  onNotify,
  onDatabaseUpdated,
}: {
  careerId: number;
  meta: MetaData;
  onOpenProfile?: (playerId: number) => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
  onDatabaseUpdated: () => Promise<void>;
}) {
  const [tab, setTab] = useState<RankingTab>("1v1");
  const [region, setRegion] = useState("ALL");
  const [tier, setTier] = useState("ALL");
  const [search, setSearch] = useState("");
  const [sortBy, setSortBy] = useState("elo_1v1");
  const [sortBy2v2, setSortBy2v2] = useState("elo_2v2");
  const [sortBy3v3, setSortBy3v3] = useState("elo_3v3");
  const [legendFilter, setLegendFilter] = useState("ALL");
  const [retiredOnly, setRetiredOnly] = useState(false);
  const [page, setPage] = useState(1);

  const [players, setPlayers] = useState<Player[]>([]);
  const [duos, setDuos] = useState<any[]>([]);
  const [trios, setTrios] = useState<any[]>([]);
  const [orgs, setOrgs] = useState<any[]>([]);
  const [masteryEntries, setMasteryEntries] = useState<any[]>([]);
  const [allLegends, setAllLegends] = useState<string[]>([]);
  const [awardsData, setAwardsData] = useState<any | null>(null);
  const [awardsSplitKey, setAwardsSplitKey] = useState<string | undefined>(undefined);
  const [hallData, setHallData] = useState<any | null>(null);
  const [hallCategory, setHallCategory] = useState<string>("ALL");
  const [userDuoStatus, setUserDuoStatus] = useState<UserDuoStatus | null>(null);
  const [total1v1, setTotal1v1] = useState(0);
  const [totalPages1v1, setTotalPages1v1] = useState(1);
  const [total2v2, setTotal2v2] = useState(0);
  const [totalPages2v2, setTotalPages2v2] = useState(1);
  const [total3v3, setTotal3v3] = useState(0);
  const [totalPages3v3, setTotalPages3v3] = useState(1);
  const [totalMastery, setTotalMastery] = useState(0);
  const [totalPagesMastery, setTotalPagesMastery] = useState(1);

  const [importing, setImporting] = useState(false);
  const [syncingApi, setSyncingApi] = useState(false);
  const loadSeqRef = useRef(0);

  const effectiveSort1v1 = tab === "pr" ? "pr_score_1v1" : tab === "earnings" ? "earnings" : sortBy;

  async function load(targetPage = page) {
    const reqId = ++loadSeqRef.current;
    try {
      const regParam = region === "ALL" ? undefined : region;
      if (tab === "hall") {
        const res = await api.getHallOfFame(careerId, hallCategory);
        if (reqId !== loadSeqRef.current) return;
        setHallData(res);
      } else if (tab === "awards") {
        const res = await api.getSeasonAwards(careerId, awardsSplitKey);
        if (reqId !== loadSeqRef.current) return;
        setAwardsData(res);
      } else if (tab === "orgs") {
        const res = await api.getOrgsRanking(careerId, { region: regParam, search });
        if (reqId !== loadSeqRef.current) return;
        setOrgs(res.orgs || []);
      } else if (tab === "mastery") {
        const res = await api.getMasteryRanking(careerId, {
          legend: legendFilter === "ALL" ? undefined : legendFilter,
          region: regParam,
          search,
          page: targetPage,
          page_size: 50,
        });
        if (reqId !== loadSeqRef.current) return;
        setMasteryEntries(res.entries || []);
        setTotalMastery(res.total || 0);
        setTotalPagesMastery(res.total_pages || 1);
        if (res.all_legends?.length) setAllLegends(res.all_legends);
      } else if (tab === "3v3") {
        const res = await api.getTriosRanking(careerId, {
          region: regParam,
          search,
          sort_by: sortBy3v3,
          page: targetPage,
          page_size: 50,
        });
        if (reqId !== loadSeqRef.current) return;
        setTrios(res.trios || []);
        setTotal3v3(res.total || 0);
        setTotalPages3v3(res.total_pages || 1);
      } else {
        const res = await api.getRankings(careerId, {
          region: regParam,
          tier: tier === "ALL" ? undefined : tier,
          search,
          retired_only: retiredOnly,
          sort_by: effectiveSort1v1,
          sort_by_2v2: sortBy2v2,
          page: targetPage,
          page_size: 50,
        });
        if (reqId !== loadSeqRef.current) return;
        setPlayers(res.players_1v1);
        setDuos(res.duos_2v2);
        setUserDuoStatus(res.user_duo_status);
        setTotal1v1(res.total_1v1);
        setTotalPages1v1(res.total_pages_1v1);
        setTotal2v2(res.total_2v2);
        setTotalPages2v2(res.total_pages_2v2);
      }
    } catch (err: any) {
      if (reqId !== loadSeqRef.current) return;
      onNotify(err.message, "err");
    }
  }

  useEffect(() => {
    setPage(1);
    load(1);
  }, [careerId, tab, region, tier, search, sortBy, sortBy2v2, sortBy3v3, legendFilter, retiredOnly, awardsSplitKey, hallCategory]);

  useEffect(() => {
    load(page);
  }, [page]);

  async function handleImportExcel(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    setImporting(true);
    try {
      const res = await api.importExcel(careerId, file);
      onNotify(
        `Planilha importada! ${res.imported} novos, ${res.updated} atualizados e ${res.orgs_created} org(s) criada(s).`
      );
      await load(1);
      await onDatabaseUpdated();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setImporting(false);
      e.target.value = "";
    }
  }

  async function handleSyncOfficialApi() {
    setSyncingApi(true);
    try {
      const res = await api.syncOfficialDatabase();
      onNotify(res.message || "Sincronização com a API oficial iniciada em segundo plano!");
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setSyncingApi(false);
    }
  }

  const activeTotalPages =
    tab === "2v2"
      ? totalPages2v2
      : tab === "3v3"
        ? totalPages3v3
        : tab === "mastery"
          ? totalPagesMastery
          : tab === "orgs" || tab === "awards" || tab === "hall"
            ? 1
            : totalPages1v1;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
            <Trophy className="w-6 h-6" /> Rankings Oficiais ({total1v1.toLocaleString("pt-BR")} Players • {total2v2.toLocaleString("pt-BR")} Duplas)
          </h1>
          <p className="text-xs text-[#9cb5cc]">
            Mundo Vivo com evolução semanal de ELO, OVR e contratações •{" "}
            <span className="text-[#ffd700]">Power Ranking (PR)</span> oficial define os Seeds nos Campeonatos • Ranking de{" "}
            <span className="text-[#3dd68c]">Earnings (USD)</span>.
          </p>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={handleSyncOfficialApi}
            disabled={syncingApi}
            className="brawl-btn-blue px-3.5 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-50"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncingApi ? "animate-spin" : ""}`} /> Atualizar via API Oficial
          </button>

          <label className="brawl-btn-slate px-3.5 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer">
            <FileSpreadsheet className="w-4 h-4 text-[#3dd68c]" />
            {importing ? "Importando..." : "Importar Excel (.xlsx)"}
            <input type="file" accept=".xlsx,.xlsm,.csv" className="hidden" onChange={handleImportExcel} />
          </label>
        </div>
      </div>

      {/* Contextual Info Banner for PR / Earnings / 2v2 MD10 */}
      {tab === "pr" && (
        <div className="rounded-xl border-2 border-[#38b6ff] bg-gradient-to-r from-[#122b40] to-[#1a2840] p-3.5 flex items-center gap-3 text-xs text-[#d6ecff]">
          <Flame className="w-5 h-5 text-[#ffd700] shrink-0" />
          <div>
            <strong className="text-[#ffd700] uppercase">Power Ranking (PR) Oficial — Seeding de Campeonatos:</strong>{" "}
            Calculado dinamicamente a partir dos seus resultados recentes em Camps (com decaimento temporal), títulos, consistência competitiva e Ladder ao vivo. O PR define os <strong>Seeds #1 → #1024</strong> em todos os torneios!
          </div>
        </div>
      )}

      {tab === "earnings" && (
        <div className="rounded-xl border-2 border-[#2fa36b] bg-gradient-to-r from-[#102e23] to-[#132634] p-3.5 flex items-center gap-3 text-xs text-[#d1fae5]">
          <Coins className="w-5 h-5 text-[#ffd700] shrink-0" />
          <div>
            <strong className="text-[#ffd700] uppercase">Ranking Mundial de Earnings (Premiações Acumuladas):</strong>{" "}
            Acompanhe os maiores campeões financeiros da história do circuito — atualizado automaticamente após cada Brawltalha, ORG Cup, Seasonal, LAN e BCX em todas as 9 regiões!
          </div>
        </div>
      )}

      {tab === "2v2" && userDuoStatus && (
        <div
          className={`rounded-xl border-2 p-4 flex flex-wrap items-center justify-between gap-4 ${
            userDuoStatus.md10_completed
              ? "border-[#38b6ff] bg-[#132b40]"
              : "border-[#e0a518] bg-[#2a2310]"
          }`}
        >
          <div className="flex items-center gap-3.5">
            <img
              src={userDuoStatus.rank_info.icon_url}
              alt={userDuoStatus.rank_info.tier_pt}
              className="w-11 h-11 object-contain"
            />
            <div>
              <div className="flex items-center gap-2">
                <span className="text-sm text-white uppercase brawl-shadow-sm">{userDuoStatus.team_name}</span>
                {userDuoStatus.md10_completed ? (
                  <span className="rounded bg-[#38b6ff] text-[#0c1622] px-2 py-0.5 text-[10px] uppercase font-num">
                    RANK #{userDuoStatus.rank_2v2}
                  </span>
                ) : (
                  <span className="rounded bg-[#ffd700] text-[#0c1622] px-2 py-0.5 text-[10px] uppercase font-num">
                    MD10: {userDuoStatus.md10_games}/10
                  </span>
                )}
              </div>
              <div className="text-xs text-[#c7d9ea] mt-0.5">
                {userDuoStatus.md10_completed ? (
                  <>
                    ELO 2v2: <strong className="text-[#ffd700] font-num">{userDuoStatus.elo_2v2}</strong> (Peak{" "}
                    <span className="font-num">{userDuoStatus.peak_elo_2v2}</span>) • {userDuoStatus.wins}V -{" "}
                    {userDuoStatus.losses}D • Química {userDuoStatus.chemistry}/100
                  </>
                ) : (
                  <span className="inline-flex items-center gap-1.5 text-[#f2df9f]">
                    <ShieldCheck className="w-3.5 h-3.5 text-[#ffd700]" />
                    Complete <strong>{10 - userDuoStatus.md10_games} partida(s)</strong> na fila Ranked 2v2 ou Camps 2v2 para revelar seu ELO Oficial neste ranking!
                  </span>
                )}
              </div>
            </div>
          </div>

          {!userDuoStatus.md10_completed && (
            <div className="w-44">
              <div className="flex justify-between text-[10px] text-[#ffd700] font-num mb-1">
                <span>CALIBRAGEM MD10</span>
                <span>{userDuoStatus.md10_games}/10</span>
              </div>
              <div className="h-2.5 rounded-full bg-[#101e2b] border border-[#b0861c] overflow-hidden">
                <div
                  className="h-full bg-[#ffd700] transition-all"
                  style={{ width: `${Math.min(100, (userDuoStatus.md10_games / 10) * 100)}%` }}
                />
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "orgs" && (
        <div className="rounded-xl border-2 border-[#f59e0b] bg-gradient-to-r from-[#2c210e] to-[#132638] p-3.5 flex items-center gap-3 text-xs text-[#fde68a]">
          <Building2 className="w-5 h-5 text-[#ffd700] shrink-0" />
          <div>
            <strong className="text-[#ffd700] uppercase">Ranking Mundial das Guildas / ORGs (Power Ranking dos Membros):</strong>{" "}
            Classificação oficial das Organizações &amp; Clãs com base na soma do <strong>PR Score</strong> de todos os seus membros ativos! Contrate estrelas e evolua seu elenco na aba ORG para liderar o topo!
          </div>
        </div>
      )}

      {tab === "mastery" && (
        <div className="rounded-xl border-2 border-[#ec4899] bg-gradient-to-r from-[#2e1227] to-[#122238] p-3.5 flex items-center gap-3 text-xs text-[#fbcfe8]">
          <Sparkles className="w-5 h-5 text-[#ffd700] shrink-0" />
          <div>
            <strong className="text-[#ffd700] uppercase">Ranking Global de Maestria das Lendas ({totalMastery.toLocaleString("pt-BR")} registros):</strong>{" "}
            TODOS os jogadores (você + todos os NPCs do mundo) ganham XP de Lenda conforme jogam partidas Ranked e Camps — desbloqueando o <strong>Nome Dourado (Nv. 100)</strong> organicamente!
          </div>
        </div>
      )}

      {tab === "3v3" && (
        <div className="rounded-xl border-2 border-[#38b6ff] bg-gradient-to-r from-[#112a3e] to-[#1d1c3a] p-3.5 flex items-center gap-3 text-xs text-[#d6ecff]">
          <UsersRound className="w-5 h-5 text-[#7ae4e7] shrink-0" />
          <div>
            <strong className="text-[#ffd700] uppercase">Ladder Oficial 3v3 Trios ({total3v3.toLocaleString("pt-BR")} Trios):</strong>{" "}
            Classificação dos esquadrões 3v3 de Triples &amp; Crew Battle em todas as regiões! Monte seu Trio na aba <strong>Trio 3v3</strong> e complete a MD10 na Ranked 3v3.
          </div>
        </div>
      )}

      {tab === "awards" && (
        <div className="rounded-xl border-2 border-[#ffd700] bg-gradient-to-r from-[#2e230a] via-[#1c2338] to-[#112334] p-3.5 flex items-center gap-3 text-xs text-[#fef3c7]">
          <Crown className="w-5 h-5 text-[#ffd700] shrink-0" />
          <div>
            <strong className="text-[#ffd700] uppercase">Prêmio Top 20 Semestral (Estilo HLTV):</strong>{" "}
            Ao final de cada semestre (Pós-Midseason em 16 Jun e Pós-BCX em 18 Nov), os <strong>20 melhores jogadores do mundo</strong> são coroados oficialmente com base em títulos, Top 8 em campeonatos, Peak ELO e consistência competitiva!
          </div>
        </div>
      )}

      {tab === "hall" && (
        <div className="rounded-xl border-2 border-[#a855f7] bg-gradient-to-r from-[#28123c] via-[#1c1a3a] to-[#112334] p-3.5 flex items-center gap-3 text-xs text-[#f3e8ff]">
          <Sparkles className="w-5 h-5 text-[#f472b6] shrink-0" />
          <div>
            <strong className="text-[#ffd700] uppercase">Hall da Fama &amp; Linha do Tempo da Carreira:</strong>{" "}
            A memória permanente do seu save — acompanhe ano a ano os campeões de <strong>BCX &amp; Midseason</strong>, <strong>MVPs #1 HLTV</strong>, <strong>Eras do Meta</strong>, <strong>Aposentadorias</strong>, <strong>Roster Shuffles</strong> e seus próprios marcos!
          </div>
        </div>
      )}

      {/* Corehalla-Style Filters Toolbar */}
      <div className="brawl-panel p-4 flex flex-wrap items-center gap-3">
        <div className="flex flex-wrap rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] p-0.5 text-xs">
          {(
            [
              { id: "1v1", label: "1v1 Ladder", activeCls: "bg-[#38b6ff] text-[#0c1622]" },
              { id: "2v2", label: "2v2 Duplas", activeCls: "bg-[#ffd700] text-[#0c1622]" },
              { id: "3v3", label: "3v3 Trios", activeCls: "bg-[#06b6d4] text-[#0c1622]" },
              { id: "pr", label: "PR Score", activeCls: "bg-[#a855f7] text-white" },
              { id: "orgs", label: "Guildas / ORGs", activeCls: "bg-[#f59e0b] text-[#0c1622]" },
              { id: "mastery", label: "Maestria Lendas", activeCls: "bg-[#ec4899] text-white" },
              { id: "awards", label: "Top 20 (HLTV)", activeCls: "bg-gradient-to-r from-[#f59e0b] to-[#ffd700] text-[#0c1622] font-bold" },
              { id: "hall", label: "Hall da Fama", activeCls: "bg-gradient-to-r from-[#8b5cf6] to-[#ec4899] text-white font-bold" },
              { id: "earnings", label: "Earnings", activeCls: "bg-[#3dd68c] text-[#0c1622]" },
            ] as const
          ).map((t) => (
            <button
              key={t.id}
              onClick={() => {
                setTab(t.id);
                setPage(1);
              }}
              className={`px-2.5 py-1.5 rounded uppercase cursor-pointer transition ${
                tab === t.id ? t.activeCls : "text-[#9cb5cc] hover:text-white"
              }`}
            >
              {t.label}
            </button>
          ))}
        </div>

        {tab === "hall" && (
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            {[
              { id: "ALL", label: "Todos" },
              { id: "bcx_champ", label: "🏆 BCX / LAN" },
              { id: "hltv_mvp", label: "👑 MVP HLTV" },
              { id: "meta_era", label: "⚔️ Eras do Meta" },
              { id: "retirement", label: "🎖️ Aposentadorias" },
              { id: "roster_shuffle", label: "🔄 Roster Shuffle" },
              { id: "user_milestone", label: "⭐ Seus Marcos" },
            ].map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setHallCategory(cat.id)}
                className={`rounded-lg border px-2.5 py-1.5 uppercase cursor-pointer transition ${
                  hallCategory === cat.id
                    ? "border-[#c084fc] bg-[#2e1445] text-[#f5d0fe] font-bold"
                    : "border-[#2a4561] bg-[#0e1a26] text-[#9cb5cc] hover:text-white"
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>
        )}

        {tab === "awards" && awardsData?.splits?.length > 0 && (
          <select
            value={awardsSplitKey ?? awardsData.selected_split_key ?? "live"}
            onChange={(e) => setAwardsSplitKey(e.target.value)}
            className="rounded-lg border-2 border-[#ffd700]/70 bg-[#0e1a26] px-3 py-2 text-xs text-[#ffd700] font-semibold"
          >
            {awardsData.splits.map((sp: any) => (
              <option key={sp.split_key} value={sp.split_key}>
                {sp.is_live ? `🔴 ${sp.split_label}` : `🏆 ${sp.split_label}`}
              </option>
            ))}
          </select>
        )}

        {tab !== "awards" && tab !== "hall" && (
        <>
        <div className="relative flex-1 min-w-44">
          <Search className="w-4 h-4 text-[#7c97b0] absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder={
              tab === "orgs"
                ? "Buscar ORG ou TAG..."
                : tab === "mastery"
                  ? "Buscar jogador ou lenda..."
                  : tab === "3v3"
                    ? "Buscar trio ou jogador..."
                    : tab === "2v2"
                      ? "Buscar dupla, jogador, lenda ou org..."
                      : "Buscar jogador, lenda ou org..."
            }
            className="w-full rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] pl-9 pr-3 py-2 text-xs text-white focus:border-[#38b6ff] focus:outline-none"
          />
        </div>

        <select
          value={region}
          onChange={(e) => setRegion(e.target.value)}
          className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
        >
          <option value="ALL">Todos Servidores (9)</option>
          {meta.regions.map((r) => (
            <option key={r} value={r}>
              {r}
            </option>
          ))}
        </select>

        {tab === "mastery" && (
          <select
            value={legendFilter}
            onChange={(e) => setLegendFilter(e.target.value)}
            className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
          >
            <option value="ALL">Todas as Lendas ({allLegends.length || meta.legends.length})</option>
            {(allLegends.length > 0 ? allLegends : meta.legends.map((l) => l.name)).map((leg) => (
              <option key={leg} value={leg}>
                {leg}
              </option>
            ))}
          </select>
        )}

        {tab !== "earnings" && tab !== "orgs" && tab !== "mastery" && tab !== "3v3" && (
          <select
            value={tier}
            onChange={(e) => setTier(e.target.value)}
            className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
          >
            <option value="ALL">Todos Elos</option>
            <option value="Valhallan">Valhallan</option>
            <option value="Diamond">Diamante (2000+)</option>
            <option value="Platinum">Platina (1680-1999)</option>
            <option value="Gold">Ouro (1390-1679)</option>
            <option value="Silver">Prata (&lt;1390)</option>
          </select>
        )}

        {tab === "3v3" && (
          <select
            value={sortBy3v3}
            onChange={(e) => setSortBy3v3(e.target.value)}
            className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
          >
            <option value="elo_3v3">Ordenar: ELO 3v3</option>
            <option value="pr_score">Ordenar: PR 3v3</option>
            <option value="wins">Ordenar: Vitórias</option>
            <option value="chemistry">Ordenar: Química</option>
          </select>
        )}

        {tab === "1v1" && (
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
          >
            <option value="elo_1v1">Ordenar: ELO 1v1</option>
            <option value="pr_score_1v1">Ordenar: Power Ranking (PR)</option>
            <option value="overall">Ordenar: Overall</option>
            <option value="earnings">Ordenar: Earnings (USD)</option>
            <option value="circuit_points_1v1">Ordenar: Circuit Points</option>
            <option value="potential">Ordenar: Potencial</option>
          </select>
        )}

        {tab === "2v2" && (
          <select
            value={sortBy2v2}
            onChange={(e) => setSortBy2v2(e.target.value)}
            className="rounded-lg border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
          >
            <option value="elo_2v2">Ordenar: ELO 2v2</option>
            <option value="pr_score">Ordenar: PR 2v2 (Seeds)</option>
            <option value="peak_elo_2v2">Ordenar: Peak ELO 2v2</option>
            <option value="circuit_points">Ordenar: Circuit Points</option>
            <option value="chemistry">Ordenar: Química</option>
            <option value="wins">Ordenar: Vitórias</option>
          </select>
        )}

        {tab !== "2v2" && tab !== "3v3" && tab !== "orgs" && tab !== "mastery" && (
          <button
            onClick={() => setRetiredOnly((v) => !v)}
            title="The Originals e aposentados que atingiram 95+ OVR na carreira"
            className={`inline-flex items-center gap-1.5 rounded-lg border-2 px-3 py-2 text-xs uppercase cursor-pointer ${
              retiredOnly
                ? "border-[#ffd700] bg-[#3b2f0b] text-[#ffd700]"
                : "border-[#2a4561] bg-[#0e1a26] text-[#b4c8db]"
            }`}
          >
            <Crown className="w-3.5 h-3.5 text-[#ffd700]" /> Legends (95+ OVR)
          </button>
        )}
        </>
        )}
      </div>

      {/* Prestige & Champion Badges Legend Bar */}
      {tab !== "awards" && tab !== "hall" && (
      <div className="rounded-lg bg-[#101e2b] border border-[#243d55] px-3.5 py-2 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-[11px] text-[#9cb5cc]">
        <span className="inline-flex items-center gap-1.5">
          <span className="brawl-gold-name">Nome Dourado</span>
          <span className="rounded bg-gradient-to-b from-[#ffe26a] to-[#cc8a00] text-[#141105] px-1 text-[9px] font-num font-bold">
            LV.100
          </span>
          <span>= Lenda Nv. 100</span>
        </span>
        <span className="inline-flex items-center gap-1.5">
          <ChampionBadgesRow badges={{ bcx_1v1: 1, bcx_2v2: 0, midseason_1v1: 0, midseason_2v2: 0 }} size="xs" />
          <span>Campeão BCX 1v1</span>
        </span>
        <span className="inline-flex items-center gap-1.5">
          <ChampionBadgesRow badges={{ bcx_1v1: 0, bcx_2v2: 1, midseason_1v1: 0, midseason_2v2: 0 }} size="xs" />
          <span>Campeão BCX 2v2</span>
        </span>
        <span className="inline-flex items-center gap-1.5">
          <ChampionBadgesRow badges={{ bcx_1v1: 0, bcx_2v2: 0, midseason_1v1: 1, midseason_2v2: 0 }} size="xs" />
          <span>Midseason 1v1</span>
        </span>
        <span className="inline-flex items-center gap-1.5">
          <ChampionBadgesRow badges={{ bcx_1v1: 0, bcx_2v2: 0, midseason_1v1: 0, midseason_2v2: 1 }} size="xs" />
          <span>Midseason 2v2</span>
        </span>
      </div>
      )}

      {/* Tables (ZERO "Bot Difficulty" column!) */}
      <Panel className="p-0 overflow-hidden">
        <div className="overflow-x-auto">
          {tab === "hall" ? (
            <div className="p-5 space-y-6">
              {!hallData ? (
                <div className="p-8 text-center text-xs text-[#8ba5bf]">Carregando Hall da Fama &amp; Linha do Tempo...</div>
              ) : (
                <>
                  {/* KPI Summary Strip */}
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3 font-num">
                    <div className="rounded-xl border border-[#4c2f7a] bg-[#161029] p-3 text-center">
                      <div className="text-[10px] uppercase text-[#d8b4fe]">Marcos na História</div>
                      <div className="text-2xl font-bold text-white mt-0.5">{hallData.counts?.total_events ?? 0}</div>
                    </div>
                    <div className="rounded-xl border border-[#8f6c18] bg-[#241c09] p-3 text-center">
                      <div className="text-[10px] uppercase text-[#fde68a]">Lendas Aposentadas</div>
                      <div className="text-2xl font-bold text-[#ffd700] mt-0.5">{hallData.counts?.retired_legends ?? 0}</div>
                    </div>
                    <div className="rounded-xl border border-[#9a3412] bg-[#29120c] p-3 text-center">
                      <div className="text-[10px] uppercase text-[#fdba74]">Rivalidades Oficiais</div>
                      <div className="text-2xl font-bold text-[#fb923c] mt-0.5">{hallData.counts?.official_rivalries ?? 0}</div>
                    </div>
                  </div>

                  {/* Year-by-Year Timeline */}
                  <div className="space-y-4">
                    <div className="flex items-center justify-between border-b border-[#243d55] pb-2">
                      <h2 className="text-base uppercase font-bold text-[#ffd700]">
                        📜 Linha do Tempo da Carreira (Ano a Ano)
                      </h2>
                      <span className="text-[11px] text-[#8ba5bf]">
                        {hallData.timeline?.length || 0} ano(s) registrado(s)
                      </span>
                    </div>

                    {!hallData.timeline?.length ? (
                      <div className="rounded-xl border border-[#243d55] bg-[#0d1926] p-6 text-center text-xs text-[#8ba5bf]">
                        Nenhum marco encontrado nesta categoria ainda — avance a temporada, dispute Camps e faça história!
                      </div>
                    ) : (
                      <div className="space-y-5">
                        {hallData.timeline.map((grp: any) => (
                          <div key={grp.year} className="space-y-2">
                            <div className="flex items-center gap-2.5">
                              <span className="rounded-lg bg-gradient-to-r from-[#8b5cf6] to-[#ec4899] px-3 py-1 font-num text-sm font-extrabold text-white shadow">
                                {grp.year}
                              </span>
                              <div className="flex-1 h-px bg-[#243d55]" />
                              <span className="text-[10px] text-[#7c97b0] font-num">
                                {grp.events.length} evento(s)
                              </span>
                            </div>

                            <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                              {grp.events.map((ev: any) => {
                                const catStyle: Record<string, { badge: string; border: string; label: string }> = {
                                  bcx_champ: { badge: "bg-[#3b2c06] text-[#ffd700] border-[#f5c52b]", border: "border-[#b0861c]/70", label: "🏆 BCX / LAN" },
                                  hltv_mvp: { badge: "bg-[#3b2108] text-[#fbbf24] border-[#f59e0b]", border: "border-[#d97706]/70", label: "👑 MVP HLTV" },
                                  meta_era: { badge: "bg-[#132c45] text-[#7ae4e7] border-[#38b6ff]", border: "border-[#2c5d87]", label: "⚔️ ERA DO META" },
                                  newgen_class: { badge: "bg-[#0e3240] text-[#67e8f9] border-[#06b6d4]", border: "border-[#0891b2]/70", label: "🌟 NEWGENS" },
                                  retirement: { badge: "bg-[#2e2412] text-[#fcd34d] border-[#ca8a04]", border: "border-[#854d0e]/70", label: "🎖️ HALL DA FAMA" },
                                  roster_shuffle: { badge: "bg-[#2a153d] text-[#e879f9] border-[#c084fc]", border: "border-[#9333ea]/70", label: "🔄 ROSTER SHUFFLE" },
                                  user_milestone: { badge: "bg-[#103324] text-[#6ee7b7] border-[#10b981]", border: "border-[#059669]/80", label: "⭐ SEU MARCO" },
                                };
                                const st = catStyle[ev.category] || {
                                  badge: "bg-[#192c40] text-[#b4c8db] border-[#325475]",
                                  border: "border-[#263f59]",
                                  label: ev.category,
                                };
                                return (
                                  <div
                                    key={ev.id}
                                    className={`rounded-xl border bg-[#0f1c2a] p-3.5 space-y-1.5 ${st.border}`}
                                  >
                                    <div className="flex items-center justify-between gap-2">
                                      <span className={`rounded border px-2 py-0.5 text-[10px] font-bold uppercase ${st.badge}`}>
                                        {st.label}
                                      </span>
                                      <span className="font-num text-[10px] text-[#7c97b0]">
                                        {ev.event_date || ev.year}
                                        {ev.region ? ` • ${ev.region}` : ""}
                                      </span>
                                    </div>
                                    <div className="text-xs sm:text-sm font-bold text-white leading-snug">
                                      {ev.title}
                                    </div>
                                    {ev.subtitle && (
                                      <p className="text-[11px] text-[#9cb5cc] leading-relaxed">{ev.subtitle}</p>
                                    )}
                                    <div className="flex flex-wrap items-center gap-2 pt-0.5">
                                      {ev.player_id && ev.player_name && (
                                        <button
                                          type="button"
                                          onClick={() => onOpenProfile?.(ev.player_id)}
                                          className="text-[11px] text-[#7ae4e7] hover:text-[#ffd700] hover:underline font-semibold cursor-pointer"
                                        >
                                          Ver perfil de {ev.player_name} →
                                        </button>
                                      )}
                                      {ev.meta_era && (
                                        <span className="rounded bg-[#132638] border border-[#2b4c6b] px-2 py-0.5 text-[10px] text-[#7ae4e7]">
                                          Meta: {ev.meta_era}
                                        </span>
                                      )}
                                    </div>
                                  </div>
                                );
                              })}
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>

                  {/* Bottom 2-column showcase: Retired Legends Wall & Official Rivalries */}
                  <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 pt-2 border-t border-[#243d55]">
                    {/* Legends Wall */}
                    <div className="rounded-xl border border-[#8f6c18]/70 bg-[#141720] p-4 space-y-3">
                      <div className="text-xs font-bold uppercase text-[#ffd700] flex items-center gap-1.5">
                        <Crown className="w-4 h-4" /> Mural das Lendas • 95+ OVR ({hallData.legends_wall?.length || 0})
                      </div>
                      <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                        {(hallData.legends_wall || []).map((lg: any) => (
                          <button
                            key={lg.id}
                            type="button"
                            onClick={() => onOpenProfile?.(lg.id)}
                            className="w-full text-left rounded-lg border border-[#3a3016] bg-[#1b1a14] hover:border-[#ffd700] p-2 flex items-center justify-between gap-2 cursor-pointer transition"
                          >
                            <div className="flex items-center gap-2 min-w-0">
                              <LegendAvatar src={lg.portrait} name={lg.main_legend} size="xs" borderColor="#ffd700" />
                              <div className="min-w-0">
                                <div className="text-xs font-bold text-[#fde68a] truncate">{lg.name}</div>
                                <div className="text-[10px] text-[#9cb5cc]">
                                  {lg.region} • {lg.main_legend} • {lg.age}a
                                </div>
                              </div>
                            </div>
                            <div className="text-right font-num shrink-0">
                              <div className="text-[11px] font-bold text-[#3dd68c]">
                                ${Math.round(lg.earnings || 0).toLocaleString("en-US")}
                              </div>
                              <div className="text-[9px] text-[#ffd700]">
                                {lg.bcx_titles > 0 ? `${lg.bcx_titles}x BCX` : `${lg.total_titles} título(s)`}
                              </div>
                            </div>
                          </button>
                        ))}
                      </div>
                    </div>

                    {/* Official Rivalries */}
                    <div className="rounded-xl border border-[#9a3412]/70 bg-[#1a1114] p-4 space-y-3">
                      <div className="text-xs font-bold uppercase text-[#fb923c] flex items-center gap-1.5">
                        <Flame className="w-4 h-4" /> Rivalidades &amp; H2H ({hallData.rivalries?.length || 0})
                      </div>
                      {!hallData.rivalries?.length ? (
                        <p className="text-[11px] text-[#8ba5bf]">
                          Enfrente o mesmo adversário em campeonatos ou Ranked para criar Rivalidades Oficiais!
                        </p>
                      ) : (
                        <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
                          {hallData.rivalries.map((rv: any) => (
                            <button
                              key={rv.opponent_id}
                              type="button"
                              onClick={() => onOpenProfile?.(rv.opponent_id)}
                              className={`w-full text-left rounded-lg border p-2 flex items-center justify-between gap-2 cursor-pointer transition ${
                                rv.is_official
                                  ? "border-[#f97316] bg-[#2b120e]"
                                  : "border-[#362833] bg-[#161522] hover:border-[#fb923c]"
                              }`}
                            >
                              <div className="flex items-center gap-2 min-w-0">
                                <LegendAvatar
                                  src={rv.portrait}
                                  name={rv.main_legend}
                                  size="xs"
                                  borderColor={rv.is_official ? "#f97316" : "#64748b"}
                                />
                                <div className="min-w-0">
                                  <div className="text-xs font-bold text-white truncate">
                                    {rv.is_official ? "🔥 " : ""}
                                    {rv.tagged_name || rv.name}
                                  </div>
                                  <div className="text-[10px] text-[#fdba74] truncate">
                                    {rv.rivalry_title || `${rv.meetings_total} confrontos (${rv.camp_meetings} Camp)`}
                                  </div>
                                </div>
                              </div>
                              <div className="font-num text-xs shrink-0">
                                <span className="text-[#3dd68c] font-bold">{rv.user_wins}</span>
                                <span className="text-[#6f8ba6]">–</span>
                                <span className="text-[#ff6b81] font-bold">{rv.opp_wins}</span>
                              </div>
                            </button>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                </>
              )}
            </div>
          ) : tab === "awards" ? (
            <div className="p-5 space-y-5">
              {!awardsData ? (
                <div className="p-8 text-center text-xs text-[#8ba5bf]">Carregando premiação Top 20 Semestral...</div>
              ) : (
                <>
                  {/* Ceremony Header */}
                  <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[#253c54] pb-3">
                    <div>
                      <div className="text-[10px] uppercase tracking-wider text-[#ffd700] font-bold">
                        {awardsData.is_live_projection
                          ? "PROJEÇÃO AO VIVO DA TEMPORADA (ATUALIZADA CONFORME OS CAMPS E PEAK ELO)"
                          : "CERIMÔNIA OFICIAL FINALIZADA"}
                      </div>
                      <h2 className="text-xl text-white uppercase font-bold mt-0.5">
                        {awardsData.selected_split_label}
                      </h2>
                    </div>
                    <span
                      className={`rounded-full px-3 py-1 text-[11px] font-bold uppercase ${
                        awardsData.is_live_projection
                          ? "bg-[#1a334a] border border-[#38b6ff] text-[#7ae4e7]"
                          : "bg-[#3b2c06] border border-[#ffd700] text-[#ffd700]"
                      }`}
                    >
                      {awardsData.is_live_projection ? "Corrida em Aberto" : "Top 20 Oficial"}
                    </span>
                  </div>

                  {/* Top Spotlight Row: #1 MVP + Revelação + Melhor Dupla 2v2 */}
                  <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
                    {awardsData.top20?.[0] && (
                      <div className="rounded-2xl border-2 border-[#ffd700] bg-gradient-to-br from-[#33270a] via-[#1c2335] to-[#0f1c29] p-4 flex items-center gap-3.5 shadow-[0_0_24px_rgba(255,215,0,0.16)]">
                        <LegendAvatar
                          src={awardsData.top20[0].portrait}
                          name={awardsData.top20[0].main_legend}
                          size="md"
                          borderColor="#ffd700"
                        />
                        <div className="min-w-0 flex-1">
                          <div className="text-[10px] uppercase text-[#ffd700] font-bold flex items-center gap-1">
                            <Crown className="w-3.5 h-3.5" /> #1 MVP DO SEMESTRE
                          </div>
                          <button
                            onClick={() => onOpenProfile && awardsData.top20[0].player_id && onOpenProfile(awardsData.top20[0].player_id)}
                            className="text-base font-bold text-white hover:text-[#ffd700] hover:underline truncate block cursor-pointer text-left"
                          >
                            {awardsData.top20[0].tagged_name || awardsData.top20[0].player_name}
                          </button>
                          <div className="text-[11px] text-[#cbd5e1] mt-0.5 truncate">
                            {awardsData.top20[0].highlight_text}
                          </div>
                          <div className="mt-1.5 flex items-center gap-2 font-num text-xs">
                            <span className="rounded bg-[#ffd700] text-[#0c1622] px-2 py-0.5 font-extrabold">
                              Rating {Number(awardsData.top20[0].rating_score).toFixed(2)}
                            </span>
                            <span className="text-[#7ae4e7]">{awardsData.top20[0].region}</span>
                            <span className="text-[#fde68a]">OVR {awardsData.top20[0].overall}</span>
                          </div>
                        </div>
                      </div>
                    )}

                    {awardsData.breakout && (
                      <div className="rounded-2xl border-2 border-[#34d399]/80 bg-gradient-to-br from-[#0e2e24] via-[#132634] to-[#0f1c29] p-4 flex items-center gap-3.5">
                        <LegendAvatar
                          src={awardsData.breakout.portrait}
                          name={awardsData.breakout.main_legend}
                          size="md"
                          borderColor="#34d399"
                        />
                        <div className="min-w-0 flex-1">
                          <div className="text-[10px] uppercase text-[#6ee7b7] font-bold flex items-center gap-1">
                            <Sparkles className="w-3.5 h-3.5" /> REVELAÇÃO DO SEMESTRE
                          </div>
                          <button
                            onClick={() => onOpenProfile && awardsData.breakout.player_id && onOpenProfile(awardsData.breakout.player_id)}
                            className="text-base font-bold text-white hover:text-[#6ee7b7] hover:underline truncate block cursor-pointer text-left"
                          >
                            {awardsData.breakout.tagged_name || awardsData.breakout.player_name}
                          </button>
                          <div className="text-[11px] text-[#cbd5e1] mt-0.5 truncate">
                            {awardsData.breakout.highlight_text}
                          </div>
                          <div className="mt-1.5 flex items-center gap-2 font-num text-xs">
                            <span className="rounded bg-[#10b981] text-[#071612] px-2 py-0.5 font-extrabold">
                              Rating {Number(awardsData.breakout.rating_score).toFixed(2)}
                            </span>
                            <span className="text-[#7ae4e7]">{awardsData.breakout.region}</span>
                            <span className="text-[#6ee7b7]">OVR {awardsData.breakout.overall}</span>
                          </div>
                        </div>
                      </div>
                    )}

                    {awardsData.best_duo && (
                      <div className="rounded-2xl border-2 border-[#38b6ff]/80 bg-gradient-to-br from-[#102940] via-[#1b223b] to-[#0f1c29] p-4 flex items-center gap-3.5">
                        <LegendAvatar
                          src={awardsData.best_duo.portrait}
                          name={awardsData.best_duo.main_legend}
                          size="md"
                          borderColor="#38b6ff"
                        />
                        <div className="min-w-0 flex-1">
                          <div className="text-[10px] uppercase text-[#7ae4e7] font-bold flex items-center gap-1">
                            <Trophy className="w-3.5 h-3.5" /> MELHOR DUPLA 2V2
                          </div>
                          <button
                            onClick={() => onOpenProfile && awardsData.best_duo.player_id && onOpenProfile(awardsData.best_duo.player_id)}
                            className="text-sm font-bold text-white hover:text-[#7ae4e7] hover:underline truncate block cursor-pointer text-left"
                          >
                            {awardsData.best_duo.tagged_name || awardsData.best_duo.player_name}
                          </button>
                          <div className="text-[11px] text-[#cbd5e1] mt-0.5 truncate">
                            {awardsData.best_duo.highlight_text}
                          </div>
                          <div className="mt-1.5 flex items-center gap-2 font-num text-xs">
                            <span className="rounded bg-[#38b6ff] text-[#0c1622] px-2 py-0.5 font-extrabold">
                              Rating {Number(awardsData.best_duo.rating_score).toFixed(2)}
                            </span>
                            <span className="text-[#7ae4e7]">{awardsData.best_duo.region}</span>
                          </div>
                        </div>
                      </div>
                    )}
                  </div>

                  {/* Full Top 20 HLTV Table */}
                  <table className="w-full text-left text-xs corehalla-table">
                    <thead>
                      <tr>
                        <th className="py-3 px-3">Pos.</th>
                        <th className="py-3 px-3">Jogador</th>
                        <th className="py-3 px-3">Serv.</th>
                        <th className="py-3 px-3">Main</th>
                        <th className="py-3 px-3">OVR</th>
                        <th className="py-3 px-3">Peak 1v1 / 2v2</th>
                        <th className="py-3 px-3">Destaques do Semestre</th>
                        <th className="py-3 px-3 text-right">Rating HLTV</th>
                      </tr>
                    </thead>
                    <tbody>
                      {(awardsData.top20 || []).map((aw: any) => {
                        const rk = Number(aw.rank_num || 1);
                        const medalCls =
                          rk === 1
                            ? "text-[#ffd700] font-extrabold text-sm"
                            : rk <= 3
                              ? "text-[#38bdf8] font-bold"
                              : rk <= 10
                                ? "text-[#c084fc] font-bold"
                                : "text-[#9cb5cc]";
                        return (
                          <tr
                            key={`${aw.player_id}-${rk}`}
                            className={aw.is_user ? "!bg-[#173d59] ring-1 ring-inset ring-[#ffd700]" : ""}
                          >
                            <td className={`py-2.5 px-3 font-num ${medalCls}`}>#{rk}</td>
                            <td className="py-2.5 px-3">
                              <div className="flex items-center gap-2">
                                <button
                                  onClick={() => onOpenProfile && aw.player_id && onOpenProfile(aw.player_id)}
                                  className="text-white font-semibold hover:text-[#ffd700] hover:underline cursor-pointer text-left"
                                >
                                  {aw.tagged_name || aw.player_name}
                                </button>
                                {aw.is_user && (
                                  <span className="rounded bg-[#38b6ff] text-[#0c1622] px-1.5 text-[9px] font-bold">
                                    VOCÊ
                                  </span>
                                )}
                              </div>
                            </td>
                            <td className="py-2.5 px-3 font-num text-[#7ae4e7]">{aw.region}</td>
                            <td className="py-2.5 px-3">
                              <div className="flex items-center gap-2">
                                <LegendAvatar src={aw.portrait} name={aw.main_legend} size="xs" borderColor="#38b6ff" />
                                <span className="text-white">{aw.main_legend}</span>
                              </div>
                            </td>
                            <td className="py-2.5 px-3">
                              <OvrBadge ovr={aw.overall} size="sm" />
                            </td>
                            <td className="py-2.5 px-3 font-num">
                              <span className="text-[#ffd700]">{aw.peak_elo_1v1}</span>
                              <span className="text-[#6f8ba6]"> / {aw.peak_elo_2v2}</span>
                            </td>
                            <td className="py-2.5 px-3 text-[#b4c8db] max-w-xs truncate" title={aw.highlight_text}>
                              {aw.highlight_text}
                            </td>
                            <td className="py-2.5 px-3 text-right font-num">
                              <span
                                className={`inline-block rounded-md px-2.5 py-1 font-extrabold ${
                                  rk === 1
                                    ? "bg-[#ffd700] text-[#0c1622]"
                                    : rk <= 5
                                      ? "bg-[#1b3654] border border-[#38b6ff] text-[#7ae4e7]"
                                      : "bg-[#221938] border border-[#8e5be0] text-[#d8b4fe]"
                                }`}
                              >
                                {Number(aw.rating_score || 1).toFixed(2)}
                              </span>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </>
              )}
            </div>
          ) : tab === "orgs" ? (
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-3 px-3">Rank</th>
                  <th className="py-3 px-3">Guilda / ORG</th>
                  <th className="py-3 px-3">Serv.</th>
                  <th className="py-3 px-3">Elenco</th>
                  <th className="py-3 px-3">OVR Médio</th>
                  <th className="py-3 px-3">Principais Estrelas (Top 3 PR)</th>
                  <th className="py-3 px-3">Earnings</th>
                  <th className="py-3 px-3">Títulos</th>
                  <th className="py-3 px-3">PR Total (Top 5)</th>
                </tr>
              </thead>
              <tbody>
                {orgs.map((o) => (
                  <tr
                    key={o.id}
                    className={
                      o.is_user_owned
                        ? "!bg-[#173d59] ring-1 ring-inset ring-[#ffd700]"
                        : o.is_originals
                          ? "!bg-[#2c2510]"
                          : ""
                    }
                  >
                    <td className="py-2.5 px-3 font-num text-[#ffd700] font-bold">#{o.rank}</td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-2.5">
                        <span
                          className="rounded-md border px-2 py-1 text-[11px] font-num font-bold uppercase shrink-0"
                          style={{
                            borderColor: o.color_hex || "#38b6ff",
                            color: o.color_hex && o.color_hex.toLowerCase() !== "#000000" ? o.color_hex : "#ffffff",
                            backgroundColor: "#0c1622",
                          }}
                        >
                          {o.tag}
                        </span>
                        <div>
                          <div className="text-white font-bold flex items-center gap-1.5 flex-wrap">
                            <span>{o.name}</span>
                            {o.is_user_owned && (
                              <span className="rounded bg-[#ffd700] text-[#0c1622] px-1.5 text-[9px] uppercase">
                                SUA ORG
                              </span>
                            )}
                            {o.is_originals && (
                              <span className="rounded bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46] px-1.5 text-[9px] uppercase">
                                LENDAS
                              </span>
                            )}
                          </div>
                          <div className="text-[10px] text-[#8fa9c2]">
                            Tier {o.tier} • Prestígio {o.prestige}/99
                          </div>
                        </div>
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#7ae4e7]">{o.region}</td>
                    <td className="py-2.5 px-3 font-num text-white">{o.roster_size} pros</td>
                    <td className="py-2.5 px-3">
                      <OvrBadge ovr={Math.round(o.avg_ovr || 70)} size="sm" />
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-2 flex-wrap">
                        {(o.top_members || []).map((m: any) => (
                          <button
                            key={m.id}
                            type="button"
                            onClick={() => onOpenProfile?.(m.id)}
                            className="inline-flex items-center gap-1 rounded-md bg-[#0e1b29] border border-[#2a4561] hover:border-[#ffd700] px-1.5 py-0.5 text-[10px] text-white cursor-pointer"
                          >
                            <LegendAvatar src={m.legend_portrait} name={m.main_legend} size="xs" />
                            <span>{m.name}</span>
                            <span className="font-num text-[#d8b4fe]">({Math.round(m.pr_score_1v1)})</span>
                          </button>
                        ))}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#3dd68c]">
                      USD {Math.round(o.total_earnings || 0).toLocaleString("en-US")}
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#ffd700]">{o.total_titles}</td>
                    <td className="py-2.5 px-3 font-num">
                      <span className="rounded bg-[#2b1d45] border border-[#8e5be0] px-2.5 py-0.5 text-[#d8b4fe] font-bold">
                        {Math.round(o.total_pr || 0).toLocaleString("pt-BR")}
                      </span>
                      <span className="text-[10px] text-[#8fa9c2] ml-1.5">(Top5: {Math.round(o.top5_pr || 0)})</span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : tab === "mastery" ? (
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-3 px-3">Rank</th>
                  <th className="py-3 px-3">Jogador</th>
                  <th className="py-3 px-3">Serv.</th>
                  <th className="py-3 px-3">Lenda</th>
                  <th className="py-3 px-3">Nível</th>
                  <th className="py-3 px-3">XP Total &amp; Progresso</th>
                  <th className="py-3 px-3">OVR</th>
                  <th className="py-3 px-3">ELO 1v1</th>
                </tr>
              </thead>
              <tbody>
                {masteryEntries.map((m) => (
                  <tr
                    key={`${m.player_id}-${m.legend_name}`}
                    className={m.is_user ? "!bg-[#173d59] ring-1 ring-inset ring-[#38b6ff]" : ""}
                  >
                    <td className="py-2.5 px-3 font-num text-[#8ba5bf]">#{m.rank}</td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <button
                          type="button"
                          onClick={() => onOpenProfile?.(m.player_id)}
                          className="hover:underline cursor-pointer text-left"
                        >
                          <PlayerNameTag
                            name={m.tagged_name || m.name}
                            isGoldName={Boolean(m.is_gold_name)}
                            legendLevel={m.level}
                            championBadges={m.champion_badges}
                            badgeSize="xs"
                          />
                        </button>
                        {m.is_user && (
                          <span className="rounded bg-[#38b6ff] text-[#0c1622] px-1.5 text-[9px]">VOCÊ</span>
                        )}
                      </div>
                      {m.org_name && (
                        <div className="text-[10px] mt-0.5" style={{ color: m.org_color || "#7ae4e7" }}>
                          {m.org_name}
                        </div>
                      )}
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#7ae4e7]">{m.region}</td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-2">
                        <LegendAvatar
                          src={m.legend_portrait}
                          name={m.legend_name}
                          size="xs"
                          borderColor={m.is_gold_name ? "#f8ce46" : "#ec4899"}
                        />
                        <span className="text-white font-bold">{m.legend_name}</span>
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-num">
                      <span
                        className={`rounded px-2 py-0.5 font-bold ${
                          m.level >= 100
                            ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46]"
                            : "bg-[#143047] border border-[#2d5778] text-[#7ae4e7]"
                        }`}
                      >
                        Nv. {m.level}
                      </span>
                    </td>
                    <td className="py-2.5 px-3 min-w-44">
                      <div className="flex items-center justify-between text-[10px] font-num mb-1">
                        <span className="text-white">{Number(m.xp || 0).toLocaleString("pt-BR")} XP</span>
                        <span className="text-[#9cb5cc]">{m.level >= 100 ? "MAX" : `${m.progress_pct}%`}</span>
                      </div>
                      <div className="h-1.5 rounded-full bg-[#15283a] overflow-hidden">
                        <div
                          className={`h-full ${
                            m.level >= 100
                              ? "bg-gradient-to-r from-[#ffd700] to-[#ffae00]"
                              : "bg-gradient-to-r from-[#ec4899] to-[#38b6ff]"
                          }`}
                          style={{ width: `${m.progress_pct}%` }}
                        />
                      </div>
                    </td>
                    <td className="py-2.5 px-3">
                      <OvrBadge ovr={m.overall} size="sm" />
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#ffd700]">{m.elo_1v1}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : tab === "3v3" ? (
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-3 px-3">Rank</th>
                  <th className="py-3 px-3">Elo</th>
                  <th className="py-3 px-3">Trio 3v3</th>
                  <th className="py-3 px-3">Serv.</th>
                  <th className="py-3 px-3">Lendas</th>
                  <th className="py-3 px-3">OVR</th>
                  <th className="py-3 px-3">ELO / Peak</th>
                  <th className="py-3 px-3">V-D (WR)</th>
                  <th className="py-3 px-3">Química</th>
                  <th className="py-3 px-3">PR 3v3</th>
                </tr>
              </thead>
              <tbody>
                {trios.map((tr) => (
                  <tr key={tr.id} className={tr.involves_user ? "!bg-[#173d59] ring-1 ring-inset ring-[#ffd700]" : ""}>
                    <td className="py-2.5 px-3 font-num text-[#8ba5bf]">#{tr.rank}</td>
                    <td className="py-2.5 px-3">
                      {tr.rank_info && (
                        <img src={tr.rank_info.icon_url} alt={tr.rank_info.tier_pt} className="w-7 h-7 object-contain" />
                      )}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1 flex-wrap">
                        {(tr.players || []).map((pl: any, idx: number) => (
                          <React.Fragment key={pl.id}>
                            {idx > 0 && <span className="text-[#7ae4e7]">/</span>}
                            <button
                              type="button"
                              onClick={() => onOpenProfile?.(pl.id)}
                              className="text-white hover:text-[#ffd700] hover:underline cursor-pointer"
                            >
                              {pl.name}
                            </button>
                          </React.Fragment>
                        ))}
                        {tr.involves_user && (
                          <span className="ml-1 rounded bg-[#ffd700] text-[#0c1622] px-1.5 text-[9px] uppercase">
                            SEU TRIO
                          </span>
                        )}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#7ae4e7]">{tr.region}</td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1">
                        {(tr.players || []).map((pl: any) => (
                          <LegendAvatar key={pl.id} src={pl.portrait} name={pl.legend} size="xs" />
                        ))}
                      </div>
                    </td>
                    <td className="py-2.5 px-3">
                      <OvrBadge ovr={tr.avg_overall ?? 75} size="sm" />
                    </td>
                    <td className="py-2.5 px-3 font-num">
                      <span className="text-[#ffd700]">{tr.elo_3v3}</span>
                      <span className="text-[#6f8ba6] text-[10px]"> / {tr.peak_elo_3v3}</span>
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#b4c8db]">
                      {tr.wins}-{tr.losses} <span className="text-[10px] text-[#7ae4e7]">({tr.winrate}%)</span>
                    </td>
                    <td className="py-2.5 px-3 font-num text-white">{tr.chemistry}/100</td>
                    <td className="py-2.5 px-3 font-num">
                      <span className="rounded bg-[#2b1d45] border border-[#8e5be0] px-2 py-0.5 text-[#d8b4fe]">
                        {Math.round(tr.pr_score ?? 0)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : tab === "2v2" ? (
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-3 px-3">Rank</th>
                  <th className="py-3 px-3">Elo</th>
                  <th className="py-3 px-3">Dupla 2v2</th>
                  <th className="py-3 px-3">Serv.</th>
                  <th className="py-3 px-3">Lendas</th>
                  <th className="py-3 px-3">OVR</th>
                  <th className="py-3 px-3">Rating / Peak</th>
                  <th className="py-3 px-3">V-D (WR)</th>
                  <th className="py-3 px-3">Química</th>
                  <th className="py-3 px-3">PR 2v2</th>
                </tr>
              </thead>
              <tbody>
                {duos.map((d) => (
                  <tr key={d.id} className={d.involves_user ? "!bg-[#173d59] ring-1 ring-inset ring-[#ffd700]" : ""}>
                    <td className="py-2.5 px-3 font-num text-[#8ba5bf]">#{d.rank}</td>
                    <td className="py-2.5 px-3">
                      {d.rank_info && (
                        <img
                          src={d.rank_info.icon_url}
                          alt={d.rank_info.tier_pt}
                          title={`${d.rank_info.tier_pt} ${d.rank_info.sub_roman}`}
                          className="w-7 h-7 object-contain"
                        />
                      )}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <button
                          type="button"
                          onClick={() => onOpenProfile?.(d.player1_id)}
                          title="Abrir Perfil do Jogador"
                          className="hover:underline cursor-pointer text-left"
                        >
                          <PlayerNameTag
                            name={d.p1_tagged_name || d.p1_name}
                            isGoldName={Boolean(d.p1_is_gold_name)}
                            legendLevel={d.p1_legend_level}
                            championBadges={d.p1_champion_badges}
                            showLv100Pill={false}
                            badgeSize="xs"
                          />
                        </button>
                        <span className="text-[#7ae4e7]">&amp;</span>
                        <button
                          type="button"
                          onClick={() => onOpenProfile?.(d.player2_id)}
                          title="Abrir Perfil do Jogador"
                          className="hover:underline cursor-pointer text-left"
                        >
                          <PlayerNameTag
                            name={d.p2_tagged_name || d.p2_name}
                            isGoldName={Boolean(d.p2_is_gold_name)}
                            legendLevel={d.p2_legend_level}
                            championBadges={d.p2_champion_badges}
                            showLv100Pill={false}
                            badgeSize="xs"
                          />
                        </button>
                        {d.involves_user && (
                          <span className="ml-1 rounded bg-[#ffd700] text-[#0c1622] px-1.5 text-[9px]">SUA DUPLA</span>
                        )}
                        {d.same_org && (
                          <span className="ml-1 rounded bg-[#13384d] border border-[#38b6ff] text-[#7ae4e7] px-1.5 text-[9px]">
                            ORG+
                          </span>
                        )}
                        {d.trial_status === "trial" && (
                          <span className="ml-1 rounded bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46] px-1.5 text-[9px] font-bold uppercase">
                            EM TESTE
                          </span>
                        )}
                        {d.trial_status === "official" && (
                          <span className="ml-1 rounded bg-[#113829] border border-[#34d399] text-[#6ee7b7] px-1.5 text-[9px] font-bold uppercase">
                            DUO OFICIAL
                          </span>
                        )}
                      </div>
                      <div className="text-[10px] text-[#7c97b0] font-num">
                        OVR {d.p1_ovr} + {d.p2_ovr}
                        {d.p1_legend_level || d.p2_legend_level ? (
                          <span className="ml-1.5 text-[#9cb5cc]">
                            • Nv.{d.p1_legend_level ?? "?"} / Nv.{d.p2_legend_level ?? "?"}
                          </span>
                        ) : null}
                      </div>
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#7ae4e7]">{d.region}</td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1.5">
                        <LegendAvatar src={d.p1_portrait} name={d.p1_legend} size="xs" />
                        <LegendAvatar src={d.p2_portrait} name={d.p2_legend} size="xs" />
                        <span className="text-[#b4c8db] text-[11px] truncate max-w-36">
                          {d.p1_legend} + {d.p2_legend}
                        </span>
                      </div>
                    </td>
                    <td className="py-2.5 px-3">
                      <OvrBadge ovr={d.avg_overall ?? 75} size="sm" />
                    </td>
                    <td className="py-2.5 px-3 font-num">
                      <span className="text-[#ffd700]">{d.elo_2v2}</span>
                      <span className="text-[#6f8ba6] text-[10px]"> / {d.peak_elo_2v2 ?? d.elo_2v2}</span>
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#b4c8db]">
                      {d.wins}-{d.losses} <span className="text-[10px] text-[#7ae4e7]">({d.winrate}%)</span>
                    </td>
                    <td className="py-2.5 px-3 font-num text-white">{d.chemistry}/100</td>
                    <td className="py-2.5 px-3 font-num">
                      <span className="rounded bg-[#2b1d45] border border-[#8e5be0] px-2 py-0.5 text-[#d8b4fe]">
                        {Math.round(d.pr_score ?? 0)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : tab === "earnings" ? (
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-3 px-3">Rank</th>
                  <th className="py-3 px-3">Elo</th>
                  <th className="py-3 px-3">Jogador</th>
                  <th className="py-3 px-3">Serv.</th>
                  <th className="py-3 px-3">Lenda</th>
                  <th className="py-3 px-3">OVR</th>
                  <th className="py-3 px-3">Earnings Totais</th>
                  <th className="py-3 px-3">Títulos</th>
                  <th className="py-3 px-3">PR Score</th>
                </tr>
              </thead>
              <tbody>
                {players.map((p) => (
                  <tr
                    key={p.id}
                    className={
                      p.is_user
                        ? "!bg-[#173d59] ring-1 ring-inset ring-[#38b6ff]"
                        : p.is_retired_legend
                          ? "!bg-[#2c2510]"
                          : ""
                    }
                  >
                    <td className="py-2.5 px-3 font-num text-[#8ba5bf]">#{p.rank}</td>
                    <td className="py-2.5 px-3">
                      {p.rank_info && (
                        <img src={p.rank_info.icon_url} alt={p.rank_info.tier_pt} className="w-7 h-7 object-contain" />
                      )}
                    </td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-1.5 flex-wrap">
                        <button
                          type="button"
                          onClick={() => onOpenProfile?.(p.id)}
                          title="Abrir Perfil do Jogador"
                          className="hover:underline cursor-pointer text-left"
                        >
                          <PlayerNameTag
                            name={p.tagged_name || p.name}
                            isGoldName={Boolean(p.is_gold_name)}
                            legendLevel={p.main_legend_level}
                            championBadges={p.champion_badges}
                            isRetired={Boolean(p.is_retired_legend)}
                            badgeSize="xs"
                          />
                        </button>
                        {p.is_user ? (
                          <span className="rounded bg-[#38b6ff] text-[#0c1622] px-1.5 text-[9px]">VOCÊ</span>
                        ) : null}
                      </div>
                      {p.org_name && (
                        <div className="text-[10px] mt-0.5" style={{ color: p.org_color || "#7ae4e7" }}>
                          {p.org_name}
                        </div>
                      )}
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#7ae4e7]">{p.region}</td>
                    <td className="py-2.5 px-3">
                      <div className="flex items-center gap-2">
                        <LegendAvatar
                          src={p.legend_portrait}
                          name={p.main_legend}
                          size="xs"
                          borderColor={p.is_gold_name ? "#f8ce46" : "#38b6ff"}
                        />
                        <div className="flex items-center gap-1.5">
                          <span className="text-white">{p.main_legend}</span>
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
                        </div>
                      </div>
                    </td>
                    <td className="py-2.5 px-3">
                      <OvrBadge ovr={p.overall} size="sm" />
                    </td>
                    <td className="py-2.5 px-3 font-num text-sm text-[#3dd68c]">
                      USD {Math.round(p.earnings || 0).toLocaleString("en-US")}
                    </td>
                    <td className="py-2.5 px-3 font-num text-[#ffd700]">
                      {p.titles_1v1 + p.titles_2v2}{" "}
                      <span className="text-[10px] text-[#8fa9c2]">
                        ({p.titles_1v1} / {p.titles_2v2})
                      </span>
                    </td>
                    <td className="py-2.5 px-3 font-num">
                      <span className="rounded bg-[#2b1d45] border border-[#8e5be0] px-2 py-0.5 text-[#d8b4fe]">
                        {Math.round(p.pr_score_1v1 ?? 0)}
                      </span>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          ) : (
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-3 px-3">{tab === "pr" ? "PR #" : "Rank"}</th>
                  <th className="py-3 px-3">Elo</th>
                  <th className="py-3 px-3">Jogador</th>
                  <th className="py-3 px-3">Serv.</th>
                  <th className="py-3 px-3">Lenda</th>
                  <th className="py-3 px-3">OVR / POT</th>
                  <th className="py-3 px-3">Rating / Peak</th>
                  <th className="py-3 px-3">V-D (WR)</th>
                  <th className="py-3 px-3">PR Score</th>
                  {tab === "pr" && <th className="py-3 px-3">Earnings</th>}
                </tr>
              </thead>
              <tbody>
                {players.map((p) => {
                  const games = p.wins_1v1 + p.losses_1v1;
                  const wr = games > 0 ? `${Math.round((p.wins_1v1 / games) * 100)}%` : "-";
                  return (
                    <tr
                      key={p.id}
                      className={
                        p.is_user
                          ? "!bg-[#173d59] ring-1 ring-inset ring-[#38b6ff]"
                          : p.is_retired_legend
                            ? "!bg-[#2c2510]"
                            : ""
                      }
                    >
                      <td className="py-2.5 px-3 font-num text-[#8ba5bf]">#{p.rank}</td>
                      <td className="py-2.5 px-3">
                        {p.rank_info && (
                          <img
                            src={p.rank_info.icon_url}
                            alt={p.rank_info.tier_pt}
                            title={`${p.rank_info.tier_pt} ${p.rank_info.sub_roman}`}
                            className="w-7 h-7 object-contain"
                          />
                        )}
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <button
                            type="button"
                            onClick={() => onOpenProfile?.(p.id)}
                            title="Abrir Perfil do Jogador"
                            className="hover:underline cursor-pointer text-left"
                          >
                            <PlayerNameTag
                              name={p.tagged_name || p.name}
                              isGoldName={Boolean(p.is_gold_name)}
                              legendLevel={p.main_legend_level}
                              championBadges={p.champion_badges}
                              isRetired={Boolean(p.is_retired_legend)}
                              badgeSize="xs"
                            />
                          </button>
                          {p.is_user ? (
                            <span className="rounded bg-[#38b6ff] text-[#0c1622] px-1.5 text-[9px]">VOCÊ</span>
                          ) : null}
                          {p.career_phase === "prime" && (
                            <span title="NO PRIME" className="text-[11px]">
                              🔥
                            </span>
                          )}
                          {p.career_phase === "slump" && (
                            <span title="EM SLUMP" className="text-[11px]">
                              ❄️
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2 text-[10px] mt-0.5">
                          {p.org_name && (
                            <span style={{ color: p.org_color || "#7ae4e7" }}>{p.org_name}</span>
                          )}
                          {p.age ? (
                            <span className="text-[#7c97b0] font-num">
                              {p.age}a{p.lan_factor ? ` • LAN ${p.lan_factor}` : ""}
                            </span>
                          ) : null}
                        </div>
                      </td>
                      <td className="py-2.5 px-3 font-num text-[#7ae4e7]">{p.region}</td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-2">
                          <LegendAvatar
                            src={p.legend_portrait}
                            name={p.main_legend}
                            size="xs"
                            borderColor={p.is_gold_name ? "#f8ce46" : "#38b6ff"}
                          />
                          <div>
                            <div className="flex items-center gap-1.5">
                              <span className="text-white">{p.main_legend}</span>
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
                            </div>
                            <div className="text-[10px] text-[#7c97b0]">
                              {p.weapon1} / {p.weapon2}
                            </div>
                          </div>
                        </div>
                      </td>
                      <td className="py-2.5 px-3">
                        <div className="flex items-center gap-1.5">
                          <OvrBadge ovr={p.overall} size="sm" />
                          <span className="font-num text-[11px] text-[#8ba5bf]">/{p.potential}</span>
                        </div>
                      </td>
                      <td className="py-2.5 px-3 font-num">
                        <span className="text-[#ffd700]">{p.elo_1v1}</span>
                        <span className="text-[#6f8ba6] text-[10px]"> / {p.peak_elo_1v1 ?? p.elo_1v1}</span>
                      </td>
                      <td className="py-2.5 px-3 font-num text-[#b4c8db]">
                        {p.wins_1v1}-{p.losses_1v1} <span className="text-[10px] text-[#7ae4e7]">({wr})</span>
                      </td>
                      <td className="py-2.5 px-3 font-num">
                        <span className="rounded bg-[#2b1d45] border border-[#8e5be0] px-2 py-0.5 text-[#d8b4fe]">
                          {Math.round(p.pr_score_1v1 ?? 0)}
                        </span>
                      </td>
                      {tab === "pr" && (
                        <td className="py-2.5 px-3 font-num text-[#3dd68c]">
                          USD {Math.round(p.earnings || 0).toLocaleString("en-US")}
                        </td>
                      )}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          )}
        </div>

        {/* Fast Pagination Controls */}
        <div className="flex items-center justify-between px-4 py-3 bg-[#111a24] border-t-2 border-[#253c54] text-xs">
          <span className="text-[#8ba5bf] font-num">
            Página {page} de {activeTotalPages}
          </span>
          <div className="flex items-center gap-2">
            <button
              disabled={page <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="brawl-btn-slate px-3 py-1.5 inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
            >
              <ChevronLeft className="w-4 h-4" /> Anterior
            </button>
            <button
              disabled={page >= activeTotalPages}
              onClick={() => setPage((p) => Math.min(activeTotalPages, p + 1))}
              className="brawl-btn-slate px-3 py-1.5 inline-flex items-center gap-1 cursor-pointer disabled:opacity-35"
            >
              Próxima <ChevronRight className="w-4 h-4" />
            </button>
          </div>
        </div>
      </Panel>
    </div>
  );
}
