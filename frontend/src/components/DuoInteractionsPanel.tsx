import React, { useState } from "react";
import { Flame, HeartHandshake, MessageSquare, PartyPopper, Sparkles, Swords, Target } from "lucide-react";
import { api } from "../api/client";
import { LegendAvatar, Panel } from "./UiKit";

const MOOD_META: Record<string, { label: string; cls: string }> = {
  celebrating: { label: "Comemorando 🏆", cls: "bg-[#3b2c06] border-[#ffd700] text-[#ffd700]" },
  happy: { label: "Feliz & Motivado", cls: "bg-[#113628] border-[#3dd68c] text-[#6ee7b7]" },
  excited: { label: "Empolgado", cls: "bg-[#12334a] border-[#38b6ff] text-[#7ae4e7]" },
  focused: { label: "Focado no Treino", cls: "bg-[#1e2645] border-[#818cf8] text-[#c7d2fe]" },
  angry: { label: "Revoltado 🔥", cls: "bg-[#3d151c] border-[#e5484d] text-[#ff9aa6]" },
  neutral: { label: "De Boa", cls: "bg-[#182736] border-[#365470] text-[#9cb5cc]" },
};

const CHOICE_BTN_CLS: Record<string, string> = {
  primary: "brawl-btn-blue",
  gold: "brawl-btn-gold",
  amber: "brawl-btn-slate border-[#ffd700]/70 text-[#ffd700]",
  danger: "brawl-btn-slate border-[#e5484d]/70 text-[#ff9aa6]",
  muted: "brawl-btn-slate text-[#b4c8db]",
};

export function DuoInteractionsPanel({
  careerId,
  interactionsData,
  compact = false,
  onResponded,
  onNotify,
  onNavigate,
}: {
  careerId: number;
  interactionsData: any;
  compact?: boolean;
  onResponded: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
  onNavigate?: (tab: string) => void;
}) {
  const [busyId, setBusyId] = useState<number | null>(null);

  const active: any[] = interactionsData?.active || [];
  const history: any[] = interactionsData?.history || [];
  const moodKey: string = interactionsData?.partner_mood || "neutral";
  const moodInfo = MOOD_META[moodKey] || MOOD_META.neutral;

  if (compact && active.length === 0) return null;

  async function handleRespond(iid: number, choiceId: string) {
    setBusyId(iid);
    try {
      const res = await api.respondDuoInteraction(careerId, iid, choiceId);
      onNotify(res.summary || "Resposta enviada ao seu Duo!");
      await onResponded();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyId(null);
    }
  }

  return (
    <Panel
      title={`Interações & Missões — Duo Oficial (${interactionsData?.partner_name || "Parceiro"})`}
      subtitle={
        active.length > 0
          ? `${active.length} interação(ões)/missão(ões) ativa(s) com seu parceiro de Camps`
          : "Seu parceiro oficial de Camps pode chamar para treinar MD3, reagir a resultados, comemorar títulos ou sugerir novas Comps!"
      }
      action={
        <div className="flex items-center gap-2">
          <span className={`rounded-md border px-2.5 py-1 text-[10px] uppercase font-bold ${moodInfo.cls}`}>
            Clima: {moodInfo.label}
          </span>
          {interactionsData?.duo_avg_ovr && (
            <span className="rounded bg-[#102030] border border-[#2c4b68] px-2 py-1 text-[10px] font-num text-[#9cb5cc]">
              OVR Médio {interactionsData.duo_avg_ovr}
            </span>
          )}
        </div>
      }
    >
      {active.length === 0 ? (
        <div className="rounded-lg bg-[#0d1a26] border border-[#253f58] p-4 flex items-center gap-3 text-xs text-[#9cb5cc]">
          <HeartHandshake className="w-5 h-5 text-[#7ae4e7] shrink-0" />
          <div>
            Nenhuma mensagem pendente do seu Duo Oficial hoje. Avance os dias ou dispute Campeonatos 2v2 para novas interações!
          </div>
        </div>
      ) : (
        <div className="space-y-3">
          {active.map((item) => {
            const isAngry = item.interaction_type === "angry_camp";
            const isTitle = item.interaction_type === "celebrate_title";
            const isMissionActive = item.status === "active" && item.progress_target > 0;
            const pct = item.progress_target > 0 ? Math.min(100, Math.round((item.progress_current / item.progress_target) * 100)) : 0;

            return (
              <div
                key={item.id}
                className={`rounded-xl border-2 p-4 space-y-3 ${
                  isAngry
                    ? "border-[#e5484d] bg-gradient-to-r from-[#2e1319] to-[#1a1622]"
                    : isTitle
                      ? "border-[#ffd700] bg-gradient-to-r from-[#2e250b] to-[#162333]"
                      : isMissionActive
                        ? "border-[#38b6ff] bg-gradient-to-r from-[#10293d] to-[#122030]"
                        : "border-[#355c7d] bg-[#101f2e]"
                }`}
              >
                <div className="flex items-start gap-3">
                  <LegendAvatar
                    src={item.partner_portrait}
                    name={item.partner_name}
                    size="sm"
                    borderColor={isAngry ? "#e5484d" : isTitle ? "#ffd700" : "#38b6ff"}
                  />
                  <div className="flex-1 min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      {isTitle ? (
                        <PartyPopper className="w-4 h-4 text-[#ffd700] shrink-0" />
                      ) : isAngry ? (
                        <Flame className="w-4 h-4 text-[#ff8787] shrink-0" />
                      ) : isMissionActive ? (
                        <Target className="w-4 h-4 text-[#38b6ff] shrink-0" />
                      ) : (
                        <MessageSquare className="w-4 h-4 text-[#7ae4e7] shrink-0" />
                      )}
                      <span className="text-sm text-white font-bold">{item.title}</span>
                      {isMissionActive && (
                        <span className="rounded bg-[#38b6ff] text-[#0c1622] px-2 py-0.5 text-[10px] font-num font-bold uppercase">
                          MISSÃO ATIVA
                        </span>
                      )}
                    </div>
                    <p className="text-xs text-[#d6e9fa] mt-1 italic">"{item.message}"</p>
                  </div>
                </div>

                {/* Live Mission Progress Bar (e.g. "Jogue partidas com {{Duo}} 0/3") */}
                {item.mission_label && item.progress_target > 0 && (
                  <div className="rounded-lg bg-[#0b1622] border border-[#2a4763] p-3 space-y-1.5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="text-[#7ae4e7] font-bold flex items-center gap-1.5">
                        <Swords className="w-3.5 h-3.5 text-[#ffd700]" /> {item.mission_label}
                      </span>
                      <span className="font-num text-[#ffd700] font-bold">
                        {item.progress_current}/{item.progress_target}
                      </span>
                    </div>
                    <div className="h-2 rounded-full bg-[#15283a] overflow-hidden">
                      <div
                        className="h-full bg-gradient-to-r from-[#38b6ff] to-[#ffd700] transition-all"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                    {isMissionActive && onNavigate && (
                      <div className="flex justify-end pt-1">
                        <button
                          type="button"
                          onClick={() => onNavigate("ranked")}
                          className="text-[11px] text-[#ffd700] hover:underline uppercase cursor-pointer"
                        >
                          Ir para Ranked 2v2 cumprir missão →
                        </button>
                      </div>
                    )}
                  </div>
                )}

                {/* Pending Response Choices */}
                {item.status === "pending" && item.choices?.length > 0 && (
                  <div className="flex flex-wrap gap-2 pt-1">
                    {item.choices.map((ch: any) => (
                      <button
                        key={ch.id}
                        type="button"
                        disabled={busyId === item.id}
                        onClick={() => handleRespond(item.id, ch.id)}
                        title={ch.hint}
                        className={`${CHOICE_BTN_CLS[ch.style] || "brawl-btn-slate"} px-3.5 py-2 text-xs uppercase cursor-pointer disabled:opacity-40 flex flex-col items-start`}
                      >
                        <span>{ch.label}</span>
                        {ch.hint && <span className="text-[9px] opacity-80 normal-case font-normal">{ch.hint}</span>}
                      </button>
                    ))}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {!compact && history.length > 0 && (
        <div className="mt-4 pt-3 border-t border-[#22394f] space-y-1.5">
          <div className="text-[10px] uppercase text-[#7c97b0] flex items-center gap-1">
            <Sparkles className="w-3 h-3 text-[#ffd700]" /> Histórico Recente com {interactionsData?.partner_name}
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-2">
            {history.slice(0, 4).map((h) => (
              <div
                key={h.id}
                className="rounded-lg bg-[#0d1925] border border-[#21384f] px-3 py-2 flex items-center justify-between gap-2 text-[11px]"
              >
                <span className="text-[#c7d9ea] truncate">{h.title}</span>
                <span
                  className={`rounded px-1.5 py-0.5 text-[9px] uppercase font-bold shrink-0 ${
                    h.status === "completed"
                      ? "bg-[#123628] text-[#6ee7b7]"
                      : "bg-[#2a2024] text-[#9cb5cc]"
                  }`}
                >
                  {h.status === "completed" ? "Concluída" : "Recusada"}
                </span>
              </div>
            ))}
          </div>
        </div>
      )}
    </Panel>
  );
}
