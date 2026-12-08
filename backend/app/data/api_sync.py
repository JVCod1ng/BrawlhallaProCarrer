"""
Official Brawlhalla v1 API Synchronizer — 5,000 Players + 250 Real 2v2 Teams per Region!
(45,000+ real live players & ~2,250 real 2v2 teams across ALL 9 official Brawlhalla servers!)

Features:
  - Resumable per-region checkpoint files in data/sync_regions/{REGION}.json
  - Per region: Top 3,600 (pages 1..360) + ~1,400 sampled across Platinum, Gold, and Silver
  - Real 2v2 teams (25 pages = 250 teams/region) with real rating, peak, wins, losses, tier!
  - Uses 2026 Regional PR Overall calibration (pr_2026.py) — no more inflated outdated Overalls!
  - Merges curated Orgs (incl. IRIS, Kingdom Allegiance, M30W, Divine Gate, SiB, Legion, Primal,
    deus machina, p2 Esports) + The Originals retired legends!
  - Writes updated master_rankings.json incrementally after EVERY region completes!
"""

import asyncio
from datetime import datetime
import json
from pathlib import Path
import random
import sys
from typing import Optional

import httpx

if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from app.config import DATA_DIR, resolve_data_read_path
from app.data.legends import LEGENDS, hero_id_to_legend_name, normalize_legend
from app.data.pr_2026 import PR_2026_PROFILES, compute_pr_calibrated_overall, match_pr_profile
from app.data.real_players import REAL_PLAYERS, overall_to_elo

MASTER_CACHE_PATH = DATA_DIR / "master_rankings.json"
REGIONS_CACHE_DIR = DATA_DIR / "sync_regions"

API_BASE = "https://api.brawlhalla.com/v1"

API_TO_APP_REGION: dict[str, str] = {
    "BRZ": "BRZ",
    "US-E": "US-E",
    "US-W": "US-W",
    "EU": "EU",
    "SEA": "SEA",
    "AUS": "AUS",
    "JPN": "JPN",
    "SA": "SAF",
    "ME": "MENA",
}

ORG_TAG_MAP: dict[str, str] = {
    "M30W Esports": "M30W",
    "Kingdom Allegiance": "KD",
    "Divine Gate": "DG",
    "SiB": "SiB",
    "IRIS": "IRIS",
    "Legion Esports": "LGN",
    "Primal": "PRML",
    "deus machina": "ex",
    "The Originals": "Legends",
    "p2 Esports": "p2",
    "Valhalla South": "VS",
    "Apex Rift Gaming": "ARX",
    "Oasis Gaming": "OAS",
    "Sakura Strike": "SKR",
}

TAG_TO_ORG_NAME: dict[str, str] = {
    "m30w": "M30W Esports",
    "kd": "Kingdom Allegiance",
    "dg": "Divine Gate",
    "sib": "SiB",
    "iris": "IRIS",
    "lgn": "Legion Esports",
    "prml": "Primal",
    "ex": "deus machina",
    "p2": "p2 Esports",
}


def get_org_tag(org_name: Optional[str]) -> str:
    if not org_name:
        return ""
    for k, v in ORG_TAG_MAP.items():
        if k.lower() == org_name.strip().lower():
            return v
    return org_name[:4].upper()


def detect_org_from_username(username: str) -> Optional[str]:
    if "|" in username:
        prefix = username.split("|", 1)[0].strip().lower()
        if prefix in TAG_TO_ORG_NAME:
            return TAG_TO_ORG_NAME[prefix]
    return None


async def _fetch_json(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    url: str,
    retries: int = 5,
) -> Optional[dict]:
    for attempt in range(retries):
        async with sem:
            await asyncio.sleep(0.065)
            try:
                r = await client.get(url, timeout=15.0)
                if r.status_code == 200:
                    return r.json()
                if r.status_code in (429, 500, 502, 503, 504):
                    await asyncio.sleep(min(14.0, 1.4 * (2 ** attempt)))
                    continue
                return None
            except Exception:
                await asyncio.sleep(0.8 * (attempt + 1))
    return None


async def _find_rating_page(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    api_region: str,
    total_pages: int,
    target_elo: int,
    lo: int,
    hi: int,
) -> int:
    low, high = max(1, lo), max(lo, min(total_pages, hi))
    best = low
    for _ in range(5):
        if low > high:
            break
        mid = (low + high) // 2
        data = await _fetch_json(
            client, sem, f"{API_BASE}/leaderboard/ranked?game_mode=1v1&region={api_region}&page={mid}"
        )
        if not data or not data.get("rankings"):
            high = mid - 1
            continue
        mid_rating = data["rankings"][0].get("rating", 1200)
        best = mid
        if mid_rating > target_elo:
            low = mid + 1
        else:
            high = mid - 1
    return best


async def sync_region_1v1(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    api_region: str,
    top_count: int = 3600,
    random_low_count: int = 1400,
) -> list[dict]:
    app_region = API_TO_APP_REGION[api_region]
    first = await _fetch_json(
        client, sem, f"{API_BASE}/leaderboard/ranked?game_mode=1v1&region={api_region}&page=1"
    )
    if not first or not first.get("rankings"):
        return []

    total_pages = int(first.get("total_pages") or 100)
    # Keep enough room in smaller regions (like JPN with ~703 pages) so we STILL grab 140 low-elo pages!
    band_pages = max(1, random_low_count // 10)
    top_pages = min(max(1, total_pages - band_pages - 5), max(1, top_count // 10))

    pages_to_fetch: set[int] = set(range(2, top_pages + 1))
    rng = random.Random(f"valhalla-5k-{api_region}")

    if total_pages > top_pages + 10:
        p_plat = await _find_rating_page(client, sem, api_region, total_pages, 1980, top_pages + 1, total_pages)
        p_gold = await _find_rating_page(client, sem, api_region, total_pages, 1675, p_plat, total_pages)
        p_silver = await _find_rating_page(client, sem, api_region, total_pages, 1385, p_gold, total_pages)
        p_end = await _find_rating_page(client, sem, api_region, total_pages, 1140, p_silver, total_pages)

        def pick_band(a: int, b: int, count: int) -> list[int]:
            lo_p = max(top_pages + 1, min(a, b))
            hi_p = min(total_pages, max(a, b))
            if hi_p <= lo_p:
                return []
            avail = list(range(lo_p, hi_p + 1))
            return rng.sample(avail, min(count, len(avail)))

        n_plat = round(band_pages * 0.36)
        n_gold = round(band_pages * 0.36)
        n_silver = band_pages - n_plat - n_gold

        sampled = (
            pick_band(p_plat, max(p_plat + 8, p_gold), n_plat)
            + pick_band(p_gold, max(p_gold + 8, p_silver), n_gold)
            + pick_band(p_silver, max(p_silver + 8, p_end), n_silver)
        )
        for p in sampled:
            pages_to_fetch.add(p)

        # Top up to target ~500 total pages if any band was narrow (e.g. smaller region)
        target_total_pages = min(total_pages, (top_count + random_low_count) // 10)
        if len(pages_to_fetch) + 1 < target_total_pages:
            extra_pool = [p for p in range(top_pages + 1, total_pages + 1) if p not in pages_to_fetch]
            need = target_total_pages - (len(pages_to_fetch) + 1)
            for p in rng.sample(extra_pool, min(need, len(extra_pool))):
                pages_to_fetch.add(p)

    # Fetch in chunks of 60 pages so memory & connections stay ultra-smooth
    sorted_pages = sorted(pages_to_fetch)
    all_entries = list(first["rankings"])
    for i in range(0, len(sorted_pages), 60):
        chunk = sorted_pages[i : i + 60]
        res_list = await asyncio.gather(
            *[
                _fetch_json(client, sem, f"{API_BASE}/leaderboard/ranked?game_mode=1v1&region={api_region}&page={pg}")
                for pg in chunk
            ]
        )
        for res in res_list:
            if res and res.get("rankings"):
                all_entries.extend(res["rankings"])

    seen_ids: set[int] = set()
    players_out: list[dict] = []
    legend_names = [leg.name for leg in LEGENDS]

    for item in all_entries:
        plist = item.get("players") or []
        if not plist:
            continue
        pinfo = plist[0]
        bh_id = int(pinfo["id"])
        if bh_id in seen_ids:
            continue
        seen_ids.add(bh_id)

        uname = (pinfo.get("username") or f"Player_{bh_id}").strip()
        rating = int(item.get("rating") or 1200)
        peak = int(item.get("best_rating") or rating)
        wins = int(item.get("wins") or 0)
        losses = int(item.get("losses") or 0)
        tier = str(item.get("tier") or "")
        rank = int(item.get("rank") or 9999)

        ovr, pot, pr_prof = compute_pr_calibrated_overall(
            uname, app_region, rating, peak, wins, losses, rank, tier, rng=rng, brawlhalla_id=bh_id
        )
        default_leg = pr_prof.main_legend if pr_prof else legend_names[bh_id % len(legend_names)]
        org = (pr_prof.org if pr_prof and pr_prof.org else None) or detect_org_from_username(uname)

        players_out.append(
            {
                "brawlhalla_id": bh_id,
                "name": uname,
                "region": app_region,
                "rating": rating,
                "peak_rating": peak,
                "wins": wins,
                "losses": losses,
                "tier": tier,
                "region_rank": rank,
                "overall": ovr,
                "potential": pot,
                "main_legend": default_leg,
                "secondary_legend": None,
                "org": org,
                "is_retired_legend": False,
                "stats_enriched": bool(pr_prof),
            }
        )

    return players_out


async def sync_region_2v2(
    client: httpx.AsyncClient,
    sem: asyncio.Semaphore,
    api_region: str,
    pages: int = 25,
) -> list[dict]:
    app_region = API_TO_APP_REGION[api_region]
    tasks = [
        _fetch_json(client, sem, f"{API_BASE}/leaderboard/ranked?game_mode=2v2&region={api_region}&page={pg}")
        for pg in range(1, pages + 1)
    ]
    results = await asyncio.gather(*tasks)
    teams: list[dict] = []
    seen: set[tuple[int, int]] = set()
    for res in results:
        if not res or not res.get("rankings"):
            continue
        for item in res["rankings"]:
            plist = item.get("players") or []
            if len(plist) < 2:
                continue
            id1, id2 = int(plist[0]["id"]), int(plist[1]["id"])
            pair = (min(id1, id2), max(id1, id2))
            if pair in seen:
                continue
            seen.add(pair)
            teams.append(
                {
                    "region": app_region,
                    "p1_id": id1,
                    "p1_name": (plist[0].get("username") or f"P{id1}").strip(),
                    "p2_id": id2,
                    "p2_name": (plist[1].get("username") or f"P{id2}").strip(),
                    "rating": int(item.get("rating") or 1700),
                    "peak_rating": int(item.get("best_rating") or item.get("rating") or 1700),
                    "wins": int(item.get("wins") or 0),
                    "losses": int(item.get("losses") or 0),
                    "tier": str(item.get("tier") or ""),
                }
            )
    return teams


async def enrich_player_stats_live(
    client: httpx.AsyncClient, sem: asyncio.Semaphore, bh_id: int
) -> Optional[dict]:
    data = await _fetch_json(client, sem, f"{API_BASE}/player/stats?brawlhalla_id={bh_id}")
    if not data or not data.get("legends"):
        return None
    legs = sorted(data["legends"], key=lambda x: (x.get("games", 0), x.get("wins", 0)), reverse=True)
    if not legs:
        return None
    main_name = hero_id_to_legend_name(int(legs[0].get("legend_id", 3)))
    sec_name = hero_id_to_legend_name(int(legs[1].get("legend_id", 30))) if len(legs) > 1 else main_name
    if main_name.startswith("Legend #"):
        main_name = "Bödvar"
    if sec_name.startswith("Legend #"):
        sec_name = main_name
    return {"brawlhalla_id": bh_id, "main_legend": main_name, "secondary_legend": sec_name}


def fetch_single_player_legend_sync(bh_id: int) -> Optional[tuple[str, str]]:
    try:
        r = httpx.get(f"{API_BASE}/player/stats?brawlhalla_id={bh_id}", timeout=4.0)
        if r.status_code != 200:
            return None
        data = r.json()
        legs = sorted(data.get("legends") or [], key=lambda x: x.get("games", 0), reverse=True)
        if not legs:
            return None
        m = hero_id_to_legend_name(int(legs[0]["legend_id"]))
        s = hero_id_to_legend_name(int(legs[1]["legend_id"])) if len(legs) > 1 else m
        if m.startswith("Legend #"):
            return None
        return m, (m if s.startswith("Legend #") else s)
    except Exception:
        return None


def _compile_master_from_region_files(region_data: dict[str, dict]) -> dict:
    """Merges all synced regions + 2026 PR profiles + curated orgs + The Originals into master_rankings.json."""
    all_players: list[dict] = []
    all_teams_2v2: list[dict] = []
    region_counts: dict[str, int] = {}

    for app_reg, blob in region_data.items():
        plist = blob.get("players", [])
        tlist = blob.get("teams_2v2", [])
        all_players.extend(plist)
        all_teams_2v2.extend(tlist)
        region_counts[app_reg] = len(plist)

    # Index players by lowercase name AND brawlhalla_id
    by_name_lower: dict[str, dict] = {}
    for p in all_players:
        key = p["name"].lower().strip()
        if key not in by_name_lower or p["rating"] > by_name_lower[key]["rating"]:
            by_name_lower[key] = p
        if "|" in key:
            bare = key.split("|", 1)[1].strip()
            if bare not in by_name_lower or p["rating"] > by_name_lower[bare]["rating"]:
                by_name_lower[bare] = p

    # 1. Apply 2026 Official PR Profiles first (authoritative Overalls & Orgs!)
    for prof in PR_2026_PROFILES:
        matched = None
        for cand in (prof.canonical_name, *prof.aliases):
            k = cand.lower().strip()
            if k in by_name_lower:
                matched = by_name_lower[k]
                break
        if matched:
            matched["overall"] = prof.overall
            matched["potential"] = prof.potential
            matched["main_legend"] = normalize_legend(prof.main_legend, fallback=matched["main_legend"])
            if prof.org:
                matched["org"] = prof.org
            matched["stats_enriched"] = True
        else:
            elo = overall_to_elo(prof.overall)
            entry = {
                "brawlhalla_id": None,
                "name": prof.canonical_name,
                "region": prof.region,
                "rating": elo,
                "peak_rating": elo + 25,
                "wins": 115,
                "losses": 24,
                "tier": "Valhallan",
                "region_rank": prof.pr_rank,
                "overall": prof.overall,
                "potential": prof.potential,
                "main_legend": normalize_legend(prof.main_legend, fallback="Teros"),
                "secondary_legend": None,
                "org": prof.org,
                "is_retired_legend": False,
                "stats_enriched": True,
            }
            all_players.append(entry)
            by_name_lower[prof.canonical_name.lower().strip()] = entry

    # 2. Merge curated Orgs & The Originals (without inflating outdated non-PR Overalls!)
    for cp in REAL_PLAYERS:
        key = cp.name.lower().strip()
        leg = normalize_legend(cp.legend, fallback="Teros")
        pr_override = match_pr_profile(cp.name)

        if key in by_name_lower:
            row = by_name_lower[key]
            if not pr_override:
                row["main_legend"] = leg
                if cp.org and not row.get("org"):
                    row["org"] = cp.org
            if cp.is_retired_legend:
                row["is_retired_legend"] = True
                row["org"] = "The Originals"
                row["overall"] = 70
                row["potential"] = cp.pot_max
        elif cp.is_retired_legend or cp.org:
            # Keep The Originals and org-signed spreadsheet players even if inactive on ladder
            ovr = pr_override.overall if pr_override else (70 if cp.is_retired_legend else min(cp.overall, 84))
            pot = pr_override.potential if pr_override else random.randint(cp.pot_min, cp.pot_max)
            elo = overall_to_elo(ovr)
            entry = {
                "brawlhalla_id": None,
                "name": cp.name,
                "region": cp.region,
                "rating": elo,
                "peak_rating": elo + 20,
                "wins": 90 if cp.is_retired_legend else 40,
                "losses": 20,
                "tier": "Valhallan" if elo >= 2400 else ("Diamond" if elo >= 2000 else "Platinum 3"),
                "region_rank": 999,
                "overall": ovr,
                "potential": pot,
                "main_legend": leg,
                "secondary_legend": None,
                "org": "The Originals" if cp.is_retired_legend else cp.org,
                "is_retired_legend": cp.is_retired_legend,
                "stats_enriched": True,
            }
            all_players.append(entry)
            by_name_lower[key] = entry

    # Run v9 Anti-Clone Deduplication, Real Levels & BCX/Midseason Champion Badges enrichment!
    from app.data.pro_enrichment import deduplicate_and_enrich_master_data

    all_players, all_teams_2v2, _ = deduplicate_and_enrich_master_data(all_players, all_teams_2v2)
    region_counts = {}
    for p in all_players:
        region_counts[p["region"]] = region_counts.get(p["region"], 0) + 1

    payload = {
        "synced_at": datetime.now().isoformat(timespec="seconds"),
        "total_players": len(all_players),
        "total_teams_2v2": len(all_teams_2v2),
        "region_counts": region_counts,
        "players": all_players,
        "teams_2v2": all_teams_2v2,
    }
    MASTER_CACHE_PATH.parent.mkdir(parents=True, exist_ok=True)
    MASTER_CACHE_PATH.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    return payload


async def build_master_database(
    top_per_region: int = 3600,
    random_low_per_region: int = 1400,
    teams_2v2_pages: int = 25,
    enrich_top_n_per_region: int = 20,
    resume: bool = True,
) -> dict:
    """
    Syncs 5,000 real players + 250 real 2v2 teams per region across ALL 9 official regions
    (~45,000 players & ~2,250 2v2 teams), saving incrementally per region!
    """
    REGIONS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    sem = asyncio.Semaphore(8)
    limits = httpx.Limits(max_connections=12, max_keepalive_connections=10)

    region_data: dict[str, dict] = {}
    # Load any already-finished regional checkpoints if resuming
    if resume:
        for app_reg in API_TO_APP_REGION.values():
            f = REGIONS_CACHE_DIR / f"{app_reg}.json"
            if f.exists():
                try:
                    blob = json.loads(f.read_text(encoding="utf-8"))
                    if len(blob.get("players", [])) >= 4500 and len(blob.get("teams_2v2", [])) >= 150:
                        region_data[app_reg] = blob
                        print(f"[SYNC] Resumed {app_reg}: {len(blob['players'])} 1v1 | {len(blob['teams_2v2'])} 2v2", flush=True)
                except Exception:
                    pass

    async with httpx.AsyncClient(limits=limits) as client:
        for api_reg, app_reg in API_TO_APP_REGION.items():
            if app_reg in region_data:
                continue

            p_list = await sync_region_1v1(client, sem, api_reg, top_per_region, random_low_per_region)
            t_list = await sync_region_2v2(client, sem, api_reg, pages=teams_2v2_pages)

            # Enrich top N regional stars with live true Main & Secondary Legend
            if enrich_top_n_per_region > 0 and p_list:
                top_stars = sorted(p_list, key=lambda x: x["rating"], reverse=True)[:enrich_top_n_per_region]
                to_query = [p for p in top_stars if not p.get("stats_enriched") and p.get("brawlhalla_id")]
                if to_query:
                    eres = await asyncio.gather(
                        *[enrich_player_stats_live(client, sem, p["brawlhalla_id"]) for p in to_query]
                    )
                    by_bh = {p["brawlhalla_id"]: p for p in to_query}
                    for er in eres:
                        if er and er["brawlhalla_id"] in by_bh:
                            tgt = by_bh[er["brawlhalla_id"]]
                            tgt["main_legend"] = er["main_legend"]
                            tgt["secondary_legend"] = er["secondary_legend"]
                            tgt["stats_enriched"] = True

            blob = {"region": app_reg, "players": p_list, "teams_2v2": t_list}
            region_data[app_reg] = blob
            (REGIONS_CACHE_DIR / f"{app_reg}.json").write_text(json.dumps(blob, ensure_ascii=False), encoding="utf-8")

            tiers_sum: dict[str, int] = {}
            for p in p_list:
                tb = (p["tier"] or "Other").split()[0]
                tiers_sum[tb] = tiers_sum.get(tb, 0) + 1
            print(
                f"[SYNC] {app_reg:4s}: {len(p_list):4d} players 1v1 {tiers_sum} | {len(t_list):3d} teams 2v2",
                flush=True,
            )

            # Recompile master_rankings.json after every single region so progress is immediately usable!
            _compile_master_from_region_files(region_data)

    payload = _compile_master_from_region_files(region_data)
    print(
        f"[SYNC] ALL 9 REGIONS COMPLETE! {payload['total_players']} players & {payload['total_teams_2v2']} 2v2 teams saved.",
        flush=True,
    )
    return {
        "synced_at": payload["synced_at"],
        "total_players": payload["total_players"],
        "total_teams_2v2": payload["total_teams_2v2"],
        "region_counts": payload["region_counts"],
    }


_MASTER_CACHE_MEM: tuple[Optional[Path], float, Optional[dict]] = (None, 0.0, None)


def load_master_cache() -> Optional[dict]:
    global _MASTER_CACHE_MEM
    path = resolve_data_read_path("master_rankings.json")
    if not path.exists():
        return None
    try:
        mtime = path.stat().st_mtime
        if _MASTER_CACHE_MEM[0] == path and _MASTER_CACHE_MEM[1] == mtime and _MASTER_CACHE_MEM[2] is not None:
            return _MASTER_CACHE_MEM[2]
        data = json.loads(path.read_text(encoding="utf-8"))
        _MASTER_CACHE_MEM = (path, mtime, data)
        return data
    except Exception:
        return None


if __name__ == "__main__":
    asyncio.run(build_master_database())
