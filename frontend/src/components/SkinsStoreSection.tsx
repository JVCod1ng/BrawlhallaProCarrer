import React, { useEffect, useMemo, useState } from "react";
import { Award, Check, Crown, Flame, Lock, Search, ShoppingBag, Sparkles, Star } from "lucide-react";
import { api } from "../api/client";

type CategoryTab = "all" | "metadev" | "crossover" | "battle_pass" | "mythic";

export function SkinsStoreSection({
  careerId,
  initialLegendFilter = "",
  onReloadDashboard,
  onNotify,
}: {
  careerId: number;
  initialLegendFilter?: string;
  onReloadDashboard: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [store, setStore] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState<string | null>(null);

  const [category, setCategory] = useState<CategoryTab>("all");
  const [legendFilter, setLegendFilter] = useState<string>(initialLegendFilter);
  const [search, setSearch] = useState("");
  const [onlyUnlocked, setOnlyUnlocked] = useState(false);

  useEffect(() => {
    if (initialLegendFilter !== undefined) {
      setLegendFilter(initialLegendFilter);
    }
  }, [initialLegendFilter]);

  async function load() {
    try {
      const data = await api.getSkinsStore(careerId);
      setStore(data);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [careerId]);

  async function handleBuy(skinId: string) {
    setBusyId(skinId);
    try {
      const res = await api.buySkin(careerId, skinId);
      onNotify(res.message);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyId(null);
    }
  }

  async function handleEquip(legendName: string, skinId: string | null) {
    setBusyId(skinId || `classic:${legendName}`);
    try {
      const res = await api.equipSkin(careerId, legendName, skinId);
      onNotify(res.message);
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyId(null);
    }
  }

  const filteredSkins = useMemo(() => {
    const list: any[] = store?.skins || [];
    const q = search.trim().toLowerCase();
    return list.filter((s) => {
      if (category !== "all" && s.category !== category) return false;
      if (legendFilter && s.legend_name.toLowerCase() !== legendFilter.toLowerCase()) return false;
      if (onlyUnlocked && !s.is_unlocked) return false;
      if (q) {
        const hay = `${s.name} ${s.legend_name} ${s.origin}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [store, category, legendFilter, search, onlyUnlocked]);

  if (loading || !store) {
    return (
      <div className="rounded-xl border-2 border-[#263f59] bg-[#101e2b] p-8 text-center text-xs text-[#8ba5bf]">
        Carregando Catálogo Oficial de Crossovers &amp; Skins Lendárias...
      </div>
    );
  }

  const counts = store.counts_by_category || { all: 0, metadev: 0, crossover: 0, battle_pass: 0, mythic: 0 };

  function getRarityStyle(cat: string) {
    if (cat === "metadev") {
      return {
        border: "border-[#2dd4bf]/85",
        bg: "from-[#0b2f2e] via-[#122030] to-[#1a1829]",
        badge: "bg-teal-400/20 border-teal-300/80 text-teal-200",
        ring: "#2dd4bf",
        label: "METADEV",
      };
    }
    if (cat === "mythic") {
      return {
        border: "border-[#e879f9]/80",
        bg: "from-[#2d1238] via-[#1c132d] to-[#0f1726]",
        badge: "bg-fuchsia-500/20 border-fuchsia-400/70 text-fuchsia-200",
        ring: "#e879f9",
        label: "MÍTICA / ÉPICA",
      };
    }
    if (cat === "battle_pass") {
      return {
        border: "border-[#f5b935]/75",
        bg: "from-[#2b220d] via-[#1c1b29] to-[#0f1726]",
        badge: "bg-amber-500/20 border-amber-400/70 text-amber-200",
        ring: "#f5b935",
        label: "PASSE DE BATALHA",
      };
    }
    return {
      border: "border-[#38bdf8]/75",
      bg: "from-[#0d283d] via-[#121e31] to-[#0e1624]",
      badge: "bg-cyan-500/20 border-cyan-400/70 text-cyan-200",
      ring: "#38bdf8",
      label: "CROSSOVER",
    };
  }

  return (
    <div className="space-y-4">
      {/* Top Banner */}
      <div className="rounded-2xl border-2 border-[#38bdf8]/60 bg-gradient-to-r from-[#10253b] via-[#1a1836] to-[#261630] p-4 md:p-5 shadow-xl">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="relative shrink-0">
              <img
                src={store.user_portrait}
                alt={store.user_main_legend}
                className="w-14 h-14 rounded-full object-cover bg-[#0b1522] border-2 border-[#ffd700] shadow-lg"
              />
              <span className="absolute -bottom-1 -right-1 rounded bg-[#2c230a] border border-[#ffd700] px-1.5 py-[1px] text-[9px] font-num font-bold text-[#ffd700]">
                Nv.{store.user_main_legend_level}
              </span>
            </div>
            <div>
              <h2 className="text-lg sm:text-xl font-bold text-[#ffd700] uppercase tracking-wide flex items-center gap-2 brawl-shadow-sm">
                <Sparkles className="w-5 h-5 text-[#38bdf8]" /> Crossovers, Metadevs &amp; Skins Lendárias (Lenda Nv. {store.unlock_level})
              </h2>
              <p className="text-xs text-[#bdd4e8] mt-0.5">
                Alcance <strong className="text-[#ffd700]">Nível {store.unlock_level}</strong> com qualquer Lenda para liberar as{" "}
                <strong className="text-teal-300">12 Skins Metadev oficiais</strong>,{" "}
                <strong className="text-cyan-300">Crossovers</strong>,{" "}
                <strong className="text-amber-300">Passes de Batalha</strong> e{" "}
                <strong className="text-fuchsia-300">Skins Míticas</strong>!
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 text-xs font-num">
            <span className="rounded-lg bg-[#0d1c2b] border border-[#2a4966] px-3 py-1.5 text-[#7ae4e7]">
              Liberadas: <strong className="text-white">{store.unlocked_skins_count}</strong>/{store.total_skins}
            </span>
            <span className="rounded-lg bg-[#122e22] border border-[#2d7a59] px-3 py-1.5 text-[#6ee7b7]">
              Coleção: <strong className="text-white">{store.owned_count}</strong>
            </span>
            <span className="rounded-lg bg-[#2e240c] border border-[#e0a518] px-3 py-1.5 text-[#ffd700]">
              USD {Number(store.cash || 0).toLocaleString("en-US", { maximumFractionDigits: 0 })}
            </span>
          </div>
        </div>
      </div>

      {/* Category Tabs & Filters */}
      <div className="rounded-xl border-2 border-[#253e59] bg-[#101c2a] p-3.5 space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {(
            [
              ["all", `Todas (${counts.all})`, Sparkles],
              ["metadev", `Metadevs (${counts.metadev || 0})`, Award],
              ["crossover", `Crossovers (${counts.crossover})`, Flame],
              ["battle_pass", `Passe de Batalha (${counts.battle_pass})`, Star],
              ["mythic", `Míticas & Épicas (${counts.mythic})`, Crown],
            ] as const
          ).map(([id, label, IconComp]) => (
            <button
              key={id}
              type="button"
              onClick={() => setCategory(id)}
              className={`rounded-lg px-3 py-1.5 text-xs font-bold uppercase inline-flex items-center gap-1.5 cursor-pointer border transition ${
                category === id
                  ? id === "metadev"
                    ? "bg-gradient-to-r from-[#0d9488] to-[#14b8a6] border-[#99f6e4] text-[#04211f] shadow"
                    : "bg-gradient-to-r from-[#2563eb] to-[#7c3aed] border-[#93c5fd] text-white shadow"
                  : "bg-[#152536] border-[#2c4863] text-[#9cb5cc] hover:text-white hover:border-[#38bdf8]"
              }`}
            >
              <IconComp className="w-3.5 h-3.5" /> {label}
            </button>
          ))}

          <button
            type="button"
            onClick={() =>
              setLegendFilter((cur) => (cur === store.user_main_legend ? "" : store.user_main_legend))
            }
            className={`ml-auto rounded-lg px-3 py-1.5 text-xs font-bold cursor-pointer border transition ${
              legendFilter === store.user_main_legend
                ? "bg-[#362909] border-[#ffd700] text-[#ffd700]"
                : "bg-[#152536] border-[#2c4863] text-[#7ae4e7] hover:border-[#ffd700]"
            }`}
          >
            Minha Main: {store.user_main_legend}
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-3.5 h-3.5 text-[#7c97b0] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Buscar Metadev, Chun-Li, Darth Vader, SpongeBob, Ascended, Mordex..."
              className="w-full rounded-lg border border-[#2b4661] bg-[#0b1520] pl-8 pr-3 py-1.5 text-xs text-white placeholder-[#6b86a1] focus:border-[#38bdf8] focus:outline-none"
            />
          </div>

          <select
            value={legendFilter}
            onChange={(e) => setLegendFilter(e.target.value)}
            className="rounded-lg border border-[#2b4661] bg-[#0b1520] px-3 py-1.5 text-xs text-white min-w-[165px]"
          >
            <option value="">Todas as Lendas</option>
            {(store.available_legends || []).map((leg: string) => (
              <option key={leg} value={leg}>
                {leg}
              </option>
            ))}
          </select>

          <label className="inline-flex items-center gap-1.5 text-xs text-[#bdd4e8] cursor-pointer select-none px-2 py-1 rounded-lg bg-[#0d1826] border border-[#243d57]">
            <input
              type="checkbox"
              checked={onlyUnlocked}
              onChange={(e) => setOnlyUnlocked(e.target.checked)}
              className="accent-[#ffd700]"
            />
            Somente Liberadas (Nv. 50+)
          </label>
        </div>
      </div>

      {/* Skins Gallery Grid */}
      {filteredSkins.length === 0 ? (
        <div className="rounded-xl border border-dashed border-[#2c4863] bg-[#0e1a27] p-8 text-center text-xs text-[#8ba5bf]">
          Nenhuma skin encontrada com os filtros atuais.
          {onlyUnlocked && " Suba uma Lenda até o Nível 50 (jogando Ranked, Camps ou Treinos) para liberar seus Crossovers e Skins Lendárias!"}
        </div>
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-3.5">
          {filteredSkins.map((s: any) => {
            const st = getRarityStyle(s.category);
            const pct = Math.min(100, Math.round((s.current_legend_level / s.required_legend_level) * 100));
            const isBusy = busyId === s.skin_id || busyId === `classic:${s.legend_name}`;

            return (
              <div
                key={s.skin_id}
                className={`rounded-xl border-2 bg-gradient-to-b ${st.bg} ${
                  s.is_equipped
                    ? "border-[#34d399] shadow-[0_0_20px_rgba(52,211,153,0.22)]"
                    : s.is_unlocked
                      ? st.border
                      : "border-[#23374d] opacity-85"
                } p-3.5 flex flex-col justify-between gap-3 transition hover:brightness-105`}
              >
                <div>
                  <div className="flex items-center justify-between gap-1.5 mb-2">
                    <span className={`rounded-md border px-1.5 py-0.5 text-[9px] font-bold uppercase ${st.badge}`}>
                      {st.label}
                    </span>
                    <span className="text-[10px] text-[#9cb5cc] truncate max-w-[140px]" title={s.origin}>
                      {s.origin}
                    </span>
                  </div>

                  <div className="flex items-center gap-3">
                    <div className="relative shrink-0">
                      <div
                        className="w-16 h-16 rounded-full p-1 bg-[#09121e] flex items-center justify-center shadow-inner"
                        style={{ border: `2px solid ${s.is_equipped ? "#34d399" : st.ring}` }}
                      >
                        <img
                          src={s.portrait_url}
                          alt={s.name}
                          loading="lazy"
                          className={`w-full h-full object-contain ${!s.is_unlocked ? "grayscale-[45%] opacity-80" : ""}`}
                        />
                      </div>
                      {!s.is_unlocked && (
                        <span className="absolute -bottom-1 -right-1 w-5 h-5 rounded-full bg-[#1a2433] border border-[#475d75] flex items-center justify-center">
                          <Lock className="w-3 h-3 text-[#94a3b8]" />
                        </span>
                      )}
                      {s.is_equipped && (
                        <span className="absolute -bottom-1 -right-1 w-5 h-5 rounded-full bg-[#10b981] border border-[#a7f3d0] flex items-center justify-center">
                          <Check className="w-3 h-3 text-[#042117] stroke-[3]" />
                        </span>
                      )}
                    </div>

                    <div className="min-w-0 flex-1">
                      <div className="text-sm font-bold text-white leading-tight truncate" title={s.name}>
                        {s.name}
                      </div>
                      <div className="text-[11px] text-[#7ae4e7] mt-0.5 flex items-center gap-1">
                        <span>Lenda: <strong>{s.legend_name}</strong></span>
                        {s.is_main_legend && (
                          <span className="rounded bg-[#33270a] border border-[#f5b935]/60 px-1 text-[9px] text-[#ffd700] uppercase">
                            Main
                          </span>
                        )}
                      </div>
                      <div className="mt-1.5">
                        <div className="flex items-center justify-between text-[10px] font-num mb-0.5">
                          <span className={s.is_unlocked ? "text-[#6ee7b7] font-bold" : "text-[#9cb5cc]"}>
                            {s.is_unlocked ? `✓ Nv.${s.current_legend_level}` : `Nv.${s.current_legend_level}/${s.required_legend_level}`}
                          </span>
                          {!s.is_owned && (
                            <span className="text-[#ffd700] font-bold">
                              USD {Number(s.price).toLocaleString("en-US")}
                            </span>
                          )}
                        </div>
                        <div className="w-full h-1.5 rounded-full bg-[#09121c] overflow-hidden border border-[#22354a]">
                          <div
                            className={`h-full rounded-full ${
                              s.is_unlocked ? "bg-emerald-400" : "bg-sky-400"
                            }`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                      </div>
                    </div>
                  </div>
                </div>

                {/* Action Button */}
                {s.is_equipped ? (
                  <div className="flex items-center gap-1.5">
                    <span className="flex-1 rounded-lg bg-[#0f2f23] border border-[#34d399] py-1.5 text-center text-[11px] font-bold text-[#6ee7b7] uppercase inline-flex items-center justify-center gap-1">
                      <Check className="w-3.5 h-3.5" /> Equipado
                    </span>
                    <button
                      type="button"
                      disabled={isBusy}
                      onClick={() => handleEquip(s.legend_name, null)}
                      className="brawl-btn-slate px-2.5 py-1.5 text-[10px] uppercase cursor-pointer disabled:opacity-40"
                      title="Voltar para a skin clássica"
                    >
                      Clássica
                    </button>
                  </div>
                ) : s.is_owned ? (
                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleEquip(s.legend_name, s.skin_id)}
                    className="brawl-btn-blue w-full py-1.5 text-[11px] uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40"
                  >
                    <Sparkles className="w-3.5 h-3.5" /> Equipar em {s.legend_name}
                  </button>
                ) : s.is_unlocked ? (
                  <button
                    type="button"
                    disabled={isBusy || !s.can_afford}
                    onClick={() => handleBuy(s.skin_id)}
                    className="brawl-btn-gold w-full py-1.5 text-[11px] uppercase inline-flex items-center justify-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
                  >
                    <ShoppingBag className="w-3.5 h-3.5" />
                    {s.can_afford ? `Comprar (USD ${Number(s.price).toLocaleString("en-US")})` : `Saldo Insuf. ($${Number(s.price).toLocaleString("en-US")})`}
                  </button>
                ) : (
                  <div className="rounded-lg bg-[#0c1622] border border-[#24374d] py-1.5 px-2 text-center text-[10px] text-[#7d97b0] inline-flex items-center justify-center gap-1">
                    <Lock className="w-3 h-3 shrink-0" />
                    Alcance Nv.{s.required_legend_level} de {s.legend_name}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
