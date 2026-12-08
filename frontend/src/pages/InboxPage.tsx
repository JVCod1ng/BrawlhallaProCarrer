import React, { useEffect, useState } from "react";
import { AlertTriangle, Check, GitBranch, Inbox as InboxIcon, MailOpen, Trophy, X } from "lucide-react";
import { api } from "../api/client";
import { Panel, TierBadge } from "../components/UiKit";
import type { InboxMessage } from "../types";

export function InboxPage({
  careerId,
  onReloadDashboard,
  onOpenMatchday,
  onNavigate,
  onNotify,
}: {
  careerId: number;
  onReloadDashboard: () => Promise<void>;
  onOpenMatchday?: (seriesId: number) => void;
  onNavigate?: (tab: string) => void;
  onNotify: (msg: string, kind?: "ok" | "err") => void;
}) {
  const [messages, setMessages] = useState<InboxMessage[]>([]);
  const [busyId, setBusyId] = useState<number | null>(null);

  async function load() {
    try {
      const data = await api.getInbox(careerId);
      setMessages(data);
    } catch (err: any) {
      onNotify(err.message, "err");
    }
  }

  useEffect(() => {
    load();
  }, [careerId]);

  async function handleAction(msg: InboxMessage, action: "read" | "accept" | "decline") {
    setBusyId(msg.id);
    try {
      const res = await api.respondInbox(careerId, msg.id, action);
      if (msg.category === "tournament_invite") {
        if (action === "accept") {
          onNotify(`Inscrição confirmada em ${msg.payload?.name || "Campeonato"} (${(res.mode || "").toUpperCase()})! Chave gerada em Camps.`);
        } else if (action === "decline") {
          onNotify(`Convite recusado — ${msg.payload?.name || "Campeonato"} (${(res.mode || "").toUpperCase()}) foi simulado sem você.`);
        }
      } else if (msg.category === "org_contract_expiring") {
        if (action === "accept") {
          onNotify((res as any).reason || `Contrato de ${msg.payload?.player_name || "jogador"} renovado com sucesso!`);
        } else if (action === "decline") {
          onNotify(`Aviso de renovação de ${msg.payload?.player_name || "jogador"} dispensado.`);
        }
      } else if (msg.category === "friend_2v2_invite") {
        if (action === "accept") {
          onNotify(`Convite 2v2 de ${msg.payload?.friend_name || "amigo"} aceito! Abrindo lobby...`);
          if ((res as any).series_id && onOpenMatchday) {
            await load();
            await onReloadDashboard();
            onOpenMatchday((res as any).series_id);
            return;
          }
        } else if (action === "decline") {
          onNotify(`Convite 2v2 de ${msg.payload?.friend_name || "amigo"} recusado.`);
        }
      } else if (msg.category === "fan_friend_request") {
        if (action === "accept") {
          const regenTag = (res as any).found_regen ? " ✨ VOCÊ ENCONTROU UM REGEN!" : "";
          onNotify(((res as any).message || `Pedido de amizade de ${msg.payload?.player_name || "fã"} aceito!`) + regenTag);
        } else if (action === "decline") {
          onNotify(`Pedido de amizade de ${msg.payload?.player_name || "fã"} recusado.`);
        }
      } else if (msg.category === "org_player_application") {
        if (action === "accept") {
          onNotify((res as any).message || `${msg.payload?.player_name || "Pro player"} contratado para sua ORG!`);
        } else if (action === "decline") {
          onNotify(`Candidatura de ${msg.payload?.player_name || "jogador"} recusada.`);
        }
      } else if (msg.category === "super_org_buyout") {
        if (action === "accept") {
          onNotify((res as any).message || `Venda concluída! Multa milionária creditada no caixa da ORG.`);
        } else if (action === "decline") {
          onNotify((res as any).message || `Proposta da Super-ORG recusada (+3 Prestígio)!`);
        }
      } else {
        if (action === "accept") onNotify("Proposta aceita!");
        if (action === "decline") onNotify("Proposta recusada.");
      }
      await load();
      await onReloadDashboard();
    } catch (err: any) {
      onNotify(err.message, "err");
    } finally {
      setBusyId(null);
    }
  }

  const pendingCampInvites = messages.filter(
    (m) => m.category === "tournament_invite" && (m.status === "unread" || m.status === "read")
  );

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl text-[#ffd700] uppercase brawl-shadow-sm flex items-center gap-2">
            <InboxIcon className="w-6 h-6 text-[#7ae4e7]" /> E-mails, Convites de Camp &amp; Propostas
          </h1>
          <p className="text-xs text-[#9cb5cc]">
            Convites oficiais de campeonatos (Aceite ou Recuse), contratos de organizações e patrocínios.
          </p>
        </div>

        {onNavigate && (
          <button
            onClick={() => onNavigate("tournaments")}
            className="brawl-btn-slate px-3.5 py-2 text-xs uppercase inline-flex items-center gap-1.5 cursor-pointer"
          >
            <GitBranch className="w-4 h-4 text-[#7ae4e7]" /> Ver Camps
          </button>
        )}
      </div>

      {pendingCampInvites.length > 0 && (
        <div className="rounded-xl border-2 border-[#e0a518] bg-[#2c230f] p-4 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <AlertTriangle className="w-6 h-6 text-[#ffd700] shrink-0" />
            <div>
              <div className="text-sm text-[#ffd700] uppercase">
                {pendingCampInvites.length} Convite(s) de Campeonato Aguardando Resposta!
              </div>
              <div className="text-xs text-[#ecd99c]">
                Jogar campeonatos é opcional, mas você precisa <strong>Aceitar</strong> ou <strong>Recusar</strong> cada convite abaixo antes de avançar o dia.
              </div>
            </div>
          </div>
        </div>
      )}

      <Panel>
        {messages.length === 0 ? (
          <p className="text-sm text-[#8ba5bf] text-center py-8">Sua caixa de entrada está vazia.</p>
        ) : (
          <div className="space-y-3">
            {messages.map((m) => {
              const isCampInvite = m.category === "tournament_invite";
              const isContractExpiring = m.category === "org_contract_expiring";
              const isFriend2v2 = m.category === "friend_2v2_invite";
              const isFanFriend = m.category === "fan_friend_request";
              const isOrgApp = m.category === "org_player_application";
              const isSuperBuyout = m.category === "super_org_buyout";
              const isOffer =
                m.category === "org_offer" ||
                m.category === "sponsor_offer" ||
                isCampInvite ||
                isContractExpiring ||
                isFriend2v2 ||
                isFanFriend ||
                isOrgApp ||
                isSuperBuyout;
              const pending = m.status === "unread" || m.status === "read";
              const p = m.payload || {};

              const categoryLabel: Record<string, string> = {
                org_offer: "Proposta ORG",
                sponsor_offer: "Patrocínio",
                org_contract_expiring: "Renovação ORG",
                org_report: "Relatório ORG",
                ranked_reset: "Reset Ranked",
                friend_2v2_invite: "Convite Amigo 2v2",
                fan_friend_request: "Fã da Ranked (Amizade)",
                org_player_application: "Candidatura ORG (50% OFF)",
                super_org_buyout: "💰 Proposta Super-ORG",
                secret_bond: "Vínculo Especial ✨",
              };

              return (
                <div
                  key={m.id}
                  className={`rounded-xl border-2 p-4 transition ${
                    (isCampInvite || isContractExpiring || isSuperBuyout) && pending
                      ? "border-[#ffd700] bg-gradient-to-r from-[#242010] to-[#132436]"
                      : m.status === "unread"
                        ? "border-[#38b6ff] bg-[#132b40]"
                        : "border-[#253c54] bg-[#0f1c29]"
                  }`}
                >
                  <div className="flex flex-wrap items-start justify-between gap-3">
                    <div className="flex items-start gap-3 min-w-0 flex-1">
                      {isCampInvite && p.banner_image && (
                        <img
                          src={p.banner_image}
                          alt={p.name || ""}
                          className="w-20 h-14 rounded-lg object-cover border border-[#3a5c78] shrink-0 hidden sm:block"
                        />
                      )}
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-2">
                          {isCampInvite ? (
                            <>
                              <span className="rounded bg-[#ffd700] text-[#0c1622] px-2 py-0.5 text-[10px] uppercase font-bold inline-flex items-center gap-1">
                                <Trophy className="w-3 h-3" /> Convite Camp {(p.mode || "").toUpperCase()}
                              </span>
                              {p.tier && <TierBadge tier={p.tier} />}
                              {pending && (
                                <span className="rounded bg-[#5c1c24] border border-[#e5484d] px-2 py-0.5 text-[10px] text-[#ffd4d6] uppercase">
                                  Obrigatório Responder
                                </span>
                              )}
                            </>
                          ) : (
                            <span
                              className={`rounded px-2 py-0.5 text-[10px] uppercase ${
                                isContractExpiring
                                  ? "bg-[#3b2c06] border border-[#f5c52b] text-[#f8ce46] font-bold"
                                  : "bg-[#1e344a] text-[#7ae4e7]"
                              }`}
                            >
                              {categoryLabel[m.category] || m.category.replace(/_/g, " ")}
                            </span>
                          )}
                          <span className="text-[11px] text-[#7c97b0] font-num">
                            {p.date_label || m.event_date || `Temporada ${m.season} • Semana ${m.week}`}
                          </span>
                        </div>
                        <h3 className="text-base text-white mt-1.5">{m.title}</h3>
                      </div>
                    </div>

                    <span
                      className={`rounded px-2 py-0.5 text-[10px] uppercase shrink-0 ${
                        m.status === "accepted"
                          ? "bg-[#153a2a] text-[#73e6b3]"
                          : m.status === "declined"
                            ? "bg-[#3d171f] text-[#ff9aa6]"
                            : "bg-[#1e3145] text-[#b4c8db]"
                      }`}
                    >
                      {m.status === "accepted"
                        ? "Aceito"
                        : m.status === "declined"
                          ? "Recusado"
                          : m.status === "expired"
                            ? "Expirado"
                            : m.status === "unread"
                              ? "Novo"
                              : "Lido"}
                    </span>
                  </div>

                  <p className="text-xs text-[#c7d9ea] mt-2 leading-relaxed">{m.body}</p>

                  {isCampInvite && p.prize_pool && (
                    <div className="mt-2.5 flex flex-wrap gap-2 text-[11px] font-num">
                      <span className="rounded bg-[#101e2b] border border-[#2a4661] px-2.5 py-1 text-[#7ae4e7]">
                        Região: {p.region}
                      </span>
                      <span className="rounded bg-[#101e2b] border border-[#2a4661] px-2.5 py-1 text-[#ffd700]">
                        Premiação: USD {Number(p.prize_pool).toLocaleString()}
                      </span>
                      <span className="rounded bg-[#101e2b] border border-[#2a4661] px-2.5 py-1 text-white">
                        Circuit Points: {p.points_pool} pts
                      </span>
                    </div>
                  )}

                  {isContractExpiring && p.player_name && (
                    <div className="mt-2.5 flex flex-wrap gap-2 text-[11px] font-num">
                      <span className="rounded bg-[#3b2c06] border border-[#f5c52b] px-2.5 py-1 text-[#f8ce46]">
                        Expira em {p.weeks_remaining} sem
                      </span>
                      <span className="rounded bg-[#101e2b] border border-[#2a4661] px-2.5 py-1 text-[#ff9aa6]">
                        Salário: USD {Number(p.suggested_salary || 0).toLocaleString()}/sem
                      </span>
                      <span className="rounded bg-[#101e2b] border border-[#2a4661] px-2.5 py-1 text-[#ffd700]">
                        Luvas: USD {Number(p.renewal_bonus || 0).toLocaleString()}
                      </span>
                      <span className="rounded bg-[#101e2b] border border-[#2a4661] px-2.5 py-1 text-[#3dd68c]">
                        Extensão: +{p.weeks_total || 16} sem
                      </span>
                    </div>
                  )}

                  {pending && (
                    <div className="flex flex-wrap gap-2 mt-3 pt-3 border-t border-[#233a50]">
                      {isOffer ? (
                        <>
                          <button
                            disabled={busyId === m.id}
                            onClick={() => handleAction(m, "accept")}
                            className="brawl-btn-gold inline-flex items-center gap-1.5 px-4 py-1.5 text-xs uppercase cursor-pointer disabled:opacity-50"
                          >
                            <Check className="w-3.5 h-3.5" />
                            {isCampInvite
                              ? "Aceitar Inscrição"
                              : isContractExpiring
                                ? `Renovar (+${p.weeks_total || 16} sem)`
                                : isFriend2v2
                                  ? "Jogar Ranked 2v2"
                                  : isFanFriend
                                    ? "Aceitar Amizade (+60 Fãs)"
                                    : isOrgApp
                                      ? `Contratar (USD ${Number(p.discounted_signing_bonus || 0).toLocaleString()} • 50% OFF)`
                                      : isSuperBuyout
                                        ? `Vender Craque (+USD ${Number(p.buyout_usd || 0).toLocaleString()})`
                                        : "Aceitar"}
                          </button>
                          <button
                            disabled={busyId === m.id}
                            onClick={() => handleAction(m, "decline")}
                            className="brawl-btn-red inline-flex items-center gap-1.5 px-4 py-1.5 text-xs uppercase cursor-pointer disabled:opacity-50"
                          >
                            <X className="w-3.5 h-3.5" />
                            {isCampInvite
                              ? "Recusar Camp"
                              : isContractExpiring
                                ? "Dispensar Aviso"
                                : isSuperBuyout
                                  ? "Segurar Craque (+3 Prestígio)"
                                  : "Recusar"}
                          </button>
                        </>
                      ) : (
                        m.status === "unread" && (
                          <button
                            disabled={busyId === m.id}
                            onClick={() => handleAction(m, "read")}
                            className="brawl-btn-slate inline-flex items-center gap-1.5 px-3 py-1.5 text-xs cursor-pointer disabled:opacity-50"
                          >
                            <MailOpen className="w-3.5 h-3.5" /> Marcar como lida
                          </button>
                        )
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        )}
      </Panel>
    </div>
  );
}
