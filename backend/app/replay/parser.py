"""
Native Python Brawlhalla .replay Binary Parser.

Brawlhalla .replay files are XOR-obfuscated with a fixed 16-byte key,
zlib-compressed, and then bit-packed (big-endian bit stream) with opcodes:
  1: Frame inputs
  2: End of replay
  3: Header (random seed, game settings, level/map ID, player entities & legends)
  4: Match end / player stats block
  5: Faces / taunts
  6: Final results (entity_id -> placement)
  7: Deaths (entity_id + timestamp in ms -> computes exact stocks remaining!)
  8: Invalid / corrupted marker
"""

from dataclasses import dataclass, field, asdict
from pathlib import Path
import re
import zlib
from typing import Optional

from app.data.legends import hero_id_to_legend_name
from app.data.maps import level_id_to_map_name

BRAWLHALLA_REPLAY_XOR_KEY = bytes([
    0x6B, 0x10, 0xDE, 0x3C, 0x44, 0x4B, 0xD1, 0x46,
    0xA0, 0x10, 0x52, 0xC1, 0xB2, 0x31, 0xD3, 0x6A,
])


class BitReader:
    """Big-endian arbitrary bit-length stream reader matching Brawlhalla's replay bitstream."""

    def __init__(self, data: bytes) -> None:
        self.data = data
        self.bit_pos = 0
        self.total_bits = len(data) * 8

    @property
    def remaining_bits(self) -> int:
        return self.total_bits - self.bit_pos

    def read_bits(self, n: int) -> int:
        if n <= 0:
            return 0
        if self.bit_pos + n > self.total_bits:
            raise EOFError("Unexpected end of replay bitstream")
        val = 0
        for _ in range(n):
            byte_idx = self.bit_pos >> 3
            bit_idx = 7 - (self.bit_pos & 7)
            val = (val << 1) | ((self.data[byte_idx] >> bit_idx) & 1)
            self.bit_pos += 1
        return val

    def read_bool(self) -> bool:
        return self.read_bits(1) == 1

    def read_uint8(self) -> int:
        return self.read_bits(8)

    def read_uint16(self) -> int:
        return self.read_bits(16)

    def read_uint32(self) -> int:
        return self.read_bits(32)

    def read_string(self) -> str:
        length = self.read_uint16()
        if length > 512:
            raise ValueError(f"Suspicious string length {length} in replay")
        raw = bytes(self.read_uint8() for _ in range(length))
        return raw.decode("utf-8", errors="replace")


class BitWriter:
    """Big-endian bit writer used for synthetic replay generation in automated tests."""

    def __init__(self) -> None:
        self._bits: list[int] = []

    def write_bits(self, value: int, n: int) -> None:
        for shift in range(n - 1, -1, -1):
            self._bits.append((value >> shift) & 1)

    def write_bool(self, flag: bool) -> None:
        self.write_bits(1 if flag else 0, 1)

    def write_uint16(self, value: int) -> None:
        self.write_bits(value, 16)

    def write_uint32(self, value: int) -> None:
        self.write_bits(value, 32)

    def write_string(self, text: str) -> None:
        encoded = text.encode("utf-8")
        self.write_uint16(len(encoded))
        for b in encoded:
            self.write_bits(b, 8)

    def to_bytes(self) -> bytes:
        pad = (8 - (len(self._bits) % 8)) % 8
        bits = self._bits + [0] * pad
        out = bytearray()
        for i in range(0, len(bits), 8):
            byte = 0
            for b in bits[i : i + 8]:
                byte = (byte << 1) | b
            out.append(byte)
        return bytes(out)


@dataclass
class ReplayEntity:
    entity_id: int
    name: str
    team: int
    hero_id: int
    legend_name: str
    is_bot: bool = False
    deaths: int = 0
    stocks_remaining: int = 0
    placement: Optional[int] = None


@dataclass
class ParsedReplay:
    filename: str
    patch_version: Optional[str] = None
    format_version: Optional[int] = None
    map_name: str = "Small Brawlhalla"
    starting_stocks: int = 3
    duration_seconds: int = 180
    entities: list[ReplayEntity] = field(default_factory=list)
    winner_entity_ids: list[int] = field(default_factory=list)
    winner_names: list[str] = field(default_factory=list)
    winner_stocks_remaining: int = 1
    partial: bool = False
    note: Optional[str] = None

    def to_dict(self) -> dict:
        d = asdict(self)
        return d


def xor_replay_bytes(raw: bytes) -> bytes:
    klen = len(BRAWLHALLA_REPLAY_XOR_KEY)
    return bytes(b ^ BRAWLHALLA_REPLAY_XOR_KEY[i % klen] for i, b in enumerate(raw))


def decompress_replay(raw: bytes) -> bytes:
    """Attempts XOR+zlib decompression first (standard Brawlhalla), then plain zlib."""
    try:
        return zlib.decompress(xor_replay_bytes(raw))
    except zlib.error:
        pass
    try:
        return zlib.decompress(raw)
    except zlib.error as exc:
        raise ValueError("Arquivo .replay inválido ou incompatível com zlib/XOR") from exc


def parse_filename_metadata(filename: str) -> tuple[Optional[str], Optional[str]]:
    """Extracts patch tag and map name from standard Brawlhalla replay filenames like '[9.02] SmallBrawlhalla (1).replay'."""
    stem = Path(filename).stem
    patch = None
    m_patch = re.match(r"\[([^\]]+)\]\s*(.+)", stem)
    rest = stem
    if m_patch:
        patch = m_patch.group(1).strip()
        rest = m_patch.group(2).strip()
    # Strip trailing copy/timestamp suffixes in parentheses
    map_candidate = re.sub(r"\s*\([^)]*\)\s*$", "", rest).strip()
    # Convert CamelCase 'SmallBrawlhalla' -> 'Small Brawlhalla'
    if map_candidate and " " not in map_candidate:
        map_candidate = re.sub(r"(?<!^)(?=[A-Z])", " ", map_candidate)
    return patch, (map_candidate or None)


def parse_replay_bytes(raw: bytes, filename: str = "match.replay") -> ParsedReplay:
    patch, fname_map = parse_filename_metadata(filename)
    parsed = ParsedReplay(filename=filename, patch_version=patch, map_name=fname_map or "Small Brawlhalla")

    try:
        inflated = decompress_replay(raw)
    except ValueError as exc:
        parsed.partial = True
        parsed.note = f"{exc}. Metadados extraídos apenas pelo nome do arquivo."
        return parsed

    reader = BitReader(inflated)
    deaths_log: list[tuple[int, int]] = []  # (entity_id, timestamp_ms)
    results_map: dict[int, int] = {}  # entity_id -> placement
    entities_map: dict[int, ReplayEntity] = {}
    last_timestamp_ms = 0

    try:
        parsed.format_version = reader.read_uint32()

        while reader.remaining_bits >= 4:
            opcode = reader.read_bits(4)
            if opcode == 2:  # End of replay
                break
            elif opcode == 3:  # Header + game settings + entities
                _random_seed = reader.read_uint32()
                _flags = reader.read_uint32()
                _max_players = reader.read_uint32()
                _max_duration = reader.read_uint32()
                _round_duration = reader.read_uint32()
                starting_lives = reader.read_uint32()
                if 1 <= starting_lives <= 10:
                    parsed.starting_stocks = starting_lives
                _scoring_type = reader.read_uint32()
                _score_to_win = reader.read_uint32()
                _game_speed = reader.read_uint32()
                _damage_ratio = reader.read_uint32()
                level_id = reader.read_uint32()
                if level_id > 0:
                    mapped = level_id_to_map_name(level_id)
                    if not mapped.startswith("Stage #") or not fname_map:
                        parsed.map_name = mapped
                _hero_count = reader.read_uint16()

                # Read entities until sentinel bool == False
                while reader.remaining_bits > 0 and reader.read_bool():
                    ent_id = reader.read_uint32()
                    name = reader.read_string()
                    team = reader.read_uint32()
                    hero_id = reader.read_uint32()
                    is_bot = reader.read_bool()
                    entities_map[ent_id] = ReplayEntity(
                        entity_id=ent_id,
                        name=name,
                        team=team,
                        hero_id=hero_id,
                        legend_name=hero_id_to_legend_name(hero_id),
                        is_bot=is_bot,
                    )
            elif opcode == 1:  # Frame inputs
                while reader.remaining_bits > 0 and reader.read_bool():
                    _ent_id = reader.read_bits(5)
                    count = reader.read_uint32()
                    for _ in range(count):
                        ts = reader.read_uint32()
                        if ts > last_timestamp_ms:
                            last_timestamp_ms = ts
                        if reader.read_bool():
                            _input_state = reader.read_bits(14)
            elif opcode == 4:  # Match end timestamp
                end_ts = reader.read_uint32()
                if end_ts > last_timestamp_ms:
                    last_timestamp_ms = end_ts
            elif opcode == 6:  # Results (placement per entity)
                _length = reader.read_uint32()
                while reader.remaining_bits > 0 and reader.read_bool():
                    ent_id = reader.read_bits(5)
                    placement = reader.read_uint16()
                    results_map[ent_id] = placement
            elif opcode == 7:  # Deaths (entity_id + timestamp_ms)
                while reader.remaining_bits > 0 and reader.read_bool():
                    ent_id = reader.read_bits(5)
                    ts = reader.read_uint32()
                    deaths_log.append((ent_id, ts))
                    if ts > last_timestamp_ms:
                        last_timestamp_ms = ts
            elif opcode in (5, 8):
                # Faces / Invalid marker
                if opcode == 8:
                    break
                while reader.remaining_bits > 0 and reader.read_bool():
                    _ent_id = reader.read_bits(5)
                    _ts = reader.read_uint32()
            else:
                parsed.partial = True
                parsed.note = f"Opcode desconhecido ({opcode}) — possível mudança de patch; dados parciais preservados."
                break
    except (EOFError, ValueError) as exc:
        parsed.partial = True
        parsed.note = f"Leitura binária parcial ({exc}). Confira os campos antes de confirmar."

    # Compute deaths, stocks remaining, duration, and winners
    for ent_id, _ts in deaths_log:
        if ent_id in entities_map:
            entities_map[ent_id].deaths += 1

    for ent_id, ent in entities_map.items():
        ent.stocks_remaining = max(0, parsed.starting_stocks - ent.deaths)
        if ent_id in results_map:
            ent.placement = results_map[ent_id]

    if last_timestamp_ms > 0:
        parsed.duration_seconds = max(15, round(last_timestamp_ms / 1000))

    entities = list(entities_map.values())
    parsed.entities = entities

    # Determine winner(s): prefer placement == 1, fallback to highest stocks_remaining
    winners = [e for e in entities if e.placement == 1]
    if not winners and entities:
        max_stocks = max(e.stocks_remaining for e in entities)
        winners = [e for e in entities if e.stocks_remaining == max_stocks and max_stocks > 0]

    parsed.winner_entity_ids = [w.entity_id for w in winners]
    parsed.winner_names = [w.name for w in winners]
    if winners:
        parsed.winner_stocks_remaining = max(1, max(w.stocks_remaining for w in winners))

    return parsed


def parse_replay_file(path: Path) -> ParsedReplay:
    raw = path.read_bytes()
    return parse_replay_bytes(raw, filename=path.name)


def build_synthetic_replay_bytes(
    entities: list[dict],
    deaths: list[tuple[int, int]],
    results: dict[int, int],
    level_id: int = 11,
    starting_stocks: int = 3,
    end_timestamp_ms: int = 185000,
    version: int = 248,
) -> bytes:
    """Generates a valid XOR+zlib+bitpacked .replay buffer matching parse_replay_bytes (for testing)."""
    w = BitWriter()
    w.write_uint32(version)

    # Opcode 3: Header
    w.write_bits(3, 4)
    w.write_uint32(42)  # random_seed
    w.write_uint32(0)   # flags
    w.write_uint32(len(entities))
    w.write_uint32(480)  # 8 min
    w.write_uint32(480)
    w.write_uint32(starting_stocks)
    w.write_uint32(1)  # stock scoring
    w.write_uint32(3)
    w.write_uint32(100)
    w.write_uint32(100)
    w.write_uint32(level_id)
    w.write_uint16(1)  # hero count

    for ent in entities:
        w.write_bool(True)
        w.write_uint32(ent["entity_id"])
        w.write_string(ent["name"])
        w.write_uint32(ent.get("team", ent["entity_id"]))
        w.write_uint32(ent.get("hero_id", 35))
        w.write_bool(bool(ent.get("is_bot", False)))
    w.write_bool(False)

    # Opcode 7: Deaths
    w.write_bits(7, 4)
    for ent_id, ts_ms in deaths:
        w.write_bool(True)
        w.write_bits(ent_id, 5)
        w.write_uint32(ts_ms)
    w.write_bool(False)

    # Opcode 6: Results
    w.write_bits(6, 4)
    w.write_uint32(len(results))
    for ent_id, placement in results.items():
        w.write_bool(True)
        w.write_bits(ent_id, 5)
        w.write_uint16(placement)
    w.write_bool(False)

    # Opcode 4: End timestamp
    w.write_bits(4, 4)
    w.write_uint32(end_timestamp_ms)

    # Opcode 2: End
    w.write_bits(2, 4)

    compressed = zlib.compress(w.to_bytes())
    return xor_replay_bytes(compressed)
