"""
2v2 Weapon Meta Tier List (following exact community tierlist), Weapon Pair Synergy Matrix,
Per-Comp Mastery & Training, Exclusive 2v2 Legend Picks, Partner Pick Requests,
and Legend XP / Proficiency Engine (for both 1v1 and 2v2).
"""

from datetime import datetime
import json
import math
import random
import sqlite3
from typing import Optional

from app.data.brawlchemist import (
    compute_dynamic_2v2_weapon_tiers,
    fetch_brawlchemist_live,
    get_top_brawlchemist_legends_for_2v2,
    load_brawlchemist_cache,
)
from app.data.legends import LEGENDS, get_legend_info, legend_portrait_url, normalize_legend
from app.data.top_legends import switch_npc_main_in_top_legends
from app.engine.elo import recalculate_player_overall

# ==============================================================================
# 2v2 WEAPON META TIER LIST (Exact match to user's uploaded Tier List!)
# ==============================================================================
WEAPON_2V2_TIER: dict[str, str] = {
    # Tier S
    "Blasters": "S",
    "Sword": "S",
    "Chakram": "S",
    "Spear": "S",
    "Battle Boots": "S",
    # Tier A
    "Gauntlets": "A",
    "Hammer": "A",
    "Bow": "A",
    "Axe": "A",
    # Tier B
    "Orb": "B",
    "Katars": "B",
    # Tier C
    "Rocket Lance": "C",
    "Cannon": "C",
    # Tier D
    "Greatsword": "D",
    "Scythe": "D",
}

TIER_BASE_SCORE: dict[str, int] = {
    "S": 94,
    "A": 83,
    "B": 71,
    "C": 57,
    "D": 43,
}

TIER_COLOR: dict[str, str] = {
    "S": "#ff7f7f",
    "A": "#ffbf7f",
    "B": "#ffdf7f",
    "C": "#ffff7f",
    "D": "#bfff7f",
}

# Explicit 2v2 Weapon Pair Synergy Modifiers (symmetric by sorted tuple)
# Positive = iconic Brawlhalla 2v2 team-combo / spacing synergy
# Negative = knockback conflict, high friendly-fire / low team-combo value
_PAIR_SYNERGY_RAW: dict[tuple[str, str], tuple[int, str]] = {
    # Elite S-tier follow-up & spacing pairs
    ("Blasters", "Spear"):       (16, "Ótima combinação (spacing + follow-up clássico)"),
    ("Spear", "Sword"):          (15, "Combinação meta S (team combos consistentes)"),
    ("Blasters", "Sword"):       (14, "Ótima combinação (controle de stage + finish)"),
    ("Chakram", "Spear"):        (15, "Ótima combinação (pressão dupla meta S)"),
    ("Chakram", "Sword"):        (14, "Ótima combinação (alta versatilidade 2v2)"),
    ("Blasters", "Chakram"):     (13, "Boa combinação (zona + conversão rápida)"),
    ("Battle Boots", "Sword"):   (14, "Ótima combinação (engajamento + confirmação)"),
    ("Battle Boots", "Spear"):   (14, "Ótima combinação (dLight/sLight setups)"),
    ("Battle Boots", "Chakram"): (13, "Combinação meta S de alta velocidade"),
    ("Battle Boots", "Blasters"):(12, "Boa combinação (pressão + cobertura)"),
    # Classic A/S synergies
    ("Hammer", "Spear"):         (13, "Ótima combinação (setup de Spear + KO de Hammer)"),
    ("Axe", "Sword"):            (12, "Ótima combinação (cobertura de área + finish)"),
    ("Axe", "Spear"):            (12, "Boa combinação (controle de neutral 2v2)"),
    ("Gauntlets", "Sword"):      (12, "Ótima combinação (team combos de nLight/dLight)"),
    ("Gauntlets", "Spear"):      (11, "Boa combinação (follow-ups aéreos)"),
    ("Gauntlets", "Hammer"):     (11, "Boa combinação (stomp + nAir setups)"),
    ("Bow", "Spear"):            (11, "Boa combinação (controle de espaço)"),
    ("Bow", "Sword"):            (11, "Boa combinação (consistência no neutral)"),
    ("Axe", "Battle Boots"):     (11, "Boa combinação (dano pesado + mobilidade)"),
    ("Axe", "Hammer"):           (10, "Combinação forte de KO antecipado"),
    ("Blasters", "Gauntlets"):   (10, "Boa combinação (extensão de combos)"),
    ("Hammer", "Sword"):         (11, "Combinação clássica sólida em 2v2"),
    ("Orb", "Spear"):            (9,  "Boa sinergia de neutral e nLight"),
    ("Orb", "Sword"):            (9,  "Boa sinergia equilibrada"),
    ("Katars", "Sword"):         (7,  "Sinergia razoável de pressão"),
    # Anti-synergies / Hard-to-coordinate pairs (heavy friendly-fire or low 2v2 value)
    ("Rocket Lance", "Scythe"):  (-20, "Combinação ruim (conflito de knockback e friendly-fire alto)"),
    ("Greatsword", "Scythe"):    (-22, "Combinação muito ruim em 2v2 (duas armas Tier D sem team combos)"),
    ("Greatsword", "Rocket Lance"): (-18, "Combinação ruim (hitboxes lentas que atrapalham o parceiro)"),
    ("Scythe", "Scythe"):        (-18, "Combinação ruim (dupla Foice com baixo poder de finish em 2v2)"),
    ("Greatsword", "Greatsword"):(-20, "Combinação muito ruim (sem mobilidade para salvar o parceiro)"),
    ("Rocket Lance", "Rocket Lance"): (-15, "Combinação arriscada (muito friendly-fire no stage)"),
    ("Cannon", "Scythe"):        (-14, "Combinação ruim (ângulos conflitantes nos team combos)"),
    ("Cannon", "Greatsword"):    (-15, "Combinação ruim (baixa sinergia de follow-up)"),
    ("Cannon", "Rocket Lance"):  (-12, "Combinação difícil (alto risco de team-hit)"),
    ("Katars", "Scythe"):        (-10, "Sinergia baixa (pouco alcance e pouco KO power)"),
    ("Katars", "Greatsword"):    (-11, "Sinergia baixa em 2v2"),
    ("Blasters", "Scythe"):      (-8,  "Sinergia instável (Foice atrapalha espaçamento de Blasters)"),
    ("Hammer", "Scythe"):        (-7,  "Sinergia abaixo da média em 2v2"),
}

PAIR_SYNERGY: dict[tuple[str, str], tuple[int, str]] = {
    tuple(sorted(k)): v for k, v in _PAIR_SYNERGY_RAW.items()
}


def get_career_weapon_tiers(
    conn: Optional[sqlite3.Connection],
    career_id: Optional[int],
) -> tuple[dict[str, str], str, Optional[str]]:
    """Returns active (weapon_tiers_map, patch_label, last_patch_date) for a career, blending Brawlchemist overrides."""
    if conn is not None and career_id is not None:
        row = conn.execute(
            "SELECT meta_overrides_json, meta_patch_label, last_meta_patch_date FROM careers WHERE id = ?",
            (career_id,),
        ).fetchone()
        if row and row["meta_overrides_json"]:
            try:
                parsed = json.loads(row["meta_overrides_json"])
                if isinstance(parsed, dict) and parsed:
                    merged = dict(WEAPON_2V2_TIER)
                    for k, v in parsed.items():
                        if k in merged and v in TIER_BASE_SCORE:
                            merged[k] = v
                    return merged, str(row["meta_patch_label"] or "Meta Brawlchemist"), row["last_meta_patch_date"]
            except Exception:
                pass
        if row:
            return dict(WEAPON_2V2_TIER), str(row["meta_patch_label"] or "Meta Oficial 2026 (Brawlchemist)"), row["last_meta_patch_date"]
    return dict(WEAPON_2V2_TIER), "Meta Oficial 2026 (Brawlchemist)", None


def get_weapon_meta_tierlist(
    weapon_tiers: Optional[dict[str, str]] = None,
    include_brawlchemist: bool = True,
) -> list[dict]:
    """Returns structured 2v2 weapon tier list grouped S -> D with live Brawlchemist Pick%/Win% stats."""
    tiers_map = weapon_tiers or WEAPON_2V2_TIER
    bc = load_brawlchemist_cache() if include_brawlchemist else {}
    bc_weapons = bc.get("weapons") or {}
    order = ["S", "A", "B", "C", "D"]
    out = []
    for t in order:
        weapons = [w for w, wt in tiers_map.items() if wt == t]
        weapons_detail = []
        for w in weapons:
            st = bc_weapons.get(w) or {}
            weapons_detail.append(
                {
                    "name": w,
                    "tier": t,
                    "pick_pct": float(st.get("pick_pct") or 0.0),
                    "win_pct": float(st.get("win_pct") or 0.0),
                    "games": int(st.get("games") or 0),
                }
            )
        out.append(
            {
                "tier": t,
                "color": TIER_COLOR[t],
                "score": TIER_BASE_SCORE[t],
                "weapons": weapons,
                "weapons_detail": weapons_detail,
            }
        )
    return out


def apply_brawlchemist_meta_patch(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    event_date: Optional[str] = None,
    live_refresh: bool = False,
    rng: Optional[random.Random] = None,
) -> dict:
    """
    Applies a Brawlchemist-driven 2v2 Balance Patch to a career:
      1) Optionally fetches fresh live weapon/legend stats from brawlchemist.com
      2) Recomputes dynamic 2v2 Weapon Tiers (S..D)
      3) Adapts ~35 active NPC Pros' secondary / 2v2 Duo picks toward rising Brawlchemist meta legends
      4) Posts a PATCH META headline in the career News Feed!
    """
    rng = rng or random.Random()
    bc_data = fetch_brawlchemist_live() if live_refresh else None
    if not bc_data:
        bc_data = load_brawlchemist_cache()

    old_tiers, _, _ = get_career_weapon_tiers(conn, career_id)
    new_tiers, _ = compute_dynamic_2v2_weapon_tiers(
        cache=bc_data,
        rng=rng,
        apply_seasonal_jitter=(not live_refresh),
    )

    order_rank = {"S": 5, "A": 4, "B": 3, "C": 2, "D": 1}
    changes: list[str] = []
    for w, nt in new_tiers.items():
        ot = old_tiers.get(w, "B")
        if nt != ot:
            arrow = "↑" if order_rank[nt] > order_rank[ot] else "↓"
            changes.append(f"{w} {ot}→{nt} ({arrow})")

    top_legends = get_top_brawlchemist_legends_for_2v2(new_tiers, limit=16)
    career = conn.execute("SELECT career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    eff_date = event_date or (career["career_date"] if career else "2026-01-05")
    yr = eff_date[:4] if eff_date else str(2025 + season)
    patch_label = (
        f"Sync Brawlchemist Ao Vivo ({eff_date})"
        if live_refresh
        else f"Balance Patch S{season}.{week} ({yr}) • Brawlchemist"
    )

    conn.execute(
        """
        UPDATE careers
        SET meta_overrides_json = ?, meta_patch_label = ?, last_meta_patch_date = ?
        WHERE id = ?
        """,
        (json.dumps(new_tiers, ensure_ascii=False), patch_label, eff_date, career_id),
    )

    # Shift ~32 active NPC pros' secondary / 2v2 duo picks toward hot Brawlchemist meta legends!
    npc_pros = conn.execute(
        """
        SELECT id, main_legend, main_legend_level, secondary_legend
        FROM players
        WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND overall >= 79
        ORDER BY RANDOM() LIMIT 34
        """,
        (career_id,),
    ).fetchall()
    pros_shifted = 0
    for pro in npc_pros:
        pick = rng.choice(top_legends)
        if pick != pro["main_legend"]:
            conn.execute("UPDATE players SET secondary_legend = ? WHERE id = ?", (pick, pro["id"]))
            # If the pro isn't locked on an iconic Lv.100 one-trick, occasionally adopt the hot meta pick in 2v2!
            if int(pro["main_legend_level"] or 0) < 100 and rng.random() < 0.35:
                conn.execute(
                    "UPDATE duos SET p1_legend_2v2 = ? WHERE career_id = ? AND player1_id = ? AND is_active = 1",
                    (pick, career_id, pro["id"]),
                )
                conn.execute(
                    "UPDATE duos SET p2_legend_2v2 = ? WHERE career_id = ? AND player2_id = ? AND is_active = 1",
                    (pick, career_id, pro["id"]),
                )
            pros_shifted += 1

    now = datetime.now().isoformat(timespec="seconds")
    change_summary = ", ".join(changes[:5]) if changes else "Meta 2v2 calibrado com taxas reais do Brawlchemist"
    hot_str = ", ".join(top_legends[:5])
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'META', ?)
        """,
        (
            career_id,
            season,
            week,
            eff_date,
            f"META 2v2 ATUALIZADO (Brawlchemist): {change_summary}",
            f"Patch {patch_label} aplicado! Lendas em alta na 2v2: {hot_str}. {pros_shifted} pro players ajustaram seus picks de 2v2 ao novo meta!",
            now,
        ),
    )
    return {
        "patch_label": patch_label,
        "event_date": eff_date,
        "changes": changes,
        "weapon_tiers": new_tiers,
        "top_meta_legends": top_legends[:12],
        "pros_shifted": pros_shifted,
        "brawlchemist_fetched_at": bc_data.get("fetched_at"),
    }


def _rank_legends_for_meta(weapon_tiers: dict[str, str], limit: int = 16) -> list[str]:
    scored: list[tuple[float, str]] = []
    for leg in LEGENDS:
        s1 = TIER_BASE_SCORE.get(weapon_tiers.get(leg.weapon1, "B"), 71)
        s2 = TIER_BASE_SCORE.get(weapon_tiers.get(leg.weapon2, "B"), 71)
        scored.append(((s1 + s2) / 2.0, leg.name))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [name for _, name in scored[:limit]]


def migrate_pros_to_seasonal_meta(
    conn: sqlite3.Connection,
    career_id: int,
    old_tiers: dict[str, str],
    new_tiers: dict[str, str],
    active_region: str,
    rng: Optional[random.Random] = None,
) -> dict:
    """
    Weapon-Continuity Pro Main Migration Engine (v0.17.0):
      - Evaluates ALL pros in user's active server (OVR >= 72) + ALL global pros (OVR >= 82),
        never hijacking the user, retired Originals, Zattana, or players inside the user's own ORG!
      - If a pro's weapon drops to C/D or a comfort weapon gets a hot S/A pairing, they organically
        migrate to a meta legend keeping their comfort weapon (e.g., Hammer drops to D & Sword/Orb rise to S ->
        Bödvar mains move to Ezio/Koji/Asuri/Val; Petra mains move to Ezio; Katars mains move to Asuri!).
      - Preserves old main's level/XP inside `top_legends_json` and loads the new main's REAL level/XP
        (or realistic Lv. 10..28 if brand new — NEVER auto-Lv.100!), keeping the mastery ladder fresh!
    """
    rng = rng or random.Random()
    tier_order = {"S": 5, "A": 4, "B": 3, "C": 2, "D": 1}

    user_org_ids = {
        int(r[0])
        for r in conn.execute(
            "SELECT id FROM organizations WHERE career_id = ? AND is_user_owned = 1",
            (career_id,),
        ).fetchall()
    }

    candidates_rows = conn.execute(
        """
        SELECT id, name, region, overall, organization_id, main_legend, secondary_legend,
               weapon1, weapon2, main_legend_level, COALESCE(main_legend_xp, 0) AS main_xp,
               secondary_legend_level, top_legends_json
        FROM players
        WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0
          AND COALESCE(brawlhalla_id, 0) != 999000777
          AND (
              (region = ? AND overall >= 72)
              OR (region != ? AND overall >= 82)
          )
        """,
        (career_id, active_region, active_region),
    ).fetchall()

    # Precompute buffed weapons & legend metadata
    buffed_weapons = {w for w, nt in new_tiers.items() if tier_order.get(nt, 3) > tier_order.get(old_tiers.get(w, "B"), 3)}
    strong_weapons = {w for w, nt in new_tiers.items() if nt in ("S", "A")}

    player_updates: list[tuple] = []
    duo_p1_updates: list[tuple] = []
    duo_p2_updates: list[tuple] = []
    notable_migrations: list[tuple[int, str, str, str, int]] = []  # (ovr, name, old_leg, new_leg, new_lv)

    for p in candidates_rows:
        if p["organization_id"] is not None and int(p["organization_id"]) in user_org_ids:
            continue

        old_leg = normalize_legend(p["main_legend"], fallback="Bödvar")
        old_info = get_legend_info(old_leg)
        w1, w2 = old_info.weapon1, old_info.weapon2
        t1_new, t2_new = new_tiers.get(w1, "B"), new_tiers.get(w2, "B")
        t1_old, t2_old = old_tiers.get(w1, "B"), old_tiers.get(w2, "B")
        r1_new, r2_new = tier_order[t1_new], tier_order[t2_new]
        r1_old, r2_old = tier_order[t1_old], tier_order[t2_old]

        # Decide whether this pro migrates their main for the new seasonal meta
        if r1_new <= 2 and r2_new <= 2:
            mig_prob = 0.78
        elif r1_new <= 2 or r2_new <= 2:
            mig_prob = 0.62
        elif (r1_new < r1_old) or (r2_new < r2_old):
            mig_prob = 0.36
        elif (w1 in strong_weapons or w2 in strong_weapons) and not (r1_new == 5 and r2_new == 5):
            mig_prob = 0.22
        else:
            mig_prob = 0.10

        cur_lv = max(1, int(p["main_legend_level"] or 15))
        if cur_lv >= 100:
            mig_prob *= 0.62  # Iconic Lv.100 specialists switch less often, yet many still adapt to meta!

        if rng.random() > mig_prob:
            continue

        # Parse pro's existing Top 5 pool for familiarity bonus
        pool_levels: dict[str, int] = {}
        raw_tj = p["top_legends_json"]
        if raw_tj:
            try:
                for it in json.loads(raw_tj):
                    if isinstance(it, dict) and it.get("legend"):
                        pool_levels[normalize_legend(str(it["legend"]))] = int(it.get("level") or 1)
            except Exception:
                pass

        # Identify comfort weapons that are still playable (B/A/S) so pros preserve weapon continuity!
        good_comfort = {w for w, rk in ((w1, r1_new), (w2, r2_new)) if rk >= 3}
        all_comfort = {w1, w2}

        scored_cands: list[tuple[float, object]] = []
        for cand in LEGENDS:
            if cand.name == old_leg:
                continue
            cw1, cw2 = cand.weapon1, cand.weapon2
            c_meta = (TIER_BASE_SCORE.get(new_tiers.get(cw1, "B"), 71) + TIER_BASE_SCORE.get(new_tiers.get(cw2, "B"), 71)) * 0.55

            # Weapon Continuity Bonus: keeping a strong comfort weapon + pairing with a meta S/A or newly buffed weapon!
            continuity = 0.0
            if cw1 in good_comfort or cw2 in good_comfort:
                other_w = cw2 if cw1 in good_comfort else cw1
                if other_w in strong_weapons or other_w in buffed_weapons:
                    continuity = 38.0
                else:
                    continuity = 24.0
            elif cw1 in all_comfort or cw2 in all_comfort:
                other_w = cw2 if cw1 in all_comfort else cw1
                if other_w in strong_weapons:
                    continuity = 26.0
                else:
                    continuity = 14.0

            # Avoid migrating into a double-weak (C/D) legend!
            if tier_order.get(new_tiers.get(cw1, "B"), 3) <= 2 and tier_order.get(new_tiers.get(cw2, "B"), 3) <= 2:
                continuity -= 28.0

            fam_bonus = min(15.0, pool_levels.get(cand.name, 0) * 0.24)
            jitter = rng.uniform(-5.5, 5.5)
            scored_cands.append((c_meta + continuity + fam_bonus + jitter, cand))

        scored_cands.sort(key=lambda x: x[0], reverse=True)
        chosen_leg = rng.choice([c for _, c in scored_cands[:3]])

        # Only finalize switch if new legend is strictly stronger or offers a genuine fresh meta pairing
        new_t1, new_t2 = new_tiers.get(chosen_leg.weapon1, "B"), new_tiers.get(chosen_leg.weapon2, "B")
        if (tier_order[new_t1] + tier_order[new_t2]) < (r1_new + r2_new) and rng.random() < 0.70:
            continue

        old_xp = int(p["main_xp"] or 0)
        new_top_json, new_lv, new_xp = switch_npc_main_in_top_legends(
            raw_tj,
            old_main=old_leg,
            old_level=cur_lv,
            old_xp=old_xp,
            new_main=chosen_leg.name,
            overall=int(p["overall"] or 75),
            seed_val=int(p["id"]) + rng.randint(1, 99),
        )

        player_updates.append(
            (
                chosen_leg.name,
                old_leg,
                chosen_leg.weapon1,
                chosen_leg.weapon2,
                new_lv,
                new_xp,
                cur_lv,
                new_top_json,
                p["id"],
            )
        )
        duo_p1_updates.append((chosen_leg.name, career_id, p["id"]))
        duo_p2_updates.append((chosen_leg.name, career_id, p["id"]))

        if int(p["overall"] or 0) >= 85 or p["region"] == active_region:
            notable_migrations.append((int(p["overall"] or 0), str(p["name"]), old_leg, chosen_leg.name, new_lv))

    if player_updates:
        conn.executemany(
            """
            UPDATE players
            SET main_legend = ?, secondary_legend = ?, weapon1 = ?, weapon2 = ?,
                main_legend_level = ?, main_legend_xp = ?, secondary_legend_level = ?,
                top_legends_json = ?
            WHERE id = ?
            """,
            player_updates,
        )
    if duo_p1_updates:
        conn.executemany(
            "UPDATE duos SET p1_legend_2v2 = ? WHERE career_id = ? AND player1_id = ? AND is_active = 1",
            duo_p1_updates,
        )
    if duo_p2_updates:
        conn.executemany(
            "UPDATE duos SET p2_legend_2v2 = ? WHERE career_id = ? AND player2_id = ? AND is_active = 1",
            duo_p2_updates,
        )

    notable_migrations.sort(key=lambda x: x[0], reverse=True)
    return {
        "migrated_count": len(player_updates),
        "notable": [
            {"name": nm, "old_legend": ol, "new_legend": nl, "new_level": nlv, "overall": ov}
            for ov, nm, ol, nl, nlv in notable_migrations[:8]
        ],
    }


def apply_seasonal_meta_shift(
    conn: sqlite3.Connection,
    career_id: int,
    split_key: str,
    split_label: str,
    season: int,
    week: int,
    event_date: str,
    active_region: str = "BRZ",
    rng: Optional[random.Random] = None,
) -> dict:
    """
    Independent In-Game Seasonal Meta Shift (runs on EVERY 6-month Ranked Split Reset!):
      - Season 1 opens on Brawlchemist baseline; every subsequent Split rotates 3-4 weapons UP (buffs to S/A)
        and 3-4 weapons DOWN (nerfs to C/D) on the career's own timeline — NEVER stuck on static real-world dates!
      - Triggers `migrate_pros_to_seasonal_meta` so pros organically switch mains using Weapon Continuity!
      - Publishes full Balance Patch notes & notable Pro migrations to News Feed and Inbox!
    """
    rng = rng or random.Random()
    old_tiers, _, _ = get_career_weapon_tiers(conn, career_id)
    tier_seq = ["D", "C", "B", "A", "S"]
    idx_map = {t: i for i, t in enumerate(tier_seq)}

    new_tiers = dict(old_tiers)
    all_weapons = list(WEAPON_2V2_TIER.keys())

    # Pick 3-4 weapons from B/C/D to BUFF sharply (1-2 tiers UP toward S/A!)
    buff_pool = [w for w in all_weapons if idx_map[old_tiers.get(w, "B")] <= 2]
    rng.shuffle(buff_pool)
    buff_targets = buff_pool[: rng.randint(3, 4)]
    for w in buff_targets:
        cur_i = idx_map[new_tiers.get(w, "B")]
        step = 2 if (cur_i <= 2 and rng.random() < 0.72) else 1
        new_tiers[w] = tier_seq[min(4, cur_i + step)]

    # Pick 3-4 weapons from S/A to NERF sharply (1-2 tiers DOWN toward C/D!)
    nerf_pool = [w for w in all_weapons if w not in buff_targets and idx_map[old_tiers.get(w, "B")] >= 3]
    rng.shuffle(nerf_pool)
    nerf_targets = nerf_pool[: rng.randint(3, 4)]
    for w in nerf_targets:
        cur_i = idx_map[new_tiers.get(w, "B")]
        step = 2 if (cur_i >= 2 and rng.random() < 0.68) else 1
        new_tiers[w] = tier_seq[max(0, cur_i - step)]

    # Guarantee healthy S-tier (3..5) and D-tier (2..3) counts so every split has a distinct identity!
    s_weapons = [w for w, t in new_tiers.items() if t == "S"]
    if len(s_weapons) < 3:
        a_cands = [w for w, t in new_tiers.items() if t == "A" and w not in nerf_targets]
        rng.shuffle(a_cands)
        for w in a_cands[: 3 - len(s_weapons)]:
            new_tiers[w] = "S"
    elif len(s_weapons) > 5:
        drop_cands = [w for w in s_weapons if w not in buff_targets]
        rng.shuffle(drop_cands)
        for w in drop_cands[: len(s_weapons) - 5]:
            new_tiers[w] = "A"

    d_weapons = [w for w, t in new_tiers.items() if t == "D"]
    if len(d_weapons) < 2:
        c_cands = [w for w, t in new_tiers.items() if t == "C" and w not in buff_targets]
        rng.shuffle(c_cands)
        for w in c_cands[: 2 - len(d_weapons)]:
            new_tiers[w] = "D"

    buffs_str: list[str] = []
    nerfs_str: list[str] = []
    for w in all_weapons:
        ot, nt = old_tiers.get(w, "B"), new_tiers.get(w, "B")
        if idx_map[nt] > idx_map[ot]:
            buffs_str.append(f"{w} ({ot}→{nt})")
        elif idx_map[nt] < idx_map[ot]:
            nerfs_str.append(f"{w} ({ot}→{nt})")

    patch_label = f"Balance Patch • {split_label} (S{season})"
    conn.execute(
        """
        UPDATE careers
        SET meta_overrides_json = ?, meta_patch_label = ?,
            last_meta_patch_date = ?, last_meta_split_key = ?
        WHERE id = ?
        """,
        (json.dumps(new_tiers, ensure_ascii=False), patch_label, event_date, split_key, career_id),
    )

    mig_res = migrate_pros_to_seasonal_meta(
        conn, career_id, old_tiers=old_tiers, new_tiers=new_tiers, active_region=active_region, rng=rng
    )
    top_legends = _rank_legends_for_meta(new_tiers, limit=8)

    now = datetime.now().isoformat(timespec="seconds")
    buff_txt = ", ".join(buffs_str[:5]) if buffs_str else "Ajustes finos"
    nerf_txt = ", ".join(nerfs_str[:5]) if nerfs_str else "Ajustes finos"
    notable_txt = ", ".join(
        f"{m['name']} ({m['old_legend']} → {m['new_legend']} Nv.{m['new_level']})"
        for m in mig_res["notable"][:4]
    )
    # Record permanent Era do Meta in Hall of Fame Timeline!
    from app.engine.longevity import record_hall_of_fame_milestone
    s_list = [w for w, t in new_tiers.items() if t == "S"]
    era_name = f"Era {' & '.join(s_list[:2])} '{str(event_date)[:4][-2:]}" if len(s_list) >= 2 else f"Era Meta {split_label}"
    yr_era = int(str(event_date)[:4]) if (event_date and str(event_date)[:4].isdigit()) else (2025 + int(season or 1))
    record_hall_of_fame_milestone(
        conn,
        career_id,
        year=yr_era,
        event_date=event_date,
        category="meta_era",
        title=f"{era_name} — Balance Patch ({split_label})",
        subtitle=f"Tier S: {', '.join(s_list[:4])}. Buffs: {buff_txt}. {mig_res['migrated_count']} pros migraram de main.",
        meta_era=era_name,
        dedup_key=f"era_{split_key}",
        now=now,
    )
    summary_body = (
        f"Buffs ↑: {buff_txt}. Nerfs ↓: {nerf_txt}. "
        f"Lendas dominando o novo meta: {', '.join(top_legends[:5])}. "
        f"{mig_res['migrated_count']} jogadores mudaram seus mains para se adaptar ao patch"
        + (f" — destaques: {notable_txt}!" if notable_txt else "!")
    )

    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'META', ?)
        """,
        (
            career_id, season, week, event_date,
            f"NOVO META SAZONAL ({split_label}): ↑ {', '.join(buffs_str[:2]) or 'Meta Rotacionado'}",
            summary_body,
            now,
        ),
    )
    conn.execute(
        """
        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
        VALUES (?, ?, ?, ?, 'news', ?, ?, '{}', 'unread', ?)
        """,
        (
            career_id, season, week, event_date,
            f"Balance Patch Sazonal — {split_label}",
            (
                f"Uma nova atualização de balanceamento mudou completamente o meta competitivo para o novo Split!\n\n"
                f"• Armas em Alta (Buffs ↑): {buff_txt}\n"
                f"• Armas Enfraquecidas (Nerfs ↓): {nerf_txt}\n"
                f"• Lendas no Topo do Meta: {', '.join(top_legends[:6])}\n"
                f"• Adaptação do Cenário: {mig_res['migrated_count']} pros migraram de main"
                + (f" ({notable_txt})." if notable_txt else ".")
            ),
            now,
        ),
    )

    return {
        "split_key": split_key,
        "patch_label": patch_label,
        "buffs": buffs_str,
        "nerfs": nerfs_str,
        "weapon_tiers": new_tiers,
        "top_meta_legends": top_legends,
        "migrated_count": mig_res["migrated_count"],
        "notable_migrations": mig_res["notable"],
    }


def _pair_bonus(w1: str, w2: str, weapon_tiers: Optional[dict[str, str]] = None) -> tuple[int, str]:
    wt = weapon_tiers or WEAPON_2V2_TIER
    key = tuple(sorted((w1, w2)))
    if key in PAIR_SYNERGY:
        return PAIR_SYNERGY[key]
    t1, t2 = wt.get(w1, "B"), wt.get(w2, "B")
    if t1 == "S" and t2 == "S":
        return 8, "Par Meta S sólido"
    if t1 in ("S", "A") and t2 in ("S", "A"):
        return 5, "Boa combinação competitiva"
    if t1 == "D" or t2 == "D":
        return -8, "Arma fora do meta 2v2"
    if t1 == "C" and t2 == "C":
        return -7, "Combinação abaixo do meta"
    return 0, "Combinação neutra"


def evaluate_comp_synergy(
    legend_a: str,
    legend_b: str,
    weapon_tiers: Optional[dict[str, str]] = None,
) -> dict:
    """Evaluates 2v2 meta strength & cross-weapon synergy for a specific Legend pair."""
    wt = weapon_tiers or WEAPON_2V2_TIER
    la = get_legend_info(normalize_legend(legend_a, fallback="Bödvar"))
    lb = get_legend_info(normalize_legend(legend_b, fallback="Val"))

    a_weapons = [la.weapon1, la.weapon2]
    b_weapons = [lb.weapon1, lb.weapon2]

    tier_avg = (
        TIER_BASE_SCORE.get(wt.get(la.weapon1, "B"), 70)
        + TIER_BASE_SCORE.get(wt.get(la.weapon2, "B"), 70)
        + TIER_BASE_SCORE.get(wt.get(lb.weapon1, "B"), 70)
        + TIER_BASE_SCORE.get(wt.get(lb.weapon2, "B"), 70)
    ) / 4.0

    pairs_detail = []
    for wa in a_weapons:
        for wb in b_weapons:
            delta, note = _pair_bonus(wa, wb, weapon_tiers=wt)
            pairs_detail.append({"w1": wa, "w2": wb, "delta": delta, "note": note})

    pairs_detail.sort(key=lambda x: x["delta"], reverse=True)
    best_pair = pairs_detail[0]
    worst_pair = pairs_detail[-1]
    avg_pair_mod = sum(p["delta"] for p in pairs_detail) / len(pairs_detail)
    # Highlight peak synergy + average pair synergy
    raw_score = tier_avg + avg_pair_mod * 0.9 + best_pair["delta"] * 0.35
    if la.name == lb.name:
        raw_score -= 3.0  # Double-same-legend slightly predictable
    meta_score = max(15, min(99, round(raw_score)))

    if meta_score >= 92:
        comp_tier, label, color = "S+", "Comp Meta S+ (Elite 2v2)", "#ff7f7f"
    elif meta_score >= 84:
        comp_tier, label, color = "S", "Comp Meta S (Ótima Sinergia)", "#ff9f7f"
    elif meta_score >= 74:
        comp_tier, label, color = "A", "Comp Forte (Boa Sinergia)", "#ffbf7f"
    elif meta_score >= 62:
        comp_tier, label, color = "B", "Comp Equilibrada", "#ffdf7f"
    elif meta_score >= 48:
        comp_tier, label, color = "C", "Comp Arriscada / Off-Meta", "#f59e0b"
    else:
        comp_tier, label, color = "D", "Anti-Sinergia (Fora do Meta 2v2)", "#ef4444"

    return {
        "legend_a": la.name,
        "legend_b": lb.name,
        "legend_a_portrait": legend_portrait_url(la.name),
        "legend_b_portrait": legend_portrait_url(lb.name),
        "weapons_a": [{"name": w, "tier": wt.get(w, "B"), "color": TIER_COLOR[wt.get(w, "B")]} for w in a_weapons],
        "weapons_b": [{"name": w, "tier": wt.get(w, "B"), "color": TIER_COLOR[wt.get(w, "B")]} for w in b_weapons],
        "meta_score": meta_score,
        "comp_tier": comp_tier,
        "label": label,
        "color": color,
        "best_pair": f"{best_pair['w1']} + {best_pair['w2']}: {best_pair['note']}",
        "worst_pair": f"{worst_pair['w1']} + {worst_pair['w2']}: {worst_pair['note']}",
        "pairs": pairs_detail,
    }


def _canonical_comp_key(leg_a: str, leg_b: str) -> tuple[str, str]:
    a = normalize_legend(leg_a, fallback="Bödvar")
    b = normalize_legend(leg_b, fallback="Val")
    return (a, b) if a <= b else (b, a)


def resolve_duo_2v2_legends(conn: sqlite3.Connection, duo_row: sqlite3.Row) -> tuple[str, str]:
    """Returns (p1_legend_2v2, p2_legend_2v2), falling back cleanly to each player's main_legend."""
    p1 = conn.execute("SELECT main_legend FROM players WHERE id = ?", (duo_row["player1_id"],)).fetchone()
    p2 = conn.execute("SELECT main_legend FROM players WHERE id = ?", (duo_row["player2_id"],)).fetchone()
    l1 = normalize_legend(duo_row["p1_legend_2v2"] or (p1["main_legend"] if p1 else "Bödvar"))
    l2 = normalize_legend(duo_row["p2_legend_2v2"] or (p2["main_legend"] if p2 else "Val"))
    return l1, l2


def get_or_init_comp_mastery(
    conn: sqlite3.Connection,
    career_id: int,
    duo_id: int,
    legend_a: str,
    legend_b: str,
) -> dict:
    """Gets or initializes per-comp synergy (0..100) for this specific Duo + (legend_a, legend_b) pair."""
    la, lb = _canonical_comp_key(legend_a, legend_b)
    wt, _, _ = get_career_weapon_tiers(conn, career_id)
    eval_info = evaluate_comp_synergy(legend_a, legend_b, weapon_tiers=wt)

    row = conn.execute(
        "SELECT * FROM duo_comp_mastery WHERE duo_id = ? AND legend_a = ? AND legend_b = ?",
        (duo_id, la, lb),
    ).fetchone()
    if not row:
        # Initial comp synergy starts anchored to weapon meta synergy (e.g., 55 for Spear+Blasters, 20 for Scythe+Lance!)
        start_syn = max(15, min(68, round(eval_info["meta_score"] * 0.58)))
        conn.execute(
            """
            INSERT OR IGNORE INTO duo_comp_mastery (career_id, duo_id, legend_a, legend_b, comp_synergy, games_played, trained_sessions)
            VALUES (?, ?, ?, ?, ?, 0, 0)
            """,
            (career_id, duo_id, la, lb, start_syn),
        )
        row = conn.execute(
            "SELECT * FROM duo_comp_mastery WHERE duo_id = ? AND legend_a = ? AND legend_b = ?",
            (duo_id, la, lb),
        ).fetchone()

    return {
        **eval_info,
        "comp_synergy": int(row["comp_synergy"]),
        "games_played": int(row["games_played"]),
        "trained_sessions": int(row["trained_sessions"]),
    }


def bump_comp_synergy_after_match(
    conn: sqlite3.Connection,
    career_id: int,
    duo_id: int,
    legend_a: str,
    legend_b: str,
    won: bool,
) -> int:
    info = get_or_init_comp_mastery(conn, career_id, duo_id, legend_a, legend_b)
    la, lb = _canonical_comp_key(legend_a, legend_b)
    # Better meta comps learn faster; bad anti-synergy comps take longer to master
    meta_factor = 1.25 if info["meta_score"] >= 80 else (0.75 if info["meta_score"] < 55 else 1.0)
    delta = max(1, round((4 if won else 2) * meta_factor))
    new_syn = min(100, info["comp_synergy"] + delta)
    conn.execute(
        """
        UPDATE duo_comp_mastery
        SET comp_synergy = ?, games_played = games_played + 1
        WHERE duo_id = ? AND legend_a = ? AND legend_b = ?
        """,
        (new_syn, duo_id, la, lb),
    )
    return new_syn


def comp_synergy_sim_modifier(meta_score: int, comp_synergy: int) -> float:
    """Translates 2v2/3v3 weapon meta + learned comp mastery into a balanced simulation modifier (-1.5 to +1.8)."""
    meta_mod = (meta_score - 70) * 0.032       # ~ -1.3 (D) to +0.9 (S+)
    mastery_mod = (comp_synergy - 50) * 0.018  # ~ -0.6 to +0.9
    return round(meta_mod + mastery_mod, 2)


def set_user_2v2_legend(conn: sqlite3.Connection, career_id: int, legend_name: str) -> dict:
    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    duo = conn.execute(
        "SELECT * FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?) ORDER BY is_camp_duo DESC, id DESC LIMIT 1",
        (career_id, uid, uid),
    ).fetchone()
    if not duo:
        raise ValueError("Você precisa de uma dupla 2v2 ativa para definir seu pick exclusivo de 2v2.")

    leg = normalize_legend(legend_name)
    col = "p1_legend_2v2" if duo["player1_id"] == uid else "p2_legend_2v2"
    conn.execute(f"UPDATE duos SET {col} = ? WHERE id = ?", (leg, duo["id"]))

    updated_duo = conn.execute("SELECT * FROM duos WHERE id = ?", (duo["id"],)).fetchone()
    l1, l2 = resolve_duo_2v2_legends(conn, updated_duo)
    u_leg = l1 if updated_duo["player1_id"] == uid else l2
    p_leg = l2 if updated_duo["player1_id"] == uid else l1
    comp = get_or_init_comp_mastery(conn, career_id, duo["id"], u_leg, p_leg)
    return {"user_legend_2v2": u_leg, "partner_legend_2v2": p_leg, "comp": comp}


def request_partner_2v2_legend(conn: sqlite3.Connection, career_id: int, requested_legend: str) -> dict:
    """Asks your 2v2 partner to swap their exclusive 2v2 pick — they can accept or refuse realistically!"""
    career = conn.execute("SELECT user_player_id, reputation FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    uid = career["user_player_id"]
    user = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
    duo = conn.execute(
        "SELECT * FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?) ORDER BY is_camp_duo DESC, id DESC LIMIT 1",
        (career_id, uid, uid),
    ).fetchone()
    if not duo:
        raise ValueError("Você precisa de uma dupla 2v2 ativa.")

    partner_id = duo["player2_id"] if duo["player1_id"] == uid else duo["player1_id"]
    partner = conn.execute("SELECT * FROM players WHERE id = ?", (partner_id,)).fetchone()
    req_leg = normalize_legend(requested_legend)
    req_info = get_legend_info(req_leg)

    l1, l2 = resolve_duo_2v2_legends(conn, duo)
    u_leg = l1 if duo["player1_id"] == uid else l2
    wt, _, _ = get_career_weapon_tiers(conn, career_id)
    eval_new = evaluate_comp_synergy(u_leg, req_leg, weapon_tiers=wt)

    # Evaluate partner's willingness to play req_leg:
    # 1. Weapon familiarity with partner's own weapons (main or secondary)
    partner_weapons = {partner["weapon1"], partner["weapon2"]}
    sec_info = get_legend_info(partner["secondary_legend"])
    partner_weapons.update([sec_info.weapon1, sec_info.weapon2])
    shared_weapons = len(partner_weapons & {req_info.weapon1, req_info.weapon2})

    same_org = bool(user["organization_id"] and user["organization_id"] == partner["organization_id"])
    chem = int(duo["chemistry"] or 55)

    # Always accept their own main/secondary legend
    if req_leg in (partner["main_legend"], partner["secondary_legend"]):
        score = 100
    else:
        score = (
            26
            + shared_weapons * 22
            + (eval_new["meta_score"] - 65) * 0.75
            + (chem - 55) * 0.55
            + (14 if same_org else 0)
            + (int(career["reputation"]) * 0.12)
        )

    accepted = score >= 52
    if not accepted:
        reason = (
            f"{partner['name']} recusou trocar para {req_leg} ({req_info.weapon1}/{req_info.weapon2}). "
            f"{'Essa comp tem baixa sinergia no meta 2v2 (' + eval_new['comp_tier'] + '). ' if eval_new['meta_score'] < 65 else ''}"
            f"Tente pedir uma lenda com {partner['weapon1']}/{partner['weapon2']} ou suba a Química da dupla!"
        )
        return {"accepted": False, "reason": reason, "requested_legend": req_leg, "eval_preview": eval_new}

    col = "p2_legend_2v2" if duo["player1_id"] == uid else "p1_legend_2v2"
    conn.execute(f"UPDATE duos SET {col} = ? WHERE id = ?", (req_leg, duo["id"]))
    comp = get_or_init_comp_mastery(conn, career_id, duo["id"], u_leg, req_leg)
    return {
        "accepted": True,
        "partner_legend_2v2": req_leg,
        "comp": comp,
        "reason": f"{partner['name']} aceitou jogar de {req_leg} na 2v2! Comp {u_leg} + {req_leg} ({comp['comp_tier']} — {comp['label']}).",
    }


def train_duo_comp_session(conn: sqlite3.Connection, career_id: int) -> dict:
    """
    'Treino de Legends (Comp)' on the Duo 2v2 page (rebalanced for Daily cadence):
    Trains the current 2v2 Legend Comp synergy (+3..+5 comp_synergy, +1..+2 duo chemistry,
    +small teamplay XP, and +Legend XP for your 2v2 legend). Uses daily training slot + 15 energy.
    """
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    if career["training_done_this_week"]:
        raise ValueError("Você já realizou seu treino hoje! Avance o dia para treinar a Comp novamente.")
    if career["energy"] < 15:
        raise ValueError("Energia muito baixa (mínimo 15%). Descanse antes de treinar a Comp!")

    uid = career["user_player_id"]
    user = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
    duo = conn.execute(
        "SELECT * FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?) ORDER BY is_camp_duo DESC, id DESC LIMIT 1",
        (career_id, uid, uid),
    ).fetchone()
    if not duo:
        raise ValueError("Você precisa de uma dupla 2v2 ativa para treinar Comp de Legends.")

    partner_id = duo["player2_id"] if duo["player1_id"] == uid else duo["player1_id"]
    partner = conn.execute("SELECT organization_id FROM players WHERE id = ?", (partner_id,)).fetchone()
    same_org = bool(user["organization_id"] and partner and user["organization_id"] == partner["organization_id"])

    l1, l2 = resolve_duo_2v2_legends(conn, duo)
    u_leg = l1 if duo["player1_id"] == uid else l2
    p_leg = l2 if duo["player1_id"] == uid else l1
    comp = get_or_init_comp_mastery(conn, career_id, duo["id"], u_leg, p_leg)
    la, lb = _canonical_comp_key(u_leg, p_leg)

    # Good meta comps & same-org teammates build comp synergy faster!
    meta_mult = 1.25 if comp["meta_score"] >= 82 else (0.75 if comp["meta_score"] < 55 else 1.0)
    org_mult = 1.25 if same_org else 1.0
    syn_gain = max(2, round(random.uniform(3.0, 5.0) * meta_mult * org_mult))
    chem_gain = 2 if same_org else 1

    new_syn = min(100, comp["comp_synergy"] + syn_gain)
    conn.execute(
        """
        UPDATE duo_comp_mastery
        SET comp_synergy = ?, trained_sessions = trained_sessions + 1
        WHERE duo_id = ? AND legend_a = ? AND legend_b = ?
        """,
        (new_syn, duo["id"], la, lb),
    )
    conn.execute("UPDATE duos SET chemistry = MIN(100, chemistry + ?) WHERE id = ?", (chem_gain, duo["id"]))
    conn.execute(
        "UPDATE careers SET energy = MAX(5, energy - 15), training_done_this_week = 1 WHERE id = ?",
        (career_id,),
    )

    # Daily Teamplay stat XP + Legend XP on your 2v2 pick
    stat_gains = award_player_stat_xp(conn, uid, {"teamplay": 12.0, "neutral": 6.0})
    leg_xp = award_legend_xp(conn, career_id, uid, u_leg, xp_gain=45, count_game=False, won=False)

    return {
        "user_legend_2v2": u_leg,
        "partner_legend_2v2": p_leg,
        "comp_synergy_gain": syn_gain,
        "new_comp_synergy": new_syn,
        "duo_chemistry_gain": chem_gain,
        "stat_gains": stat_gains,
        "legend_xp": leg_xp,
    }


# ==============================================================================
# LEGEND XP & PROFICIENCY SYSTEM (1v1 & 2v2 — Small Authentic Bonus!)
# ==============================================================================
def xp_required_for_level(level: int) -> int:
    """Cumulative XP needed to reach `level` (Lv 1 = 0, Lv 2 = 180, Lv 10 = ~3,200, Lv 25 = ~17,500, Lv 50 = ~68,000)."""
    if level <= 1:
        return 0
    return round(140 * ((level - 1) ** 1.62))


def legend_level_from_xp(xp: int) -> tuple[int, int, int]:
    """Returns (level [1..100], xp_into_level, xp_for_next_level)."""
    lvl = 1
    while lvl < 100 and xp >= xp_required_for_level(lvl + 1):
        lvl += 1
    curr_floor = xp_required_for_level(lvl)
    next_floor = xp_required_for_level(min(100, lvl + 1))
    span = max(1, next_floor - curr_floor)
    return lvl, max(0, xp - curr_floor), span


def legend_proficiency_bonus(level: int) -> float:
    """
    Very small proficiency bonus as Legend Level grows (0.0 at Lv 1 -> ~+0.6 at Lv 15 -> max +1.8 at Lv 100).
    Keeps Overall as the main driver while rewarding Legend loyalty!
    """
    if level <= 1:
        return 0.0
    return round(min(1.8, 0.38 * math.log2(level)), 2)


def get_legend_proficiency(conn: sqlite3.Connection, player_id: int, legend_name: str) -> dict:
    leg = normalize_legend(legend_name)
    row = conn.execute(
        "SELECT * FROM player_legend_xp WHERE player_id = ? AND legend_name = ?",
        (player_id, leg),
    ).fetchone()
    xp = int(row["xp"]) if row else 0
    games = int(row["games_played"]) if row else 0
    wins = int(row["wins"]) if row else 0
    if xp == 0 and row is None:
        prow = conn.execute(
            "SELECT is_user, main_legend, main_legend_level, COALESCE(main_legend_xp, 0) AS main_xp FROM players WHERE id = ?",
            (player_id,),
        ).fetchone()
        if prow and normalize_legend(prow["main_legend"]) == leg:
            # For the user, `player_legend_xp` is the single source of truth per legend!
            # NEVER inherit stale `players.main_legend_xp` from a previous Lv.100 legend if the user already has legend XP rows!
            allow_fallback = True
            if int(prow["is_user"] or 0) == 1:
                has_any_xp = conn.execute(
                    "SELECT 1 FROM player_legend_xp WHERE player_id = ? LIMIT 1",
                    (player_id,),
                ).fetchone()
                allow_fallback = not bool(has_any_xp)
            if allow_fallback:
                fallback_xp = int(prow["main_xp"] or 0)
                if fallback_xp <= 0 and int(prow["main_legend_level"] or 1) > 1:
                    fallback_xp = xp_required_for_level(int(prow["main_legend_level"]))
                xp = max(xp, fallback_xp)
    lvl, into, span = legend_level_from_xp(xp)
    return {
        "legend_name": leg,
        "portrait_url": legend_portrait_url(leg),
        "xp": xp,
        "level": lvl,
        "xp_into_level": into,
        "xp_to_next": span,
        "progress_pct": min(100, round((into / span) * 100)),
        "games_played": games,
        "wins": wins,
        "proficiency_bonus": legend_proficiency_bonus(lvl),
    }


def award_legend_xp(
    conn: sqlite3.Connection,
    career_id: int,
    player_id: int,
    legend_name: str,
    xp_gain: int,
    count_game: bool = True,
    won: bool = False,
) -> dict:
    leg = normalize_legend(legend_name)
    row = conn.execute(
        "SELECT * FROM player_legend_xp WHERE player_id = ? AND legend_name = ?",
        (player_id, leg),
    ).fetchone()
    prow = conn.execute(
        "SELECT is_user, main_legend, secondary_legend, main_legend_level, COALESCE(main_legend_xp, 0) AS main_xp, account_level FROM players WHERE id = ?",
        (player_id,),
    ).fetchone()
    is_user = bool(prow and int(prow["is_user"] or 0) == 1)
    is_main_leg = bool(prow and normalize_legend(prow["main_legend"]) == leg)

    base_main_xp = 0
    if is_main_leg and row is None:
        # For the user, NEVER bleed a previous main legend's XP into a brand-new pick!
        allow_fallback = True
        if is_user:
            has_any_xp = conn.execute(
                "SELECT 1 FROM player_legend_xp WHERE player_id = ? LIMIT 1",
                (player_id,),
            ).fetchone()
            allow_fallback = not bool(has_any_xp)
        if allow_fallback:
            base_main_xp = int(prow["main_xp"] or 0)
            if base_main_xp <= 0 and int(prow["main_legend_level"] or 1) > 1:
                base_main_xp = xp_required_for_level(int(prow["main_legend_level"]))

    old_xp = int(row["xp"]) if row else base_main_xp
    old_lvl, _, _ = legend_level_from_xp(old_xp)
    eff_gain = max(0, int(xp_gain))
    if is_user and count_game and eff_gain > 0:
        has_fiber = conn.execute(
            "SELECT 1 FROM upgrades WHERE career_id = ? AND code = 'fiber_routing_rig' AND purchased = 1",
            (career_id,),
        ).fetchone()
        if has_fiber:
            eff_gain = max(eff_gain + 1, round(eff_gain * 1.12))
    new_xp = old_xp + eff_gain
    new_lvl, into, span = legend_level_from_xp(new_xp)

    if row:
        conn.execute(
            """
            UPDATE player_legend_xp
            SET xp = ?, level = ?,
                games_played = games_played + ?,
                wins = wins + ?
            WHERE id = ?
            """,
            (new_xp, new_lvl, 1 if count_game else 0, 1 if (count_game and won) else 0, row["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO player_legend_xp (career_id, player_id, legend_name, xp, level, games_played, wins)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (career_id, player_id, leg, new_xp, new_lvl, 1 if count_game else 0, 1 if (count_game and won) else 0),
        )

    # Sync players.main_legend_xp, main_legend_level & account_level accurately (NEVER pin to MAX on user pick swaps!)
    if prow:
        if is_main_leg:
            if is_user:
                conn.execute(
                    "UPDATE players SET main_legend_xp = ?, main_legend_level = ? WHERE id = ?",
                    (new_xp, new_lvl, player_id),
                )
            else:
                conn.execute(
                    "UPDATE players SET main_legend_xp = MAX(COALESCE(main_legend_xp, 0), ?), main_legend_level = MAX(main_legend_level, ?) WHERE id = ?",
                    (new_xp, new_lvl, player_id),
                )
        elif normalize_legend(prow["secondary_legend"]) == leg:
            if is_user:
                conn.execute(
                    "UPDATE players SET secondary_legend_level = ? WHERE id = ?",
                    (new_lvl, player_id),
                )
            else:
                conn.execute(
                    "UPDATE players SET secondary_legend_level = MAX(secondary_legend_level, ?) WHERE id = ?",
                    (new_lvl, player_id),
                )
        if count_game and int(prow["account_level"] or 1) < 100 and (new_lvl > old_lvl or xp_gain >= 45):
            conn.execute(
                "UPDATE players SET account_level = MIN(100, account_level + 1) WHERE id = ?",
                (player_id,),
            )

    return {
        "legend_name": leg,
        "xp_gained": xp_gain,
        "xp": new_xp,
        "level": new_lvl,
        "is_gold_name": new_lvl >= 100,
        "leveled_up": new_lvl > old_lvl,
        "xp_into_level": into,
        "xp_to_next": span,
        "proficiency_bonus": legend_proficiency_bonus(new_lvl),
    }


def build_player_prestige_fields(
    conn: Optional[sqlite3.Connection],
    player_row: sqlite3.Row | dict,
    active_legend: Optional[str] = None,
) -> dict:
    """
    Computes authentic Brawlhalla prestige display metadata for Rankings, Matchday VS & Dashboard:
      - account_level (1..100)
      - main_legend_level (1..100) — for User, reads live player_legend_xp for active/main Legend!
      - is_gold_name (True when active/main Legend is Lv. 100 — authentic Brawlhalla Golden Name!)
      - champion_badges: {bcx_1v1, bcx_2v2, midseason_1v1, midseason_2v2}
    """
    getv = (lambda k, d=0: player_row[k] if (k in player_row.keys() and player_row[k] is not None) else d) if hasattr(player_row, "keys") else (lambda k, d=0: player_row.get(k, d) if player_row.get(k) is not None else d)
    acc_lv = max(1, min(100, int(getv("account_level", 35))))
    main_lv = max(1, min(100, int(getv("main_legend_level", 15))))
    sec_lv = max(1, min(100, int(getv("secondary_legend_level", 10))))
    main_leg = str(getv("main_legend", "Bödvar"))
    sec_leg = str(getv("secondary_legend", "Val"))
    is_user = bool(getv("is_user", 0))
    pid = getv("id", None)

    eff_leg = normalize_legend(active_legend) if active_legend else normalize_legend(main_leg)
    eff_lv = main_lv

    if is_user and conn is not None and pid is not None:
        xp_row = conn.execute(
            "SELECT level FROM player_legend_xp WHERE player_id = ? AND legend_name = ?",
            (int(pid), eff_leg),
        ).fetchone()
        if xp_row:
            eff_lv = max(1, min(100, int(xp_row[0])))
        elif eff_leg == normalize_legend(main_leg):
            eff_lv = main_lv
        else:
            eff_lv = 1
    elif active_legend and normalize_legend(active_legend) != normalize_legend(main_leg):
        if normalize_legend(active_legend) == normalize_legend(sec_leg):
            eff_lv = sec_lv
        else:
            eff_lv = max(10, min(65, sec_lv))

    badges = {
        "bcx_1v1": int(getv("bcx_titles_1v1", 0)),
        "bcx_2v2": int(getv("bcx_titles_2v2", 0)),
        "midseason_1v1": int(getv("midseason_titles_1v1", 0)),
        "midseason_2v2": int(getv("midseason_titles_2v2", 0)),
    }
    return {
        "account_level": acc_lv,
        "main_legend_level": eff_lv,
        "is_gold_name": eff_lv >= 100,
        "champion_badges": badges,
    }


def list_player_legend_xp(conn: sqlite3.Connection, player_id: int, limit: int = 12) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM player_legend_xp WHERE player_id = ? ORDER BY xp DESC LIMIT ?",
        (player_id, limit),
    ).fetchall()
    out = []
    for r in rows:
        lvl, into, span = legend_level_from_xp(int(r["xp"]))
        out.append(
            {
                "legend_name": r["legend_name"],
                "portrait_url": legend_portrait_url(r["legend_name"]),
                "xp": int(r["xp"]),
                "level": lvl,
                "xp_into_level": into,
                "xp_to_next": span,
                "progress_pct": min(100, round((into / span) * 100)),
                "games_played": int(r["games_played"]),
                "wins": int(r["wins"]),
                "proficiency_bonus": legend_proficiency_bonus(lvl),
            }
        )
    return out


# ==============================================================================
# FRACTIONAL STAT XP ENGINE (Slower Training + Ranked Low Up + Camp Medium Up)
# ==============================================================================
VALID_STATS = ("neutral", "punish", "edgeguard", "mental", "teamplay")


def award_player_stat_xp(
    conn: sqlite3.Connection,
    player_id: int,
    xp_map: dict[str, float],
) -> dict:
    """
    Adds fractional Stat XP (0..100 = +1 permanent attribute point) with realistic high-OVR diminishing returns.
    Returns {"points_gained": {stat: int}, "xp_added": {stat: float}, "new_overall": int}.
    """
    p = conn.execute(
        """
        SELECT overall, potential, neutral, punish, edgeguard, mental, teamplay,
               xp_neutral, xp_punish, xp_edgeguard, xp_mental, xp_teamplay
        FROM players WHERE id = ?
        """,
        (player_id,),
    ).fetchone()
    if not p:
        return {"points_gained": {}, "xp_added": {}, "new_overall": 70}

    ovr = int(p["overall"])
    pot = int(p["potential"] or 95)
    # Steep longevity progression curve (v0.17.0): reaching peak Potential takes ~1.5-2.5 full seasons!
    if ovr >= 95:
        diminishing = 0.08
    elif ovr >= 91:
        diminishing = 0.14
    elif ovr >= 86:
        diminishing = 0.22
    elif ovr >= 80:
        diminishing = 0.36
    elif ovr >= 74:
        diminishing = 0.54
    else:
        diminishing = 0.78

    points_gained: dict[str, int] = {}
    xp_added: dict[str, float] = {}
    stat_cap = min(99, max(ovr, pot) + 2)

    for stat, raw_xp in xp_map.items():
        if stat not in VALID_STATS or raw_xp <= 0:
            continue
        curr_val = int(p[stat])
        if curr_val >= stat_cap:
            continue
        eff_xp = round(raw_xp * diminishing, 1)
        total_xp = float(p[f"xp_{stat}"] or 0.0) + eff_xp
        pts = int(total_xp // 100.0)
        rem_xp = round(total_xp - pts * 100.0, 1)
        new_val = min(stat_cap, curr_val + pts)
        actual_pts = new_val - curr_val

        conn.execute(
            f"UPDATE players SET {stat} = ?, xp_{stat} = ? WHERE id = ?",
            (new_val, rem_xp if new_val < stat_cap else 0.0, player_id),
        )
        xp_added[stat] = eff_xp
        if actual_pts > 0:
            points_gained[stat] = actual_pts

    new_ovr = recalculate_player_overall(conn, player_id)
    return {"points_gained": points_gained, "xp_added": xp_added, "new_overall": new_ovr}
