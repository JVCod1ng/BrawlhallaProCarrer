"""Authentic Brawlhalla Legends catalog (through Morgwyn), HeroID mapping, and official portrait files."""

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class LegendInfo:
    hero_id: int
    name: str
    weapon1: str
    weapon2: str
    strength: int
    dexterity: int
    defense: int
    speed: int
    portrait_file: str


LEGENDS: list[LegendInfo] = [
    LegendInfo(3, "Bödvar", "Hammer", "Sword", 6, 6, 5, 5, "bodvar.png"),
    LegendInfo(4, "Cassidy", "Blasters", "Hammer", 6, 8, 4, 4, "cassidy.png"),
    LegendInfo(5, "Orion", "Rocket Lance", "Spear", 4, 6, 6, 6, "orion.png"),
    LegendInfo(6, "Lord Vraxx", "Rocket Lance", "Blasters", 4, 8, 4, 6, "lordvraxx.png"),
    LegendInfo(7, "Gnash", "Hammer", "Spear", 7, 3, 5, 7, "gnash.png"),
    LegendInfo(8, "Queen Nai", "Spear", "Katars", 7, 4, 8, 3, "queennai.png"),
    LegendInfo(9, "Lucien", "Katars", "Blasters", 3, 5, 6, 8, "luciano.png"),
    LegendInfo(10, "Hattori", "Sword", "Spear", 4, 6, 4, 8, "hattori.png"),
    LegendInfo(11, "Sir Roland", "Rocket Lance", "Sword", 5, 5, 8, 4, "sirroland.png"),
    LegendInfo(12, "Scarlet", "Hammer", "Rocket Lance", 8, 5, 5, 4, "scarlet.png"),
    LegendInfo(13, "Thatch", "Sword", "Blasters", 7, 5, 3, 7, "thatch.png"),
    LegendInfo(14, "Ada", "Blasters", "Spear", 6, 7, 3, 6, "ada.png"),
    LegendInfo(15, "Sentinel", "Hammer", "Katars", 5, 4, 7, 6, "sentinel.png"),
    LegendInfo(16, "Teros", "Axe", "Hammer", 8, 3, 6, 5, "teros.png"),
    LegendInfo(17, "Red Raptor", "Battle Boots", "Orb", 6, 6, 4, 6, "redraptor.png"),
    LegendInfo(18, "Ember", "Bow", "Katars", 6, 6, 3, 7, "ember.png"),
    LegendInfo(19, "Brynn", "Axe", "Spear", 5, 5, 5, 7, "brynn.png"),
    LegendInfo(20, "Asuri", "Katars", "Sword", 4, 7, 5, 6, "asuri.png"),
    LegendInfo(21, "Barraza", "Axe", "Blasters", 6, 4, 8, 4, "barraza.png"),
    LegendInfo(22, "Ulgrim", "Axe", "Rocket Lance", 6, 3, 7, 6, "ulgrim.png"),
    LegendInfo(23, "Azoth", "Bow", "Axe", 7, 5, 6, 4, "azoth.png"),
    LegendInfo(24, "Koji", "Bow", "Sword", 5, 8, 4, 5, "koji.png"),
    LegendInfo(25, "Diana", "Bow", "Blasters", 5, 6, 5, 6, "diana.png"),
    LegendInfo(26, "Jhala", "Axe", "Sword", 7, 7, 3, 5, "jhala.png"),
    LegendInfo(27, "Loki", "Katars", "Scythe", 4, 8, 5, 5, "loki.png"),
    LegendInfo(28, "Kor", "Gauntlets", "Hammer", 6, 5, 7, 4, "kor.png"),
    LegendInfo(29, "Wu Shang", "Gauntlets", "Spear", 5, 7, 5, 5, "wushang.png"),
    LegendInfo(30, "Val", "Gauntlets", "Sword", 4, 5, 6, 7, "val.png"),
    LegendInfo(31, "Ragnir", "Katars", "Axe", 5, 6, 6, 5, "ragnir.png"),
    LegendInfo(32, "Cross", "Blasters", "Gauntlets", 7, 4, 6, 5, "cross.png"),
    LegendInfo(33, "Mirage", "Scythe", "Spear", 7, 6, 4, 5, "mirage.png"),
    LegendInfo(34, "Nix", "Scythe", "Blasters", 4, 5, 7, 6, "nix.png"),
    LegendInfo(35, "Mordex", "Scythe", "Gauntlets", 6, 4, 5, 7, "mordex.png"),
    LegendInfo(36, "Yumiko", "Bow", "Hammer", 4, 7, 4, 7, "yumiko.png"),
    LegendInfo(37, "Artemis", "Rocket Lance", "Scythe", 5, 5, 4, 8, "artemos.png"),
    LegendInfo(38, "Caspian", "Gauntlets", "Katars", 7, 5, 4, 6, "caspian.png"),
    LegendInfo(39, "Sidra", "Cannon", "Sword", 6, 4, 6, 6, "sidra.png"),
    LegendInfo(40, "Xull", "Cannon", "Axe", 9, 4, 5, 4, "xull.png"),
    LegendInfo(41, "Isaiah", "Cannon", "Blasters", 5, 6, 7, 4, "isaiah.png"),
    LegendInfo(42, "Kaya", "Spear", "Bow", 4, 4, 7, 7, "kaya.png"),
    LegendInfo(43, "Jiro", "Sword", "Scythe", 5, 7, 3, 7, "jiro.png"),
    LegendInfo(44, "Lin Fei", "Katars", "Cannon", 3, 8, 4, 7, "linfei.png"),
    LegendInfo(45, "Zariel", "Gauntlets", "Bow", 7, 4, 7, 4, "zariel.png"),
    LegendInfo(46, "Rayman", "Gauntlets", "Axe", 5, 5, 6, 6, "rayman.png"),
    LegendInfo(47, "Dusk", "Spear", "Orb", 6, 7, 4, 5, "dusk.png"),
    LegendInfo(48, "Fait", "Scythe", "Orb", 7, 4, 4, 7, "fait.png"),
    LegendInfo(49, "Thor", "Hammer", "Orb", 6, 4, 7, 5, "thor.png"),
    LegendInfo(50, "Petra", "Gauntlets", "Orb", 8, 4, 4, 6, "petra.png"),
    LegendInfo(51, "Vector", "Rocket Lance", "Bow", 5, 4, 6, 7, "vector.png"),
    LegendInfo(52, "Volkov", "Axe", "Scythe", 4, 8, 6, 4, "volkov.png"),
    LegendInfo(53, "Onyx", "Gauntlets", "Cannon", 5, 4, 8, 5, "onyx.png"),
    LegendInfo(54, "Jaeyun", "Sword", "Greatsword", 6, 5, 5, 6, "jaeyun.png"),
    LegendInfo(55, "Mako", "Katars", "Greatsword", 6, 4, 4, 8, "mako.png"),
    LegendInfo(56, "Magyar", "Hammer", "Greatsword", 5, 4, 9, 4, "magyar.png"),
    LegendInfo(57, "Reno", "Blasters", "Orb", 4, 7, 6, 5, "reno.png"),
    LegendInfo(58, "Munin", "Bow", "Scythe", 5, 6, 4, 7, "munin.png"),
    LegendInfo(59, "Arcadia", "Spear", "Greatsword", 7, 7, 4, 4, "arcadia.png"),
    LegendInfo(60, "Ezio", "Sword", "Orb", 5, 7, 4, 6, "ezio.png"),
    LegendInfo(61, "Seven", "Spear", "Cannon", 7, 3, 8, 4, "seven.png"),
    LegendInfo(62, "Thea", "Battle Boots", "Rocket Lance", 4, 6, 3, 9, "thea.png"),
    LegendInfo(63, "Tezca", "Battle Boots", "Gauntlets", 7, 5, 5, 5, "tezca.png"),
    LegendInfo(64, "Vivi", "Battle Boots", "Blasters", 5, 6, 4, 7, "vivi.png"),
    LegendInfo(65, "Imugi", "Axe", "Greatsword", 8, 3, 8, 3, "imundo.png"),
    LegendInfo(66, "King Zuva", "Hammer", "Battle Boots", 8, 4, 6, 4, "kingzuva.png"),
    LegendInfo(67, "Priya", "Chakram", "Sword", 4, 6, 5, 7, "priyagodlindaeba.png"),
    LegendInfo(68, "Ransom", "Chakram", "Bow", 7, 5, 3, 7, "ransom.png"),
    # --- Post-Ransom Legends ---
    LegendInfo(69, "Lady Vera", "Chakram", "Scythe", 3, 7, 8, 4, "ladyvelha.png"),
    LegendInfo(70, "Rupture", "Katars", "Rocket Lance", 9, 2, 4, 7, "rupture.png"),
    LegendInfo(71, "Aurus", "Chakram", "Spear", 6, 5, 5, 6, "aurus.png"),
    LegendInfo(72, "Qinghua & Baobao", "Cannon", "Orb", 5, 4, 5, 8, "qinghua.png"),
    LegendInfo(73, "Morgwyn", "Greatsword", "Gauntlets", 8, 8, 3, 3, "morgwyn.webp"),
]

ALL_WEAPONS: list[str] = sorted({w for leg in LEGENDS for w in (leg.weapon1, leg.weapon2)})

LEGENDS_BY_NAME: dict[str, LegendInfo] = {leg.name.lower(): leg for leg in LEGENDS}
LEGENDS_BY_ID: dict[int, LegendInfo] = {leg.hero_id: leg for leg in LEGENDS}

LEGEND_ALIASES: dict[str, str] = {
    "bodvar": "Bödvar",
    "bödvar": "Bödvar",
    "cassady": "Cassidy",
    "sentine": "Sentinel",
    "quenn nai": "Queen Nai",
    "queennai": "Queen Nai",
    "onix": "Onyx",
    "tezca": "Tezca",
    "aurus": "Aurus",
    "sirroland": "Sir Roland",
    "lordvraxx": "Lord Vraxx",
    "wushang": "Wu Shang",
    "linfei": "Lin Fei",
    "redraptor": "Red Raptor",
    "kingzuva": "King Zuva",
    "ladyvera": "Lady Vera",
    "lady vera": "Lady Vera",
    "ladyvelha": "Lady Vera",
    "rupture": "Rupture",
    "qinghua": "Qinghua & Baobao",
    "quinghua": "Qinghua & Baobao",
    "quinghua & baobao": "Qinghua & Baobao",
    "qinghua & baobao": "Qinghua & Baobao",
    "baobao": "Qinghua & Baobao",
    "morgwyn": "Morgwyn",
}

WEAPON_ALIASES: dict[str, str] = {
    "blaster": "Blasters",
    "blasters": "Blasters",
    "guns": "Blasters",
    "arco": "Bow",
    "bow": "Bow",
    "boots": "Battle Boots",
    "battle boots": "Battle Boots",
    "gs": "Greatsword",
    "greatsword": "Greatsword",
    "foice": "Scythe",
    "scythe": "Scythe",
    "gauntled": "Gauntlets",
    "gountled": "Gauntlets",
    "gauntlet": "Gauntlets",
    "gauntlets": "Gauntlets",
    "rocket": "Rocket Lance",
    "lance": "Rocket Lance",
    "rocket lance": "Rocket Lance",
    "sword": "Sword",
    "espada": "Sword",
    "hammer": "Hammer",
    "martelo": "Hammer",
    "axe": "Axe",
    "machado": "Axe",
    "spear": "Spear",
    "lanca": "Spear",
    "lança": "Spear",
    "katars": "Katars",
    "katar": "Katars",
    "cannon": "Cannon",
    "canhao": "Cannon",
    "orb": "Orb",
    "magic orb": "Orb",
    "chakram": "Chakram",
}


def normalize_legend(raw: Optional[str], fallback: str = "Bödvar") -> str:
    if not raw or not raw.strip():
        return fallback
    key = " ".join(raw.strip().lower().split())
    if key in LEGENDS_BY_NAME:
        return LEGENDS_BY_NAME[key].name
    if key in LEGEND_ALIASES:
        return LEGEND_ALIASES[key]
    compact = key.replace(" ", "")
    if compact in LEGEND_ALIASES:
        return LEGEND_ALIASES[compact]
    for name_low, info in LEGENDS_BY_NAME.items():
        if name_low.startswith(key) or key in name_low:
            return info.name
    return fallback


def normalize_weapon(raw: Optional[str]) -> Optional[str]:
    if not raw or not raw.strip():
        return None
    key = " ".join(raw.strip().lower().split())
    return WEAPON_ALIASES.get(key, raw.strip().title())


def get_legend_info(name: str) -> LegendInfo:
    canonical = normalize_legend(name)
    return LEGENDS_BY_NAME[canonical.lower()]


def legend_portrait_url(name: str) -> str:
    info = get_legend_info(name)
    return f"/assets/legends/{info.portrait_file}"


def hero_id_to_legend_name(hero_id: int) -> str:
    info = LEGENDS_BY_ID.get(hero_id)
    return info.name if info else f"Legend #{hero_id}"
