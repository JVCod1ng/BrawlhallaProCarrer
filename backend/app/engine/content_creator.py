"""
Complete Content Creation & Streaming Career Engine (YouTube, Twitch/Live, Discord Server,
Creator Upgrades, Milestones, AdSense + View Revenue + Donates, Ranked Fan Friend Requests,
and 85+ Pro Applications to User's ORG!).
"""

from __future__ import annotations

from datetime import datetime
import json
import random
import sqlite3
from typing import Optional

from app.engine.org_manager import STRUCTURE_PILLARS, get_user_org_row

MAX_VIDEOS_PER_DAY = 2
MAX_STREAMS_PER_DAY = 1
YOUTUBE_MONETIZATION_SUBS = 1000

VIDEO_TYPES: dict[str, dict] = {
    "guide": {
        "label": "Guia da Lenda Principal",
        "desc": "Tutorial detalhado de combos, true combos e matchups do seu main. Ótima conversão de inscritos!",
        "energy_cost": 16,
        "view_mult": 1.15,
        "sub_mult": 1.45,
        "viral_chance": 0.14,
    },
    "highlights": {
        "label": "Montage / Highlights da Ranked",
        "desc": "Compilado rápido de clipes e zero-to-deaths da fila Ranked. Gasta pouca energia e viraliza fácil!",
        "energy_cost": 10,
        "view_mult": 1.05,
        "sub_mult": 1.10,
        "viral_chance": 0.22,
    },
    "meta_analysis": {
        "label": "Tier List & Análise do Meta",
        "desc": "Sua opinião pro player sobre as armas mais fortes da season atual. Excelente AdSense!",
        "energy_cost": 14,
        "view_mult": 1.25,
        "sub_mult": 1.20,
        "viral_chance": 0.18,
    },
    "camp_vlog": {
        "label": "Bastidores / Vlog de Campeonato",
        "desc": "Análise das suas partidas de torneio e bastidores de palco. Multiplica muito se você tiver títulos!",
        "energy_cost": 15,
        "view_mult": 1.32,
        "sub_mult": 1.30,
        "viral_chance": 0.16,
    },
    "challenge": {
        "label": "Desafio Insano / 1v1 contra Pro",
        "desc": "Formato estilo Pavelski/Sandstorm (desafio valendo dinheiro ou 1v1 épico). Maior teto viral!",
        "energy_cost": 20,
        "view_mult": 1.48,
        "sub_mult": 1.38,
        "viral_chance": 0.28,
    },
}

STREAM_TYPES: dict[str, dict] = {
    "ranked_stream": {
        "label": "Live de Ranked (Grind ao Vivo)",
        "desc": "Puxar Ranked 1v1/2v2 trocando ideia com o chat. Receita equilibrada de views, subs e donates.",
        "energy_cost": 14,
        "viewer_mult": 1.0,
        "donate_mult": 1.0,
        "sub_mult": 1.0,
    },
    "sub_games": {
        "label": "Live Jogando com Inscritos / Customs",
        "desc": "Salas abertas com a comunidade! Aquece muito os donates, subs e membros do seu Discord.",
        "energy_cost": 16,
        "viewer_mult": 1.08,
        "donate_mult": 1.45,
        "sub_mult": 1.25,
    },
    "watch_party": {
        "label": "Watch Party de Torneio / React",
        "desc": "Reagindo a campeonatos e analisando os top players ao vivo. Picos altos de audiência!",
        "energy_cost": 10,
        "viewer_mult": 1.28,
        "donate_mult": 0.90,
        "sub_mult": 0.95,
    },
    "subathon": {
        "label": "Maratona Subathon",
        "desc": "Live especial de longa duração! Cansa bastante, mas explode em Subs e Donates!",
        "energy_cost": 28,
        "viewer_mult": 1.45,
        "donate_mult": 2.15,
        "sub_mult": 2.30,
    },
}

DISCORD_EVENTS: dict[str, dict] = {
    "discord_tourney": {
        "label": "Torneio de Inscritos no Discord",
        "desc": "Organiza um mini-camp comunitário com premiação simbólica. Dispara membros, seguidores e hype!",
        "cost": 150.0,
        "energy_cost": 10,
        "member_mult": 1.6,
        "fan_mult": 1.4,
    },
    "discord_coaching": {
        "label": "Sessão de Replay Review / Coaching",
        "desc": "Analisa replays da comunidade em call. Excelente retenção de Subs e Reputação (+1 Rep).",
        "cost": 0.0,
        "energy_cost": 12,
        "member_mult": 1.2,
        "fan_mult": 1.15,
    },
    "discord_qa": {
        "label": "Call / Q&A com a Comunidade",
        "desc": "Bate-papo descontraído com os fãs no servidor. Baixo gasto de energia e aquece a próxima live!",
        "cost": 0.0,
        "energy_cost": 6,
        "member_mult": 1.0,
        "fan_mult": 1.0,
    },
}

CREATOR_UPGRADES: dict[str, dict] = {
    "mic_cam": {
        "col": "mic_cam_level",
        "max_level": 5,
        "label": "Setup de Áudio, Câmera & Luz",
        "desc": "Melhora qualidade profissional das lives e vídeos (+5% alcance por nível, bônus aditivo equilibrado).",
        "costs": {2: 1400.0, 3: 3800.0, 4: 9500.0, 5: 22000.0},
    },
    "editor": {
        "col": "editor_level",
        "max_level": 5,
        "label": "Editor de Vídeo & Thumbmaker",
        "desc": "Melhora CTR e retenção no YouTube (+6%/nv), aumenta chance de viralizar e reduz custo de energia!",
        "costs": {1: 1800.0, 2: 4500.0, 3: 11000.0, 4: 26000.0, 5: 55000.0},
    },
    "clips": {
        "col": "clips_level",
        "max_level": 5,
        "label": "Social Media & Cortes (TikTok / Shorts)",
        "desc": "Transforma suas lives e jogos em cortes orgânicos (+8% conversão de novos seguidores/inscritos por nível!).",
        "costs": {1: 1500.0, 2: 4000.0, 3: 10000.0, 4: 24000.0, 5: 50000.0},
    },
}

DISCORD_UPGRADE_COSTS = {2: 600.0, 3: 2400.0, 4: 7500.0, 5: 20000.0}
DISCORD_LEVEL_NAMES = {
    1: "Comunidade Inicial",
    2: "Servidor Ativo (Bots & Mods)",
    3: "Hub Competitivo da Comunidade",
    4: "Servidor Parceiro Discord",
    5: "Comunidade Global Verificada",
}

MILESTONES = [
    {"key": "yt_1k", "platform": "youtube", "target": 1000, "title": "Monetização YouTube Liberada (1K)", "cash_bonus": 250.0, "fan_bonus": 400, "hof": False},
    {"key": "yt_10k", "platform": "youtube", "target": 10000, "title": "Canal em Ascensão (10K Inscritos)", "cash_bonus": 1000.0, "fan_bonus": 1500, "hof": False},
    {"key": "yt_50k", "platform": "youtube", "target": 50000, "title": "Criador Referência (50K Inscritos)", "cash_bonus": 3500.0, "fan_bonus": 4500, "hof": False},
    {"key": "yt_100k", "platform": "youtube", "target": 100000, "title": "Placa de Prata do YouTube (100K!)", "cash_bonus": 10000.0, "fan_bonus": 12000, "hof": True},
    {"key": "yt_500k", "platform": "youtube", "target": 500000, "title": "Superestrela do Brawlhalla (500K)", "cash_bonus": 30000.0, "fan_bonus": 35000, "hof": True},
    {"key": "yt_1m", "platform": "youtube", "target": 1000000, "title": "Placa de Ouro do YouTube (1 MILHÃO!)", "cash_bonus": 85000.0, "fan_bonus": 90000, "hof": True},
    {"key": "tw_5k", "platform": "twitch", "target": 5000, "title": "Parceiro Oficial Twitch (5K Seguidores)", "cash_bonus": 800.0, "fan_bonus": 1000, "hof": False},
    {"key": "tw_50k", "platform": "twitch", "target": 50000, "title": "Top Streamer do Cenário (50K)", "cash_bonus": 5000.0, "fan_bonus": 6000, "hof": False},
    {"key": "tw_250k", "platform": "twitch", "target": 250000, "title": "Ícone Global das Lives (250K)", "cash_bonus": 25000.0, "fan_bonus": 25000, "hof": True},
]


def ensure_creator_profile(conn: sqlite3.Connection, career_id: int) -> sqlite3.Row:
    row = conn.execute("SELECT * FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada.")
    iso_date = career["career_date"] or "2026-01-05"
    now = datetime.now().isoformat(timespec="seconds")

    if not row:
        user = conn.execute("SELECT name FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
        ch_name = f"{user['name']} BH" if user else "Valhalla Channel"
        init_yt = max(50, round(int(career["fanbase"] or 250) * 0.25))
        init_tw = max(30, round(int(career["fanbase"] or 250) * 0.18))
        conn.execute(
            """
            INSERT INTO creator_profiles (
                career_id, channel_name, yt_subs, yt_total_views, yt_monetized,
                twitch_followers, twitch_subs, twitch_avg_viewers,
                last_action_date, created_at, updated_at
            ) VALUES (?, ?, ?, 0, ?, ?, 0, 8, ?, ?, ?)
            """,
            (career_id, ch_name, init_yt, 1 if init_yt >= YOUTUBE_MONETIZATION_SUBS else 0, init_tw, iso_date, now, now),
        )
        row = conn.execute("SELECT * FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    elif row["last_action_date"] != iso_date:
        conn.execute(
            "UPDATE creator_profiles SET videos_today = 0, streams_today = 0, last_action_date = ?, updated_at = ? WHERE career_id = ?",
            (iso_date, now, career_id),
        )
        row = conn.execute("SELECT * FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    return row


def _creator_multipliers(conn: sqlite3.Connection, career: sqlite3.Row, cp: sqlite3.Row, user: sqlite3.Row) -> dict:
    """
    Balanced ADDITIVE & strictly-capped creator quality bonuses (NEVER compounding multiplicatively!).
      - total_video_mult: strictly 1.00x .. 2.15x
      - total_stream_mult: strictly 1.00x .. 1.95x
      - growth_mult: strictly 1.00x .. 1.75x
    """
    mic_b = (max(1, int(cp["mic_cam_level"] or 1)) - 1) * 0.05     # 0 .. +20%
    ed_b = max(0, int(cp["editor_level"] or 0)) * 0.06             # 0 .. +30%
    cl_b = max(0, int(cp["clips_level"] or 0)) * 0.08              # 0 .. +40%
    disc_lv = int(cp["discord_level"] or 1) if int(cp["discord_created"] or 0) else 0
    disc_b = disc_lv * 0.05                                        # 0 .. +25%

    up_rows = {
        r["code"]
        for r in conn.execute("SELECT code FROM upgrades WHERE career_id = ? AND purchased = 1", (career["id"],)).fetchall()
    }
    studio_b = 0.12 if "stream_studio" in up_rows else 0.0
    doc_b = 0.10 if "media_documentary_crew" in up_rows else 0.0

    org = get_user_org_row(conn, career["id"])
    media_lv = int(org["media_level"] or 1) if (org and "media_level" in org.keys()) else 1
    org_media_b = max(0, media_lv - 1) * 0.04                      # 0 .. +16%

    titles_tot = int(user["titles_1v1"] or 0) + int(user["titles_2v2"] or 0) + int(user["titles_3v3"] or 0)
    clout_b = min(0.28, titles_tot * 0.025 + max(0, int(user["overall"]) - 75) * 0.008)
    phase_b = 0.08 if str(user["career_phase"] or "normal") == "prime" else 0.0

    total_video_mult = round(min(2.15, 1.0 + mic_b + ed_b + studio_b + doc_b + org_media_b + clout_b + phase_b), 2)
    total_stream_mult = round(min(1.95, 1.0 + mic_b + disc_b + studio_b + doc_b + org_media_b + clout_b + phase_b), 2)
    growth_mult = round(min(1.75, 1.0 + cl_b + disc_b * 0.5 + clout_b * 0.6), 2)

    return {
        "mic": round(1.0 + mic_b, 2),
        "editor": round(1.0 + ed_b, 2),
        "clips": round(1.0 + cl_b, 2),
        "discord": round(1.0 + disc_b, 2),
        "org_media": round(1.0 + org_media_b, 2),
        "org_media_level": media_lv,
        "clout": round(1.0 + clout_b, 2),
        "total_video_mult": total_video_mult,
        "total_stream_mult": total_stream_mult,
        "growth_mult": growth_mult,
    }


def _check_creator_milestones(
    conn: sqlite3.Connection,
    career: sqlite3.Row,
    cp: sqlite3.Row,
    iso_date: str,
    now: str,
) -> list[dict]:
    try:
        done = set(json.loads(cp["milestones_json"] or "[]"))
    except Exception:
        done = set()

    unlocked: list[dict] = []
    yt_s = int(cp["yt_subs"] or 0)
    tw_f = int(cp["twitch_followers"] or 0)

    for m in MILESTONES:
        if m["key"] in done:
            continue
        val = yt_s if m["platform"] == "youtube" else tw_f
        if val >= m["target"]:
            done.add(m["key"])
            unlocked.append(m)
            conn.execute(
                "UPDATE careers SET cash = ROUND(cash + ?, 2), fanbase = fanbase + ?, reputation = MIN(100, reputation + 2) WHERE id = ?",
                (m["cash_bonus"], m["fan_bonus"], career["id"]),
            )
            conn.execute(
                """
                INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
                VALUES (?, ?, ?, ?, ?, ?, 'CONTEUDO', ?)
                """,
                (
                    career["id"], career["season"], career["week"], iso_date,
                    f"🎬 MARCO DE CRIADOR: {cp['channel_name']} alcança {m['title']}!",
                    f"Bônus comemorativo de USD {m['cash_bonus']:,.0f} e +{m['fan_bonus']:,} Fãs no circuito!",
                    now,
                ),
            )
            if m["hof"]:
                from app.engine.longevity import record_hall_of_fame_milestone
                yr = int(str(iso_date)[:4]) if str(iso_date)[:4].isdigit() else (2025 + int(career["season"] or 1))
                u = conn.execute("SELECT name FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
                record_hall_of_fame_milestone(
                    conn, career["id"], year=yr, event_date=iso_date, category="user_milestone",
                    title=f"{m['title']} — {cp['channel_name']}",
                    subtitle=f"{u['name'] if u else 'Criador'} consolidou uma marca histórica na criação de conteúdo de Brawlhalla!",
                    player_id=career["user_player_id"], player_name=u["name"] if u else None,
                    region=career["region"], dedup_key=f"creator_{m['key']}", now=now,
                )

    if unlocked or (yt_s >= YOUTUBE_MONETIZATION_SUBS and not int(cp["yt_monetized"] or 0)):
        conn.execute(
            "UPDATE creator_profiles SET yt_monetized = ?, milestones_json = ?, updated_at = ? WHERE career_id = ?",
            (1 if yt_s >= YOUTUBE_MONETIZATION_SUBS else int(cp["yt_monetized"] or 0), json.dumps(sorted(done)), now, career["id"]),
        )
    return unlocked


def get_creator_dashboard(conn: sqlite3.Connection, career_id: int) -> dict:
    cp = ensure_creator_profile(conn, career_id)
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    mults = _creator_multipliers(conn, career, cp, user)

    posts = [
        dict(r)
        for r in conn.execute(
            "SELECT * FROM creator_posts WHERE career_id = ? ORDER BY id DESC LIMIT 20",
            (career_id,),
        ).fetchall()
    ]
    try:
        unlocked_keys = set(json.loads(cp["milestones_json"] or "[]"))
    except Exception:
        unlocked_keys = set()

    # Estimate recurring Monday creator income (Sublinear Backlog YT AdSense + Twitch Subs)
    yt_subs_cap = min(5_000_000, max(0, int(cp["yt_subs"] or 0)))
    tw_subs_cap = min(25_000, max(0, int(cp["twitch_subs"] or 0)))
    yt_mon = bool(cp["yt_monetized"]) or yt_subs_cap >= YOUTUBE_MONETIZATION_SUBS
    est_weekly_yt = (
        round(min(4500.0, (yt_subs_cap ** 0.74) * 0.14 * mults["org_media"]), 2)
        if yt_mon
        else 0.0
    )
    est_weekly_tw_subs = round(min(6000.0, tw_subs_cap * 0.58), 2)

    upgrades_out = []
    for k, cfg in CREATOR_UPGRADES.items():
        lvl = int(cp[cfg["col"]] or 0)
        upgrades_out.append(
            {
                "key": k,
                "label": cfg["label"],
                "desc": cfg["desc"],
                "level": lvl,
                "max_level": cfg["max_level"],
                "next_cost": cfg["costs"].get(lvl + 1),
            }
        )

    disc_lvl = int(cp["discord_level"] or 1)
    return {
        "profile": dict(cp),
        "multipliers": mults,
        "career_energy": int(career["energy"] or 0),
        "career_cash": round(float(career["cash"] or 0.0), 2),
        "career_fanbase": int(career["fanbase"] or 0),
        "user_main_legend": user["main_legend"],
        "limits": {
            "videos_today": int(cp["videos_today"] or 0),
            "max_videos_per_day": MAX_VIDEOS_PER_DAY,
            "streams_today": int(cp["streams_today"] or 0),
            "max_streams_per_day": MAX_STREAMS_PER_DAY,
            "discord_event_done_today": cp["discord_last_event_date"] == (career["career_date"] or "2026-01-05"),
        },
        "monetization": {
            "yt_monetized": yt_mon,
            "yt_subs_required": YOUTUBE_MONETIZATION_SUBS,
            "est_weekly_yt_adsense": est_weekly_yt,
            "est_weekly_twitch_subs": est_weekly_tw_subs,
            "est_weekly_total": round(est_weekly_yt + est_weekly_tw_subs, 2),
        },
        "discord": {
            "created": bool(cp["discord_created"]),
            "name": cp["discord_name"] or f"Comunidade {cp['channel_name']}",
            "members": int(cp["discord_members"] or 0),
            "level": disc_lvl,
            "max_level": 5,
            "level_label": DISCORD_LEVEL_NAMES.get(disc_lvl, "Comunidade"),
            "create_cost": 250.0,
            "next_upgrade_cost": DISCORD_UPGRADE_COSTS.get(disc_lvl + 1),
            "events": [
                {"key": k, **v} for k, v in DISCORD_EVENTS.items()
            ],
        },
        "video_types": [{"key": k, **v} for k, v in VIDEO_TYPES.items()],
        "stream_types": [{"key": k, **v} for k, v in STREAM_TYPES.items()],
        "upgrades": upgrades_out,
        "milestones": [{**m, "unlocked": m["key"] in unlocked_keys} for m in MILESTONES],
        "recent_posts": posts,
    }


def rename_creator_channel(conn: sqlite3.Connection, career_id: int, channel_name: str) -> dict:
    ensure_creator_profile(conn, career_id)
    clean = " ".join((channel_name or "").strip().split())
    if len(clean) < 2 or len(clean) > 36:
        raise ValueError("O nome do canal deve ter entre 2 e 36 caracteres.")
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute("UPDATE creator_profiles SET channel_name = ?, updated_at = ? WHERE career_id = ?", (clean, now, career_id))
    return {"ok": True, "channel_name": clean}


def publish_youtube_video(
    conn: sqlite3.Connection,
    career_id: int,
    content_type: str,
    custom_title: Optional[str] = None,
    rng: Optional[random.Random] = None,
) -> dict:
    rng = rng or random.Random()
    if content_type not in VIDEO_TYPES:
        raise ValueError(f"Tipo de vídeo inválido: {content_type}")
    cp = ensure_creator_profile(conn, career_id)
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()

    if int(cp["videos_today"] or 0) >= MAX_VIDEOS_PER_DAY:
        raise ValueError(f"Você já publicou {MAX_VIDEOS_PER_DAY} vídeos hoje! Avance o dia para gravar mais.")

    cfg = VIDEO_TYPES[content_type]
    ed_lv = int(cp["editor_level"] or 0)
    energy_cost = max(5, int(cfg["energy_cost"]) - ed_lv)
    if int(career["energy"] or 0) < energy_cost:
        raise ValueError(f"Energia insuficiente ({career['energy']}%). Este vídeo requer {energy_cost}% de energia!")

    mults = _creator_multipliers(conn, career, cp, user)
    yt_subs = min(5_000_000, max(0, int(cp["yt_subs"] or 0)))
    fanbase = min(5_000_000, max(0, int(career["fanbase"] or 250)))
    titles_tot = int(user["titles_1v1"] or 0) + int(user["titles_2v2"] or 0) + int(user["titles_3v3"] or 0)

    # Sublinear core subscriber views (realistic YouTube CTR: ~40% at 1K subs -> ~20% at 100K -> ~14% at 1M)
    core_views = (max(1, yt_subs) ** 0.86) * rng.uniform(0.62, 1.12)
    # Algorithm discovery views driven by Pro Clout & Production Quality (additive, capped!)
    discovery_views = (
        220.0
        + (max(1, fanbase) ** 0.62) * 3.0
        + titles_tot * 420.0
        + max(0, int(user["overall"] or 70) - 70) * 35.0
    ) * mults["total_video_mult"] * cfg["view_mult"] * rng.uniform(0.80, 1.25)

    viral_p = min(0.38, cfg["viral_chance"] + ed_lv * 0.02 + int(cp["clips_level"] or 0) * 0.02)
    roll = rng.random()
    viral_tag = None
    viral_mult = 1.0
    if roll < viral_p * 0.22:
        viral_tag = "🚀 VIRAL EXPLOSIVO!"
        viral_mult = rng.uniform(2.8, 4.6)
    elif roll < viral_p:
        viral_tag = "🔥 Em Alta no Algoritmo!"
        viral_mult = rng.uniform(1.6, 2.3)

    raw_views = (core_views * (0.95 + (mults["total_video_mult"] - 1.0) * 0.45) + discovery_views) * viral_mult
    views = max(250, min(1_500_000, round(raw_views)))

    # Realistic sub conversion: only non-subscriber discovery traffic converts, damped by global niche saturation!
    sat = 1.0 / (1.0 + (yt_subs / 450_000.0))
    new_viewers = max(discovery_views * viral_mult, views - core_views * 0.72)
    raw_subs = new_viewers * rng.uniform(0.012, 0.026) * cfg["sub_mult"] * mults["growth_mult"] * sat
    per_video_sub_cap = max(850, min(16_000, round(yt_subs * 0.075 + 1_100)))
    subs_gained = max(8, min(per_video_sub_cap, round(raw_subs)))
    fan_gained = max(6, round(subs_gained * 0.45))
    new_yt_subs = yt_subs + subs_gained

    monetized_now = bool(cp["yt_monetized"]) or (new_yt_subs >= YOUTUBE_MONETIZATION_SUBS)
    rpm_per_1k = rng.uniform(1.65, 3.10)
    adsense = round(min(4500.0, (views / 1000.0) * rpm_per_1k), 2) if monetized_now else 0.0

    default_titles = {
        "guide": f"GUIA DEFINITIVO DE {user['main_legend'].upper()} — Combos & Neutral!",
        "highlights": f"DESTRUINDO A RANKED ({user['elo_1v1']} ELO) DE {user['main_legend'].upper()}!",
        "meta_analysis": f"TIER LIST OFICIAL DO META — O que está quebrado agora!",
        "camp_vlog": f"BASTIDORES DO CAMPEONATO — Minha run de {user['main_legend']}!",
        "challenge": f"DESAFIO 1v1 INSANO — Subindo ELO sem perder um stock!",
    }
    title = (custom_title or "").strip()[:80] or default_titles[content_type]
    iso_date = career["career_date"] or "2026-01-05"
    now = datetime.now().isoformat(timespec="seconds")

    conn.execute(
        """
        UPDATE creator_profiles
        SET yt_subs = yt_subs + ?, yt_total_views = yt_total_views + ?,
            yt_monetized = ?, yt_adsense_total = ROUND(yt_adsense_total + ?, 2),
            videos_today = videos_today + 1, last_action_date = ?, updated_at = ?
        WHERE career_id = ?
        """,
        (subs_gained, views, 1 if monetized_now else 0, adsense, iso_date, now, career_id),
    )
    conn.execute(
        """
        UPDATE careers
        SET cash = ROUND(cash + ?, 2), fanbase = fanbase + ?,
            energy = MAX(0, energy - ?), updated_at = ?
        WHERE id = ?
        """,
        (adsense, fan_gained, energy_cost, now, career_id),
    )
    conn.execute(
        """
        INSERT INTO creator_posts (
            career_id, platform, content_type, title, views, peak_viewers,
            subs_gained, followers_gained, adsense_earned, view_rev_earned, donates_earned,
            viral_tag, event_date, created_at
        ) VALUES (?, 'youtube', ?, ?, ?, 0, ?, 0, ?, 0, 0, ?, ?, ?)
        """,
        (career_id, content_type, title, views, subs_gained, adsense, viral_tag, iso_date, now),
    )

    cp_after = conn.execute("SELECT * FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    c_after = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    unlocked = _check_creator_milestones(conn, c_after, cp_after, iso_date, now)

    return {
        "ok": True,
        "platform": "youtube",
        "title": title,
        "views": views,
        "subs_gained": subs_gained,
        "fanbase_gained": fan_gained,
        "adsense_earned": adsense,
        "monetized": monetized_now,
        "viral_tag": viral_tag,
        "energy_cost": energy_cost,
        "milestones_unlocked": [m["title"] for m in unlocked],
    }


def run_twitch_stream(
    conn: sqlite3.Connection,
    career_id: int,
    stream_type: str,
    custom_title: Optional[str] = None,
    rng: Optional[random.Random] = None,
) -> dict:
    rng = rng or random.Random()
    if stream_type not in STREAM_TYPES:
        raise ValueError(f"Tipo de live inválido: {stream_type}")
    cp = ensure_creator_profile(conn, career_id)
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()

    if int(cp["streams_today"] or 0) >= MAX_STREAMS_PER_DAY:
        raise ValueError("Você já fez sua live diária hoje! Avance o dia para abrir outra transmissão.")

    cfg = STREAM_TYPES[stream_type]
    energy_cost = int(cfg["energy_cost"])
    if int(career["energy"] or 0) < energy_cost:
        raise ValueError(f"Energia insuficiente ({career['energy']}%). Esta live requer {energy_cost}% de energia!")

    mults = _creator_multipliers(conn, career, cp, user)
    tw_f = min(2_000_000, max(0, int(cp["twitch_followers"] or 0)))
    fanbase = min(5_000_000, max(0, int(career["fanbase"] or 250)))
    disc_mem = min(250_000, max(0, int(cp["discord_members"] or 0))) if int(cp["discord_created"] or 0) else 0

    # Sublinear concurrent live viewers: realistic Brawlhalla streamer curve (15 avg starter -> 200-500 mid -> 2K-6K top global!)
    raw_viewers = (
        (max(1, tw_f) ** 0.72) * 0.34
        + (max(1, disc_mem) ** 0.62) * 0.22
        + (max(1, fanbase) ** 0.56) * 0.24
    ) * cfg["viewer_mult"] * mults["total_stream_mult"] * rng.uniform(0.84, 1.22)
    base_viewers = max(12, min(10_000, round(raw_viewers)))
    peak_viewers = min(18_000, round(base_viewers * rng.uniform(1.18, 1.55)))
    total_live_views = round(peak_viewers * rng.uniform(2.8, 4.4))

    # Realistic Live Earnings: smaller payout from views/ads + bigger sublinear payout from Donates & Bits!
    view_rev = round(min(180.0, (total_live_views / 1000.0) * rng.uniform(0.65, 1.25)), 2)
    donate_base = (base_viewers ** 0.78) * rng.uniform(0.32, 0.78) * cfg["donate_mult"] * mults["discord"]
    viral_tag = None
    if rng.random() < 0.13:
        whale = round(rng.uniform(35.0, 180.0) * max(1.0, min(2.4, (base_viewers / 400.0) ** 0.5)), 2)
        donate_base += whale
        viral_tag = f"💎 MEGA DONATE DE FÃ (+USD {whale:.0f})!"
    donates = round(max(4.0, min(2600.0, donate_base)), 2)

    new_subs = max(1, min(420, round((base_viewers ** 0.76) * rng.uniform(0.032, 0.075) * cfg["sub_mult"] * mults["discord"])))
    tw_sat = 1.0 / (1.0 + (tw_f / 180_000.0))
    new_followers = max(6, min(3200, round((peak_viewers ** 0.80) * rng.uniform(0.26, 0.58) * mults["growth_mult"] * tw_sat)))
    fan_gained = max(6, round(new_followers * 0.45))
    total_cash = round(view_rev + donates, 2)

    # Discord grows organically from lives when created (capped to prevent runaway inflation)
    disc_sat = 1.0 / (1.0 + (disc_mem / 60_000.0))
    disc_gain = min(450, round(new_followers * 0.14 * disc_sat)) if int(cp["discord_created"] or 0) else 0

    default_titles = {
        "ranked_stream": f"AO VIVO: Grind Ranked ({user['elo_1v1']} ELO) de {user['main_legend']}!",
        "sub_games": f"JOGANDO COM OS INSCRITOS & SALAS CUSTOM!",
        "watch_party": f"WATCH PARTY DO CIRCUITO + ANÁLISE AO VIVO!",
        "subathon": f"MARATONA SUBATHON — Rumo ao topo do servidor!",
    }
    title = (custom_title or "").strip()[:80] or default_titles[stream_type]
    iso_date = career["career_date"] or "2026-01-05"
    now = datetime.now().isoformat(timespec="seconds")

    new_avg = round((int(cp["twitch_avg_viewers"] or 10) * 0.65) + (base_viewers * 0.35))
    conn.execute(
        """
        UPDATE creator_profiles
        SET twitch_followers = twitch_followers + ?, twitch_subs = twitch_subs + ?,
            twitch_avg_viewers = ?, twitch_revenue_total = ROUND(twitch_revenue_total + ?, 2),
            discord_members = discord_members + ?,
            streams_today = streams_today + 1, last_action_date = ?, updated_at = ?
        WHERE career_id = ?
        """,
        (new_followers, new_subs, new_avg, total_cash, disc_gain, iso_date, now, career_id),
    )
    conn.execute(
        """
        UPDATE careers
        SET cash = ROUND(cash + ?, 2), fanbase = fanbase + ?,
            energy = MAX(0, energy - ?), updated_at = ?
        WHERE id = ?
        """,
        (total_cash, fan_gained, energy_cost, now, career_id),
    )
    conn.execute(
        """
        INSERT INTO creator_posts (
            career_id, platform, content_type, title, views, peak_viewers,
            subs_gained, followers_gained, adsense_earned, view_rev_earned, donates_earned,
            viral_tag, event_date, created_at
        ) VALUES (?, 'twitch', ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
        """,
        (career_id, stream_type, title, total_live_views, peak_viewers, new_subs, new_followers, view_rev, donates, viral_tag, iso_date, now),
    )

    cp_after = conn.execute("SELECT * FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    c_after = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    unlocked = _check_creator_milestones(conn, c_after, cp_after, iso_date, now)

    return {
        "ok": True,
        "platform": "twitch",
        "title": title,
        "views": total_live_views,
        "peak_viewers": peak_viewers,
        "avg_viewers": base_viewers,
        "subs_gained": new_subs,
        "followers_gained": new_followers,
        "fanbase_gained": fan_gained,
        "view_rev_earned": view_rev,
        "donates_earned": donates,
        "total_earned": total_cash,
        "discord_members_gained": disc_gain,
        "viral_tag": viral_tag,
        "energy_cost": energy_cost,
        "milestones_unlocked": [m["title"] for m in unlocked],
    }


def create_or_upgrade_discord(conn: sqlite3.Connection, career_id: int, discord_name: Optional[str] = None) -> dict:
    cp = ensure_creator_profile(conn, career_id)
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    now = datetime.now().isoformat(timespec="seconds")

    if not int(cp["discord_created"] or 0):
        cost = 250.0
        if float(career["cash"] or 0) < cost:
            raise ValueError(f"Saldo insuficiente! Configurar o Servidor do Discord custa USD {cost:,.0f}.")
        clean_name = " ".join((discord_name or "").strip().split()) or f"Comunidade {cp['channel_name']}"
        base_aud = min(2_000_000, int(cp["yt_subs"] or 0) + int(cp["twitch_followers"] or 0))
        init_members = max(25, min(3500, round((base_aud ** 0.72) * 0.45)))
        conn.execute("UPDATE careers SET cash = ROUND(cash - ?, 2), fanbase = fanbase + 120, updated_at = ? WHERE id = ?", (cost, now, career_id))
        conn.execute(
            """
            UPDATE creator_profiles
            SET discord_created = 1, discord_name = ?, discord_members = ?, discord_level = 1, updated_at = ?
            WHERE career_id = ?
            """,
            (clean_name[:42], init_members, now, career_id),
        )
        return {"ok": True, "created": True, "discord_name": clean_name, "members": init_members, "level": 1}

    lvl = int(cp["discord_level"] or 1)
    if lvl >= 5:
        raise ValueError("Seu servidor no Discord já está no nível máximo (Nv. 5)!")
    next_lvl = lvl + 1
    cost = DISCORD_UPGRADE_COSTS[next_lvl]
    if float(career["cash"] or 0) < cost:
        raise ValueError(f"Saldo insuficiente! Upgrade do Discord para Nv.{next_lvl} custa USD {cost:,.0f}.")
    cur_m = min(200_000, int(cp["discord_members"] or 0))
    bonus_m = min(1800, round(95 * next_lvl + (max(1, cur_m) ** 0.68) * 1.4))
    conn.execute("UPDATE careers SET cash = ROUND(cash - ?, 2), fanbase = fanbase + ?, updated_at = ? WHERE id = ?", (cost, round(bonus_m * 0.45), now, career_id))
    conn.execute(
        "UPDATE creator_profiles SET discord_level = ?, discord_members = discord_members + ?, updated_at = ? WHERE career_id = ?",
        (next_lvl, bonus_m, now, career_id),
    )
    return {"ok": True, "upgraded": True, "level": next_lvl, "label": DISCORD_LEVEL_NAMES[next_lvl], "members_added": bonus_m}


def run_discord_event(conn: sqlite3.Connection, career_id: int, event_type: str, rng: Optional[random.Random] = None) -> dict:
    rng = rng or random.Random()
    if event_type not in DISCORD_EVENTS:
        raise ValueError("Evento do Discord inválido.")
    cp = ensure_creator_profile(conn, career_id)
    if not int(cp["discord_created"] or 0):
        raise ValueError("Crie seu Servidor no Discord primeiro para realizar eventos da comunidade!")
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    iso_date = career["career_date"] or "2026-01-05"
    if cp["discord_last_event_date"] == iso_date:
        raise ValueError("Você já realizou um evento no Discord hoje! Avance o dia para o próximo.")

    cfg = DISCORD_EVENTS[event_type]
    if float(career["cash"] or 0) < cfg["cost"]:
        raise ValueError(f"Saldo insuficiente! Este evento custa USD {cfg['cost']:,.0f}.")
    if int(career["energy"] or 0) < cfg["energy_cost"]:
        raise ValueError(f"Energia insuficiente! Este evento requer {cfg['energy_cost']}% de energia.")

    lvl = int(cp["discord_level"] or 1)
    cur_m = min(200_000, int(cp["discord_members"] or 30))
    cur_f = min(5_000_000, int(career["fanbase"] or 200))
    disc_sat = 1.0 / (1.0 + (cur_m / 65_000.0))
    base_m = max(12, min(950, round(((max(1, cur_m) ** 0.65) * 0.8 + (max(1, cur_f) ** 0.52) * 0.5) * cfg["member_mult"] * (1.0 + lvl * 0.08) * disc_sat)))
    fan_gain = max(15, min(850, round(base_m * 0.75 * cfg["fan_mult"])))
    tw_sub_bonus = max(1, min(45, round(base_m * 0.03))) if event_type == "discord_tourney" else 0
    rep_b = 1 if event_type == "discord_coaching" else 0
    now = datetime.now().isoformat(timespec="seconds")

    conn.execute(
        """
        UPDATE creator_profiles
        SET discord_members = discord_members + ?, twitch_subs = twitch_subs + ?,
            discord_last_event_date = ?, updated_at = ?
        WHERE career_id = ?
        """,
        (base_m, tw_sub_bonus, iso_date, now, career_id),
    )
    conn.execute(
        """
        UPDATE careers
        SET cash = ROUND(cash - ?, 2), fanbase = fanbase + ?,
            energy = MAX(0, energy - ?), reputation = MIN(100, reputation + ?), updated_at = ?
        WHERE id = ?
        """,
        (cfg["cost"], fan_gain, cfg["energy_cost"], rep_b, now, career_id),
    )
    conn.execute(
        """
        INSERT INTO creator_posts (
            career_id, platform, content_type, title, views, peak_viewers,
            subs_gained, followers_gained, adsense_earned, view_rev_earned, donates_earned,
            viral_tag, event_date, created_at
        ) VALUES (?, 'discord', ?, ?, 0, ?, ?, ?, 0, 0, 0, NULL, ?, ?)
        """,
        (career_id, event_type, cfg["label"], base_m, tw_sub_bonus, base_m, iso_date, now),
    )
    return {
        "ok": True,
        "event": cfg["label"],
        "members_gained": base_m,
        "fanbase_gained": fan_gain,
        "subs_gained": tw_sub_bonus,
    }


def buy_creator_upgrade(conn: sqlite3.Connection, career_id: int, upgrade_key: str) -> dict:
    if upgrade_key not in CREATOR_UPGRADES:
        raise ValueError("Upgrade de criador inválido.")
    cp = ensure_creator_profile(conn, career_id)
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    cfg = CREATOR_UPGRADES[upgrade_key]
    col = cfg["col"]
    lvl = int(cp[col] or 0)
    if lvl >= cfg["max_level"]:
        raise ValueError(f"{cfg['label']} já está no nível máximo (Nv. {cfg['max_level']})!")
    next_lvl = lvl + 1
    cost = cfg["costs"][next_lvl]
    if float(career["cash"] or 0) < cost:
        raise ValueError(f"Saldo insuficiente! Upgrade custa USD {cost:,.0f}.")
    now = datetime.now().isoformat(timespec="seconds")
    conn.execute("UPDATE careers SET cash = ROUND(cash - ?, 2), updated_at = ? WHERE id = ?", (cost, now, career_id))
    conn.execute(f"UPDATE creator_profiles SET {col} = ?, updated_at = ? WHERE career_id = ?", (next_lvl, now, career_id))
    return {"ok": True, "key": upgrade_key, "label": cfg["label"], "new_level": next_lvl, "cost": cost}


def settle_monday_creator_income(
    conn: sqlite3.Connection,
    career_id: int,
    season: int,
    week: int,
    iso_date: str,
    now: str,
) -> float:
    """Weekly Monday payout: residual YouTube AdSense backlog + active Twitch Subs recurring share!"""
    cp = conn.execute("SELECT * FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    if not cp:
        return 0.0
    yt_subs = min(5_000_000, max(0, int(cp["yt_subs"] or 0)))
    tw_subs = min(25_000, max(0, int(cp["twitch_subs"] or 0)))
    yt_mon = bool(cp["yt_monetized"]) or yt_subs >= YOUTUBE_MONETIZATION_SUBS

    org = get_user_org_row(conn, career_id)
    media_lv = int(org["media_level"] or 1) if (org and "media_level" in org.keys()) else 1
    org_media_b = 1.0 + max(0, media_lv - 1) * 0.04

    yt_residual = round(min(4500.0, (yt_subs ** 0.74) * 0.14 * org_media_b), 2) if yt_mon else 0.0
    tw_subs_pay = round(min(6000.0, tw_subs * 0.58), 2)
    total = round(yt_residual + tw_subs_pay, 2)

    # Mild weekly sub churn (reduced significantly if Discord server is active!)
    disc_lv = int(cp["discord_level"] or 1) if int(cp["discord_created"] or 0) else 0
    retention = min(0.97, 0.86 + disc_lv * 0.022)
    next_tw_subs = max(0, round(tw_subs * retention))

    conn.execute(
        """
        UPDATE creator_profiles
        SET yt_adsense_total = ROUND(yt_adsense_total + ?, 2),
            twitch_revenue_total = ROUND(twitch_revenue_total + ?, 2),
            twitch_subs = ?,
            updated_at = ?
        WHERE career_id = ?
        """,
        (yt_residual, tw_subs_pay, next_tw_subs, now, career_id),
    )
    if total > 0:
        conn.execute("UPDATE careers SET cash = ROUND(cash + ?, 2) WHERE id = ?", (total, career_id))
    return total


def maybe_trigger_ranked_fan_friend_request(
    conn: sqlite3.Connection,
    career_id: int,
    opponent_ids: list[int],
    iso_date: str,
    season: int,
    week: int,
    rng: Optional[random.Random] = None,
    now: Optional[str] = None,
) -> bool:
    """
    Follower-Driven Event (4.1): After matching against someone on Ranked once you have a following,
    there's an organic chance a fan recognizes you and sends a Friend Request to your Inbox!
    """
    if not opponent_ids:
        return False
    rng = rng or random.Random()
    ts = now or datetime.now().isoformat(timespec="seconds")
    career = conn.execute("SELECT fanbase, region, bootcamp_region, bootcamp_weeks_remaining FROM careers WHERE id = ?", (career_id,)).fetchone()
    cp = conn.execute("SELECT yt_subs, twitch_followers, channel_name FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    fame = int(career["fanbase"] or 0) + (int(cp["yt_subs"] or 0) + int(cp["twitch_followers"] or 0) if cp else 0)
    if fame < 1200:
        return False

    from app.engine.season import _effective_user_region, effective_player_region
    active_reg = _effective_user_region(career)

    # Never flood inbox: at most 1 pending fan_friend_request at a time
    pending = conn.execute(
        "SELECT 1 FROM inbox_messages WHERE career_id = ? AND category = 'fan_friend_request' AND status IN ('unread', 'read') LIMIT 1",
        (career_id,),
    ).fetchone()
    if pending:
        return False

    prob = min(0.22, 0.045 + (fame / 90000.0))
    if rng.random() > prob:
        return False

    cand_ids = [int(x) for x in opponent_ids if x]
    rng.shuffle(cand_ids)
    for pid in cand_ids:
        already_f = conn.execute("SELECT 1 FROM friends WHERE career_id = ? AND player_id = ?", (career_id, pid)).fetchone()
        if already_f:
            continue
        p = conn.execute(
            "SELECT id, name, region, bootcamp_region, bootcamp_weeks_remaining, overall, main_legend, elo_1v1 FROM players WHERE id = ? AND is_user = 0",
            (pid,),
        ).fetchone()
        if not p:
            continue
        # Strictly same-server Ranked fans ONLY (never cross-region friend requests from Ranked!)
        if effective_player_region(p) != active_reg:
            continue
        ch_ref = cp["channel_name"] if (cp and cp["channel_name"]) else "seu canal"
        payload = {"player_id": int(p["id"]), "player_name": p["name"], "region": p["region"], "overall": int(p["overall"])}
        conn.execute(
            """
            INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
            VALUES (?, ?, ?, ?, 'fan_friend_request', ?, ?, ?, 'unread', ?)
            """,
            (
                career_id, season, week, iso_date,
                f"Pedido de Amizade (Fã da Ranked): {p['name']} ({p['region']})!",
                f"\"CARAMBA, É VOCÊ MESMO?! Acabei de cair contra você na Ranked ({p['elo_1v1']} ELO • {p['main_legend']}) e sou muito fã do {ch_ref}! Aceita meu pedido de amizade?\"",
                json.dumps(payload, ensure_ascii=False), ts,
            ),
        )
        return True
    return False


def maybe_trigger_pro_org_application(
    conn: sqlite3.Connection,
    career_id: int,
    iso_date: str,
    season: int,
    week: int,
    rng: Optional[random.Random] = None,
    now: Optional[str] = None,
) -> bool:
    """
    Fame-Driven Event (4.1): Once the user owns an ORG with roster space & strong fame/reach,
    OVR 85+ pros organically message the user's Inbox asking to join the ORG at a discounted signing bonus!
    """
    rng = rng or random.Random()
    ts = now or datetime.now().isoformat(timespec="seconds")
    org = get_user_org_row(conn, career_id)
    if not org:
        return False

    career = conn.execute("SELECT fanbase FROM careers WHERE id = ?", (career_id,)).fetchone()
    cp = conn.execute("SELECT yt_subs, twitch_followers FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    fame = int(career["fanbase"] or 0) + (int(cp["yt_subs"] or 0) + int(cp["twitch_followers"] or 0) if cp else 0)
    if fame < 6000 and int(org["prestige"] or 0) < 78:
        return False

    fac = max(1, min(8, int(org["facility_level"] or 1)))
    cap = STRUCTURE_PILLARS["facility"]["roster_caps"][fac]
    curr_npcs = conn.execute(
        "SELECT COUNT(*) FROM players WHERE career_id = ? AND organization_id = ? AND is_user = 0",
        (career_id, org["id"]),
    ).fetchone()[0]
    if curr_npcs + 1 >= cap:
        return False

    pending = conn.execute(
        "SELECT 1 FROM inbox_messages WHERE career_id = ? AND category = 'org_player_application' AND status IN ('unread', 'read') LIMIT 1",
        (career_id,),
    ).fetchone()
    if pending:
        return False

    aca = int(org["academy_level"] or 1) if "academy_level" in org.keys() else 1
    prob = min(0.38, 0.12 + (fame / 120000.0) + (aca - 1) * 0.04)
    if rng.random() > prob:
        return False

    cand = conn.execute(
        """
        SELECT p.id, p.name, p.region, p.overall, p.potential, p.main_legend
        FROM players p
        LEFT JOIN organizations o ON o.id = p.organization_id
        WHERE p.career_id = ? AND p.is_user = 0 AND p.is_retired_legend = 0
          AND (p.organization_id IS NULL OR (o.is_user_owned = 0 AND o.is_originals = 0 AND o.tier >= 2))
          AND p.overall >= 85
        ORDER BY CASE WHEN p.organization_id IS NULL THEN 0 ELSE 1 END, RANDOM()
        LIMIT 1
        """,
        (career_id,),
    ).fetchone()
    if not cand:
        return False

    from app.engine.org_manager import estimate_player_contract_terms
    terms = estimate_player_contract_terms(int(cand["overall"]), int(cand["potential"]))
    disc_bonus = round(terms["signing_bonus"] * 0.50, 0)
    payload = {
        "player_id": int(cand["id"]),
        "player_name": cand["name"],
        "region": cand["region"],
        "overall": int(cand["overall"]),
        "potential": int(cand["potential"]),
        "weekly_salary": terms["weekly_salary"],
        "discounted_signing_bonus": disc_bonus,
    }
    conn.execute(
        """
        INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
        VALUES (?, ?, ?, ?, 'org_player_application', ?, ?, ?, 'unread', ?)
        """,
        (
            career_id, season, week, iso_date,
            f"Candidatura para sua ORG: {cand['name']} ({cand['overall']} OVR • {cand['region']})!",
            (
                f"\"Salve! Acompanho o crescimento absurdo da {org['name']} [{org['tag']}] e do seu conteúdo no cenário. "
                f"Quero muito jogar por vocês! Aceito assinar com 50% de desconto nas luvas (USD {disc_bonus:,.0f} + USD {terms['weekly_salary']:,.0f}/sem).\""
            ),
            json.dumps(payload, ensure_ascii=False), ts,
        ),
    )
    return True
