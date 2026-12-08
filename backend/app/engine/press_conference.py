"""
Post-Camp Stage Press Conferences & Trash Talk Engine.

Triggers automatically when the user:
  - Finishes Top 4 or wins a Championship (#1..#4) in any tournament, OR
  - Defeats/eliminates an Official Rival in a tournament series!

Offers 3 strategic interview styles:
  1. `humble`    (Humilde / Profissional) -> ++Reputation, Sponsor boost, modest Fanbase
  2. `confident` (Confiante / Hype)       -> ++Fanbase, +Morale, +Creator Growth
  3. `trashtalk` (Farpada / Trash Talk)   -> +++Viral Fanbase, heats/births Official Rivalry immediately, ++Creator Growth, -2 Corp Rep
"""

from __future__ import annotations

from datetime import datetime
import json
import random
import sqlite3
from typing import Optional


def maybe_create_press_conference(
    conn: sqlite3.Connection,
    career_id: int,
    tournament_id: Optional[int],
    tournament_name: str,
    tier: str,
    placement: int,
    event_date: str,
    rival_id: Optional[int] = None,
    rival_name: Optional[str] = None,
    trigger_kind: str = "top4",  # "title" | "top4" | "rival_win"
    now: Optional[str] = None,
) -> Optional[int]:
    """Creates a pending Post-Camp Press Conference if one does not already exist for this tournament."""
    ts = now or datetime.now().isoformat(timespec="seconds")
    if tournament_id:
        dup = conn.execute(
            "SELECT id FROM press_conferences WHERE career_id = ? AND tournament_id = ? LIMIT 1",
            (career_id, tournament_id),
        ).fetchone()
        if dup:
            return None

    # Find a notable opponent (either passed rival_name or another Top 4 player from this tournament!)
    target_rid = rival_id
    target_rname = rival_name
    if not target_rname and tournament_id:
        career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
        uid = int(career["user_player_id"]) if career else -1
        opp_r = conn.execute(
            """
            SELECT p.id, p.name
            FROM tournament_entries te
            JOIN players p ON p.id = te.player_id
            WHERE te.tournament_id = ? AND p.id != ? AND te.final_placement IS NOT NULL
            ORDER BY te.final_placement ASC
            LIMIT 1
            """,
            (tournament_id, uid),
        ).fetchone()
        if opp_r:
            target_rid = int(opp_r["id"])
            target_rname = str(opp_r["name"])
    opp_label = target_rname or "a concorrência"

    if trigger_kind == "rival_win" and target_rname:
        question = (
            f"Você acabou de derrubar seu Rival Oficial {target_rname} no {tournament_name}! "
            f"O palco inteiro está olhando para você agora — o que você diz na entrevista ao vivo?"
        )
        options = [
            {
                "style": "humble",
                "label": "🤝 Resposta Humilde",
                "quote": f"\"Respeito muito o {target_rname}, ele sempre me força a jogar no meu limite. Hoje os detalhes encaixaram para o meu lado e agradeço aos patrocinadores e à torcida.\"",
                "preview": "+4 Reputação • ++Interesse de Patrocinadores • +Fanbase",
            },
            {
                "style": "confident",
                "label": "🔥 Confiante / Hype",
                "quote": f"\"Treinei a semana inteira focado nessa matchup! Quando entro focado no palco, não importa quem esteja do outro lado — essa chave é minha!\"",
                "preview": "++Fanbase • +Moral • +Crescimento nas Redes",
            },
            {
                "style": "trashtalk",
                "label": "🌶️ Farpada / Trash Talk",
                "quote": f"\"O {target_rname} falou muito a temporada inteira, mas no palco a história é outra. Da próxima vez traz um plano B, porque o meu neutral já morou de aluguel na cabeça dele!\"",
                "preview": "+++Explosão Viral de Fãs • 🔥 Esquenta Rivalidade na hora • -2 Rep",
            },
        ]
    elif placement == 1:
        question = (
            f"CAMPEÃO DO {tournament_name.upper()}! Com o troféu nas mãos e a arena vibrando, "
            f"qual recado você deixa na coletiva oficial pós-título?"
        )
        options = [
            {
                "style": "humble",
                "label": "🤝 Discurso de Campeão Humilde",
                "quote": f"\"Esse título é fruto de consistência, estudo de matchups e apoio de quem acreditou no meu trabalho. Parabéns ao {opp_label} pela campanha incrível.\"",
                "preview": "+5 Reputação • ++Chance de Novo Patrocínio • +Fanbase",
            },
            {
                "style": "confident",
                "label": "🔥 Confiante / Hype de Palco",
                "quote": f"\"Eu avisei que essa temporada seria diferente! Isso é só o começo — podem anotar meu nome porque o próximo Major também tem dono!\"",
                "preview": "++Grande Salto de Fanbase • +10 Moral • +Inscritos/Seguidores",
            },
            {
                "style": "trashtalk",
                "label": "🌶️ Farpada / Trash Talk Histórico",
                "quote": f"\"Sinceramente? Achei que a final contra {opp_label} ia dar mais trabalho. Se o resto do servidor não acordar, vou empilhar troféus o ano inteiro!\"",
                "preview": "+++Clipe Viral & Hype Máximo • 🔥 Acende Rivalidade Oficial • -2 Rep",
            },
        ]
    else:
        question = (
            f"Grande campanha garantindo Top {placement} no {tournament_name}! "
            f"Os repórteres querem saber sua leitura do campeonato e o recado para a próxima etapa:"
        )
        options = [
            {
                "style": "humble",
                "label": "🤝 Humilde & Focado",
                "quote": f"\"Muito feliz com a consistência no Top {placement}. Já anotei o que preciso corrigir nos replays e volto ainda mais forte na próxima semana.\"",
                "preview": "+4 Reputação • +Aprovação de Patrocinadores • +Fanbase",
            },
            {
                "style": "confident",
                "label": "🔥 Confiante / Hype",
                "quote": f"\"Cheguei no Top {placement} provando que pertenço à elite! Na próxima chave eu vou buscar aquele #1 sem tirar o pé do acelerador!\"",
                "preview": "++Fanbase • +6 Moral • +Seguidores",
            },
            {
                "style": "trashtalk",
                "label": "🌶️ Farpada / Provocação",
                "quote": f"\"O {opp_label} deu sorte hoje de escapar no detalhe. Quero encontrar eles de novo na próxima chave pra mostrar quem realmente manda aqui!\"",
                "preview": "+++Fanbase Viral • 🔥 Esquenta Rivalidade • -2 Rep",
            },
        ]

    cur = conn.execute(
        """
        INSERT INTO press_conferences (
            career_id, tournament_id, tournament_name, placement, rival_id, rival_name,
            question, options_json, chosen_style, outcome_text, event_date, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?)
        """,
        (
            career_id, tournament_id, tournament_name, placement, target_rid, target_rname,
            question, json.dumps(options, ensure_ascii=False), event_date, ts,
        ),
    )
    return cur.lastrowid


def get_pending_press_conference(conn: sqlite3.Connection, career_id: int) -> Optional[dict]:
    row = conn.execute(
        """
        SELECT * FROM press_conferences
        WHERE career_id = ? AND chosen_style IS NULL
        ORDER BY id DESC LIMIT 1
        """,
        (career_id,),
    ).fetchone()
    if not row:
        return None
    d = dict(row)
    try:
        d["options"] = json.loads(d.pop("options_json", "[]") or "[]")
    except Exception:
        d["options"] = []
    return d


def answer_press_conference(conn: sqlite3.Connection, career_id: int, pc_id: int, style: str) -> dict:
    style = (style or "").strip().lower()
    if style not in ("humble", "confident", "trashtalk"):
        raise ValueError("Estilo de resposta inválido. Escolha: humble, confident ou trashtalk.")

    row = conn.execute(
        "SELECT * FROM press_conferences WHERE id = ? AND career_id = ?",
        (pc_id, career_id),
    ).fetchone()
    if not row:
        raise ValueError("Entrevista não encontrada.")
    if row["chosen_style"] is not None:
        raise ValueError("Você já respondeu esta coletiva pós-camp!")

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT name FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    uname = user["name"] if user else "Jogador"
    now = datetime.now().isoformat(timespec="seconds")
    iso_date = career["career_date"] or row["event_date"] or "2026-01-05"

    # Scale impact with placement (Title > Top 4)
    is_title = int(row["placement"] or 4) == 1
    mult = 1.65 if is_title else 1.0

    fan_gain = 0
    rep_delta = 0
    morale_delta = 0
    rivalry_heated = False
    sponsor_bonus_sent = False

    if style == "humble":
        rep_delta = 5 if is_title else 4
        fan_gain = round(380 * mult)
        morale_delta = 4
        headline = f"CLASSE NO PALCO: {uname} elogia adversários após {row['tournament_name']} e encanta patrocinadores!"
        outcome = (
            f"Sua postura profissional repercutiu muito bem entre marcas e organizações! "
            f"(+{rep_delta} Reputação • +{fan_gain:,} Fãs)"
        )
        # High chance of triggering a real-brand Sponsor proposal immediately!
        eligible_sp = conn.execute(
            """
            SELECT * FROM sponsors
            WHERE career_id = ? AND is_active = 0 AND min_fanbase <= ?
            ORDER BY tier DESC, weekly_payout DESC LIMIT 1
            """,
            (career_id, int(career["fanbase"] or 0) + fan_gain + 600),
        ).fetchone()
        if eligible_sp and random.random() < 0.65:
            sponsor_bonus_sent = True
            payload = {
                "sponsor_id": eligible_sp["id"],
                "name": eligible_sp["name"],
                "category": eligible_sp["category"],
                "weekly_payout": eligible_sp["weekly_payout"],
                "podium_bonus": eligible_sp["podium_bonus"],
            }
            conn.execute(
                """
                INSERT INTO inbox_messages (career_id, season, week, event_date, category, title, body, payload_json, status, created_at)
                VALUES (?, ?, ?, ?, 'sponsor_offer', ?, ?, ?, 'unread', ?)
                """,
                (
                    career_id, career["season"], career["week"], iso_date,
                    f"Proposta de Patrocínio Pós-Coletiva — {eligible_sp['name']}",
                    f"A {eligible_sp['name']} ({eligible_sp['category']}) adorou sua entrevista no {row['tournament_name']} e quer fechar contrato: USD {eligible_sp['weekly_payout']:.0f}/sem + USD {eligible_sp['podium_bonus']:.0f} por pódio!",
                    json.dumps(payload, ensure_ascii=False), now,
                ),
            )
            outcome += f" • 📩 Nova proposta de patrocínio da {eligible_sp['name']} chegou nos E-mails!"
    elif style == "confident":
        rep_delta = 1
        fan_gain = round(1050 * mult)
        morale_delta = 10 if is_title else 7
        headline = f"HYPE TOTAL! {uname} inflama a torcida na entrevista após o {row['tournament_name']}!"
        outcome = f"O clipe da sua entrevista bombou nas redes! (+{fan_gain:,} Fãs • +{morale_delta} Moral • +1 Reputação)"
    else:  # trashtalk
        rep_delta = -2
        fan_gain = round(2100 * mult)
        morale_delta = 6
        opp_name = row["rival_name"] or "os rivais"
        headline = f"🔥 TRASH TALK NO PALCO! {uname} dispara farpas contra {opp_name} após {row['tournament_name']}!"
        outcome = f"A comunidade foi à loucura com o clipe viral! (+{fan_gain:,} Fãs • -2 Rep)"

        # Immediately heat up / birth Official Rivalry against rival_id!
        if row["rival_id"]:
            rid = int(row["rival_id"])
            existing_rv = conn.execute(
                "SELECT * FROM rivalries WHERE career_id = ? AND opponent_id = ? ORDER BY is_official DESC LIMIT 1",
                (career_id, rid),
            ).fetchone()
            if existing_rv:
                new_int = min(100, int(existing_rv["intensity"] or 0) + 28)
                conn.execute(
                    "UPDATE rivalries SET intensity = ?, is_official = 1, rivalry_title = COALESCE(rivalry_title, 'Rivalidade de Palco'), last_meeting_date = ? WHERE id = ?",
                    (new_int, iso_date, existing_rv["id"]),
                )
            else:
                conn.execute(
                    """
                    INSERT INTO rivalries (
                        career_id, opponent_id, mode, meetings_total, camp_meetings, decisive_meetings,
                        user_wins, opp_wins, intensity, is_official, rivalry_title, last_meeting_date, created_at
                    ) VALUES (?, ?, '1v1', 1, 1, 1, 1, 0, 78, 1, 'Treta de Coletiva 🔥', ?, ?)
                    """,
                    (career_id, rid, iso_date, now),
                )
            rivalry_heated = True
            outcome += f" • 🔥 Rivalidade Oficial contra {opp_name} esquentou na hora!"

    conn.execute(
        """
        UPDATE careers
        SET fanbase = fanbase + ?,
            reputation = MAX(0, MIN(100, reputation + ?)),
            morale = MAX(0, MIN(100, morale + ?)),
            updated_at = ?
        WHERE id = ?
        """,
        (fan_gain, rep_delta, morale_delta, now, career_id),
    )

    # Also boost Creator Channel subs/followers if user is a Content Creator!
    cp = conn.execute("SELECT career_id FROM creator_profiles WHERE career_id = ?", (career_id,)).fetchone()
    if cp and style in ("confident", "trashtalk"):
        yt_b = round(fan_gain * (0.45 if style == "trashtalk" else 0.25))
        tw_b = round(fan_gain * (0.35 if style == "trashtalk" else 0.20))
        conn.execute(
            "UPDATE creator_profiles SET yt_subs = yt_subs + ?, twitch_followers = twitch_followers + ?, updated_at = ? WHERE career_id = ?",
            (yt_b, tw_b, now, career_id),
        )

    conn.execute(
        "UPDATE press_conferences SET chosen_style = ?, outcome_text = ? WHERE id = ?",
        (style, outcome, pc_id),
    )
    conn.execute(
        """
        INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 'COLETIVA', ?)
        """,
        (career_id, career["season"], career["week"], iso_date, headline, outcome, now),
    )

    return {
        "ok": True,
        "style": style,
        "headline": headline,
        "summary": outcome,
        "fanbase_gained": fan_gain,
        "fanbase_delta": fan_gain,
        "reputation_delta": rep_delta,
        "morale_delta": morale_delta,
        "rivalry_heated": rivalry_heated,
        "rivalry_heat_delta": 28 if rivalry_heated else 0,
        "sponsor_bonus_sent": sponsor_bonus_sent,
        "sponsor_bonus_triggered": sponsor_bonus_sent,
        "outcome_text": outcome,
    }
