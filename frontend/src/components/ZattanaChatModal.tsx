import React, { useEffect, useRef, useState } from "react";
import {
  Coffee,
  Film,
  Gift,
  Heart,
  KeyRound,
  Send,
  Settings,
  Sparkles,
  Swords,
  X,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { LegendAvatar } from "./UiKit";

export function ZattanaChatModal({
  careerId,
  onClose,
  onUpdated,
  onNotify,
}: {
  careerId: number;
  onClose: () => void;
  onUpdated?: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [rel, setRel] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);

  // Gemini API Settings drawer
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [modelInput, setModelInput] = useState("gemini-2.5-flash");
  const [savingKey, setSavingKey] = useState(false);

  const bottomRef = useRef<HTMLDivElement>(null);

  async function load() {
    try {
      const data = await api.getZattanaRelationship(careerId);
      setRel(data);
      if (data?.gemini?.model) setModelInput(data.gemini.model);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    load();
  }, [careerId]);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [rel?.messages?.length]);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    const txt = input.trim();
    if (!txt || sending) return;
    setSending(true);
    setInput("");
    try {
      const res = await api.sendZattanaChat(careerId, txt);
      if (res.relationship) setRel(res.relationship);
      if (onUpdated) await onUpdated();
    } catch (err: any) {
      setInput(txt);
      onNotify(err.message, "err");
    } finally {
      setSending(false);
    }
  }

  async function handleAction(
    action: "coffee_date" | "private_sparring" | "watch_vods" | "send_gift" | "confess"
  ) {
    setActionBusy(true);
    try {
      const res = await api.performZattanaAction(careerId, action);
      if (res.relationship) setRel(res.relationship);
      onNotify(res.message || "Interação concluída!");
      if (onUpdated) await onUpdated();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleSaveGeminiKey(e: React.FormEvent) {
    e.preventDefault();
    setSavingKey(true);
    try {
      const res = await api.saveGeminiConfig({
        api_key: apiKeyInput.trim() || undefined,
        model: modelInput,
      });
      setApiKeyInput("");
      setSettingsOpen(false);
      onNotify(
        res.configured
          ? `Gemini AI ativado (${res.model})! Zattana agora responde com IA generativa.`
          : "Configuração do Gemini atualizada."
      );
      await load();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setSavingKey(false);
    }
  }

  async function handleClearGeminiKey() {
    setSavingKey(true);
    try {
      await api.saveGeminiConfig({ api_key: "" });
      onNotify("Chave Gemini removida (voltando ao modo local inteligente).");
      await load();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setSavingKey(false);
    }
  }

  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-3 sm:p-5">
      <div className="w-full max-w-2xl rounded-2xl border-2 border-[#a855f7]/70 bg-gradient-to-b from-[#171226] via-[#111827] to-[#0b111c] shadow-[0_0_50px_rgba(168,85,247,0.28)] overflow-hidden flex flex-col max-h-[88vh]">
        {/* Header */}
        <div className="px-4 py-3.5 bg-gradient-to-r from-[#281538] via-[#1b1830] to-[#111b2c] border-b border-[#3c2754] flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="relative shrink-0">
              <LegendAvatar
                src={rel?.legend_portrait || "/assets/legends/brynn.png"}
                name={rel?.name || "Zattana"}
                size="md"
                borderColor={rel?.is_dating ? "#f43f5e" : "#c084fc"}
              />
              <span className="absolute -bottom-0.5 -right-0.5 w-3.5 h-3.5 rounded-full bg-[#10b981] border-2 border-[#1b1830]" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="text-base font-bold text-white truncate">{rel?.name || "Zattana"}</h2>
                {rel && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-[10px] font-bold uppercase ${
                      rel.is_dating
                        ? "bg-rose-500/20 border border-rose-400 text-rose-300"
                        : "bg-purple-500/20 border border-purple-400/60 text-purple-200"
                    }`}
                  >
                    {rel.stage_label}
                  </span>
                )}
                <button
                  type="button"
                  onClick={() => setSettingsOpen((v) => !v)}
                  title="Configurar chave da API Gemini"
                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold cursor-pointer border transition ${
                    rel?.gemini?.configured
                      ? "bg-cyan-500/15 border-cyan-400/70 text-cyan-300"
                      : "bg-[#1a2235] border-[#384b6b] text-[#9cb5cc] hover:border-cyan-400 hover:text-cyan-200"
                  }`}
                >
                  <Sparkles className="w-3 h-3" />
                  {rel?.gemini?.configured ? "Powered by Gemini AI" : "Powered with Gemini"}
                </button>
              </div>
              {rel && (
                <div className="flex items-center gap-2.5 text-[11px] text-[#b4a7cc] mt-0.5 flex-wrap">
                  <span>Main {rel.main_legend} • {rel.overall} OVR</span>
                  <span>•</span>
                  <span className="inline-flex items-center gap-1 text-rose-300 font-num">
                    <Heart className="w-3 h-3 fill-rose-400 text-rose-400" /> Afinidade {rel.affinity}/100
                  </span>
                </div>
              )}
            </div>
          </div>

          <div className="flex items-center gap-1.5 shrink-0">
            <button
              type="button"
              onClick={() => setSettingsOpen((v) => !v)}
              title="Configurações Gemini AI"
              className="p-2 rounded-lg bg-[#161c2e] border border-[#313e59] text-[#9cb5cc] hover:text-white hover:border-[#a855f7] cursor-pointer"
            >
              <Settings className="w-4 h-4" />
            </button>
            <button
              type="button"
              onClick={onClose}
              className="p-2 rounded-lg bg-[#161c2e] border border-[#313e59] text-[#9cb5cc] hover:text-white hover:border-rose-400 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Active Secret Perks Strip */}
        {rel && (rel.secret_potential_unlocked || rel.in_user_org || rel.is_dating) && (
          <div className="px-4 py-2 bg-[#120f21] border-b border-[#2b2042] flex flex-wrap items-center gap-2 text-[10px]">
            {rel.secret_potential_unlocked && (
              <span className="inline-flex items-center gap-1 rounded-md bg-[#2b1f44] border border-[#c084fc]/60 px-2 py-0.5 text-[#e9d5ff] font-semibold">
                <Sparkles className="w-3 h-3 text-[#f5b935]" /> Potencial Oculto Ativo (OVR acompanha o seu: {rel.overall})
              </span>
            )}
            {rel.in_user_org && (
              <span className="inline-flex items-center gap-1 rounded-md bg-[#0f2b22] border border-[#10b981]/60 px-2 py-0.5 text-[#6ee7b7] font-semibold">
                <Zap className="w-3 h-3 text-[#34d399]" /> Na sua ORG: Energia +{rel.org_energy_bonus}/dia
              </span>
            )}
            {rel.is_dating && rel.dating_since_date && (
              <span className="inline-flex items-center gap-1 rounded-md bg-rose-950/70 border border-rose-500/50 px-2 py-0.5 text-rose-200 font-semibold">
                <Heart className="w-3 h-3 fill-rose-400 text-rose-400" /> Namorando desde {rel.dating_since_date}
              </span>
            )}
          </div>
        )}

        {/* Collapsible Gemini API Key Settings */}
        {settingsOpen && (
          <form
            onSubmit={handleSaveGeminiKey}
            className="px-4 py-3 bg-[#0e1624] border-b border-[#263854] space-y-2.5 text-xs"
          >
            <div className="flex items-center justify-between">
              <span className="font-bold text-cyan-300 flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5" /> Integração Google Gemini AI (Opcional)
              </span>
              <span className="text-[10px] text-[#8ba5bf]">
                {rel?.gemini?.configured
                  ? `Ativo (${rel.gemini.key_hint || "via ambiente"})`
                  : "Usando Persona Local Inteligente"}
              </span>
            </div>
            <p className="text-[11px] text-[#9cb5cc]">
              Cole sua chave gratuita do Google AI Studio para conversas 100% livres com Gemini. Salva localmente apenas no seu PC (<code>data/gemini_config.json</code>).
            </p>
            <div className="flex flex-wrap gap-2">
              <input
                type="password"
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                placeholder="Cole sua Gemini API Key (AIza...)"
                className="flex-1 min-w-[200px] rounded-lg border border-[#2d4563] bg-[#0a1018] px-3 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
              />
              <select
                value={modelInput}
                onChange={(e) => setModelInput(e.target.value)}
                className="rounded-lg border border-[#2d4563] bg-[#0a1018] px-2.5 py-1.5 text-xs text-white"
              >
                <option value="gemini-2.5-flash">gemini-2.5-flash</option>
                <option value="gemini-2.0-flash">gemini-2.0-flash</option>
              </select>
              <button
                type="submit"
                disabled={savingKey}
                className="rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07131e] font-bold px-3 py-1.5 text-xs uppercase cursor-pointer disabled:opacity-50"
              >
                Salvar
              </button>
              {rel?.gemini?.source === "file" && (
                <button
                  type="button"
                  disabled={savingKey}
                  onClick={handleClearGeminiKey}
                  className="rounded-lg border border-rose-500/50 text-rose-300 px-2.5 py-1.5 text-xs cursor-pointer"
                >
                  Remover
                </button>
              )}
            </div>
          </form>
        )}

        {/* Messages Feed */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3 min-h-[260px]">
          {loading ? (
            <div className="py-12 text-center text-xs text-[#9cb5cc]">Carregando conversa...</div>
          ) : (
            (rel?.messages || []).map((m: any) => {
              if (m.sender === "system") {
                return (
                  <div
                    key={m.id}
                    className="mx-auto max-w-md rounded-xl border border-[#f5b935]/40 bg-gradient-to-r from-[#261a38] via-[#2b2012] to-[#261a38] px-3.5 py-2 text-center text-[11px] text-[#fde68a]"
                  >
                    {m.content}
                  </div>
                );
              }
              const isUser = m.sender === "user";
              return (
                <div key={m.id} className={`flex ${isUser ? "justify-end" : "justify-start"} items-end gap-2`}>
                  {!isUser && (
                    <img
                      src={rel?.legend_portrait || "/assets/legends/brynn.png"}
                      alt="Zattana"
                      className="w-7 h-7 rounded-full object-cover border border-purple-400/70 shrink-0"
                    />
                  )}
                  <div
                    className={`max-w-[78%] rounded-2xl px-3.5 py-2.5 text-xs leading-relaxed shadow ${
                      isUser
                        ? "bg-gradient-to-br from-[#2563eb] to-[#1d4ed8] text-white rounded-br-sm"
                        : "bg-[#1c1a30] border border-[#3a2d57] text-[#ede9fe] rounded-bl-sm"
                    }`}
                  >
                    <p className="whitespace-pre-wrap">{m.content}</p>
                    <div className="mt-1 flex items-center justify-end gap-1.5 text-[9px] opacity-65">
                      {!isUser && m.powered_by === "gemini" && (
                        <span className="inline-flex items-center gap-0.5 text-cyan-300 font-bold">
                          <Sparkles className="w-2.5 h-2.5" /> Gemini
                        </span>
                      )}
                      <span>{m.event_date || ""}</span>
                    </div>
                  </div>
                </div>
              );
            })
          )}
          {sending && (
            <div className="flex items-center gap-2 text-xs text-purple-300 italic">
              <span className="w-2 h-2 rounded-full bg-purple-400 animate-ping" />
              Zattana está digitando...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Life & Romance Quick Actions Strip */}
        {rel && (
          <div className="px-4 py-2.5 bg-[#101322] border-t border-[#282342] flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              disabled={actionBusy || rel.acted_today}
              onClick={() => handleAction("coffee_date")}
              title={rel.acted_today ? "Já saiu com Zattana hoje" : "Sair juntos (+14 Afinidade, +8 Moral, +6 Energia)"}
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#c084fc] px-2.5 py-1.5 text-[11px] text-[#e9d5ff] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <Coffee className="w-3.5 h-3.5 text-amber-300" /> Sair Juntos
            </button>
            <button
              type="button"
              disabled={actionBusy || rel.acted_today}
              onClick={() => handleAction("private_sparring")}
              title="Treino privado com a Brynn dela (+10 Afinidade, +XP, +4 Química 2v2)"
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#38bdf8] px-2.5 py-1.5 text-[11px] text-[#dbeafe] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <Swords className="w-3.5 h-3.5 text-sky-400" /> Treino c/ Brynn
            </button>
            <button
              type="button"
              disabled={actionBusy || rel.acted_today}
              onClick={() => handleAction("watch_vods")}
              title="Assistir Grand Finals juntos (+10 Afinidade, +6 Moral, +2 Forma)"
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#34d399] px-2.5 py-1.5 text-[11px] text-[#d1fae5] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <Film className="w-3.5 h-3.5 text-emerald-400" /> Ver Finals
            </button>
            <button
              type="button"
              disabled={actionBusy}
              onClick={() => handleAction("send_gift")}
              title="Enviar presente especial (USD 250 • +18 Afinidade, +5 Moral)"
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#f5b935] px-2.5 py-1.5 text-[11px] text-[#fef3c7] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <Gift className="w-3.5 h-3.5 text-[#f5b935]" /> Presente ($250)
            </button>
            {rel.can_confess && !rel.is_dating && (
              <button
                type="button"
                disabled={actionBusy}
                onClick={() => handleAction("confess")}
                className="ml-auto rounded-lg bg-gradient-to-r from-rose-500 to-pink-500 hover:brightness-110 px-3 py-1.5 text-[11px] font-bold text-white uppercase inline-flex items-center gap-1 cursor-pointer shadow-lg animate-pulse"
              >
                <Heart className="w-3.5 h-3.5 fill-white" /> Pedir em Namoro
              </button>
            )}
          </div>
        )}

        {/* Chat Input Bar */}
        <form onSubmit={handleSend} className="p-3 bg-[#0c101b] border-t border-[#232b42] flex items-center gap-2">
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Envie uma mensagem para Zattana..."
            className="flex-1 rounded-xl border border-[#2d3857] bg-[#13192b] px-3.5 py-2.5 text-xs text-white placeholder-[#6b7ca0] focus:border-[#c084fc] focus:outline-none"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="rounded-xl bg-gradient-to-r from-[#a855f7] to-[#ec4899] hover:brightness-110 px-4 py-2.5 text-xs font-bold text-white uppercase inline-flex items-center gap-1.5 cursor-pointer disabled:opacity-40"
          >
            <Send className="w-3.5 h-3.5" /> Enviar
          </button>
        </form>
      </div>
    </div>
  );
}
