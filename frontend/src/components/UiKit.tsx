import React from "react";
import type { ChampionBadges, RankTierInfo } from "../types";

/**
 * Special Esports Major Champion Icons rendered inline beside player names:
 *  - BCX 1v1 World Champion: Golden Crown Trophy
 *  - BCX 2v2 World Champion: Golden-Violet Twin-Crest World Shield
 *  - Midseason LAN 1v1 Champion: Cyan-Gold Diamond Star
 *  - Midseason LAN 2v2 Champion: Emerald-Gold Twin Diamond Star
 */
export function ChampionBadgesRow({
  badges,
  size = "sm",
}: {
  badges?: ChampionBadges | null;
  size?: "xs" | "sm" | "md";
}) {
  if (!badges) return null;
  const total =
    (badges.bcx_1v1 || 0) +
    (badges.bcx_2v2 || 0) +
    (badges.midseason_1v1 || 0) +
    (badges.midseason_2v2 || 0);
  if (total <= 0) return null;

  const iconCls = size === "xs" ? "w-3.5 h-3.5" : size === "md" ? "w-5 h-5" : "w-4 h-4";
  const txtCls = size === "xs" ? "text-[9px]" : "text-[10px]";

  return (
    <span className="inline-flex items-center gap-1 shrink-0 align-middle">
      {badges.bcx_1v1 > 0 && (
        <span
          title={`Campeão Mundial BCX 1v1 (${badges.bcx_1v1}x)`}
          className="inline-flex items-center gap-0.5 rounded bg-[#3b2c06] border border-[#f5c52b] px-1 py-[1px] shadow-sm"
        >
          <svg viewBox="0 0 24 24" className={iconCls} fill="none">
            <path
              d="M3 18L5 7L9.5 11.5L12 5L14.5 11.5L19 7L21 18H3Z"
              fill="#ffd700"
              stroke="#fff4b8"
              strokeWidth="1.5"
              strokeLinejoin="round"
            />
            <rect x="4" y="19" width="16" height="2.4" rx="1" fill="#e0a518" />
          </svg>
          <span className={`${txtCls} font-num text-[#ffd700] leading-none`}>
            {badges.bcx_1v1 > 1 ? `1v1×${badges.bcx_1v1}` : "BCX"}
          </span>
        </span>
      )}

      {badges.bcx_2v2 > 0 && (
        <span
          title={`Campeão Mundial BCX 2v2 (${badges.bcx_2v2}x)`}
          className="inline-flex items-center gap-0.5 rounded bg-[#331a42] border border-[#f5c52b] px-1 py-[1px] shadow-sm"
        >
          <svg viewBox="0 0 24 24" className={iconCls} fill="none">
            <path
              d="M12 2.5L20 6V12.5C20 17.2 16.5 20.6 12 22C7.5 20.6 4 17.2 4 12.5V6L12 2.5Z"
              fill="#58237a"
              stroke="#ffd700"
              strokeWidth="1.8"
            />
            <path d="M8.5 15L15.5 8M15.5 15L8.5 8" stroke="#ffd700" strokeWidth="2" strokeLinecap="round" />
          </svg>
          <span className={`${txtCls} font-num text-[#ffe484] leading-none`}>
            {badges.bcx_2v2 > 1 ? `2v2×${badges.bcx_2v2}` : "BCX 2v2"}
          </span>
        </span>
      )}

      {badges.midseason_1v1 > 0 && (
        <span
          title={`Campeão Midseason LAN 1v1 (${badges.midseason_1v1}x)`}
          className="inline-flex items-center gap-0.5 rounded bg-[#0f2f47] border border-[#38b6ff] px-1 py-[1px] shadow-sm"
        >
          <svg viewBox="0 0 24 24" className={iconCls} fill="none">
            <path
              d="M12 2L14.8 9.2L22 12L14.8 14.8L12 22L9.2 14.8L2 12L9.2 9.2L12 2Z"
              fill="#38b6ff"
              stroke="#e0f7ff"
              strokeWidth="1.4"
            />
            <circle cx="12" cy="12" r="2.4" fill="#ffd700" />
          </svg>
          <span className={`${txtCls} font-num text-[#7ae4e7] leading-none`}>
            {badges.midseason_1v1 > 1 ? `MS×${badges.midseason_1v1}` : "MS"}
          </span>
        </span>
      )}

      {badges.midseason_2v2 > 0 && (
        <span
          title={`Campeão Midseason LAN 2v2 (${badges.midseason_2v2}x)`}
          className="inline-flex items-center gap-0.5 rounded bg-[#10362a] border border-[#3dd68c] px-1 py-[1px] shadow-sm"
        >
          <svg viewBox="0 0 24 24" className={iconCls} fill="none">
            <path
              d="M8.5 3.5L13.5 12L8.5 20.5L3.5 12L8.5 3.5Z"
              fill="#3dd68c"
              stroke="#d1fae5"
              strokeWidth="1.3"
            />
            <path
              d="M15.5 3.5L20.5 12L15.5 20.5L10.5 12L15.5 3.5Z"
              fill="#ffd700"
              fillOpacity="0.9"
              stroke="#fef3c7"
              strokeWidth="1.3"
            />
          </svg>
          <span className={`${txtCls} font-num text-[#73e6b3] leading-none`}>
            {badges.midseason_2v2 > 1 ? `MS2×${badges.midseason_2v2}` : "MS 2v2"}
          </span>
        </span>
      )}
    </span>
  );
}

/**
 * Renders a player name with authentic Brawlhalla Lv.100 Golden Name ("nomezinho dourado")
 * plus inline BCX & Midseason LAN Champion Icons!
 */
export function PlayerNameTag({
  name,
  isGoldName = false,
  legendLevel,
  championBadges,
  isRetired = false,
  defaultColorClass = "text-white",
  showLv100Pill = true,
  badgeSize = "sm",
  className = "",
}: {
  name: string;
  isGoldName?: boolean;
  legendLevel?: number;
  championBadges?: ChampionBadges | null;
  isRetired?: boolean;
  defaultColorClass?: string;
  showLv100Pill?: boolean;
  badgeSize?: "xs" | "sm" | "md";
  className?: string;
}) {
  const gold = Boolean(isGoldName || (legendLevel !== undefined && legendLevel >= 100));
  return (
    <span className={`inline-flex items-center gap-1.5 flex-wrap ${className}`}>
      <span
        className={gold ? "brawl-gold-name" : isRetired ? "text-[#ffd700]" : defaultColorClass}
        title={gold ? "Lenda Nível 100 — Nome Dourado Oficial do Brawlhalla!" : undefined}
      >
        {name}
      </span>
      {gold && showLv100Pill && (
        <span
          title="Lenda Nível 100 (Maestria Máxima)"
          className="rounded bg-gradient-to-b from-[#ffe26a] to-[#cc8a00] text-[#141105] px-1 py-[1px] text-[9px] font-num font-bold leading-none shadow-sm shrink-0"
        >
          LV.100
        </span>
      )}
      <ChampionBadgesRow badges={championBadges} size={badgeSize} />
    </span>
  );
}

export function LegendAvatar({
  src,
  name,
  size = "md",
  borderColor = "#38b6ff",
}: {
  src?: string;
  name: string;
  size?: "xs" | "sm" | "md" | "lg" | "xl";
  borderColor?: string;
}) {
  const sizes = {
    xs: "w-7 h-7 border",
    sm: "w-9 h-9 border-2",
    md: "w-12 h-12 border-2",
    lg: "w-20 h-20 border-[3px]",
    xl: "w-28 h-28 border-4",
  };
  return (
    <div
      className={`rounded-full overflow-hidden bg-[#0c1622] shrink-0 flex items-center justify-center shadow-md ${sizes[size]}`}
      style={{ borderColor }}
    >
      <img
        src={src || "/assets/legends/default.png"}
        alt={name}
        onError={(e) => {
          (e.currentTarget as HTMLImageElement).src = "/assets/legends/default.png";
        }}
        className="w-full h-full object-cover"
      />
    </div>
  );
}

export function RankBanner({ rankInfo, compact = false }: { rankInfo?: RankTierInfo; compact?: boolean }) {
  if (!rankInfo) return null;
  const chains = rankInfo.chain_count || 0;
  return (
    <div className={`relative inline-flex items-center justify-center ${compact ? "w-24 h-36" : "w-44 h-64"}`}>
      <img
        src={rankInfo.banner_url}
        alt={`${rankInfo.tier_pt} ${rankInfo.sub_roman}`}
        className="max-w-full max-h-full object-contain drop-shadow-[0_6px_12px_rgba(0,0,0,0.65)]"
      />
      {chains > 0 && (
        <div
          className="absolute left-0 right-0 flex justify-center pointer-events-none"
          style={{ bottom: compact ? "24%" : "23%" }}
        >
          {Array.from({ length: chains }).map((_, idx) => {
            const img =
              idx === 0
                ? "/assets/sprites/startchain_2.png"
                : idx === chains - 1
                  ? "/assets/sprites/endchain_2.png"
                  : "/assets/sprites/connectchain_2.png";
            return (
              <img
                key={idx}
                src={img}
                alt=""
                className={compact ? "w-4 h-4 -ml-1.5 first:ml-0" : "w-7 h-7 -ml-3 first:ml-0"}
                style={{ filter: "drop-shadow(1px 2px 2px rgba(0,0,0,0.85))" }}
              />
            );
          })}
        </div>
      )}
    </div>
  );
}

export function LegendPipBars({
  strength,
  dexterity,
  defense,
  speed,
}: {
  strength: number;
  dexterity: number;
  defense: number;
  speed: number;
}) {
  const rows = [
    { label: "STR", val: strength, color: "#e5484d" },
    { label: "DEX", val: dexterity, color: "#f5c52b" },
    { label: "DEF", val: defense, color: "#38b6ff" },
    { label: "SPD", val: speed, color: "#3dd68c" },
  ];
  return (
    <div className="space-y-1">
      {rows.map((r) => (
        <div key={r.label} className="flex items-center gap-2 text-[10px]">
          <span className="w-7 text-slate-400 font-bold">{r.label}</span>
          <div className="flex gap-0.5 flex-1">
            {Array.from({ length: 10 }).map((_, idx) => (
              <div
                key={idx}
                className="h-2 flex-1 rounded-[2px]"
                style={{
                  backgroundColor: idx < r.val ? r.color : "#1e3248",
                }}
              />
            ))}
          </div>
          <span className="w-4 text-right text-slate-200 font-num">{r.val}</span>
        </div>
      ))}
    </div>
  );
}

export function OvrBadge({ ovr, size = "md" }: { ovr: number; size?: "sm" | "md" | "lg" }) {
  const style =
    ovr >= 90
      ? "bg-[#3a2d0b] text-[#ffd700] border-[#e6b422]"
      : ovr >= 80
        ? "bg-[#2b1f42] text-[#d5a8ff] border-[#9661d6]"
        : ovr >= 72
          ? "bg-[#12304a] text-[#6ce1ff] border-[#38b6ff]"
          : ovr >= 64
            ? "bg-[#1a332b] text-[#73e6b3] border-[#38a878]"
            : "bg-[#222f3e] text-[#cbd5e1] border-[#4c6580]";

  const sz =
    size === "lg"
      ? "text-2xl px-3.5 py-1 border-2"
      : size === "sm"
        ? "text-xs px-2 py-0.5 border"
        : "text-sm px-2.5 py-0.5 border-2";

  return (
    <span className={`inline-flex items-center justify-center rounded-md font-num brawl-shadow-sm ${style} ${sz}`}>
      {ovr}
    </span>
  );
}

export function BotDiffBadge({ difficulty }: { difficulty: string }) {
  const map: Record<string, string> = {
    Chosen: "bg-[#3d2d0a] text-[#ffd700] border-[#e6b422]",
    Extreme: "bg-[#321b47] text-[#dfb3ff] border-[#9b62d9]",
    Hard: "bg-[#12324d] text-[#6ce1ff] border-[#38b6ff]",
    Medium: "bg-[#16362b] text-[#6ce6a8] border-[#34a86e]",
    Easy: "bg-[#243242] text-[#cbd5e1] border-[#526a85]",
  };
  return (
    <span
      className={`inline-flex items-center gap-1 rounded px-2 py-0.5 text-[11px] border uppercase tracking-wide ${map[difficulty] || map.Medium}`}
    >
      BOT {difficulty}
    </span>
  );
}

export function StatBar({
  label,
  value,
  max = 100,
  color = "bg-[#38b6ff]",
}: {
  label: string;
  value: number;
  max?: number;
  color?: string;
}) {
  const pct = Math.max(0, Math.min(100, Math.round((value / max) * 100)));
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs">
        <span className="text-[#8fb2cf] uppercase tracking-wide">{label}</span>
        <span className="font-num text-white">{value}</span>
      </div>
      <div className="h-2.5 w-full rounded bg-[#0d1824] border border-[#243b54] overflow-hidden">
        <div className={`h-full transition-all duration-300 ${color}`} style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

export function TierBadge({ tier }: { tier: string }) {
  const labels: Record<string, { text: string; cls: string }> = {
    community: { text: "COMUNIDADE", cls: "bg-[#15354f] text-[#7ae4e7] border-[#38b6ff]" },
    org_cup: { text: "ORG CUP", cls: "bg-[#2a1d47] text-[#d8b4fe] border-[#a855f7]" },
    special: { text: "MODO ESPECIAL", cls: "bg-[#3d250d] text-[#fdba74] border-[#f97316]" },
    open: { text: "COMUNIDADE", cls: "bg-[#203347] text-[#cbe1f5] border-[#3b5a78]" },
    regional: { text: "REGIONAL", cls: "bg-[#13354f] text-[#6ce1ff] border-[#2e85bd]" },
    seasonal: { text: "SEASONAL", cls: "bg-[#2d2147] text-[#d5b3ff] border-[#7b52b8]" },
    lan: { text: "MAJOR LAN", cls: "bg-[#451b23] text-[#ff9aa6] border-[#bd3c4c]" },
    bcx: { text: "BCX WORLD", cls: "bg-[#423209] text-[#ffd700] border-[#e0ac1b]" },
    ranked: { text: "RANKED", cls: "bg-[#14382c] text-[#6ce6a8] border-[#2e9c67]" },
  };
  const info = labels[tier] || labels.community;
  return (
    <span className={`inline-flex items-center rounded px-2 py-0.5 text-[10px] tracking-wider border uppercase ${info.cls}`}>
      {info.text}
    </span>
  );
}

export function Panel({
  title,
  subtitle,
  action,
  children,
  className = "",
}: {
  title?: string;
  subtitle?: string;
  action?: React.ReactNode;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`brawl-panel p-5 ${className}`}>
      {(title || action) && (
        <div className="flex items-start justify-between gap-4 pb-3 mb-4 border-b border-[#253c54]">
          <div>
            {title && <h2 className="text-lg text-[#7ae4e7] uppercase tracking-wide brawl-shadow-sm">{title}</h2>}
            {subtitle && <p className="text-xs text-[#91acc4] mt-0.5">{subtitle}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </div>
  );
}
