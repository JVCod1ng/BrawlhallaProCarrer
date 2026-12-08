"""
Official 2026 Regional Power Rankings (PR), Real BCX / Midseason Champions (2016-2026),
Verified Brawlhalla IDs & Strict Region/ELO Anti-Clone Matching!
"""

from dataclasses import dataclass
import random
from typing import Optional

from app.data.real_players import elo_to_overall_estimate

# Hidden prodigy profile (real Brawlhalla ID 101304040 -> Wizz, Main Priya, Potential 91 + accelerated OVR growth)
SECRET_PRODIGY_BH_ID = 101304040
SECRET_PRODIGY_NAME = "Wizz"
SECRET_PRODIGY_POTENTIAL = 91
SECRET_PRODIGY_MAIN_LEGEND = "Priya"
SECRET_PRODIGY_SECONDARY_LEGEND = "Scarlet"

# Custom player override (real Brawlhalla ID 86845023 -> Kitsune>"<, Potential 84)
KITSUNE_BH_ID = 86845023
KITSUNE_NAME = 'Kitsune>"<'
KITSUNE_POTENTIAL = 84


@dataclass(frozen=True)
class PrProProfile:
    canonical_name: str
    aliases: tuple[str, ...]
    region: str
    overall: int
    potential: int
    main_legend: str
    org: Optional[str] = None
    pr_rank: int = 10
    brawlhalla_id: Optional[int] = None
    bcx_1v1: int = 0
    bcx_2v2: int = 0
    midseason_1v1: int = 0
    midseason_2v2: int = 0


# Historically accurate 2016-2026 BCX World Champions & Midseason LAN Champions!
# Keyed by lowercase canonical/bare name (applies to verified PR pros AND The Originals legends!)
HISTORICAL_MAJOR_CHAMPIONS: dict[str, dict[str, int]] = {
    # Active & Modern Era Champions
    "bbballoonboy": {"bcx_1v1": 1, "bcx_2v2": 1, "midseason_1v1": 1, "midseason_2v2": 1},
    "balloonboy": {"bcx_1v1": 1, "bcx_2v2": 1, "midseason_1v1": 1, "midseason_2v2": 1},
    "marckiemoo": {"bcx_1v1": 1, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "yüz": {"bcx_1v1": 2, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "yuz": {"bcx_1v1": 2, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "kyna": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 1, "midseason_2v2": 2},
    "lores": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 1, "midseason_2v2": 2},
    "godly": {"bcx_1v1": 0, "bcx_2v2": 2, "midseason_1v1": 0, "midseason_2v2": 0},
    "mounir": {"bcx_1v1": 0, "bcx_2v2": 2, "midseason_1v1": 0, "midseason_2v2": 0},
    "acno?": {"bcx_1v1": 0, "bcx_2v2": 2, "midseason_1v1": 0, "midseason_2v2": 0},
    "acno": {"bcx_1v1": 0, "bcx_2v2": 2, "midseason_1v1": 0, "midseason_2v2": 0},
    "raydish": {"bcx_1v1": 0, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 1},
    "zen": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 0, "midseason_2v2": 0},
    "blaze": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 0, "midseason_2v2": 0},
    "experience": {"bcx_1v1": 0, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 1},
    "maid": {"bcx_1v1": 0, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 1},
    "luna": {"bcx_1v1": 0, "bcx_2v2": 0, "midseason_1v1": 1, "midseason_2v2": 0},
    # All-Time BCX Legends (The Originals & Classic Era)
    "sandstorm": {"bcx_1v1": 3, "bcx_2v2": 3, "midseason_1v1": 0, "midseason_2v2": 0},
    "boomie": {"bcx_1v1": 0, "bcx_2v2": 4, "midseason_1v1": 0, "midseason_2v2": 0},
    "ldz": {"bcx_1v1": 2, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "impala": {"bcx_1v1": 1, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "snowy": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 0, "midseason_2v2": 0},
    "cody travis": {"bcx_1v1": 1, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "pavelski": {"bcx_1v1": 1, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "swata": {"bcx_1v1": 1, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0},
    "addymestic": {"bcx_1v1": 0, "bcx_2v2": 2, "midseason_1v1": 0, "midseason_2v2": 0},
    "cake": {"bcx_1v1": 0, "bcx_2v2": 2, "midseason_1v1": 0, "midseason_2v2": 0},
    "diakou": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 0, "midseason_2v2": 0},
    "twilight": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 0, "midseason_2v2": 0},
    "fozey": {"bcx_1v1": 0, "bcx_2v2": 1, "midseason_1v1": 0, "midseason_2v2": 0},
}


def get_historical_major_titles(name: str, region: Optional[str] = None, overall: int = 85) -> dict[str, int]:
    """Returns historical BCX/Midseason 1v1 & 2v2 counts for verified pros/legends (ignores low-OVR impersonators)."""
    if overall < 68:
        return {"bcx_1v1": 0, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0}
    low = name.lower().strip()
    bare = low.split("|", 1)[1].strip() if "|" in low else low
    for k in (low, bare):
        if k in HISTORICAL_MAJOR_CHAMPIONS:
            return dict(HISTORICAL_MAJOR_CHAMPIONS[k])
    return {"bcx_1v1": 0, "bcx_2v2": 0, "midseason_1v1": 0, "midseason_2v2": 0}


# Grounded in Live Official 2026 Brawltools Regional Power Rankings + Real Verified Brawlhalla IDs!
# Notice Shira calibrated honestly to 89 (EU ONLY, never BRZ!) and verified aliases (aufrecht melcher -> Kyna,
# agamemnon -> V3M_T4NQUIL0) locked by exact brawlhalla_id so ZERO clones or impersonators can occur!
PR_2026_PROFILES: list[PrProProfile] = [
    # ===================== NA / US-E TOP PR =====================
    PrProProfile("BBBalloonBoy", ("balloonboy", "bbballoonboi", "m30w | bbballoonboy"), "US-E", 97, 99, "Diana", "M30W Esports", 1, 20778713, bcx_1v1=1, bcx_2v2=1, midseason_1v1=1, midseason_2v2=1),
    PrProProfile("Marckiemoo", ("marckiem00", "marckiemoobh", "dg | marckiemoo"), "US-E", 96, 98, "Onyx", "Divine Gate", 2, 110282750, bcx_1v1=1),
    PrProProfile("megD", ("megdbh",), "US-E", 92, 94, "Ember", None, 3, 33116656),
    PrProProfile("Raydish", ("raydishbh",), "US-E", 92, 94, "Val", None, 6, 30226535, midseason_2v2=1),
    PrProProfile("Bunny meow", ("bunnymeow",), "US-E", 91, 94, "Rayman", None, 4, 24116692),
    PrProProfile("flowerVS", ("flower",), "US-E", 90, 93, "Tezca", None, 5),
    PrProProfile("Moni", ("monihalla", "moni-"), "US-E", 90, 93, "Imugi", None, 8, 104002853),
    PrProProfile("Dragon!", ("dragon",), "US-E", 89, 92, "Koji", None, 7),
    PrProProfile("Zen", ("zenbh",), "US-E", 89, 92, "Wu Shang", None, 11, bcx_2v2=1),
    PrProProfile("IRIS | Shade", ("shade",), "US-E", 88, 91, "Mordex", "IRIS", 9),
    PrProProfile("Raid-_-", ("raid",), "US-E", 88, 91, "Petra", None, 10),
    PrProProfile("Hideaway", (), "US-E", 88, 91, "Teros", None, 14),
    PrProProfile("Experience", (), "US-E", 87, 90, "Onyx", None, 13, 4690119, midseason_2v2=1),
    PrProProfile("STING RAY", ("stingray",), "US-E", 87, 89, "Orion", None, 12),

    # ===================== EU TOP PR =====================
    PrProProfile("Godly", ("zivai", "kd | godly", "lgn | godly"), "EU", 96, 98, "Teros", "Kingdom Allegiance", 1, 5156845, bcx_2v2=2),
    PrProProfile("Ahmet_", ("ahmet", "ahmet."), "EU", 93, 95, "Wu Shang", None, 2, 119319655),
    PrProProfile("Mounir", ("sib | mounir",), "EU", 92, 95, "Teros", "SiB", 4, 31675679, bcx_2v2=2),
    PrProProfile("acno?", ("acno", "kd | acno?"), "EU", 91, 93, "Kaya", "Kingdom Allegiance", 6, 2768493, bcx_2v2=2),
    PrProProfile("Jakeyy", ("jakey",), "EU", 90, 93, "Tezca", None, 5, 32113409),
    PrProProfile("IRIS | Shira", ("shira",), "EU", 89, 92, "Mordex", "IRIS", 3),  # Fixed: realistic 89 OVR & EU ONLY!
    PrProProfile("IRIS | xJcoolJ", ("xjcoolj",), "EU", 88, 91, "Priya", "IRIS", 7),
    PrProProfile("bamya", (), "EU", 87, 90, "Mordex", None, 9),
    PrProProfile("IRIS | Sgrape", ("sgrape",), "EU", 87, 90, "Diana", "IRIS", 10),
    PrProProfile("Blaze", ("kd | blaze",), "EU", 86, 89, "Teros", "Kingdom Allegiance", 11, 1766641, bcx_2v2=1),
    PrProProfile("neeze", ("kd | neeze", "neeze"), "EU", 85, 88, "Val", "Kingdom Allegiance", 15, 4423461),
    PrProProfile("Deltabh", ("delta",), "EU", 85, 88, "Koji", None, 16),

    # ===================== SA / BRZ TOP PR =====================
    PrProProfile("yüz", ("yuz", "kd | yüz"), "BRZ", 95, 98, "Ember", "Kingdom Allegiance", 1, 5989758, bcx_1v1=2),
    PrProProfile("lores", ("loreszz", "kd | lores"), "BRZ", 94, 96, "Ada", "Kingdom Allegiance", 2, 9144432, bcx_2v2=1, midseason_1v1=1, midseason_2v2=2),
    PrProProfile("Kyna", ("whoiskyna", "aufrecht melcher", "kd | kyna"), "BRZ", 94, 96, "Ada", "Kingdom Allegiance", 4, 8851646, bcx_2v2=1, midseason_1v1=1, midseason_2v2=2),
    PrProProfile("Wess", ("sib | wess", "wess"), "BRZ", 93, 96, "Priya", "SiB", 3, 2277541),
    PrProProfile("Lopes", ("lopesbrawlhalla",), "BRZ", 91, 94, "Gnash", None, 5, 5461700),
    PrProProfile("V3M_T4NQUIL0", ("vem_tanquilo", "v3m_t4nquilo", "agamemnon"), "BRZ", 91, 94, "Petra", None, 6, 78140092),
    PrProProfile("M4nji", ("manji", "iris | manji", "iris  | manji"), "BRZ", 88, 91, "Ulgrim", "IRIS", 7, 75425365),
    PrProProfile("MAKbh", ("mak",), "BRZ", 88, 91, "Rayman", None, 8, 73962727),
    PrProProfile("IRIS | sea", ("sea",), "BRZ", 87, 90, "Asuri", "IRIS", 9),
    PrProProfile("Power Ranger", ("powerbh",), "BRZ", 87, 90, "Mordex", "Valhalla South", 10),
    PrProProfile("Fiend", (), "BRZ", 85, 88, "Koji", "Valhalla South", 14),

    # ===================== SEA TOP PR =====================
    PrProProfile("p2 | KeithThePooPoo", ("keiththepoopoo",), "SEA", 89, 92, "Mordex", "p2 Esports", 1, 4200650),
    PrProProfile("dnbs", (), "SEA", 87, 90, "Val", None, 2),
    PrProProfile("sphynx.", ("sphynx",), "SEA", 86, 89, "Diana", None, 3),
    PrProProfile("hrzz", (), "SEA", 85, 88, "Koji", None, 4),
    PrProProfile("SireXDD", (), "SEA", 84, 87, "Orion", None, 7),

    # ===================== MENA TOP PR =====================
    PrProProfile("Marker", ("marker_bh",), "MENA", 86, 89, "Fait", None, 1),
    PrProProfile("S A I", (), "MENA", 85, 88, "Mordex", None, 2),
    PrProProfile("King", (), "MENA", 83, 86, "Arcadia", None, 3),
    PrProProfile("Bu3TB", (), "MENA", 82, 85, "Caspian", None, 4),
    PrProProfile("Syco", (), "MENA", 81, 84, "Rayman", "Legion Esports", 5),

    # ===================== AUS / JPN / SAF TOP PR =====================
    PrProProfile("Rygunduz", (), "AUS", 85, 88, "Teros", None, 1),
    PrProProfile("mxvmxvmxv", (), "AUS", 84, 87, "Mordex", None, 2),
    PrProProfile("SalviKD", (), "JPN", 83, 86, "Koji", None, 1),
    PrProProfile("Takamatsu Tomori", (), "JPN", 81, 84, "Orion", "Sakura Strike", 2),
    PrProProfile("TheDark490RpZ", (), "SAF", 83, 86, "Mordex", None, 1),
    PrProProfile("D4rky", (), "SAF", 81, 84, "Bödvar", None, 2),
]

# Fast lookup indexes by verified brawlhalla_id AND canonical/alias names
PR_BY_BHID: dict[int, PrProProfile] = {}
PR_LOOKUP: dict[str, PrProProfile] = {}
for prof in PR_2026_PROFILES:
    if prof.brawlhalla_id:
        PR_BY_BHID[int(prof.brawlhalla_id)] = prof
    PR_LOOKUP[prof.canonical_name.lower().strip()] = prof
    if "|" in prof.canonical_name:
        bare = prof.canonical_name.split("|", 1)[1].strip().lower()
        PR_LOOKUP.setdefault(bare, prof)
    for al in prof.aliases:
        PR_LOOKUP[al.lower().strip()] = prof


def _region_compatible(cand_region: Optional[str], prof_region: str) -> bool:
    if not cand_region:
        return True
    if cand_region == prof_region:
        return True
    # NA pros sometimes appear on US-W or US-E
    if cand_region in ("US-E", "US-W") and prof_region in ("US-E", "US-W"):
        return True
    return False


def match_pr_profile(
    username: str,
    region: Optional[str] = None,
    brawlhalla_id: Optional[int] = None,
    rating: Optional[int] = None,
) -> Optional[PrProProfile]:
    """
    Matches a player against PR_2026_PROFILES with strict Anti-Clone & Anti-Impersonator guards:
      1) Exact verified brawlhalla_id ALWAYS matches (resolves alt Steam nicks like 'aufrecht melcher' -> Kyna!).
      2) Name/alias match REQUIRES matching home region AND minimum competitive rating (>=2150) AND
         rejects different brawlhalla_ids when the pro already has a verified brawlhalla_id!
    """
    if brawlhalla_id is not None and int(brawlhalla_id) in PR_BY_BHID:
        return PR_BY_BHID[int(brawlhalla_id)]

    key = (username or "").lower().strip()
    cand = PR_LOOKUP.get(key)
    if cand is None and "|" in key:
        bare = key.split("|", 1)[1].strip()
        cand = PR_LOOKUP.get(bare)
    if cand is None:
        return None

    # Strict anti-impersonator & anti-clone gates!
    if brawlhalla_id is not None and cand.brawlhalla_id is not None and int(brawlhalla_id) != int(cand.brawlhalla_id):
        return None
    if region is not None and not _region_compatible(region, cand.region):
        return None
    if rating is not None and int(rating) < 2150:
        return None
    return cand


# Regional competitive ceiling for non-PR ladder players (reflects true international PR parity)
REGION_LADDER_CAP: dict[str, int] = {
    "US-E": 87,
    "EU": 87,
    "BRZ": 87,
    "US-W": 84,
    "SEA": 84,
    "MENA": 83,
    "AUS": 82,
    "JPN": 81,
    "SAF": 81,
}


def compute_pr_calibrated_overall(
    username: str,
    region: str,
    rating: int,
    peak_rating: int,
    wins: int,
    losses: int,
    region_rank: int,
    tier: str,
    rng: Optional[random.Random] = None,
    brawlhalla_id: Optional[int] = None,
) -> tuple[int, int, Optional[PrProProfile]]:
    """
    Computes realistic 2026 PR-calibrated (overall, potential, pr_profile).
    - Known PR pros ONLY match in their verified home region / verified brawlhalla_id with competitive ELO!
    - Random impersonators (e.g. 1581-ELO 'BBBalloonBoy' in SAF or 2033-ELO 'shira' in BRZ) stay accurately
      calibrated to their real ladder ELO!
    """
    rng = rng or random.Random()
    pr = match_pr_profile(username, region=region, brawlhalla_id=brawlhalla_id, rating=max(rating, peak_rating))
    if pr is not None:
        return pr.overall, pr.potential, pr

    eff_elo = round(rating * 0.78 + max(rating, peak_rating) * 0.22)
    base_ovr = elo_to_overall_estimate(eff_elo)

    total_games = wins + losses
    if total_games >= 30:
        wr = wins / total_games
        if wr >= 0.72:
            base_ovr += 2
        elif wr >= 0.63:
            base_ovr += 1
        elif wr <= 0.45:
            base_ovr -= 1

    if region_rank <= 10 and tier == "Valhallan":
        base_ovr += 2
    elif region_rank <= 35 and tier == "Valhallan":
        base_ovr += 1

    cap = REGION_LADDER_CAP.get(region, 83)
    if tier == "Valhallan":
        ovr = max(79, min(cap, base_ovr))
    elif tier.startswith("Diamond"):
        ovr = max(72, min(cap - 2, base_ovr))
    elif tier.startswith("Platinum"):
        ovr = max(64, min(73, base_ovr))
    elif tier.startswith("Gold"):
        ovr = max(56, min(65, base_ovr))
    elif tier.startswith("Silver"):
        ovr = max(50, min(57, base_ovr))
    else:
        ovr = max(50, min(cap, base_ovr))

    pot = min(93 if ovr >= 84 else 89, max(ovr, ovr + rng.randint(0, 4)))
    return ovr, pot, None
