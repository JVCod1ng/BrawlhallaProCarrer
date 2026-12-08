import React, { useState } from "react";
import { Flame, HeartHandshake, Mic, Sparkles, Trophy, Zap } from "lucide-react";
import { api } from "../api/client";
import type { PressConferenceData } from "../types";

export function PressConferenceModal({
  careerId,
  conference,
  onCompleted,
  onNotify,
}: {
  careerId: number;
  conference: PressConferenceData;
  onCompleted: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<any | null>(null);

  async function handleChoose(style: "humble" | "confident" | "trashtalk") {
    setBusy(true);
    try {
      const res = await api.answerPressConference(careerId, conference.id, style);
      setResult(res);
      onNotify(res.headline || "Entrevista de palco publicada!");
    } catch (err: any) {
      onNotify(err.message || "Erro ao responder coletiva", "err");
    } finally {
      setBusy(false);
    }
  }

  async function handleClose() {
    setResult(null);
    await onCompleted();
  }

  const triggerLabel =
    conference.trigger_kind === "title"
      ? "🏆 ENTREVISTA DE CAMPEÃO NO PALCO"
      : conference.trigger_kind === "rival_win"
        ? "🔥 MICROFONE ABERTO APÓS VENCER RIVAL OFICIAL"
        : "🎙️ COLETIVA PÓS-TOP 4 DO CAMPEONATO";

  const styleMeta: Record<
    string,
    { icon: any; border: string; bg: string; badge: string; badgeText: string }
  > = {
    humble: {
      icon: HeartHandshake,
      border: "border-[#34d399]/70 hover:border-[#34d399]",
      bg: "bg-gradient-to-br from-[#0e261f] to-[#0c1824]",
      badge: "bg-[#12382b] text-[#6ee7b7]",
      badgeText: "Humilde • +Reputação & Patrocínios",
    },
    confident: {
      icon: Zap,
      border: "border-[#38bdf8]/70 hover:border-[#38bdf8]",
      bg: "bg-gradient-to-br from-[#0f2538] to-[#0c1824]",
      badge: "bg-[#12344d] text-[#7ae4e7]",
      badgeText: "Confiante / Hype • ++Fanbase",
    },
    trashtalk: {
      icon: Flame,
      border: "border-[#f97316]/80 hover:border-[#fb923c]",
      bg: "bg-gradient-to-br from-[#2d1610] to-[#121622]",
      badge: "bg-[#431c10] text-[#fdba74]",
      badgeText: "Farpada / Trash Talk • +++Fanbase & Rivalidade!",
    },
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/80 backdrop-blur-sm p-4">
      <div className="w-full max-w-2xl rounded-2xl border-2 border-[#f5b935] bg-gradient-to-b from-[#162638] via-[#101c2a] to-[#0b141f] shadow-[0_0_50px_rgba(245,185,53,0.22)] overflow-hidden">
        {/* Stage Header */}
        <div className="bg-gradient-to-r from-[#2b200c] via-[#1d2c3f] to-[#261832] border-b border-[#344e69] px-6 py-4 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-11 h-11 rounded-xl bg-[#f5b935]/15 border-2 border-[#f5b935] flex items-center justify-center shrink-0">
              <Mic className="w-6 h-6 text-[#ffd700]" />
            </div>
            <div className="min-w-0">
              <div className="text-[10px] font-bold uppercase tracking-widest text-[#ffd700]">
                {triggerLabel}
              </div>
              <h2 className="text-lg font-bold text-white truncate">
                {conference.tournament_name}
              </h2>
            </div>
          </div>
          {conference.placement ? (
            <span className="shrink-0 inline-flex items-center gap-1 rounded-lg bg-[#2e240e] border border-[#f5b935] px-2.5 py-1 text-xs font-num font-bold text-[#ffd700]">
              <Trophy className="w-3.5 h-3.5" /> #{conference.placement}
            </span>
          ) : null}
        </div>

        <div className="p-6 space-y-5">
          {!result ? (
            <>
              {/* Reporter Question Bubble */}
              <div className="rounded-xl border border-[#2d4a66] bg-[#0c1622] p-4">
                <div className="text-[10px] uppercase tracking-wider text-[#7ae4e7] font-bold mb-1">
                  Apresentador do Palco • Transmissão Oficial
                </div>
                <p className="text-sm md:text-base text-white leading-relaxed italic">
                  “{conference.question}”
                </p>
                {conference.rival_name && (
                  <div className="mt-2 inline-flex items-center gap-1.5 rounded bg-[#361717] border border-[#e5484d]/60 px-2.5 py-0.5 text-[11px] text-[#ffb4b4]">
                    <Flame className="w-3.5 h-3.5 text-[#f97316]" />
                    Rival em destaque: <strong>{conference.rival_name}</strong>
                  </div>
                )}
              </div>

              {/* 3 Style Choices */}
              <div className="space-y-3">
                <div className="text-[11px] uppercase tracking-wider text-[#9cb5cc] font-semibold">
                  Escolha o tom da sua resposta ao vivo:
                </div>
                {(conference.options || []).map((opt) => {
                  const m = styleMeta[opt.style] || styleMeta.confident;
                  const Icon = m.icon;
                  return (
                    <button
                      key={opt.style}
                      disabled={busy}
                      onClick={() => handleChoose(opt.style as any)}
                      className={`w-full text-left rounded-xl border-2 p-4 transition cursor-pointer disabled:opacity-50 ${m.border} ${m.bg}`}
                    >
                      <div className="flex flex-wrap items-center justify-between gap-2 mb-1.5">
                        <span className="inline-flex items-center gap-2 text-sm font-bold text-white uppercase">
                          <Icon className="w-4 h-4 text-[#ffd700]" />
                          {opt.label}
                        </span>
                        <span className={`rounded-full px-2.5 py-0.5 text-[10px] font-bold ${m.badge}`}>
                          {opt.effects_hint || m.badgeText}
                        </span>
                      </div>
                      <p className="text-xs text-[#d6e7f7] leading-relaxed">
                        “{opt.quote}”
                      </p>
                    </button>
                  );
                })}
              </div>
            </>
          ) : (
            /* Post-Answer Impact Summary */
            <div className="space-y-4">
              <div className="rounded-xl border-2 border-[#34d399] bg-[#0e261e] p-4 space-y-2">
                <div className="text-[10px] uppercase tracking-widest text-[#6ee7b7] font-bold flex items-center gap-1.5">
                  <Sparkles className="w-3.5 h-3.5" /> REPERCUSSÃO NA TRANSMISSÃO &amp; MÍDIA
                </div>
                <div className="text-base font-bold text-white">{result.headline}</div>
                <p className="text-xs text-[#d1fae5] leading-relaxed">{result.summary}</p>
              </div>

              <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 font-num">
                <div className="rounded-lg bg-[#0d1926] border border-[#243d57] p-3 text-center">
                  <div className="text-[10px] uppercase text-[#8ba5bf]">Fanbase</div>
                  <div className="text-lg font-bold text-[#7ae4e7]">
                    +{Number(result.fanbase_delta || 0).toLocaleString()}
                  </div>
                </div>
                <div className="rounded-lg bg-[#0d1926] border border-[#243d57] p-3 text-center">
                  <div className="text-[10px] uppercase text-[#8ba5bf]">Reputação</div>
                  <div
                    className={`text-lg font-bold ${
                      Number(result.reputation_delta || 0) >= 0 ? "text-[#34d399]" : "text-[#fbbf24]"
                    }`}
                  >
                    {Number(result.reputation_delta || 0) >= 0 ? "+" : ""}
                    {result.reputation_delta || 0}
                  </div>
                </div>
                {Number(result.rivalry_heat_delta || 0) > 0 && (
                  <div className="rounded-lg bg-[#291512] border border-[#f97316] p-3 text-center">
                    <div className="text-[10px] uppercase text-[#fdba74]">Rivalidade</div>
                    <div className="text-lg font-bold text-[#fb923c]">
                      +{result.rivalry_heat_delta} 🔥
                    </div>
                  </div>
                )}
                {result.sponsor_bonus_triggered && (
                  <div className="rounded-lg bg-[#28200d] border border-[#f5b935] p-3 text-center">
                    <div className="text-[10px] uppercase text-[#fde68a]">Patrocínio</div>
                    <div className="text-xs font-bold text-[#ffd700] mt-1">
                      Nova Proposta no E-mail!
                    </div>
                  </div>
                )}
              </div>

              <div className="flex justify-end pt-2">
                <button
                  onClick={handleClose}
                  className="brawl-btn-gold px-6 py-2.5 text-xs uppercase font-bold cursor-pointer"
                >
                  Continuar Carreira
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
