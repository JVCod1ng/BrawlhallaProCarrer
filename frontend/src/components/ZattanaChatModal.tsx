import React, { useEffect, useRef, useState } from "react";
import {
  AlertTriangle,
  Brain,
  CheckCircle2,
  Clock,
  Coffee,
  Film,
  Gift,
  Heart,
  KeyRound,
  RefreshCw,
  Send,
  Settings,
  Sparkles,
  Swords,
  X,
  Zap,
} from "lucide-react";
import { api } from "../api/client";
import { LegendAvatar } from "./UiKit";

const FALLBACK_MODEL_OPTIONS = [
  { id: "gemini-3.5-flash-lite", label: "Gemini 3.5 Flash Lite (Recomendado • Rápido)" },
  { id: "gemini-flash-lite-latest", label: "Gemini Flash-Lite Latest (Estável)" },
  { id: "gemini-3.1-flash-lite", label: "Gemini 3.1 Flash Lite (Ultra-Rápido)" },
  { id: "gemini-3.5-flash", label: "Gemini 3.5 Flash (Mais Expressivo)" },
  { id: "gemini-flash-latest", label: "Gemini Flash Latest" },
];

export function ZattanaChatModal({
  careerId,
  characterKey = "zattana",
  initialName,
  initialPortrait,
  onClose,
  onUpdated,
  onNotify,
}: {
  careerId: number;
  characterKey?: string;
  initialName?: string;
  initialPortrait?: string;
  onClose: () => void;
  onUpdated?: () => Promise<void>;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [rel, setRel] = useState<any>(null);
  const [loading, setLoading] = useState(true);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);
  const [actionBusy, setActionBusy] = useState(false);
  const [aiWarning, setAiWarning] = useState<string | null>(null);

  // Gemini API Settings drawer
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [modelInput, setModelInput] = useState("gemini-3.5-flash-lite");
  const [savingKey, setSavingKey] = useState(false);
  const [testingAi, setTestingAi] = useState(false);
  const [testResult, setTestResult] = useState<{
    ok: boolean;
    model: string;
    latency_ms: number;
    sample_reply: string | null;
    error: string | null;
  } | null>(null);

  const bottomRef = useRef<HTMLDivElement>(null);

  async function load() {
    try {
      const data = await api.getCharacterRelationship(careerId, characterKey);
      setRel(data);
      if (data?.gemini?.model) setModelInput(data.gemini.model);
      if (data?.gemini?.last_error) setAiWarning(data.gemini.last_error);
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setLoading(false);
    }
  }

  function handleClose() {
    onClose();
    if (onUpdated) {
      void onUpdated();
    }
  }

  useEffect(() => {
    setLoading(true);
    setAiWarning(null);
    setTestResult(null);
    load();
  }, [careerId, characterKey]);

  const lastMsgId = rel?.messages?.length ? rel.messages[rel.messages.length - 1]?.id : null;
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [rel?.messages?.length, lastMsgId]);

  async function handleSend(e: React.FormEvent) {
    e.preventDefault();
    const txt = input.trim();
    if (!txt || sending) return;
    setSending(true);
    setInput("");
    try {
      const res = await api.sendCharacterChat(careerId, txt, characterKey);
      if (res.relationship) setRel(res.relationship);
      if (res.powered_by === "gemini") {
        setAiWarning(null);
      } else if (res.ai_error) {
        setAiWarning(res.ai_error);
      }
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
      const res = await api.performCharacterAction(careerId, action, characterKey);
      if (res.relationship) setRel(res.relationship);
      onNotify(res.message || "Interação concluída!");
      if (onUpdated) await onUpdated();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setActionBusy(false);
    }
  }

  async function handleTestGemini(overrideKey?: string) {
    setTestingAi(true);
    setTestResult(null);
    try {
      const res = await api.testGeminiConfig({
        api_key: (overrideKey ?? apiKeyInput).trim() || undefined,
        model: modelInput,
      });
      setTestResult(res);
      if (res.ok) {
        setAiWarning(null);
        onNotify(`Gemini AI conectado (${res.model} • ${res.latency_ms}ms)!`);
      } else {
        setAiWarning(res.error || "Falha ao testar Gemini AI.");
        onNotify(res.error || "Falha ao conectar com Gemini AI.", "err");
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setTestingAi(false);
    }
  }

  async function handleSaveGeminiKey(e: React.FormEvent) {
    e.preventDefault();
    setSavingKey(true);
    setTestResult(null);
    try {
      const keyToSave = apiKeyInput.trim();
      const res = await api.saveGeminiConfig({
        api_key: keyToSave || undefined,
        model: modelInput,
      });
      setApiKeyInput("");
      await load();
      if (res.configured) {
        const check = await api.testGeminiConfig({ model: res.model });
        setTestResult(check);
        if (check.ok) {
          setAiWarning(null);
          setSettingsOpen(false);
          onNotify(
            `Gemini AI validado e ativo (${check.model} • ${check.latency_ms}ms)! ${rel?.display_name || "Chat"} já está respondendo com IA.`
          );
        } else {
          setAiWarning(check.error || "Chave salva, mas o teste falhou.");
          onNotify(`Chave salva, mas o teste falhou: ${check.error}`, "err");
        }
      } else {
        onNotify("Configuração do Gemini atualizada.");
      }
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setSavingKey(false);
    }
  }

  async function handleClearGeminiKey() {
    setSavingKey(true);
    setTestResult(null);
    setAiWarning(null);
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

  const charName = rel?.display_name || rel?.name || initialName || (characterKey === "4nto" ? "4nto" : "Zattana");
  const avatarSrc = rel?.legend_portrait || initialPortrait || (characterKey === "zattana" ? "/assets/skins/chun_li.svg" : "");
  const legendLabel = rel?.display_legend || rel?.main_legend || "Wu Shang";
  const hangoutCd = Number(rel?.hangout_cooldown_left ?? 0);
  const giftCd = Number(rel?.gift_cooldown_left ?? 0);
  const giftCost = Number(rel?.gift_cost ?? 600);
  const minConfessAff = Number(rel?.confess_min_affinity ?? 85);
  const minConfessDays = Number(rel?.confess_min_days ?? 21);
  const daysMet = Number(rel?.days_met ?? 0);
  const memoriesCount = Number(rel?.memories_count ?? 0);
  const modelOptions: { id: string; label: string }[] =
    rel?.gemini?.available_models && rel.gemini.available_models.length > 0
      ? rel.gemini.available_models
      : FALLBACK_MODEL_OPTIONS;

  return (
    <div className="fixed inset-0 z-50 bg-black/75 backdrop-blur-sm flex items-center justify-center p-3 sm:p-5">
      <div className="w-full max-w-2xl rounded-2xl border-2 border-[#a855f7]/70 bg-gradient-to-b from-[#171226] via-[#111827] to-[#0b111c] shadow-[0_0_50px_rgba(168,85,247,0.28)] overflow-hidden flex flex-col max-h-[88vh]">
        {/* Header */}
        <div className="px-4 py-3.5 bg-gradient-to-r from-[#281538] via-[#1b1830] to-[#111b2c] border-b border-[#3c2754] flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="relative shrink-0">
              <LegendAvatar
                src={avatarSrc}
                name={charName}
                size="md"
                borderColor={rel?.is_dating ? "#f43f5e" : "#c084fc"}
              />
              <span className="absolute -bottom-0.5 -right-0.5 w-3.5 h-3.5 rounded-full bg-[#10b981] border-2 border-[#1b1830]" />
            </div>
            <div className="min-w-0">
              <div className="flex items-center gap-2 flex-wrap">
                <h2 className="text-base font-bold text-white truncate">{rel?.name || charName}</h2>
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
                  title="Configurar ou testar a API Google Gemini"
                  className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold cursor-pointer border transition ${
                    rel?.gemini?.configured
                      ? aiWarning
                        ? "bg-amber-500/15 border-amber-400/70 text-amber-300"
                        : "bg-cyan-500/15 border-cyan-400/70 text-cyan-300"
                      : "bg-[#1a2235] border-[#384b6b] text-[#9cb5cc] hover:border-cyan-400 hover:text-cyan-200"
                  }`}
                >
                  <Sparkles className="w-3 h-3" />
                  {rel?.gemini?.configured
                    ? `Gemini AI • ${(rel.gemini.model || "3.5-flash-lite").replace("gemini-", "")}`
                    : "Configurar Gemini AI"}
                </button>
              </div>
              {rel && (
                <div className="flex items-center gap-2.5 text-[11px] text-[#b4a7cc] mt-0.5 flex-wrap">
                  <span>Main {legendLabel} • {rel.overall}/{rel.potential} OVR</span>
                  <span>•</span>
                  <span
                    className="inline-flex items-center gap-1 text-rose-300 font-num"
                    title={`Evolução lenta: Namoro exige Afinidade ${minConfessAff}+ e ${minConfessDays}+ dias se conhecendo (atual: ${daysMet}d)`}
                  >
                    <Heart className="w-3 h-3 fill-rose-400 text-rose-400" /> Afinidade {rel.affinity}/100
                  </span>
                  {!rel.is_dating && (
                    <span className="text-[10px] text-[#8ba5bf] font-num">
                      ({daysMet}d se conhecendo)
                    </span>
                  )}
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
              onClick={handleClose}
              className="p-2 rounded-lg bg-[#161c2e] border border-[#313e59] text-[#9cb5cc] hover:text-white hover:border-rose-400 cursor-pointer"
            >
              <X className="w-4 h-4" />
            </button>
          </div>
        </div>

        {/* Active Secret Perks & Slow Affinity Progress Strip */}
        {rel && (
          <div className="px-4 py-2 bg-[#120f21] border-b border-[#2b2042] flex flex-wrap items-center gap-2 text-[10px]">
            {rel.secret_potential_unlocked && (
              <span className="inline-flex items-center gap-1 rounded-md bg-[#2b1f44] border border-[#c084fc]/60 px-2 py-0.5 text-[#e9d5ff] font-semibold">
                <Sparkles className="w-3 h-3 text-[#f5b935]" />
                {rel.overall < rel.target_overall
                  ? `Potencial Oculto em Evolução Gradual (${rel.overall} → ${rel.target_overall} OVR)`
                  : `Potencial Oculto Ativo (${rel.overall} OVR acompanhando você)`}
              </span>
            )}
            {rel.in_user_org && (
              <span className="inline-flex items-center gap-1 rounded-md bg-[#0f2b22] border border-[#10b981]/60 px-2 py-0.5 text-[#6ee7b7] font-semibold">
                <Zap className="w-3 h-3 text-[#34d399]" /> Na sua ORG: Energia +{rel.org_energy_bonus}/dia
              </span>
            )}
            {rel.is_dating && rel.dating_since_date ? (
              <span className="inline-flex items-center gap-1 rounded-md bg-rose-950/70 border border-rose-500/50 px-2 py-0.5 text-rose-200 font-semibold">
                <Heart className="w-3 h-3 fill-rose-400 text-rose-400" /> Namorando desde {rel.dating_since_date}
              </span>
            ) : (
              <span className="inline-flex items-center gap-1 rounded-md bg-[#191630] border border-[#362c54] px-2 py-0.5 text-[#b4a7cc] font-num">
                <Heart className="w-3 h-3 text-rose-400" /> Namoro: Afinidade {rel.affinity}/{minConfessAff} • {daysMet}/{minConfessDays} dias
              </span>
            )}
            {memoriesCount > 0 && (
              <span
                title="Memórias marcantes da sua história usadas pela IA para manter continuidade nas conversas"
                className="inline-flex items-center gap-1 rounded-md bg-[#132238] border border-cyan-500/30 px-2 py-0.5 text-cyan-200 font-num"
              >
                <Brain className="w-3 h-3 text-cyan-400" /> {memoriesCount} memórias
              </span>
            )}
          </div>
        )}

        {/* Visible AI Fallback Diagnostic Notice (never silently swallow errors!) */}
        {aiWarning && rel?.gemini?.configured && !settingsOpen && (
          <div className="px-4 py-2 bg-amber-950/50 border-b border-amber-500/40 flex items-center justify-between gap-2 text-[11px] text-amber-200">
            <span className="flex items-center gap-1.5 min-w-0 truncate">
              <AlertTriangle className="w-3.5 h-3.5 text-amber-400 shrink-0" />
              <span className="truncate">Gemini indisponível ({aiWarning}) — modo local usado como reserva.</span>
            </span>
            <button
              type="button"
              onClick={() => setSettingsOpen(true)}
              className="shrink-0 rounded px-2 py-0.5 bg-amber-500/20 border border-amber-400/50 text-amber-200 font-bold text-[10px] hover:bg-amber-500/30 cursor-pointer"
            >
              Verificar IA
            </button>
          </div>
        )}

        {/* Collapsible Gemini API Key Settings */}
        {settingsOpen && (
          <form
            onSubmit={handleSaveGeminiKey}
            className="px-4 py-3 bg-[#0e1624] border-b border-[#263854] space-y-2.5 text-xs"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="font-bold text-cyan-300 flex items-center gap-1.5">
                <KeyRound className="w-3.5 h-3.5" /> Integração Google Gemini AI
              </span>
              <span className="text-[10px] text-[#8ba5bf]">
                {rel?.gemini?.configured
                  ? `Chave ativa (${rel.gemini.key_hint || "via ambiente"})`
                  : "Usando Persona Local Inteligente"}
              </span>
            </div>
            <p className="text-[11px] text-[#9cb5cc]">
              Cole sua chave gratuita do Google AI Studio para conversas 100% livres com memória da carreira. Salva localmente apenas no seu PC (<code>data/gemini_config.json</code>).
            </p>
            <div className="flex flex-wrap gap-2">
              <input
                type="password"
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                placeholder={
                  rel?.gemini?.configured
                    ? "Nova chave (opcional — deixe vazio para manter a atual)"
                    : "Cole sua Gemini API Key (AQ... ou AIza...)"
                }
                className="flex-1 min-w-[200px] rounded-lg border border-[#2d4563] bg-[#0a1018] px-3 py-1.5 text-xs text-white focus:border-cyan-400 focus:outline-none"
              />
              <select
                value={modelInput}
                onChange={(e) => setModelInput(e.target.value)}
                className="rounded-lg border border-[#2d4563] bg-[#0a1018] px-2.5 py-1.5 text-xs text-white"
              >
                {modelOptions.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.label}
                  </option>
                ))}
              </select>
              <button
                type="submit"
                disabled={savingKey || testingAi}
                className="rounded-lg bg-cyan-500 hover:bg-cyan-400 text-[#07131e] font-bold px-3 py-1.5 text-xs uppercase cursor-pointer disabled:opacity-50"
              >
                {savingKey ? "Validando..." : "Salvar"}
              </button>
              <button
                type="button"
                disabled={testingAi || savingKey || (!rel?.gemini?.configured && !apiKeyInput.trim())}
                onClick={() => handleTestGemini()}
                className="rounded-lg border border-cyan-400/50 bg-cyan-500/10 hover:bg-cyan-500/20 text-cyan-200 font-bold px-2.5 py-1.5 text-xs inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
              >
                <RefreshCw className={`w-3 h-3 ${testingAi ? "animate-spin" : ""}`} />
                Testar IA
              </button>
              {rel?.gemini?.source === "file" && (
                <button
                  type="button"
                  disabled={savingKey || testingAi}
                  onClick={handleClearGeminiKey}
                  className="rounded-lg border border-rose-500/50 text-rose-300 px-2.5 py-1.5 text-xs cursor-pointer"
                >
                  Remover
                </button>
              )}
            </div>
            {testResult && (
              <div
                className={`rounded-lg px-3 py-2 text-[11px] flex items-start gap-2 border ${
                  testResult.ok
                    ? "bg-emerald-950/50 border-emerald-500/40 text-emerald-200"
                    : "bg-rose-950/50 border-rose-500/40 text-rose-200"
                }`}
              >
                {testResult.ok ? (
                  <CheckCircle2 className="w-4 h-4 text-emerald-400 shrink-0 mt-0.5" />
                ) : (
                  <AlertTriangle className="w-4 h-4 text-rose-400 shrink-0 mt-0.5" />
                )}
                <div className="min-w-0">
                  {testResult.ok ? (
                    <>
                      <div className="font-bold">
                        Conexão OK • {testResult.model} ({testResult.latency_ms}ms)
                      </div>
                      {testResult.sample_reply && (
                        <div className="text-[10px] opacity-85 mt-0.5 truncate">“{testResult.sample_reply}”</div>
                      )}
                    </>
                  ) : (
                    <div>
                      <span className="font-bold">Erro na conexão:</span> {testResult.error}
                    </div>
                  )}
                </div>
              </div>
            )}
          </form>
        )}

        {/* Messages Feed */}
        <div className="flex-1 overflow-y-auto p-4 space-y-3 min-h-[260px]">
          {loading ? (
            <div className="py-12 text-center text-xs text-[#9cb5cc]">Carregando conversa...</div>
          ) : (rel?.messages || []).length === 0 ? (
            <div className="text-center text-xs text-[#9b8ec2] py-10 px-4">
              Chat conectado! Envie a primeira mensagem abaixo para começar a conversar com{" "}
              <strong className="text-white">{charName}</strong>.
            </div>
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
                      src={avatarSrc}
                      alt={charName}
                      className="w-7 h-7 rounded-full object-cover border border-purple-400/70 shrink-0 bg-[#0b1320]"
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
              {charName} está digitando...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Life & Romance Quick Actions Strip */}
        {rel && (
          <div className="px-4 py-2.5 bg-[#101322] border-t border-[#282342] flex flex-wrap items-center gap-1.5">
            <button
              type="button"
              disabled={actionBusy || hangoutCd > 0}
              onClick={() => handleAction("coffee_date")}
              title={
                hangoutCd > 0
                  ? `Aguarde ${hangoutCd} dia(s) para sair novamente`
                  : "Sair juntos (+3 Afinidade, +8 Moral, +6 Energia • cooldown 3 dias)"
              }
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#c084fc] px-2.5 py-1.5 text-[11px] text-[#e9d5ff] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <Coffee className="w-3.5 h-3.5 text-amber-300" />
              Sair Juntos {hangoutCd > 0 ? `(${hangoutCd}d)` : "(+3)"}
            </button>
            <button
              type="button"
              disabled={actionBusy || hangoutCd > 0}
              onClick={() => handleAction("private_sparring")}
              title={
                hangoutCd > 0
                  ? `Aguarde ${hangoutCd} dia(s)`
                  : `Treino privado com ${legendLabel} (+2 Afinidade, +XP, +4 Química & evolução gradual de Duo)`
              }
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#38bdf8] px-2.5 py-1.5 text-[11px] text-[#dbeafe] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <Swords className="w-3.5 h-3.5 text-sky-400" />
              Treinar {rel.equipped_skin_id === "chun_li" ? "Chun-Li" : rel.main_legend}
            </button>
            <button
              type="button"
              disabled={actionBusy || hangoutCd > 0}
              onClick={() => handleAction("watch_vods")}
              title="Assistir Grand Finals juntos (+2 Afinidade, +6 Moral, +2 Forma • cooldown 3 dias)"
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#34d399] px-2.5 py-1.5 text-[11px] text-[#d1fae5] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              <Film className="w-3.5 h-3.5 text-emerald-400" /> Ver Finals
            </button>
            <button
              type="button"
              disabled={actionBusy || giftCd > 0}
              onClick={() => handleAction("send_gift")}
              title={
                giftCd > 0
                  ? `Aguarde ${giftCd} dia(s) para outro presente`
                  : `Enviar presente especial (USD ${giftCost} • +4 Afinidade, +5 Moral • cooldown 7 dias)`
              }
              className="rounded-lg border border-[#343056] bg-[#1a1830] hover:border-[#f5b935] px-2.5 py-1.5 text-[11px] text-[#fef3c7] inline-flex items-center gap-1 cursor-pointer disabled:opacity-40"
            >
              {giftCd > 0 ? <Clock className="w-3.5 h-3.5 text-amber-300" /> : <Gift className="w-3.5 h-3.5 text-[#f5b935]" />}
              Presente {giftCd > 0 ? `(${giftCd}d)` : `($${giftCost})`}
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
            placeholder={`Envie uma mensagem para ${charName}... (+1 Afinidade/dia)`}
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
