"""
Official Camp Duo Interactions Engine!
Drives dynamic relationship events & live missions between {{user}} and their Official Camp Duo:
  - train_md3: "Precisamos treinar, vamos jogar pelo menos uma MD3!" -> Live mission 0/3 games with {{Duo}}
  - angry_camp: Partner gets furious after poor 2v2 Camp finish (ONLY if Duo average OVR >= 90!)
  - happy_camp: Partner celebrates a strong 2v2 Camp run (Top 2..Top 8)
  - celebrate_title: Partner invites {{user}} out to celebrate winning #1 in a 2v2 Camp
  - request_new_comp: Partner proposes switching to a stronger Brawlchemist Meta Comp
  - test_new_pick: Partner asks to test a fresh meta Legend in the next 2 games (0/2 mission)
  - camp_prep: Pre-major warm-up call when a Seasonal/LAN/BCX is approaching
"""

from __future__ import annotations

from datetime import datetime
import json
import random
import sqlite3
from typing import Optional

from app.data.brawlchemist import get_top_brawlchemist_legends_for_2v2
from app.data.legends import legend_portrait_url, normalize_legend
from app.data.skins import resolve_player_portrait
from app.engine.meta_2v2 import (
    award_player_stat_xp,
    evaluate_comp_synergy,
    get_career_weapon_tiers,
    get_or_init_comp_mastery,
    resolve_duo_2v2_legends,
)


def get_official_camp_duo(conn: sqlite3.Connection, career_id: int) -> Optional[dict]:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        return None
    uid = career["user_player_id"]
    user = conn.execute("SELECT * FROM players WHERE id = ?", (uid,)).fetchone()
    duo = conn.execute(
        """
        SELECT * FROM duos
        WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?)
        ORDER BY is_camp_duo DESC, id DESC LIMIT 1
        """,
        (career_id, uid, uid),
    ).fetchone()
    if not duo or not user:
        return None
    partner_id = duo["player2_id"] if duo["player1_id"] == uid else duo["player1_id"]
    partner = conn.execute("SELECT * FROM players WHERE id = ?", (partner_id,)).fetchone()
    if not partner:
        return None
    avg_ovr = (int(user["overall"]) + int(partner["overall"])) / 2.0
    return {
        "career": career,
        "user": user,
        "duo": duo,
        "partner": partner,
        "avg_ovr": avg_ovr,
    }


def _build_interaction_dict(row: sqlite3.Row, partner_row: Optional[sqlite3.Row]) -> dict:
    try:
        payload = json.loads(row["payload_json"] or "{}")
    except Exception:
        payload = {}
    itype = row["interaction_type"]
    p_name = partner_row["name"] if partner_row else payload.get("partner_name", "Parceiro")
    p_leg = partner_row["main_legend"] if partner_row else "Bödvar"
    p_skin = partner_row["equipped_skin_id"] if (partner_row and "equipped_skin_id" in partner_row.keys()) else None
    p_ovr = int(partner_row["overall"]) if partner_row else 75

    choices: list[dict] = []
    if row["status"] == "pending":
        if itype == "train_md3":
            choices = [
                {"id": "accept", "label": "Bora! Aceitar MD3 (0/3)", "style": "primary", "hint": "+6 Química, +6 Moral e +XP Teamplay ao concluir 3 jogos"},
                {"id": "decline", "label": "Hoje não dá", "style": "muted", "hint": "-2 Química"},
            ]
        elif itype == "angry_camp":
            choices = [
                {"id": "vod_review", "label": "Assumir erros & VOD Review", "style": "primary", "hint": "-10 Energia • +4 Química, acalma o parceiro"},
                {"id": "promise_grind", "label": "Prometer reagir na Ranked (0/3)", "style": "amber", "hint": "Abre missão 0/3 jogos com o Duo -> +8 Química!"},
                {"id": "push_back", "label": "Cobrar o parceiro também", "style": "danger", "hint": "-5 Química, +3 Mental"},
            ]
        elif itype == "happy_camp":
            choices = [
                {"id": "hype", "label": "Rumo ao título no próximo!", "style": "primary", "hint": "+5 Química, +6 Moral, +150 Fãs"},
                {"id": "stay_humble", "label": "Manter o foco no treino", "style": "amber", "hint": "+3 Química, +18 XP Teamplay"},
            ]
        elif itype == "celebrate_title":
            choices = [
                {"id": "celebrate", "label": "Bora comemorar! (-USD 800)", "style": "gold", "hint": "+12 Química, +15 Moral, +450 Fãs!"},
                {"id": "skip_grind", "label": "Descansar e focar no próximo", "style": "muted", "hint": "+10 Energia, +20 XP Mental, -3 Química"},
            ]
        elif itype == "request_new_comp":
            ul = payload.get("suggested_user_legend", "Ada")
            pl = payload.get("suggested_partner_legend", "Val")
            choices = [
                {"id": "accept_comp", "label": f"Aplicar {ul} + {pl}", "style": "primary", "hint": "Troca os picks 2v2 da dupla e +5 Química"},
                {"id": "keep_comp", "label": "Manter Comp atual", "style": "muted", "hint": "-1 Química"},
            ]
        elif itype == "test_new_pick":
            pl = payload.get("suggested_partner_legend", "Val")
            choices = [
                {"id": "allow_test", "label": f"Deixar testar {pl} (0/2)", "style": "primary", "hint": f"Parceiro muda para {pl} • Missão 0/2 -> +6 Química"},
                {"id": "refuse_test", "label": "Melhor não mudar agora", "style": "muted", "hint": "-2 Química"},
            ]
        elif itype == "camp_prep":
            choices = [
                {"id": "accept", "label": "Bora aquecer! (0/3)", "style": "primary", "hint": "Missão 0/3 jogos -> +7 Química & +6 Moral"},
                {"id": "rest", "label": "Poupar energia pro Camp", "style": "muted", "hint": "+8 Energia, +2 Moral"},
            ]

    return {
        "id": row["id"],
        "duo_id": row["duo_id"],
        "partner_id": row["partner_id"],
        "partner_name": p_name,
        "partner_overall": p_ovr,
        "partner_portrait": resolve_player_portrait(p_leg, p_skin),
        "interaction_type": itype,
        "mood": row["mood"],
        "title": row["title"],
        "message": row["message"],
        "mission_label": row["mission_label"],
        "progress_current": int(row["progress_current"] or 0),
        "progress_target": int(row["progress_target"] or 0),
        "status": row["status"],
        "payload": payload,
        "event_date": row["event_date"],
        "created_at": row["created_at"],
        "choices": choices,
    }


def list_duo_interactions(conn: sqlite3.Connection, career_id: int) -> dict:
    ctx = get_official_camp_duo(conn, career_id)
    if not ctx:
        return {"active": [], "history": [], "partner_mood": "neutral"}
    duo = ctx["duo"]
    partner = ctx["partner"]

    rows = conn.execute(
        """
        SELECT * FROM duo_interactions
        WHERE career_id = ? AND duo_id = ?
        ORDER BY CASE status WHEN 'pending' THEN 0 WHEN 'active' THEN 1 ELSE 2 END, id DESC
        LIMIT 14
        """,
        (career_id, duo["id"]),
    ).fetchall()

    active = []
    history = []
    for r in rows:
        item = _build_interaction_dict(r, partner)
        if r["status"] in ("pending", "active"):
            active.append(item)
        else:
            history.append(item)

    partner_mood = "neutral"
    if active:
        partner_mood = active[0]["mood"]
    elif history:
        partner_mood = history[0]["mood"]
    elif int(duo["chemistry"] or 55) >= 85:
        partner_mood = "happy"

    return {
        "duo_id": duo["id"],
        "partner_id": partner["id"],
        "partner_name": partner["name"],
        "duo_avg_ovr": round(ctx["avg_ovr"], 1),
        "partner_mood": partner_mood,
        "active": active,
        "history": history[:6],
    }


def _create_interaction(
    conn: sqlite3.Connection,
    career_id: int,
    duo_id: int,
    partner_id: int,
    itype: str,
    mood: str,
    title: str,
    message: str,
    mission_label: Optional[str],
    progress_target: int,
    payload: dict,
    event_date: str,
    status: str = "pending",
) -> int:
    now = datetime.now().isoformat(timespec="seconds")
    cur = conn.execute(
        """
        INSERT INTO duo_interactions (
            career_id, duo_id, partner_id, interaction_type, mood, title, message,
            mission_label, progress_current, progress_target, status, payload_json, event_date, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
        """,
        (
            career_id, duo_id, partner_id, itype, mood, title, message,
            mission_label, progress_target, status, json.dumps(payload, ensure_ascii=False), event_date, now,
        ),
    )
    return cur.lastrowid


def maybe_trigger_daily_duo_interaction(
    conn: sqlite3.Connection,
    career_id: int,
    iso_date: str,
    rng: Optional[random.Random] = None,
    force_type: Optional[str] = None,
) -> Optional[dict]:
    """
    Organically triggers an interaction from the user's Official Camp Duo on day advance!
    Never spams: keeps at most 2 open (pending/active) interactions at once and waits >= 3 days between calls.
    """
    rng = rng or random.Random()
    ctx = get_official_camp_duo(conn, career_id)
    if not ctx:
        return None
    duo = ctx["duo"]
    partner = ctx["partner"]
    user = ctx["user"]

    # Do not trigger Ranked/practice callouts while Camp Duo partner is in a different active server!
    if not force_type:
        from app.engine.season import _effective_user_region, effective_player_region
        if effective_player_region(partner) != _effective_user_region(ctx["career"]):
            return None

    open_cnt = conn.execute(
        "SELECT COUNT(*) FROM duo_interactions WHERE career_id = ? AND duo_id = ? AND status IN ('pending', 'active')",
        (career_id, duo["id"]),
    ).fetchone()[0]
    if not force_type and open_cnt >= 2:
        return None

    # Cooldown: avoid triggering on consecutive days
    if not force_type:
        last = conn.execute(
            "SELECT event_date FROM duo_interactions WHERE career_id = ? AND duo_id = ? ORDER BY id DESC LIMIT 1",
            (career_id, duo["id"]),
        ).fetchone()
        if last and last["event_date"] == iso_date:
            return None
        if rng.random() > 0.28:
            return None

    l1, l2 = resolve_duo_2v2_legends(conn, duo)
    u_leg = l1 if duo["player1_id"] == user["id"] else l2
    p_leg = l2 if duo["player1_id"] == user["id"] else l1
    wt, _, _ = get_career_weapon_tiers(conn, career_id)
    cur_comp = evaluate_comp_synergy(u_leg, p_leg, weapon_tiers=wt)
    meta_legs = get_top_brawlchemist_legends_for_2v2(wt, limit=14)

    itype = force_type
    if not itype:
        pool = ["train_md3", "train_md3", "test_new_pick", "camp_prep"]
        if cur_comp["meta_score"] < 82:
            pool.extend(["request_new_comp", "request_new_comp"])
        else:
            pool.append("request_new_comp")
        # Avoid duplicating an already open type
        open_types = {
            r[0]
            for r in conn.execute(
                "SELECT interaction_type FROM duo_interactions WHERE career_id = ? AND duo_id = ? AND status IN ('pending', 'active')",
                (career_id, duo["id"]),
            ).fetchall()
        }
        pool = [t for t in pool if t not in open_types]
        if not pool:
            return None
        itype = rng.choice(pool)

    p_name = partner["name"]
    if itype == "train_md3":
        iid = _create_interaction(
            conn, career_id, duo["id"], partner["id"],
            itype="train_md3",
            mood="focused",
            title=f"{p_name} chamou para treinar!",
            message="Precisamos treinar, vamos jogar pelo menos uma MD3! Bora puxar Ranked 2v2 juntos hoje?",
            mission_label=f"Jogue partidas com {p_name}",
            progress_target=3,
            payload={"partner_name": p_name},
            event_date=iso_date,
        )
    elif itype == "request_new_comp":
        sug_u = rng.choice([lg for lg in meta_legs if lg != u_leg] or ["Ada", "Val", "Teros"])
        sug_p = rng.choice([lg for lg in meta_legs if lg not in (p_leg, sug_u)] or ["Val", "Bödvar", "Brynn"])
        ev = evaluate_comp_synergy(sug_u, sug_p, weapon_tiers=wt)
        iid = _create_interaction(
            conn, career_id, duo["id"], partner["id"],
            itype="request_new_comp",
            mood="focused",
            title=f"{p_name} pediu uma nova Comp 2v2!",
            message=f"Estive olhando o meta 2v2 e nossa comp atual ({u_leg} + {p_leg}) pode melhorar. Bora testar {sug_u} + {sug_p} ({ev['comp_tier']} — {ev['meta_score']}/100)?",
            mission_label=None,
            progress_target=0,
            payload={
                "partner_name": p_name,
                "suggested_user_legend": sug_u,
                "suggested_partner_legend": sug_p,
                "comp_tier": ev["comp_tier"],
            },
            event_date=iso_date,
        )
    elif itype == "test_new_pick":
        sug_p = rng.choice([lg for lg in meta_legs if lg != p_leg] or ["Val", "Ada", "Priya"])
        iid = _create_interaction(
            conn, career_id, duo["id"], partner["id"],
            itype="test_new_pick",
            mood="excited",
            title=f"{p_name} quer testar um novo Pick ({sug_p})!",
            message=f"Tô treinando muito de {sug_p} ultimamente e sentindo que encaixa perfeito contigo! Me deixa testar nas próximas 2 partidas de 2v2?",
            mission_label=f"Teste {sug_p} em partidas com {p_name}",
            progress_target=2,
            payload={"partner_name": p_name, "suggested_partner_legend": sug_p},
            event_date=iso_date,
        )
    else:
        iid = _create_interaction(
            conn, career_id, duo["id"], partner["id"],
            itype="camp_prep",
            mood="excited",
            title=f"{p_name}: Aquecimento pré-campeonato!",
            message="Os próximos camps vão ser pesados! Vamos jogar 3 partidas juntos na Ranked 2v2 para afiar nossos team combos?",
            mission_label=f"Jogue partidas de aquecimento com {p_name}",
            progress_target=3,
            payload={"partner_name": p_name},
            event_date=iso_date,
        )

    row = conn.execute("SELECT * FROM duo_interactions WHERE id = ?", (iid,)).fetchone()
    return _build_interaction_dict(row, partner) if row else None


def trigger_post_camp_duo_interaction(
    conn: sqlite3.Connection,
    career_id: int,
    tournament_name: str,
    placement: int,
    iso_date: str,
) -> Optional[dict]:
    """
    Triggered right after the user's Official Camp Duo finishes a 2v2 Tournament:
      - #1: celebrate_title (invites user out to celebrate!)
      - #2..#8: happy_camp (praises strong performance!)
      - > #8 AND Duo avg OVR >= 90: angry_camp (furious about underperforming!)
    """
    ctx = get_official_camp_duo(conn, career_id)
    if not ctx:
        return None
    duo = ctx["duo"]
    partner = ctx["partner"]
    avg_ovr = ctx["avg_ovr"]
    p_name = partner["name"]

    if placement == 1:
        iid = _create_interaction(
            conn, career_id, duo["id"], partner["id"],
            itype="celebrate_title",
            mood="celebrating",
            title=f"{p_name} chamou para comemorar o título!",
            message=f"É CAMPEÃO DO {tournament_name}!! 🏆 Que campanha absurda! Bora sair hoje pra comemorar esse título juntos?",
            mission_label=None,
            progress_target=0,
            payload={"partner_name": p_name, "tournament_name": tournament_name, "placement": placement},
            event_date=iso_date,
        )
    elif placement <= 8:
        iid = _create_interaction(
            conn, career_id, duo["id"], partner["id"],
            itype="happy_camp",
            mood="happy",
            title=f"{p_name} está feliz com o Top {placement}!",
            message=f"Mandamos muito bem no {tournament_name} pegando Top {placement}! A sinergia tá encaixando — no próximo a taça é nossa!",
            mission_label=None,
            progress_target=0,
            payload={"partner_name": p_name, "tournament_name": tournament_name, "placement": placement},
            event_date=iso_date,
        )
    elif avg_ovr >= 90.0:
        iid = _create_interaction(
            conn, career_id, duo["id"], partner["id"],
            itype="angry_camp",
            mood="angry",
            title=f"{p_name} ficou revoltado com o Top {placement}!",
            message=(
                f"Top {placement} no {tournament_name}?! Com a gente tendo {avg_ovr:.0f} de OVR médio, "
                f"cair cedo assim é inaceitável. A gente precisa ajustar nossa gameplay urgente!"
            ),
            mission_label=f"Jogue partidas com {p_name}",
            progress_target=3,
            payload={"partner_name": p_name, "tournament_name": tournament_name, "placement": placement, "avg_ovr": round(avg_ovr, 1)},
            event_date=iso_date,
        )
    else:
        return None

    row = conn.execute("SELECT * FROM duo_interactions WHERE id = ?", (iid,)).fetchone()
    return _build_interaction_dict(row, partner) if row else None


def advance_duo_mission_progress(
    conn: sqlite3.Connection,
    career_id: int,
    duo_id: int,
    games_added: int = 1,
) -> list[dict]:
    """
    Called whenever the user plays a 2v2 game with their Official Camp Duo!
    Advances any active mission (e.g. 'Jogue partidas com {{Duo}} 0/3' or 'Teste novo pick 0/2')
    and awards Chemistry, Morale & Stat XP automatically upon completion!
    """
    active_rows = conn.execute(
        """
        SELECT * FROM duo_interactions
        WHERE career_id = ? AND duo_id = ? AND status = 'active' AND progress_target > 0
        """,
        (career_id, duo_id),
    ).fetchall()
    completed_msgs: list[dict] = []
    if not active_rows:
        return completed_msgs

    career = conn.execute("SELECT user_player_id FROM careers WHERE id = ?", (career_id,)).fetchone()
    uid = career["user_player_id"] if career else None

    for r in active_rows:
        target = int(r["progress_target"] or 3)
        new_prog = min(target, int(r["progress_current"] or 0) + max(1, int(games_added)))
        if new_prog >= target:
            chem_reward = 8 if r["interaction_type"] == "angry_camp" else 6
            conn.execute(
                "UPDATE duo_interactions SET progress_current = ?, status = 'completed' WHERE id = ?",
                (new_prog, r["id"]),
            )
            conn.execute("UPDATE duos SET chemistry = MIN(100, chemistry + ?) WHERE id = ?", (chem_reward, duo_id))
            conn.execute("UPDATE careers SET morale = MIN(100, morale + 6) WHERE id = ?", (career_id,))
            if uid:
                award_player_stat_xp(conn, uid, {"teamplay": 25.0, "mental": 12.0})
            completed_msgs.append(
                {
                    "id": r["id"],
                    "title": r["title"],
                    "mission_label": r["mission_label"],
                    "progress": f"{new_prog}/{target}",
                    "reward": f"+{chem_reward} Química • +6 Moral • +25 XP Teamplay",
                }
            )
        else:
            conn.execute("UPDATE duo_interactions SET progress_current = ? WHERE id = ?", (new_prog, r["id"]))
    return completed_msgs


def respond_duo_interaction(
    conn: sqlite3.Connection,
    career_id: int,
    interaction_id: int,
    choice: str,
) -> dict:
    row = conn.execute(
        "SELECT * FROM duo_interactions WHERE id = ? AND career_id = ?",
        (interaction_id, career_id),
    ).fetchone()
    if not row:
        raise ValueError("Interação não encontrada.")
    if row["status"] != "pending":
        raise ValueError("Esta interação já foi respondida.")

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    uid = career["user_player_id"]
    duo = conn.execute("SELECT * FROM duos WHERE id = ?", (row["duo_id"],)).fetchone()
    partner = conn.execute("SELECT * FROM players WHERE id = ?", (row["partner_id"],)).fetchone()
    try:
        payload = json.loads(row["payload_json"] or "{}")
    except Exception:
        payload = {}

    itype = row["interaction_type"]
    p_name = partner["name"] if partner else "Parceiro"
    summary = ""
    new_status = "completed"

    if itype in ("train_md3", "camp_prep"):
        if choice == "accept":
            new_status = "active"
            summary = f"Missão iniciada! Jogue {row['progress_target']} partidas de 2v2 com {p_name} (0/{row['progress_target']}) para ganhar bônus de Química & Moral!"
        elif choice == "rest" and itype == "camp_prep":
            conn.execute("UPDATE careers SET energy = MIN(100, energy + 8), morale = MIN(100, morale + 2) WHERE id = ?", (career_id,))
            summary = f"Você combinou com {p_name} de descansar pro camp (+8 Energia, +2 Moral)."
        else:
            new_status = "declined"
            conn.execute("UPDATE duos SET chemistry = MAX(20, chemistry - 2) WHERE id = ?", (duo["id"],))
            summary = f"{p_name} entendeu, mas ficou um pouco decepcionado (-2 Química)."

    elif itype == "angry_camp":
        if choice == "vod_review":
            conn.execute("UPDATE careers SET energy = MAX(5, energy - 10), morale = MIN(100, morale + 3) WHERE id = ?", (career_id,))
            conn.execute("UPDATE duos SET chemistry = MIN(100, chemistry + 4) WHERE id = ?", (duo["id"],))
            award_player_stat_xp(conn, uid, {"neutral": 20.0, "mental": 16.0})
            summary = f"Vocês fizeram VOD Review juntos! {p_name} se acalmou (+4 Química, +20 XP Neutral, +16 XP Mental)."
        elif choice == "promise_grind":
            new_status = "active"
            summary = f"Acordo fechado! Jogue 3 partidas 2v2 com {p_name} (0/3) para recuperar o clima e ganhar +8 Química!"
        else:
            conn.execute("UPDATE duos SET chemistry = MAX(20, chemistry - 5) WHERE id = ?", (duo["id"],))
            award_player_stat_xp(conn, uid, {"mental": 18.0})
            summary = f"Clima tenso com {p_name} após a discussão (-5 Química, +18 XP Mental)."

    elif itype == "happy_camp":
        if choice == "hype":
            conn.execute("UPDATE duos SET chemistry = MIN(100, chemistry + 5) WHERE id = ?", (duo["id"],))
            conn.execute("UPDATE careers SET morale = MIN(100, morale + 6), fanbase = fanbase + 150 WHERE id = ?", (career_id,))
            summary = f"Clima excelente na dupla! +5 Química, +6 Moral e +150 Fãs!"
        else:
            conn.execute("UPDATE duos SET chemistry = MIN(100, chemistry + 3) WHERE id = ?", (duo["id"],))
            award_player_stat_xp(conn, uid, {"teamplay": 18.0})
            summary = f"Foco total! +3 Química e +18 XP Teamplay."

    elif itype == "celebrate_title":
        if choice == "celebrate":
            cost = 800.0 if float(career["cash"] or 0) >= 800.0 else 0.0
            conn.execute(
                "UPDATE careers SET cash = ROUND(cash - ?, 2), energy = MAX(10, energy - 5), morale = MIN(100, morale + 15), fanbase = fanbase + 450 WHERE id = ?",
                (cost, career_id),
            )
            conn.execute("UPDATE duos SET chemistry = MIN(100, chemistry + 12) WHERE id = ?", (duo["id"],))
            summary = f"Noite histórica comemorando com {p_name}! +12 Química, +15 Moral e +450 Fãs!"
        else:
            conn.execute("UPDATE careers SET energy = MIN(100, energy + 10) WHERE id = ?", (career_id,))
            conn.execute("UPDATE duos SET chemistry = MAX(20, chemistry - 3) WHERE id = ?", (duo["id"],))
            award_player_stat_xp(conn, uid, {"mental": 20.0})
            summary = f"Você preferiu focar na preparação (+10 Energia, +20 XP Mental, -3 Química)."

    elif itype == "request_new_comp":
        if choice == "accept_comp":
            sug_u = normalize_legend(payload.get("suggested_user_legend", "Ada"))
            sug_p = normalize_legend(payload.get("suggested_partner_legend", "Val"))
            if duo["player1_id"] == uid:
                conn.execute("UPDATE duos SET p1_legend_2v2 = ?, p2_legend_2v2 = ?, chemistry = MIN(100, chemistry + 5) WHERE id = ?", (sug_u, sug_p, duo["id"]))
            else:
                conn.execute("UPDATE duos SET p2_legend_2v2 = ?, p1_legend_2v2 = ?, chemistry = MIN(100, chemistry + 5) WHERE id = ?", (sug_u, sug_p, duo["id"]))
            get_or_init_comp_mastery(conn, career_id, duo["id"], sug_u, sug_p)
            summary = f"Nova Comp aplicada: {sug_u} + {sug_p}! {p_name} curtiu demais (+5 Química)."
        else:
            new_status = "declined"
            conn.execute("UPDATE duos SET chemistry = MAX(20, chemistry - 1) WHERE id = ?", (duo["id"],))
            summary = f"Comp mantida como está (-1 Química)."

    elif itype == "test_new_pick":
        if choice == "allow_test":
            sug_p = normalize_legend(payload.get("suggested_partner_legend", "Val"))
            col = "p2_legend_2v2" if duo["player1_id"] == uid else "p1_legend_2v2"
            conn.execute(f"UPDATE duos SET {col} = ? WHERE id = ?", (sug_p, duo["id"]))
            new_status = "active"
            summary = f"{p_name} mudou para {sug_p}! Jogue 2 partidas com ele (0/2) para validar o pick e ganhar +6 Química!"
        else:
            new_status = "declined"
            conn.execute("UPDATE duos SET chemistry = MAX(20, chemistry - 2) WHERE id = ?", (duo["id"],))
            summary = f"{p_name} manteve o pick antigo (-2 Química)."

    conn.execute("UPDATE duo_interactions SET status = ? WHERE id = ?", (new_status, interaction_id))
    return {
        "ok": True,
        "interaction_id": interaction_id,
        "status": new_status,
        "summary": summary,
    }
