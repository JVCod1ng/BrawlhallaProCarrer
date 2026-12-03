import React, { useMemo, useState } from "react";
import { ArrowLeftRight, Check, Crown, Search, Shield, Sparkles, Swords } from "lucide-react";
import { api } from "../api/client";
import type { LegendInfo, MetaData } from "../types";

export function ProfilePicksSection({
  careerId,
  meta,
  currentMain,
  currentSecondary,
  equippedSkinPortrait,
  equippedSkinName,
  legendLevels,
  onSaved,
  onOpenSkinsForLegend,
  onNotify,
}: {
  careerId: number;
  meta: MetaData;
  currentMain: string;
  currentSecondary: string;
  equippedSkinPortrait?: string;
  equippedSkinName?: string | null;
  legendLevels: Record<string, number>;
  onSaved: () => Promise<void>;
  onOpenSkinsForLegend?: (legendName: string) => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [selectedMain, setSelectedMain] = useState(currentMain);
  const [selectedSec, setSelectedSec] = useState(currentSecondary);
  const [editingSlot, setEditingSlot] = useState<"main" | "secondary">("main");
  const [search, setSearch] = useState("");
  const [weaponFilter, setWeaponFilter] = useState<string>("");
  const [saving, setSaving] = useState(false);

  const mainInfo = useMemo(
    () => meta.legends.find((l) => l.name === selectedMain) || meta.legends[0],
    [meta.legends, selectedMain]
  );
  const secInfo = useMemo(
    () => meta.legends.find((l) => l.name === selectedSec) || meta.legends[1] || meta.legends[0],
    [meta.legends, selectedSec]
  );

  const hasChanges = selectedMain !== currentMain || selectedSec !== currentSecondary;

  const filteredLegends = useMemo(() => {
    const q = search.trim().toLowerCase();
    return [...meta.legends]
      .filter((l) => {
        if (weaponFilter && l.weapon1 !== weaponFilter && l.weapon2 !== weaponFilter) return false;
        if (q) {
          const hay = `${l.name} ${l.weapon1} ${l.weapon2}`.toLowerCase();
          if (!hay.includes(q)) return false;
        }
        return true;
      })
      .sort((a, b) => {
        // Put current picks & highest level legends near top when not searching
        const aLv = legendLevels[a.name] || 1;
        const bLv = legendLevels[b.name] || 1;
        if (aLv !== bLv) return bLv - aLv;
        return a.name.localeCompare(b.name);
      });
  }, [meta.legends, search, weaponFilter, legendLevels]);

  function handleSelectLegend(leg: LegendInfo) {
    if (editingSlot === "main") {
      setSelectedMain(leg.name);
    } else {
      setSelectedSec(leg.name);
    }
  }

  function handleSwap() {
    setSelectedMain(selectedSec);
    setSelectedSec(selectedMain);
  }

  async function handleSave() {
    setSaving(true);
    try {
      await api.updateSettings(careerId, {
        main_legend: selectedMain,
        secondary_legend: selectedSec,
      });
      onNotify(`Picks atualizados! Main: ${selectedMain} • Counterpick: ${selectedSec}`);
      await onSaved();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setSaving(false);
    }
  }

  function renderStatDots(label: string, val: number, color: string) {
    return (
      <div className="flex items-center gap-1.5 text-[10px]">
        <span className="w-7 text-[#8ba5bf] uppercase font-bold">{label}</span>
        <div className="flex-1 flex gap-0.5">
          {Array.from({ length: 10 }).map((_, idx) => (
            <span
              key={idx}
              className="h-1.5 flex-1 rounded-sm"
              style={{ backgroundColor: idx < val ? color : "#162638" }}
            />
          ))}
        </div>
        <span className="w-3 text-right font-num text-white font-bold">{val}</span>
      </div>
    );
  }

  const mainLv = legendLevels[mainInfo.name] || 1;
  const secLv = legendLevels[secInfo.name] || 1;
  const mainPortrait =
    selectedMain === currentMain && equippedSkinPortrait ? equippedSkinPortrait : mainInfo.portrait_url;

  return (
    <div className="space-y-5">
      {/* Top Loadout Showcase: Main vs Counterpick */}
      <div className="rounded-2xl border-2 border-[#315575] bg-gradient-to-br from-[#14273c] via-[#101e2e] to-[#0b1521] p-4 md:p-5 shadow-xl space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="text-base sm:text-lg font-bold text-[#ffd700] uppercase tracking-wide flex items-center gap-2 brawl-shadow-sm">
              <Swords className="w-5 h-5 text-[#7ae4e7]" /> Meus Picks Oficiais (Main &amp; Counterpick)
            </h2>
            <p className="text-xs text-[#9cb5cc]">
              Clique no slot abaixo (Lenda Principal ou Secundária) e escolha sua Lenda na grade oficial.
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              onClick={handleSwap}
              className="brawl-btn-slate px-3 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer"
              title="Inverter Main e Secundária"
            >
              <ArrowLeftRight className="w-3.5 h-3.5 text-[#7ae4e7]" /> Inverter
            </button>
            <button
              type="button"
              disabled={saving || !hasChanges}
              onClick={handleSave}
              className="brawl-btn-gold px-4 py-2 text-xs uppercase font-bold inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40 disabled:cursor-not-allowed"
            >
              <Check className="w-4 h-4" /> {saving ? "Salvando..." : hasChanges ? "Salvar Picks" : "Picks Salvos"}
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {/* MAIN SLOT */}
          <div
            onClick={() => setEditingSlot("main")}
            className={`rounded-xl border-2 p-4 cursor-pointer transition relative ${
              editingSlot === "main"
                ? "border-[#ffd700] bg-gradient-to-br from-[#2b220c] via-[#192336] to-[#101c2b] shadow-[0_0_24px_rgba(255,215,0,0.22)]"
                : "border-[#2a4561] bg-[#0e1b29] hover:border-[#ffd700]/60"
            }`}
          >
            <div className="flex items-center justify-between mb-3">
              <span className="inline-flex items-center gap-1.5 rounded-md bg-[#382b08] border border-[#ffd700] px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#ffd700]">
                <Crown className="w-3 h-3" /> Lenda Principal (Main)
              </span>
              {editingSlot === "main" ? (
                <span className="text-[10px] font-bold uppercase text-[#ffd700] animate-pulse">● Selecionando</span>
              ) : (
                <span className="text-[10px] text-[#7c97b0]">Clique para alterar</span>
              )}
            </div>

            <div className="flex items-center gap-4">
              <div className="relative shrink-0">
                <img
                  src={mainPortrait}
                  alt={mainInfo.name}
                  className="w-20 h-20 rounded-2xl object-contain bg-[#09131f] border-2 border-[#ffd700] p-1 shadow-lg"
                />
                <span
                  className={`absolute -bottom-1.5 left-1/2 -translate-x-1/2 rounded px-1.5 py-[1px] text-[10px] font-num font-bold whitespace-nowrap ${
                    mainLv >= 100
                      ? "bg-[#3b2c06] border border-[#f8ce46] text-[#f8ce46]"
                      : mainLv >= 50
                        ? "bg-[#123628] border border-[#34d399] text-[#6ee7b7]"
                        : "bg-[#102438] border border-[#38b6ff] text-[#7ae4e7]"
                  }`}
                >
                  Nv.{mainLv}
                </span>
              </div>
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="flex items-center gap-2 flex-wrap">
                  <span className="text-lg font-bold text-white truncate">{mainInfo.name}</span>
                  {selectedMain === currentMain && equippedSkinName && (
                    <span className="rounded bg-cyan-500/20 border border-cyan-400/60 px-1.5 py-0.5 text-[10px] font-bold text-cyan-200 inline-flex items-center gap-1">
                      <Sparkles className="w-2.5 h-2.5" /> {equippedSkinName}
                    </span>
                  )}
                </div>
                <div className="text-xs text-[#7ae4e7]">
                  {mainInfo.weapon1} • {mainInfo.weapon2}
                </div>
                <div className="space-y-1 pt-1">
                  {renderStatDots("FOR", mainInfo.strength, "#f87171")}
                  {renderStatDots("DES", mainInfo.dexterity, "#fbbf24")}
                  {renderStatDots("DEF", mainInfo.defense, "#38bdf8")}
                  {renderStatDots("VEL", mainInfo.speed, "#34d399")}
                </div>
              </div>
            </div>
          </div>

          {/* SECONDARY SLOT */}
          <div
            onClick={() => setEditingSlot("secondary")}
            className={`rounded-xl border-2 p-4 cursor-pointer transition relative ${
              editingSlot === "secondary"
                ? "border-[#38bdf8] bg-gradient-to-br from-[#0e2a40] via-[#142336] to-[#0f1c2b] shadow-[0_0_24px_rgba(56,189,248,0.22)]"
                : "border-[#2a4561] bg-[#0e1b29] hover:border-[#38bdf8]/60"
            }`}
          >
            <div className="flex items-center justify-between mb-3">
              <span className="inline-flex items-center gap-1.5 rounded-md bg-[#0f2c42] border border-[#38bdf8] px-2.5 py-0.5 text-[10px] font-bold uppercase text-[#7ae4e7]">
                <Shield className="w-3 h-3" /> Lenda Secundária (Counterpick)
              </span>
              {editingSlot === "secondary" ? (
                <span className="text-[10px] font-bold uppercase text-[#7ae4e7] animate-pulse">● Selecionando</span>
              ) : (
                <span className="text-[10px] text-[#7c97b0]">Clique para alterar</span>
              )}
            </div>

            <div className="flex items-center gap-4">
              <div className="relative shrink-0">
                <img
                  src={secInfo.portrait_url}
                  alt={secInfo.name}
                  className="w-20 h-20 rounded-2xl object-contain bg-[#09131f] border-2 border-[#38bdf8] p-1 shadow-lg"
                />
                <span
                  className={`absolute -bottom-1.5 left-1/2 -translate-x-1/2 rounded px-1.5 py-[1px] text-[10px] font-num font-bold whitespace-nowrap ${
                    secLv >= 100
                      ? "bg-[#3b2c06] border border-[#f8ce46] text-[#f8ce46]"
                      : secLv >= 50
                        ? "bg-[#123628] border border-[#34d399] text-[#6ee7b7]"
                        : "bg-[#102438] border border-[#38b6ff] text-[#7ae4e7]"
                  }`}
                >
                  Nv.{secLv}
                </span>
              </div>
              <div className="min-w-0 flex-1 space-y-1.5">
                <div className="text-lg font-bold text-white truncate">{secInfo.name}</div>
                <div className="text-xs text-[#7ae4e7]">
                  {secInfo.weapon1} • {secInfo.weapon2}
                </div>
                <div className="space-y-1 pt-1">
                  {renderStatDots("FOR", secInfo.strength, "#f87171")}
                  {renderStatDots("DES", secInfo.dexterity, "#fbbf24")}
                  {renderStatDots("DEF", secInfo.defense, "#38bdf8")}
                  {renderStatDots("VEL", secInfo.speed, "#34d399")}
                </div>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Interactive Legend Roster Picker */}
      <div className="rounded-xl border-2 border-[#253e59] bg-[#0f1b28] p-4 space-y-3.5">
        <div className="flex flex-wrap items-center justify-between gap-2.5">
          <div className="relative flex-1 min-w-[220px]">
            <Search className="w-3.5 h-3.5 text-[#7c97b0] absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder={`Buscar Lenda ou Arma para ${editingSlot === "main" ? "Main" : "Counterpick"}...`}
              className="w-full rounded-lg border border-[#2b4661] bg-[#0a141f] pl-8 pr-3 py-2 text-xs text-white placeholder-[#6b86a1] focus:border-[#ffd700] focus:outline-none"
            />
          </div>

          <div className="text-xs text-[#9cb5cc]">
            Editando:{" "}
            <strong className={editingSlot === "main" ? "text-[#ffd700]" : "text-[#7ae4e7]"}>
              {editingSlot === "main" ? "LENDA PRINCIPAL" : "LENDA SECUNDÁRIA"}
            </strong>
          </div>
        </div>

        {/* Weapon Filter Pills */}
        <div className="flex flex-wrap gap-1.5">
          <button
            type="button"
            onClick={() => setWeaponFilter("")}
            className={`rounded-md px-2.5 py-1 text-[10px] font-bold uppercase cursor-pointer border transition ${
              weaponFilter === ""
                ? "bg-[#ffd700] border-[#ffd700] text-[#0b1521]"
                : "bg-[#142435] border-[#29435c] text-[#9cb5cc] hover:text-white"
            }`}
          >
            Todas Armas ({meta.legends.length})
          </button>
          {meta.weapons.map((w) => (
            <button
              key={w}
              type="button"
              onClick={() => setWeaponFilter((cur) => (cur === w ? "" : w))}
              className={`rounded-md px-2 py-1 text-[10px] font-bold uppercase cursor-pointer border transition ${
                weaponFilter === w
                  ? "bg-[#38bdf8] border-[#7dd3fc] text-[#071522]"
                  : "bg-[#132232] border-[#263e56] text-[#8ba5bf] hover:text-white hover:border-[#38bdf8]"
              }`}
            >
              {w}
            </button>
          ))}
        </div>

        {/* Legends Visual Grid */}
        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 lg:grid-cols-5 xl:grid-cols-6 gap-2.5 max-h-[460px] overflow-y-auto pr-1">
          {filteredLegends.map((leg) => {
            const isMain = leg.name === selectedMain;
            const isSec = leg.name === selectedSec;
            const lv = legendLevels[leg.name] || 1;
            const unlocked50 = lv >= 50;

            return (
              <div
                key={leg.hero_id}
                onClick={() => handleSelectLegend(leg)}
                className={`rounded-xl border-2 p-2.5 flex flex-col items-center text-center gap-1.5 cursor-pointer transition relative group ${
                  isMain
                    ? "border-[#ffd700] bg-gradient-to-b from-[#33270a] to-[#132132] shadow-[0_0_16px_rgba(255,215,0,0.2)]"
                    : isSec
                      ? "border-[#38bdf8] bg-gradient-to-b from-[#0f2c42] to-[#122030]"
                      : "border-[#233a52] bg-[#12202f] hover:border-[#7ae4e7] hover:bg-[#17293c]"
                }`}
              >
                {isMain && (
                  <span className="absolute top-1.5 left-1.5 rounded bg-[#ffd700] text-[#0b1521] px-1.5 py-[1px] text-[8px] font-extrabold uppercase">
                    MAIN
                  </span>
                )}
                {isSec && !isMain && (
                  <span className="absolute top-1.5 left-1.5 rounded bg-[#38bdf8] text-[#071522] px-1.5 py-[1px] text-[8px] font-extrabold uppercase">
                    2ND
                  </span>
                )}
                {lv > 1 && (
                  <span
                    className={`absolute top-1.5 right-1.5 rounded px-1.5 py-[1px] text-[9px] font-num font-bold ${
                      lv >= 100
                        ? "bg-[#3b2c06] border border-[#f8ce46] text-[#f8ce46]"
                        : unlocked50
                          ? "bg-[#123828] border border-[#34d399] text-[#6ee7b7]"
                          : "bg-[#0e2133] text-[#7ae4e7]"
                    }`}
                  >
                    Nv.{lv}
                  </span>
                )}

                <img
                  src={leg.portrait_url}
                  alt={leg.name}
                  loading="lazy"
                  className="w-14 h-14 rounded-full object-cover bg-[#09121c] border border-[#335270] mt-2 group-hover:scale-105 transition"
                />
                <div className="text-xs font-bold text-white leading-tight truncate w-full">{leg.name}</div>
                <div className="text-[9px] text-[#8ba5bf] truncate w-full">
                  {leg.weapon1} / {leg.weapon2}
                </div>

                {unlocked50 && onOpenSkinsForLegend && (
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      onOpenSkinsForLegend(leg.name);
                    }}
                    className="mt-0.5 rounded bg-[#271b3d] border border-[#c084fc]/70 hover:brightness-125 px-1.5 py-0.5 text-[9px] font-bold text-[#e9d5ff] inline-flex items-center gap-0.5 cursor-pointer"
                  >
                    <Sparkles className="w-2.5 h-2.5 text-[#ffd700]" /> Skins Nv.50
                  </button>
                )}
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
