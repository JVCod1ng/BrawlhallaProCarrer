"""Career actions: Weekly Training, Same-Org 2v2 Duo Management, Inbox Decisions, Expanded Shop Upgrades."""

from datetime import datetime
import json
import random
import sqlite3

from app.engine.elo import recalculate_player_overall
from app.engine.meta_2v2 import award_legend_xp, award_player_stat_xp


def perform_weekly_training(conn: sqlite3.Connection, career_id: int, focus: str) -> dict:
    """Executes the player's daily training / activity focus with Own-ORG Coaching, Bootcamp & Same-Org Duo bonuses."""
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    if not career:
        raise ValueError("Carreira não encontrada")
    if career["training_done_this_week"]:
        raise ValueError("Você já realizou a rotina de treino de hoje! Avance o dia ou jogue partidas.")

    user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()

    # Aggregate bonuses from active org contract OR owned org coaching level
    contract = conn.execute(
        "SELECT training_bonus_pct FROM contracts WHERE career_id = ? AND player_id = ? AND status = 'active' LIMIT 1",
        (career_id, user["id"]),
    ).fetchone()
    org_bonus = (contract["training_bonus_pct"] / 100.0) if contract else 0.0
    if user["organization_id"] and not contract:
        owned_org = conn.execute(
            "SELECT training_bonus_pct FROM organizations WHERE id = ? AND is_user_owned = 1",
            (user["organization_id"],),
        ).fetchone()
        if owned_org:
            org_bonus = (owned_org["training_bonus_pct"] or 8) / 100.0

    # Active International Bootcamp grants +20% training bonus!
    bootcamp_bonus = 0.20 if (career["bootcamp_region"] and (career["bootcamp_weeks_remaining"] or 0) > 0) else 0.0

    upgrades = {
        r["code"]: r["effect_value"]
        for r in conn.execute(
            "SELECT code, effect_value FROM upgrades WHERE career_id = ? AND purchased = 1", (career_id,)
        ).fetchall()
    }
    all_train_mult = (
        1.0
        + org_bonus
        + bootcamp_bonus
        + (upgrades.get("private_coach_1v1", 0.0) / 100.0)
        + (upgrades.get("private_training_center", 0.0) / 100.0)
    )
    mech_mult = all_train_mult + (upgrades.get("keyboard_rapid_trigger", 0.0) / 100.0)
    chem_mult = 1.0 + (upgrades.get("duo_analyst_2v2", 0.0) / 100.0)
    stream_mult = (
        1.0
        + (upgrades.get("stream_studio", 0.0) / 100.0)
        + (upgrades.get("media_documentary_crew", 0.0) / 100.0)
    )

    energy = career["energy"]
    fatigue_factor = 0.60 if energy < 35 else 1.0
    changes: dict = {}

    if focus == "mechanics":
        if energy < 18:
            raise ValueError("Energia muito baixa (mínimo 18%)! Tire um dia de Descanso para recuperar.")
        xp_map = {
            "neutral": round(random.uniform(22.0, 30.0) * mech_mult * fatigue_factor, 1),
            "punish": round(random.uniform(20.0, 28.0) * mech_mult * fatigue_factor, 1),
            "edgeguard": round(random.uniform(16.0, 24.0) * mech_mult * fatigue_factor, 1),
        }
        stat_res = award_player_stat_xp(conn, user["id"], xp_map)
        leg_xp = award_legend_xp(conn, career_id, user["id"], user["main_legend"], xp_gain=40, count_game=False, won=False)
        conn.execute("UPDATE players SET form = MIN(99, form + 1) WHERE id = ?", (user["id"],))
        conn.execute("UPDATE careers SET energy = MAX(5, energy - 18), training_done_this_week = 1 WHERE id = ?", (career_id,))
        changes = {
            **stat_res["points_gained"],
            "points_gained": stat_res["points_gained"],
            "xp_added": stat_res["xp_added"],
            "legend_xp": leg_xp,
            "energy": -18,
            "new_overall": stat_res["new_overall"],
        }

    elif focus == "scrims_2v2":
        if energy < 16:
            raise ValueError("Energia muito baixa (mínimo 16%)! Tire um dia de Descanso.")
        duo_row = conn.execute(
            """
            SELECT d.id, p.organization_id AS partner_org
            FROM duos d
            JOIN players p ON p.id = CASE WHEN d.player1_id = ? THEN d.player2_id ELSE d.player1_id END
            WHERE d.career_id = ? AND d.is_active = 1 AND (d.player1_id = ? OR d.player2_id = ?)
            ORDER BY d.is_camp_duo DESC, d.id DESC
            LIMIT 1
            """,
            (user["id"], career_id, user["id"], user["id"]),
        ).fetchone()
        same_org_duo = bool(
            duo_row and user["organization_id"] and user["organization_id"] == duo_row["partner_org"]
        )
        same_org_mult = 1.40 if same_org_duo else 1.0

        xp_map = {
            "teamplay": round(random.uniform(24.0, 32.0) * all_train_mult * fatigue_factor, 1),
            "neutral": round(random.uniform(14.0, 22.0) * all_train_mult * fatigue_factor, 1),
        }
        stat_res = award_player_stat_xp(conn, user["id"], xp_map)
        chem_gain = max(2, round(random.uniform(2.0, 4.0) * chem_mult * same_org_mult))
        conn.execute("UPDATE players SET form = MIN(99, form + 1) WHERE id = ?", (user["id"],))
        if duo_row:
            conn.execute(
                "UPDATE duos SET chemistry = MIN(100, chemistry + ?) WHERE id = ?",
                (chem_gain, duo_row["id"]),
            )
        conn.execute("UPDATE careers SET energy = MAX(5, energy - 16), training_done_this_week = 1 WHERE id = ?", (career_id,))
        changes = {
            **stat_res["points_gained"],
            "points_gained": stat_res["points_gained"],
            "xp_added": stat_res["xp_added"],
            "duo_chemistry": chem_gain,
            "energy": -16,
            "new_overall": stat_res["new_overall"],
        }

    elif focus == "vod_review":
        if energy < 10:
            raise ValueError("Energia muito baixa (mínimo 10%)! Tire um dia de Descanso.")
        xp_map = {
            "mental": round(random.uniform(24.0, 32.0) * all_train_mult, 1),
            "edgeguard": round(random.uniform(16.0, 24.0) * all_train_mult, 1),
        }
        stat_res = award_player_stat_xp(conn, user["id"], xp_map)
        conn.execute("UPDATE players SET form = MIN(99, form + 2) WHERE id = ?", (user["id"],))
        conn.execute("UPDATE careers SET energy = MAX(5, energy - 10), morale = MIN(100, morale + 2), training_done_this_week = 1 WHERE id = ?", (career_id,))
        changes = {
            **stat_res["points_gained"],
            "points_gained": stat_res["points_gained"],
            "xp_added": stat_res["xp_added"],
            "morale": 2,
            "energy": -10,
            "new_overall": stat_res["new_overall"],
        }

    elif focus == "stream":
        fans_gain = round(random.randint(45, 95) * (1.0 + career["reputation"] / 50.0) * stream_mult)
        cash_gain = round(random.uniform(55.0, 135.0) * (1.0 + career["fanbase"] / 4000.0) * stream_mult, 2)
        conn.execute(
            """
            UPDATE careers
            SET fanbase = fanbase + ?, cash = cash + ?,
                energy = MAX(5, energy - 10), morale = MIN(100, morale + 3),
                training_done_this_week = 1
            WHERE id = ?
            """,
            (fans_gain, cash_gain, career_id),
        )
        changes = {"fanbase": fans_gain, "cash": cash_gain, "energy": -10}

    elif focus == "rest":
        from app.engine.relationships import get_zattana_energy_bonus
        z_rest_bonus = get_zattana_energy_bonus(conn, career_id)["rest_bonus"]
        rest_gain = 32 + z_rest_bonus
        conn.execute(
            """
            UPDATE careers
            SET energy = MIN(100, energy + ?), morale = MIN(100, morale + 8),
                training_done_this_week = 1
            WHERE id = ?
            """,
            (rest_gain, career_id),
        )
        conn.execute("UPDATE players SET form = MIN(99, form + 2) WHERE id = ?", (user["id"],))
        changes = {"energy": rest_gain, "morale": 8, "form": 2}
    else:
        raise ValueError(f"Foco de treino inválido: {focus}")

    if "new_overall" not in changes:
        changes["new_overall"] = recalculate_player_overall(conn, user["id"])
    return changes


perform_daily_training = perform_weekly_training


def evaluate_duo_invite(
    conn: sqlite3.Connection,
    career_id: int,
    target_player_id: int,
    role: str = "camp",
) -> dict:
    """
    Invites an NPC pro player to partner in 2v2:
      - role == 'camp': sets them as your primary Camp Duo (is_camp_duo = 1), keeping old Camp Duo intact as a separate Ranked 2v2 partner!
      - role == 'ranked': adds them as an additional Ranked 2v2 partner (is_camp_duo = 0) WITHOUT disturbing your Camp Duo!
      - SEPARATE TEAM ELOs: existing (user, target) pair reactivates its OWN preserved ELO/W-L/MD10!
      - BRAND-NEW DUO: ALWAYS starts a REAL MD10 from 1500 ELO (0/10)!
      - Friend Synergy (+12 starting Chem & +20 invite boost) stacks with Same-ORG (+18 Chem & +32 invite boost)!
    """
    if role not in ("camp", "ranked"):
        role = "camp"
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user = conn.execute("SELECT * FROM players WHERE id = ?", (career["user_player_id"],)).fetchone()
    target = conn.execute(
        "SELECT * FROM players WHERE id = ? AND career_id = ? AND is_user = 0",
        (target_player_id, career_id),
    ).fetchone()
    if not target:
        raise ValueError("Jogador alvo não encontrado")

    ovr_gap = target["overall"] - user["overall"]
    same_org = bool(user["organization_id"] and user["organization_id"] == target["organization_id"])
    same_region = target["region"] == user["region"]
    is_friend = bool(
        conn.execute(
            "SELECT 1 FROM friends WHERE career_id = ? AND player_id = ?",
            (career_id, target_player_id),
        ).fetchone()
    )

    from app.engine.relationships import is_player_zattana, unlock_zattana_duo_potential
    is_zattana = is_player_zattana(conn, career_id, target_player_id)

    score = 65 - (ovr_gap * 4.5) + (career["reputation"] * 0.45)
    if same_org:
        score += 32
    if is_friend:
        score += 20
    if is_zattana:
        score += 35
    if role == "ranked":
        score += 12  # Casual Ranked 2v2 partners accept a bit more easily than full Camp commitment
    if same_region:
        score += 10
    if target["is_retired_legend"]:
        score += 12

    if score < 42:
        min_needed = max(user["overall"] + 1, target["overall"] - 6)
        return {
            "accepted": False,
            "reason": (
                f"{target['name']} ({target['overall']} OVR) recusou o convite por enquanto. "
                f"Alcance cerca de {min_needed}+ OVR, adicione-o como Amigo ou contrate-o para sua ORG!"
            ),
        }

    # Check if this EXACT (user, target) pair already exists so their separate Team ELO is NEVER lost!
    existing = conn.execute(
        """
        SELECT * FROM duos
        WHERE career_id = ?
          AND ((player1_id = ? AND player2_id = ?) OR (player1_id = ? AND player2_id = ?))
        ORDER BY id DESC LIMIT 1
        """,
        (career_id, user["id"], target["id"], target["id"], user["id"]),
    ).fetchone()

    if role == "camp":
        # Keep previous Camp Duo alive as a Ranked 2v2 partner (preserving its own Team ELO!), just move is_camp_duo flag!
        conn.execute(
            "UPDATE duos SET is_camp_duo = 0 WHERE career_id = ? AND (player1_id = ? OR player2_id = ?)",
            (career_id, user["id"], user["id"]),
        )

    synergy_tags = []
    if same_org:
        synergy_tags.append("SINERGIA DE ORG (+18 Química)")
    if is_friend:
        synergy_tags.append("SINERGIA DE AMIGO (+12 Química)")
    syn_msg = f" Bônus: {' + '.join(synergy_tags)}!" if synergy_tags else ""

    z_unlock = unlock_zattana_duo_potential(conn, career_id, player_id=target["id"]) if is_zattana else None
    z_msg = (
        f" ✨ POTENCIAL OCULTO DESPERTADO! Conforme vocês jogarem juntos, o Overall de {target['name']} ({z_unlock['new_overall']} OVR) vai crescer gradualmente até acompanhar o seu!"
        if (z_unlock and z_unlock.get("newly_unlocked"))
        else ""
    )

    if existing:
        duo_id = existing["id"]
        if role == "camp":
            conn.execute("UPDATE duos SET is_active = 1, is_camp_duo = 1 WHERE id = ?", (duo_id,))
        else:
            conn.execute("UPDATE duos SET is_active = 1 WHERE id = ?", (duo_id,))
        elo_txt = (
            f"ELO próprio preservado: {existing['elo_2v2']} ({existing['wins']}V-{existing['losses']}D)!"
            if existing["md10_completed"]
            else f"MD10 própria em andamento ({existing['md10_games']}/10 • começando de 1500)!"
        )
        return {
            "accepted": True,
            "duo_id": duo_id,
            "partner_name": target["name"],
            "starting_chemistry": existing["chemistry"],
            "same_org": same_org,
            "is_friend": is_friend,
            "role": role,
            "md10_reset": not bool(existing["md10_completed"]),
            "zattana_potential_unlocked": bool(z_unlock and z_unlock.get("unlocked")),
            "reason": f"{target['name']} voltou a jogar com você ({'Duo de Camps' if role == 'camp' else 'Parceiro Ranked 2v2'})! {elo_txt}{syn_msg}{z_msg}",
        }

    # Brand-new 2v2 Duo: ALWAYS starts REAL MD10 from 1500 ELO (0/10)!
    weapon_overlap = len({user["weapon1"], user["weapon2"]} & {target["weapon1"], target["weapon2"]})
    start_chem = min(96, 56 + (18 if same_org else 0) + (12 if is_friend else 0) + (10 if is_zattana else 0) + (6 if weapon_overlap == 0 else 2))

    cur = conn.execute(
        """
        INSERT INTO duos (
            career_id, player1_id, player2_id, team_name, region,
            chemistry, elo_2v2, peak_elo_2v2, api_tier,
            md10_games, md10_completed, wins, losses, is_camp_duo, is_active, formed_week
        ) VALUES (?, ?, ?, ?, ?, ?, 1500, 0, NULL, 0, 0, 0, 0, ?, 1, ?)
        """,
        (
            career_id, user["id"], target["id"],
            f"{user['name']} & {target['name']}", user["region"],
            start_chem, 1 if role == "camp" else 0, career["week"],
        ),
    )
    role_lbl = "Dupla Oficial de Camps + Ranked 2v2" if role == "camp" else "Parceiro Extra de Ranked 2v2"
    return {
        "accepted": True,
        "duo_id": cur.lastrowid,
        "partner_name": target["name"],
        "starting_chemistry": start_chem,
        "same_org": same_org,
        "is_friend": is_friend,
        "role": role,
        "md10_reset": True,
        "zattana_potential_unlocked": bool(z_unlock and z_unlock.get("unlocked")),
        "reason": (
            f"{target['name']} aceitou ({role_lbl})! Química inicial: {start_chem}/100.{syn_msg} "
            f"Nova dupla entra em MD10 real a partir de 1500 ELO (0/10)!{z_msg}"
        ),
    }


def _safe_parse_inbox_payload(raw_json: Optional[str]) -> dict:
    """Safely parses inbox payload_json, even recovering legacy malformed quotes in friend nicknames."""
    raw = str(raw_json or "").strip()
    if not raw:
        return {}
    try:
        parsed = json.loads(raw)
        return parsed if isinstance(parsed, dict) else {}
    except json.JSONDecodeError:
        import re
        out: dict = {}
        m_id = re.search(r'"friend_player_id"\s*:\s*(\d+)', raw)
        if m_id:
            out["friend_player_id"] = int(m_id.group(1))
        m_name = re.search(r'"friend_name"\s*:\s*"(.*)"\s*\}', raw)
        if m_name:
            out["friend_name"] = m_name.group(1)
        return out


def respond_inbox_message(conn: sqlite3.Connection, career_id: int, message_id: int, action: str) -> dict:
    """Accepts or declines an inbox offer (org_offer, sponsor_offer, friend_2v2_invite, tournament_invite) or marks read."""
    msg = conn.execute(
        "SELECT * FROM inbox_messages WHERE id = ? AND career_id = ?", (message_id, career_id)
    ).fetchone()
    if not msg:
        raise ValueError("Mensagem não encontrada")

    if action == "read":
        if msg["status"] == "unread":
            conn.execute("UPDATE inbox_messages SET status = 'read' WHERE id = ?", (message_id,))
        return {"status": "read"}

    if msg["status"] in ("accepted", "declined", "expired"):
        raise ValueError("Esta proposta já foi respondida")

    payload = _safe_parse_inbox_payload(msg["payload_json"])

    if action == "decline":
        conn.execute("UPDATE inbox_messages SET status = 'declined' WHERE id = ?", (message_id,))
        if msg["category"] == "friend_2v2_invite":
            f_pid = payload.get("friend_player_id")
            if f_pid:
                from app.engine.profiles import dismiss_friend_invite
                dismiss_friend_invite(conn, career_id, int(f_pid), inbox_status="declined")
            return {"status": "declined", "category": "friend_2v2_invite"}
        if msg["category"] == "tournament_invite":
            from app.engine.season import launch_single_tournament

            mode = payload.get("mode", "1v1")
            tid = launch_single_tournament(
                conn,
                career_id,
                mode=mode,
                include_user=False,
                region_override=payload.get("active_region"),
                event_date=payload.get("event_date") or msg["event_date"],
                event_key=payload.get("event_key"),
            )
            return {"status": "declined", "category": "tournament_invite", "mode": mode, "tournament_id": tid}
        return {"status": "declined"}

    if action != "accept":
        raise ValueError("Ação inválida")

    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    user_id = career["user_player_id"]
    now = datetime.now().isoformat(timespec="seconds")

    if msg["category"] == "tournament_invite":
        from app.engine.season import launch_single_tournament

        mode = payload.get("mode", "1v1")
        if mode == "2v2":
            has_duo = conn.execute(
                "SELECT 1 FROM duos WHERE career_id = ? AND is_active = 1 AND (player1_id = ? OR player2_id = ?) LIMIT 1",
                (career_id, user_id, user_id),
            ).fetchone()
            if not has_duo:
                raise ValueError(
                    "Você precisa formar uma dupla no Duo 2v2 antes de aceitar o convite do Camp 2v2 — ou clique em Recusar."
                )

        tid = launch_single_tournament(
            conn,
            career_id,
            mode=mode,
            include_user=True,
            region_override=payload.get("active_region"),
            event_date=payload.get("event_date") or msg["event_date"],
            event_key=payload.get("event_key"),
        )
        conn.execute("UPDATE inbox_messages SET status = 'accepted' WHERE id = ?", (message_id,))
        return {"status": "accepted", "category": "tournament_invite", "mode": mode, "tournament_id": tid}

    if msg["category"] == "org_offer":
        # Block accepting external org contract if user already owns their own ORG
        own_org = conn.execute(
            "SELECT name FROM organizations WHERE career_id = ? AND is_user_owned = 1 LIMIT 1",
            (career_id,),
        ).fetchone()
        if own_org:
            raise ValueError(f"Você é o fundador da {own_org['name']} e não pode assinar com outra organização!")

        conn.execute(
            "UPDATE contracts SET status = 'terminated' WHERE career_id = ? AND player_id = ? AND status = 'active'",
            (career_id, user_id),
        )
        conn.execute(
            """
            INSERT INTO contracts (
                career_id, player_id, organization_id, weekly_salary, signing_bonus,
                prize_cut_pct, training_bonus_pct, weeks_total, weeks_remaining, goal_description, status
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'active')
            """,
            (
                career_id, user_id, payload["organization_id"], payload["weekly_salary"],
                payload["signing_bonus"], payload["prize_cut_pct"], payload["training_bonus_pct"],
                payload["weeks_total"], payload["weeks_total"], payload.get("goal_description", ""),
            ),
        )
        conn.execute(
            "UPDATE players SET organization_id = ? WHERE id = ?", (payload["organization_id"], user_id)
        )
        conn.execute(
            "UPDATE careers SET cash = cash + ?, reputation = MIN(100, reputation + 6), fanbase = fanbase + 250 WHERE id = ?",
            (payload["signing_bonus"], career_id),
        )
        conn.execute(
            """
            INSERT INTO news_feed (career_id, season, week, event_date, headline, summary, tag, created_at)
            VALUES (?, ?, ?, ?, ?, ?, 'SIGNING', ?)
            """,
            (
                career_id, career["season"], career["week"], career["career_date"],
                f"OFICIAL: {payload['organization_name']} contrata você para a Temporada {career['season']}!",
                f"Contrato de {payload['weeks_total']} semanas com salário de USD {payload['weekly_salary']:,.0f}/sem e bônus de treino +{payload['training_bonus_pct']}%.",
                now,
            ),
        )

    elif msg["category"] == "sponsor_offer":
        conn.execute(
            "UPDATE sponsors SET is_active = 1, weeks_remaining = ? WHERE id = ? AND career_id = ?",
            (payload.get("weeks", 12), payload["sponsor_id"], career_id),
        )

    elif msg["category"] == "org_contract_expiring":
        from app.engine.org_manager import renew_org_player_contract

        res = renew_org_player_contract(
            conn,
            career_id,
            target_player_id=int(payload["player_id"]),
            weeks_total=int(payload.get("weeks_total", 16)),
            prize_cut_pct=int(payload.get("prize_cut_pct", 15)),
        )
        if not res.get("accepted"):
            raise ValueError(res.get("reason", "O jogador recusou a renovação de contrato."))
        conn.execute("UPDATE inbox_messages SET status = 'accepted' WHERE id = ?", (message_id,))
        return {"status": "accepted", "category": "org_contract_expiring", **res}

    elif msg["category"] == "friend_2v2_invite":
        from app.engine.profiles import dismiss_friend_invite
        from app.engine.season import create_ranked_series

        f_pid = payload.get("friend_player_id")
        if not f_pid:
            conn.execute("UPDATE inbox_messages SET status = 'expired' WHERE id = ?", (message_id,))
            raise ValueError("Este convite antigo expirou e foi removido da sua caixa de entrada.")
        f_pid = int(f_pid)
        sid = create_ranked_series(conn, career_id, mode="2v2", best_of=1, partner_id=f_pid)
        dismiss_friend_invite(conn, career_id, f_pid, inbox_status="accepted")
        conn.execute("UPDATE inbox_messages SET status = 'accepted' WHERE id = ?", (message_id,))
        return {"status": "accepted", "category": "friend_2v2_invite", "series_id": sid}

    conn.execute("UPDATE inbox_messages SET status = 'accepted' WHERE id = ?", (message_id,))
    return {"status": "accepted", "category": msg["category"]}


def purchase_upgrade(conn: sqlite3.Connection, career_id: int, upgrade_id: int) -> dict:
    career = conn.execute("SELECT * FROM careers WHERE id = ?", (career_id,)).fetchone()
    up = conn.execute(
        "SELECT * FROM upgrades WHERE id = ? AND career_id = ?", (upgrade_id, career_id)
    ).fetchone()
    if not up:
        raise ValueError("Upgrade não encontrado")
    if up["purchased"]:
        raise ValueError("Este upgrade já foi adquirido")
    if career["cash"] < up["cost"]:
        raise ValueError("Saldo insuficiente para comprar este upgrade")

    conn.execute(
        "UPDATE careers SET cash = ROUND(cash - ?, 2) WHERE id = ?",
        (up["cost"], career_id),
    )
    conn.execute(
        "UPDATE upgrades SET purchased = 1, purchased_week = ? WHERE id = ?",
        (career["week"], upgrade_id),
    )

    user_id = career["user_player_id"]
    et = up["effect_type"]
    val = int(up["effect_value"])

    if et == "stat_boost_neutral_edge":
        conn.execute(
            "UPDATE players SET neutral = MIN(99, neutral + ?), edgeguard = MIN(99, edgeguard + ?) WHERE id = ?",
            (val, val, user_id),
        )
    elif et == "energy_and_mental":
        conn.execute("UPDATE players SET mental = MIN(99, mental + 3) WHERE id = ?", (user_id,))
    elif et == "stat_boost_bootcamp":
        conn.execute(
            "UPDATE players SET neutral = MIN(99, neutral + ?), punish = MIN(99, punish + ?), teamplay = MIN(99, teamplay + ?) WHERE id = ?",
            (val, val, val, user_id),
        )
    elif et == "private_center_boost":
        conn.execute(
            "UPDATE players SET neutral = MIN(99, neutral + 2), punish = MIN(99, punish + 2) WHERE id = ?",
            (user_id,),
        )
    elif et == "stat_boost_edge_mental":
        conn.execute(
            "UPDATE players SET edgeguard = MIN(99, edgeguard + 3), mental = MIN(99, mental + 2) WHERE id = ?",
            (user_id,),
        )
    elif et == "luxury_house_boost":
        conn.execute(
            """
            UPDATE players
            SET neutral = MIN(99, neutral + 2), punish = MIN(99, punish + 2),
                edgeguard = MIN(99, edgeguard + 2), mental = MIN(99, mental + 2),
                teamplay = MIN(99, teamplay + 2)
            WHERE id = ?
            """,
            (user_id,),
        )
        conn.execute("UPDATE careers SET fanbase = fanbase + 1200, morale = MIN(100, morale + 10) WHERE id = ?", (career_id,))
    elif et == "media_crew_boost":
        conn.execute(
            "UPDATE careers SET fanbase = fanbase + 4500, reputation = MIN(100, reputation + 12) WHERE id = ?",
            (career_id,),
        )
    elif et == "reflex_academy_boost":
        conn.execute(
            """
            UPDATE players
            SET neutral = MIN(99, neutral + 3), punish = MIN(99, punish + 3),
                edgeguard = MIN(99, edgeguard + 3), potential = MIN(99, potential + 1)
            WHERE id = ?
            """,
            (user_id,),
        )
    elif et == "legacy_institute_boost":
        conn.execute(
            """
            UPDATE players
            SET neutral = MIN(99, neutral + 2), punish = MIN(99, punish + 2),
                edgeguard = MIN(99, edgeguard + 2), mental = MIN(99, mental + 2),
                teamplay = MIN(99, teamplay + 2)
            WHERE id = ?
            """,
            (user_id,),
        )
        conn.execute(
            "UPDATE careers SET fanbase = fanbase + 10000, reputation = MIN(100, reputation + 15) WHERE id = ?",
            (career_id,),
        )

    new_ovr = recalculate_player_overall(conn, user_id)
    return {"purchased": up["name"], "new_overall": new_ovr}
