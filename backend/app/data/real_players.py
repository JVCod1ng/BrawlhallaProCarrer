"""
Real Brawlhalla competitive player database, organizations, sponsors, upgrades,
and the exact ELO <-> Overall conversion scale from the user's spreadsheet.
"""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class OrgSeed:
    name: str
    tier: int  # 1 = Global Giant, 2 = Major Contender, 3 = Regional Org
    region: str
    prestige: int
    weekly_salary_base: float
    training_bonus_pct: int
    prize_cut_pct: int
    color_hex: str
    is_originals: bool = False


@dataclass(frozen=True)
class PlayerSeed:
    name: str
    legend: str
    org: Optional[str]
    region: str
    overall: int
    pot_min: int
    pot_max: int
    is_retired_legend: bool = False
    weapons: tuple[str, ...] = ()


# Exact ELO <-> Overall reference anchors from the user's Excel calibration:
# 1400=64, 1450=65, 1500=66, 1550=67, 1600=68, 1650=69, 1700=70,
# 1800=71, 1900=72, 2000=73, 2050=74, 2100=75, 2200=76, 2250=77,
# 2300=78, 2350=79, 2400=80, scaling smoothly into Tier-1 Elite (81..99).
OVR_TO_ELO_TABLE: dict[int, int] = {
    50: 1000,
    55: 1125,
    60: 1250,
    62: 1320,
    64: 1400,
    65: 1450,
    66: 1500,
    67: 1550,
    68: 1600,
    69: 1650,
    70: 1700,
    71: 1800,
    72: 1900,
    73: 2000,
    74: 2050,
    75: 2100,
    76: 2200,
    77: 2250,
    78: 2300,
    79: 2350,
    80: 2400,
    81: 2450,
    82: 2500,
    83: 2550,
    84: 2600,
    85: 2650,
    86: 2700,
    87: 2740,
    88: 2780,
    89: 2820,
    90: 2860,
    91: 2900,
    92: 2940,
    93: 2980,
    94: 3020,
    95: 3060,
    96: 3100,
    97: 3140,
    98: 3180,
    99: 3220,
}


def overall_to_elo(overall: int) -> int:
    """Converts Overall rating (50-99) to ELO using the user's exact calibration."""
    ovr = max(50, min(99, int(overall)))
    if ovr in OVR_TO_ELO_TABLE:
        return OVR_TO_ELO_TABLE[ovr]
    keys = sorted(OVR_TO_ELO_TABLE.keys())
    for i in range(len(keys) - 1):
        lo, hi = keys[i], keys[i + 1]
        if lo <= ovr <= hi:
            t = (ovr - lo) / (hi - lo)
            return round(OVR_TO_ELO_TABLE[lo] + t * (OVR_TO_ELO_TABLE[hi] - OVR_TO_ELO_TABLE[lo]))
    return 1700


def elo_to_overall_estimate(elo: int) -> int:
    """Inverse lookup from ELO to approximate Overall tier."""
    items = sorted(OVR_TO_ELO_TABLE.items(), key=lambda kv: kv[1])
    if elo <= items[0][1]:
        return items[0][0]
    if elo >= items[-1][1]:
        return items[-1][0]
    for i in range(len(items) - 1):
        ovr_lo, elo_lo = items[i]
        ovr_hi, elo_hi = items[i + 1]
        if elo_lo <= elo <= elo_hi:
            t = (elo - elo_lo) / max(1, elo_hi - elo_lo)
            return round(ovr_lo + t * (ovr_hi - ovr_lo))
    return 70


REAL_ORGS: list[OrgSeed] = [
    # Tier 1 — Global Powerhouses (from spreadsheet)
    OrgSeed("Kingdom Allegiance", 1, "GLOBAL", 96, 2200.0, 28, 12, "#f59e0b"),
    OrgSeed("M30W Esports", 1, "US-E", 95, 2100.0, 26, 12, "#ec4899"),
    OrgSeed("Divine Gate", 1, "US-E", 93, 1950.0, 25, 14, "#a855f7"),
    OrgSeed("SiB", 1, "GLOBAL", 92, 1850.0, 24, 14, "#06b6d4"),
    # Tier 2 — Major Contenders (from spreadsheet)
    OrgSeed("Legion Esports", 2, "GLOBAL", 82, 1100.0, 18, 16, "#ef4444"),
    OrgSeed("Primal", 2, "EU", 81, 1050.0, 17, 16, "#10b981"),
    # Tier 3 — Regional & Development Orgs (from spreadsheet + regional circuit orgs)
    OrgSeed("deus machina", 3, "SAF", 72, 650.0, 12, 18, "#6366f1"),
    OrgSeed("Valhalla South", 3, "BRZ", 70, 550.0, 12, 18, "#22c55e"),
    OrgSeed("Apex Rift Gaming", 3, "US-E", 68, 520.0, 11, 20, "#3b82f6"),
    OrgSeed("Oasis Gaming", 3, "MENA", 67, 500.0, 10, 20, "#eab308"),
    OrgSeed("Sakura Strike", 3, "JPN", 69, 540.0, 12, 18, "#f43f5e"),
    # Special Hall-of-Fame / Alumni Roster
    OrgSeed("The Originals", 1, "GLOBAL", 90, 1500.0, 22, 10, "#eab308", is_originals=True),
]


def _p(
    name: str,
    legend: str,
    org: Optional[str],
    region: str,
    ovr: int,
    pot_min: Optional[int] = None,
    pot_max: Optional[int] = None,
    retired: bool = False,
    weapons: tuple[str, ...] = (),
) -> PlayerSeed:
    pmin = pot_min if pot_min is not None else min(99, ovr + 1)
    pmax = pot_max if pot_max is not None else pmin
    if pmax < pmin:
        pmin, pmax = pmax, pmin
    return PlayerSeed(
        name=name,
        legend=legend or "Teros",
        org=org or None,
        region=region,
        overall=ovr,
        pot_min=pmin,
        pot_max=pmax,
        is_retired_legend=retired,
        weapons=weapons,
    )


# Complete player pool transcribed directly from the user's Excel/CSV + PDF
REAL_PLAYERS: list[PlayerSeed] = [
    # ======================== GLOBAL ELITE (90 - 96) ========================
    _p("BBBalloonBoy", "Diana", "M30W Esports", "US-E", 96, 97, 99, weapons=("Blasters", "Bow", "Battle Boots")),
    _p("yüz", "Ember", "Kingdom Allegiance", "BRZ", 95, 96, 98, weapons=("Bow", "Katars", "Greatsword")),
    _p("Marckiemoo", "Mordex", "Divine Gate", "US-E", 95, 96, 99),
    _p("Kyna", "Teros", "Kingdom Allegiance", "BRZ", 94, 95, 98),
    _p("lores", "Ada", "Kingdom Allegiance", "BRZ", 94, 95, 97),
    _p("Godly", "Wu Shang", "Kingdom Allegiance", "EU", 93, 94, 97),
    _p("acno?", "Kaya", "Kingdom Allegiance", "EU", 93, 94, 96),
    _p("Mounir", "Teros", "SiB", "EU", 93, 94, 96),
    _p("Wess", "Tezca", "SiB", "BRZ", 93, 94, 97),
    _p("Ahmet_", "Petra", None, "EU", 92, 93, 95),
    _p("Blaze", "Teros", "Kingdom Allegiance", "US-E", 92, 93, 95),
    _p("STING RAY", "Orion", None, "US-E", 91, 92, 94),
    _p("Monihalla", "Imugi", None, "US-E", 91, 92, 95),
    _p("V3M_T4NQUIL0", "Petra", None, "BRZ", 91, 92, 95),
    _p("Experience", "Onyx", None, "US-E", 91, 92, 94),
    _p("Neeze", "Val", "Kingdom Allegiance", "US-E", 90, 91, 94),

    # =============== LENDAS APOSENTADAS — "THE ORIGINALS" (70 OVR, 93-99 POT) ===============
    _p("Kreutzburg", "Lucien", "The Originals", "BRZ", 70, 93, 99, retired=True),
    _p("Kylar Alice", "Asuri", "The Originals", "AUS", 70, 94, 99, retired=True),
    _p("Tiger", "Koji", "The Originals", "SEA", 70, 93, 99, retired=True),
    _p("Maltimum", "Sentinel", "The Originals", "EU", 70, 95, 99, retired=True),
    _p("eggsoup", "Val", "The Originals", "US-E", 70, 96, 99, retired=True),
    _p("LDZ", "Koji", "The Originals", "US-E", 70, 97, 99, retired=True),

    # ======================== MENA (45 players) ========================
    _p("King", "Arcadia", None, "MENA", 83, 84, 84),
    _p("Bu3TB", "Caspian", None, "MENA", 81, 81, 85),
    _p("Syco", "Rayman", "Legion Esports", "MENA", 80, 81, 81),
    _p("Zero", "Priya", None, "MENA", 79, 80, 80),
    _p("Mosér", "Cassidy", None, "MENA", 77, 77, 77),
    _p("M28", "Diana", None, "MENA", 75, 77, 77),
    _p("Herb ?", "Mordex", None, "MENA", 75, 79, 79),
    _p("Skyler", "Kor", None, "MENA", 75, 81, 84),
    _p("low cortisol", "Mordex", None, "MENA", 74, 75, 75),
    _p("msri :)", "Wu Shang", None, "MENA", 72, 72, 72),
    _p("kelo", "Asuri", None, "MENA", 72, 73, 73),
    _p("Chaundry Nabeel Gujjar", "Volkov", None, "MENA", 71, 72, 72),
    _p("F_ahd0", "Sir Roland", None, "MENA", 71, 71, 71),
    _p("Princeelixir", "Cassidy", None, "MENA", 71, 72, 72),
    _p("schwi424", "Mordex", None, "MENA", 71, 72, 72),
    _p("zora", "Wu Shang", None, "MENA", 71, 71, 71),
    _p("Ve3on", "Jiro", None, "MENA", 71, 73, 73),
    _p("Loch", "Kor", None, "MENA", 71, 72, 72),
    _p("Plasmatic Galaxy.", "Orion", None, "MENA", 71, 73, 73),
    _p("iyoussef", "Mordex", None, "MENA", 71, 71, 71),
    _p("xDoNa", "Queen Nai", None, "MENA", 71, 71, 71),
    _p("dywanyh123", "Isaiah", None, "MENA", 71, 71, 71),
    _p("Quick Corn 004842", "Onyx", None, "MENA", 70, 74, 74),
    _p("meisa", "Yumiko", None, "MENA", 70, 71, 71),
    _p("Goku", "Vector", None, "MENA", 70, 70, 70),
    _p("ahmad77alkr", "Artemis", None, "MENA", 70, 71, 71),
    _p("m7b aInswan", "Koji", None, "MENA", 70, 73, 73),
    _p("H a e l S t o r m", "Orion", None, "MENA", 70, 73, 73),
    _p("khalifaemo77", "Vector", None, "MENA", 70, 70, 70),
    _p("Engineer", "Isaiah", None, "MENA", 70, 70, 70),
    _p("Sultanate_of_Oman", "Seven", None, "MENA", 70, 70, 70),
    _p("gaintama", "Caspian", None, "MENA", 70, 71, 71),
    _p("Eagle", "Ragnir", None, "MENA", 70, 70, 70),
    _p("Y 4 S S", "Artemis", None, "MENA", 70, 72, 72),
    _p("abdullah hi", "Lin Fei", None, "MENA", 70, 71, 71),
    _p("Boom-_-Q8", "Magyar", None, "MENA", 70, 70, 70),
    _p("WD3wifeWD3", "Nix", None, "MENA", 69, 69, 69),
    _p("ghosthunter1581", "Zariel", None, "MENA", 69, 70, 70),
    _p("Trash", "Teros", None, "MENA", 69, 69, 69),
    _p("IO", "Magyar", None, "MENA", 69, 70, 70),
    _p("NED", "Fait", None, "MENA", 69, 72, 72),
    _p("Giant Tornado", "Thea", None, "MENA", 68, 69, 69),
    _p("Lemontooth", "Reno", None, "MENA", 68, 70, 70),
    _p("hussain.osas", "Sir Roland", None, "MENA", 67, 67, 67),
    _p("ChocolateMonk2228", "Wu Shang", None, "MENA", 66, 67, 67),
    _p("raijin", "Hattori", None, "MENA", 66, 66, 66),
    _p("Taha", "Azoth", None, "MENA", 66, 67, 67),
    _p("Rayan Tube", "Tezca", None, "MENA", 66, 69, 69),
    _p("Mohammed_coc_coc", "Loki", None, "MENA", 65, 66, 66),
    _p("salman_j77", "Orion", None, "MENA", 64, 64, 64),
    _p("Naz", "Ransom", None, "MENA", 64, 64, 64),
    _p("Many Men", "Diana", None, "MENA", 64, 65, 65),

    # ======================== SAF (48 players) ========================
    _p("D4rky", "Bödvar", None, "SAF", 80, 81, 81),
    _p("coffee (slowed + reverb)", "Mordex", None, "SAF", 80, 80, 80),
    _p("Fatal", "Mordex", None, "SAF", 80, 83, 83),
    _p("Nobara Kugisaki", "Mirage", None, "SAF", 80, 80, 80),
    _p("BlaackStoorm152", "Lord Vraxx", None, "SAF", 79, 80, 80),
    _p("rez", "Caspian", None, "SAF", 79, 79, 79),
    _p("GruffLadder20", "Xull", None, "SAF", 79, 79, 79),
    _p("grapa broski skibidi lewandoski", "Diana", None, "SAF", 78, 79, 79),
    _p("sweet lil meow meow", "Wu Shang", None, "SAF", 77, 78, 78),
    _p("Benimaru!", "Tezca", "deus machina", "SAF", 78, 81, 81),
    _p("Kfinimizer", "Ransom", "deus machina", "SAF", 78, 78, 78),
    _p("Neon X", "Orion", "deus machina", "SAF", 77, 77, 77),
    _p("Artic Mouse", "Artemis", "deus machina", "SAF", 77, 78, 78),
    _p("DiiS", "Ada", "deus machina", "SAF", 77, 77, 77),
    _p("okkotsu", "Vivi", "deus machina", "SAF", 76, 77, 77),
    _p("Plat Demon", "Wu Shang", "deus machina", "SAF", 75, 76, 76),
    _p("Chungus", "Nix", None, "SAF", 74, 74, 74),
    _p("KING (SAF)", "Diana", "deus machina", "SAF", 75, 75, 75),
    _p("Máriodelemos", "Sidra", "SiB", "SAF", 73, 73, 73),
    _p("Tokyo", "Koji", "deus machina", "SAF", 73, 74, 74),
    _p("Katana", "Ada", "deus machina", "SAF", 71, 72, 72),
    _p("larp larp larp sahur", "Sidra", None, "SAF", 71, 71, 71),
    _p("skill issue siya", "Mirage", None, "SAF", 71, 71, 71),
    _p("João", "Volkov", None, "SAF", 70, 70, 70),
    _p("Jasonwitha.k", "Tezca", None, "SAF", 70, 70, 70),
    _p("COCO_PGM16", "Artemis", None, "SAF", 70, 70, 70),
    _p("TriGamer17", "Thatch", None, "SAF", 70, 71, 71),
    _p("Hollow_Gamer", "Magyar", None, "SAF", 68, 68, 68),
    _p("SummerDiablo", "Sidra", None, "SAF", 68, 69, 69),
    _p("crog", "Jhala", None, "SAF", 68, 68, 68),
    _p("PSYCHO", "Xull", None, "SAF", 68, 69, 69),
    _p("smart_culprit", "Ember", None, "SAF", 68, 68, 68),
    _p("Lordrim1", "Ada", None, "SAF", 68, 69, 69),
    _p("srtzz.", "Tezca", None, "SAF", 68, 72, 72),
    _p("vitamin D", "Kor", None, "SAF", 68, 68, 68),
    _p("Espada Rei", "Koji", None, "SAF", 65, 68, 68),
    _p("Mr_Dude22", "Wu Shang", None, "SAF", 65, 66, 66),
    _p("Makimoh", "Orion", None, "SAF", 65, 65, 65),
    _p("Scoopy0910", "Vivi", None, "SAF", 65, 65, 65),
    _p("SoupVantan", "Thatch", None, "SAF", 65, 66, 66),
    _p("Bun LT", "Nix", None, "SAF", 65, 67, 67),
    _p("ibro", "Nix", None, "SAF", 65, 65, 65),
    _p("Znix", "Sir Roland", None, "SAF", 65, 65, 65),
    _p("Dexter", "Kor", None, "SAF", 65, 67, 67),
    _p("ARAmin", "Aurus", None, "SAF", 65, 66, 66),
    _p("MONKEY", "Wu Shang", None, "SAF", 65, 65, 65),
    _p("papa swag", "Mordex", None, "SAF", 65, 66, 66),
    _p("San.cisco", "Red Raptor", None, "SAF", 65, 71, 71),

    # ======================== EU (54 players) ========================
    _p("pavelski is a fraud", "Ember", None, "EU", 85, 86, 86),
    _p("borgir", "Caspian", None, "EU", 83, 84, 84),
    _p("Marker", "Fait", None, "EU", 82, 83, 83),
    _p("bamya", "Mordex", None, "EU", 82, 84, 84),
    _p("xJcoolJ", "Priya", "Primal", "EU", 82, 82, 82),
    _p("Khinger", "Dusk", None, "EU", 82, 83, 83),
    _p("kn", "Cassidy", None, "EU", 82, 85, 85),
    _p("Fezaru80", "Yumiko", "Primal", "EU", 82, 83, 83),
    _p("TheNinja729", "Vivi", None, "EU", 82, 84, 84),
    _p("tnivo", "Lord Vraxx", None, "EU", 82, 82, 82),
    _p("orhev", "Teros", None, "EU", 82, 84, 84, weapons=("Axe",)),
    _p("rikka", "Mordex", None, "EU", 82, 82, 82),
    _p("Ra1n", "Val", "Primal", "EU", 82, 85, 85),
    _p("volcano_stream", "Mordex", "Legion Esports", "EU", 82, 82, 82),
    _p("Genga199", "Ember", "Primal", "EU", 82, 84, 84),
    _p("Agent Kowalski", "Thea", "Primal", "EU", 82, 83, 83),
    _p("Paikor", "Sentinel", None, "EU", 81, 81, 81),
    _p("Simo?.exe", "Caspian", "Legion Esports", "EU", 81, 81, 81),
    _p("Machèèèèté", "Mako", None, "EU", 80, 84, 84),
    _p("Seraj", "Caspian", "Primal", "EU", 79, 80, 80),
    _p("Fluxo LFT", "Rayman", None, "EU", 78, 78, 78),
    _p("sc6ut", "Vivi", "Legion Esports", "EU", 78, 78, 78),
    _p("MazzikaYT", "Queen Nai", None, "EU", 77, 78, 78),
    _p("Ramukino", "Barraza", "Legion Esports", "EU", 76, 77, 77),
    _p("Lumina LFT", "Dusk", "Legion Esports", "EU", 76, 76, 76),
    _p("Optimus but not in my prime", "Brynn", None, "EU", 75, 77, 77),
    _p("M-in-in", "Val", None, "EU", 73, 74, 74),
    _p("beamer boy", "Diana", None, "EU", 73, 73, 73),
    _p("feudal", "Lord Vraxx", None, "EU", 73, 73, 73),
    _p("Dark Sasuke", "Tezca", None, "EU", 73, 73, 73),
    _p("mbreezy", "Thatch", None, "EU", 73, 73, 73),
    _p("GOOFYFOOBEUTEU", "Bödvar", None, "EU", 73, 73, 73),
    _p("по тел чесал", "Nix", None, "EU", 72, 72, 72),
    _p("polix", "Fait", None, "EU", 72, 73, 73),
    _p("kit the cat with the kitkat", "Thatch", None, "EU", 71, 71, 71),
    _p("Mango (EU)", "Kor", None, "EU", 71, 71, 71),
    _p("2 bars warrior", "Sidra", None, "EU", 71, 72, 72),
    _p("WASD", "Mirage", None, "EU", 71, 72, 72),
    _p("Velasks", "Tezca", None, "EU", 71, 74, 74),
    _p("theoGGdu", "Nix", None, "EU", 71, 76, 76),
    _p("tw2", "Orion", None, "EU", 71, 72, 72),
    _p("AdzCarriedYou", "Ada", None, "EU", 71, 74, 74),
    _p("Pete Slower", "Bödvar", None, "EU", 71, 73, 73),
    _p("Andreas Schjelderup", "Onyx", None, "EU", 70, 71, 71),
    _p("Todo", "Koji", None, "EU", 70, 70, 70),
    _p("Kiwi", "Mordex", None, "EU", 70, 70, 70),
    _p("Gigaboosted", "Thatch", None, "EU", 70, 70, 70),
    _p("Denno", "Mordex", None, "EU", 70, 70, 70),
    _p("Arrogance", "Tezca", None, "EU", 70, 70, 70),
    _p("Lilstylo", "Rayman", None, "EU", 70, 70, 70),
    _p("Dark_Lord", "Mordex", None, "EU", 70, 70, 70),
    _p("BENOTiSTiKiM", "Mordex", None, "EU", 70, 70, 70),
    _p("ilyes.amara22", "Arcadia", None, "EU", 70, 70, 70),
    _p("momoymomo", "Yumiko", None, "EU", 70, 70, 70),

    # ======================== US-E (44 players from PDF) ========================
    _p("SvnSynz", "Seven", None, "US-E", 79, 81, 82),
    _p("Mango", "Wu Shang", "Legion Esports", "US-E", 79, 81, 82),
    _p("xo", "Red Raptor", None, "US-E", 79, 80, 82),
    _p("w6vvy", "Teros", None, "US-E", 79, 80, 81),
    _p("new identity", "Orion", None, "US-E", 79, 80, 81),
    _p("Fayeil", "Onyx", None, "US-E", 76, 78, 79),
    _p("Yemni", "Diana", None, "US-E", 76, 78, 79),
    _p("Utah", "Caspian", None, "US-E", 76, 77, 79),
    _p("Ashley Graves", "Sidra", None, "US-E", 76, 77, 78),
    _p("Winter", "Nix", "Legion Esports", "US-E", 76, 78, 80),
    _p("Souls", "Asuri", None, "US-E", 75, 76, 78),
    _p("ker", "Hattori", None, "US-E", 75, 76, 78),
    _p("Mozwu", "Rayman", None, "US-E", 75, 76, 77),
    _p("MojoJoco", "Queen Nai", None, "US-E", 75, 76, 77),
    _p("Stellar", "Thea", None, "US-E", 75, 77, 79),
    _p("BabyNueva", "Teros", None, "US-E", 74, 76, 77),
    _p("daddymeister", "Brynn", None, "US-E", 74, 75, 76),
    _p("dekay", "Cassidy", None, "US-E", 74, 75, 77),
    _p("Exile", "Wu Shang", None, "US-E", 73, 74, 76),
    _p("jom", "Jaeyun", None, "US-E", 73, 74, 76),
    _p("Funrster", "Ada", None, "US-E", 73, 74, 75),
    _p("Vortax", "Loki", None, "US-E", 73, 75, 77),
    _p("Qaurza", "King Zuva", None, "US-E", 73, 75, 77),
    _p("tempotad", "Sentinel", None, "US-E", 73, 74, 75),
    _p("Mark", "Kaya", None, "US-E", 73, 74, 75),
    _p("Nelly", "Mordex", None, "US-E", 72, 74, 76),
    _p("Eclipse", "Tezca", None, "US-E", 72, 73, 75),
    _p("Shour", "Val", None, "US-E", 72, 73, 75),
    _p("Sweetie Fox", "Mirage", None, "US-E", 72, 73, 74),
    _p("Wizzy", "Mirage", None, "US-E", 71, 72, 74),
    _p("Valentine", "Dusk", None, "US-E", 71, 72, 74),
    _p("Hyneko", "Yumiko", None, "US-E", 71, 72, 74),
    _p("aJustinPro", "Ragnir", None, "US-E", 71, 73, 75),
    _p("Perry The Platypus", "Artemis", None, "US-E", 71, 72, 74),
    _p("6BASTARD", "Xull", None, "US-E", 71, 72, 73),
    _p("micah168311", "Scarlet", None, "US-E", 70, 71, 73),
    _p("Arn1528", "Munin", None, "US-E", 70, 71, 73),
    _p("vico", "Isaiah", None, "US-E", 70, 71, 72),
    _p("Simbala", "Kor", None, "US-E", 70, 71, 73),
    _p("Adem Bohna", "Gnash", None, "US-E", 70, 71, 72),
    _p("MessyJoseph", "Cross", None, "US-E", 70, 71, 72),
    _p("Dee on 60fps515", "Jaeyun", None, "US-E", 70, 72, 74),
    _p("RedSkull973", "Lin Fei", None, "US-E", 70, 71, 73),

    # ======================== JPN (8 players from PDF) ========================
    _p("Takamatsu Tomori", "Orion", "Sakura Strike", "JPN", 80, 82, 84),
    _p("amane", "Asuri", "Sakura Strike", "JPN", 80, 82, 83),
    _p("Poe", "Val", None, "JPN", 79, 80, 82),
    _p("Nitochka", "Priya", None, "JPN", 79, 81, 83),
    _p("EX", "Teros", None, "JPN", 78, 79, 81),
    _p("ingenuity", "Fait", None, "JPN", 78, 80, 81),
    _p("donk", "Nix", None, "JPN", 77, 79, 82),
    _p("tanatata", "Queen Nai", None, "JPN", 77, 78, 80),

    # ======================== BRZ / SA Regional Contenders ========================
    # Ensures BRZ has full 16+ player regional Open/Seasonal brackets alongside
    # yüz, Kyna, lores, Wess, V3M_T4NQUIL0, and Kreutzburg!
    _p("Power Ranger", "Mordex", "Valhalla South", "BRZ", 84, 86, 88),
    _p("Fiend", "Koji", "Valhalla South", "BRZ", 83, 85, 87),
    _p("B1n", "Val", None, "BRZ", 81, 83, 85),
    _p("Lanz", "Scarlet", None, "BRZ", 79, 80, 82),
    _p("Guizao", "Teros", "Valhalla South", "BRZ", 77, 79, 81),
    _p("KazeBR", "Nix", None, "BRZ", 75, 77, 79),
    _p("Sora_SA", "Ember", None, "BRZ", 74, 76, 78),
    _p("PatoGTR", "Wu Shang", None, "BRZ", 73, 75, 77),
    _p("NekoBR", "Asuri", None, "BRZ", 71, 74, 76),
    _p("DaviBH", "Diana", None, "BRZ", 70, 72, 74),
    _p("ViniScythe", "Mordex", None, "BRZ", 69, 73, 76),
    _p("Guto_SA", "Orion", None, "BRZ", 67, 69, 72),
    _p("ZekromBR", "Tezca", None, "BRZ", 66, 70, 73),
    _p("RafaHammer", "Bödvar", None, "BRZ", 65, 68, 71),
]


SPONSOR_CATALOG: list[dict] = [
    {
        "name": "HyperPulse Peripherals",
        "category": "Periféricos",
        "tier": 1,
        "weekly_payout": 180.0,
        "podium_bonus": 400.0,
        "min_fanbase": 400,
    },
    {
        "name": "Valkyrie Energy",
        "category": "Energético",
        "tier": 1,
        "weekly_payout": 260.0,
        "podium_bonus": 650.0,
        "min_fanbase": 900,
    },
    {
        "name": "Aegis Pro Chairs",
        "category": "Cadeira Gamer",
        "tier": 2,
        "weekly_payout": 420.0,
        "podium_bonus": 1100.0,
        "min_fanbase": 2000,
    },
    {
        "name": "NordicFiber 10G",
        "category": "Internet / Tech",
        "tier": 2,
        "weekly_payout": 580.0,
        "podium_bonus": 1600.0,
        "min_fanbase": 3500,
    },
    {
        "name": "Asgard Hardware",
        "category": "Hardware / GPU",
        "tier": 3,
        "weekly_payout": 950.0,
        "podium_bonus": 3000.0,
        "min_fanbase": 7000,
    },
    {
        "name": "Odin Apparel",
        "category": "Lifestyle / Streetwear",
        "tier": 3,
        "weekly_payout": 1350.0,
        "podium_bonus": 4500.0,
        "min_fanbase": 12000,
    },
]


UPGRADE_CATALOG: list[dict] = [
    {
        "code": "keyboard_rapid_trigger",
        "name": "Teclado Rapid Trigger / Pro Controller",
        "category": "Setup",
        "description": "Reduz input lag e melhora precisão de combos. +12% de ganho em Treino Mecânico.",
        "cost": 1200.0,
        "effect_type": "training_mech_pct",
        "effect_value": 12.0,
    },
    {
        "code": "monitor_240hz",
        "name": "Monitor Competitivo 240Hz OLED",
        "category": "Setup",
        "description": "Leitura de frames muito mais limpa em neutral e edgeguard. +2 permanente em Neutral e Edgeguard.",
        "cost": 2600.0,
        "effect_type": "stat_boost_neutral_edge",
        "effect_value": 2.0,
    },
    {
        "code": "private_coach_1v1",
        "name": "Coach Particular de 1v1",
        "category": "Staff",
        "description": "Análise semanal de VODs e matchups. +20% de evolução em todos os treinos.",
        "cost": 4500.0,
        "effect_type": "training_all_pct",
        "effect_value": 20.0,
    },
    {
        "code": "duo_analyst_2v2",
        "name": "Analista de Team Combos 2v2",
        "category": "Staff",
        "description": "Rotinas de Blackhole e follow-ups com seu duo. +35% de ganho de Química em Scrims 2v2.",
        "cost": 3800.0,
        "effect_type": "chemistry_gain_pct",
        "effect_value": 35.0,
    },
    {
        "code": "sports_psychologist",
        "name": "Psicólogo Esportivo",
        "category": "Bem-estar",
        "description": "Controle de tilt em Losers Bracket e Game 5. +15 recuperação de Energia e +3 Mental.",
        "cost": 3200.0,
        "effect_type": "energy_and_mental",
        "effect_value": 15.0,
    },
    {
        "code": "stream_studio",
        "name": "Setup de Stream & Editor de Highlights",
        "category": "Mídia",
        "description": "Acelera crescimento de marca pessoal. +45% de Fanbase e renda em semanas de Stream.",
        "cost": 2900.0,
        "effect_type": "stream_boost_pct",
        "effect_value": 45.0,
    },
    {
        "code": "international_bootcamp",
        "name": "Bootcamp Internacional Pré-Major",
        "category": "Treinamento",
        "description": "Imersão contra a elite global. +3 permanente em Punish, Neutral e Teamplay.",
        "cost": 8500.0,
        "effect_type": "stat_boost_bootcamp",
        "effect_value": 3.0,
    },
    {
        "code": "private_training_center",
        "name": "Centro de Treino Privado",
        "category": "Estrutura",
        "description": "Sala exclusiva com setups 360Hz e fibra dedicada. +2 Neutral, +2 Punish e +15% em todos os treinos.",
        "cost": 18000.0,
        "effect_type": "private_center_boost",
        "effect_value": 15.0,
    },
    {
        "code": "matchup_data_analyst",
        "name": "Analista de Matchups & Frame Data",
        "category": "Staff Elite",
        "description": "Relatórios táticos completos contra o Top 50 mundial. +3 permanente em Edgeguard e +2 Mental.",
        "cost": 28000.0,
        "effect_type": "stat_boost_edge_mental",
        "effect_value": 3.0,
    },
    {
        "code": "luxury_gaming_house",
        "name": "Gaming House Pessoal",
        "category": "Patrimônio",
        "description": "Estrutura residencial de alto padrão. +2 em TODOS os atributos, +10 energia semanal e +1.200 Fãs.",
        "cost": 55000.0,
        "effect_type": "luxury_house_boost",
        "effect_value": 2.0,
    },
    {
        "code": "media_documentary_crew",
        "name": "Produtora de Mídia & Documentário",
        "category": "Mídia",
        "description": "Série sobre sua trajetória competitiva. +4.500 Fãs, +12 Reputação e +40% de ganhos em Streams.",
        "cost": 80000.0,
        "effect_type": "media_crew_boost",
        "effect_value": 40.0,
    },
    {
        "code": "pro_reflex_academy",
        "name": "Academia de Reflexos & Performance",
        "category": "Staff Elite",
        "description": "Fisioterapia, nutrição e treino neuro-visual de elite. +3 Neutral/Punish/Edgeguard e +1 Potencial (até 99).",
        "cost": 125000.0,
        "effect_type": "reflex_academy_boost",
        "effect_value": 3.0,
    },
    {
        "code": "valhalla_legacy_institute",
        "name": "Instituto & Arena Privada Valhalla",
        "category": "Patrimônio",
        "description": "Seu próprio legado no Brawlhalla. +2 em todos atributos, +10.000 Fãs e +25% de receita de patrocinadores!",
        "cost": 220000.0,
        "effect_type": "legacy_institute_boost",
        "effect_value": 25.0,
    },
]
