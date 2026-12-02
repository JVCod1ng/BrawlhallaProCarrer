"""
Live Brawlchemist Meta Scraper & Dynamic 2v2 Weapon/Legend Meta Engine!
Fetches real pickrate, winrate, and games volume from https://www.brawlchemist.com/weapons
and https://www.brawlchemist.com/legends, stores a local cached snapshot in data/brawlchemist_meta.json,
and drives realistic seasonal Balance Patch meta updates + Pro Legend pick shifts!
"""

from __future__ import annotations

from datetime import datetime
import json
from pathlib import Path
import random
import re
from typing import Optional

import httpx

from app.config import DATA_DIR, resolve_data_read_path
from app.data.legends import ALL_WEAPONS, LEGENDS, get_legend_info, normalize_legend

BRAWLCHEMIST_CACHE_PATH = DATA_DIR / "brawlchemist_meta.json"
BRAWLCHEMIST_WEAPONS_URL = "https://www.brawlchemist.com/weapons"

# Canonical weapon name mapping from Brawlchemist keys/labels
_WEAPON_NORM: dict[str, str] = {
    "sword": "Sword",
    "blasters": "Blasters",
    "spear": "Spear",
    "katar": "Katars",
    "katars": "Katars",
    "hammer": "Hammer",
    "bow": "Bow",
    "cannon": "Cannon",
    "scythe": "Scythe",
    "axe": "Axe",
    "orb": "Orb",
    "rocket-lance": "Rocket Lance",
    "rocket lance": "Rocket Lance",
    "lance": "Rocket Lance",
    "battle-boots": "Battle Boots",
    "battle boots": "Battle Boots",
    "boots": "Battle Boots",
    "chakram": "Chakram",
    "greatsword": "Greatsword",
    "gauntlets": "Gauntlets",
    "gauntlet": "Gauntlets",
}

# Baseline 2v2 structural tier anchor (user's 2v2 tierlist) blended with live Brawlchemist win/pick metrics!
BASE_2V2_WEAPON_TIER: dict[str, str] = {
    "Blasters": "S",
    "Sword": "S",
    "Chakram": "S",
    "Spear": "S",
    "Battle Boots": "S",
    "Gauntlets": "A",
    "Hammer": "A",
    "Bow": "A",
    "Axe": "A",
    "Orb": "B",
    "Katars": "B",
    "Rocket Lance": "C",
    "Cannon": "C",
    "Greatsword": "D",
    "Scythe": "D",
}

_TIER_TO_ANCHOR_SCORE = {"S": 94.0, "A": 83.0, "B": 71.0, "C": 57.0, "D": 43.0}


def _parse_pct(raw: str) -> float:
    try:
        return round(float(raw.replace("%", "").replace(",", ".").strip()), 2)
    except Exception:
        return 0.0


def _parse_int(raw: str) -> int:
    try:
        return int(re.sub(r"[^0-9]", "", raw) or "0")
    except Exception:
        return 0


def _fix_mojibake(text: str) -> str:
    try:
        return text.encode("latin-1").decode("utf-8")
    except Exception:
        return text


def fetch_brawlchemist_live(timeout: float = 15.0) -> Optional[dict]:
    """Scrapes live high-ELO weapon & legend pickrate/winrate statistics from brawlchemist.com."""
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/126.0.0.0 Safari/537.36"
    }
    try:
        r = httpx.get(BRAWLCHEMIST_WEAPONS_URL, headers=headers, timeout=timeout, follow_redirects=True)
        if r.status_code != 200 or len(r.text) < 5000:
            return None
    except Exception:
        return None

    chunks = re.findall(r'self\.__next_f\.push\(\[1,"(.*?)"\]\)', r.text, re.S)
    unescaped = "\n".join(c.encode("utf-8").decode("unicode_escape", errors="ignore") for c in chunks)
    rows = re.findall(
        r'\{"key":"([a-z0-9_-]+)","art":"[^"]+","name":"([^"]+)","band":"[^"]+","pick":"([^"]+)","win":"([^"]+)","games":"([^"]+)"',
        unescaped,
    )
    if not rows:
        return None

    weapons: dict[str, dict] = {}
    legends: dict[str, dict] = {}

    for key, raw_name, pick_s, win_s, games_s in rows:
        clean_name = _fix_mojibake(raw_name).strip()
        k_low = key.lower().strip()
        n_low = clean_name.lower().strip()
        pick_v = _parse_pct(pick_s)
        win_v = _parse_pct(win_s)
        games_v = _parse_int(games_s)

        if k_low in _WEAPON_NORM or n_low in _WEAPON_NORM:
            wname = _WEAPON_NORM.get(k_low) or _WEAPON_NORM.get(n_low)
            if wname and (wname not in weapons or games_v > weapons[wname]["games"]):
                weapons[wname] = {
                    "weapon": wname,
                    "pick_pct": pick_v,
                    "win_pct": win_v,
                    "games": games_v,
                }
        elif k_low.isdigit():
            lname = normalize_legend(clean_name, fallback="")
            if lname and (lname not in legends or games_v > legends[lname]["games"]):
                legends[lname] = {
                    "legend": lname,
                    "pick_pct": pick_v,
                    "win_pct": win_v,
                    "games": games_v,
                }

    # If Gauntlets wasn't matched via key (e.g. different key/label), compute from Gauntlets legends!
    if "Gauntlets" not in weapons and legends:
        g_legs = [
            v for lname, v in legends.items()
            if "Gauntlets" in (get_legend_info(lname).weapon1, get_legend_info(lname).weapon2)
        ]
        if g_legs:
            tot_g = sum(x["games"] for x in g_legs)
            avg_w = round(sum(x["win_pct"] * x["games"] for x in g_legs) / max(1, tot_g), 2)
            tot_p = round(sum(x["pick_pct"] for x in g_legs) * 0.5, 2)
            weapons["Gauntlets"] = {
                "weapon": "Gauntlets",
                "pick_pct": tot_p,
                "win_pct": avg_w,
                "games": tot_g,
            }

    # Ensure all 15 weapons are present
    for w in ALL_WEAPONS:
        weapons.setdefault(w, {"weapon": w, "pick_pct": 5.5, "win_pct": 59.5, "games": 25000})

    # Rank legends by composite Brawlchemist meta power (win% + log pick%)
    sorted_legends = sorted(
        legends.values(),
        key=lambda x: (x["win_pct"] * 1.4 + min(6.0, x["pick_pct"] * 1.6)),
        reverse=True,
    )

    payload = {
        "source": "brawlchemist.com",
        "fetched_at": datetime.now().isoformat(timespec="seconds"),
        "weapons": weapons,
        "legends": legends,
        "top_meta_legends": [x["legend"] for x in sorted_legends[:24]],
    }
    BRAWLCHEMIST_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    BRAWLCHEMIST_CACHE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def load_brawlchemist_cache() -> dict:
    path = resolve_data_read_path("brawlchemist_meta.json")
    if path.exists():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            if data.get("weapons"):
                return data
        except Exception:
            pass
    # Fallback default snapshot if offline
    return {
        "source": "brawlchemist.com (cached)",
        "fetched_at": "2026-01-01T00:00:00",
        "weapons": {w: {"weapon": w, "pick_pct": 6.0, "win_pct": 60.0, "games": 40000} for w in ALL_WEAPONS},
        "legends": {},
        "top_meta_legends": ["Sidra", "Teros", "Ada", "Ember", "Priya", "Val", "Bödvar", "Caspian", "Cassidy", "Tezca", "Onyx", "Petra"],
    }


def compute_dynamic_2v2_weapon_tiers(
    cache: Optional[dict] = None,
    rng: Optional[random.Random] = None,
    apply_seasonal_jitter: bool = False,
) -> tuple[dict[str, str], list[str]]:
    """
    Computes an updated 2v2 Weapon Tier Map (S..D) combining:
      1) Structural 2v2 team-combo strength (user's tierlist baseline)
      2) Live Brawlchemist winrate & pickrate performance
      3) Optional subtle seasonal balance-patch jitter (+/- 5 pts) so meta evolves organically!
    Returns (weapon_tier_map, changelog_notes).
    """
    data = cache or load_brawlchemist_cache()
    w_stats = data.get("weapons") or {}
    rng = rng or random.Random()

    win_vals = [float(v.get("win_pct", 60.0)) for v in w_stats.values() if v.get("win_pct")]
    avg_win = sum(win_vals) / max(1, len(win_vals)) if win_vals else 60.0

    scored: list[tuple[str, float]] = []
    for w in ALL_WEAPONS:
        base_t = BASE_2V2_WEAPON_TIER.get(w, "B")
        anchor = _TIER_TO_ANCHOR_SCORE[base_t]
        st = w_stats.get(w) or {}
        win_delta = (float(st.get("win_pct", avg_win)) - avg_win) * 4.2  # ~ -7 to +7 pts from real winrate!
        pick_bonus = min(3.5, (float(st.get("pick_pct", 5.0)) - 5.5) * 0.45)
        jitter = rng.uniform(-5.5, 5.5) if apply_seasonal_jitter else 0.0
        scored.append((w, anchor + win_delta + pick_bonus + jitter))

    scored.sort(key=lambda x: x[1], reverse=True)
    # Assign balanced tiers matching 5 S, 4 A, 2 B, 2 C, 2 D (exact 15-weapon pyramid!)
    tier_slots = ["S"] * 5 + ["A"] * 4 + ["B"] * 2 + ["C"] * 2 + ["D"] * 2
    new_tiers: dict[str, str] = {}
    changes: list[str] = []
    order_rank = {"S": 5, "A": 4, "B": 3, "C": 2, "D": 1}

    for idx, (w, _) in enumerate(scored):
        nt = tier_slots[idx] if idx < len(tier_slots) else "D"
        new_tiers[w] = nt
        old_t = BASE_2V2_WEAPON_TIER.get(w, "B")
        if nt != old_t:
            arrow = "↑" if order_rank[nt] > order_rank[old_t] else "↓"
            changes.append(f"{w} {old_t}→{nt} ({arrow})")

    return new_tiers, changes


def get_top_brawlchemist_legends_for_2v2(weapon_tiers: Optional[dict[str, str]] = None, limit: int = 18) -> list[str]:
    """Returns top meta Legends combining live Brawlchemist win/pick data with current 2v2 weapon tiers."""
    data = load_brawlchemist_cache()
    wt = weapon_tiers or BASE_2V2_WEAPON_TIER
    t_pts = {"S": 16, "A": 11, "B": 6, "C": 1, "D": -4}
    leg_stats = data.get("legends") or {}

    ranked: list[tuple[str, float]] = []
    for leg in LEGENDS:
        st = leg_stats.get(leg.name) or {}
        w_score = t_pts.get(wt.get(leg.weapon1, "B"), 5) + t_pts.get(wt.get(leg.weapon2, "B"), 5)
        bc_win = float(st.get("win_pct", 59.5))
        bc_pick = float(st.get("pick_pct", 1.2))
        total = w_score + (bc_win - 58.0) * 3.5 + min(8.0, bc_pick * 2.4)
        ranked.append((leg.name, total))

    ranked.sort(key=lambda x: x[1], reverse=True)
    return [name for name, _ in ranked[:limit]]
