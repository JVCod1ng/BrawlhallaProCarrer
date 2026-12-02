"""
Authentic Brawlhalla Ranked Tier Engine:
Maps live ELO + live Wins + live Regional Rank to official Brawlhalla Tiers, Banners, Icons, and Chains.

Official Valhallan Qualification (1v1 & 2v2):
  1. ELO >= 2000 (Diamond+)
  2. Wins >= 100 (strictly 100+ wins!)
  3. Live Regional Rank <= 100 (falling to #101+ in your region immediately demotes back to Diamond!)
"""

from dataclasses import asdict, dataclass
import sqlite3
from typing import Optional

from app.data.api_sync import get_org_tag

VALHALLAN_MIN_ELO = 2000
VALHALLAN_MIN_WINS = 100
VALHALLAN_MAX_REGION_RANK = 100


@dataclass(frozen=True)
class RankTierInfo:
    tier: str           # Valhallan | Diamond | Platinum | Gold | Silver | Bronze | Tin | Unranked
    tier_pt: str        # Valhallan | Diamante | Platina | Ouro | Prata | Bronze | Lata | MD10
    sub_roman: str      # I..V (empty for Diamond/Valhallan)
    sub_num: int        # 1..5 (5 = highest sub-tier, 0 for Diamond/Valhallan)
    color: str
    banner_url: str     # /assets/ranks/RankedBanner*.png
    icon_url: str       # /assets/rankingicons/*.webp (or fallback banner)
    chain_count: int    # 1..5 hanging chains on Banner (0 for Diamond/Valhallan)


TIER_BRACKETS = [
    ("Tin",      "Lata",     0,    909,  "#7c8798"),
    ("Bronze",   "Bronze",   910,  1129, "#b87344"),
    ("Silver",   "Prata",    1130, 1389, "#cbd5e1"),
    ("Gold",     "Ouro",     1390, 1679, "#f5be2c"),
    ("Platinum", "Platina",  1680, 1999, "#3bc4c4"),
    ("Diamond",  "Diamante", 2000, 9999, "#4aa8ff"),
]

# In Brawlhalla, Tier 1 (I) is the entry sub-tier and Tier 5 (V) is the highest before promotion!
SUB_ROMAN = ["I", "II", "III", "IV", "V"]


def get_live_valhallan_player_ids(conn: sqlite3.Connection, career_id: int) -> set[int]:
    """
    Single source of truth for live 1v1 Valhallans across all 9 regions:
    A player is Valhallan IFF live regional rank <= 100 AND elo_1v1 >= 2000 AND wins_1v1 >= 100.
    Anyone dropping to #101+ in their region or lacking 100 wins is immediately Diamond (NOT Valhallan).
    """
    rows = conn.execute(
        """
        SELECT id FROM (
            SELECT id, elo_1v1, wins_1v1,
                   ROW_NUMBER() OVER (
                       PARTITION BY region
                       ORDER BY elo_1v1 DESC, wins_1v1 DESC, id ASC
                   ) AS reg_rank
            FROM players
            WHERE career_id = ? AND elo_1v1 >= ?
        )
        WHERE reg_rank <= ? AND wins_1v1 >= ?
        """,
        (career_id, VALHALLAN_MIN_ELO, VALHALLAN_MAX_REGION_RANK, VALHALLAN_MIN_WINS),
    ).fetchall()
    return {int(r[0]) for r in rows}


def get_live_valhallan_duo_ids(conn: sqlite3.Connection, career_id: int) -> set[int]:
    """
    Single source of truth for live 2v2 Valhallan duos across all 9 regions:
    Calibrated active duo with live regional rank <= 100 AND elo_2v2 >= 2000 AND wins >= 100.
    """
    rows = conn.execute(
        """
        SELECT id FROM (
            SELECT id, elo_2v2, wins,
                   ROW_NUMBER() OVER (
                       PARTITION BY region
                       ORDER BY elo_2v2 DESC, wins DESC, id ASC
                   ) AS reg_rank
            FROM duos
            WHERE career_id = ? AND is_active = 1 AND md10_completed = 1 AND elo_2v2 >= ?
        )
        WHERE reg_rank <= ? AND wins >= ?
        """,
        (career_id, VALHALLAN_MIN_ELO, VALHALLAN_MAX_REGION_RANK, VALHALLAN_MIN_WINS),
    ).fetchall()
    return {int(r[0]) for r in rows}


def is_player_live_valhallan(
    conn: sqlite3.Connection,
    career_id: int,
    player_id: int,
    region: str,
    elo_1v1: int,
    wins_1v1: int,
) -> bool:
    """Fast indexed single-player live Valhallan check (Top 100 in region + 2000+ ELO + 100+ wins)."""
    if int(elo_1v1 or 0) < VALHALLAN_MIN_ELO or int(wins_1v1 or 0) < VALHALLAN_MIN_WINS:
        return False
    higher = conn.execute(
        """
        SELECT COUNT(*) FROM players
        WHERE career_id = ? AND region = ?
          AND (
              elo_1v1 > ?
              OR (elo_1v1 = ? AND wins_1v1 > ?)
              OR (elo_1v1 = ? AND wins_1v1 = ? AND id < ?)
          )
        """,
        (career_id, region, elo_1v1, elo_1v1, wins_1v1, elo_1v1, wins_1v1, player_id),
    ).fetchone()[0]
    return (higher + 1) <= VALHALLAN_MAX_REGION_RANK


def is_duo_live_valhallan(
    conn: sqlite3.Connection,
    career_id: int,
    duo_id: int,
    region: str,
    elo_2v2: int,
    wins: int,
    md10_completed: bool,
) -> bool:
    """Fast indexed single-duo live Valhallan check (calibrated + Top 100 in region + 2000+ ELO + 100+ wins)."""
    if not md10_completed or int(elo_2v2 or 0) < VALHALLAN_MIN_ELO or int(wins or 0) < VALHALLAN_MIN_WINS:
        return False
    higher = conn.execute(
        """
        SELECT COUNT(*) FROM duos
        WHERE career_id = ? AND is_active = 1 AND md10_completed = 1 AND region = ?
          AND (
              elo_2v2 > ?
              OR (elo_2v2 = ? AND wins > ?)
              OR (elo_2v2 = ? AND wins = ? AND id < ?)
          )
        """,
        (career_id, region, elo_2v2, elo_2v2, wins, elo_2v2, wins, duo_id),
    ).fetchone()[0]
    return (higher + 1) <= VALHALLAN_MAX_REGION_RANK


def get_rank_tier_info(
    elo: int,
    wins: int = 0,
    region_rank: Optional[int] = None,
    api_tier: Optional[str] = None,
    is_valhallan_override: Optional[bool] = None,
) -> RankTierInfo:
    elo_i = int(elo)
    wins_i = int(wins or 0)

    # STRICT authentic Valhallan qualification (never blindly trusts stale api_tier!):
    # Requires Top 100 live regional rank + ELO >= 2000 + Wins >= 100.
    if is_valhallan_override is not None:
        is_valhallan = bool(is_valhallan_override) and elo_i >= VALHALLAN_MIN_ELO and wins_i >= VALHALLAN_MIN_WINS
    else:
        is_valhallan = (
            region_rank is not None
            and region_rank <= VALHALLAN_MAX_REGION_RANK
            and elo_i >= VALHALLAN_MIN_ELO
            and wins_i >= VALHALLAN_MIN_WINS
        )

    if is_valhallan:
        return RankTierInfo(
            tier="Valhallan",
            tier_pt="Valhallan",
            sub_roman="",
            sub_num=0,
            color="#c084fc",
            banner_url="/assets/ranks/RankedBannerValhallan.png",
            icon_url="/assets/rankingicons/Valhallan.webp",
            chain_count=0,
        )

    for idx, (en, pt, lo, hi, color) in enumerate(TIER_BRACKETS):
        if elo_i <= hi or idx == len(TIER_BRACKETS) - 1:
            if en == "Diamond":
                return RankTierInfo(
                    tier="Diamond",
                    tier_pt="Diamante",
                    sub_roman="",
                    sub_num=0,
                    color=color,
                    banner_url="/assets/ranks/RankedBannerDiamond.png",
                    icon_url="/assets/rankingicons/Diamond.webp",
                    chain_count=0,
                )
            span = max(1, hi - lo + 1)
            sub_idx = min(4, max(0, int((elo_i - lo) / (span / 5.0))))
            sub_num = sub_idx + 1  # 1..5
            sub_rom = SUB_ROMAN[sub_idx]

            if en in ("Platinum", "Silver"):
                banner = f"/assets/ranks/RankedBanner{en}{sub_num}.png"
            elif en == "Gold":
                banner = "/assets/ranks/RankedBannerGold1.png" if sub_num == 1 else "/assets/ranks/RankedBannerGold.png"
            else:
                banner = f"/assets/ranks/RankedBanner{en}.png"

            if en in ("Platinum", "Gold"):
                icon = f"/assets/rankingicons/{en} {sub_num}.webp"
            else:
                icon = banner

            return RankTierInfo(
                tier=en,
                tier_pt=pt,
                sub_roman=sub_rom,
                sub_num=sub_num,
                color=color,
                banner_url=banner,
                icon_url=icon,
                chain_count=sub_num,
            )

    return RankTierInfo(
        tier="Tin",
        tier_pt="Lata",
        sub_roman="V",
        sub_num=1,
        color="#7c8798",
        banner_url="/assets/ranks/RankedBannerTin.png",
        icon_url="/assets/ranks/RankedBannerTin.png",
        chain_count=1,
    )


def format_tagged_name(name: str, org_name: Optional[str], org_tag: Optional[str] = None) -> str:
    """Formats player name with org tag like 'KD | yüz' or custom user ORG tag 'VTX | Nerd' without duplicating existing prefix."""
    if "|" in name:
        return name
    if org_tag and org_tag.strip():
        return f"{org_tag.strip().upper()} | {name}"
    if not org_name:
        return name
    tag = get_org_tag(org_name)
    return f"{tag} | {name}" if tag else name


def rank_info_dict(
    elo: int,
    wins: int = 0,
    region_rank: Optional[int] = None,
    api_tier: Optional[str] = None,
    is_valhallan_override: Optional[bool] = None,
) -> dict:
    return asdict(
        get_rank_tier_info(
            elo,
            wins=wins,
            region_rank=region_rank,
            api_tier=api_tier,
            is_valhallan_override=is_valhallan_override,
        )
    )


def unranked_rank_info_dict() -> dict:
    """Official Brawlhalla Unranked banner info for newly formed 2v2 duos in MD10 placement."""
    return asdict(
        RankTierInfo(
            tier="Unranked",
            tier_pt="MD10 (Calibrando)",
            sub_roman="",
            sub_num=0,
            color="#94a3b8",
            banner_url="/assets/ranks/RankedBannerUnranked.png",
            icon_url="/assets/ranks/RankedBannerUnranked.png",
            chain_count=0,
        )
    )
