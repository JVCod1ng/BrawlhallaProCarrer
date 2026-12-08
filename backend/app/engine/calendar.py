"""
Official Brawlhalla Esports Daily Calendar Engine (2026+ Year-in-a-Glance).

Maps every competitive year (Season 1 = 2026, Season 2 = 2027, Season 3 = 2028...) onto real
calendar dates (Jan 1 -> Dec 31), aligned to Ubisoft/Blue Mammoth's official 2026 Esports roadmap
and real community circuits from Brawltools API (Sábrawldo, Brawltalha, FROSTBYTE, Bearded Brawls,
Moose Wars, Galaxy Cup, ORG Invitationals, Eternal Sports Special Modes, Seasonals, Midseason LAN & BCX).
"""

from __future__ import annotations

import calendar as pycal
from datetime import date, timedelta
import json
import sqlite3
from typing import Optional

BASE_YEAR = 2025  # Season 1 = 2026, Season 2 = 2027, Season 3 = 2028...

MONTH_NAMES_PT: dict[int, str] = {
    1: "Janeiro",
    2: "Fevereiro",
    3: "Março",
    4: "Abril",
    5: "Maio",
    6: "Junho",
    7: "Julho",
    8: "Agosto",
    9: "Setembro",
    10: "Outubro",
    11: "Novembro",
    12: "Dezembro",
}

MONTH_SHORT_PT: dict[int, str] = {
    1: "Jan",
    2: "Fev",
    3: "Mar",
    4: "Abr",
    5: "Mai",
    6: "Jun",
    7: "Jul",
    8: "Ago",
    9: "Set",
    10: "Out",
    11: "Nov",
    12: "Dez",
}

WEEKDAY_NAMES_PT: dict[int, str] = {
    0: "Segunda-feira",
    1: "Terça-feira",
    2: "Quarta-feira",
    3: "Quinta-feira",
    4: "Sexta-feira",
    5: "Sábado",
    6: "Domingo",
}

WEEKDAY_SHORT_PT: dict[int, str] = {
    0: "Seg",
    1: "Ter",
    2: "Qua",
    3: "Qui",
    4: "Sex",
    5: "Sáb",
    6: "Dom",
}

SUMMER_BANNERS: dict[str, str] = {
    "BRZ": "/assets/camps/summer_26.webp",
    "US-E": "/assets/camps/summer_26.webp",
    "US-W": "/assets/camps/summer_26.webp",
    "EU": "/assets/camps/summer_26.webp",
    "MENA": "/assets/camps/summer_26.webp",
    "SEA": "/assets/camps/summer_26.webp",
    "AUS": "/assets/camps/summer_26.webp",
    "JPN": "/assets/camps/summer_26.webp",
    "SAF": "/assets/camps/summer_26.webp",
}

KUNG_FOOT_BANNERS: dict[str, str] = {
    "BRZ": "/assets/camps/kungfoot_26.webp",
    "US-E": "/assets/camps/kungfoot_26.webp",
    "US-W": "/assets/camps/kungfoot_26.webp",
    "EU": "/assets/camps/kungfoot_26.webp",
    "MENA": "/assets/camps/kungfoot_26.webp",
    "SAF": "/assets/camps/kungfoot_26.webp",
    "SEA": "/assets/camps/kungfoot_26.webp",
    "AUS": "/assets/camps/kungfoot_26.webp",
    "JPN": "/assets/camps/kungfoot_26.webp",
}


def parse_iso_date(iso_str: Optional[str], fallback_season: int = 1, fallback_week: int = 1) -> date:
    if iso_str:
        try:
            return date.fromisoformat(str(iso_str)[:10])
        except ValueError:
            pass
    yr = BASE_YEAR + max(1, int(fallback_season or 1))
    jan1 = date(yr, 1, 1)
    first_mon = jan1 + timedelta(days=(7 - jan1.weekday()) % 7)
    return min(date(yr, 12, 31), first_mon + timedelta(days=max(0, int(fallback_week or 1) - 1) * 7))


def date_to_season_week(d: date) -> tuple[int, int]:
    season = max(1, d.year - BASE_YEAR)
    day_of_year = d.timetuple().tm_yday
    week = min(52, ((day_of_year - 1) // 7) + 1)
    return season, week


def format_date_short_pt(d: date) -> str:
    return f"{d.day:02d} {MONTH_SHORT_PT[d.month]} {d.year}"


def format_date_compact_pt(d: date) -> str:
    return f"{WEEKDAY_SHORT_PT[d.weekday()]}, {d.day:02d} {MONTH_SHORT_PT[d.month]} {d.year}"


def format_date_long_pt(d: date) -> str:
    return f"{WEEKDAY_NAMES_PT[d.weekday()]}, {d.day:02d} de {MONTH_NAMES_PT[d.month]} de {d.year}"


def _snap_to_weekday(year: int, month: int, day: int, target_weekday: int) -> date:
    max_day = pycal.monthrange(year, month)[1]
    base = date(year, month, min(day, max_day))
    diff = (target_weekday - base.weekday()) % 7
    if diff > 3:
        diff -= 7
    snapped = base + timedelta(days=diff)
    if snapped.year < year:
        snapped = base + timedelta(days=(target_weekday - base.weekday()) % 7)
    elif snapped.year > year:
        snapped = base - timedelta(days=(base.weekday() - target_weekday) % 7)
    return snapped


# Complete 12-Month Official 2026+ Brawlhalla Esports & Community Event Templates.
# Weekday convention: 0=Mon, 1=Tue, 2=Wed, 3=Thu, 4=Fri, 5=Sat, 6=Sun.
# Optional `anchor_key` + `anchor_offset_days` locks paired events (e.g. Seasonal 2v2 = +7d after 1v1;
# Midseason/BCX 2v2 = -1d before 1v1 so LAN is always Fri + Sat in every year!).
ANNUAL_EVENT_TEMPLATES: list[dict] = [
    # ── JANEIRO ────────────────────────────────────────────────────────────
    {
        "event_key": "sabrawldo_1",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 1,
        "day": 10,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 3500.0,
        "prize_2v2": 4200.0,
        "points": 160,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Clássico torneio comunitário de sábado abrindo a temporada competitiva regional.",
    },
    {
        "event_key": "brawlball_26",
        "base_name": "Eternal Sports Brawlball Championship",
        "series_key": "brawlball",
        "annual": True,
        "month": 1,
        "day": 24,
        "weekday": 5,
        "tier": "special",
        "variant": "brawlball",
        "modes": ("2v2",),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/community_26.png",
        "size_1v1": 64,
        "size_2v2_duos": 64,
        "prize_1v1": 0.0,
        "prize_2v2": 6500.0,
        "points": 160,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa oficial Eternal Sports no modo Brawlball 2v2 — trabalho de equipe, passes e gols na Brawlball Arena!",
    },
    # ── FEVEREIRO ──────────────────────────────────────────────────────────
    {
        "event_key": "frostbyte_1",
        "base_name": "FROSTBYTE",
        "series_key": "frostbyte",
        "annual": False,
        "month": 2,
        "day": 1,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/frostbyte.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4500.0,
        "prize_2v2": 5500.0,
        "points": 210,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Série comunitária Double Elimination que prepara os competidores para o Winter Championship.",
    },
    {
        "event_key": "brawltalha_1",
        "base_name": "Brawltalha",
        "series_key": "brawltalha",
        "annual": False,
        "month": 2,
        "day": 8,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/brawltalha2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 3800.0,
        "prize_2v2": 4500.0,
        "points": 175,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Tradicional torneio comunitário de domingo com chaves rápidas e pontos de Power Ranking.",
    },
    {
        "event_key": "winter_1v1",
        "base_name": "Winter Championship",
        "series_key": "winter_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "1v1",
        "month": 2,
        "day": 21,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("1v1",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/winter_26.webp",
        "size_1v1": 256,
        "size_2v2_duos": 0,
        "prize_1v1": 22000.0,
        "prize_2v2": 0.0,
        "points": 480,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "1º Seasonal Oficial do ano — chave Double Elimination de 256 jogadores no Singles (1v1).",
    },
    {
        "event_key": "winter_2v2",
        "base_name": "Winter Championship",
        "series_key": "winter_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "2v2",
        "anchor_key": "winter_1v1",
        "anchor_offset_days": 7,
        "month": 2,
        "day": 28,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("2v2",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/winter_26.webp",
        "size_1v1": 0,
        "size_2v2_duos": 256,
        "prize_1v1": 0.0,
        "prize_2v2": 26000.0,
        "points": 480,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Fim de semana oficial de Duplas do Winter Championship — 256 duplas (512 jogadores) em Double Elimination.",
    },
    # ── MARÇO ──────────────────────────────────────────────────────────────
    {
        "event_key": "frostbyte_2",
        "base_name": "FROSTBYTE",
        "series_key": "frostbyte",
        "annual": False,
        "month": 3,
        "day": 8,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/frostbyte2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4600.0,
        "prize_2v2": 5600.0,
        "points": 215,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Segunda parada do circuito FROSTBYTE em formato Double Elimination.",
    },
    {
        "event_key": "org_inv_1",
        "base_name": "Ignite ORG Invitational",
        "series_key": "org_invitational",
        "annual": False,
        "month": 3,
        "day": 14,
        "weekday": 5,
        "tier": "org_cup",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/ignite.jpg",
        "size_1v1": 64,
        "size_2v2_duos": 64,
        "prize_1v1": 12500.0,
        "prize_2v2": 15000.0,
        "points": 320,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Torneio fechado focado nos elencos das organizações e jogadores de topo do Power Ranking regional.",
    },
    {
        "event_key": "sabrawldo_2",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 3,
        "day": 21,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 3800.0,
        "prize_2v2": 4500.0,
        "points": 175,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Edição de março do Sábrawldo para manter o ritmo competitivo rumo ao Spring.",
    },
    {
        "event_key": "triples_26",
        "base_name": "Eternal Sports Triples 3v3 Championship",
        "series_key": "triples",
        "annual": True,
        "month": 3,
        "day": 28,
        "weekday": 5,
        "tier": "special",
        "variant": "triples",
        "modes": ("3v3",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/community_26.png",
        "size_1v1": 0,
        "size_2v2_duos": 0,
        "size_3v3_trios": 32,
        "prize_1v1": 0.0,
        "prize_2v2": 0.0,
        "prize_3v3": 12000.0,
        "points": 240,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Campeonato oficial Eternal Sports Triples 3v3 Padrão — 32 trios (96 jogadores) em Double Elimination!",
    },
    # ── ABRIL ──────────────────────────────────────────────────────────────
    {
        "event_key": "bearded_1",
        "base_name": "Bearded Brawls",
        "series_key": "bearded_brawls",
        "annual": False,
        "month": 4,
        "day": 4,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/beardedbrawls.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5000.0,
        "prize_2v2": 6000.0,
        "points": 220,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Circuito parceiro Bearded Brawls em formato Double Elimination com forte presença de pros.",
    },
    {
        "event_key": "moose_1",
        "base_name": "Moose Wars",
        "series_key": "moose_wars",
        "annual": False,
        "month": 4,
        "day": 11,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/battlefrontier.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5200.0,
        "prize_2v2": 6200.0,
        "points": 225,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa Primal Dawn da série oficial comunitária Moose Wars.",
    },
    {
        "event_key": "sabrawldo_3",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 4,
        "day": 18,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 3900.0,
        "prize_2v2": 4600.0,
        "points": 180,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Aquecimento final de sábado antes do Spring Championship.",
    },
    {
        "event_key": "spring_1v1",
        "base_name": "Spring Championship",
        "series_key": "spring_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "1v1",
        "month": 4,
        "day": 25,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("1v1",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/spring_26.webp",
        "size_1v1": 256,
        "size_2v2_duos": 0,
        "prize_1v1": 24000.0,
        "prize_2v2": 0.0,
        "points": 520,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "2º Seasonal Oficial — chave Double Elimination de 256 jogadores no 1v1 valendo vaga e PR para o Midseason LAN!",
    },
    # ── MAIO ───────────────────────────────────────────────────────────────
    {
        "event_key": "spring_2v2",
        "base_name": "Spring Championship",
        "series_key": "spring_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "2v2",
        "anchor_key": "spring_1v1",
        "anchor_offset_days": 7,
        "month": 5,
        "day": 2,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("2v2",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/spring_26.webp",
        "size_1v1": 0,
        "size_2v2_duos": 256,
        "prize_1v1": 0.0,
        "prize_2v2": 28000.0,
        "points": 520,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Fim de semana de Duplas do Spring Championship — 256 duplas (512 jogadores) em Double Elimination.",
    },
    {
        "event_key": "triples_open_1",
        "base_name": "Valhalla Triples 3v3",
        "series_key": "valhalla_triples",
        "annual": False,
        "month": 5,
        "day": 9,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("3v3",),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/community_26.png",
        "size_1v1": 0,
        "size_2v2_duos": 0,
        "size_3v3_trios": 32,
        "prize_1v1": 0.0,
        "prize_2v2": 0.0,
        "prize_3v3": 7500.0,
        "points": 195,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Torneio comunitário 3v3 Padrão reunindo 32 trios regionais (96 jogadores) em chave eliminatória!",
    },
    {
        "event_key": "sabrawldo_4",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 5,
        "day": 16,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4000.0,
        "prize_2v2": 4800.0,
        "points": 180,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Edição de maio do Sábrawldo com pontuação válida no circuito regional.",
    },
    {
        "event_key": "galaxy_1",
        "base_name": "Galaxy Cup",
        "series_key": "galaxy_cup",
        "annual": False,
        "month": 5,
        "day": 24,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/galaxyvega.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5500.0,
        "prize_2v2": 6500.0,
        "points": 230,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Circuito Esports Galaxy Cup — Double Elimination com os melhores jogadores da região.",
    },
    {
        "event_key": "brawltalha_2",
        "base_name": "Brawltalha",
        "series_key": "brawltalha",
        "annual": False,
        "month": 5,
        "day": 31,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/brawltalha2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4000.0,
        "prize_2v2": 4800.0,
        "points": 185,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Segunda etapa da série Brawltalha encerrando o mês de maio.",
    },
    # ── JUNHO ──────────────────────────────────────────────────────────────
    {
        "event_key": "sabrawldo_5",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 6,
        "day": 6,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4100.0,
        "prize_2v2": 4900.0,
        "points": 185,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Último teste competitivo antes do embarque internacional para o Midseason LAN.",
    },
    {
        "event_key": "midseason_2v2",
        "base_name": "Midseason Championship LAN",
        "series_key": "midseason_lan",
        "annual": True,
        "mode_suffix": "2v2",
        "anchor_key": "midseason_1v1",
        "anchor_offset_days": -1,
        "month": 6,
        "day": 12,
        "weekday": 4,
        "tier": "lan",
        "variant": "standard",
        "modes": ("2v2",),
        "format": "double_elimination",
        "scope": "global",
        "banner": "/assets/camps/midseason_26.webp",
        "size_1v1": 0,
        "size_2v2_duos": 64,
        "prize_1v1": 0.0,
        "prize_2v2": 60000.0,
        "points": 780,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Major Global LAN presencial reunindo as 64 melhores duplas do planeta no Dia 1 do Midseason!",
    },
    {
        "event_key": "midseason_1v1",
        "base_name": "Midseason Championship LAN",
        "series_key": "midseason_lan",
        "annual": True,
        "mode_suffix": "1v1",
        "month": 6,
        "day": 13,
        "weekday": 5,
        "tier": "lan",
        "variant": "standard",
        "modes": ("1v1",),
        "format": "double_elimination",
        "scope": "global",
        "banner": "/assets/camps/midseason_26.webp",
        "size_1v1": 64,
        "size_2v2_duos": 0,
        "prize_1v1": 55000.0,
        "prize_2v2": 0.0,
        "points": 780,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Major Global LAN presencial reunindo os 64 melhores jogadores 1v1 do mundo em palco oficial!",
    },
    {
        "event_key": "kungfoot_26",
        "base_name": "Eternal Sports Kung Foot Championship",
        "series_key": "kung_foot",
        "annual": True,
        "month": 6,
        "day": 27,
        "weekday": 5,
        "tier": "special",
        "variant": "kung_foot",
        "modes": ("2v2",),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "KUNG_FOOT_REGIONAL",
        "size_1v1": 64,
        "size_2v2_duos": 64,
        "prize_1v1": 0.0,
        "prize_2v2": 8000.0,
        "points": 190,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Campeonato oficial de Kung Foot 2v2 na Kung Foot Arena — primeiro a marcar 5 gols vence!",
    },
    # ── JULHO ──────────────────────────────────────────────────────────────
    {
        "event_key": "moose_2",
        "base_name": "Moose Wars",
        "series_key": "moose_wars",
        "annual": False,
        "month": 7,
        "day": 4,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/battlefrontier.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5400.0,
        "prize_2v2": 6400.0,
        "points": 230,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa Clashing Kingdoms da série Moose Wars abrindo a temporada de verão.",
    },
    {
        "event_key": "galaxy_2",
        "base_name": "Galaxy Cup",
        "series_key": "galaxy_cup",
        "annual": False,
        "month": 7,
        "day": 11,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/galaxyvega.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5600.0,
        "prize_2v2": 6600.0,
        "points": 235,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa Ignite da Galaxy Cup servindo de prévia oficial para o Summer Championship.",
    },
    {
        "event_key": "summer_1v1",
        "base_name": "Summer Championship",
        "series_key": "summer_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "1v1",
        "month": 7,
        "day": 18,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("1v1",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "SUMMER_REGIONAL",
        "size_1v1": 256,
        "size_2v2_duos": 0,
        "prize_1v1": 26000.0,
        "prize_2v2": 0.0,
        "points": 560,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "3º Seasonal Oficial — 256 jogadores na chave Double Elimination de 1v1 do Summer Championship!",
    },
    {
        "event_key": "summer_2v2",
        "base_name": "Summer Championship",
        "series_key": "summer_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "2v2",
        "anchor_key": "summer_1v1",
        "anchor_offset_days": 7,
        "month": 7,
        "day": 25,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("2v2",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "SUMMER_REGIONAL",
        "size_1v1": 0,
        "size_2v2_duos": 256,
        "prize_1v1": 0.0,
        "prize_2v2": 30000.0,
        "points": 560,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Fim de semana de Duplas do Summer Championship — 256 duplas (512 jogadores) em Double Elimination.",
    },
    # ── AGOSTO ─────────────────────────────────────────────────────────────
    {
        "event_key": "bearded_2",
        "base_name": "Bearded Brawls",
        "series_key": "bearded_brawls",
        "annual": False,
        "month": 8,
        "day": 1,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/beardedbrawls.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5200.0,
        "prize_2v2": 6200.0,
        "points": 225,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Segunda etapa anual do Bearded Brawls após o calor do Summer Championship.",
    },
    {
        "event_key": "brawltalha_3",
        "base_name": "Brawltalha",
        "series_key": "brawltalha",
        "annual": False,
        "month": 8,
        "day": 9,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/brawltalha2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4200.0,
        "prize_2v2": 5000.0,
        "points": 190,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Terceira etapa da série Brawltalha agitando o ranking regional.",
    },
    {
        "event_key": "brawl_world_cup",
        "base_name": "Brawl World Cup",
        "series_key": "brawl_world_cup",
        "annual": True,
        "month": 8,
        "day": 8,
        "weekday": 5,
        "tier": "lan",
        "variant": "crew_battle",
        "modes": ("3v3",),
        "format": "double_elimination",
        "scope": "global",
        "banner": "/assets/camps/brawl_world_cup.png",
        "size_1v1": 0,
        "size_2v2_duos": 0,
        "size_3v3_trios": 32,
        "prize_1v1": 0.0,
        "prize_2v2": 0.0,
        "prize_3v3": 90000.0,
        "points": 900,
        "bo_early": 5,
        "bo_finals": 5,
        "description": "COPA MUNDIAL INTER-REGIÕES 3v3 CREW BATTLE (SOBREVIVÊNCIA)! Os Top 4 Trios de 8 regiões (32 equipes / 96 jogadores) em 1v1s de sobrevivência pela glória mundial!",
    },
    {
        "event_key": "org_inv_2",
        "base_name": "NSig ORG Clash",
        "series_key": "org_invitational",
        "annual": False,
        "month": 8,
        "day": 15,
        "weekday": 5,
        "tier": "org_cup",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/nsig.jpg",
        "size_1v1": 64,
        "size_2v2_duos": 64,
        "prize_1v1": 14000.0,
        "prize_2v2": 17000.0,
        "points": 350,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Confronto de prestígio entre organizações convidadas e estrelas do Power Ranking.",
    },
    {
        "event_key": "frostbyte_3",
        "base_name": "FROSTBYTE",
        "series_key": "frostbyte",
        "annual": False,
        "month": 8,
        "day": 23,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/frostbyte.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4800.0,
        "prize_2v2": 5800.0,
        "points": 220,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Terceira etapa do circuito FROSTBYTE em Double Elimination.",
    },
    {
        "event_key": "crews_26",
        "base_name": "Eternal Sports 3v3 Crew Battle Championship",
        "series_key": "crew_battle",
        "annual": True,
        "month": 8,
        "day": 29,
        "weekday": 5,
        "tier": "special",
        "variant": "crew_battle",
        "modes": ("3v3",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/crews_26.webp",
        "size_1v1": 0,
        "size_2v2_duos": 0,
        "size_3v3_trios": 32,
        "prize_1v1": 0.0,
        "prize_2v2": 0.0,
        "prize_3v3": 15000.0,
        "points": 280,
        "bo_early": 5,
        "bo_finals": 5,
        "description": "Etapa oficial Eternal Sports 3v3 CREW BATTLE — 32 equipes (96 jogadores) em séries MD5 no formato Crew Stock Battle!",
    },
    # ── SETEMBRO ───────────────────────────────────────────────────────────
    {
        "event_key": "galaxy_3",
        "base_name": "Galaxy Cup",
        "series_key": "galaxy_cup",
        "annual": False,
        "month": 9,
        "day": 6,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/galaxyvega.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5800.0,
        "prize_2v2": 6800.0,
        "points": 240,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa Orion da Galaxy Cup definindo os últimos seeds para o Autumn Championship.",
    },
    {
        "event_key": "sabrawldo_6",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 9,
        "day": 12,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4200.0,
        "prize_2v2": 5000.0,
        "points": 190,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Sábrawldo de setembro na véspera do último Seasonal do ano.",
    },
    {
        "event_key": "autumn_1v1",
        "base_name": "Autumn Championship",
        "series_key": "autumn_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "1v1",
        "month": 9,
        "day": 19,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("1v1",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/autumn_26.webp",
        "size_1v1": 256,
        "size_2v2_duos": 0,
        "prize_1v1": 28000.0,
        "prize_2v2": 0.0,
        "points": 620,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "4º e último Seasonal Oficial antes do Mundial — 256 jogadores 1v1 valendo seeds decisivos para o BCX!",
    },
    {
        "event_key": "autumn_2v2",
        "base_name": "Autumn Championship",
        "series_key": "autumn_champ",
        "annual": True,
        "short_year": True,
        "mode_suffix": "2v2",
        "anchor_key": "autumn_1v1",
        "anchor_offset_days": 7,
        "month": 9,
        "day": 26,
        "weekday": 5,
        "tier": "seasonal",
        "variant": "standard",
        "modes": ("2v2",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/autumn_26.webp",
        "size_1v1": 0,
        "size_2v2_duos": 256,
        "prize_1v1": 0.0,
        "prize_2v2": 32000.0,
        "points": 620,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Fim de semana de Duplas do Autumn Championship — 256 duplas (512 jogadores) rumo ao BCX!",
    },
    # ── OUTUBRO ────────────────────────────────────────────────────────────
    {
        "event_key": "triples_open_2",
        "base_name": "Valhalla Triples 3v3",
        "series_key": "valhalla_triples",
        "annual": False,
        "month": 10,
        "day": 3,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("3v3",),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/community_26.png",
        "size_1v1": 0,
        "size_2v2_duos": 0,
        "size_3v3_trios": 32,
        "prize_1v1": 0.0,
        "prize_2v2": 0.0,
        "prize_3v3": 9000.0,
        "points": 220,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Segunda etapa oficial do circuito 3v3 Padrão — 32 trios em Double Elimination!",
    },
    {
        "event_key": "moose_3",
        "base_name": "Moose Wars",
        "series_key": "moose_wars",
        "annual": False,
        "month": 10,
        "day": 10,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/battlefrontier.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5600.0,
        "prize_2v2": 6600.0,
        "points": 235,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa Duskfall Rebellion do Moose Wars na reta final para o BCX.",
    },
    {
        "event_key": "sabrawldo_7",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 10,
        "day": 17,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4300.0,
        "prize_2v2": 5100.0,
        "points": 195,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Sábrawldo de outubro — ajuste fino de picks e comps antes do Mundial.",
    },
    {
        "event_key": "org_inv_3",
        "base_name": "Dark Harvest ORG Invitational",
        "series_key": "org_invitational",
        "annual": False,
        "month": 10,
        "day": 24,
        "weekday": 5,
        "tier": "org_cup",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/spiritrealm.jpg",
        "size_1v1": 64,
        "size_2v2_duos": 64,
        "prize_1v1": 15000.0,
        "prize_2v2": 18000.0,
        "points": 360,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Último grande Invitational de Organizações antes do Brawlhalla World Championship (BCX).",
    },
    # ── NOVEMBRO ───────────────────────────────────────────────────────────
    {
        "event_key": "bearded_3",
        "base_name": "Bearded Brawls",
        "series_key": "bearded_brawls",
        "annual": False,
        "month": 11,
        "day": 7,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/beardedbrawls.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5500.0,
        "prize_2v2": 6500.0,
        "points": 230,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Aquecimento de luxo na semana anterior ao BCX Mundial!",
    },
    {
        "event_key": "bcx_2v2",
        "base_name": "BCX — World Championship",
        "series_key": "bcx",
        "annual": True,
        "mode_suffix": "2v2",
        "anchor_key": "bcx_1v1",
        "anchor_offset_days": -1,
        "month": 11,
        "day": 13,
        "weekday": 4,
        "tier": "bcx",
        "variant": "standard",
        "modes": ("2v2",),
        "format": "double_elimination",
        "scope": "global",
        "banner": "/assets/camps/bcx_26_hero.png",
        "size_1v1": 0,
        "size_2v2_duos": 1024,
        "prize_1v1": 0.0,
        "prize_2v2": 125000.0,
        "points": 1250,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "BCX DIA 1 (SEXTA) — Doubles 2v2 até o Top 4! Os 4 melhores avançam para o Championship Sunday no Domingo!",
    },
    {
        "event_key": "bcx_1v1",
        "base_name": "BCX — World Championship",
        "series_key": "bcx",
        "annual": True,
        "mode_suffix": "1v1",
        "month": 11,
        "day": 14,
        "weekday": 5,
        "tier": "bcx",
        "variant": "standard",
        "modes": ("1v1",),
        "format": "double_elimination",
        "scope": "global",
        "banner": "/assets/camps/bcx_26_hero.png",
        "size_1v1": 1024,
        "size_2v2_duos": 0,
        "prize_1v1": 125000.0,
        "prize_2v2": 0.0,
        "points": 1250,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "BCX DIA 2 (SÁBADO) — Singles 1v1 até o Top 8! Os 8 finalistas avançam para o Championship Sunday no Domingo!",
    },
    {
        "event_key": "bcx_sunday",
        "base_name": "BCX — Championship Sunday (Finais 2v2 & 1v1)",
        "series_key": "bcx_sunday",
        "annual": True,
        "anchor_key": "bcx_1v1",
        "anchor_offset_days": 1,
        "month": 11,
        "day": 15,
        "weekday": 6,
        "tier": "bcx",
        "variant": "standard",
        "modes": (),
        "format": "double_elimination",
        "scope": "global",
        "banner": "/assets/camps/bcx_26_hero.png",
        "size_1v1": 8,
        "size_2v2_duos": 4,
        "prize_1v1": 125000.0,
        "prize_2v2": 125000.0,
        "points": 1250,
        "bo_early": 5,
        "bo_finals": 5,
        "description": "BCX DIA 3 (DOMINGO — CHAMPIONSHIP SUNDAY): Reta final de AMBOS os modos no palco principal — Finais 2v2 (Top 4) & 1v1 (Top 8)!",
    },
    {
        "event_key": "moose_4",
        "base_name": "Moose Wars",
        "series_key": "moose_wars",
        "annual": False,
        "month": 11,
        "day": 28,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/battlefrontier.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 5500.0,
        "prize_2v2": 6500.0,
        "points": 220,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa Encore Clash pós-BCX abrindo o período de pré-temporada e testes de novas duplas.",
    },
    # ── DEZEMBRO ───────────────────────────────────────────────────────────
    {
        "event_key": "brawltalha_4",
        "base_name": "Brawltalha",
        "series_key": "brawltalha",
        "annual": False,
        "month": 12,
        "day": 6,
        "weekday": 6,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/brawltalha2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4500.0,
        "prize_2v2": 5200.0,
        "points": 195,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Edição especial de fim de ano da série Brawltalha.",
    },
    {
        "event_key": "galaxy_4",
        "base_name": "Galaxy Cup",
        "series_key": "galaxy_cup",
        "annual": False,
        "month": 12,
        "day": 12,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "double_elimination",
        "scope": "regional",
        "banner": "/assets/camps/galaxyvega.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 6000.0,
        "prize_2v2": 7000.0,
        "points": 240,
        "bo_early": 3,
        "bo_finals": 5,
        "description": "Etapa Titan Finals encerrando o circuito anual da Galaxy Cup.",
    },
    {
        "event_key": "sabrawldo_8",
        "base_name": "Sábrawldo",
        "series_key": "sabrawldo",
        "annual": False,
        "month": 12,
        "day": 19,
        "weekday": 5,
        "tier": "community",
        "variant": "standard",
        "modes": ("1v1", "2v2"),
        "format": "single_elimination",
        "scope": "regional",
        "banner": "/assets/camps/sabrawldo2.jpg",
        "size_1v1": 128,
        "size_2v2_duos": 128,
        "prize_1v1": 4500.0,
        "prize_2v2": 5300.0,
        "points": 200,
        "bo_early": 3,
        "bo_finals": 3,
        "description": "Edição de encerramento do ano do Sábrawldo antes da virada da temporada!",
    },
]


def resolve_banner(banner_token: str, region: str) -> str:
    if banner_token == "SUMMER_REGIONAL":
        return SUMMER_BANNERS.get(region, "/assets/camps/summer_26.webp")
    if banner_token == "KUNG_FOOT_REGIONAL":
        return KUNG_FOOT_BANNERS.get(region, "/assets/camps/kungfoot_26.webp")
    return banner_token


def resolve_year_events(year: int, region: str) -> list[dict]:
    """
    Resolves EVERY event in `year` (2026, 2027, 2028...) onto exact ISO dates,
    preserving weekend alignment, paired LAN/Seasonal offsets, and true cumulative edition numbers!
    """
    season = max(1, year - BASE_YEAR)

    # First pass: resolve non-anchored events
    resolved_dates: dict[str, date] = {}
    for tpl in ANNUAL_EVENT_TEMPLATES:
        if "anchor_key" not in tpl:
            resolved_dates[tpl["event_key"]] = _snap_to_weekday(year, tpl["month"], tpl["day"], tpl["weekday"])

    # Second pass: resolve anchored paired events (Seasonal 2v2 = +7d, Midseason/BCX 2v2 = -1d)
    for tpl in ANNUAL_EVENT_TEMPLATES:
        if "anchor_key" in tpl:
            anchor_d = resolved_dates[tpl["anchor_key"]]
            resolved_dates[tpl["event_key"]] = anchor_d + timedelta(days=int(tpl["anchor_offset_days"]))

    # Precompute per-year counts for recurring series so edition numbers increment seamlessly across years
    recurring_groups: dict[str, list[str]] = {}
    for tpl in ANNUAL_EVENT_TEMPLATES:
        if not tpl.get("annual"):
            recurring_groups.setdefault(tpl["series_key"], []).append(tpl["event_key"])

    events: list[dict] = []
    for tpl in ANNUAL_EVENT_TEMPLATES:
        ev_date = resolved_dates[tpl["event_key"]]
        _, ev_week = date_to_season_week(ev_date)
        prefix = f"{region} " if tpl["scope"] == "regional" else ""
        mode_sfx = f" — {tpl['mode_suffix']}" if tpl.get("mode_suffix") else ""

        if tpl.get("annual"):
            edition = season
            if tpl.get("short_year"):
                yr_label = f"'{str(year)[-2:]}"
            else:
                yr_label = str(year)
            full_name = f"{prefix}{tpl['base_name']} {yr_label}{mode_sfx}"
        else:
            grp = recurring_groups[tpl["series_key"]]
            per_year = max(1, len(grp))
            pos = grp.index(tpl["event_key"]) + 1
            edition = (season - 1) * per_year + pos
            full_name = f"{prefix}{tpl['base_name']} #{edition}{mode_sfx}"

        modes = list(tpl["modes"])
        events.append(
            {
                "event_key": tpl["event_key"],
                "date": ev_date.isoformat(),
                "date_label": format_date_short_pt(ev_date),
                "date_compact": format_date_compact_pt(ev_date),
                "weekday_short": WEEKDAY_SHORT_PT[ev_date.weekday()],
                "month": ev_date.month,
                "day": ev_date.day,
                "season": season,
                "year": year,
                "week": ev_week,
                "name": full_name,
                "base_name": tpl["base_name"],
                "edition_number": edition,
                "series_key": tpl["series_key"],
                "tier": tpl["tier"],
                "variant": tpl.get("variant", "standard"),
                "modes": modes,
                "format": tpl["format"],
                "scope": tpl["scope"],
                "region": region if tpl["scope"] == "regional" else "GLOBAL",
                "banner_image": resolve_banner(tpl["banner"], region),
                "size_1v1": tpl["size_1v1"] if "1v1" in modes else 0,
                "size_2v2_duos": tpl["size_2v2_duos"] if "2v2" in modes else 0,
                "size_2v2_players": (tpl["size_2v2_duos"] * 2) if "2v2" in modes else 0,
                "players_2v2": (tpl["size_2v2_duos"] * 2) if "2v2" in modes else 0,
                "size_3v3_trios": tpl.get("size_3v3_trios", 32) if "3v3" in modes else 0,
                "size_3v3_players": (tpl.get("size_3v3_trios", 32) * 3) if "3v3" in modes else 0,
                "prize_1v1": float(tpl["prize_1v1"]),
                "prize_2v2": float(tpl["prize_2v2"]),
                "prize_3v3": float(tpl.get("prize_3v3", 0.0)),
                "points": int(tpl["points"]),
                "bo_early": int(tpl["bo_early"]),
                "bo_finals": int(tpl["bo_finals"]),
                "description": tpl.get("description", ""),
            }
        )

    events.sort(key=lambda e: (e["date"], e["event_key"]))
    return events


def get_events_on_date(iso_date: str, region: str) -> list[dict]:
    d = parse_iso_date(iso_date)
    return [ev for ev in resolve_year_events(d.year, region) if ev["date"] == d.isoformat()]


def get_event_by_key_or_date(
    iso_date: str,
    region: str,
    event_key: Optional[str] = None,
    mode: Optional[str] = None,
) -> Optional[dict]:
    d = parse_iso_date(iso_date)
    year_events = resolve_year_events(d.year, region)
    if event_key:
        for ev in year_events:
            if ev["event_key"] == event_key:
                return ev
    on_day = [ev for ev in year_events if ev["date"] == d.isoformat()]
    if mode:
        for ev in on_day:
            if mode in ev["modes"]:
                return ev
    return on_day[0] if on_day else None


def get_next_upcoming_events(current_iso_date: str, region: str, limit: int = 8) -> list[dict]:
    today = parse_iso_date(current_iso_date)
    pool = resolve_year_events(today.year, region) + resolve_year_events(today.year + 1, region)
    upcoming: list[dict] = []
    for ev in pool:
        ev_d = date.fromisoformat(ev["date"])
        if ev_d >= today:
            delta = (ev_d - today).days
            item = dict(ev)
            item["days_until"] = delta
            item["is_today"] = delta == 0
            upcoming.append(item)
            if len(upcoming) >= limit:
                break
    return upcoming


def build_month_calendar(
    conn: sqlite3.Connection,
    career_id: int,
    year: Optional[int] = None,
    month: Optional[int] = None,
) -> dict:
    """
    Builds the complete payload for the real Calendar Page:
      - Exact monthly grid (padded Sun->Sat or Mon->Sun: we use Dom->Sáb standard BR calendar!)
      - Live status per scheduled event (scheduled | invite_pending | in_progress | completed | declined)
      - Winner name, user placement, tournament IDs & active user match IDs
      - Monday weekly settlement markers & active Bootcamp range
      - 12-month pill summary + full Annual Roadmap list!
    """
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")

    today = parse_iso_date(career["career_date"], career["season"], career["week"])
    active_region = (
        career["bootcamp_region"]
        if (career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0)
        else career["region"]
    )
    target_year = int(year) if year else today.year
    target_month = max(1, min(12, int(month) if month else today.month))

    # Active bootcamp end date estimate (bootcamp_weeks_remaining Mondays ahead)
    bootcamp_end: Optional[date] = None
    if career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0:
        days_to_mon = (7 - today.weekday()) % 7
        if days_to_mon == 0:
            days_to_mon = 7
        bootcamp_end = today + timedelta(days=days_to_mon + (int(career["bootcamp_weeks_remaining"]) - 1) * 7)

    # Load all DB tournaments & camp invites for this year to enrich calendar events with live status!
    year_prefix = f"{target_year:04d}-%"
    db_tournaments = conn.execute(
        """
        SELECT t.id, t.event_date, t.mode, t.name, t.status, t.series_key, t.winner_entry_id,
               we.entry_name AS winner_name
        FROM tournaments t
        LEFT JOIN tournament_entries we ON we.id = t.winner_entry_id
        WHERE t.career_id = ? AND t.event_date LIKE ?
        """,
        (career_id, year_prefix),
    ).fetchall()

    uid = career["user_player_id"]
    user_duo = conn.execute(
        "SELECT id FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?) ORDER BY is_camp_duo DESC, id DESC LIMIT 1",
        (career_id, uid, uid),
    ).fetchone()
    user_duo_id = user_duo["id"] if user_duo else -1
    user_trio = conn.execute(
        "SELECT id FROM trios WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ? OR player3_id = ?) ORDER BY is_camp_trio DESC, id DESC LIMIT 1",
        (career_id, uid, uid, uid),
    ).fetchone()
    user_trio_id = user_trio["id"] if user_trio else -1

    # Map tournament_id -> user placement & active series
    t_ids = [r["id"] for r in db_tournaments]
    user_placements: dict[int, Optional[int]] = {}
    user_active_series: dict[int, int] = {}
    if t_ids:
        placeholders = ",".join("?" for _ in t_ids)
        for r in conn.execute(
            f"""
            SELECT tournament_id, final_placement
            FROM tournament_entries
            WHERE tournament_id IN ({placeholders}) AND (player_id = ? OR duo_id = ? OR trio_id = ?)
            """,
            (*t_ids, uid, user_duo_id, user_trio_id),
        ).fetchall():
            user_placements[r["tournament_id"]] = r["final_placement"]

        for r in conn.execute(
            f"""
            SELECT id, tournament_id
            FROM series
            WHERE tournament_id IN ({placeholders}) AND involves_user = 1 AND status IN ('ready', 'in_progress')
            """,
            (*t_ids,),
        ).fetchall():
            user_active_series[r["tournament_id"]] = r["id"]

    # Map (event_date, mode) -> tournament rows
    t_by_date_mode: dict[tuple[str, str], sqlite3.Row] = {}
    for t in db_tournaments:
        if t["event_date"]:
            t_by_date_mode[(t["event_date"], t["mode"])] = t

    # Load camp invites for this year
    invite_rows = conn.execute(
        """
        SELECT id, event_date, status, payload_json
        FROM inbox_messages
        WHERE career_id = ? AND category = 'tournament_invite'
          AND (event_date LIKE ? OR payload_json LIKE ?)
        """,
        (career_id, year_prefix, f'%"event_date": "{target_year:04d}-%'),
    ).fetchall()

    invites_by_date_mode: dict[tuple[str, str], dict] = {}
    for inv in invite_rows:
        try:
            pl = json.loads(inv["payload_json"] or "{}")
        except json.JSONDecodeError:
            pl = {}
        ed = pl.get("event_date") or inv["event_date"]
        md = pl.get("mode")
        if ed and md:
            invites_by_date_mode[(ed, md)] = {"id": inv["id"], "status": inv["status"]}

    year_events_raw = resolve_year_events(target_year, active_region)
    enriched_events: list[dict] = []
    events_by_date: dict[str, list[dict]] = {}

    for ev in year_events_raw:
        ev_d = date.fromisoformat(ev["date"])
        mode_statuses: list[dict] = []
        any_pending_invite = False
        any_in_progress = False
        all_completed = True
        any_declined = False
        active_sid: Optional[int] = None
        first_tid: Optional[int] = None
        winner_name: Optional[str] = None
        user_place: Optional[int] = None

        for m in ev["modes"]:
            trow = t_by_date_mode.get((ev["date"], m))
            inv = invites_by_date_mode.get((ev["date"], m))
            m_status = "scheduled"
            tid = None
            m_winner = None
            m_place = None
            m_sid = None

            if trow:
                tid = trow["id"]
                first_tid = first_tid or tid
                m_winner = trow["winner_name"]
                winner_name = winner_name or m_winner
                m_place = user_placements.get(tid)
                if m_place is not None and (user_place is None or m_place < user_place):
                    user_place = m_place
                m_sid = user_active_series.get(tid)
                active_sid = active_sid or m_sid
                if trow["status"] == "completed":
                    m_status = "completed"
                else:
                    m_status = "in_progress"
                    any_in_progress = True
                    all_completed = False
            elif inv:
                all_completed = False
                if inv["status"] in ("unread", "read"):
                    m_status = "invite_pending"
                    any_pending_invite = True
                elif inv["status"] == "declined":
                    m_status = "declined"
                    any_declined = True
            else:
                all_completed = False
                if ev_d < today:
                    m_status = "missed"

            mode_statuses.append(
                {
                    "mode": m,
                    "status": m_status,
                    "tournament_id": tid,
                    "winner_name": m_winner,
                    "user_placement": m_place,
                    "active_series_id": m_sid,
                    "invite_id": inv["id"] if inv else None,
                }
            )

        if any_in_progress:
            overall_status = "in_progress"
        elif any_pending_invite:
            overall_status = "invite_pending"
        elif all_completed and mode_statuses:
            overall_status = "completed"
        elif any_declined and not any_in_progress:
            overall_status = "declined"
        elif ev_d < today:
            overall_status = "missed"
        else:
            overall_status = "scheduled"

        item = dict(ev)
        item["status"] = overall_status
        item["days_until"] = (ev_d - today).days
        item["is_today"] = ev_d == today
        item["tournament_id"] = first_tid
        item["active_series_id"] = active_sid
        item["winner_name"] = winner_name
        item["user_placement"] = user_place
        item["mode_statuses"] = mode_statuses

        enriched_events.append(item)
        events_by_date.setdefault(ev["date"], []).append(item)

    # Build 12-month summary pills
    months_summary = []
    for m_idx in range(1, 13):
        m_evs = [e for e in enriched_events if e["month"] == m_idx]
        tiers = {e["tier"] for e in m_evs}
        months_summary.append(
            {
                "month": m_idx,
                "name": MONTH_NAMES_PT[m_idx],
                "short": MONTH_SHORT_PT[m_idx],
                "event_count": len(m_evs),
                "has_bcx": "bcx" in tiers,
                "has_lan": "lan" in tiers,
                "has_seasonal": "seasonal" in tiers,
                "has_special": "special" in tiers,
                "has_org_cup": "org_cup" in tiers,
                "is_current_month": (target_year == today.year and m_idx == today.month),
            }
        )

    # Build Brazilian-style Sunday-first calendar grid (Dom -> Sáb, 35 or 42 cells)
    first_of_month = date(target_year, target_month, 1)
    days_in_month = pycal.monthrange(target_year, target_month)[1]
    # Convert Python weekday (Mon=0..Sun=6) to Sunday-first index (Sun=0, Mon=1..Sat=6)
    leading_blanks = (first_of_month.weekday() + 1) % 7
    grid_start = first_of_month - timedelta(days=leading_blanks)
    total_cells = 35 if (leading_blanks + days_in_month) <= 35 else 42

    days_grid = []
    for offset in range(total_cells):
        cell_d = grid_start + timedelta(days=offset)
        iso = cell_d.isoformat()
        in_month = cell_d.month == target_month
        in_bootcamp = bool(bootcamp_end and today <= cell_d <= bootcamp_end)
        days_grid.append(
            {
                "date": iso,
                "day": cell_d.day,
                "month": cell_d.month,
                "year": cell_d.year,
                "weekday": cell_d.weekday(),
                "weekday_short": WEEKDAY_SHORT_PT[cell_d.weekday()],
                "date_long": format_date_long_pt(cell_d),
                "date_short": format_date_short_pt(cell_d),
                "in_month": in_month,
                "is_today": cell_d == today,
                "is_past": cell_d < today,
                "is_monday_settlement": cell_d.weekday() == 0,
                "in_bootcamp": in_bootcamp,
                "bootcamp_region": career["bootcamp_region"] if in_bootcamp else None,
                "events": events_by_date.get(iso, []),
            }
        )

    pending_invites = conn.execute(
        """
        SELECT COUNT(*) FROM inbox_messages
        WHERE career_id = ? AND category = 'tournament_invite' AND status IN ('unread', 'read')
        """,
        (career_id,),
    ).fetchone()[0]

    return {
        "current_date": today.isoformat(),
        "current_date_long": format_date_long_pt(today),
        "current_date_compact": format_date_compact_pt(today),
        "current_year": today.year,
        "current_month": today.month,
        "season": career["season"],
        "week": career["week"],
        "day_of_year": today.timetuple().tm_yday,
        "days_in_year": 366 if pycal.isleap(today.year) else 365,
        "region": career["region"],
        "active_region": active_region,
        "bootcamp_region": career["bootcamp_region"],
        "bootcamp_weeks_remaining": career["bootcamp_weeks_remaining"] or 0,
        "view_year": target_year,
        "view_month": target_month,
        "view_month_name": MONTH_NAMES_PT[target_month],
        "pending_invites_count": pending_invites,
        "months_summary": months_summary,
        "days": days_grid,
        "month_events": [e for e in enriched_events if e["month"] == target_month],
        "annual_roadmap": enriched_events,
        "upcoming_events": get_next_upcoming_events(today.isoformat(), active_region, limit=8),
        "roadmap_banner": "/assets/camps/roadmap_26.png",
    }
