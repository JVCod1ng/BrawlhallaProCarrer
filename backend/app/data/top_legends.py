"""
Validated Top-5 Legend Mastery pool helpers (`players.top_legends_json`) for ALL players (44k+ NPCs & User).
Uses the exact same XP curve as `meta_2v2.xp_required_for_level` (`round(140 * (lvl - 1)^1.62)`).
"""

from __future__ import annotations

import json
from typing import Optional

from app.data.legends import LEGENDS, get_legend_info, legend_portrait_url, normalize_legend

_ALL_LEGENDS_LIST = [leg.name for leg in LEGENDS]
_BY_WEAPON: dict[str, list[str]] = {}
for _leg in LEGENDS:
    _BY_WEAPON.setdefault(_leg.weapon1, []).append(_leg.name)
    _BY_WEAPON.setdefault(_leg.weapon2, []).append(_leg.name)


def xp_for_legend_level(level: int) -> int:
    lvl = max(1, min(100, int(level or 1)))
    if lvl <= 1:
        return 0
    return int(round(140.0 * ((lvl - 1) ** 1.62)))


def level_from_legend_xp(xp: int) -> int:
    val = max(0, int(xp or 0))
    if val < 140:
        return 1
    est = min(100, 1 + int((val / 140.0) ** (1.0 / 1.62)))
    while est < 100 and val >= int(round(140.0 * (est ** 1.62))):
        est += 1
    while est > 1 and val < int(round(140.0 * ((est - 1) ** 1.62))):
        est -= 1
    return est


def build_fallback_top5(
    main_legend: str,
    main_level: int,
    secondary_legend: Optional[str] = None,
    secondary_level: Optional[int] = None,
    overall: int = 70,
    seed_val: int = 1,
    main_xp: Optional[int] = None,
) -> list[dict]:
    """Builds a weapon-coherent, deterministic Top 5 Legend Mastery list for any NPC without real API data."""
    ml = normalize_legend(main_legend, fallback="Bödvar")
    ml_lv = max(1, min(100, int(main_level or 15)))
    ml_xp = max(int(main_xp or 0), xp_for_legend_level(ml_lv))
    ml_info = get_legend_info(ml)

    pool: list[dict] = [{"legend": ml, "level": ml_lv, "xp": ml_xp}]
    used = {ml}

    if secondary_legend:
        sl = normalize_legend(secondary_legend, fallback="")
        if sl and sl not in used:
            sl_lv = max(1, min(ml_lv, int(secondary_level or max(4, round(ml_lv * 0.68)))))
            sl_xp = xp_for_legend_level(sl_lv) + ((abs(seed_val * 19) % 85) if sl_lv < 100 else 0)
            pool.append({"legend": sl, "level": sl_lv, "xp": sl_xp})
            used.add(sl)

    # Candidate legends sharing at least one weapon with the player's main legend
    weapon_peers: list[str] = []
    for w in (ml_info.weapon1, ml_info.weapon2):
        for cand in _BY_WEAPON.get(w, []):
            if cand not in used and cand not in weapon_peers:
                weapon_peers.append(cand)

    idx_seed = abs(int(seed_val or 1))
    ratios = [0.64, 0.50, 0.38, 0.28]
    r_idx = 0
    while len(pool) < 5:
        if weapon_peers:
            pick_idx = (idx_seed + len(pool) * 7) % len(weapon_peers)
            cand = weapon_peers.pop(pick_idx)
        else:
            cand = _ALL_LEGENDS_LIST[(idx_seed + len(pool) * 11) % len(_ALL_LEGENDS_LIST)]
            if cand in used:
                cand = next((x for x in _ALL_LEGENDS_LIST if x not in used), None)
                if not cand:
                    break
        used.add(cand)
        ratio = ratios[min(r_idx, len(ratios) - 1)]
        r_idx += 1
        jitter = ((idx_seed + r_idx * 13) % 7) - 3
        c_lv = max(3, min(max(3, ml_lv - 1 if ml_lv > 4 else ml_lv), int(round(ml_lv * ratio)) + jitter))
        if overall >= 88:
            c_lv = max(c_lv, 18 - r_idx * 2)
        c_xp = xp_for_legend_level(c_lv) + ((abs((idx_seed + r_idx) * 29) % 90) if c_lv < 100 else 0)
        pool.append({"legend": cand, "level": c_lv, "xp": c_xp})

    pool.sort(key=lambda x: (int(x["xp"]), int(x["level"])), reverse=True)
    return pool[:5]


def normalize_top_legends_pool(
    raw_pool: object,
    main_legend: str,
    main_level: int,
    main_xp: int,
    secondary_legend: Optional[str] = None,
    secondary_level: Optional[int] = None,
    overall: int = 70,
    seed_val: int = 1,
) -> list[dict]:
    """
    Validates & normalizes a player's Top-5 pool (keeps up to 6 entries if active `main_legend`
    is currently outside the historical Top 5 so live XP tracking on the active main never loses Top 5!).
    """
    ml = normalize_legend(main_legend, fallback="Bödvar")
    ml_lv = max(1, min(100, int(main_level or 1)))
    ml_xp = max(int(main_xp or 0), xp_for_legend_level(ml_lv))

    parsed: list[dict] = []
    if isinstance(raw_pool, str) and raw_pool.strip():
        try:
            raw_pool = json.loads(raw_pool)
        except Exception:
            raw_pool = []
    if isinstance(raw_pool, list):
        seen: set[str] = set()
        for item in raw_pool:
            if not isinstance(item, dict):
                continue
            lname = normalize_legend(str(item.get("legend") or ""), fallback="")
            if not lname or lname in seen:
                continue
            seen.add(lname)
            lv = max(1, min(100, int(item.get("level") or 1)))
            xp = max(int(item.get("xp") or 0), xp_for_legend_level(lv))
            lv = max(lv, level_from_legend_xp(xp))
            parsed.append({"legend": lname, "level": lv, "xp": xp})

    if len(parsed) < 5:
        fallback = build_fallback_top5(
            ml, ml_lv, secondary_legend=secondary_legend,
            secondary_level=secondary_level, overall=overall, seed_val=seed_val, main_xp=ml_xp,
        )
        seen_names = {x["legend"] for x in parsed}
        for fb in fallback:
            if fb["legend"] not in seen_names:
                parsed.append(fb)
                seen_names.add(fb["legend"])

    # Ensure active main_legend is synchronized with players.main_legend_xp / main_legend_level
    found_main = False
    for entry in parsed:
        if entry["legend"] == ml:
            entry["xp"] = max(int(entry["xp"]), ml_xp)
            entry["level"] = max(int(entry["level"]), ml_lv, level_from_legend_xp(entry["xp"]))
            found_main = True
            break
    if not found_main:
        parsed.append({"legend": ml, "level": ml_lv, "xp": ml_xp})

    parsed.sort(key=lambda x: (int(x["xp"]), int(x["level"])), reverse=True)
    top5 = parsed[:5]
    if all(x["legend"] != ml for x in top5):
        main_entry = next((x for x in parsed if x["legend"] == ml), {"legend": ml, "level": ml_lv, "xp": ml_xp})
        return top5 + [main_entry]
    return top5


def add_xp_to_top_legends(
    top_legends_json: Optional[str],
    legend_name: str,
    delta_xp: int,
    fallback_level: int = 15,
    fallback_xp: int = 0,
    secondary_legend: Optional[str] = None,
    secondary_level: Optional[int] = None,
    overall: int = 70,
    seed_val: int = 1,
) -> tuple[str, int, int]:
    """
    Adds `delta_xp` to `legend_name` inside `top_legends_json`, recalculates level (1..100),
    keeps the pool sorted, and returns `(updated_json, new_level, new_xp)`.
    """
    ml = normalize_legend(legend_name, fallback="Bödvar")
    pool = normalize_top_legends_pool(
        top_legends_json, ml, fallback_level, fallback_xp,
        secondary_legend=secondary_legend, secondary_level=secondary_level,
        overall=overall, seed_val=seed_val,
    )
    new_lv = max(1, min(100, int(fallback_level or 1)))
    new_xp = max(int(fallback_xp or 0), xp_for_legend_level(new_lv))
    for entry in pool:
        if entry["legend"] == ml:
            base_xp = max(int(entry["xp"]), new_xp)
            updated_xp = base_xp + max(0, int(delta_xp))
            updated_lv = max(int(entry["level"]), level_from_legend_xp(updated_xp))
            entry["xp"] = updated_xp
            entry["level"] = min(100, updated_lv)
            new_xp = updated_xp
            new_lv = entry["level"]
            break

    pool.sort(key=lambda x: (int(x["xp"]), int(x["level"])), reverse=True)
    top5 = pool[:5]
    if all(x["legend"] != ml for x in top5):
        main_entry = next((x for x in pool if x["legend"] == ml), {"legend": ml, "level": new_lv, "xp": new_xp})
        final_pool = top5 + [main_entry]
    else:
        final_pool = top5
    return json.dumps(final_pool, ensure_ascii=False, separators=(",", ":")), new_lv, new_xp


def switch_npc_main_in_top_legends(
    top_legends_json: Optional[str],
    old_main: str,
    old_level: int,
    old_xp: int,
    new_main: str,
    overall: int = 75,
    seed_val: int = 1,
) -> tuple[str, int, int]:
    """
    Preserves `old_main`'s exact level/XP in `top_legends_json` and switches to `new_main`:
      - If `new_main` is already in the player's Top 5 pool, loads its REAL stored level & XP!
      - Otherwise initializes a realistic starting mastery level (10..28, NEVER Lv.100!) so the pro
        organically levels up their new seasonal meta pick over the semester!
    Returns `(updated_json, new_main_level, new_main_xp)`.
    """
    om = normalize_legend(old_main, fallback="Bödvar")
    nm = normalize_legend(new_main, fallback=om)
    pool = normalize_top_legends_pool(
        top_legends_json, om, old_level, old_xp, overall=overall, seed_val=seed_val,
    )

    existing_new = next((x for x in pool if x["legend"] == nm), None)
    if existing_new is not None:
        nm_lv = max(1, min(100, int(existing_new["level"])))
        nm_xp = max(int(existing_new["xp"]), xp_for_legend_level(nm_lv))
    else:
        # Brand-new meta pick: realistic pro pickup level (10..28), never jumping straight to Lv.100!
        base_pick = 10 + max(0, min(14, (int(overall) - 68) // 2)) + (abs(seed_val * 13) % 5)
        nm_lv = max(8, min(28, base_pick))
        nm_xp = xp_for_legend_level(nm_lv) + (abs(seed_val * 23) % 90)
        pool.append({"legend": nm, "level": nm_lv, "xp": nm_xp})

    pool.sort(key=lambda x: (int(x["xp"]), int(x["level"])), reverse=True)
    top5 = pool[:5]
    if all(x["legend"] != nm for x in top5):
        nm_entry = next((x for x in pool if x["legend"] == nm), {"legend": nm, "level": nm_lv, "xp": nm_xp})
        final_pool = top5 + [nm_entry]
    else:
        final_pool = top5
    return json.dumps(final_pool, ensure_ascii=False, separators=(",", ":")), nm_lv, nm_xp


def format_top_legends_for_profile(
    top_legends_json: Optional[str],
    main_legend: str,
    main_level: int,
    main_xp: int,
    secondary_legend: Optional[str] = None,
    secondary_level: Optional[int] = None,
    overall: int = 70,
    seed_val: int = 1,
) -> list[dict]:
    """Formats a player's Top 5 (+ active main if outside Top 5) for Player Profile UI with progress bars."""
    ml = normalize_legend(main_legend, fallback="Bödvar")
    pool = normalize_top_legends_pool(
        top_legends_json, ml, main_level, main_xp,
        secondary_legend=secondary_legend, secondary_level=secondary_level,
        overall=overall, seed_val=seed_val,
    )
    out: list[dict] = []
    for item in pool:
        lname = item["legend"]
        lv = max(1, min(100, int(item["level"])))
        xp = max(int(item["xp"]), xp_for_legend_level(lv))
        cur_floor = xp_for_legend_level(lv)
        nxt_floor = xp_for_legend_level(min(100, lv + 1)) if lv < 100 else cur_floor
        if lv >= 100:
            prog_pct = 100
        else:
            span = max(1, nxt_floor - cur_floor)
            prog_pct = max(0, min(100, int(round(((xp - cur_floor) / span) * 100))))
        linfo = get_legend_info(lname)
        out.append(
            {
                "legend_name": lname,
                "level": lv,
                "xp": xp,
                "next_level_xp": nxt_floor,
                "progress_pct": prog_pct,
                "is_main": lname == ml,
                "is_lv100": lv >= 100,
                "weapon1": linfo.weapon1,
                "weapon2": linfo.weapon2,
                "portrait": legend_portrait_url(lname),
            }
        )
    return out
