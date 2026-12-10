"""
Long-Term Gameplay & Living World Longevity Engine (v0.17.0 Fase 2):
  1) Generation Cycle: Annual Veteran Retirements (to The Originals / Hall of Fame) & Rising Newgen Prodigies!
  2) Dynamic Rivalries & Permanent Head-to-Head (H2H) History (Matchday pressure + Profile records + Fanbase bonus)!
  3) Post-BCX Off-Season "Roster Shuffle" (Top NPC duo breakups, Superduos forming & Free-Agency bombshells)!
  4) Career Phases (Prime / Slump) & Authentic LAN Factor ("Monstro de LAN" vs Online Grinder)!
  5) Career Hall of Fame & Year-by-Year Era Timeline!
"""

from __future__ import annotations

from datetime import datetime
import json
import random
import sqlite3
from typing import Optional

from app.data.legends import LEGENDS, get_legend_info, normalize_legend
from app.data.skins import resolve_player_portrait
from app.data.top_legends import build_fallback_top5, xp_for_legend_level
from app.engine.ranks import format_tagged_name

ALL_REGIONS = ["BRZ", "US-E", "US-W", "EU", "MENA", "SAF", "SEA", "AUS", "JPN"]

NEWGEN_HANDLES_BY_REGION: dict[str, list[str]] = {
    "BRZ": [
        "KaelBR", "LukaZ", "Vexy", "Zynk", "Ryukz", "Teyz", "BielBH", "Nori", "DraxBR", "Kurox",
        "Mizu", "SoraX", "YuriZ", "FluxBR", "Hypez", "Cael", "Renzo", "ValkBR", "Lipez", "GabsBH",
        "Kiro", "ThalesZ", "MikaBR", "Zeko", "RafaX", "Dantez", "JotaBH", "KazuBR",
    ],
    "US-E": [
        "Nyxx", "Veloce", "Kestrel", "JynxNA", "Stryker", "Riven", "Zedric", "Cinder", "Koda", "Axion",
        "Sable", "VoltNA", "TristanBH", "Maverick", "Zephyr", "AidenX", "Kairo", "NolanBH",
    ],
    "US-W": [
        "CaliK", "ShiroW", "Talon", "OnyxW", "BreezeW", "ViperW", "LandonX", "JettW", "Kova", "Drift",
    ],
    "EU": [
        "SorenEU", "Fynn", "Kilian", "Valkyr", "LukasBH", "MiloEU", "Aurex", "Niklas", "ElioEU", "Ronan",
        "Zander", "EmilBH", "ViktorX", "CaspianEU", "NoaBH", "TobyEU",
    ],
    "MENA": ["TariqBH", "ZaydX", "Kareem", "RamiBH", "SamiX", "Nadir", "Faris", "OmarZ"],
    "SAF": ["Kabelo", "TiaanBH", "RouxX", "Janco", "LukaSA", "ZaneSA", "KieranSA", "MphoBH"],
    "SEA": ["HaruSEA", "RenSG", "KenjiX", "ArifBH", "DarenSEA", "Khai", "TuanBH", "ZhiX"],
    "AUS": ["Lachlan", "TazAU", "Brodie", "KobeAU", "Ryley", "CallumBH", "JettAU", "DarcyX"],
    "JPN": ["KaitoJP", "SoraJP", "RikuBH", "YukiJP", "HinataX", "RenJP", "Haruto", "TakumiBH"],
}

ARCHETYPES_POOL = ["Rushdown", "Defensive", "Edgeguard", "2v2 Setup", "All-Rounder"]


def format_lan_badge(lan_factor: int) -> dict:
    lf = max(50, min(99, int(lan_factor or 75)))
    if lf >= 90:
        return {"value": lf, "label": "Monstro de LAN", "tier": "elite", "color": "#ffd700"}
    if lf >= 82:
        return {"value": lf, "label": "Clutch Presencial", "tier": "strong", "color": "#38bdf8"}
    if lf >= 70:
        return {"value": lf, "label": "Equilibrado", "tier": "balanced", "color": "#9cb5cc"}
    return {"value": lf, "label": "Online Grinder", "tier": "online", "color": "#f97316"}


def format_career_phase(phase: Optional[str], weeks_left: int = 0) -> dict:
    p = str(phase or "normal").lower()
    if p == "prime":
        return {
            "phase": "prime",
            "label": "NO PRIME 🔥",
            "short": "PRIME",
            "color": "#ffd700",
            "weeks_left": max(0, int(weeks_left or 0)),
            "description": "Fase iluminada! +1.8 poder em série e +20% ganho de fãs.",
        }
    if p == "slump":
        return {
            "phase": "slump",
            "label": "EM SLUMP ❄️",
            "short": "SLUMP",
            "color": "#60a5fa",
            "weeks_left": max(0, int(weeks_left or 0)),
            "description": "Fase difícil (-1.4 poder). Descanse, mude o pick ou vença 2 séries para virar a chave!",
        }
    return {
        "phase": "normal",
        "label": "Estável",
        "short": "NORMAL",
        "color": "#9cb5cc",
        "weeks_left": 0,
        "description": "Ritmo competitivo normal.",
    }


# ==============================================================================
# 1. HALL OF FAME & CAREER TIMELINE
# ==============================================================================

def record_hall_of_fame_milestone(
    conn: sqlite3.Connection,
    career_id: int,
    year: int,
    event_date: str,
    category: str,
    title: str,
    subtitle: str = "",
    player_id: Optional[int] = None,
    player_name: Optional[str] = None,
    region: Optional[str] = None,
    meta_era: Optional[str] = None,
    extra: Optional[dict] = None,
    dedup_key: Optional[str] = None,
    now: Optional[str] = None,
) -> Optional[int]:
    """Inserts a permanent milestone in `career_hall_of_fame` (deduplicated safely by title/year/category)."""
    if dedup_key:
        dup = conn.execute(
            "SELECT id FROM career_hall_of_fame WHERE career_id = ? AND category = ? AND year = ? AND title = ? LIMIT 1",
            (career_id, category, year, title),
        ).fetchone()
        if dup:
            return int(dup["id"])
    ts = now or datetime.now().isoformat(timespec="seconds")
    cur = conn.execute(
        """
        INSERT INTO career_hall_of_fame (
            career_id, year, event_date, category, title, subtitle,
            player_id, player_name, region, meta_era, extra_json, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            career_id,
            int(year),
            event_date,
            category,
            title,
            subtitle,
            player_id,
            player_name,
            region,
            meta_era,
            json.dumps(extra or {}, ensure_ascii=False),
            ts,
        ),
    )
    return cur.lastrowid


def seed_initial_hall_of_fame(conn: sqlite3.Connection, career_id: int) -> None:
    """Seeds baseline Season 1 Era & career opening milestones on new or legacy careers."""
    career = conn.execute("SELECT user_player_id, region, career_date FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return
    user = conn.execute("SELECT id, name, main_legend FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    now = datetime.now().isoformat(timespec="seconds")
    if user:
        record_hall_of_fame_milestone(
            conn,
            career_id,
            year=2026,
            event_date="2026-01-05",
            category="user_milestone",
            title=f"Estreia Profissional de {user['name']} ({career['region']})",
            subtitle=f"Início da carreira competitiva jogando de {user['main_legend']} na Temporada 2026.",
            player_id=user["id"],
            player_name=user["name"],
            region=career["region"],
            meta_era="Era Brawlchemist '26 (Blasters / Sword / Spear)",
            dedup_key="debut",
            now=now,
        )
    record_hall_of_fame_milestone(
        conn,
        career_id,
        year=2026,
        event_date="2026-01-05",
        category="meta_era",
        title="Era de Abertura '26 — Blasters, Sword & Spear no Topo",
        subtitle="Meta oficial inicial calibrado pelo Brawlchemist na abertura do circuito 2026.",
        meta_era="Blasters / Sword / Chakram / Spear",
        dedup_key="meta_open_2026",
        now=now,
    )


def get_hall_of_fame_timeline(
    conn: sqlite3.Connection,
    career_id: int,
    category: Optional[str] = None,
) -> dict:
    """Returns year-by-year Hall of Fame timeline, Retired Legends wall, Official Rivalries & Newgens summary."""
    clauses = ["career_id = ?"]
    params: list = [career_id]
    if category and category != "ALL":
        clauses.append("category = ?")
        params.append(category)

    rows = conn.execute(
        f"""
        SELECT * FROM career_hall_of_fame
        WHERE {' AND '.join(clauses)}
        ORDER BY year DESC, event_date DESC, id DESC
        LIMIT 250
        """,
        params,
    ).fetchall()

    years_map: dict[int, list[dict]] = {}
    for r in rows:
        yr = int(r["year"])
        try:
            extra = json.loads(r["extra_json"] or "{}")
        except Exception:
            extra = {}
        years_map.setdefault(yr, []).append(
            {
                "id": r["id"],
                "year": yr,
                "event_date": r["event_date"],
                "category": r["category"],
                "title": r["title"],
                "subtitle": r["subtitle"],
                "player_id": r["player_id"],
                "player_name": r["player_name"],
                "region": r["region"],
                "meta_era": r["meta_era"],
                "extra": extra,
            }
        )

    timeline = [{"year": yr, "events": years_map[yr]} for yr in sorted(years_map.keys(), reverse=True)]

    # Hall of Fame Legends Wall (Retired Originals + Newly Retired Pros)
    leg_rows = conn.execute(
        """
        SELECT p.id, p.name, p.region, p.age, p.main_legend, p.equipped_skin_id, p.overall, p.earnings,
               p.titles_1v1, p.titles_2v2, p.bcx_titles_1v1, p.bcx_titles_2v2,
               p.midseason_titles_1v1, p.midseason_titles_2v2, p.lan_factor
        FROM players p
        WHERE p.career_id = ? AND p.is_retired_legend = 1
        ORDER BY (p.bcx_titles_1v1 + p.bcx_titles_2v2) DESC, p.earnings DESC
        LIMIT 30
        """,
        (career_id,),
    ).fetchall()
    legends_wall = [
        {
            "id": l["id"],
            "name": l["name"],
            "region": l["region"],
            "age": int(l["age"] or 28),
            "main_legend": l["main_legend"],
            "portrait": resolve_player_portrait(l["main_legend"], l["equipped_skin_id"]),
            "earnings": round(float(l["earnings"] or 0.0), 2),
            "total_titles": int(l["titles_1v1"] or 0) + int(l["titles_2v2"] or 0),
            "bcx_titles": int(l["bcx_titles_1v1"] or 0) + int(l["bcx_titles_2v2"] or 0),
            "midseason_titles": int(l["midseason_titles_1v1"] or 0) + int(l["midseason_titles_2v2"] or 0),
            "lan_factor": int(l["lan_factor"] or 85),
        }
        for l in leg_rows
    ]

    counts = {
        "total_events": conn.execute(
            "SELECT COUNT(*) FROM career_hall_of_fame WHERE career_id = ? AND category != 'newgen_class'",
            (career_id,),
        ).fetchone()[0],
        "retired_legends": conn.execute("SELECT COUNT(*) FROM players WHERE career_id = ? AND is_retired_legend = 1", (career_id,)).fetchone()[0],
        "official_rivalries": conn.execute("SELECT COUNT(*) FROM rivalries WHERE career_id = ? AND is_official = 1", (career_id,)).fetchone()[0],
        "hltv_ceremonies": conn.execute("SELECT COUNT(DISTINCT split_key) FROM season_awards WHERE career_id = ?", (career_id,)).fetchone()[0],
    }

    # Hide any legacy `newgen_class` rows so Regens stay genuinely secret!
    timeline_clean = [
        {"year": grp["year"], "events": [ev for ev in grp["events"] if ev["category"] != "newgen_class"]}
        for grp in timeline
    ]
    timeline_clean = [g for g in timeline_clean if g["events"]]

    return {
        "counts": counts,
        "timeline": timeline_clean,
        "legends_wall": legends_wall,
        "rivalries": list_career_rivalries(conn, career_id, only_official=False, limit=12),
    }


# ==============================================================================
# 2. GENERATION CYCLE: SCARCE SECRET REGENS & MATCHED RETIREMENTS
# ==============================================================================

STRONG_REGIONS = ("BRZ", "US-E", "US-W", "EU")     # 1 Regen every 6-month split reset (POT 87-95)
MEDIUM_REGIONS = ("MENA", "SEA")                   # 1 Regen every 12-month full season (POT max 90-91)
WEAK_REGIONS = ("AUS", "SAF", "JPN")               # 1 Regen every 12-month full season (POT max 89)


def run_split_regen_cycle(
    conn: sqlite3.Connection,
    career_id: int,
    split_key: str,
    is_full_season_reset: bool,
    iso_date: str,
    season: int,
    week: int,
    active_region: str = "BRZ",
    rng: Optional[random.Random] = None,
    now: Optional[str] = None,
) -> dict:
    """
    Scarce, realistic & secret Regen + Matched-Retirement cycle run on each 6-month Split Reset:
      - Strong regions (US-W, US-E, EU, BRZ): 1 Regen per split reset (every 6 months), POT 87..95.
      - Medium regions (MENA, SEA): 1 Regen per full season (every 12 months, Post-BCX), POT 86..91.
      - Weak regions (AUS, SAF, JPN): 1 Regen per full season (every 12 months, Post-BCX), POT 84..89.
      - Retirements are STRICTLY capped at the exact count of Regens spawned in this cycle
        (at most 1 veteran retired per region receiving a Regen — never more retirements than regens!).
      - Regens are 100% silent & natural in rankings/profiles (no spoiler tags, news or emails!).
        Players discover a Regen organically when adding them as a friend!
    """
    rng = rng or random.Random()
    ts = now or datetime.now().isoformat(timespec="seconds")
    yr = int(str(iso_date)[:4]) if str(iso_date)[:4].isdigit() else (2025 + max(1, int(season or 1)))

    # Decide which regions spawn 1 Regen in this reset + their Potential bounds
    region_plan: list[tuple[str, int, int]] = []
    for reg in STRONG_REGIONS:
        region_plan.append((reg, 87, 95))
    if is_full_season_reset:
        for reg in MEDIUM_REGIONS:
            region_plan.append((reg, 86, 91))
        for reg in WEAK_REGIONS:
            region_plan.append((reg, 84, 89))

    # Build meta-aligned legend pool for natural young picks
    from app.engine.meta_2v2 import get_career_weapon_tiers
    wt, _, _ = get_career_weapon_tiers(conn, career_id)
    tier_score = {"S": 5, "A": 4, "B": 3, "C": 2, "D": 1}
    meta_legends = sorted(
        LEGENDS,
        key=lambda lg: tier_score.get(wt.get(lg.weapon1, "B"), 3) + tier_score.get(wt.get(lg.weapon2, "B"), 3),
        reverse=True,
    )[:20]

    existing_names = {
        str(r[0]).lower()
        for r in conn.execute("SELECT name FROM players WHERE career_id = ?", (career_id,)).fetchall()
    }

    spawned_regens: list[dict] = []
    for reg, pot_min, pot_max in region_plan:
        pool_names = list(NEWGEN_HANDLES_BY_REGION.get(reg, NEWGEN_HANDLES_BY_REGION["BRZ"]))
        rng.shuffle(pool_names)
        base_handle = pool_names[0]
        handle = base_handle
        suffix = 1
        while handle.lower() in existing_names:
            handle = f"{base_handle}{str(yr)[-2:]}" if suffix == 1 else f"{base_handle}_{rng.randint(10, 99)}"
            suffix += 1
        existing_names.add(handle.lower())

        leg = rng.choice(meta_legends[:14])
        sec_cands = [
            lg for lg in meta_legends
            if lg.name != leg.name and (lg.weapon1 in (leg.weapon1, leg.weapon2) or lg.weapon2 in (leg.weapon1, leg.weapon2))
        ]
        sec_leg = rng.choice(sec_cands or meta_legends)
        age_v = rng.randint(15, 17)
        pot = rng.randint(pot_min, pot_max)
        ovr = min(pot - 4, rng.randint(71, 77))
        arch = rng.choice(ARCHETYPES_POOL)
        elo1 = rng.randint(1760, 2060)
        elo2 = max(1620, elo1 + rng.randint(-60, 40))
        elo3 = min(2020, round(1040 + ovr * 13.0))
        lan_f = rng.randint(66, 92)
        ml_lv = rng.randint(18, 38)
        ml_xp = xp_for_legend_level(ml_lv) + rng.randint(20, 120)
        top5 = build_fallback_top5(
            leg.name, ml_lv, secondary_legend=sec_leg.name,
            secondary_level=max(8, ml_lv - rng.randint(6, 14)),
            overall=ovr, seed_val=rng.randint(1000, 999999), main_xp=ml_xp,
        )

        cur = conn.execute(
            """
            INSERT INTO players (
                career_id, organization_id, brawlhalla_id, name, is_user, is_retired, is_retired_legend,
                region, main_legend, secondary_legend, weapon1, weapon2,
                archetype, overall, peak_overall, potential, elo_1v1, peak_elo_1v1, elo_2v2, peak_elo_2v2,
                elo_2v2_individual, peak_elo_2v2_individual, elo_3v3, peak_elo_3v3,
                api_tier, stats_enriched,
                neutral, punish, edgeguard, mental, teamplay, form,
                account_level, main_legend_level, secondary_legend_level, main_legend_xp, top_legends_json,
                age, is_newgen, spawned_year, career_phase, phase_weeks_left, lan_factor
            ) VALUES (?, NULL, NULL, ?, 0, 0, 0, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Diamond', 1,
                      ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, 'normal', 0, ?)
            """,
            (
                career_id, handle, reg, leg.name, sec_leg.name, leg.weapon1, leg.weapon2,
                arch, ovr, ovr, pot, elo1, elo1 + 20, elo2, elo2 + 20,
                elo2, elo2 + 15, elo3, elo3 + 10,
                max(55, min(95, ovr + rng.randint(-2, 3))),
                max(55, min(95, ovr + rng.randint(-2, 3))),
                max(55, min(95, ovr + rng.randint(-2, 3))),
                max(55, min(95, ovr + rng.randint(-2, 3))),
                max(55, min(95, ovr + rng.randint(-2, 3))),
                rng.randint(76, 88),
                rng.randint(38, 72), ml_lv, max(8, ml_lv - 8), ml_xp,
                json.dumps(top5, ensure_ascii=False, separators=(",", ":")),
                age_v, yr, lan_f,
            ),
        )
        spawned_regens.append(
            {
                "id": cur.lastrowid,
                "name": handle,
                "region": reg,
                "age": age_v,
                "overall": ovr,
                "potential": pot,
                "main_legend": leg.name,
            }
        )

    # Matched Veteran Retirements: strictly at most 1 retirement per Regen spawned (NEVER more retirements than regens!)
    max_retire = len(spawned_regens)
    user_org_ids = {
        int(r[0])
        for r in conn.execute("SELECT id FROM organizations WHERE career_id = ? AND is_user_owned = 1", (career_id,)).fetchall()
    }
    uid_row = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    uid = int(uid_row["user_player_id"]) if uid_row else -1
    protected = {uid}
    for dr in conn.execute(
        "SELECT player1_id, player2_id FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)",
        (career_id, uid, uid),
    ).fetchall():
        protected.update([int(dr["player1_id"]), int(dr["player2_id"])])
    for tr in conn.execute(
        "SELECT player1_id, player2_id, player3_id FROM trios WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?)",
        (career_id, uid, uid, uid),
    ).fetchall():
        protected.update([int(tr["player1_id"]), int(tr["player2_id"]), int(tr["player3_id"])])

    originals_org = conn.execute(
        "SELECT id FROM organizations WHERE career_id = ? AND is_originals = 1 LIMIT 1",
        (career_id,),
    ).fetchone()
    orig_org_id = int(originals_org["id"]) if originals_org else None

    retired_list: list[dict] = []
    for ng in spawned_regens:
        if len(retired_list) >= max_retire:
            break
        # Look for an aging veteran in that same region first
        vet_cands = conn.execute(
            """
            SELECT id, name, region, age, overall, COALESCE(peak_overall, overall) AS peak_ovr,
                   organization_id, main_legend, earnings,
                   titles_1v1, titles_2v2, bcx_titles_1v1, bcx_titles_2v2
            FROM players
            WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0 AND COALESCE(is_retired, 0) = 0
              AND COALESCE(brawlhalla_id, 0) != 999000777
              AND region = ? AND age >= 26 AND overall >= 76
            ORDER BY age DESC, RANDOM()
            LIMIT 8
            """,
            (career_id, ng["region"]),
        ).fetchall()
        for v in vet_cands:
            if int(v["id"]) in protected:
                continue
            if v["organization_id"] is not None and int(v["organization_id"]) in user_org_ids:
                continue
            retire_prob = 0.65 if int(v["age"]) >= 29 else (0.42 if int(v["age"]) >= 27 else 0.24)
            if rng.random() > retire_prob:
                continue
            # STRICT Legends Rule: ONLY players who reached 95+ OVR in their career enter Legends / The Originals!
            career_peak_ovr = max(int(v["overall"] or 0), int(v["peak_ovr"] or 0))
            qualifies_as_legend = career_peak_ovr >= 95
            if qualifies_as_legend:
                conn.execute(
                    """
                    UPDATE players
                    SET is_retired = 1,
                        is_retired_legend = 1,
                        organization_id = COALESCE(?, organization_id),
                        peak_overall = MAX(COALESCE(peak_overall, 0), ?),
                        overall = MIN(overall, 72),
                        career_phase = 'normal',
                        phase_weeks_left = 0
                    WHERE id = ?
                    """,
                    (orig_org_id, career_peak_ovr, v["id"]),
                )
            else:
                conn.execute(
                    """
                    UPDATE players
                    SET is_retired = 1,
                        is_retired_legend = 0,
                        organization_id = NULL,
                        peak_overall = MAX(COALESCE(peak_overall, 0), ?),
                        overall = MIN(overall, 72),
                        career_phase = 'normal',
                        phase_weeks_left = 0
                    WHERE id = ?
                    """,
                    (career_peak_ovr, v["id"]),
                )
            conn.execute(
                "UPDATE duos SET is_active = 0 WHERE career_id = ? AND (player1_id = ? OR player2_id = ?)",
                (career_id, v["id"], v["id"]),
            )
            conn.execute(
                "UPDATE trios SET is_active = 0 WHERE career_id = ? AND (player1_id = ? OR player2_id = ? OR player3_id = ?)",
                (career_id, v["id"], v["id"], v["id"]),
            )
            retired_list.append({**dict(v), "qualified_for_legends": qualifies_as_legend, "peak_overall": career_peak_ovr})
            protected.add(int(v["id"]))
            if qualifies_as_legend:
                record_hall_of_fame_milestone(
                    conn,
                    career_id,
                    year=yr,
                    event_date=iso_date,
                    category="retirement",
                    title=f"Aposentadoria Lendária: {v['name']} ({v['region']})",
                    subtitle=f"Encerra a carreira competitiva aos {v['age']} anos (Peak OVR {career_peak_ovr} • {v['main_legend']} • USD {round(float(v['earnings'] or 0)):,} em prêmios) e entra para a aba Legends!",
                    player_id=v["id"],
                    player_name=v["name"],
                    region=v["region"],
                    dedup_key=f"ret_{v['id']}",
                    now=ts,
                )
            break

    return {
        "split_key": split_key,
        "year": yr,
        "is_full_season_reset": is_full_season_reset,
        "regens_spawned": len(spawned_regens),
        "regens": spawned_regens,
        "retired_count": len(retired_list),
        "retired": [v["name"] for v in retired_list],
    }


def run_annual_generation_cycle(
    conn: sqlite3.Connection,
    career_id: int,
    new_year: int,
    iso_date: str,
    season: int,
    week: int,
    active_region: str = "BRZ",
    rng: Optional[random.Random] = None,
    now: Optional[str] = None,
) -> dict:
    """
    Runs once per new competitive year (Jan 1 rollover):
      - Ages EVERY player in the world by +1 year.
      - (Regens & matched retirements now trigger cleanly & sparsely on each 6-month Split Reset!)
    """
    c_row = conn.execute("SELECT last_generation_year FROM careers WHERE id = ?", (career_id,)).fetchone()
    if c_row and c_row["last_generation_year"] is not None and int(c_row["last_generation_year"]) >= int(new_year):
        return {"already_ran": True, "year": new_year}

    conn.execute("UPDATE players SET age = age + 1 WHERE career_id = ?", (career_id,))
    conn.execute("UPDATE careers SET last_generation_year = ? WHERE id = ?", (new_year, career_id))
    return {"year": new_year, "aged": True}


# ==============================================================================
# 3. POST-BCX OFF-SEASON ROSTER SHUFFLE
# ==============================================================================

def run_post_bcx_roster_shuffle(
    conn: sqlite3.Connection,
    career_id: int,
    year: int,
    iso_date: str,
    season: int,
    week: int,
    active_region: str = "BRZ",
    rng: Optional[random.Random] = None,
    now: Optional[str] = None,
) -> dict:
    """
    Post-BCX Roster Shuffle Window (fires late Nov each year!):
      - Breaks up 6-8 disappointed top NPC 2v2 duos (never user's duos or active ORG trials!).
      - Forms 4-7 blockbuster Superduos among freed regional stars!
      - Drops 3-5 elite NPC pros (OVR >= 84) from Tier 2/3 NPC ORGs into Free Agency for market drama!
    """
    rng = rng or random.Random()
    ts = now or datetime.now().isoformat(timespec="seconds")

    c_row = conn.execute("SELECT last_shuffle_year FROM careers WHERE id = ?", (career_id,)).fetchone()
    if c_row and c_row["last_shuffle_year"] is not None and int(c_row["last_shuffle_year"]) >= int(year):
        return {"already_ran": True, "year": year}

    # 1. Split ~6-8 active top NPC duos (prioritize user's active server + top global stars)
    trial_duo_ids = {
        int(r[0])
        for r in conn.execute("SELECT duo_id FROM org_duo_trials WHERE career_id = ? AND status = 'trial'", (career_id,)).fetchall()
    }
    npc_duos = conn.execute(
        """
        SELECT d.id, d.player1_id, d.player2_id, d.region, d.team_name, d.elo_2v2, d.chemistry,
               p1.name AS p1_name, p1.overall AS o1, p1.elo_2v2_individual AS e1,
               p2.name AS p2_name, p2.overall AS o2, p2.elo_2v2_individual AS e2
        FROM duos d
        JOIN players p1 ON p1.id = d.player1_id
        JOIN players p2 ON p2.id = d.player2_id
        WHERE d.career_id = ? AND d.is_active = 1
          AND p1.is_user = 0 AND p2.is_user = 0
          AND (p1.overall >= 82 OR p2.overall >= 82)
        ORDER BY CASE WHEN d.region = ? THEN 0 ELSE 1 END, d.chemistry ASC, RANDOM()
        LIMIT 26
        """,
        (career_id, active_region),
    ).fetchall()

    split_duos: list[str] = []
    freed_by_region: dict[str, list[dict]] = {}
    for d in npc_duos:
        if len(split_duos) >= 8:
            break
        if int(d["id"]) in trial_duo_ids:
            continue
        if rng.random() > 0.45:
            continue
        conn.execute("UPDATE duos SET is_active = 0 WHERE id = ?", (d["id"],))
        split_duos.append(d["team_name"])
        reg = d["region"]
        freed_by_region.setdefault(reg, []).append({"id": int(d["player1_id"]), "name": d["p1_name"], "ovr": int(d["o1"]), "elo": int(d["e1"] or d["elo_2v2"])})
        freed_by_region.setdefault(reg, []).append({"id": int(d["player2_id"]), "name": d["p2_name"], "ovr": int(d["o2"]), "elo": int(d["e2"] or d["elo_2v2"])})

    # 2. Form fresh Superduos from freed stars (avoiding identical old pairings!)
    superduos_formed: list[str] = []
    for reg, pool in freed_by_region.items():
        # Deduplicate & shuffle with OVR weighting
        uniq = {p["id"]: p for p in pool}
        stars = sorted(uniq.values(), key=lambda x: x["ovr"] + rng.uniform(-3.0, 3.0), reverse=True)
        for i in range(0, len(stars) - 1, 2):
            a, b = stars[i], stars[i + 1]
            # Check if they were already paired before
            prev = conn.execute(
                "SELECT id FROM duos WHERE career_id = ? AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?)) LIMIT 1",
                (career_id, a["id"], b["id"], b["id"], a["id"]),
            ).fetchone()
            if prev:
                continue
            avg_e = max(1450, round((a["elo"] + b["elo"]) / 2.0))
            chem = rng.randint(68, 82)
            t_name = f"{a['name']} & {b['name']}"
            conn.execute(
                """
                INSERT INTO duos (
                    career_id, player1_id, player2_id, team_name, region,
                    chemistry, elo_2v2, peak_elo_2v2, md10_games, md10_completed,
                    wins, losses, is_camp_duo, is_active, formed_week
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 10, 1, 0, 0, 1, 1, ?)
                """,
                (career_id, a["id"], b["id"], t_name, reg, chem, avg_e, avg_e, week),
            )
            superduos_formed.append(f"{t_name} ({reg})")

    # 3. Free Agency Bombshells (3-5 stars leave Tier 2/3 NPC ORGs -> available for your ORG!)
    org_leavers = conn.execute(
        """
        SELECT p.id, p.name, p.region, p.overall, o.name AS old_org
        FROM players p
        JOIN organizations o ON o.id = p.organization_id
        WHERE p.career_id = ? AND p.is_user = 0 AND p.is_retired_legend = 0 AND COALESCE(p.is_retired, 0) = 0
          AND o.is_user_owned = 0 AND o.is_originals = 0 AND o.tier >= 2
          AND p.overall >= 84
        ORDER BY CASE WHEN p.region = ? THEN 0 ELSE 1 END, RANDOM()
        LIMIT 5
        """,
        (career_id, active_region),
    ).fetchall()
    freed_agents: list[str] = []
    for fa in org_leavers:
        conn.execute("UPDATE players SET organization_id = NULL WHERE id = ?", (fa["id"],))
        freed_agents.append(f"{fa['name']} ({fa['overall']} OVR • ex-{fa['old_org']})")

    conn.execute("UPDATE careers SET last_shuffle_year = ? WHERE id = ?", (year, career_id))

    sd_txt = ", ".join(superduos_formed[:4]) if superduos_formed else "Novas parcerias em negociação"
    fa_txt = ", ".join(freed_agents[:4]) if freed_agents else "Mercado aberto"

    record_hall_of_fame_milestone(
        conn,
        career_id,
        year=year,
        event_date=iso_date,
        category="roster_shuffle",
        title=f"Roster Shuffle Pós-BCX '{str(year)[-2:]} — Janela de Superduplas",
        subtitle=f"{len(split_duos)} duplas desfeitas, {len(superduos_formed)} superduplas formadas ({sd_txt}). Free Agents: {fa_txt}.",
        dedup_key=f"shuffle_{year}",
        now=ts,
    )

    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'SHUFFLE', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"ROSTER SHUFFLE PÓS-BCX {year}: Superduplas formadas e estrelas livres no mercado!",
            f"Novas Superduplas: {sd_txt}. Estrelas agora Free Agents (disponíveis para sua ORG!): {fa_txt}.",
            ts,
        ),
    )
    conn.execute(
        """
        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
        VALUES (?, ?, ?, ?, 'news', ?, ?, '{}', 'unread', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"Janela de Roster Shuffle Pós-BCX {year} Aberta!",
            (
                f"A off-season pós-BCX pegou fogo em todas as regiões!\n\n"
                f"• Duplas encerradas: {len(split_duos)}\n"
                f"• Novas Superduplas 2v2: {sd_txt}\n"
                f"• Estrelas agora Free Agents (sem multa de transferência!): {fa_txt}\n\n"
                f"Aproveite a aba ORG e o Duo 2v2 para tentar novas contratações ou parcerias!"
            ),
            ts,
        ),
    )
    return {
        "year": year,
        "duos_split": len(split_duos),
        "superduos_formed": superduos_formed,
        "freed_agents": freed_agents,
    }


# ==============================================================================
# 4. DYNAMIC RIVALRIES & PERMANENT HEAD-TO-HEAD (H2H)
# ==============================================================================

def _pick_rivalry_title(camp_meetings: int, decisive_meetings: int, user_wins: int, opp_wins: int, mode: str) -> str:
    if decisive_meetings >= 3:
        return "Clássico da Grande Final" if mode == "1v1" else "Clássico 2v2 de Palco"
    if abs(user_wins - opp_wins) <= 1 and (user_wins + opp_wins) >= 4:
        return "Rivalidade Equilibrada"
    if opp_wins > user_wins:
        return "Pedra no Sapato"
    if camp_meetings >= 3:
        return "Inimigo de Chave"
    return "Rivalidade da Ladder"


def record_rivalry_meeting(
    conn: sqlite3.Connection,
    career_id: int,
    opponent_id: int,
    mode: str,
    user_won: bool,
    is_camp: bool,
    is_decisive: bool,
    iso_date: str,
    season: int,
    week: int,
    now: Optional[str] = None,
) -> dict:
    """Tracks User vs Opponent meetings EXCLUSIVELY in Tournaments (Camps) and organically births Official Rivalries!"""
    m_key = "2v2" if mode == "2v2" else "1v1"
    if not is_camp:
        return {
            "opponent_id": opponent_id,
            "opponent_name": "",
            "mode": m_key,
            "meetings_total": 0,
            "user_wins": 0,
            "opp_wins": 0,
            "intensity": 0,
            "is_official": False,
            "newly_official": False,
            "rivalry_title": None,
            "skipped_ranked": True,
        }
    ts = now or datetime.now().isoformat(timespec="seconds")
    row = conn.execute(
        "SELECT * FROM rivalries WHERE career_id = ? AND opponent_id = ? AND mode = ?",
        (career_id, opponent_id, m_key),
    ).fetchone()

    int_gain = 32 if is_decisive else 22
    was_official = bool(row["is_official"]) if row else False

    if row:
        m_tot = int(row["meetings_total"]) + 1
        m_camp = int(row["camp_meetings"]) + 1
        m_dec = int(row["decisive_meetings"]) + (1 if is_decisive else 0)
        u_w = int(row["user_wins"]) + (1 if user_won else 0)
        o_w = int(row["opp_wins"]) + (0 if user_won else 1)
        intens = min(100, int(row["intensity"]) + int_gain)
    else:
        m_tot = 1
        m_camp = 1
        m_dec = 1 if is_decisive else 0
        u_w = 1 if user_won else 0
        o_w = 0 if user_won else 1
        intens = min(100, int_gain)

    is_off = was_official or (m_dec >= 3) or (m_camp >= 3)
    r_title = _pick_rivalry_title(m_camp, m_dec, u_w, o_w, m_key) if is_off else None

    if row:
        conn.execute(
            """
            UPDATE rivalries
            SET meetings_total = ?, camp_meetings = ?, decisive_meetings = ?,
                user_wins = ?, opp_wins = ?, intensity = ?,
                is_official = ?, rivalry_title = ?, last_meeting_date = ?
            WHERE id = ?
            """,
            (m_tot, m_camp, m_dec, u_w, o_w, intens, int(is_off), r_title, iso_date, row["id"]),
        )
    else:
        conn.execute(
            """
            INSERT INTO rivalries (
                career_id, opponent_id, mode, meetings_total, camp_meetings, decisive_meetings,
                user_wins, opp_wins, intensity, is_official, rivalry_title, last_meeting_date, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (career_id, opponent_id, m_key, m_tot, m_camp, m_dec, u_w, o_w, intens, int(is_off), r_title, iso_date, ts),
        )

    newly_official = is_off and not was_official
    opp = conn.execute("SELECT name, region FROM players WHERE id = ?", (opponent_id,)).fetchone()
    opp_name = opp["name"] if opp else "Rival"

    if newly_official:
        conn.execute(
            """
            INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'RIVALIDADE', ?)
            """,
            (
                career_id, season, week, iso_date,
                f"NOVA RIVALIDADE OFICIAL ({m_key.upper()}): Você vs {opp_name} — {r_title}!",
                f"Após {m_tot} confrontos (H2H {u_w}–{o_w}), o duelo contra {opp_name} virou rivalidade oficial! Vitórias em Camps agora dão +25% de Fãs e pressão mental extra.",
                ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, 'news', ?, ?, '{}', 'unread', ?)
            """,
            (
                career_id, season, week, iso_date,
                f"🔥 Nova Rivalidade Oficial: vs {opp_name}!",
                f"Seus confrontos repetidos contra {opp_name} ({m_key.upper()} • H2H {u_w}V–{o_w}D) incendiaram a comunidade! "
                f"Agora essa é uma Rivalidade Oficial ('{r_title}') — toda série contra {opp_name} terá pressão clutch de Mental e bônus de Fãs/Reputação ao vencer em torneios!",
                ts,
            ),
        )

    return {
        "opponent_id": opponent_id,
        "opponent_name": opp_name,
        "mode": m_key,
        "meetings_total": m_tot,
        "user_wins": u_w,
        "opp_wins": o_w,
        "intensity": intens,
        "is_official": is_off,
        "newly_official": newly_official,
        "rivalry_title": r_title,
    }


def get_rivalry_info(
    conn: sqlite3.Connection,
    career_id: int,
    opponent_id: int,
    mode: Optional[str] = None,
) -> Optional[dict]:
    if mode:
        m_key = "2v2" if mode == "2v2" else "1v1"
        r = conn.execute(
            "SELECT * FROM rivalries WHERE career_id = ? AND opponent_id = ? AND mode = ? LIMIT 1",
            (career_id, opponent_id, m_key),
        ).fetchone()
    else:
        r = conn.execute(
            "SELECT * FROM rivalries WHERE career_id = ? AND opponent_id = ? ORDER BY is_official DESC, meetings_total DESC LIMIT 1",
            (career_id, opponent_id),
        ).fetchone()
    if not r:
        return None
    return {
        "opponent_id": int(r["opponent_id"]),
        "mode": r["mode"],
        "meetings_total": int(r["meetings_total"]),
        "camp_meetings": int(r["camp_meetings"]),
        "decisive_meetings": int(r["decisive_meetings"]),
        "user_wins": int(r["user_wins"]),
        "opp_wins": int(r["opp_wins"]),
        "intensity": int(r["intensity"]),
        "is_official": bool(r["is_official"]),
        "rivalry_title": r["rivalry_title"],
        "last_meeting_date": r["last_meeting_date"],
    }


def list_career_rivalries(
    conn: sqlite3.Connection,
    career_id: int,
    only_official: bool = False,
    limit: int = 12,
) -> list[dict]:
    where = "r.career_id = ?" + (" AND r.is_official = 1" if only_official else "")
    rows = conn.execute(
        f"""
        SELECT r.*, p.name, p.region, p.overall, p.main_legend, p.equipped_skin_id,
               o.name AS org_name, o.tag AS org_tag
        FROM rivalries r
        JOIN players p ON p.id = r.opponent_id
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE {where}
        ORDER BY r.is_official DESC, r.intensity DESC, r.meetings_total DESC
        LIMIT ?
        """,
        (career_id, limit),
    ).fetchall()
    return [
        {
            "opponent_id": int(r["opponent_id"]),
            "name": r["name"],
            "tagged_name": format_tagged_name(r["name"], r["org_name"], r["org_tag"]),
            "region": r["region"],
            "overall": int(r["overall"]),
            "main_legend": r["main_legend"],
            "portrait": resolve_player_portrait(r["main_legend"], r["equipped_skin_id"]),
            "mode": r["mode"],
            "meetings_total": int(r["meetings_total"]),
            "camp_meetings": int(r["camp_meetings"]),
            "user_wins": int(r["user_wins"]),
            "opp_wins": int(r["opp_wins"]),
            "intensity": int(r["intensity"]),
            "is_official": bool(r["is_official"]),
            "rivalry_title": r["rivalry_title"] or "Histórico H2H",
            "last_meeting_date": r["last_meeting_date"],
        }
        for r in rows
    ]


# ==============================================================================
# 5. WEEKLY CAREER PHASES (PRIME / SLUMP) & LAN FACTOR GROWTH
# ==============================================================================

def tick_weekly_career_phases(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    iso_date: str,
    rng: Optional[random.Random] = None,
    now: Optional[str] = None,
) -> dict:
    """Weekly Monday countdown & organic Prime/Slump arcs for top NPCs and User."""
    rng = rng or random.Random()
    ts = now or datetime.now().isoformat(timespec="seconds")

    # 1. Count down active phases and restore expired ones to 'normal'
    conn.execute(
        """
        UPDATE players
        SET phase_weeks_left = MAX(0, phase_weeks_left - 1),
            career_phase = CASE WHEN phase_weeks_left <= 1 THEN 'normal' ELSE career_phase END
        WHERE career_id = ? AND career_phase != 'normal'
        """,
        (career_id,),
    )

    # 2. Transition some top active NPCs into Prime or Slump based on current Form
    cands = conn.execute(
        """
        SELECT id, name, region, overall, form
        FROM players
        WHERE career_id = ? AND is_user = 0 AND is_retired_legend = 0
          AND overall >= 82 AND career_phase = 'normal'
          AND (form >= 88 OR form <= 56)
        ORDER BY RANDOM() LIMIT 30
        """,
        (career_id,),
    ).fetchall()
    entered_prime = 0
    entered_slump = 0
    for p in cands:
        fm = int(p["form"] or 75)
        if fm >= 88 and rng.random() < 0.35:
            wks = rng.randint(4, 7)
            conn.execute("UPDATE players SET career_phase = 'prime', phase_weeks_left = ? WHERE id = ?", (wks, p["id"]))
            entered_prime += 1
        elif fm <= 56 and rng.random() < 0.32:
            wks = rng.randint(3, 5)
            conn.execute("UPDATE players SET career_phase = 'slump', phase_weeks_left = ? WHERE id = ?", (wks, p["id"]))
            entered_slump += 1

    return {"entered_prime": entered_prime, "entered_slump": entered_slump}


def update_user_career_phase_after_match(
    conn: sqlite3.Connection,
    career_id: int,
    user_id: int,
    user_won: bool,
    is_camp_title: bool = False,
) -> Optional[str]:
    """Updates the user's Prime/Slump career phase organically based on big wins or rough skids."""
    u = conn.execute("SELECT form, career_phase, phase_weeks_left FROM players WHERE id = ?", (user_id,)).fetchone()
    if not u:
        return None
    cur_phase = str(u["career_phase"] or "normal")
    fm = int(u["form"] or 75)

    # Camp Title or hot Form >= 93 -> NO PRIME!
    if is_camp_title or (user_won and fm >= 93 and cur_phase != "prime"):
        conn.execute("UPDATE players SET career_phase = 'prime', phase_weeks_left = 4 WHERE id = ?", (user_id,))
        return "prime"

    # Winning while in Slump with recovering form breaks the Slump!
    if user_won and cur_phase == "slump" and fm >= 64:
        conn.execute("UPDATE players SET career_phase = 'normal', phase_weeks_left = 0 WHERE id = ?", (user_id,))
        return "recovered"

    # Rough skid (Form <= 50 after loss) -> EM SLUMP!
    if not user_won and fm <= 50 and cur_phase == "normal":
        conn.execute("UPDATE players SET career_phase = 'slump', phase_weeks_left = 3 WHERE id = ?", (user_id,))
        return "slump"

    return None
