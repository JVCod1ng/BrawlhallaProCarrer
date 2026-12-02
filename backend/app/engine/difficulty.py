"""Maps internal player Overall (50-99) to native Brawlhalla Bot Difficulties."""

from dataclasses import dataclass


@dataclass(frozen=True)
class BotDifficultyInfo:
    difficulty: str
    tier_label: str
    color: str
    effective_ovr: int


def overall_to_bot_difficulty(overall: int, chemistry_bonus: int = 0) -> BotDifficultyInfo:
    """
    Converts player Overall (+ optional 2v2 duo chemistry modifier) into
    Brawlhalla's 5 native bot difficulties for Custom Room setup.

    Ranges calibrated to the real spreadsheet scale (64-96):
      <= 65   -> Easy     (Gold / Low Plat)
      66 - 71 -> Medium   (Plat / Low Diamond)
      72 - 77 -> Hard     (Diamond)
      78 - 85 -> Extreme  (High Valhallan / Regional Contender)
      >= 86   -> Chosen   (World Elite / Tier 1 Pro)
    """
    eff = max(50, min(99, int(overall) + int(chemistry_bonus)))
    if eff <= 65:
        return BotDifficultyInfo("Easy", "Amador / Gold", "#94a3b8", eff)
    if eff <= 71:
        return BotDifficultyInfo("Medium", "Challenger / Plat", "#22c55e", eff)
    if eff <= 77:
        return BotDifficultyInfo("Hard", "Diamond / Contender", "#38bdf8", eff)
    if eff <= 85:
        return BotDifficultyInfo("Extreme", "Valhallan / Regional Pro", "#a855f7", eff)
    return BotDifficultyInfo("Chosen", "World Elite / BCX Tier", "#f59e0b", eff)


def chemistry_to_bot_modifier(chemistry: int, same_org: bool = False) -> int:
    """High 2v2 chemistry boosts your AI partner's effective level; teammates from the same ORG get +2 extra synergy OVR!"""
    org_bonus = 2 if same_org else 0
    if chemistry >= 85:
        return 4 + org_bonus
    if chemistry >= 70:
        return 2 + org_bonus
    if chemistry <= 35:
        return -3 + org_bonus
    if chemistry <= 48:
        return -1 + org_bonus
    return org_bonus
