"""Authentic Brawlhalla Competitive Tournament Maps (1v1 & 2v2) + LevelIDs."""

TOURNAMENT_MAPS_1V1: list[str] = [
    "Small Brawlhalla",
    "Mammoth Fortress",
    "Demon Island",
    "Apocalypse",
    "Miami Dome",
    "Small Fangwild",
    "Small Enigma",
    "Small Grumpy Temple",
    "Small Galvan Prime",
    "Crystal Temple",
]

TOURNAMENT_MAPS_2V2: list[str] = [
    "Small Brawlhalla",
    "Mammoth Fortress",
    "Blackguard Keep",
    "Miami Dome",
    "Demon Island",
    "Apocalypse",
    "Twilight Grove",
    "Small Fangwild",
    "Shipwreck Falls",
    "Crystal Temple",
]

# Common Brawlhalla LevelIDs seen in .replay headers
LEVEL_ID_TO_NAME: dict[int, str] = {
    1: "Twilight Grove",
    2: "Kings Pass",
    3: "Thundergard Stadium",
    4: "Titan's End",
    5: "Blackguard Keep",
    6: "The Great Hall",
    7: "Mammoth Fortress",
    8: "Shipwreck Falls",
    9: "Grumpy Temple",
    10: "The Enigma",
    11: "Small Brawlhalla",
    12: "Small Kings Pass",
    13: "Small Thundergard Stadium",
    14: "Small Blackguard Keep",
    15: "Small Great Hall",
    16: "Small Mammoth Fortress",
    17: "Small Grumpy Temple",
    18: "Small Enigma",
    19: "Miami Dome",
    20: "Small Fangwild",
    21: "Apocalypse",
    22: "Demon Island",
    23: "Crystal Temple",
    24: "Small Galvan Prime",
}


def level_id_to_map_name(level_id: int) -> str:
    return LEVEL_ID_TO_NAME.get(level_id, f"Stage #{level_id}")
