import React, { useEffect, useState } from "react";
import { Briefcase, Building2, Check, FolderOpen, Globe, Plane, Settings, ShoppingBag, Sparkles, Trophy } from "lucide-react";
import { api } from "../api/client";
import { SkinsStoreSection } from "../components/SkinsStoreSection";
import { Panel } from "../components/UiKit";
import type { MetaData } from "../types";

export function CareerHubPage({
  careerId,
  userMainLegend,
  userSecondaryLegend,
  onReloadDashboard,
  onNavigate,
  onOpenMyProfile,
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
  const [hubTab, setHubTab] = useState<"career" | "skins">("skins");
  const [replaysDir, setReplaysDir] = useState("");
  const [bootRegion, setBootRegion] = useState("US-E");
  const [bootWeeks, setBootWeeks] = useState<3 | 5>(3);
  const [busyBoot, setBusyBoot] = useState(false);

  async function load() {
    try {
      const data = await api.getCareerHub(careerId);
      setHub(data);
      setReplaysDir(data.career.replays_dir);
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
    try {
      const res = await api.buyUpgrade(careerId, upgradeId);
      onNotify(`Upgrade adquirido: ${res.purchased}! Overall atual: ${res.new_overall}`);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  async function handleSaveSettings(e: React.FormEvent) {
    e.preventDefault();
    try {
      await api.updateSettings(careerId, {
        replays_dir: replaysDir,
      });
      onNotify("Pasta BrawlhallaReplays salva!");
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

  if (!hub) return <div className="p-8 text-[#8ba5bf]">Carregando central de carreira...</div>;

  const { career, active_contract, user_org, user_bootcamp, bootcamp_options, organizations, sponsors, upgrades, trophies, recent_games } = hub;
  const selectedBootOpt = (bootcamp_options || []).find((o: any) => o.region === bootRegion) || bootcamp_options?.[0];
  const selectedBootCost = selectedBootOpt ? (bootWeeks === 5 ? selectedBootOpt.cost_5w : selectedBootOpt.cost_3w) : 4500;
  const inBootcamp = Boolean(user_bootcamp?.region && user_bootcamp?.weeks_remaining > 0);

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
            <Briefcase className="w-6 h-6" /> Loja, Crossovers &amp; Carreira
          </h1>
          <p className="text-xs text-[#9cb5cc]">
            Crossovers oficiais, Skins Finais de Passe, Skins Míticas (Nv. 50), upgrades competitivos, contratos e configurações.
          </p>
        </div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-xl bg-[#0e1b29] border-2 border-[#2a4561] p-1 gap-1">
            <button
              type="button"
              onClick={() => setHubTab("skins")}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer transition ${
                hubTab === "skins"
                  ? "bg-gradient-to-r from-[#2563eb] to-[#7c3aed] text-white shadow"
                  : "text-[#9cb5cc] hover:text-white"
              }`}
            >
              <Sparkles className="w-3.5 h-3.5" /> Crossovers &amp; Skins (Nv.50)
            </button>
            <button
              type="button"
              onClick={() => setHubTab("career")}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer transition ${
                hubTab === "career"
                  ? "bg-gradient-to-r from-[#d97706] to-[#f59e0b] text-[#09121c] shadow"
                  : "text-[#9cb5cc] hover:text-white"
              }`}
            >
              <ShoppingBag className="w-3.5 h-3.5" /> Upgrades &amp; Carreira
            </button>
          </div>
          <div className="rounded-lg bg-[#2e250e] border-2 border-[#e0a518] px-4 py-2 font-num text-sm text-[#ffd700]">
            Saldo: USD {career.cash.toLocaleString("en-US", { maximumFractionDigits: 0 })}
          </div>
        </div>
      </div>

      {hubTab === "skins" ? (
        <SkinsStoreSection
          careerId={careerId}
          onReloadDashboard={async () => {
            await load();
            await onReloadDashboard();
          }}
          onNotify={onNotify}
        />
      ) : (
        <>
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <Panel title="Contrato com Organização" subtitle="Novas propostas chegam no Inbox conforme você sobe no ranking">
          {active_contract ? (
            <div className="space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-xl" style={{ color: active_contract.org_color }}>
                    {active_contract.org_name}
                  </div>
                  <div className="text-xs text-[#9cb5cc]">
                    Tier {active_contract.org_tier} • Restam {active_contract.weeks_remaining}/{active_contract.weeks_total} semanas
                  </div>
                </div>
                <span className="rounded bg-[#153a2a] border border-[#34a86e] px-3 py-1 text-xs text-[#73e6b3]">ATIVO</span>
              </div>
              <div className="grid grid-cols-3 gap-2 text-center text-xs">
                <div className="rounded bg-[#0f1c29] border border-[#253c54] p-2.5">
                  <div className="text-[10px] text-[#7ae4e7] uppercase">Salário/Sem</div>
                  <div className="font-num text-[#ffd700]">USD {active_contract.weekly_salary}</div>
                </div>
                <div className="rounded bg-[#0f1c29] border border-[#253c54] p-2.5">
                  <div className="text-[10px] text-[#7ae4e7] uppercase">Bônus Treino</div>
                  <div className="font-num text-white">+{active_contract.training_bonus_pct}%</div>
                </div>
                <div className="rounded bg-[#0f1c29] border border-[#253c54] p-2.5">
                  <div className="text-[10px] text-[#7ae4e7] uppercase">Corte Prêmio</div>
                  <div className="font-num text-white">{active_contract.prize_cut_pct}%</div>
                </div>
              </div>
              <div className="text-xs text-[#c7d9ea] bg-[#0f1c29] rounded p-2.5 border border-[#253c54]">
                Meta da Org: <span className="text-[#ffd700]">{active_contract.goal_description}</span>
              </div>
            </div>
          ) : (
            <p className="text-xs text-[#9cb5cc]">
              Você está jogando como <span className="text-white">Free Agent</span> (100% das premiações são suas). Dispute torneios e avance semanas para receber ofertas!
            </p>
          )}
        </Panel>

        <Panel title="Patrocinadores Pessoais" subtitle={`Fanbase atual: ${career.fanbase.toLocaleString()} fãs`}>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
            {sponsors.map((sp: any) => (
              <div
                key={sp.id}
                className={`rounded-lg border-2 p-3 text-xs ${
                  sp.is_active ? "border-[#34a86e] bg-[#133325]" : "border-[#253c54] bg-[#0f1c29] opacity-85"
                }`}
              >
                <div className="flex items-center justify-between">
                  <span className="text-white">{sp.name}</span>
                  {sp.is_active ? (
                    <span className="text-[10px] text-[#73e6b3]">{sp.weeks_remaining}s</span>
                  ) : (
                    <span className="text-[10px] text-[#7c97b0]">{sp.min_fanbase.toLocaleString()} fãs</span>
                  )}
                </div>
                <div className="text-[11px] text-[#8ba5bf] mt-0.5">{sp.category}</div>
                <div className="font-num text-[11px] text-[#ffd700] mt-1">
                  USD {sp.weekly_payout}/sem • Pódio +USD {sp.podium_bonus}
                </div>
              </div>
            ))}
          </div>
        </Panel>
      </div>

      {/* International Bootcamp Travel + Own ORG Banner */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Panel
          title="Viagem & Bootcamp Internacional (Solo)"
          subtitle="Viaje para outro servidor para disputar Campeonatos & Seasonals de outras regiões (+20% Treino)!"
          className="lg:col-span-8"
        >
          {inBootcamp ? (
            <div className="rounded-xl bg-[#13334c] border-2 border-[#38b6ff] p-4 flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3">
                <Plane className="w-8 h-8 text-[#7ae4e7]" />
                <div>
                  <div className="text-sm text-[#ffd700] uppercase">
                    Bootcamp Ativo: Servidor {user_bootcamp.region} ({user_bootcamp.weeks_remaining} semanas restantes)
                  </div>
                  <div className="text-xs text-[#d0e5f7] mt-0.5">
                    Os próximos Campeonatos e Seasonals serão disputados em <strong>{user_bootcamp.region}</strong> com +20% de bônus nos treinos!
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
              <div className="flex-1 min-w-44">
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

        <Panel
          title={user_org ? `Sua ORG: ${user_org.name}` : "Fundar Própria ORG"}
          subtitle={user_org ? `Tag [${user_org.tag}] • Tier ${user_org.tier} • Prestígio ${user_org.prestige}` : "Endgame: invista USD 75.000"}
          className="lg:col-span-4"
        >
          <p className="text-xs text-[#9cb5cc] mb-3">
            {user_org
              ? "Gerencie estrutura, folha salarial, tributos, contratações e viagens/bootcamps pagos do elenco."
              : "Crie sua própria organização de esports, contrate estrelas, cobre corte de premiação e financie bootcamps!"}
          </p>
          {onNavigate && (
            <button
              onClick={() => onNavigate("org")}
              className="brawl-btn-gold w-full py-2 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer"
            >
              <Building2 className="w-4 h-4" /> {user_org ? "Abrir Painel da ORG" : "Ir para Minha ORG"}
            </button>
          )}
        </Panel>
      </div>

      <Panel title="Loja de Upgrades Pessoais (Setup, Staff & Patrimônio)" subtitle={`${upgrades.filter((u: any) => u.purchased).length}/${upgrades.length} adquiridos`}>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3.5">
          {upgrades.map((u: any) => (
            <div
              key={u.id}
              className={`rounded-xl border-2 p-4 flex flex-col justify-between gap-3 ${
                u.purchased ? "border-[#34a86e] bg-[#133325]" : "border-[#263f59] bg-[#101e2b]"
              }`}
            >
              <div>
                <div className="flex items-center justify-between text-[10px] uppercase text-[#7ae4e7] mb-1">
                  <span>{u.category}</span>
                  {u.purchased ? (
                    <span className="text-[#73e6b3] inline-flex items-center gap-1">
                      <Check className="w-3 h-3" /> Adquirido
                    </span>
                  ) : (
                    <span className="font-num text-[#ffd700]">USD {u.cost.toLocaleString()}</span>
                  )}
                </div>
                <div className="text-sm text-white">{u.name}</div>
                <p className="text-xs text-[#9cb5cc] mt-1 leading-relaxed">{u.description}</p>
              </div>
              {!u.purchased && (
                <button
                  disabled={career.cash < u.cost}
                  onClick={() => handleBuy(u.id)}
                  className="brawl-btn-gold w-full inline-flex items-center justify-center gap-1.5 py-2 text-xs uppercase cursor-pointer disabled:opacity-35 disabled:cursor-not-allowed"
                >
                  <ShoppingBag className="w-3.5 h-3.5" /> Comprar (USD {u.cost.toLocaleString()})
                </button>
              )}
            </div>
          ))}
        </div>
      </Panel>

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <Panel title="Organizações do Circuito" className="lg:col-span-5">
          <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
            {organizations.map((o: any) => (
              <div key={o.id} className="flex items-center justify-between rounded-lg border border-[#253c54] bg-[#0f1c29] px-3 py-2 text-xs">
                <div>
                  <span style={{ color: o.color_hex }}>{o.name}</span>
                  <div className="text-[10px] text-[#8ba5bf]">
                    Tier {o.tier} • {o.region} • {o.roster_size} jogadores (média {o.avg_ovr} OVR)
                  </div>
                </div>
                <div className="font-num text-[11px] text-[#7ae4e7]">+{o.training_bonus_pct}% Treino</div>
              </div>
            ))}
          </div>
        </Panel>

        <Panel title="Sala de Troféus" subtitle={`${trophies.length} pódio(s)`} className="lg:col-span-3">
          {trophies.length === 0 ? (
            <div className="text-center py-8 text-xs text-[#7c97b0]">
              <Trophy className="w-8 h-8 mx-auto mb-2 opacity-40" />
              Alcance Top 3 nos Camps para encher sua estante!
            </div>
          ) : (
            <div className="space-y-2 max-h-72 overflow-y-auto pr-1">
              {trophies.map((t: any) => (
                <div key={t.id} className="rounded-lg border border-[#e0a518] bg-[#2c2410] p-2.5 text-xs">
                  <div className="text-[#ffd700]">
                    {t.placement}º — {t.tournament_name} ({t.mode.toUpperCase()})
                  </div>
                  <div className="text-[11px] text-[#d5e5f5]">
                    T{t.season} Sem {t.week} {t.partner_name ? `• com ${t.partner_name}` : ""}
                  </div>
                </div>
              ))}
            </div>
          )}
        </Panel>

        <Panel title="Configurações" subtitle="Picks no Perfil & Pasta de Replays" className="lg:col-span-4">
          <div className="space-y-3">
            <div className="rounded-lg border border-[#2a4561] bg-[#0d1926] p-3 space-y-2">
              <div className="text-[10px] uppercase text-[#7ae4e7] font-bold">
                Seus Picks Atuais ({userMainLegend} / {userSecondaryLegend})
              </div>
              <p className="text-[11px] text-[#9cb5cc]">
                A escolha da Lenda Principal, Counterpick e a Loja de Crossovers &amp; Skins agora ficam integradas no seu Perfil!
              </p>
              {onOpenMyProfile && (
                <div className="flex flex-wrap gap-2 pt-0.5">
                  <button
                    type="button"
                    onClick={() => onOpenMyProfile("picks")}
                    className="brawl-btn-gold flex-1 py-1.5 px-2.5 text-[11px] uppercase cursor-pointer"
                  >
                    Alterar Picks
                  </button>
                  <button
                    type="button"
                    onClick={() => onOpenMyProfile("skins")}
                    className="brawl-btn-slate flex-1 py-1.5 px-2.5 text-[11px] uppercase text-cyan-200 cursor-pointer"
                  >
                    Skins &amp; Crossovers
                  </button>
                </div>
              )}
            </div>
            <form onSubmit={handleSaveSettings} className="space-y-3">
              <div>
                <label className="block text-[10px] uppercase text-[#7ae4e7] mb-1 flex items-center gap-1">
                  <FolderOpen className="w-3 h-3" /> Pasta BrawlhallaReplays
                </label>
                <input
                  type="text"
                  value={replaysDir}
                  onChange={(e) => setReplaysDir(e.target.value)}
                  className="w-full rounded border-2 border-[#2a4561] bg-[#0e1a26] px-3 py-2 text-xs text-white"
                />
              </div>
              <button type="submit" className="brawl-btn-blue w-full py-2 text-xs uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer">
                <Settings className="w-3.5 h-3.5" /> Salvar Pasta de Replays
              </button>
            </form>
          </div>
        </Panel>
      </div>

      {recent_games.length > 0 && (
        <Panel title="Últimos Games Registrados">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs corehalla-table">
              <thead>
                <tr>
                  <th className="py-2 px-3">Evento</th>
                  <th className="py-2 px-3">Modo</th>
                  <th className="py-2 px-3">Mapa</th>
                  <th className="py-2 px-3">Stocks</th>
                  <th className="py-2 px-3">Dano</th>
                  <th className="py-2 px-3">Fonte</th>
                </tr>
              </thead>
              <tbody>
                {recent_games.map((g: any) => (
                  <tr key={g.id}>
                    <td className="py-2 px-3 text-white">
                      {g.tournament_name || "Ranked 1v1"} • {g.round_label} (G{g.game_number})
                    </td>
                    <td className="py-2 px-3 uppercase text-[#7ae4e7]">{g.mode}</td>
                    <td className="py-2 px-3">{g.map_name}</td>
                    <td className="py-2 px-3 font-num text-[#ffd700]">{g.stocks_remaining}-stock</td>
                    <td className="py-2 px-3 font-num">
                      <span className="text-[#7ae4e7]">{g.user_damage_dealt ?? "-"}</span> /{" "}
                      <span className="text-[#ff8787]">{g.user_damage_taken ?? "-"}</span>
                    </td>
                    <td className="py-2 px-3 uppercase text-[10px] text-[#ffd700]">{g.source}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Panel>
      )}
        </>
      )}
    </div>
  );
}
